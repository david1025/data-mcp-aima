#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
cleanup_logs - 自动清理过期日志脚本

版本: v1.0
创建日期: 2026-07-03
最后更新: 2026-07-03
修订历史:
  v1.0 (2026-07-03): 初始版本

功能：
  - 扫描 scripts/日志/ 目录
  - 删除/归档 N 天前的日志文件
  - 默认 30 天前的日志移到 _archive 子目录
  - 90 天前的日志彻底删除

使用：
    python scripts/cleanup_logs.py
    python scripts/cleanup_logs.py --archive-days 30 --delete-days 90
    python scripts/cleanup_logs.py --dry-run  # 只打印不执行
"""

import os
import sys
import argparse
import time
import shutil
from datetime import datetime

import kb_path  # 统一 sys.path 模板

__version__ = '1.0.0'


def cleanup_logs(
    log_dir: str = None,
    archive_days: int = 30,
    delete_days: int = 90,
    dry_run: bool = False,
) -> dict:
    """
    清理日志文件

    Args:
        log_dir: 日志目录（默认 scripts/日志/）
        archive_days: 超过 N 天移到 _archive 子目录
        delete_days: 超过 N 天彻底删除
        dry_run: 只打印不执行

    Returns:
        dict: 统计信息
    """
    if log_dir is None:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        log_dir = os.path.join(script_dir, '日志')

    if not os.path.exists(log_dir):
        print(f'⚠️  日志目录不存在: {log_dir}')
        return {'archived': 0, 'deleted': 0, 'kept': 0}

    archive_dir = os.path.join(log_dir, '_archive')
    now = time.time()
    stats = {'archived': 0, 'deleted': 0, 'kept': 0}

    print(f'日志目录: {log_dir}')
    print(f'归档阈值: {archive_days} 天前')
    print(f'删除阈值: {delete_days} 天前')
    print(f'模式: {"预览" if dry_run else "执行"}')
    print()

    for filename in os.listdir(log_dir):
        filepath = os.path.join(log_dir, filename)

        if not os.path.isfile(filepath):
            continue
        if filename.startswith('.') or filename == '_archive':
            continue

        file_age_days = (now - os.path.getmtime(filepath)) / 86400

        if file_age_days > delete_days:
            action = f'删除 ({file_age_days:.0f} 天前)'
            if not dry_run:
                os.remove(filepath)
                stats['deleted'] += 1
            else:
                stats['deleted'] += 1
        elif file_age_days > archive_days:
            action = f'归档 ({file_age_days:.0f} 天前)'
            if not dry_run:
                if not os.path.exists(archive_dir):
                    os.makedirs(archive_dir)
                shutil.move(filepath, os.path.join(archive_dir, filename))
                stats['archived'] += 1
            else:
                stats['archived'] += 1
        else:
            action = f'保留 ({file_age_days:.0f} 天前)'
            stats['kept'] += 1

        print(f'  {action}: {filename}')

    print()
    print(f'统计: 归档 {stats["archived"]} 个，删除 {stats["deleted"]} 个，保留 {stats["kept"]} 个')
    return stats


def main():
    parser = argparse.ArgumentParser(
        description='清理 scripts/日志/ 目录的过期文件'
    )
    parser.add_argument(
        '--log-dir',
        default=None,
        help='日志目录路径（默认 scripts/日志/）'
    )
    parser.add_argument(
        '--archive-days',
        type=int,
        default=30,
        help='归档阈值（天），默认 30'
    )
    parser.add_argument(
        '--delete-days',
        type=int,
        default=90,
        help='删除阈值（天），默认 90'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='只打印不执行'
    )
    args = parser.parse_args()

    cleanup_logs(
        log_dir=args.log_dir,
        archive_days=args.archive_days,
        delete_days=args.delete_days,
        dry_run=args.dry_run,
    )


if __name__ == '__main__':
    main()
