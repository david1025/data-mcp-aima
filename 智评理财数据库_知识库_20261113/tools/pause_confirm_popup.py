#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""暂停 / 恢复 cyd-interactive-confirm 确认弹窗（跨机一键执行）。

用途
----
用户要求"保留技能文件，但暂停运行，且 zhiping-data-export 不再调用"。
本脚本把三处改动做成幂等操作，可在任意一台装有 Trae CN 的电脑上直接执行：

  1. %USERPROFILE%\\.trae-cn\\skill-config.json
     把 cyd-interactive-confirm 加入 disabledSkills（技能文件保留，平台不加载）。
  2. %USERPROFILE%\\.agents\\skills\\zhiping-data-export\\SKILL.md
     在文首插入"确认渠道暂停声明"块（带 PAUSE-CONFIRM 标记，便于回滚）。
  3. <知识库>/.trae/rules/project_rules.md
     把"必须走弹窗"的条款改为"弹窗或对话内逐项确认"，保持 source='user' 与门禁不变。

用法
----
  python tools\\pause_confirm_popup.py --mode apply      # 暂停（默认）
  python tools\\pause_confirm_popup.py --mode verify     # 只检查状态
  python tools\\pause_confirm_popup.py --mode rollback   # 恢复原状
  可选：--dry-run 只打印计划不写盘；--kb-root 指定知识库根目录（默认读 ZHIPING_KB_ROOT）。

说明
----
* 所有改动前自动备份为 <文件名>.bak_时间戳，回滚不依赖备份（按标记反向操作）。
* 只改确认"渠道"，不放宽 source='user' / require_user_source=True 门禁。
* 纯标准库，无需 pip 安装。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

SKILL_NAME = "cyd-interactive-confirm"
DEFAULT_KB_ROOT = r"E:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库"

# SKILL.md 插入块（与 PAUSE_CONFIRM 标记成对出现，便于回滚）
PAUSE_BLOCK = """<!-- PAUSE-CONFIRM:BEGIN（由 tools/pause_confirm_popup.py 写入，勿手工删除标记） -->
> **确认渠道暂停声明（2026-11-05 起生效，恢复时间由用户另行通知）**
> 用户要求**保留** `cyd-interactive-confirm` 技能但**暂停运行**（该技能已加入本机 `skill-config.json` 的 `disabledSkills`）。
> 暂停期内，本技能的所有"确认弹窗"环节改为 **AI 在对话中逐项提问、由用户逐字作答**：
> - **不再执行** `zhiping_adapter.py prepare/run`、`launch_confirm.py run/resume/follow-up` 等弹窗命令；
> - 纪律**完全不变**：必填项逐项确认、不得自行推断/跳过、每题给出全部选项（≥2）并含"其他（自行输入）"、默认项标"（默认推荐）"、最终汇总确认后再执行；
> - 用户答案仍**逐字**注册，仍以 `source='user'`（在 `user_confirmation_context()` 内）写回，调用入口仍传 `require_user_source=True`；
>   禁止因暂停弹窗而改用 `source='batch'` 或放宽门禁；
> - 发现答案矛盾/漏项时，直接在对话中追加一轮提问，不得自行裁决；
> - 本声明优先于下文一切"必须使用弹窗/必须运行 launch_confirm"的表述。
> **恢复方式**：从 `skill-config.json` 的 `disabledSkills` 移除该技能，并删除本声明块。
<!-- PAUSE-CONFIRM:END -->"""

ANCHORS = [
    "## 0. 前置条件（首次使用必做）",
    "## 0. 前置条件",
]

