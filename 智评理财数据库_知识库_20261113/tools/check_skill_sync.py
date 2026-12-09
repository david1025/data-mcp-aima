#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_skill_sync - 智评理财数据库 Skill 同步漂移检测

功能：
    1. 检查 skill_sync_manifest.json 中所有 required_docs / required_code 路径是否存在
    2. 检查 SKILL.md 文件是否真实存在于 skills 目录（支持 %USERPROFILE% / ~ 环境变量展开）
    3. 检查运行时计数器：manifest 内部 expected/actual 一致性
    4. 【v1.1】运行时计数器**与实时运行时对账**（复用 tools/skill_manifest_builder 重新实测），
       而非只比对 manifest 内部 expected/actual（构建期快照），消除"假 OK"
    5. 【v1.1】三数据技能**红线条款关键词抽查**（先读后做 / 裁决链 / 不得擅自 / 缺口即停 /
       改动留痕 / 自检 / 反幻觉），对应 zhiping-kb-audit §10.2 与 §10.9（维度四）

用法：
    cd {KB_ROOT}
    python tools/check_skill_sync.py [--json] [--strict] [--no-live]

参数：
    --json     输出 JSON 格式结果（便于 CI 集成）
    --strict   WARN 也算失败（退出码 = 2）
    --no-live  跳过实时运行时对账（仅做 manifest 内部检查；快，但可能假 OK）

退出码：
    0  OK   - 全部路径有效 + 计数器一致 + 红线条款齐备
    1  WARN - 部分路径失效 / 快照陈旧 / 计数器未填充（默认不阻断）
    2  FAIL - 关键路径缺失 / 计数器与实时运行时不符 / 红线条款缺失（建议立即修复）

版本：v1.2
创建日期：2026-08-09
最后更新：2026-09-24
修订历史:
  v1.0 (2026-08-09): 新建。路径存在性 + manifest 内部计数器一致性 + SKILL.md 存在性。
  v1.1 (2026-09-20): 增强。① 计数器改为与**实时运行时对账**（复用 skill_manifest_builder
                     重新实测），消除"只比对 manifest 内部 expected/actual（构建期快照）"
                     造成的假 OK（实证：规则已 107→108，checker 仍报 OK）；
                     ② 新增三数据技能**红线条款关键词抽查**（含反幻觉三条）；
                     ③ 新增 --no-live 开关。
  v1.2 (2026-09-24): 修复。skill_md_path / skill_internal_docs 支持 %USERPROFILE% / ~ / $VAR
                     环境变量展开（此前 manifest 写死 C:/Users/崔彦达/.agents/... 导致本机必 FAIL）；
                     skill_md_missing 报错补 skill 名，便于定位。
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# === 路径解析 ===
SCRIPT_DIR = Path(__file__).resolve().parent
KB_ROOT = SCRIPT_DIR.parent
MANIFEST_PATH = KB_ROOT / "skill_sync_manifest.json"

# === 红线条款关键词（三数据技能必查；对应 zhiping-kb-audit §10.2 七条 + §10.9 维度四）===
RED_LINE_SKILLS = ("zhiping-data-export", "zhiping-data-check", "zhiping-data-stats")
REQUIRED_RED_LINE_KEYWORDS: list[tuple[str, str]] = [
    ("先读后做", "必读"),
    ("裁决链", "裁决链"),
    ("不得擅自操作", "不得擅自"),
    ("缺口即停", "AskUserQuestion"),
    ("改动留痕", "版本登记四步"),
    ("自检", "check_skill_sync"),
    ("反幻觉·缺失即声明", "缺失即声明"),
    ("反幻觉·常识查询", "基础常识定期更新文档"),
    ("反幻觉·不得自行确认", "不得自行确认"),
]


