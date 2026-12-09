"""本机连接选择：不连接数据库，不读取凭据，配置不随 Git 或交付包传播。"""
import json
import os
from pathlib import Path
import socket
import tempfile

VALID_MODES = ('OPENVPN', 'IP')
MACHINE_MODE_MAP = {
    '世轩的电脑': 'IP', '世轩电脑': 'IP', '旧电脑': 'IP',
    '崔彦达的电脑': 'IP', '中电脑': 'OPENVPN', '服务器': 'OPENVPN',
}
KB_ROOT = Path(__file__).resolve().parents[1]


class ConnectionConfigError(ValueError):
    pass


def machine_name(root=KB_ROOT):
    path = Path(root) / '.pc_name'
    try:
        return (path.read_text(encoding='utf-8-sig').strip() if path.exists() else '') or socket.gethostname().strip()
    except (OSError, UnicodeError) as exc:
        raise ConnectionConfigError(f'本机身份读取失败：{path}；请修复该文件。') from exc


def read_local_mode(root=KB_ROOT):
    path = Path(root) / '.db_connection.json'
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict) or type(data.get('version')) is not int or data['version'] != 1 or data.get('mode') not in VALID_MODES:
            raise ValueError('版本或连接模式无效')
        return data['mode']
    except (OSError, UnicodeError, ValueError) as exc:
        raise ConnectionConfigError(f'本机连接配置损坏或无效：{path}；请明确选择后运行 tools/setup_connection.py --mode IP 或 --mode OPENVPN 修复。') from exc


def resolve_connection(root=KB_ROOT, environ=None):
    env = os.environ if environ is None else environ
    raw = env.get('DB_CONNECT_MODE', '').strip()
    mode = raw.upper()
    if mode in VALID_MODES:
        return {'mode': mode, 'source': '环境变量 DB_CONNECT_MODE'}
    local = read_local_mode(root)
    if local:
        return {'mode': local, 'source': '本机配置'}
    mode = MACHINE_MODE_MAP.get(machine_name(root))
    if mode:
        return {'mode': mode, 'source': '机器身份默认规则'}
    raise ConnectionConfigError('请先选择数据库连接方式：白名单（IP）或 VPN（OPENVPN）。运行 tools/setup_connection.py --init；不会自动探测或切换网络。')


def save_mode(root, mode):
    if mode not in VALID_MODES:
        raise ConnectionConfigError('连接模式必须是 IP 或 OPENVPN。')
    target = Path(root) / '.db_connection.json'
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent, prefix='.db_connection.', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump({'version': 1, 'mode': mode}, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        os.replace(temporary, target)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def initialize(root=KB_ROOT, environ=None):
    local = read_local_mode(root)
    if local:
        print(f'已配置 {local}，保留本机选择。')
        return local
    known = MACHINE_MODE_MAP.get(machine_name(root))
    if known:
        save_mode(root, known)
        print(f'按已知机器身份保存 {known}。')
        return known
    print('首次使用请选择：IP = 白名单（确认公网 IP 已获授权）；OPENVPN = VPN（先建立 VPN 连接）。')
    while True:
        try:
            mode = input('使用白名单还是 VPN？请输入 IP 或 OPENVPN：').strip().upper()
        except (EOFError, KeyboardInterrupt) as exc:
            raise ConnectionConfigError('未完成选择；请由用户明确选择后再初始化。') from exc
        mode = {'白名单': 'IP', 'VPN': 'OPENVPN'}.get(mode, mode)
        if mode in VALID_MODES:
            save_mode(root, mode)
            return mode
        print('请输入 IP 或 OPENVPN；没有默认选择。')
