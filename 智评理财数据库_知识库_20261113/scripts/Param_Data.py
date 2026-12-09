"""

本模块用于存储相关的参数
1、产品类型集合
2、数据库连接参数

修订历史：
  v1.3 (2026-10-10)：本机连接配置持久化，未知用户必须首次选择；按文件路径加载兼容。
  v1.1 (2026-09-17)：① 兜底连接模式取值与注释对齐（'IP' -> 'OPENVPN'）；
                     ② MACHINE_MODE_MAP 新增"崔彦达的电脑"身份（OPENVPN）
  v1.2 (2026-09-20)：MACHINE_MODE_MAP["崔彦达的电脑"] 由 'OPENVPN' 修正为 **'IP'**——
                     2026-09-20 连库实核复测：该机公网 opc-* 端点 TCP 3306 可达（0.2s 建连），
                     内网 pc-* 不可达（错误码 2003、重试约 34s），与 v1.1 记录相反；
                     按铁律①「数据库实况为最终事实源」以实况为准（配套本机 .pc_name 落地）
  v1.0：初版

"""
import os

# ============================================================
# 从系统环境变量读取（变量名大写，约定俗成）
#   密码: LH_DC_WEALTH_INVESTMENT_PASSWORD / LH_DC_TRUST_PASSWORD
#   账号: LH_DC_WEALTH_INVESTMENT_ACCOUNT / LH_DC_TRUST_ACCOUNT
# 未设置时仅打印提醒，不中断执行（连接时会失败，但代码可正常导入）
# ============================================================


def _get_env(name: str, desc: str) -> str:
    """读取环境变量；未设置时打印提醒并返回空字符串（不抛异常）"""
    val = os.getenv(name, '')
    if not val:
        print(f'[提醒] 环境变量 {name} 未设置（{desc}），相关数据库连接将不可用。')
    return val


# 基础库/录入库/计算库/爬虫库 共用密码
_LH_PASSWORD = _get_env('LH_DC_WEALTH_INVESTMENT_PASSWORD', '基础库/录入库/计算库/爬虫库密码')

# 联合云信托库/基金库 密码
_LH_PASSWORD2 = _get_env('LH_DC_TRUST_PASSWORD', '信托库密码')

# 基础库/录入库/计算库/爬虫库 共用账号
_LH_ACCOUNT = _get_env('LH_DC_WEALTH_INVESTMENT_ACCOUNT', '基础库/录入库/计算库/爬虫库账号')

# 联合云信托库/基金库 账号
_LH_ACCOUNT2 = _get_env('LH_DC_TRUST_ACCOUNT', '信托库账号')

# 连接解析：环境变量 > 本机配置 > 已知机器身份；未知用户必须首次选择。
# connection_config 不读取凭据，也不连接数据库。
from pathlib import Path
if __package__:
    from .connection_config import MACHINE_MODE_MAP, machine_name, resolve_connection
else:
    import importlib.util
    _connection_spec = importlib.util.spec_from_file_location(
        'zhiping_connection_config', Path(__file__).with_name('connection_config.py'))
    _connection_config = importlib.util.module_from_spec(_connection_spec)
    _connection_spec.loader.exec_module(_connection_config)
    MACHINE_MODE_MAP = _connection_config.MACHINE_MODE_MAP
    machine_name = _connection_config.machine_name
    resolve_connection = _connection_config.resolve_connection

def _get_machine_name():
    return machine_name(Path(__file__).resolve().parents[1])

def _resolve_connect_mode():
    return resolve_connection(Path(__file__).resolve().parents[1])['mode']

def _pick_host(vpn_host: str, ip_host: str) -> str:
    """根据连接模式选择 host（OPENVPN → vpn_host，IP → ip_host）"""
    if _resolve_connect_mode() == 'IP':
        return ip_host
    return vpn_host

# 设置产品类型集合
class_type_set = {'wealth', 'fund', 'trust'}