# project_rules.md 的两组精确替换：(原文, 暂停期文本)
RULES_PAIRS = [
    (
        "第一节第2条（必须用户确认）",
        """2. **必须用户确认**：本次任务的必填确认项是否由我**通过 `cyd-interactive-confirm` 本机确认弹窗逐项**向用户确认（AskUserQuestion 已下线，历史文档中的该措辞一律指此弹窗渠道；右下角小窗一屏全量、末位"其他（自行输入）"、最终确认后发现矛盾必须走 follow-up 追加窗，不得自行裁决），
   并以 `source='user'`（在 `user_confirmation_context()` 内 `register_confirmed_with_value(..., source='user')`）写回？
   严禁脚本以 `source='batch'` 预置批量绕过。对交互式单任务导出，调用入口传 `require_user_source=True`。""",
        """2. **必须用户确认**：本次任务的必填确认项是否由我**通过用户确认渠道逐项**向用户确认，且答案由用户逐字给出？
   - **默认渠道**：`cyd-interactive-confirm` 本机确认弹窗（一屏全量、末位"其他（自行输入）"、最终确认后发现矛盾走 follow-up 追加窗）；
   - **暂停渠道（2026-11-05 起）**：该技能已加入 `~/.trae-cn/skill-config.json` 的 `disabledSkills`，本期改为**对话内逐项提问**，纪律不变（每题给全部选项≥2、含"其他（自行输入）"、不过滤不推断、矛盾追加一轮，不得自行裁决）；
   - 无论哪个渠道，均须以 `source='user'`（在 `user_confirmation_context()` 内 `register_confirmed_with_value(..., source='user')`）写回。
   严禁脚本以 `source='batch'` 预置批量绕过。对交互式单任务导出，调用入口传 `require_user_source=True`。""",
    ),
    (
        "第二节第1条（source='user' 来源）",
        """- 只有真正经 `cyd-interactive-confirm` 确认弹窗（含 follow-up 追加窗）由用户主动作出的选择，才允许 `source='user'`；
  `user_confirmation_context()` 外以 `source='user'` 注册会被 `ConfirmationSourceForbiddenError` 阻断。
  弹窗答案必须来自 answers.json 逐字注册，不得由脚本编造或代选。""",
        """- 只有真正由用户在确认渠道主动作出的选择，才允许 `source='user'`：默认渠道为 `cyd-interactive-confirm` 弹窗（含 follow-up 追加窗，答案来自 answers.json 逐字注册）；暂停期内为对话内逐项问答（答案来自用户原文逐字注册）。
  `user_confirmation_context()` 外以 `source='user'` 注册会被 `ConfirmationSourceForbiddenError` 阻断。
  无论哪个渠道，答案均不得由脚本编造或代选；暂停弹窗**不等于**放宽来源校验。""",
    ),
]

STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")


class Reporter:
    """统一输出与失败计数。"""

    def __init__(self) -> None:
        self.failed = 0
        self.changed = 0

    def ok(self, msg: str) -> None:
        print(f"[OK]   {msg}")

    def skip(self, msg: str) -> None:
        print(f"[SKIP] {msg}")

    def warn(self, msg: str) -> None:
        print(f"[WARN] {msg}")

    def fail(self, msg: str) -> None:
        self.failed += 1
        print(f"[FAIL] {msg}")


REPORT = Reporter()


def read_text(path: Path) -> tuple[str, bool, str]:
    """读取文本，返回 (内容, 是否有 BOM, 换行符)。"""
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig" if has_bom else "utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text, has_bom, newline


def write_text(path: Path, text: str, has_bom: bool) -> None:
    """按原编码（UTF-8，可选 BOM）写回。"""
    data = text.encode("utf-8")
    if has_bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)


def backup(path: Path) -> Path | None:
    """改动前备份，返回备份路径。"""
    if not path.exists():
        return None
    dst = path.with_name(f"{path.name}.bak_{STAMP}")
    shutil.copy2(path, dst)
    print(f"       备份 -> {dst}")
    return dst


