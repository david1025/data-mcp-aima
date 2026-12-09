"""

本模块用于存储相关的参数
1、产品类型集合
2、数据库连接参数

"""

import os

# ============================================================
# 账号密码统一从环境变量读取（禁止明文入库；与 scripts/Param_Data.py 口径一致）
#   LH_DC_WEALTH_INVESTMENT_ACCOUNT / LH_DC_WEALTH_INVESTMENT_PASSWORD
#   LH_DC_TRUST_ACCOUNT / LH_DC_TRUST_PASSWORD
# ============================================================
_LH_ACCOUNT = os.getenv('LH_DC_WEALTH_INVESTMENT_ACCOUNT', '')
_LH_PASSWORD = os.getenv('LH_DC_WEALTH_INVESTMENT_PASSWORD', '')
_LH_ACCOUNT2 = os.getenv('LH_DC_TRUST_ACCOUNT', '')
_LH_PASSWORD2 = os.getenv('LH_DC_TRUST_PASSWORD', '')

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

# 设置账号和密码（凭据统一取环境变量，禁止明文）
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
        "host": "pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com",
        "user": account_password['apidata2']['account'],
        "passwd": account_password['apidata2']['password'],
        "db": "apidata2",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'apidata2_IP': {
        "host": "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com",
        "user": account_password['apidata2']['account'],
        "passwd": account_password['apidata2']['password'],
        "db": "apidata2",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lh_dc_wealth_investment': {
        "host": "pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com",
        "user": account_password['lh_dc_wealth_investment']['account'],
        "passwd": account_password['lh_dc_wealth_investment']['password'],
        "db": "lh_dc_wealth_investment",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lh_dc_wealth_investment_IP': {
        "host": "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com",
        "user": account_password['lh_dc_wealth_investment']['account'],
        "passwd": account_password['lh_dc_wealth_investment']['password'],
        "db": "lh_dc_wealth_investment",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'calculation_metric': {
        "host": "pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com",
        "user": account_password['calculation_metric']['account'],
        "passwd": account_password['calculation_metric']['password'],
        "db": "calculation_metric",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'calculation_metric_IP': {
        "host": "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com",
        "user": account_password['calculation_metric']['account'],
        "passwd": account_password['calculation_metric']['password'],
        "db": "calculation_metric",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'spider': {
        "host": "pc-2ze9375ur74et9117.rwlb.rds.aliyuncs.com",
        "user": account_password['spider']['account'],
        "passwd": account_password['spider']['password'],
        "db": "spider",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'spider_IP': {
        "host": "lxzp666.rwlb.rds.aliyuncs.com",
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
