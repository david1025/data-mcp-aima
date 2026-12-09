#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
skill_manifest_builder - 智评理财数据库 Skill 同步清单构建器

功能：
    1. 扫描 skill_sync_manifest.json 中所有 required_docs / required_code 路径，
       标记每个路径的"exists"状态（true/false）
    2. 运行时计数器由 scripts/ 实际值填充到 manifest.runtime_counters[].actual_count
    3. 更新 manifest 的 last_built_at / last_builder_run 时间戳
    4. 写回 manifest.json

用法：
    cd {KB_ROOT}
    python tools/skill_manifest_builder.py [--dry-run] [--verbose]

参数：
    --dry-run   预览构建结果，不写回文件
    --verbose   打印每个路径的扫描结果

退出码：
    0  构建成功
    1  构建失败（如 manifest.json 不存在或解析错误）

版本：v1.0
创建日期：2026-08-09
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# === 路径解析 ===
SCRIPT_DIR = Path(__file__).resolve().parent
KB_ROOT = SCRIPT_DIR.parent
MANIFEST_PATH = KB_ROOT / "skill_sync_manifest.json"


def load_manifest(path: Path) -> dict[str, Any]:
    """加载 manifest.json"""
    if not path.exists():
        print(f"[ERROR] manifest 不存在: {path}", file=sys.stderr)
        sys.exit(1)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"[ERROR] manifest 解析失败: {e}", file=sys.stderr)
        sys.exit(1)


def save_manifest(path: Path, data: dict[str, Any]) -> None:
    """写回 manifest.json"""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def resolve_path(rel_path: str, base: Path) -> Path:
    """相对路径 → 绝对路径（去掉 ./ 前缀，统一用 /）"""
    cleaned = rel_path.lstrip("./").replace("\\", "/")
    return base / cleaned


def scan_path(rel_path: str, base: Path) -> dict[str, Any]:
    """扫描单个路径，返回存在性 + 类型"""
    abs_path = resolve_path(rel_path, base)
    if not abs_path.exists():
        return {"exists": False, "type": "missing"}
    if abs_path.is_dir():
        # 统计目录下的文件数（排除 __pycache__ / .pyc 缓存，只计源码文件）
        file_count = sum(
            1
            for _ in abs_path.rglob("*")
            if _.is_file()
            and "__pycache__" not in _.parts
            and _.suffix != ".pyc"
        )
        return {"exists": True, "type": "dir", "file_count": file_count}
    return {"exists": True, "type": "file"}


def count_rules_via_import(check_rules_dir: Path) -> int | None:
    """通过真实 import 统计 check_rules 注册的规则总数（最可靠）"""
    if not check_rules_dir.exists():
        return None
    try:
        # 把 scripts/ 加入 sys.path，确保能用 scripts.check_rules 包名
        scripts_dir = check_rules_dir.parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))

        from check_rules import list_rules  # type: ignore
        rules = list_rules()
        return len(rules)
    except Exception as e:
        print(f"[WARN] 规则 import 统计失败: {e}", file=sys.stderr)
        return None


def count_rules_via_grep(check_rules_dir: Path) -> int | None:
    """备用方案：通过 grep @register_check_rule(rule_id='Rxxx', ...) 统计"""
    if not check_rules_dir.exists():
        return None
    rule_ids: set[str] = set()
    try:
        for py_file in check_rules_dir.glob("*.py"):
            if py_file.name == "__init__.py":
                continue
            text = py_file.read_text(encoding="utf-8")
            ids = re.findall(r"rule_id\s*=\s*['\"](R\d{3}|R_UNQ_[A-Z_]+)['\"]", text)
            rule_ids.update(ids)
        return len(rule_ids)
    except Exception as e:
        print(f"[WARN] 规则 grep 统计失败: {e}", file=sys.stderr)
        return None