# 设置数据库说明字典
database_dict = {
    # key值为数据库名称，value值为数据库说明
    'apidata2': '录入库（OPENVPN）',
    'apidata2_IP': '录入库（指定IP）',
    'lh_dc_wealth_investment': '基础库（OPENVPN）',
    'lh_dc_wealth_investment_IP': '基础库（指定IP）',
    'calculation_metric': '计算库（OPENVPN）',
    'calculation_metric_IP': '计算库（指定IP）',
    'spider': '理财爬虫库（OPENVPN）',
    'spider_IP': '理财爬虫库（指定IP）',
    'lxzp_fund_spider': '基金爬虫库（联合云VPN）',
    'trust': '联合云信托库（无需VPN）'
}

# 设置账号和密码
account_password = {
    # 录入库
    'apidata2': {
        'account': _LH_ACCOUNT,
        'password': _LH_PASSWORD,
    },
    # 基础库
    'lh_dc_wealth_investment': {
        'account': _LH_ACCOUNT,
        'password': _LH_PASSWORD,
    },
    # 计算库
    'calculation_metric': {
        'account': _LH_ACCOUNT,
        'password': _LH_PASSWORD,
    },
    # 爬虫库
    'spider': {
        'account': _LH_ACCOUNT,
        'password': _LH_PASSWORD,
    },
    # 爬虫测试库
    'spider_test': {
        'account': _LH_ACCOUNT,
        'password': _LH_PASSWORD,
    },
    # 联合云-基金
    'lxzp_fund_spider': {
        'account': _LH_ACCOUNT2,
        'password': _LH_PASSWORD2,
    },
    # 联合云-信托
    'trust': {
        'account': _LH_ACCOUNT2,
        'password': _LH_PASSWORD2,
    }
}
# 设置数据库账号密码
DataBaseParam = {
    'apidata2': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": account_password['apidata2']['account'],
        "passwd": account_password['apidata2']['password'],
        "db": "apidata2",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'apidata2_IP': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": account_password['apidata2']['account'],
        "passwd": account_password['apidata2']['password'],
        "db": "apidata2",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lh_dc_wealth_investment': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": account_password['lh_dc_wealth_investment']['account'],
        "passwd": account_password['lh_dc_wealth_investment']['password'],
        "db": "lh_dc_wealth_investment",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lh_dc_wealth_investment_IP': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": account_password['lh_dc_wealth_investment']['account'],
        "passwd": account_password['lh_dc_wealth_investment']['password'],
        "db": "lh_dc_wealth_investment",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'calculation_metric': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": account_password['calculation_metric']['account'],
        "passwd": account_password['calculation_metric']['password'],
        "db": "calculation_metric",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'calculation_metric_IP': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": account_password['calculation_metric']['account'],
        "passwd": account_password['calculation_metric']['password'],
        "db": "calculation_metric",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'spider': {
        "host": _pick_host("pc-2ze9375ur74et9117.rwlb.rds.aliyuncs.com", "lxzp666.rwlb.rds.aliyuncs.com"),
        "user": account_password['spider']['account'],
        "passwd": account_password['spider']['password'],
        "db": "spider",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'spider_IP': {
        "host": _pick_host("pc-2ze9375ur74et9117.rwlb.rds.aliyuncs.com", "lxzp666.rwlb.rds.aliyuncs.com"),
        "user": account_password['spider']['account'],
        "passwd": account_password['spider']['password'],
        "db": "spider",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lxzp_fund_spider': {
        "host": "103.110.132.175",
        "user": account_password['lxzp_fund_spider']['account'],
        "passwd": account_password['lxzp_fund_spider']['password'],
        "db": "lxzp_fund_spider",
        "port": 23306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'trust': {
        "host": "103.110.132.175",
        "user": account_password['trust']['account'],
        "passwd": account_password['trust']['password'],
        "db": "spider",
        "port": 23306,
        "charset": "utf8mb4",
        'use_unicode': True
    }
}