def apply_skill_config(path: Path, mode: str, dry_run: bool) -> None:
    """处理 skill-config.json 的 disabledSkills。"""
    if not path.exists():
        REPORT.fail(f"找不到 {path}（Trae CN 未安装或路径不同，可用 --skill-config 指定）")
        return

    text, has_bom, _ = read_text(path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        REPORT.fail(f"{path} 不是合法 JSON：{exc}")
        return

    disabled = list(data.get("disabledSkills") or [])
    present = SKILL_NAME in disabled

    if mode == "apply":
        if present:
            REPORT.skip(f"skill-config 已禁用 {SKILL_NAME}")
            return
        if dry_run:
            print(f"[DRY]  将在 {path} 的 disabledSkills 增加 {SKILL_NAME}")
            return
        backup(path)
        disabled.append(SKILL_NAME)
        data["disabledSkills"] = disabled
        write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n", has_bom)
        REPORT.changed += 1
        REPORT.ok(f"skill-config 已禁用 {SKILL_NAME}")

    elif mode == "rollback":
        if not present:
            REPORT.skip(f"skill-config 未禁用 {SKILL_NAME}，无需恢复")
            return
        if dry_run:
            print(f"[DRY]  将从 {path} 的 disabledSkills 移除 {SKILL_NAME}")
            return
        backup(path)
        data["disabledSkills"] = [x for x in disabled if x != SKILL_NAME]
        write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n", has_bom)
        REPORT.changed += 1
        REPORT.ok(f"skill-config 已恢复 {SKILL_NAME}")

    else:  # verify
        if present:
            REPORT.ok(f"skill-config：{SKILL_NAME} 已禁用")
        else:
            REPORT.fail(f"skill-config：{SKILL_NAME} 未禁用")


def apply_skill_md(path: Path, mode: str, dry_run: bool) -> None:
    """处理 zhiping-data-export/SKILL.md 的暂停声明块。"""
    if not path.exists():
        REPORT.fail(f"找不到 {path}（技能未安装或路径不同，可用 --skill-md 指定）")
        return

    text, has_bom, newline = read_text(path)
    has_marker = "PAUSE-CONFIRM:BEGIN" in text
    # 只认声明块标题，避免把正文里的"详见文首'确认渠道暂停声明'"误判为已插入
    has_legacy = "确认渠道暂停声明（2026-11-05 起生效" in text

    if mode == "apply":
        if has_marker:
            REPORT.skip("SKILL.md 已存在暂停声明（含标记）")
            return
        if has_legacy:
            REPORT.warn("SKILL.md 已存在手工版暂停声明（无标记），跳过；回滚需手工删除")
            return

        anchor = next((a for a in ANCHORS if a in text), None)
        if anchor is None:
            REPORT.fail("SKILL.md 未找到插入锚点 '## 0. 前置条件'，请手工在文首插入暂停声明块")
            return
        if dry_run:
            print(f"[DRY]  将在 {path} 的 '{anchor}' 前插入暂停声明块")
            return
        backup(path)
        block = PAUSE_BLOCK.replace("\n", newline)
        text = text.replace(anchor, f"{block}{newline}{newline}{anchor}", 1)
        write_text(path, text, has_bom)
        REPORT.changed += 1
        REPORT.ok("SKILL.md 已插入暂停声明块")

    elif mode == "rollback":
        if has_marker:
            if dry_run:
                print(f"[DRY]  将从 {path} 删除 PAUSE-CONFIRM 标记块")
                return
            backup(path)
            pattern = re.compile(
                r"\n?<!-- PAUSE-CONFIRM:BEGIN.*?<!-- PAUSE-CONFIRM:END -->[ \t]*\r?\n?",
                re.S,
            )
            text = pattern.sub(newline, text, count=1)
            write_text(path, text, has_bom)
            REPORT.changed += 1
            REPORT.ok("SKILL.md 已删除暂停声明块")
        elif has_legacy:
            REPORT.fail("SKILL.md 存在手工版暂停声明（无标记），请手工删除后再执行 verify")
        else:
            REPORT.skip("SKILL.md 无暂停声明，无需恢复")

    else:  # verify
        if has_marker:
            REPORT.ok("SKILL.md：暂停声明块已存在（含标记）")
        elif has_legacy:
            REPORT.warn("SKILL.md：存在手工版暂停声明（无标记），状态有效但回滚需手工")
        else:
            REPORT.fail("SKILL.md：未找到暂停声明")


def apply_rules(path: Path, mode: str, dry_run: bool) -> None:
    """处理 project_rules.md 的两组条款替换。"""
    if not path.exists():
        REPORT.fail(f"找不到 {path}（知识库路径不对？可用 --kb-root 指定）")
        return

    text, has_bom, newline = read_text(path)
    original = text

    def nl(s: str) -> str:
        return s.replace("\n", newline)

    if mode == "apply":
        for label, old, new in RULES_PAIRS:
            old_n, new_n = nl(old), nl(new)
            if new_n in text:
                REPORT.skip(f"规则已更新：{label}")
            elif old_n in text:
                if dry_run:
                    print(f"[DRY]  将替换规则段落：{label}")
                else:
                    text = text.replace(old_n, new_n, 1)
                    REPORT.ok(f"规则已替换：{label}")
                    REPORT.changed += 1
            else:
                REPORT.warn(f"规则段落未匹配（可能版本不同）：{label}，请手工核对")

    elif mode == "rollback":
        for label, old, new in RULES_PAIRS:
            old_n, new_n = nl(old), nl(new)
            if old_n in text:
                REPORT.skip(f"规则已是原文：{label}")
            elif new_n in text:
                if dry_run:
                    print(f"[DRY]  将还原规则段落：{label}")
                else:
                    text = text.replace(new_n, old_n, 1)
                    REPORT.ok(f"规则已还原：{label}")
                    REPORT.changed += 1
            else:
                REPORT.warn(f"规则段落未匹配（可能版本不同）：{label}，请手工核对")

    else:  # verify
        for label, old, new in RULES_PAIRS:
            old_n, new_n = nl(old), nl(new)
            if new_n in text and old_n not in text:
                REPORT.ok(f"规则：{label} 已切换暂停渠道")
            elif old_n in text:
                REPORT.fail(f"规则：{label} 仍为弹窗强制原文")
            else:
                REPORT.warn(f"规则：{label} 未匹配，请手工核对")

    # 有实际替换才落盘（apply / rollback 共用）
    if mode in ("apply", "rollback") and text != original and not dry_run:
        backup(path)
        write_text(path, text, has_bom)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="暂停/恢复 cyd-interactive-confirm 确认弹窗（跨机一键执行）"
    )
    parser.add_argument("--mode", choices=["apply", "rollback", "verify"], default="apply",
                        help="apply=暂停（默认），rollback=恢复，verify=只检查")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不写盘")
    parser.add_argument("--kb-root", default=None, help="知识库根目录（默认读 ZHIPING_KB_ROOT）")
    parser.add_argument("--skill-config", default=None, help="覆盖 skill-config.json 路径")
    parser.add_argument("--skill-md", default=None, help="覆盖 zhiping-data-export/SKILL.md 路径")
    args = parser.parse_args()

    home = Path(os.environ.get("USERPROFILE") or Path.home())
    skill_config = Path(args.skill_config) if args.skill_config else home / ".trae-cn" / "skill-config.json"
    skill_md = (
        Path(args.skill_md)
        if args.skill_md
        else home / ".agents" / "skills" / "zhiping-data-export" / "SKILL.md"
    )
    kb_root = Path(args.kb_root or os.environ.get("ZHIPING_KB_ROOT") or DEFAULT_KB_ROOT)
    rules = kb_root / ".trae" / "rules" / "project_rules.md"

    print("=" * 68)
    print(f"cyd-interactive-confirm 暂停工具 | 模式={args.mode} | dry_run={args.dry_run}")
    print(f"时间戳={STAMP}")
    print("=" * 68)
    print(f"目标1 skill-config : {skill_config}")
    print(f"目标2 SKILL.md     : {skill_md}")
    print(f"目标3 project_rules: {rules}")
    print("-" * 68)

    apply_skill_config(skill_config, args.mode, args.dry_run)
    apply_skill_md(skill_md, args.mode, args.dry_run)
    apply_rules(rules, args.mode, args.dry_run)

    print("-" * 68)
    if REPORT.failed:
        print(f"完成：失败 {REPORT.failed} 项，变更 {REPORT.changed} 处。请按上面的 [FAIL]/[WARN] 处理。")
        return 1
    print(f"完成：全部通过，变更 {REPORT.changed} 处。")
    if args.mode == "apply" and not args.dry_run:
        print("下一步：在 Trae 中按 Ctrl+Shift+P -> Reload Window，使技能列表刷新。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
