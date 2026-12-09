#!/usr/bin/env python
"""本机连接设置；--mode 持久保存，--show 不连接数据库，--init 仅首次询问。"""
import argparse
import importlib.util
import os
from pathlib import Path
import sys

KB_ROOT = Path(__file__).resolve().parents[1]


def load_config():
    spec = importlib.util.spec_from_file_location('connection_config', KB_ROOT / 'scripts/connection_config.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def effective_mode():
    return load_config().resolve_connection(KB_ROOT)['mode']


def show_config(db_key=None):
    config = load_config()
    print(f'本机身份：{config.machine_name(KB_ROOT)}')
    print(f'本机配置：{KB_ROOT / ".db_connection.json"}')
    raw = os.getenv('DB_CONNECT_MODE', '')
    print(f'环境变量 DB_CONNECT_MODE：{raw or "(未设置)"}')
    if raw and raw.strip().upper() not in config.VALID_MODES:
        print('环境变量值无效，已忽略。')
    try:
        local = config.read_local_mode(KB_ROOT)
        print(f'已保存选择：{local or "(未保存)"}')
    except config.ConnectionConfigError as exc:
        print(f'[提示] {exc}')
    result = config.resolve_connection(KB_ROOT)
    print(f'实际生效模式：{result["mode"]}；来源：{result["source"]}')
    if result['source'].startswith('环境变量'):
        print('环境变量临时覆盖本机选择；未自动写入本机配置。')
    if db_key:
        print(f'连接方式对所有支持双地址的库生效；查看库：{db_key}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('IP', 'OPENVPN'), help='保存本机选择，不修改共享代码')
    parser.add_argument('--init', action='store_true', help='保留已有配置或引导首次选择')
    parser.add_argument('--show', action='store_true', help='显示模式及来源，不连接数据库')
    parser.add_argument('--db', help='兼容旧参数；模式统一作用于所有双地址库')
    parser.add_argument('--env', action='store_true', help='兼容旧参数；仅覆盖当前工具进程环境')
    args = parser.parse_args()
    if args.env and not args.mode:
        parser.error('--env 必须与 --mode 一起使用')
    config = load_config()
    try:
        if args.mode:
            config.save_mode(KB_ROOT, args.mode)
            print(f'[OK] 已保存本机连接方式：{args.mode}（新进程生效）')
            if args.env:
                os.environ['DB_CONNECT_MODE'] = args.mode
                print('--env 仅设置当前工具进程，不修改系统环境变量。')
        elif args.init:
            config.initialize(KB_ROOT)
        show_config(args.db)
        return 0
    except (config.ConnectionConfigError, OSError) as exc:
        print(f'[提示] {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