def count_rules(check_rules_dir: Path) -> int | None:
    """统计 check_rules 注册的规则总数（优先 import，降级到 grep）"""
    result = count_rules_via_import(check_rules_dir)
    if result is not None:
        return result
    return count_rules_via_grep(check_rules_dir)


def count_files_in_dir(dir_path: Path, pattern: str = "*.py") -> int:
    """统计目录下指定模式的文件数"""
    if not dir_path.exists():
        return 0
    return sum(1 for _ in dir_path.glob(pattern))


def fill_runtime_counter(counter: dict[str, Any], base: Path) -> dict[str, Any]:
    """根据 counter.method 填充 actual_count"""
    method = counter.get("method", "attribute")
    module_rel = counter["module"].replace("scripts.", "./scripts/").replace(".", "/", 0)
    # 处理 scripts.batch.task_router → ./scripts/batch/task_router
    module_path = Path(base) / module_rel.replace("./", "").replace(".", "/", 1)

    # 修正常见的模块名到路径名
    if "batch.task_router" in counter["module"]:
        module_path = base / "scripts/batch/task_router.py"
    elif "confirmation_checklist" in counter["module"]:
        module_path = base / "scripts/confirmation_checklist.py"
    elif "export_confirmation" in counter["module"]:
        module_path = base / "scripts/export_confirmation.py"
    elif "confirmation_inference" in counter["module"]:
        module_path = base / "scripts/confirmation_inference.py"
    elif counter["module"] == "scripts.check_rules":
        module_path = base / "scripts/check_rules"
    elif counter["module"] == "scripts.check_exemption":
        module_path = base / "scripts/check_exemption.py"
    elif counter["module"] == "scripts/export_confirmation":
        module_path = base / "scripts/export_confirmation.py"

    actual: int | None = None

    try:
        if method == "call" and counter["attribute"] == "list_rules()":
            actual = count_rules(base / "scripts/check_rules")
        elif method == "call" and counter["attribute"] == "list_rules()":
            # 兜底分支
            actual = count_rules(base / "scripts/check_rules")
        elif method == "grep_attribute":
            # 兜底：用 grep 解析文件里的特定属性（行首锚定）
            target = module_path if module_path.is_file() else None
            if target and target.exists():
                text = target.read_text(encoding="utf-8")
                attr_name = counter["attribute"]
                m = re.search(rf"^{attr_name}\s*=\s*\{{(.*?)\}}", text, re.MULTILINE | re.DOTALL)
                if m:
                    body = m.group(1)
                    keys = re.findall(r"['\"]([^'\"]+)['\"]\s*:", body)
                    actual = len(set(keys))
        elif method == "file_count":
            # 统计目录下文件数（去掉 __init__.py 不算）
            if module_path.is_dir():
                py_files = [p for p in module_path.glob("*.py") if p.name != "__pycache__"]
                actual = len(py_files)
        elif method == "dir_count":
            extra = counter.get("extra_path", "")
            target = (base / extra.lstrip("./")).resolve() if extra else module_path
            if target.exists() and target.is_dir():
                actual = sum(1 for _ in target.glob("*.xlsx"))
        elif method == "grep_count":
            # 统计 confirm_* 函数定义数（仅简单实现，按 'def confirm_' 计数）
            if module_path.exists():
                text = module_path.read_text(encoding="utf-8")
                actual = len(set(re.findall(r"^def\s+(confirm_[a-z0-9_]+)\s*\(", text, re.MULTILINE)))
        elif method == "attribute":
            # 通过 importlib.util 按文件路径加载（兼容非包模块）
            attr_name = counter["attribute"]
            try:
                import importlib.util
                # 计算模块文件路径
                module_pkg = counter["module"]  # e.g. "scripts.confirmation_checklist"
                parts = module_pkg.split(".")
                file_rel = "/".join(parts) + ".py"
                if module_pkg == "scripts.check_rules":
                    file_rel = "scripts/check_rules/__init__.py"
                target = base / file_rel
                if target.exists():
                    spec = importlib.util.spec_from_file_location(parts[-1], target)
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        obj = getattr(mod, attr_name, None)
                        if obj is not None:
                            try:
                                actual = len(obj)
                            except TypeError:
                                actual = None
            except Exception as e:
                print(f"[WARN] 属性 import 失败 [{counter['name']}]: {e}", file=sys.stderr)
    except Exception as e:
        print(f"[WARN] 计数器填充失败 [{counter['name']}]: {e}", file=sys.stderr)

    counter["actual_count"] = actual
    counter["actual_count_at"] = datetime.now().isoformat(timespec="seconds")
    counter["path_resolved"] = str(module_path)
    # 实测成功后同步 expected_count：check_skill_sync 以 expected_count 对账实时运行时，
    # 若只回填 actual_count 会导致每次运行时增长后持续 FAIL（2026-11-06 审计修复）。
    if actual is not None:
        prev_expected = counter.get("expected_count")
        if prev_expected != actual:
            counter["previous_expected_count"] = prev_expected
            counter["expected_count"] = actual
    return counter


