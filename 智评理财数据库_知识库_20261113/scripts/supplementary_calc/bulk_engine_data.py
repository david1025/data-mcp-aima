# -*- coding: utf-8 -*-
"""
bulk_engine_data - 指标引擎批量取数加速层（L1 预筛 + L2 内存取数）

版本: v1.0.0
创建日期: 2026-09-15

职责：
  为「从库取 sub_id → 本地引擎现算年化指标」链路提速。引擎
  scripts/index_calculate/Index_Calculator_module.py 的 IndexCalculator(product_id)
  对**每个产品**固定发 7 条 SQL（现金管理类多 1 条每日收益率，共 8 条），
  全部经由 mydb_module.Get_DataBase_Data(database, sql, parse_dates)；
  逐产品取数在批量场景下重复支付「建连 + 同类 SQL 往返」成本。本模块提供两级加速：

    L1 预筛（prefilter_ids_with_net_value）
        用一条轻量 DISTINCT 查询（与引擎净值取数同过滤条件）批量剔除无净值产品，
        避免对无效产品启动引擎。

    L2 内存取数（BulkEngineDataProvider）
        把「每产品 7~8 条 SQL」压成「每组 1 条 IN 批量 SQL」：先取回各组数据
        （追加 id 列以便归属），再在内存中按 id 拆分；引擎发 SQL 时命中缓存即
        直接返回该产品的 DataFrame（列与引擎单产品取数完全一致），未命中回落原始函数。
        引擎的 SQL 构造器一律取自 scripts/index_calculate/Wealth_Sql.py，
        谓词改写为 IN 列表、并追加 id 列（见 _GROUP_SPECS / _rewrite_sql）。

引擎 7~8 条 SQL 与分组对应关系（实测，见 _GROUP_SPECS）：
    1) investment_type            → Wealth_Sql.investment_type(product_id)
    2) net_value                  → Wealth_Sql.net_value(product_id)
    3) product_code               → Wealth_Sql.product_code_sql(product_id)
    4) product_start_date         → Wealth_Sql.product_start_date_sql(product_code)
    5) sub_product_start_date     → Wealth_Sql.sub_product_start_date_sql(product_id)
    6) sub_product_end_date       → Wealth_Sql.sub_product_end_date_sql(product_id)
    7) daily_yield（仅现金管理类） → Wealth_Sql.daily_yield_sql(product_id)
    8) benchmark_daily_growth     → Wealth_Sql.benchmark_daily_growth_sql(product_id)
  三张年化表的 Create_* 本身不额外发 SQL，故上述取数即年化指标全量依赖。

硬性约束（务必遵守）：
  1. 绝不修改 scripts/index_calculate/ 下任何文件：仅在运行期包装
     mydb_module.Get_DataBase_Data，uninstall() 后完全恢复原函数与本模块改动的
     Param_Data 指向；
  2. 向后兼容：不 install() 时对既有调用零影响（Get_DataBase_Data 原封不动）；
  3. 连接模式路由：引擎 DataBase_Info_module 以 dbname='apidata2_IP' 取连接，而
     scripts/index_calculate/Param_Data.py 的 host 为硬编码（OPENVPN/IP 二选一），
     不随机器路由。本模块在取数/install 时通过 configure_engine_connection() 把引擎
     的 Param_Data 指向知识库共享 scripts/Param_Data.py（按 DB_CONNECT_MODE / .pc_name
     自动路由），uninstall() 时还原。

用法示例：
    from bulk_engine_data import (
        BulkEngineDataProvider, run_annualized_bulk, verify_against_engine,
        prefilter_ids_with_net_value, needed_annualized_table,
    )

    provider = BulkEngineDataProvider()
    provider.fetch(sub_ids)                        # L2：每组 1 条批量 SQL
    provider.install()                             # 运行期包装引擎取数
    df = run_annualized_bulk(sub_ids, investment_types, '2026-09-14', provider=provider)
    provider.uninstall()

    report = verify_against_engine(sub_ids, '2026-09-14')   # 与纯引擎逐值对账（含耗时）
"""

import importlib
import os
import re
import sys
import time
import traceback
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

__version__ = '1.0.0'

__all__ = [
    'needed_annualized_table',
    'prefilter_ids_with_net_value',
    'BulkEngineDataProvider',
    'run_annualized_bulk',
    'verify_against_engine',
    'configure_engine_connection',
]

# ============================================================
# 统一引导：同目录模块（calculator_runner）按文件路径解析
# ============================================================
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))


class _DirModuleFinder:
    """按文件路径解析指定目录下的顶层模块（不写入 sys.path，与 main.py 同一套路）"""

    def __init__(self, directory):
        self._directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname:
            return None
        candidate = os.path.join(self._directory, f'{fullname}.py')
        if os.path.isfile(candidate):
            return importlib.util.spec_from_file_location(fullname, candidate)
        return None


def _ensure_dir_finder() -> None:
    """把本目录挂到 sys.meta_path 首位（等价于原 sys.path.insert 注入本目录）"""
    if not any(isinstance(f, _DirModuleFinder) and f._directory == _THIS_DIR
               for f in sys.meta_path):
        sys.meta_path.insert(0, _DirModuleFinder(_THIS_DIR))


try:  # 包内导入（supplementary_calc.bulk_engine_data）
    from .calculator_runner import ensure_index_calculate_path, CALC_TABLE_METHODS  # noqa: F401
except ImportError:  # 裸模块导入 / 直接运行
    _ensure_dir_finder()
    from calculator_runner import ensure_index_calculate_path, CALC_TABLE_METHODS  # noqa: F401


# ============================================================
# 常量
# ============================================================
# 现金管理类投资性质代码（与 cash_mgmt_utils.CASH_MGMT_INVESTMENT_TYPE 保持一致）
_CASH_MGMT_INVESTMENT_TYPE = 5
# 现金管理类投资性质名称（引擎 investment_type 取的是 dict_label）
_CASH_MGMT_INVESTMENT_LABEL = '现金管理类'