def load_red_line_rules(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """红线规则清单：优先读 manifest 的 red_lines（声明式），缺省回退内置关键词表。

    manifest 条目支持 {clause, keyword, source_doc, source_anchor}；
    带 source_doc/source_anchor 的条目会额外校验「事实源仍存在该红线锚点」，
    以发现「文档新增/删除红线但技能未同步」的漂移。
    """
    raw = manifest.get("red_lines")
    if isinstance(raw, list) and raw:
        rules = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            clause = item.get("clause")
            keyword = item.get("keyword")
            if clause and keyword:
                rules.append(item)
        if rules:
            return rules
    return [{"clause": c, "keyword": k} for c, k in REQUIRED_RED_LINE_KEYWORDS]


def check_red_line_sources(
    rules: list[dict[str, Any]], base: Path
) -> list[dict[str, Any]]:
    """校验声明的红线事实源锚点仍存在（防「文档改了、清单没改」）。"""
    issues: list[dict[str, Any]] = []
    for rule in rules:
        doc = rule.get("source_doc")
        anchor = rule.get("source_anchor")
        if not doc or not anchor:
            continue
        path = resolve_path(doc, base)
        if not path.exists():
            issues.append({
                "level": "FAIL",
                "type": "red_line_source_missing",
                "skill": "__red_line_registry__",
                "clause": rule.get("clause"),
                "path": doc,
                "msg": f"红线事实源缺失: {rule.get('clause')} → {doc}",
            })
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            issues.append({
                "level": "WARN",
                "type": "red_line_source_unreadable",
                "skill": "__red_line_registry__",
                "clause": rule.get("clause"),
                "path": doc,
                "msg": f"红线事实源不可读: {doc}（{e}）",
            })
            continue
        if anchor not in text:
            issues.append({
                "level": "FAIL",
                "type": "red_line_source_drift",
                "skill": "__red_line_registry__",
                "clause": rule.get("clause"),
                "path": doc,
                "msg": (f"红线事实源锚点消失: {rule.get('clause')} → {doc} "
                        f"（未找到 '{anchor}'，请核对红线是否已变更并同步技能）"),
            })
    return issues


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        print(f"[ERROR] manifest 不存在: {path}", file=sys.stderr)
        print("[HINT]  请先运行: python tools/skill_manifest_builder.py", file=sys.stderr)
        sys.exit(2)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"[ERROR] manifest 解析失败: {e}", file=sys.stderr)
        sys.exit(2)


def expand_path(raw: str) -> str:
    """展开 %VAR%（Windows）/ $VAR / ~ —— 供 skill_md_path 等绝对路径使用。"""
    return os.path.expanduser(os.path.expandvars(raw))


def resolve_path(rel_path: str, base: Path) -> Path:
    if os.path.isabs(rel_path) or rel_path.startswith(("%", "~", "$")):
        return Path(expand_path(rel_path))
    cleaned = rel_path.lstrip("./").replace("\\", "/")
    return base / cleaned


def check_path_exists(rel_path: str, base: Path) -> bool:
    return resolve_path(rel_path, base).exists()


def load_live_counters(manifest: dict[str, Any]) -> dict[tuple[str, str], Any]:
    """复用 tools/skill_manifest_builder 的实测逻辑，返回 {(skill, counter_name): live_value}。

    这正是修正"假 OK"的关键：不信任 manifest 里的构建期快照，而是当场重新实测。
    """
    mod_path = SCRIPT_DIR / "skill_manifest_builder.py"
    if not mod_path.exists():
        print("[WARN] 未找到 skill_manifest_builder.py，跳过实时对账", file=sys.stderr)
        return {}
    try:
        spec = importlib.util.spec_from_file_location("skill_manifest_builder", mod_path)
        if spec is None or spec.loader is None:
            return {}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        print(f"[WARN] 加载 skill_manifest_builder 失败，跳过实时对账: {e}", file=sys.stderr)
        return {}

    live: dict[tuple[str, str], Any] = {}
    for skill_name, block in manifest.get("skills", {}).items():
        for counter in block.get("runtime_counters", []):
            probe = copy.deepcopy(counter)
            try:
                mod.fill_runtime_counter(probe, KB_ROOT)
                live[(skill_name, counter.get("name", "?"))] = probe.get("actual_count")
            except Exception as e:
                print(f"[WARN] 实时实测失败 [{skill_name}/{counter.get('name')}]: {e}", file=sys.stderr)
                live[(skill_name, counter.get("name", "?"))] = None
    return live