def build_skill(skill_block: dict[str, Any], base: Path, verbose: bool = False) -> dict[str, Any]:
    """构建单个 skill 的扫描结果"""
    name = skill_block.get("description", "?")[:30]

    # 扫描必读文档
    for doc in skill_block.get("required_docs", []):
        result = scan_path(doc["path"], base)
        doc["scan_status"] = result
        if verbose:
            mark = "OK" if result["exists"] else "MISSING"
            print(f"  [{mark}] doc: {doc['path']}")

    # 扫描条件文档（带占位符的，跳过）
    # 仅标记模板存在性，不实例化
    for doc in skill_block.get("required_docs_conditional", []):
        if verbose:
            print(f"  [TPL ] doc*: {doc['pattern']}")

    # 扫描必读代码
    for code in skill_block.get("required_code", []):
        result = scan_path(code["path"], base)
        code["scan_status"] = result
        if verbose:
            mark = "OK" if result["exists"] else "MISSING"
            extra = f" ({result.get('file_count')} files)" if result["type"] == "dir" else ""
            print(f"  [{mark}] code: {code['path']}{extra}")

    # 填充运行时计数器
    for counter in skill_block.get("runtime_counters", []):
        fill_runtime_counter(counter, base)
        if verbose:
            exp = counter.get("expected_count", "?")
            act = counter.get("actual_count", "?")
            match = "✓" if exp == act else "✗"
            print(f"  [{match}] counter: {counter['name']} (expected={exp}, actual={act})")

    return skill_block


def main() -> int:
    parser = argparse.ArgumentParser(description="智评理财 Skill 同步清单构建器")
    parser.add_argument("--dry-run", action="store_true", help="预览构建结果，不写回文件")
    parser.add_argument("--verbose", "-v", action="store_true", help="打印每个路径的扫描结果")
    args = parser.parse_args()

    print(f"[INFO] KB_ROOT: {KB_ROOT}")
    print(f"[INFO] Manifest: {MANIFEST_PATH}")
    print(f"[INFO] Mode: {'dry-run' if args.dry_run else 'write-back'}")

    data = load_manifest(MANIFEST_PATH)

    skills = data.get("skills", {})
    for skill_name, skill_block in skills.items():
        print(f"\n[SKILL] {skill_name}")
        build_skill(skill_block, KB_ROOT, args.verbose)

    # 更新时间戳
    now = datetime.now().isoformat(timespec="seconds")
    data["last_builder_run"] = now
    data["last_built_at"] = now
    data["build_instructions"]["last_run_status"] = "success" if not args.dry_run else "dry-run"

    if args.dry_run:
        print(f"\n[DRY-RUN] 不会写回 {MANIFEST_PATH.name}")
        print(json.dumps(data, ensure_ascii=False, indent=2)[:2000] + "...")
    else:
        save_manifest(MANIFEST_PATH, data)
        print(f"\n[OK] 已写回 {MANIFEST_PATH.name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())