# 引擎数据库名（与 DataBase_Info_module.DataBaseInfo.__init__ 中 CMyDb(dbname=...) 一致）
_ENGINE_DB_NAME = 'apidata2_IP'

# 引擎 SQL 构造器模板取样 id（仅用于生成 SQL 形状，谓词随后被改写为 IN 列表）
_TEMPLATE_SAMPLE_ID = '0'

# 两张年化表名
_ANNUALIZED_TABLE_SIMPLE = 'annualized_simple_return_table'
_ANNUALIZED_TABLE_COMPOUND = 'annualized_compound_return_table'

# 年化表 -> 表内指标列前缀（见 Create_Table_module.Create_Annualized_*_Return_Table）
_ANNUALIZED_VALUE_PREFIX = {
    _ANNUALIZED_TABLE_SIMPLE: 'annualized_simple_return',
    _ANNUALIZED_TABLE_COMPOUND: 'annualized_compound_return',
}

# 分组规格：(组名, Wealth_Sql 构造器名, 归属 id 列, 是否保留 LIMIT 语义)
#   - 归属 id 列 = 该 SQL 单产品版本 WHERE 中字面量谓词的列（product_id / product_code），
#     批量改写后同时作为归属列，取回后按它拆分回各产品；
#   - investment_type 单产品 SQL 为 ORDER BY t.sxrq DESC LIMIT 1，批量版去掉 LIMIT、
#     ORDER BY 前置 id，由 Python 端按 id 取首条，语义与单产品一致。
_GROUP_SPECS: Tuple[Dict[str, Any], ...] = (
    {'name': 'product_code', 'builder': 'product_code_sql',
     'id_column': 'product_id', 'take_first': False},
    {'name': 'investment_type', 'builder': 'investment_type',
     'id_column': 'product_id', 'take_first': True},
    {'name': 'net_value', 'builder': 'net_value',
     'id_column': 'product_id', 'take_first': False},
    {'name': 'sub_product_start_date', 'builder': 'sub_product_start_date_sql',
     'id_column': 'product_id', 'take_first': False},
    {'name': 'sub_product_end_date', 'builder': 'sub_product_end_date_sql',
     'id_column': 'product_id', 'take_first': False},
    {'name': 'daily_yield', 'builder': 'daily_yield_sql',
     'id_column': 'product_id', 'take_first': False},
    {'name': 'benchmark_daily_growth', 'builder': 'benchmark_daily_growth_sql',
     'id_column': 'product_id', 'take_first': False},
    # 产品登记编码维度的成立日期：过滤键是 product_code（引擎传入 self.product_code）
    {'name': 'product_start_date', 'builder': 'product_start_date_sql',
     'id_column': 'product_code', 'take_first': False},
)