def check_counters(
    skill_name: str,
    skill_block: dict[str, Any],
    live_counters: dict[tuple[str, str], Any] | None,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for counter in skill_block.get("runtime_counters", []):
        name = counter.get("name", "?")
        actual = counter.get("actual_count")
        expected = counter.get("expected_count")

        # manifest 内部：actual 未填充
        if actual is None:
            issues.append({
                "level": "WARN",
                "type": "counter_missing",
                "skill": skill_name,
                "name": name,
                "msg": f"计数器未填充: {name}（请先跑 builder）",
            })

        if live_counters is None:
            continue

        live = live_counters.get((skill_name, name))
        if live is None:
            issues.append({
                "level": "WARN",
                "type": "counter_unresolved",
                "skill": skill_name,
                "name": name,
                "msg": f"实时实测未取到值: {name}（无法对账）",
            })
            continue

        # 关键：manifest 声明口径 vs 实时运行时
        if expected is not None and expected != live:
            issues.append({
                "level": "FAIL",
                "type": "counter_live_mismatch",
                "skill": skill_name,
                "name": name,
                "expected": expected,
                "live": live,
                "msg": f"计数器与实时运行时不符: {name} manifest={expected} live={live}",
            })
        # 快照陈旧（不影响口径判断，但 manifest 需重跑 builder）
        if actual is not None and actual != live:
            issues.append({
                "level": "WARN",
                "type": "counter_stale_snapshot",
                "skill": skill_name,
                "name": name,
                "actual": actual,
                "live": live,
                "msg": f"manifest 快照陈旧: {name} actual={actual} live={live}（请重跑 builder）",
            })
    return issues


def check_red_line(skill_name: str, skill_block: dict[str, Any],
                   rules: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """三数据技能的红线条款关键词抽查（SKILL.md + references/*.md）。"""
    if skill_name not in RED_LINE_SKILLS:
        return []
    md_path = skill_block.get("skill_md_path")
    if not md_path:
        return []
    skill_dir = Path(expand_path(md_path)).parent
    if not skill_dir.exists():
        return [{
            "level": "FAIL",
            "type": "skill_dir_missing",
            "skill": skill_name,
            "path": str(skill_dir),
            "msg": f"技能目录不存在: {skill_dir}",
        }]

    text = ""
    for f in sorted(skill_dir.glob("**/*.md")):
        try:
            text += f.read_text(encoding="utf-8") + "\n"
        except Exception:
            continue

    issues: list[dict[str, Any]] = []
    effective_rules = rules if rules is not None else [
        {"clause": c, "keyword": k} for c, k in REQUIRED_RED_LINE_KEYWORDS
    ]
    for rule in effective_rules:
        label = rule.get("clause")
        keyword = rule.get("keyword")
        if keyword not in text:
            issues.append({
                "level": "FAIL",
                "type": "red_line_missing",
                "skill": skill_name,
                "clause": label,
                "keyword": keyword,
                "msg": f"红线条款缺失: {skill_name} / {label}（未找到关键词 '{keyword}'）",
            })
    return issues


def check_skill(
    skill_name: str,
    skill_block: dict[str, Any],
    base: Path,
    live_counters: dict[tuple[str, str], Any] | None = None,
    red_line_rules: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """检测单个 skill 的漂移"""
    issues: list[dict[str, Any]] = []

    # 1. 检查 SKILL.md 存在性
    skill_md_path = skill_block.get("skill_md_path")
    if skill_md_path and not Path(expand_path(skill_md_path)).exists():
        issues.append({
            "level": "FAIL",
            "type": "skill_md_missing",
            "skill": skill_name,
            "path": skill_md_path,
            "msg": f"SKILL.md 不存在: {skill_md_path}",
        })

    # 2. 检查必读文档
    for doc in skill_block.get("required_docs", []):
        if not check_path_exists(doc["path"], base):
            issues.append({
                "level": "FAIL",
                "type": "doc_missing",
                "skill": skill_name,
                "path": doc["path"],
                "msg": f"必读文档缺失: {doc['path']}",
            })

    # 3. 检查必读代码
    for code in skill_block.get("required_code", []):
        if not check_path_exists(code["path"], base):
            issues.append({
                "level": "FAIL",
                "type": "code_missing",
                "skill": skill_name,
                "path": code["path"],
                "msg": f"必读代码缺失: {code['path']}",
            })

    # 4. 运行时计数器（内部 + 实时对账）
    issues.extend(check_counters(skill_name, skill_block, live_counters))

    # 5. 红线条款关键词抽查（三数据技能）
    issues.extend(check_red_line(skill_name, skill_block, red_line_rules))

    return {
        "skill": skill_name,
        "ok_count": sum(1 for i in issues if i["level"] == "OK"),
        "warn_count": sum(1 for i in issues if i["level"] == "WARN"),
        "fail_count": sum(1 for i in issues if i["level"] == "FAIL"),
        "issues": issues,
    }


def print_text_report(
    results: list[dict[str, Any]],
    manifest: dict[str, Any],
    live_checked: bool,
) -> None:
    """打印人类可读的检测报告"""
    print("=" * 70)
    print("智评理财 Skill 同步漂移检测报告")
    print("=" * 70)
    print(f"检测时间: {datetime.now().isoformat(timespec='seconds')}")
    print(f"KB_ROOT: {KB_ROOT}")
    print(f"Manifest: {MANIFEST_PATH.name}")
    print(f"Manifest 版本: {manifest.get('version', '?')}")
    print(f"Manifest 上次构建: {manifest.get('last_built_at', '?')}")
    print(f"实时运行时对账: {'已启用' if live_checked else '已跳过（--no-live）'}")
    print()

    total_fail = 0
    total_warn = 0

    for r in results:
        skill = r["skill"]
        fail = r["fail_count"]
        warn = r["warn_count"]
        total_fail += fail
        total_warn += warn

        status = "✓ OK" if fail == 0 and warn == 0 else (
            "✗ FAIL" if fail > 0 else "⚠ WARN"
        )
        print(f"[{status}] {skill}  (fail={fail}, warn={warn})")

        for issue in r["issues"]:
            icon = "✗" if issue["level"] == "FAIL" else "⚠"
            print(f"    {icon} [{issue['type']}] {issue['msg']}")

    print()
    print("=" * 70)
    if total_fail == 0 and total_warn == 0:
        print("结果: ✓ OK - 全部路径有效，计数器一致，红线条款齐备")
    elif total_fail == 0:
        print(f"结果: ⚠ WARN - {total_warn} 项需关注（不阻断）")
    else:
        print(f"结果: ✗ FAIL - {total_fail} 项关键缺失，{total_warn} 项需关注")
    print("=" * 70)


def main() -> int:
    parser = argparse.ArgumentParser(description="智评理财 Skill 同步漂移检测")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    parser.add_argument("--strict", action="store_true", help="WARN 也算失败")
    parser.add_argument("--no-live", action="store_true",
                        help="跳过实时运行时对账（仅做 manifest 内部检查）")
    args = parser.parse_args()

    manifest = load_manifest(MANIFEST_PATH)

    live_counters: dict[tuple[str, str], Any] | None = None
    if not args.no_live:
        live_counters = load_live_counters(manifest)

    skills = manifest.get("skills", {})
    red_line_rules = load_red_line_rules(manifest)
    results = []
    for skill_name, skill_block in skills.items():
        results.append(check_skill(skill_name, skill_block, KB_ROOT, live_counters,
                                   red_line_rules))

    # 红线事实源锚点校验（文档新增/删除红线时告警）
    registry_issues = check_red_line_sources(red_line_rules, KB_ROOT)
    if registry_issues:
        results.append({
            "skill": "__red_line_registry__",
            "ok_count": 0,
            "warn_count": sum(1 for i in registry_issues if i["level"] == "WARN"),
            "fail_count": sum(1 for i in registry_issues if i["level"] == "FAIL"),
            "issues": registry_issues,
        })

    total_fail = sum(r["fail_count"] for r in results)
    total_warn = sum(r["warn_count"] for r in results)

    if args.json:
        summary = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "kb_root": str(KB_ROOT),
            "manifest_version": manifest.get("version"),
            "manifest_last_built": manifest.get("last_built_at"),
            "live_checked": live_counters is not None,
            "total_fail": total_fail,
            "total_warn": total_warn,
            "status": "OK" if total_fail == 0 and total_warn == 0 else (
                "FAIL" if total_fail > 0 else "WARN"
            ),
            "results": results,
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print_text_report(results, manifest, live_counters is not None)

    if total_fail > 0:
        return 2
    if total_warn > 0 and args.strict:
        return 2
    if total_warn > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
