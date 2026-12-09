# -*- coding: utf-8 -*-
"""指标计算代码单向同步工具。

权威来源：8、指标计算/最新文档2026_1 （顶层 *.py）
同步目标：scripts/index_calculate

规则：
- 仅处理两侧顶层的 *.py 文件，忽略所有子目录与非代码文件
- 下划线开头的 *.py（调试/临时脚本）一律忽略：不同步、不告警、不参与比对
- 内容不同 / 源新增：先备份目标旧文件，再用源覆盖
- 目标独有：保留不动；仅在 --check 时逐条列出，正常同步时随同步动作一并记录
- --cleanup-ignored：把目标目录里下划线开头的 .py 移入备份目录（一次性清理）
- 纯标准库实现，由 Windows 计划任务调度，不经过 AI，零 token 消耗
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from datetime import datetime
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve()
BASE_DIR = SCRIPT_PATH.parents[2]
SRC_DIR = BASE_DIR / '8、指标计算' / '最新文档2026_1'
DST_DIR = BASE_DIR / 'scripts' / 'index_calculate'
STATE_DIR = BASE_DIR / 'scripts' / '_sync_backup'
BACKUP_ROOT = STATE_DIR / 'index_calculate'
LOG_FILE = STATE_DIR / 'sync_index_calculate.log'

LOG_LINES_KEPT = 2000
IGNORE_PREFIXES = ('_',)
# 2026-09-23 审计：曾出现旧名 `Main_Process_Test.py`（与 `test_main_process.py` 字节级相同的
# 重复副本）被逐时同步反复回流（日志 [2026-09-23 07:56:53] NEW）；已在源版本目录
# `8、指标计算/最新文档2026_1/` 将其更名为 `test_main_process.py`（正本清源），故此处
# 无需再按名排除。


def is_ignored(name: str) -> bool:
    return name.startswith(IGNORE_PREFIXES)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def scan_py(directory: Path) -> dict:
    if not directory.is_dir():
        return {}
    return {
        p.name: p
        for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() == '.py' and not is_ignored(p.name)
    }


def ignored_py(directory: Path) -> list:
    if not directory.is_dir():
        return []
    return sorted(
        p for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() == '.py' and is_ignored(p.name)
    )


def write_log(line: str) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open('a', encoding='utf-8') as f:
        f.write(line + '\n')
    try:
        with LOG_FILE.open('r', encoding='utf-8') as f:
            lines = f.readlines()
        if len(lines) > LOG_LINES_KEPT:
            with LOG_FILE.open('w', encoding='utf-8') as f:
                f.writelines(lines[-LOG_LINES_KEPT:])
    except OSError:
        pass


def emit(message: str, echo: bool = True) -> None:
    line = '[{}] {}'.format(datetime.now().strftime('%Y-%m-%d %H:%M:%S'), message)
    if echo and sys.stdout is not None:
        try:
            print(line)
        except Exception:
            pass
    write_log(line)


def sync(check_only: bool = False, quiet: bool = False, cleanup_ignored: bool = False) -> int:
    if not SRC_DIR.is_dir():
        emit('ERROR 源目录不存在：{}'.format(SRC_DIR))
        return 2
    if not DST_DIR.is_dir():
        emit('ERROR 目标目录不存在：{}'.format(DST_DIR))
        return 2

    src = scan_py(SRC_DIR)
    dst = scan_py(DST_DIR)
    ignored = ignored_py(DST_DIR)
    src_hash = {name: sha256(path) for name, path in src.items()}
    dst_hash = {name: sha256(path) for name, path in dst.items()}

    pending = sorted(
        name
        for name in src_hash
        if name not in dst_hash or src_hash[name] != dst_hash[name]
    )
    target_only = sorted(name for name in dst_hash if name not in src_hash)

    if check_only:
        emit('CHECK 待同步 {} 个，目标独有 {} 个，忽略 {} 个（未写入任何文件）'.format(
            len(pending), len(target_only), len(ignored)))
        for name in pending:
            emit('  {} {}'.format('NEW ' if name not in dst_hash else 'DIFF', name))
        for name in target_only:
            emit('  TARGET_ONLY {}'.format(name))
        for path in ignored:
            emit('  IGNORED    {}'.format(path.name))
        return 0

    removed = []
    removed_dir = None
    if cleanup_ignored and ignored:
        removed_dir = BACKUP_ROOT / ('removed_' + datetime.now().strftime('%Y%m%d_%H%M%S'))
        removed_dir.mkdir(parents=True, exist_ok=True)
        for path in ignored:
            shutil.move(str(path), str(removed_dir / path.name))
            removed.append(path.name)

    if not pending:
        if removed:
            emit('CLEAN 已移除 {} 个忽略文件 -> {}'.format(len(removed), removed_dir))
            for name in removed:
                emit('  REMOVED  {}'.format(name))
        elif not quiet:
            emit('OK 两边一致（源 {} 个 .py，已忽略 {} 个）'.format(len(src_hash), len(ignored)))
        return 0

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = None
    applied = []
    for name in pending:
        existed = name in dst
        if existed:
            if backup_dir is None:
                backup_dir = BACKUP_ROOT / stamp
                backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst[name], backup_dir / name)
        shutil.copy2(src[name], DST_DIR / name)
        applied.append((name, existed))

    if removed:
        emit('CLEAN 已移除 {} 个忽略文件 -> {}'.format(len(removed), removed_dir))
    emit('SYNC 已同步 {} 个 .py，备份目录：{}'.format(
        len(applied), backup_dir if backup_dir else '无（均为新增文件）'))
    for name, existed in applied:
        emit('  {} {}'.format('OVERWRITE' if existed else 'NEW      ', name))
    for name in target_only:
        emit('  TARGET_ONLY {} （保留不动）'.format(name))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description='以 最新文档2026_1 为准，单向同步顶层 .py 到 scripts/index_calculate')
    parser.add_argument('--check', action='store_true', help='仅比对差异，不写入任何文件')
    parser.add_argument('--quiet', action='store_true', help='无差异时不输出（供计划任务静默使用）')
    parser.add_argument('--cleanup-ignored', action='store_true',
                        help='把目标目录里下划线开头的 .py 移入备份目录（一次性清理）')
    args = parser.parse_args(argv)
    return sync(check_only=args.check, quiet=args.quiet, cleanup_ignored=args.cleanup_ignored)


if __name__ == '__main__':
    sys.exit(main())