# 单产品 SQL 中的「单值谓词」：[(alias.)]product_id|product_code = '字面量'
_SINGLE_ID_PREDICATE_RE = re.compile(
    r"(?P<alias>(?:[A-Za-z_][A-Za-z0-9_]*\.)?)"
    r"(?P<col>product_id|product_code)"
    r"\s*=\s*'(?P<val>[^']*)'"
)
_LIMIT_ONE_RE = re.compile(r"\bLIMIT\s+1\b", re.IGNORECASE)
_ORDER_BY_RE = re.compile(r"\bORDER\s+BY\b", re.IGNORECASE)
_SELECT_RE = re.compile(r"\bSELECT\b", re.IGNORECASE)
_FROM_RE = re.compile(r"\bFROM\b", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")


# ============================================================
# 引擎加载（只读，不修改 index_calculate 下任何文件）
# ============================================================
_ENGINE_CACHE: Dict[str, Any] = {}


def _load_engine() -> Dict[str, Any]:
    """加载引擎模块：Index_Calculator_module / mydb_module / Wealth_Sql

    Returns:
        {'calc': Index_Calculator_module, 'mydb': 引擎实际使用的 mydb_module,
         'sql': Wealth_Sql}

    Note:
        'mydb' 取自 Index_Calculator_module.mydb_module，即引擎运行期**实际引用**的
        模块对象，避免 scripts/mydb_module.py 与 index_calculate/mydb_module.py
        同名不同体导致补丁落空。
    """
    if not _ENGINE_CACHE:
        ensure_index_calculate_path()
        calc = importlib.import_module('Index_Calculator_module')
        sql_mod = importlib.import_module('Wealth_Sql')
        _ENGINE_CACHE.update({'calc': calc, 'mydb': calc.mydb_module, 'sql': sql_mod})
    return _ENGINE_CACHE


def _spec_by_name(name: str) -> Dict[str, Any]:
    """按组名取分组规格"""
    for spec in _GROUP_SPECS:
        if str(spec['name']) == name:
            return spec
    raise KeyError('未登记的分组：{}'.format(name))


# ============================================================
# 连接模式对齐（引擎 Param_Data -> 知识库共享 Param_Data）
# ============================================================
_PARAM_DATA_BACKUP: Optional[Dict[str, Any]] = None
_SHARED_PARAM_DATA: Optional[Any] = None


def configure_engine_connection() -> str:
    """把引擎的 Param_Data 指向知识库共享 scripts/Param_Data.py（幂等）

    引擎 scripts/index_calculate/Param_Data.py 的 host 为硬编码（OPENVPN / 指定 IP
    二选一），不随机器路由；知识库共享 scripts/Param_Data.py 按
    「DB_CONNECT_MODE 环境变量 > 机器身份（.pc_name / 主机名）> 默认常量」解析，
    是知识库其余代码的统一口径。本函数同时做两件事，使引擎 CMyDb(dbname='apidata2_IP')
    等连接走同一路由：
      - 注册 sys.modules['Param_Data']（对之后新导入的模块生效）；
      - 改写已导入的引擎 mydb_module 的 Param_Data 全局引用（CMyDb.__init__ 每次
        实例化都读 Param_Data.DataBaseParam，故改写引用即生效，无需重载模块）。
    改动由 uninstall() 还原；未调用 uninstall() 时该指向保持（与知识库其余代码一致）。

    Returns:
        str: 共享 Param_Data 解析出的 'apidata2_IP' host；共享模块不可用时返回 ''（不做改动）
    """
    global _PARAM_DATA_BACKUP, _SHARED_PARAM_DATA
    shared_path = os.path.join(os.path.dirname(_THIS_DIR), 'Param_Data.py')
    if not os.path.isfile(shared_path):
        return ''
    if _SHARED_PARAM_DATA is None:
        try:
            spec = importlib.util.spec_from_file_location('Param_Data', shared_path)
            if spec is None or spec.loader is None:
                return ''
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception:
            return ''
        _SHARED_PARAM_DATA = module
    if _PARAM_DATA_BACKUP is None:
        _PARAM_DATA_BACKUP = {'existed': 'Param_Data' in sys.modules,
                              'module': sys.modules.get('Param_Data'),
                              'attr_backup': []}
    module = _PARAM_DATA_BACKUP
    sys.modules['Param_Data'] = _SHARED_PARAM_DATA
    engine = _load_engine()
    for target in (engine['mydb'],):
        if getattr(target, 'Param_Data', None) is not _SHARED_PARAM_DATA:
            module['attr_backup'].append((target, getattr(target, 'Param_Data', None)))
            target.Param_Data = _SHARED_PARAM_DATA
    try:
        return str(_SHARED_PARAM_DATA.DataBaseParam[_ENGINE_DB_NAME]['host'])
    except Exception:
        return ''


def _restore_param_data() -> None:
    """还原 configure_engine_connection() 对 Param_Data 的改动（sys.modules 与模块引用）"""
    global _PARAM_DATA_BACKUP
    if _PARAM_DATA_BACKUP is None:
        return
    for target, previous in _PARAM_DATA_BACKUP.get('attr_backup', []):
        target.Param_Data = previous
    if _PARAM_DATA_BACKUP['existed']:
        sys.modules['Param_Data'] = _PARAM_DATA_BACKUP['module']
    else:
        sys.modules.pop('Param_Data', None)
    _PARAM_DATA_BACKUP = None


# ============================================================
# 投资性质 -> 所需年化表
# ============================================================
def needed_annualized_table(investment_type: Any) -> str:
    """按投资性质返回所需年化表名（规范 27：现金管理类复利 / 其他单利）

    Args:
        investment_type: 投资性质，接受代码（5 / '5'）或名称（'现金管理类'）；
                         其余取值（含 None、''、'固定收益类' 等）按单利处理

    Returns:
        str: 'annualized_compound_return_table'（现金管理类）
             或 'annualized_simple_return_table'（其他）
    """
    if investment_type is None:
        return _ANNUALIZED_TABLE_SIMPLE
    try:
        if int(investment_type) == _CASH_MGMT_INVESTMENT_TYPE:
            return _ANNUALIZED_TABLE_COMPOUND
    except (TypeError, ValueError):
        pass
    if str(investment_type).strip() == _CASH_MGMT_INVESTMENT_LABEL:
        return _ANNUALIZED_TABLE_COMPOUND
    return _ANNUALIZED_TABLE_SIMPLE


# ============================================================
# SQL 归一化 / 改写
# ============================================================
def _strip_sql_comments(sql: str) -> str:
    """去掉 SQL 中的 `--` 行注释

    引擎部分 SQL（如 Wealth_Sql.product_code_sql）带 `-- 获取指定...` 行注释；
    这些 SQL 原文含换行，注释只影响本行，但批量改写后会把换行折叠为空格，
    届时注释会吞掉整条语句（实测：product_code 组批量取数返回空）。
    注意：按行首/行内首个 `--` 截断，故要求 SQL 字面量中不含 `--`（引擎 8 条取数 SQL 均满足）。
    """
    lines = []
    for line in str(sql).splitlines():
        cut = line.find('--')
        if cut >= 0:
            line = line[:cut]
        if line.strip():
            lines.append(line)
    return '\n'.join(lines)


def _normalize_sql(sql: str) -> str:
    """归一化 SQL：去注释、折叠空白、去首尾空白与句末分号（用于稳定匹配引擎 SQL 原文）"""
    text = _WHITESPACE_RE.sub(' ', _strip_sql_comments(sql)).strip()
    return text[:-1].strip() if text.endswith(';') else text


def _match_id_predicate(sql: str) -> Optional[re.Match]:
    """匹配单产品 SQL 中的单值 id 谓词（未匹配或多处命中均视为异常）"""
    matches = list(_SINGLE_ID_PREDICATE_RE.finditer(sql))
    if len(matches) != 1:
        return None
    return matches[0]


def _sql_shape(sql: str) -> str:
    """把 SQL 中的单值 id 字面量替换为占位符，得到「SQL 形状」作为缓存键"""
    text = _normalize_sql(sql)
    match = _match_id_predicate(text)
    if match is None:
        return text
    return text[:match.start('val')] + '<ID>' + text[match.end('val'):]


def _escape_literal(value: Any) -> str:
    """转义 SQL 单引号字面量"""
    return str(value).replace('\\', '\\\\').replace("'", "''")


def _replace_predicate_with_in(base_sql: str, ids: Sequence[str],
                               id_column: str) -> Tuple[str, str]:
    """把单值谓词 `[alias.]<id_column> = 'x'` 改写为 `... IN ('a','b',...)`

    Args:
        base_sql: 引擎 Wealth_Sql 构造器生成的单产品 SQL
        ids: 批量 id 列表
        id_column: 谓词列（product_id / product_code）

    Returns:
        (改写后的 SQL, 归属 id 表达式 如 'p.product_id')

    Raises:
        ValueError: 未找到唯一的单值 id 谓词时（拒绝盲改写）
    """
    match = _match_id_predicate(base_sql)
    if match is None:
        raise ValueError('单产品 SQL 中未找到唯一的单值 id 谓词，拒绝改写：{}'.format(
            _normalize_sql(base_sql)[:160]))
    id_expr = '{}{}'.format(match.group('alias'), id_column)
    in_list = ', '.join("'{}'".format(_escape_literal(x)) for x in ids)
    sql = base_sql[:match.start()] + '{} IN ({})'.format(id_expr, in_list) + base_sql[match.end():]
    return sql, id_expr


def _insert_id_column(sql: str, id_expr: str) -> str:
    """在 SELECT 结果列首位追加 `<id_expr> AS id`（用于结果按产品归属）"""
    select_match = _SELECT_RE.search(sql)
    if select_match is None:
        raise ValueError('SQL 中未找到 SELECT，拒绝改写：{}'.format(_normalize_sql(sql)[:160]))
    return (sql[:select_match.end()] + ' {} AS id,'.format(id_expr)
            + sql[select_match.end():])


def _rewrite_sql(base_sql: str, ids: Sequence[str], id_column: str,
                 take_first: bool) -> str:
    """把单产品 SQL 改写为批量 SQL：单值谓词 -> IN 列表，并追加归属 id 列

    Args:
        base_sql: 引擎 Wealth_Sql 构造器生成的单产品 SQL
        ids: 批量 id 列表
        id_column: 归属 id 列（product_id / product_code）
        take_first: 单产品 SQL 是否含 LIMIT 1 语义（batch 版去掉 LIMIT、ORDER BY 前置
                    id，由 Python 端按 id 取首条）

    Returns:
        str: 批量 SQL
    """
    base_sql = _strip_sql_comments(base_sql)  # 避免 id 列/谓词改写落在注释里
    sql, id_expr = _replace_predicate_with_in(base_sql, ids, id_column)
    sql = _insert_id_column(sql, id_expr)
    if take_first:
        sql = _LIMIT_ONE_RE.sub('', sql)
        order_match = _ORDER_BY_RE.search(sql)
        if order_match is not None:
            sql = sql[:order_match.end()] + ' {},'.format(id_expr) + sql[order_match.end():]
        else:
            sql = _normalize_sql(sql) + ' ORDER BY {}'.format(id_expr)
    return _normalize_sql(sql)


def _split_by_id(data: Optional[pd.DataFrame],
                 take_first: bool) -> Dict[str, pd.DataFrame]:
    """把批量结果按 id 拆分为 {id: DataFrame}（去掉 id 列，保持引擎单产品取数列顺序）

    Args:
        data: 批量 SQL 结果（含 'id' 列）
        take_first: 是否按 id 只取首条（对应原 SQL 的 LIMIT 1 语义）

    Returns:
        {id: DataFrame}，索引重置为 0..n-1；无数据的 id 不出现在字典中
    """
    result: Dict[str, pd.DataFrame] = {}
    if data is None or data.empty or 'id' not in data.columns:
        return result
    for pid, group in data.groupby('id', sort=False):
        sub = group.drop(columns=['id'])
        if take_first:
            sub = sub.head(1)
        sub = sub.dropna(how='all')
        if sub.empty:
            continue
        result[str(pid)] = sub.reset_index(drop=True)
    return result


def _apply_parse_dates(data: pd.DataFrame, parse_dates: Optional[Mapping[str, bool]],
                       data_name: str) -> pd.DataFrame:
    """复刻 Get_DataBase_Data 的日期解析逻辑（缓存命中路径必须与原始函数口径一致）

    Args:
        data: 缓存中的 DataFrame
        parse_dates: {列名: 是否将空日期替换为 2099-12-31}
        data_name: 数据名称（用于报错文案）

    Returns:
        DataFrame；parse_dates 为空或结果为空时原样返回
    """
    if parse_dates is None or data is None or data.empty:
        return data
    result = data.copy()
    for col, is_parse in parse_dates.items():
        if col not in result.columns:
            raise ValueError('列名{}不存在于导出的{}结果中, 请检查'.format(col, data_name))
        try:
            result[col] = pd.to_datetime(result[col], errors='coerce')
            if is_parse:
                result[col] = result[col].fillna(pd.to_datetime('2099-12-31'))
        except Exception:
            raise ValueError('{}的列名{}日期格式转换失败, 请检查'.format(data_name, col))
    return result


def _close_db(db) -> None:
    """尽力关闭数据库连接（CMyDb 各版本均以 condb 持有 pymysql 连接）"""
    if db is None:
        return
    close = getattr(db, 'close_db', None)
    if callable(close):
        try:
            close()
            return
        except Exception:
            pass
    condb = getattr(db, 'condb', None)
    if condb is not None:
        try:
            condb.close()
        except Exception:
            pass
        try:
            db.condb = None
        except Exception:
            pass


# ============================================================
# L1：批量预筛（有净值的产品）
# ============================================================
def prefilter_ids_with_net_value(db, sub_ids: Iterable[str],
                                 chunk_size: int = 2000) -> Set[str]:
    """批量预筛：返回在引擎净值取数口径下有数据的 sub_id 集合（L1）

    过滤条件由引擎 Wealth_Sql.net_value 派生（同一条 SQL，只把结果列换成
    DISTINCT product_id），避免与引擎口径漂移；分块执行防止单条 IN 子句过大。

    Args:
        db: 数据库连接（CMyDb）；None 时自建引擎库连接（apidata2_IP）
        sub_ids: 待筛选的子产品 ID 列表
        chunk_size: 单条 SQL 的 id 数量上限，默认 2000

    Returns:
        set: 有净值数据的 sub_id 集合（字符串）
    """
    ids = [str(s) for s in (sub_ids or []) if s is not None and str(s) != '']
    if not ids:
        return set()
    engine = _load_engine()
    own_db = False
    if db is None:
        configure_engine_connection()
        db = engine['mydb'].CMyDb(dbname=_ENGINE_DB_NAME)
        db.connect_db()
        own_db = True
    found: Set[str] = set()
    try:
        base_sql = _strip_sql_comments(engine['sql'].net_value(_TEMPLATE_SAMPLE_ID))
        select_match, from_match = _SELECT_RE.search(base_sql), _FROM_RE.search(base_sql)
        if select_match is None or from_match is None or from_match.start() < select_match.end():
            raise ValueError('引擎净值 SQL 结构异常，无法派生预筛 SQL：{}'.format(
                _normalize_sql(base_sql)[:160]))
        step = max(1, int(chunk_size))
        for i in range(0, len(ids), step):
            chunk = ids[i:i + step]
            sql, id_expr = _replace_predicate_with_in(base_sql, chunk, 'product_id')
            sql = (sql[:select_match.end()] + ' DISTINCT {} AS id '.format(id_expr)
                   + sql[from_match.start():])
            rows = db.read_data(_normalize_sql(sql))
            if not rows:
                continue
            for row in rows:
                value = row['id'] if isinstance(row, dict) else row[0]
                if value is not None:
                    found.add(str(value))
    finally:
        if own_db:
            _close_db(db)
    return found


# ============================================================
# L2：批量内存取数
# ============================================================
class BulkEngineDataProvider:
    """引擎取数内存层：批量取数 + 运行期包装 mydb_module.Get_DataBase_Data

    生命周期：
        1. ``fetch(product_ids)``     批量取数（每组 1 条 IN SQL），建立 {id: DataFrame} 缓存；
        2. ``install()``              包装引擎的 Get_DataBase_Data，命中缓存直接返回该产品数据；
        3. ``uninstall()``            完全还原（含 Param_Data 指向）；
        4. ``stats()`` / ``missing()`` 查看对齐情况与未取到数据的 id。

    约束：
        - 只包装运行期函数，不修改 scripts/index_calculate/ 下任何文件；
        - 未 install() 时零影响；
        - fetch 过的 id 即使无数据也视为「已服务」（返回空 DataFrame，与引擎空结果等价）；
          某 id 从未参与 fetch 时，该次调用回落原始函数（宁可慢，不可错）。
    """

    def __init__(self, db=None) -> None:
        """
        Args:
            db: 数据库连接（CMyDb）；None 时自建引擎库连接（apidata2_IP）
        """
        self._db = db
        self._own_db = db is None
        self._db_host = ''
        self._by_id: Dict[str, Dict[str, pd.DataFrame]] = {}
        self._requested: Dict[str, Set[str]] = {}
        self._shape_to_group: Dict[str, str] = {}
        self._fetched_ids: List[str] = []
        self._installed = False
        self._original_func = None
        self._patched_module = None
        self._wrapper = self._make_wrapper()
        self._stats: Dict[str, Any] = {
            'fetch_sql': 0,
            'fetch_rows': 0,
            'fetch_detail': [],
            'cache_hit': 0,
            'cache_hit_empty': 0,
            'cache_miss': 0,
            'unmatched_sqls': [],
        }

    # ---------- 取数 ----------
    def _get_db(self):
        """获取（必要时自建）数据库连接"""
        if self._db is None:
            configure_engine_connection()
            engine = _load_engine()
            self._db = engine['mydb'].CMyDb(dbname=_ENGINE_DB_NAME)
            self._db.connect_db()
        try:
            self._db_host = str(self._db.host)
        except Exception:
            self._db_host = ''
        return self._db

    def _original(self):
        """引擎原始的 Get_DataBase_Data（缓存命中路径不会调用）"""
        engine = _load_engine()
        current = getattr(engine['mydb'], 'Get_DataBase_Data')
        if current is not self._wrapper and current is not self._original_func:
            self._original_func = current
        return self._original_func

    def _fetch_group(self, spec: Mapping[str, Any],
                     ids: Sequence[str]) -> Dict[str, pd.DataFrame]:
        """取单个分组：单产品 SQL -> IN 批量 SQL -> 按 id 拆分"""
        engine = _load_engine()
        db = self._get_db()
        base_sql = getattr(engine['sql'], str(spec['builder']))(_TEMPLATE_SAMPLE_ID)
        self._shape_to_group[_sql_shape(base_sql)] = str(spec['name'])
        batch_sql = _rewrite_sql(base_sql, ids, str(spec['id_column']), bool(spec['take_first']))
        started = time.perf_counter()
        data = self._original()(database=db, sql=batch_sql, parse_dates=None)
        elapsed = time.perf_counter() - started
        split = _split_by_id(data, bool(spec['take_first']))
        self._by_id[str(spec['name'])] = split
        self._requested[str(spec['name'])] = set(str(x) for x in ids)
        self._stats['fetch_sql'] += 1
        self._stats['fetch_rows'] += 0 if data is None else int(len(data))
        self._stats['fetch_detail'].append({
            'group': str(spec['name']),
            'ids': len(ids),
            'rows': 0 if data is None else int(len(data)),
            'products_with_rows': len(split),
            'seconds': round(elapsed, 3),
        })
        return split

    def fetch(self, product_ids: Iterable[str]) -> 'BulkEngineDataProvider':
        """批量取数（L2）：把引擎逐产品 7~8 条 SQL 压成每组 1 条 IN 批量 SQL

        Args:
            product_ids: 子产品 ID 列表

        Returns:
            self

        Note:
            重复调用会**以本次入参为准刷新缓存**（避免新旧数据叠加产生重复行）；
            如需处理多批，请合并 id 后一次 fetch，或分别新建 provider。
        """
        ids = list(dict.fromkeys(str(x) for x in (product_ids or [])
                                 if x is not None and str(x) != ''))
        self._by_id = {}
        self._requested = {}
        self._shape_to_group = {}
        self._stats['fetch_sql'] = 0
        self._stats['fetch_rows'] = 0
        self._stats['fetch_detail'] = []
        self._fetched_ids = ids
        if not ids:
            return self
        # 1) 先取登记编码：product_start_date 分组以登记编码为过滤键
        code_split = self._fetch_group(_spec_by_name('product_code'), ids)
        product_codes: List[str] = []
        for sub in code_split.values():
            for value in sub['product_code'].dropna().unique().tolist():
                product_codes.append(str(value))
        product_codes = list(dict.fromkeys(product_codes))
        # 2) 其余分组（product_start_date 用登记编码）
        for spec in _GROUP_SPECS:
            name = str(spec['name'])
            if name == 'product_code':
                continue
            group_ids = product_codes if name == 'product_start_date' else ids
            if not group_ids:
                self._by_id[name] = {}
                self._requested[name] = set()
                continue
            self._fetch_group(spec, group_ids)
        return self

    def investment_types(self) -> Dict[str, str]:
        """从已取数的 investment_type 分组提取 {sub_id: 投资性质名称}"""
        result: Dict[str, str] = {}
        for pid, sub in self._by_id.get('investment_type', {}).items():
            if sub is None or sub.empty:
                continue
            value = sub.iloc[0, 0]
            if value is None:
                continue
            if isinstance(value, float) and np.isnan(value):
                continue
            result[pid] = str(value)
        return result

    # ---------- 运行期包装 ----------
    def _make_wrapper(self):
        """构造与 Get_DataBase_Data 同签名的包装函数"""

        def Get_DataBase_Data(database=None, sql=None, name=None, parse_dates=None,
                              use_log=None, blank=0):
            found, data = self._lookup(sql)
            if found:
                if data is None:
                    return pd.DataFrame()
                if parse_dates is None:
                    return data.copy()
                return _apply_parse_dates(data, parse_dates, '数据' if name is None else name)
            self._stats['cache_miss'] += 1
            normalized = '' if sql is None else _normalize_sql(sql)
            if normalized and normalized not in self._stats['unmatched_sqls'] \
                    and len(self._stats['unmatched_sqls']) < 20:
                self._stats['unmatched_sqls'].append(normalized[:200])
            return self._original()(database=database, sql=sql, name=name,
                                    parse_dates=parse_dates, use_log=use_log, blank=blank)

        Get_DataBase_Data.__name__ = 'Get_DataBase_Data'
        Get_DataBase_Data.__doc__ = 'BulkEngineDataProvider 运行期包装：命中缓存直接返回该产品数据'
        return Get_DataBase_Data

    def _lookup(self, sql) -> Tuple[bool, Optional[pd.DataFrame]]:
        """按「SQL 形状 + 正则提取的 id」命中缓存

        Returns:
            (是否命中, 该产品 DataFrame)；命中但该 id 无数据时返回空 DataFrame
        """
        if sql is None:
            return False, None
        normalized = _normalize_sql(sql)
        group = self._shape_to_group.get(_sql_shape(normalized))
        if group is None:
            return False, None
        match = _match_id_predicate(normalized)
        if match is None:
            return False, None
        pid = match.group('val')
        if pid not in self._requested.get(group, set()):
            return False, None
        data = self._by_id.get(group, {}).get(pid)
        self._stats['cache_hit'] += 1
        if data is None:
            self._stats['cache_hit_empty'] += 1
            return True, pd.DataFrame()
        return True, data

    def install(self) -> 'BulkEngineDataProvider':
        """运行期包装引擎的 mydb_module.Get_DataBase_Data（幂等）"""
        if self._installed:
            return self
        configure_engine_connection()
        module = _load_engine()['mydb']
        current = getattr(module, 'Get_DataBase_Data')
        if current is self._wrapper:
            self._installed = True
            self._patched_module = module
            return self
        self._original_func = current
        module.Get_DataBase_Data = self._wrapper
        self._patched_module = module
        self._installed = True
        return self

    def uninstall(self) -> 'BulkEngineDataProvider':
        """还原引擎的 Get_DataBase_Data 与 Param_Data 指向（幂等）"""
        if self._installed and self._patched_module is not None:
            if getattr(self._patched_module, 'Get_DataBase_Data', None) is self._wrapper:
                self._patched_module.Get_DataBase_Data = self._original_func
            self._patched_module = None
            self._installed = False
        _restore_param_data()
        return self

    def close(self) -> None:
        """释放自建连接（幂等）"""
        if self._own_db:
            _close_db(self._db)
        self._db = None

    # ---------- 观测 ----------
    def missing(self) -> Dict[str, List[str]]:
        """返回各组「未取到任何行」的 id 列表（如无净值 / 无业绩比较基准 / 无登记编码）"""
        result: Dict[str, List[str]] = {}
        for name, ids in self._requested.items():
            gap = sorted(ids - set(self._by_id.get(name, {}).keys()))
            if gap:
                result[name] = gap
        return result

    def stats(self) -> Dict[str, Any]:
        """返回运行统计：批量取数 SQL 条数/行数、缓存命中/空命中、未命中回落、分组明细"""
        return {
            'version': __version__,
            'installed': self._installed,
            'db_host': self._db_host,
            'products': len(self._fetched_ids),
            'groups': list(self._by_id.keys()),
            'fetch_sql': self._stats['fetch_sql'],
            'fetch_rows': self._stats['fetch_rows'],
            'fetch_detail': list(self._stats['fetch_detail']),
            'cache_hit': self._stats['cache_hit'],
            'cache_hit_empty': self._stats['cache_hit_empty'],
            'cache_miss': self._stats['cache_miss'],
            'engine_sql_fallback': self._stats['cache_miss'],
            'unmatched_sqls': list(self._stats['unmatched_sqls']),
            'missing': self.missing(),
        }


# ============================================================
# 年化指标批量计算
# ============================================================
def _resolve_investment_type(investment_types, pid: str) -> Any:
    """从投资性质入参取出指定产品的投资性质（支持映射或标量）"""
    if investment_types is None:
        return None
    if isinstance(investment_types, Mapping):
        return investment_types.get(pid)
    return investment_types


def _latest_row(data: Optional[pd.DataFrame], target_date,
                value_prefix: str) -> Optional[Dict[str, Any]]:
    """取 calculate_date <= target_date 的最新一条记录

    Args:
        data: 年化收益率表（含 calculate_date 与各周期指标列）
        target_date: 统计日
        value_prefix: 指标列前缀（annualized_simple_return / annualized_compound_return）

    Returns:
        {'calc_date': date, 'seven_day': value, 'month': value}；无有效记录时 None
    """
    if data is None or not isinstance(data, pd.DataFrame) or data.empty:
        return None
    if 'calculate_date' not in data.columns:
        return None
    frame = data.copy()
    frame['calculate_date'] = pd.to_datetime(frame['calculate_date'], errors='coerce')
    target = pd.to_datetime(target_date)
    frame = frame[frame['calculate_date'].notna() & (frame['calculate_date'] <= target)]
    if frame.empty:
        return None
    row = frame.loc[frame['calculate_date'].idxmax()]
    seven_day_col = 'seven_day_{}'.format(value_prefix)
    month_col = 'month_{}'.format(value_prefix)
    return {
        'calc_date': pd.Timestamp(row['calculate_date']).date(),
        'seven_day': row[seven_day_col] if seven_day_col in frame.columns else np.nan,
        'month': row[month_col] if month_col in frame.columns else np.nan,
    }


def _run_annualized(product_ids: Sequence[str], investment_types, target_date,
                    provider: Optional[BulkEngineDataProvider],
                    only_needed_table: bool) -> pd.DataFrame:
    """年化指标批量计算内核

    Args:
        provider: 内存层对象（调用时会确保 install()）；None 表示纯引擎（不启用内存层）
        only_needed_table: True 只算所需表；False 单利/复利两张表都算（每产品两行）

    Returns:
        DataFrame，列 sub_id/calc_date/seven_day/month/table_type/error
    """
    calc_module = _load_engine()['calc']
    if provider is not None:
        provider.install()
    records: List[Dict[str, Any]] = []
    for raw_pid in product_ids:
        pid = str(raw_pid)
        needed = needed_annualized_table(_resolve_investment_type(investment_types, pid))
        tables = [needed] if only_needed_table else [_ANNUALIZED_TABLE_SIMPLE,
                                                    _ANNUALIZED_TABLE_COMPOUND]
        init_error = ''
        try:
            calculator = calc_module.IndexCalculator(product_id=pid, show=False)
        except Exception as error:
            calculator = None
            init_error = '{}: {}'.format(type(error).__name__, error)
        table_results: Dict[str, Tuple[Optional[pd.DataFrame], str]] = {}
        if calculator is not None:
            for table in tables:
                method_name = CALC_TABLE_METHODS.get(table)
                if method_name is None:
                    table_results[table] = (None, '未登记的指标表：{}'.format(table))
                    continue
                try:
                    data = getattr(calculator, method_name)()
                    if isinstance(data, (tuple, list)):
                        frames = [x for x in data
                                  if isinstance(x, pd.DataFrame) and not x.empty]
                        data = pd.concat(frames, axis=1) if frames else None
                    table_results[table] = (data, '')
                except Exception as error:
                    table_results[table] = (
                        None, '{}: {}'.format(type(error).__name__, error))
        for table in tables:
            if init_error:
                data, error_text = None, init_error
            else:
                data, error_text = table_results.get(table, (None, ''))
            latest = _latest_row(data, target_date, _ANNUALIZED_VALUE_PREFIX[table])
            records.append({
                'sub_id': pid,
                'calc_date': None if latest is None else latest['calc_date'],
                'seven_day': np.nan if latest is None else latest['seven_day'],
                'month': np.nan if latest is None else latest['month'],
                'table_type': table,
                'error': error_text,
            })
    return pd.DataFrame(records,
                        columns=['sub_id', 'calc_date', 'seven_day', 'month',
                                 'table_type', 'error'])


def run_annualized_bulk(product_ids: Iterable[str], investment_types, target_date,
                        provider: Optional[BulkEngineDataProvider] = None,
                        only_needed_table: bool = True) -> pd.DataFrame:
    """批量计算年化指标（按投资性质只算所需的那一张表，即 L1 的省时点）

    Args:
        product_ids: 子产品 ID 列表
        investment_types: 投资性质映射 {sub_id: 类型} 或标量（5 / '现金管理类' / …）
        target_date: 统计日，取 calculate_date <= target_date 的最新一条
        provider: 批量取数内存层；None 时自建（fetch + install，跑完自动 uninstall 并关连接）
        only_needed_table: True 只算所需表；False 单利与复利都算（诊断用，每产品两行）

    Returns:
        DataFrame，列 sub_id/calc_date/seven_day/month/table_type/error
        （seven_day/month 为结果表内 ×100 后的百分数口径，与引擎输出一致）

    Note:
        传入 provider 时本函数会 install() 并**保持安装**，由调用方 uninstall()。
    """
    ids = [str(x) for x in (product_ids or []) if x is not None and str(x) != '']
    own_provider = provider is None
    if own_provider:
        provider = BulkEngineDataProvider()
        provider.fetch(ids)
    try:
        return _run_annualized(ids, investment_types, target_date, provider, only_needed_table)
    finally:
        if own_provider:
            provider.uninstall()
            provider.close()


# ============================================================
# 对账：内存层加速 vs 纯引擎
# ============================================================
def _abs_diff(a, b) -> float:
    """两个数值的绝对误差（同为 NaN 视为 0，一端为空视为无穷）"""
    a_nan, b_nan = pd.isna(a), pd.isna(b)
    if a_nan and b_nan:
        return 0.0
    if a_nan or b_nan:
        return float('inf')
    return float(abs(float(a) - float(b)))


def _same_date(a, b) -> bool:
    """两个日期是否相同（含同为空的判定）"""
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    return pd.Timestamp(a) == pd.Timestamp(b)


def _compare_frames(batch: pd.DataFrame, engine: pd.DataFrame,
                    tolerance: float) -> Dict[str, Any]:
    """逐值比对两次运行的 calc_date / seven_day / month"""
    def _index(frame: pd.DataFrame) -> Dict[Tuple[str, str], pd.Series]:
        result: Dict[Tuple[str, str], pd.Series] = {}
        if frame is None or frame.empty:
            return result
        for _, row in frame.iterrows():
            result[(str(row['sub_id']), str(row['table_type']))] = row
        return result

    left, right = _index(batch), _index(engine)
    compared = 0
    value_mismatch = 0
    date_mismatch = 0
    max_seven = 0.0
    max_month = 0.0
    samples: List[Dict[str, Any]] = []
    for key in sorted(set(left) | set(right)):
        a, b = left.get(key), right.get(key)
        if a is None or b is None:
            continue
        compared += 1
        diff_seven = _abs_diff(a['seven_day'], b['seven_day'])
        diff_month = _abs_diff(a['month'], b['month'])
        max_seven = max(max_seven, diff_seven)
        max_month = max(max_month, diff_month)
        same_date = _same_date(a['calc_date'], b['calc_date'])
        if not same_date:
            date_mismatch += 1
        if diff_seven > tolerance or diff_month > tolerance or not same_date:
            value_mismatch += 1
            if len(samples) < 10:
                samples.append({
                    'sub_id': key[0], 'table_type': key[1],
                    'batch_calc_date': a['calc_date'], 'engine_calc_date': b['calc_date'],
                    'batch_seven_day': a['seven_day'], 'engine_seven_day': b['seven_day'],
                    'batch_month': a['month'], 'engine_month': b['month'],
                    'abs_diff_seven_day': diff_seven, 'abs_diff_month': diff_month,
                })
    return {
        'n_keys': len(set(left) | set(right)),
        'n_compared': compared,
        'n_only_in_batch': len(set(left) - set(right)),
        'n_only_in_engine': len(set(right) - set(left)),
        'max_abs_diff_seven_day': max_seven,
        'max_abs_diff_month': max_month,
        'n_value_mismatch': value_mismatch,
        'n_calc_date_mismatch': date_mismatch,
        'mismatch_samples': samples,
    }


def _error_samples(frame: pd.DataFrame, limit: int = 5) -> List[Dict[str, Any]]:
    """抽取错误行样本（便于定位失败原因）"""
    if frame is None or frame.empty:
        return []
    bad = frame[frame['error'].astype(str) != '']
    samples = []
    for _, row in bad.head(limit).iterrows():
        samples.append({'sub_id': row['sub_id'], 'table_type': row['table_type'],
                        'error': str(row['error'])[:200]})
    return samples


def _error_signature(frame: pd.DataFrame) -> List[Dict[str, str]]:
    """完整错误清单（sub_id/table_type/error，按主键排序），用于两条路径逐条比对失败点"""
    if frame is None or frame.empty:
        return []
    bad = frame[frame['error'].astype(str) != '']
    items = [
        {'sub_id': str(row['sub_id']), 'table_type': str(row['table_type']),
         'error': str(row['error'])}
        for _, row in bad.iterrows()
    ]
    return sorted(items, key=lambda item: (item['sub_id'], item['table_type']))


def verify_against_engine(product_ids: Iterable[str], target_date,
                          sample: Optional[int] = None) -> Dict[str, Any]:
    """同一批产品分别用「内存层加速」与「纯引擎」计算，逐值比对并统计耗时

    Args:
        product_ids: 子产品 ID 列表
        target_date: 统计日
        sample: 仅比对前 N 个产品（None 表示全部）

    Returns:
        dict: 对账结论与耗时。关键键位：
            - n_compared / n_value_mismatch / n_calc_date_mismatch
            - max_abs_diff_seven_day / max_abs_diff_month（最大绝对误差）
            - elapsed_fetch_sec（批量取数）/ elapsed_batch_sec（内存层现算）
              / elapsed_engine_sec（纯引擎）/ elapsed_batch_total_sec / speedup
            - provider_stats（缓存命中、未命中回落、分组取数明细）
            - tolerance / mismatch_samples / 两组错误明细
    """
    ids = list(dict.fromkeys(str(x) for x in (product_ids or [])
                             if x is not None and str(x) != ''))
    if sample is not None:
        ids = ids[:int(sample)]
    result: Dict[str, Any] = {'n_products': len(ids), 'tolerance': 1e-9}
    if not ids:
        result.update({'n_compared': 0, 'n_value_mismatch': 0, 'n_calc_date_mismatch': 0,
                       'max_abs_diff_seven_day': None, 'max_abs_diff_month': None})
        return result
    provider = BulkEngineDataProvider()
    started = time.perf_counter()
    provider.fetch(ids)
    elapsed_fetch = time.perf_counter() - started
    investment_types = provider.investment_types()
    provider.install()
    try:
        started = time.perf_counter()
        batch = _run_annualized(ids, investment_types, target_date, provider, True)
        elapsed_batch = time.perf_counter() - started
    finally:
        provider.uninstall()
    started = time.perf_counter()
    configure_engine_connection()  # 纯引擎基线同样需要连接路由对齐（见 configure_engine_connection）
    try:
        engine = _run_annualized(ids, investment_types, target_date, None, True)
        elapsed_engine = time.perf_counter() - started
    except Exception as error:
        elapsed_engine = time.perf_counter() - started
        engine = pd.DataFrame(columns=['sub_id', 'calc_date', 'seven_day', 'month',
                                       'table_type', 'error'])
        result['engine_fatal_error'] = '{}: {}'.format(type(error).__name__, error)
        result['engine_traceback'] = traceback.format_exc()[-2000:]
    _restore_param_data()
    result.update(_compare_frames(batch, engine, result['tolerance']))
    result['n_batch_error'] = int((batch['error'].astype(str) != '').sum()) if not batch.empty else 0
    result['n_engine_error'] = int((engine['error'].astype(str) != '').sum()) if not engine.empty else 0
    result['batch_error_samples'] = _error_samples(batch)
    result['engine_error_samples'] = _error_samples(engine)
    result['batch_error_signature'] = _error_signature(batch)
    result['engine_error_signature'] = _error_signature(engine)
    result['elapsed_fetch_sec'] = round(elapsed_fetch, 3)
    result['elapsed_batch_sec'] = round(elapsed_batch, 3)
    result['elapsed_engine_sec'] = round(elapsed_engine, 3)
    batch_total = elapsed_fetch + elapsed_batch
    result['elapsed_batch_total_sec'] = round(batch_total, 3)
    result['speedup'] = round(elapsed_engine / batch_total, 2) if batch_total > 0 else None
    result['provider_stats'] = provider.stats()
    provider.close()
    return result
