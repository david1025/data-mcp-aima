#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
cash_mgmt_utils - 现金管理类数据导出共享工具模块

版本: v1.2.0
创建日期: 2026-07-24
最后更新: 2026-09-14

功能：
  1. 万份收益查询（年份分表追溯）
  2. 7日年化收益率双数据源查询（披露值/复利计算值）
  3. 最短持有期限=1天校验
  4. 收益率指标选取默认规则（计算值默认从复利表选取）
  5. 现金管理类产品筛选
  6. "有数据"判据（万份收益 / 7日年化 / 净值 任一非空即算有数据，v1.1）
  7. v1.2 性能修复：年份分表"每 sub_id 最新一条"查询改用窗口函数
     （ROW_NUMBER() OVER），替代原 correlated 子查询；单批 500 个 sub_id
     由约 50s 降至约 1.5s，结果集与原实现一致
"""

__version__ = '1.2.0'

# === 统一引导 ===
import importlib.util
import os as _os, sys as _sys
_THIS_DIR = _os.path.dirname(_os.path.abspath(__file__))
_KB_ROOT = _os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = _os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = _os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
_sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402
# ======================================================================

import pandas as pd
from typing import List, Optional, Tuple

# 倒序追溯通用模块（分年份表追溯方式专项 v1.0）
# v2.1.7 修复：删除未使用的导入
# - query_year_table_reverse, get_table_name_for_year, is_year_table_theme: 本模块用 build_years_desc + 自实现"找到就停"
# - YEAR_LOOKBACK_YEAR/PERIOD/CUSTOM: 仅使用 EARLIEST，其他未使用
from year_table_lookback import (
    build_years_desc,
    YEAR_LOOKBACK_EARLIEST,
)

# ============================================================
# 常量定义
# ============================================================

# 现金管理类投资性质代码
CASH_MGMT_INVESTMENT_TYPE = 5

# 7日年化收益率数据源常量
YIELD_7D_SOURCE_DISCLOSED = 'disclosed'   # 披露值（净值历史表 yield_7d）
YIELD_7D_SOURCE_COMPOUND = 'compound'     # 复利计算值（复利收益率表）

# 数据源表名前缀
NET_WORTH_TABLE_PREFIX = 'lh_dc_wealth_product_net_worth_history_'
COMPOUND_RETURN_TABLE_PREFIX = 'lh_dc_wealth_annualized_compound_return_'
CASH_NET_WORTH_TABLE = 'lh_dc_wealth_product_net_worth_history_cash'

# 系统最早年份
EARLIEST_YEAR = 2019

# 最短持有期限校验值（业务层规则）
CASH_MGMT_MIN_HOLDING_PERIOD = 1

# 排除字段（现金管理类不关注净值）
NET_WORTH_EXCLUDE_FIELDS = {'最新单位净值', '最新累计净值'}

# 现金管理类导出字段顺序
CASH_MGMT_EXPORT_FIELDS = [
    # 1. 基础库产品基本信息（21字段）
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
    # 2. 现金管理类专属字段
    '万份收益统计日期',
    '最新万份收益',
    '收益率统计日期',
    '近7日年化收益率（%）',
    # 3. 存续规模字段（维度/口径由用户确认，规范30：统计日期在指标列之前）
    '存续规模统计日期',
    '存续规模（万元）',
    '人民币计价规模（万元）',
    '存续规模来源',
]


# ============================================================
# 现金管理类"有数据"判据（2026-09-10）
#   现金类份额净值行 net_worth 常为空（只记万份收益与7日年化），
#   故"有数据"不得只看净值：万份收益 / 7日年化 / 净值 **任一非空即算有数据**。
# ============================================================

# 英文口径字段（供内部 DataFrame 判定）
CASH_DATA_FIELDS = (
    'net_worth',                              # 单位净值
    'revenue_per_10k_share',                  # 万份收益
    'yield_7d',                               # 近7日年化（披露值）
    'seven_day_annualized_compound_return',   # 近7日年化（复利计算值）
)

# 中文口径字段（供交付底稿/统计底稿判定）
CASH_DATA_CN_FIELDS = (
    '最新单位净值',
    '最新万份收益',
    '近7日年化收益率（%）',
)


def _has_value(v) -> bool:
    """非空判定：None/NaN/空字符串视为无值；数值 0 视为有值。"""
    if v is None:
        return False
    try:
        if pd.isna(v):
            return False
    except (TypeError, ValueError):
        pass
    return str(v).strip() != ''


def has_cash_data(row, fields=CASH_DATA_FIELDS, cn_fields: bool = False) -> bool:
    """现金管理类"有数据"判据。

    现金管理类产品的数据以 **万份收益 / 近7日年化 / 单位净值** 为主，其中
    份额净值行 `net_worth` 常常为空（只记万份收益与7日年化），因此**不得只看净值**：
    三者任一非空即视为"有数据"。

    Args:
        row: dict / pandas Series 等支持 ``in`` 与取值的对象
        fields: 参与判定的字段名元组（默认英文口径 ``CASH_DATA_FIELDS``）
        cn_fields: True 时改用中文口径 ``CASH_DATA_CN_FIELDS``

    Returns:
        bool: 任一字段非空 → True
    """
    cols = CASH_DATA_CN_FIELDS if cn_fields else (fields or CASH_DATA_FIELDS)
    for c in cols:
        try:
            if c in row:
                v = row[c]
            elif hasattr(row, 'get'):
                v = row.get(c)
            else:
                continue
        except TypeError:
            continue
        if _has_value(v):
            return True
    return False


# ============================================================
# 现金管理类产品筛选
# ============================================================

# v2.1.7 显式接口：模块对外暴露的函数/常量
__all__ = [
    # 筛选函数
    'build_cash_mgmt_filter',
    'is_cash_mgmt_product',
    # 最短持有期限
    'validate_min_holding_period',
    'get_min_holding_period_violations',
    # 收益率数据源
    'resolve_yield_7d_source',
    'should_trigger_yield_confirmation',
    'YIELD_7D_SOURCE_DISCLOSED',
    'YIELD_7D_SOURCE_COMPOUND',
    # "有数据"判据（万份收益 / 7日年化 / 净值 任一）
    'has_cash_data',
    'CASH_DATA_FIELDS',
    'CASH_DATA_CN_FIELDS',
    # 查询函数
    'query_latest_revenue_per_10k',
    'query_yield_7d',
    # 规模查询 / 存续过滤
    'query_cash_mgmt_balance',
    'build_cash_mgmt_survival_cond',
    # 字段处理
    'exclude_net_worth_fields',
    'order_cash_mgmt_fields',
    'CASH_MGMT_EXPORT_FIELDS',
    # 追溯方式常量
    'EARLIEST_YEAR',
    'CASH_MGMT_INVESTMENT_TYPE',
    # 追溯年份表相关
    'NET_WORTH_TABLE_PREFIX',
    # 入口函数
    'export_cash_mgmt',
]


def build_cash_mgmt_filter() -> str:
    """构建现金管理类产品筛选SQL条件

    Returns:
        str: SQL WHERE 条件片段
    """
    return f"investment_type = {CASH_MGMT_INVESTMENT_TYPE}"


def is_cash_mgmt_product(investment_type) -> bool:
    """判断是否为现金管理类产品

    Args:
        investment_type: 投资性质代码或名称

    Returns:
        bool: 是否为现金管理类
    """
    if investment_type is None:
        return False
    try:
        return int(investment_type) == CASH_MGMT_INVESTMENT_TYPE
    except (ValueError, TypeError):
        return str(investment_type).strip() == '现金管理类'


# ============================================================
# 最短持有期限=1天校验
# ============================================================

def validate_min_holding_period(min_holding_period_series) -> pd.Series:
    """校验最短持有期限是否等于1天

    现金管理类产品的最短持有期限应为1天。
    不等于1天的记录标记为异常。

    Args:
        min_holding_period_series: 最短持有期限字段（pandas Series）

    Returns:
        pd.Series: 布尔Series，True表示通过校验，False表示异常
    """
    def _check(v):
        if v is None or pd.isna(v):
            return False  # 空值视为异常
        try:
            return int(v) == CASH_MGMT_MIN_HOLDING_PERIOD
        except (ValueError, TypeError):
            return False

    if hasattr(min_holding_period_series, 'apply'):
        return min_holding_period_series.apply(_check)
    return _check(min_holding_period_series)


def get_min_holding_period_violations(df) -> pd.DataFrame:
    """获取最短持有期限不等于1天的违规记录

    Args:
        df: 含"最短持有期限（天）"列的 DataFrame

    Returns:
        pd.DataFrame: 违规记录子集
    """
    if df is None or df.empty or '最短持有期限（天）' not in df.columns:
        return pd.DataFrame()

    passed = validate_min_holding_period(df['最短持有期限（天）'])
    return df[~passed].copy()


# ============================================================
# 收益率指标选取默认规则
# ============================================================

def resolve_yield_7d_source(indicator_type: str = 'calculated',
                            user_override: Optional[str] = None) -> str:
    """解析7日年化收益率数据源

    默认规则：
      - 指标为"计算值"时，默认从复利收益率表选取（compound）
      - 指标为"披露值"时，默认从净值历史表选取（disclosed）
      - 用户可通过 user_override 覆盖默认规则

    Args:
        indicator_type: 指标类型（'calculated' 或 'disclosed'）
        user_override: 用户指定的数据源（'disclosed' 或 'compound'），覆盖默认规则

    Returns:
        str: 数据源标识（YIELD_7D_SOURCE_DISCLOSED 或 YIELD_7D_SOURCE_COMPOUND）

    Raises:
        ValueError: user_override 无效
    """
    if user_override is not None:
        if user_override not in (YIELD_7D_SOURCE_DISCLOSED, YIELD_7D_SOURCE_COMPOUND):
            raise ValueError(
                f'user_override 必须为 "{YIELD_7D_SOURCE_DISCLOSED}" 或 "{YIELD_7D_SOURCE_COMPOUND}"，'
                f'当前值: {user_override}'
            )
        return user_override

    # 默认规则：计算值 -> compound，披露值 -> disclosed
    if indicator_type == 'calculated':
        return YIELD_7D_SOURCE_COMPOUND
    return YIELD_7D_SOURCE_DISCLOSED


def should_trigger_yield_confirmation(export_fields: List[str]) -> bool:
    """判断是否需要触发7日年化收益率强制确认

    当导出字段包含"近7日年化收益率"相关字段时，触发强制确认。

    Args:
        export_fields: 导出字段列表

    Returns:
        bool: 是否需要触发确认
    """
    yield_keywords = {'近7日年化收益率', '近7日年化收益率（%）', 'yield_7d', '7日年化'}
    for field in export_fields:
        for kw in yield_keywords:
            if kw in str(field):
                return True
    return False


# ============================================================
# 万份收益查询
# ============================================================

def query_latest_revenue_per_10k(db, sub_ids: List[str], statistics_date: str,
                                  batch_size: int = 500,
                                  logger=None) -> pd.DataFrame:
    """查询每子产品在统计日期及之前的最新万份收益

    从年份分表查询（v2.3起停止优先从cash表），跨年份合并取最新。

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品ID列表
        statistics_date: 统计日期 YYYY-MM-DD
        batch_size: 分段查询批量大小
        logger: 日志对象

    Returns:
        DataFrame: 含 sub_id, net_worth_date, revenue_per_10k_share
    """
    if not sub_ids:
        return pd.DataFrame()

    target_year = int(statistics_date[:4])
    # v2.1.7 重构：使用通用 year_table_lookback.build_years_desc
    years = build_years_desc(
        target_date=statistics_date,
        trace_mode=YEAR_LOOKBACK_EARLIEST,
        start_year=EARLIEST_YEAR,
    )

    df_all = pd.DataFrame()
    remaining_sub_ids = list(sub_ids)

    for year in years:
        if not remaining_sub_ids:
            break

        table_name = f'{NET_WORTH_TABLE_PREFIX}{year}'
        for i in range(0, len(remaining_sub_ids), batch_size):
            batch = remaining_sub_ids[i:i + batch_size]
            batch_str = ','.join([f"'{s}'" for s in batch])
            # v1.2 性能修复：窗口函数取每 sub_id 最新一条，替代原 correlated 子查询
            # （原写法在千万级年份分表上按候选行逐行求 MAX，单批 500 约 50s；
            #  窗口函数结果等价，单批约 1.5s）
            sql = f"""
                SELECT sub_id, net_worth_date, revenue_per_10k_share FROM (
                    SELECT sub_id, net_worth_date, revenue_per_10k_share,
                           ROW_NUMBER() OVER (
                               PARTITION BY sub_id
                               ORDER BY net_worth_date DESC, id DESC
                           ) AS rn
                    FROM {table_name}
                    WHERE sub_id IN ({batch_str})
                      AND valid = 1
                      AND revenue_per_10k_share IS NOT NULL
                      AND net_worth_date <= '{statistics_date}'
                      AND net_worth_date != '0000-00-00'
                ) t
                WHERE t.rn = 1
            """
            try:
                r = db.read_data(sql)
                if r:
                    df_batch = pd.DataFrame(r)
                    df_all = pd.concat([df_all, df_batch], ignore_index=True)
            except Exception as e:
                if logger:
                    logger.warn(f'[万份收益查询] {table_name} 批次 {i} 失败: {e}')

        # 移除已找到数据的子产品
        if not df_all.empty and 'sub_id' in df_all.columns:
            found = set(df_all['sub_id'].unique())
            remaining_sub_ids = [s for s in remaining_sub_ids if s not in found]

    # 跨年份合并：取 net_worth_date 最大的
    if not df_all.empty:
        df_all = df_all.sort_values('net_worth_date', ascending=False)
        df_all = df_all.drop_duplicates(subset=['sub_id'], keep='first')
        df_all = df_all.reset_index(drop=True)

    return df_all


# ============================================================
# 7日年化收益率查询（双数据源）
# ============================================================

def query_yield_7d(db, sub_ids: List[str], statistics_date: str,
                   source: str = YIELD_7D_SOURCE_DISCLOSED,
                   batch_size: int = 500,
                   logger=None) -> pd.DataFrame:
    """查询7日年化收益率（支持双数据源）

    根据 source 参数选择数据源：
      - 'disclosed': 从净值历史表 yield_7d 字段获取（跨年份追溯）
      - 'compound': 从复利收益率表 seven_day_annualized_compound_return 字段获取（当年份）

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品ID列表
        statistics_date: 统计日期 YYYY-MM-DD
        source: 数据源（disclosed 或 compound）
        batch_size: 分段查询批量大小
        logger: 日志对象

    Returns:
        DataFrame: 含 sub_id, 统计日期, 近7日年化收益率

    Raises:
        ValueError: source 无效
    """
    if source == YIELD_7D_SOURCE_DISCLOSED:
        return _query_yield_7d_disclosed(db, sub_ids, statistics_date, batch_size, logger)
    elif source == YIELD_7D_SOURCE_COMPOUND:
        return _query_yield_7d_compound(db, sub_ids, statistics_date, batch_size, logger)
    else:
        raise ValueError(
            f'source 必须为 "{YIELD_7D_SOURCE_DISCLOSED}" 或 "{YIELD_7D_SOURCE_COMPOUND}"，'
            f'当前值: {source}'
        )


def _query_yield_7d_disclosed(db, sub_ids: List[str], statistics_date: str,
                               batch_size: int = 500,
                               logger=None) -> pd.DataFrame:
    """查询披露的7日年化收益率（从净值历史表，跨年份追溯）"""
    if not sub_ids:
        return pd.DataFrame()

    target_year = int(statistics_date[:4])
    # v2.1.7 重构：使用通用 year_table_lookback.build_years_desc
    years = build_years_desc(
        target_date=statistics_date,
        trace_mode=YEAR_LOOKBACK_EARLIEST,
        start_year=EARLIEST_YEAR,
    )

    df_all = pd.DataFrame()
    remaining_sub_ids = list(sub_ids)

    for year in years:
        if not remaining_sub_ids:
            break

        table_name = f'{NET_WORTH_TABLE_PREFIX}{year}'
        for i in range(0, len(remaining_sub_ids), batch_size):
            batch = remaining_sub_ids[i:i + batch_size]
            batch_str = ','.join([f"'{s}'" for s in batch])
            # v1.2 性能修复：窗口函数取每 sub_id 最新一条（同 query_latest_revenue_per_10k）
            sql = f"""
                SELECT sub_id, net_worth_date, yield_7d FROM (
                    SELECT sub_id, net_worth_date, yield_7d,
                           ROW_NUMBER() OVER (
                               PARTITION BY sub_id
                               ORDER BY net_worth_date DESC, id DESC
                           ) AS rn
                    FROM {table_name}
                    WHERE sub_id IN ({batch_str})
                      AND valid = 1
                      AND yield_7d IS NOT NULL
                      AND net_worth_date <= '{statistics_date}'
                      AND net_worth_date != '0000-00-00'
                ) t
                WHERE t.rn = 1
            """
            try:
                r = db.read_data(sql)
                if r:
                    df_batch = pd.DataFrame(r)
                    df_all = pd.concat([df_all, df_batch], ignore_index=True)
            except Exception as e:
                if logger:
                    logger.warn(f'[7日年化-披露] {table_name} 批次 {i} 失败: {e}')

        if not df_all.empty and 'sub_id' in df_all.columns:
            found = set(df_all['sub_id'].unique())
            remaining_sub_ids = [s for s in remaining_sub_ids if s not in found]

    if not df_all.empty:
        df_all = df_all.sort_values('net_worth_date', ascending=False)
        df_all = df_all.drop_duplicates(subset=['sub_id'], keep='first')
        df_all = df_all.reset_index(drop=True)
        df_all = df_all.rename(columns={
            'net_worth_date': '收益率统计日期',
            'yield_7d': '近7日年化收益率（%）',
        })

    return df_all


def _query_yield_7d_compound(db, sub_ids: List[str], statistics_date: str,
                              batch_size: int = 500,
                              logger=None) -> pd.DataFrame:
    """查询复利计算的7日年化收益率（从复利收益率表，当年份）"""
    if not sub_ids:
        return pd.DataFrame()

    target_year = int(statistics_date[:4])
    table_name = f'{COMPOUND_RETURN_TABLE_PREFIX}{target_year}'

    df_all = pd.DataFrame()

    for i in range(0, len(sub_ids), batch_size):
        batch = sub_ids[i:i + batch_size]
        batch_str = ','.join([f"'{s}'" for s in batch])
        # v1.2 性能修复：窗口函数取每 sub_id 最新一条，替代原 correlated 子查询
        sql = f"""
            SELECT sub_id, calculate_date, seven_day_annualized_compound_return FROM (
                SELECT sub_id, calculate_date, seven_day_annualized_compound_return,
                       ROW_NUMBER() OVER (
                           PARTITION BY sub_id
                           ORDER BY calculate_date DESC, id DESC
                       ) AS rn
                FROM {table_name}
                WHERE sub_id IN ({batch_str})
                  AND valid = 1
                  AND seven_day_annualized_compound_return IS NOT NULL
                  AND calculate_date <= '{statistics_date}'
            ) t
            WHERE t.rn = 1
        """
        try:
            r = db.read_data(sql)
            if r:
                df_all = pd.concat([df_all, pd.DataFrame(r)], ignore_index=True)
        except Exception as e:
            if logger:
                logger.warn(f'[7日年化-复利] {table_name} 批次 {i} 失败: {e}')

    if not df_all.empty:
        df_all = df_all.rename(columns={
            'calculate_date': '收益率统计日期',
            'seven_day_annualized_compound_return': '近7日年化收益率（%）',
        })

    return df_all


# ============================================================
# 字段排除与排序
# ============================================================

def exclude_net_worth_fields(df) -> 'pd.DataFrame':
    """排除现金管理类不关注的净值字段

    Args:
        df: 含中文字段名的 DataFrame

    Returns:
        DataFrame: 排除净值字段后的 DataFrame
    """
    if df is None or df.empty:
        return df
    df = df.copy()
    for col in NET_WORTH_EXCLUDE_FIELDS:
        if col in df.columns:
            df = df.drop(columns=[col])
    return df


def order_cash_mgmt_fields(df, custom_order: Optional[List[str]] = None) -> 'pd.DataFrame':
    """按规范顺序排列现金管理类导出字段

    Args:
        df: 含中文字段名的 DataFrame
        custom_order: 用户自定义字段顺序（可选）

    Returns:
        DataFrame: 按规范顺序排列的 DataFrame
    """
    if df is None or df.empty:
        return df

    order = custom_order if custom_order else CASH_MGMT_EXPORT_FIELDS
    existing = [c for c in order if c in df.columns]
    extra = [c for c in df.columns if c not in order]
    return df[existing + extra].copy()


# ============================================================
# 存续过滤（与 query_engine / export_balance 存续判定语义对齐）
# ============================================================

def build_cash_mgmt_survival_cond(survival_type: str, statistics_date: str) -> str:
    """构建现金管理类待查子产品集合的存续过滤条件（针对 s 别名）

    与 query_engine.mysql_query_basic_info 的存续判定逻辑一致：
      - point（默认）：actual_start_date <= A AND (end IS NULL OR end > A) AND != 募集失败
      - point_today：时点 = 今天
      - no_date_founded：仅 != 募集失败
      - no_date_established：actual_start_date <= A AND != 募集失败
      - no_filter：无过滤条件

    Args:
        survival_type: 存续模式
        statistics_date: 统计日期 YYYY-MM-DD

    Returns:
        SQL 条件片段（以 AND 开头；no_filter 时返回空字符串）
    """
    from datetime import date as _date

    if survival_type == 'no_filter':
        return ''
    _stmt = "(s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)"
    if survival_type == 'point_today':
        _today = _date.today().strftime('%Y-%m-%d')
        return (
            f" AND s.actual_start_date <= '{_today}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{_today}') "
            f"AND {_stmt}"
        )
    if survival_type == 'no_date_founded':
        return f" AND {_stmt}"
    if survival_type == 'no_date_established':
        return (
            f" AND s.actual_start_date <= '{statistics_date}' "
            f"AND {_stmt}"
        )
    # 默认：point（统计日期存续）
    return (
        f" AND s.actual_start_date <= '{statistics_date}' "
        f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{statistics_date}') "
        f"AND {_stmt}"
    )


# ============================================================
# 存续规模查询（现金管理类专属，年份分表倒序追溯）
# ============================================================

def query_cash_mgmt_balance(db, sub_ids: List[str], statistics_date: str,
                            dimension: str = 'sub',
                            caliber: str = 'estimated',
                            trace: str = 'earliest',
                            trace_param: Optional[int] = None,
                            batch_size: int = 500,
                            logger=None) -> pd.DataFrame:
    """查询现金管理类产品的存续规模（年份分表倒序追溯 + 找到就停）

    Args:
        db: CMyDb 数据库连接
        sub_ids: 待查子产品ID列表
        statistics_date: 统计日期 YYYY-MM-DD
        dimension: 规模维度（'sub' 子产品规模 / 'product' 母产品规模）
        caliber: 规模口径（'disclosure' 披露 / 'estimated' 测算）
        trace: 追溯方式（'earliest' 最早2019 / 'year' 指定年份 / 'period' 指定期限）
        trace_param: 追溯参数（year: 起始年份；period: 年数）
        batch_size: 分段查询批量大小
        logger: 日志对象

    Returns:
        DataFrame: 含 sub_id, 存续规模统计日期, 存续规模（万元）,
                   人民币计价规模（万元）, 存续规模来源
    """
    if not sub_ids:
        return pd.DataFrame()

    from export_confirmation import (
        get_balance_table_and_source_filter,
        SUB_BALANCE_SOURCE_DICT,
        PRODUCT_BALANCE_SOURCE_DICT,
    )
    from year_table_lookback import (
        build_years_desc,
        YEAR_LOOKBACK_EARLIEST,
        YEAR_LOOKBACK_YEAR,
        YEAR_LOOKBACK_PERIOD,
    )

    table_template, source_filter = get_balance_table_and_source_filter(dimension, caliber)

    trace_mode_map = {
        'earliest': YEAR_LOOKBACK_EARLIEST,
        'year': YEAR_LOOKBACK_YEAR,
        'period': YEAR_LOOKBACK_PERIOD,
    }
    years = build_years_desc(
        target_date=statistics_date,
        trace_mode=trace_mode_map.get(trace, YEAR_LOOKBACK_EARLIEST),
        trace_param=trace_param,
        start_year=EARLIEST_YEAR,
    )

    is_product = (dimension == 'product')
    if is_product:
        # 母产品规模表主键为 product_code，需由 sub_id 映射
        ids_str = ','.join([f"'{s}'" for s in sub_ids])
        rows = db.read_data(
            f"SELECT DISTINCT sub_id, product_code FROM lh_dc_wealth_sub_product "
            f"WHERE valid = 1 AND sub_id IN ({ids_str})"
            f" AND (is_test_sub_product IS NULL OR is_test_sub_product = 0)"
        )
        id_to_code = {}
        for r in rows or []:
            sid = r['sub_id'] if isinstance(r, dict) else r[0]
            pc = r['product_code'] if isinstance(r, dict) else r[1]
            id_to_code[sid] = pc
        remaining_ids = set(id_to_code.get(s, s) for s in sub_ids)
        id_col = 'product_code'
        priority_order = [7, 1, 8, 2, 3, 4, 5]   # 母产品规模优先级
        source_dict = PRODUCT_BALANCE_SOURCE_DICT
    else:
        remaining_ids = set(sub_ids)
        id_col = 'sub_id'
        priority_order = [1, 4, 3, 2, 5]          # 子产品规模优先级
        source_dict = SUB_BALANCE_SOURCE_DICT

    if source_filter == '1=1':
        source_filter_sql = ''
    else:
        source_filter_sql = f"AND asset_amount_source {source_filter}"

    priority_expr = f"FIELD(asset_amount_source, {', '.join(str(p) for p in priority_order)})"

    all_records = []
    for year in years:
        if not remaining_ids:
            break
        table_name = table_template.format(year=year)
        remaining_list = list(remaining_ids)
        for i in range(0, len(remaining_list), batch_size):
            batch = remaining_list[i:i + batch_size]
            batch_str = ','.join([f"'{b}'" for b in batch])
            sql = f"""
                SELECT {id_col}, asset_date, asset_amount, asset_amount_source,
                       exchanged_asset_amount
                FROM (
                    SELECT {id_col}, asset_date, asset_amount, asset_amount_source,
                           exchanged_asset_amount,
                           ROW_NUMBER() OVER (
                               PARTITION BY {id_col}
                               ORDER BY asset_date DESC, {priority_expr} ASC
                           ) AS rn
                    FROM {table_name}
                    WHERE valid = 1
                      AND {id_col} IN ({batch_str})
                      AND asset_date <= '{statistics_date}'
                      {source_filter_sql}
                ) t
                WHERE t.rn = 1
            """
            try:
                r = db.read_data(sql)
                if r:
                    all_records.extend(r)
                    found = set(
                        row[id_col] if isinstance(row, dict) else row[0]
                        for row in r
                    )
                    remaining_ids -= found
            except Exception as e:
                if logger:
                    logger.warn(f'[规模查询] {table_name} 批次 {i} 失败: {e}')

    if not all_records:
        return pd.DataFrame()

    df = pd.DataFrame(all_records)
    # 单位转换（元 → 万元，保留4位小数）
    df['asset_amount_wan'] = (
        pd.to_numeric(df['asset_amount'], errors='coerce') / 10000.0
    ).round(4)
    if 'exchanged_asset_amount' in df.columns:
        df['exchanged_asset_amount_wan'] = (
            pd.to_numeric(df['exchanged_asset_amount'], errors='coerce') / 10000.0
        ).round(4)
    # 来源字典转中文（分类/枚举字段，非数值）
    df['asset_amount_source'] = pd.to_numeric(
        df['asset_amount_source'], errors='coerce'
    ).map(source_dict).fillna(df['asset_amount_source'])
    # 字段重命名
    df = df.rename(columns={
        'asset_date': '存续规模统计日期',
        'asset_amount_wan': '存续规模（万元）',
        'exchanged_asset_amount_wan': '人民币计价规模（万元）',
        'asset_amount_source': '存续规模来源',
    })
    # 清理英文原始列
    drop_cols = ['asset_amount']
    if 'exchanged_asset_amount' in df.columns:
        drop_cols.append('exchanged_asset_amount')
    df = df.drop(columns=[c for c in drop_cols if c in df.columns])

    # 母产品维度：回填 sub_id 供主表合并（product_code -> 任一代表 sub_id）
    if is_product:
        code_to_id = {pc: sid for sid, pc in id_to_code.items()}
        df['sub_id'] = df['product_code'].map(code_to_id)
        df = df.drop(columns=['product_code'])
    return df


# ============================================================
# 入口函数：现金管理类数据导出
# ============================================================

# 数据库名称（与 export_balance.py 等模块保持一致）
_DB_NAME = 'lh_dc_wealth_investment'


def export_cash_mgmt(db=None, org_ids=None, statistics_date=None,
                     lookback_mode='to_2019', yield_source='compound',
                     survival_type='point',
                     balance_dimension=None, balance_caliber='estimated',
                     balance_trace_range='earliest',
                     sub_id_whitelist=None,  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
                     output_path=None, non_interactive=False, logger=None):
    """现金管理类数据导出入口函数

    编排 query_latest_revenue_per_10k()、query_yield_7d()、
    mysql_query_basic_info() 与 query_cash_mgmt_balance()，合并结果并导出。

    Args:
        db: CMyDb 数据库连接（None 则内部创建并关闭）
        org_ids: 机构ID列表（None 则查询全部现金管理类产品）
        statistics_date: 统计日期 YYYY-MM-DD
        lookback_mode: 追溯方式（保留参数，当前默认 to_2019）
        yield_source: 7日年化收益率数据源（'disclosed' 或 'compound'）
        survival_type: 存续产品模式（point / point_today / no_date_founded /
                       no_date_established / no_filter，默认 point）
        balance_dimension: 规模维度（'sub' 子产品规模 / 'product' 母产品规模；
                           None 表示不导出规模）
        balance_caliber: 规模口径（'disclosure' 披露 / 'estimated' 测算）
        balance_trace_range: 规模追溯范围（'earliest' / 'year' / 'period'）
        output_path: 导出文件路径（None 则不保存文件）
        non_interactive: 非交互模式（True 则跳过用户确认）
        logger: 日志对象

    Returns:
        DataFrame: 合并后的现金管理类数据（基础信息 + 万份收益 + 7日年化
                   + 存续规模）
    """
    if statistics_date is None:
        if logger:
            logger.warn('[现金管理类导出] statistics_date 为空，返回空 DataFrame')
        return pd.DataFrame()

    # 数据库连接管理
    _db_created_internally = False
    if db is None:
        import mydb_module as mm
        db = mm.CMyDb(dbname=_DB_NAME)
        db.connect_db()
        _db_created_internally = True

    try:
        # 1. 获取现金管理类子产品ID列表（应用存续过滤）
        #   投资性质 investment_type 在 lh_cal_wealth_classification 分类表（不在 product 表）
        survival_cond = build_cash_mgmt_survival_cond(survival_type, statistics_date)
        if org_ids:
            org_ids_str = ','.join([str(int(o)) for o in org_ids])
            sub_ids_sql = f"""
                SELECT DISTINCT s.sub_id
                FROM lh_dc_wealth_sub_product s
                INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id
                INNER JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id
                WHERE s.valid = 1
                  AND p.valid = 1
                  AND c.valid = 1
                  AND c.investment_type = {CASH_MGMT_INVESTMENT_TYPE}
                  AND s.is_test_sub_product = 0
                  AND s.org_id IN ({org_ids_str})
                  {survival_cond}
            """
        else:
            sub_ids_sql = f"""
                SELECT DISTINCT s.sub_id
                FROM lh_dc_wealth_sub_product s
                INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id
                INNER JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id
                WHERE s.valid = 1
                  AND p.valid = 1
                  AND c.valid = 1
                  AND c.investment_type = {CASH_MGMT_INVESTMENT_TYPE}
                  AND s.is_test_sub_product = 0
                  {survival_cond}
            """

        sub_ids_result = db.read_data(sub_ids_sql)
        sub_ids = [
            row['sub_id'] if isinstance(row, dict) else row[0]
            for row in (sub_ids_result or [])
        ]
        # v1.5.0：指定产品 sub_id 白名单（范围下沉，与存续条件独立 AND）
        if sub_id_whitelist:
            _allow = {str(s) for s in sub_id_whitelist}
            sub_ids = [s for s in sub_ids if str(s) in _allow]

        if logger:
            logger.info(f'[现金管理类导出] 待查子产品数: {len(sub_ids)}')

        if not sub_ids:
            if logger:
                logger.info('[现金管理类导出] 无产品可查，返回空 DataFrame')
            return pd.DataFrame()

        # 2. 查询万份收益
        if logger:
            logger.info(f'[现金管理类导出] 查询万份收益，统计日期: {statistics_date}')
        df_revenue = query_latest_revenue_per_10k(
            db, sub_ids, statistics_date, logger=logger,
        )

        # 3. 查询7日年化收益率
        if logger:
            logger.info(f'[现金管理类导出] 查询7日年化收益率，数据源: {yield_source}')
        df_yield = query_yield_7d(
            db, sub_ids, statistics_date, source=yield_source, logger=logger,
        )

        # 4. 查询基础信息（21字段，规范 12）
        try:
            from query_engine import mysql_query_basic_info, DEFAULT_BASIC_FIELDS_ORDER
            df_basic = mysql_query_basic_info(
                db=db,
                target_org_ids=org_ids or [],
                target_date=statistics_date,
                fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
                logger=logger,
                survival_type=survival_type,
                product_dimension='sub',
                target_sub_ids=sub_ids,
            )
        except Exception as e:
            if logger:
                logger.warn(f'[现金管理类导出] 基础信息查询失败: {e}')
            df_basic = pd.DataFrame()

        # 5. 查询存续规模（用户确认时启用）
        df_balance = pd.DataFrame()
        if balance_dimension:
            if logger:
                logger.info(
                    f'[现金管理类导出] 查询存续规模，维度: {balance_dimension}, '
                    f'口径: {balance_caliber}, 追溯: {balance_trace_range}'
                )
            df_balance = query_cash_mgmt_balance(
                db, sub_ids, statistics_date,
                dimension=balance_dimension,
                caliber=balance_caliber,
                trace=balance_trace_range,
                logger=logger,
            )

        # 6. 合并结果（基础信息为主表，保证全部子产品在场）
        # 万份收益列重命名为导出字段名
        if not df_revenue.empty:
            df_revenue = df_revenue.rename(columns={
                'net_worth_date': '万份收益统计日期',
                'revenue_per_10k_share': '最新万份收益',
            })

        # 注意：sub_id 为十六进制字符串（如 772d2362d6aa4b09...），
        #   合并键必须保持字符串类型——若 pd.to_numeric 转数值将全部变 NaN，
        #   导致每次 merge 产生笛卡尔积（N×M 行）内存爆炸。

        def _as_str_key(s):
            return s.astype(str)

        if df_basic is None or df_basic.empty:
            # 基础信息缺失时回退：仅合并收益/收益率/规模
            if not df_revenue.empty and not df_yield.empty:
                df_merged = pd.merge(df_revenue, df_yield, on='sub_id', how='outer')
            elif not df_revenue.empty:
                df_merged = df_revenue.copy()
            elif not df_yield.empty:
                df_merged = df_yield.copy()
            else:
                df_merged = pd.DataFrame()
        else:
            df_merged = df_basic.copy()
            df_merged['子产品ID'] = _as_str_key(df_merged['子产品ID'])
            for _df, _key_col in ((df_revenue, 'sub_id'), (df_yield, 'sub_id'),
                                  (df_balance, 'sub_id')):
                if _df is None or _df.empty:
                    continue
                _df = _df.copy()
                if _key_col in _df.columns:
                    _df['子产品ID'] = _as_str_key(_df[_key_col])
                    _df = _df.drop(columns=[_key_col])
                # 防御：右表按键去重（每子产品应仅 1 条），避免重复键交叉膨胀
                _df = _df.drop_duplicates(subset=['子产品ID'], keep='first')
                df_merged = df_merged.merge(_df, on='子产品ID', how='left')

        if logger:
            logger.info(f'[现金管理类导出] 合并后记录数: {len(df_merged)}')

        # 7. 字段排序
        df_merged = order_cash_mgmt_fields(df_merged)

        # 8. 保存到 Excel
        if output_path and not df_merged.empty:
            output_dir = _os.path.dirname(output_path)
            if output_dir and not _os.path.exists(output_dir):
                _os.makedirs(output_dir, exist_ok=True)
            # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
            with pd.ExcelWriter(output_path, engine='openpyxl') as _writer:
                df_merged.to_excel(_writer, index=False)
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(_writer.book)
            if logger:
                logger.info(f'[现金管理类导出] 已保存到: {output_path}')

        return df_merged

    finally:
        if _db_created_internally:
            try:
                db.condb.close()
            except Exception:
                pass
