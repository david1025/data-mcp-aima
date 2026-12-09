#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
net_value_utils - 净值数据导出共享工具模块

版本: v1.3.0
创建日期: 2026-07-24
最后更新: 2026-10-09（版本元数据对齐）

v1.3（2026-09-14）性能修复：
  - _query_latest_net_value_batch()：年份分表"每 sub_id 最新一条"改用窗口函数
    ROW_NUMBER() OVER (PARTITION BY sub_id ORDER BY net_worth_date DESC, id DESC)，
    替代原 correlated 子查询（`net_worth_date = (SELECT MAX(...) WHERE n2.sub_id = n.sub_id)`）。
    单批 500 由约 50s 降至约 1.5s，结果集等价；通用构造器见
    year_table_lookback.build_latest_per_key_sql()。

v1.2（2026-09-10）新增【份额锚定唯一性 / 到期日边界（规范 40.7）】：
  - require_same_sub_id()：K7-②——锚点 sub_id 一旦确定，后续所有以 sub_id 为主键的表
    必须取同一 sub_id，不一致即报错。
  - split_nav_after_maturity()：K8——分离"实际到期日之后仍有净值"的脏行（底层数据有误，
    不参与后续处理并提示）。

v1.1（2026-09-10）新增【净值新鲜度（样本时效）·任务级口径】：
  - 定义：按所选份额的「最新净值日期」距统计日的间隔判定净值是否新鲜，超窗视为停更剔除。
  - 性质：**任务级参数**——默认**不启用**；仅当用户提出净值更新及时性相关要求时，
    由用户确认「是否启用 + 窗口天数」后再启用（确认项『净值新鲜度口径』，source='user'）。
  - 提供：parse_nav_freshness_caliber() / require_nav_freshness_caliber() / filter_by_nav_freshness()。

功能：
  提供净值数据导出的共用逻辑，包括：
  1. 是否初始净值字段转义（默认自动包含）
  2. 最新净值数据查询（优先 is_initial=0，回退 is_initial=1）
  3. 历史净值区间查询（支持跨年份分表 UNION ALL）
  4. 净值字段顺序规范
  5. 数值格式化
  6. 净值新鲜度（样本时效）过滤（v1.1 新增，任务级）
  7. 份额锚定唯一性校验 + 到期日之后净值分离（v1.2 新增，规范 40.7）

依赖：data_extraction_utils（共享代码库）
使用：from net_value_utils import ...
"""

__version__ = '1.3.0'

# === 统一引导：通过 importlib.util + kb_path 注入共享路径 ===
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

from scripts import kb_path  # noqa: F401,E402
# ======================================================================

import pandas as pd
from typing import List, Optional, Tuple

from scripts.data_extraction_utils import apply_yes_no_columns, yes_no

# 倒序追溯通用模块（分年份表追溯方式专项 v1.0）
# v2.1.7 修复：删除未使用的导入
# - query_year_table_reverse, is_year_table_theme: 本模块用 build_years_desc + 自实现"找到就停"
# - YEAR_LOOKBACK_CUSTOM: 仅使用 EARLIEST/YEAR/PERIOD
# get_table_name_for_year: 用于 _get_table_name() 生成分表表名
from scripts.year_table_lookback import (
    build_years_desc as _build_years_desc,
    get_table_name_for_year,
    YEAR_LOOKBACK_EARLIEST,
    YEAR_LOOKBACK_YEAR,
    YEAR_LOOKBACK_PERIOD,
)


# ============================================================
# 常量定义
# ============================================================

# v2.1.7 显式接口：模块对外暴露的函数/常量
__all__ = [
    # 常量
    'NET_WORTH_TABLE_PREFIX',
    'CASH_NET_WORTH_TABLE',
    'EARLIEST_NET_WORTH_YEAR',
    'VALID_LOOKBACK_MODES',
    # is_initial 字段
    'transform_is_initial',
    # 查询函数
    'query_latest_net_value',
    'query_net_value_history',
    # 字段处理
    'rename_net_value_fields',
    'order_net_value_fields',
    'format_net_value_numbers',
    'get_net_value_number_formats',
    'get_net_value_date_fields',
    'NET_VALUE_RENAME_MAP',
    'NET_VALUE_EXPORT_FIELDS',
    # 追溯方式
    'LOOKBACK_MODE_TO_2019',
    'LOOKBACK_MODE_RECENT_YEARS',
    'LOOKBACK_MODE_TO_YEAR',
]

# 净值表名前缀（按年份分表）
NET_WORTH_TABLE_PREFIX = 'lh_dc_wealth_product_net_worth_history_'

# 现金管理类净值表
CASH_NET_WORTH_TABLE = 'lh_dc_wealth_product_net_worth_history_cash'

# 净值数据导出字段顺序（固定规则）
NET_VALUE_EXPORT_FIELDS = [
    # 1. 基础库产品基本信息（21字段，与 DEFAULT_BASIC_FIELDS_ORDER 一致）
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
    # 2. 净值数据字段（固定顺序）
    '净值日期',              # 净值统计日期
    '是否初始净值',           # 自动包含，中文转义
    '单位净值',
    '累计净值',
    '万份收益',
    '披露7日年化收益率（%）',
]

# 净值字段中文映射
NET_VALUE_RENAME_MAP = {
    'net_worth_date': '净值日期',
    'is_initial': '是否初始净值',
    'net_worth': '单位净值',
    'accumulated_net': '累计净值',
    'revenue_per_10k_share': '万份收益',
    'yield_7d': '披露7日年化收益率（%）',
    # v2.0.0（2026-11-11）：逐指标最近非空取值日期（仅当与"净值日期"不一致时出现）
    'accumulated_net_date': '累计净值日期',
    'revenue_date': '万份收益日期',
    'yield_7d_date': '披露7日年化收益率日期',
}

# 数值字段 Excel 格式
# v1.9 修订：根据用户反馈，单位净值/累计净值从 4 位小数提升为 6 位小数
#   修订原因：数据库存储为 decimal(18,8)（小数点后 8 位），4 位小数会丢失精度
#   范围：仅单位净值和累计净值 2 个字段
#   依据：净值数据导出底层逻辑 v1.9 §5.2
NET_VALUE_NUMBER_FORMATS = {
    '单位净值': '0.000000',
    '累计净值': '0.000000',
    '万份收益': '0.0000',
    '披露7日年化收益率（%）': '0.00',
}

# 日期字段集合
NET_VALUE_DATE_FIELDS = {'净值日期', '产品实际成立日期', '产品实际结束日期',
                         '累计净值日期', '万份收益日期', '披露7日年化收益率日期'}


# ============================================================
# 是否初始净值转义
# ============================================================

def transform_is_initial(df):
    """将 is_initial 字段转义为中文"是否初始净值"列（是/否）

    净值导出时默认自动包含此字段，无需用户额外请求。

    Args:
        df: 含 is_initial 列的 DataFrame

    Returns:
        DataFrame: 新增"是否初始净值"列（是/否），保留原始 is_initial 列
    """
    if df is None or df.empty:
        return df

    df = df.copy()

    if 'is_initial' not in df.columns:
        df['是否初始净值'] = None
        return df

    # 使用 yes_no 函数转义：1 -> 是，0 -> 否
    df['是否初始净值'] = df['is_initial'].apply(
        lambda v: '是' if (v is not None and not pd.isna(v) and int(v) == 1)
        else ('否' if v is not None and not pd.isna(v) else None)
    )

    return df


# 系统允许追溯的最早年份（数据库最早有净值数据的年份）
EARLIEST_NET_WORTH_YEAR = 2019

# 追溯模式常量
LOOKBACK_MODE_TO_2019 = 'to_2019'        # 追溯至2019年
LOOKBACK_MODE_RECENT_YEARS = 'recent_years'  # 追溯最近N年
LOOKBACK_MODE_TO_YEAR = 'to_year'         # 追溯至指定年份

VALID_LOOKBACK_MODES = (LOOKBACK_MODE_TO_2019, LOOKBACK_MODE_RECENT_YEARS, LOOKBACK_MODE_TO_YEAR)


# ============================================================
# 净值数据查询
# ============================================================

def _get_table_name(year: int) -> str:
    """获取指定年份的净值表名"""
    return get_table_name_for_year(NET_WORTH_TABLE_PREFIX + '{year}', year, year_param='year')


def _get_lookback_years(statistics_date: str, lookback_mode: str,
                         lookback_value: Optional[int] = None,
                         lookback_start_year: int = EARLIEST_NET_WORTH_YEAR) -> List[int]:
    """根据用户确认的追溯模式，计算需要查询的年份列表（v2.1.7 重构为通用追溯）

    追溯时间范围必须由用户通过互动确认项确认，本函数已重构为调用
    通用 `year_table_lookback.build_years_desc`：

    映射关系（净值 → 通用）：
      - 'to_2019'      → YEAR_LOOKBACK_EARLIEST (追溯到最早)
      - 'recent_years' → YEAR_LOOKBACK_PERIOD   (追溯到指定期限)
      - 'to_year'      → YEAR_LOOKBACK_YEAR     (追溯到指定年份)

    Args:
        statistics_date: 统计日期 YYYY-MM-DD
        lookback_mode: 追溯模式（必须为 VALID_LOOKBACK_MODES 之一）
        lookback_value: 追溯参数值（recent_years 模式为年数N，to_year 模式为目标年份，to_2019 模式忽略）
        lookback_start_year: 系统允许追溯的最早年份（防止越界）

    Returns:
        List[int]: 倒序年份列表（如 [2026, 2025, 2024]）

    Raises:
        ValueError: lookback_mode 无效或 lookback_value 缺失
    """
    if lookback_mode not in VALID_LOOKBACK_MODES:
        raise ValueError(
            f'lookback_mode 必须为 {VALID_LOOKBACK_MODES} 之一，当前值: {lookback_mode}'
        )

    # 映射净值追溯方式到通用追溯方式
    mode_map = {
        LOOKBACK_MODE_TO_2019: (YEAR_LOOKBACK_EARLIEST, None),
        LOOKBACK_MODE_RECENT_YEARS: (YEAR_LOOKBACK_PERIOD, lookback_value),
        LOOKBACK_MODE_TO_YEAR: (YEAR_LOOKBACK_YEAR, lookback_value),
    }
    general_mode, general_param = mode_map[lookback_mode]

    # 校验参数
    if general_mode == YEAR_LOOKBACK_PERIOD and (general_param is None or general_param < 1):
        raise ValueError(f'recent_years 模式需要 lookback_value（年数N >= 1），当前值: {lookback_value}')
    if general_mode == YEAR_LOOKBACK_YEAR and general_param is None:
        raise ValueError(f'to_year 模式需要 lookback_value（目标年份），当前值: {lookback_value}')

    # 调用通用函数（保证倒序）
    return _build_years_desc(
        target_date=statistics_date,
        trace_mode=general_mode,
        trace_param=general_param,
        start_year=lookback_start_year,
    )


def query_latest_net_value(db, sub_ids: List[str], statistics_date: str,
                           prefer_is_initial_0: bool = True,
                           lookback_mode: str = None,
                           lookback_value: Optional[int] = None,
                           lookback_start_year: int = EARLIEST_NET_WORTH_YEAR,
                           batch_size: int = 500,
                           logger=None) -> pd.DataFrame:
    """查询每子产品在统计日期及之前的最新净值数据

    支持跨年份分表追溯查询。追溯时间范围必须由用户通过互动确认项确认（三选一）：
      - 'to_2019': 追溯至2019年
      - 'recent_years': 追溯最近N年（lookback_value=N）
      - 'to_year': 追溯至指定年份（lookback_value=目标年份）

    每个子产品取追溯范围内 net_worth_date 最大的一条记录。

    当 prefer_is_initial_0=True（默认）时，优先筛选 is_initial=0（披露净值）的记录；
    若 is_initial=0 无数据，回退查询 is_initial=1（成立净值）作为兜底。

    数据追溯时间范围通过互动确认项的"历史追溯范围"确认（见底层逻辑文档第7章）。

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品ID列表
        statistics_date: 统计日期 YYYY-MM-DD
        prefer_is_initial_0: 是否优先 is_initial=0（默认 True）
        lookback_mode: 追溯模式（to_2019 / recent_years / to_year），必须由用户确认
        lookback_value: 追溯参数值（recent_years 为年数，to_year 为目标年份，to_2019 忽略）
        lookback_start_year: 系统允许追溯的最早年份（默认2019）
        batch_size: 分段查询批量大小
        logger: 日志对象

    Returns:
        DataFrame: 净值数据（含 sub_id, net_worth_date, is_initial, net_worth,
                   accumulated_net, revenue_per_10k_share, yield_7d）

    Raises:
        ValueError: lookback_mode 未指定或无效
    """
    if not sub_ids:
        return pd.DataFrame()

    if lookback_mode is None:
        raise ValueError(
            'lookback_mode 未指定。追溯时间范围必须由用户通过互动确认项确认，'
            f'可选模式: {VALID_LOOKBACK_MODES}'
        )

    # 计算需要查询的年份列表（从近到远）
    years = _get_lookback_years(statistics_date, lookback_mode, lookback_value, lookback_start_year)
    if logger:
        logger.info(f'[净值追溯] 统计日期={statistics_date}, 模式={lookback_mode}, 查询年份: {years}')

    # 优先查询的 is_initial 值
    primary_is_initial = 0 if prefer_is_initial_0 else 1
    fallback_is_initial = 1 if prefer_is_initial_0 else 0

    # 待查询的子产品列表（逐年份缩减，已找到数据的子产品不再追溯）
    remaining_sub_ids = list(sub_ids)
    df_result = pd.DataFrame()

    # 逐年查询，从统计日期所在年份开始向前追溯
    for year in years:
        if not remaining_sub_ids:
            break

        table_name = _get_table_name(year)

        # 第一轮：优先查询 primary_is_initial
        df_primary = _query_latest_net_value_batch(
            db, remaining_sub_ids, statistics_date, table_name,
            is_initial_filter=primary_is_initial,
            batch_size=batch_size, logger=logger
        )

        if not df_primary.empty:
            df_result = pd.concat([df_result, df_primary], ignore_index=True)
            # 移除已找到数据的子产品
            found_sub_ids = set(df_primary['sub_id'].unique())
            remaining_sub_ids = [s for s in remaining_sub_ids if s not in found_sub_ids]

        # 对仍未找到数据的子产品，尝试回退查询 fallback_is_initial
        if remaining_sub_ids and prefer_is_initial_0:
            df_fallback = _query_latest_net_value_batch(
                db, remaining_sub_ids, statistics_date, table_name,
                is_initial_filter=fallback_is_initial,
                batch_size=batch_size, logger=logger
            )
            if not df_fallback.empty:
                df_result = pd.concat([df_result, df_fallback], ignore_index=True)
                found_sub_ids = set(df_fallback['sub_id'].unique())
                remaining_sub_ids = [s for s in remaining_sub_ids if s not in found_sub_ids]

        if logger and remaining_sub_ids and year != years[-1]:
            logger.info(f'[净值追溯] {year}年: 仍有 {len(remaining_sub_ids)} 个子产品无数据，继续追溯至 {year-1}年')

    # 合并后，每个子产品只保留 net_worth_date 最大的一条
    if not df_result.empty and 'sub_id' in df_result.columns and 'net_worth_date' in df_result.columns:
        df_result = df_result.sort_values('net_worth_date', ascending=False)
        df_result = df_result.drop_duplicates(subset=['sub_id'], keep='first')
        df_result = df_result.reset_index(drop=True)

    if logger and remaining_sub_ids:
        logger.info(f'[净值追溯] {len(remaining_sub_ids)} 个子产品在追溯范围内无净值数据')

    return df_result


def _query_latest_net_value_batch(db, sub_ids: List[str], statistics_date: str,
                                   table_name: str, is_initial_filter: int,
                                   batch_size: int = 500,
                                   logger=None) -> pd.DataFrame:
    """批量查询最新净值（内部函数，按 is_initial 筛选）

    v2.0.0（2026-11-11，用户确认 E1=② / E2 / E3）：
      「最近一条非空值」口径——单位净值 / 累计净值 / 万份收益 / 披露7日年化
      四列各自取"统计日及之前该列最近一条非空（IS NOT NULL 且非空字符串）记录"，
      并各自携带取值日期（`net_worth_date` / `accumulated_net_date` /
      `revenue_date` / `yield_7d_date`）。回退范围仍由 lookback_mode（追溯范围）限定。
    """
    df_result = pd.DataFrame()

    for i in range(0, len(sub_ids), batch_size):
        batch = sub_ids[i:i + batch_size]
        batch_str = ','.join([f"'{s}'" for s in batch])
        # v1.2 性能修复：窗口函数取每 sub_id 最新一条，替代原 correlated 子查询
        # （原写法在千万级年份分表上按候选行逐行求 MAX，单批 500 约 50s；
        #  窗口函数结果等价，单批约 1.5s。参见 year_table_lookback.build_latest_per_key_sql）
        # v2.0.0：改为逐列"最近非空"，四列各带日期
        def _nn(col):
            return f"({col} IS NOT NULL AND CAST({col} AS CHAR) <> '')"

        sql = f"""
            SELECT sub_id,
                   MAX(CASE WHEN rn_nw = 1 THEN net_worth_date END) AS net_worth_date,
                   MAX(CASE WHEN rn_nw = 1 THEN net_worth END) AS net_worth,
                   MAX(CASE WHEN rn_an = 1 THEN net_worth_date END) AS accumulated_net_date,
                   MAX(CASE WHEN rn_an = 1 THEN accumulated_net END) AS accumulated_net,
                   MAX(CASE WHEN rn_rv = 1 THEN net_worth_date END) AS revenue_date,
                   MAX(CASE WHEN rn_rv = 1 THEN revenue_per_10k_share END) AS revenue_per_10k_share,
                   MAX(CASE WHEN rn_y7 = 1 THEN net_worth_date END) AS yield_7d_date,
                   MAX(CASE WHEN rn_y7 = 1 THEN yield_7d END) AS yield_7d,
                   MAX(is_initial) AS is_initial
            FROM (
                SELECT sub_id, net_worth_date, net_worth, accumulated_net,
                       revenue_per_10k_share, yield_7d, is_initial,
                       ROW_NUMBER() OVER (PARTITION BY sub_id
                           ORDER BY CASE WHEN {_nn('net_worth')} THEN net_worth_date END DESC) AS rn_nw,
                       ROW_NUMBER() OVER (PARTITION BY sub_id
                           ORDER BY CASE WHEN {_nn('accumulated_net')} THEN net_worth_date END DESC) AS rn_an,
                       ROW_NUMBER() OVER (PARTITION BY sub_id
                           ORDER BY CASE WHEN {_nn('revenue_per_10k_share')} THEN net_worth_date END DESC) AS rn_rv,
                       ROW_NUMBER() OVER (PARTITION BY sub_id
                           ORDER BY CASE WHEN {_nn('yield_7d')} THEN net_worth_date END DESC) AS rn_y7
                FROM {table_name}
                WHERE sub_id IN ({batch_str})
                  AND valid = 1
                  AND is_initial = {is_initial_filter}
                  AND net_worth_date <= '{statistics_date}'
            ) ranked
            GROUP BY sub_id
        """
        try:
            r = db.read_data(sql)
            if r:
                _df = pd.DataFrame(r)
                # 各列日期一致时并入净值日期（E2：一致共用、不一致各列独立）
                _cols = ['net_worth_date', 'accumulated_net_date', 'revenue_date', 'yield_7d_date']
                for _c in _cols:
                    if _c in _df.columns:
                        _df[_c] = pd.to_datetime(_df[_c], errors='coerce')
                _diff = pd.Series(False, index=_df.index)
                for _c in _cols[1:]:
                    if _c in _df.columns:
                        _b = _df['net_worth_date'].notna() & _df[_c].notna()
                        _diff |= (_b & (_df['net_worth_date'] != _df[_c]))
                if not bool(_diff.any()):
                    _df = _df.drop(columns=[c for c in _cols[1:] if c in _df.columns])
                df_result = pd.concat([df_result, _df], ignore_index=True)
        except Exception as e:
            if logger:
                logger.warn(f'[净值查询] 批次 {i}-{i+len(batch)} 失败: {e}')

    return df_result


def query_net_value_counts(db, sub_ids: List[str], statistics_date: str,
                           lookback_mode: str = None,
                           lookback_value: Optional[int] = None,
                           lookback_start_year: int = EARLIEST_NET_WORTH_YEAR,
                           batch_size: int = 500,
                           logger=None) -> pd.DataFrame:
    """（v1.3.0 新增）统计每子产品在追溯范围内的「净值数量」与「万份收益数量」。

    - 净值数量(nv_count)   = valid=1 的净值记录条数；
    - 万份收益数量(rev_count) = valid=1 且 revenue_per_10k_share 非空的条数。
    跨年份分表 UNION 后按 sub_id 汇总（net_worth_date <= statistics_date），
    与 query_latest_net_value 的取值范围（lookback_mode）保持一致。

    Returns:
        DataFrame: 列 = sub_id, nv_count, rev_count
    """
    if not sub_ids:
        return pd.DataFrame(columns=['sub_id', 'nv_count', 'rev_count'])

    if lookback_mode is None:
        raise ValueError(
            'lookback_mode 未指定。追溯时间范围必须由用户通过互动确认项确认，'
            f'可选模式: {VALID_LOOKBACK_MODES}'
        )

    years = _get_lookback_years(statistics_date, lookback_mode, lookback_value, lookback_start_year)
    if logger:
        logger.info(f'[净值计数] 统计日期={statistics_date}, 模式={lookback_mode}, 查询年份: {years}')

    df_all = pd.DataFrame()
    for year in years:
        table_name = _get_table_name(year)
        for i in range(0, len(sub_ids), batch_size):
            batch = sub_ids[i:i + batch_size]
            batch_str = ','.join([f"'{s}'" for s in batch])
            sql = f"""
                SELECT sub_id,
                       COUNT(*) AS nv_count,
                       SUM(CASE WHEN revenue_per_10k_share IS NOT NULL THEN 1 ELSE 0 END) AS rev_count
                FROM {table_name}
                WHERE sub_id IN ({batch_str})
                  AND valid = 1
                  AND net_worth_date <= '{statistics_date}'
                GROUP BY sub_id
            """
            try:
                r = db.read_data(sql)
                if r:
                    df_all = pd.concat([df_all, pd.DataFrame(r)], ignore_index=True)
            except Exception as e:
                if logger:
                    logger.warn(f'[净值计数] {year}年 批次 {i}-{i+len(batch)} 失败: {e}')

    if df_all.empty:
        return pd.DataFrame(columns=['sub_id', 'nv_count', 'rev_count'])

    df_all['nv_count'] = pd.to_numeric(df_all['nv_count'], errors='coerce').fillna(0)
    df_all['rev_count'] = pd.to_numeric(df_all['rev_count'], errors='coerce').fillna(0)
    out = df_all.groupby('sub_id', as_index=False)[['nv_count', 'rev_count']].sum()
    if logger:
        logger.info(f'[净值计数] 命中 {len(out)} 个子产品')
    return out


def query_net_value_history(db, sub_ids: List[str], date_start: str, date_end: str,
                             batch_size: int = 500,
                             logger=None) -> pd.DataFrame:
    """查询指定日期区间的全部净值历史（支持跨年份分表）

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品ID列表
        date_start: 起始日期 YYYY-MM-DD
        date_end: 结束日期 YYYY-MM-DD
        batch_size: 分段查询批量大小
        logger: 日志对象

    Returns:
        DataFrame: 全部净值历史记录
    """
    if not sub_ids:
        return pd.DataFrame()

    start_year = int(date_start[:4])
    end_year = int(date_end[:4])
    years = list(range(start_year, end_year + 1))

    df_all = pd.DataFrame()

    for year in years:
        table_name = _get_table_name(year)
        for i in range(0, len(sub_ids), batch_size):
            batch = sub_ids[i:i + batch_size]
            batch_str = ','.join([f"'{s}'" for s in batch])
            sql = f"""
                SELECT sub_id, net_worth_date, net_worth, accumulated_net,
                       revenue_per_10k_share, yield_7d, is_initial
                FROM {table_name}
                WHERE sub_id IN ({batch_str})
                  AND valid = 1
                  AND net_worth_date >= '{date_start}'
                  AND net_worth_date <= '{date_end}'
                ORDER BY sub_id, net_worth_date, is_initial
            """
            try:
                r = db.read_data(sql)
                if r:
                    df_all = pd.concat([df_all, pd.DataFrame(r)], ignore_index=True)
            except Exception as e:
                if logger:
                    logger.warn(f'[净值历史] {table_name} 批次 {i} 失败: {e}')

    return df_all


# ============================================================
# 净值字段重命名与排序
# ============================================================

def rename_net_value_fields(df) -> 'pd.DataFrame':
    """将净值数据库字段名重命名为中文导出字段名

    Args:
        df: 含数据库字段名的 DataFrame

    Returns:
        DataFrame: 重命名后的 DataFrame
    """
    if df is None or df.empty:
        return df
    return df.rename(columns=NET_VALUE_RENAME_MAP)


def order_net_value_fields(df, custom_order: Optional[List[str]] = None) -> 'pd.DataFrame':
    """按规范顺序排列净值导出字段

    除非用户明确指定其他排序方式（custom_order），否则严格遵循固定顺序：
    产品基本信息 -> 净值统计日期 -> 是否是初始净值 -> 单位净值 -> 累计净值 -> 万份收益 -> 披露7日年化收益率

    Args:
        df: 含中文字段名的 DataFrame
        custom_order: 用户自定义字段顺序（可选）

    Returns:
        DataFrame: 按规范顺序排列的 DataFrame
    """
    if df is None or df.empty:
        return df

    order = custom_order if custom_order else NET_VALUE_EXPORT_FIELDS
    existing = [c for c in order if c in df.columns]
    extra = [c for c in df.columns if c not in order]
    return df[existing + extra].copy()


# ============================================================
# 数值格式化
# ============================================================

def format_net_value_numbers(df) -> 'pd.DataFrame':
    """将净值数值字段转换为正确的数据类型

    Args:
        df: 含中文字段名的 DataFrame

    Returns:
        DataFrame: 数值字段已转换类型的 DataFrame
    """
    if df is None or df.empty:
        return df

    df = df.copy()
    numeric_fields = ['单位净值', '累计净值', '万份收益', '披露7日年化收益率（%）']
    for col in numeric_fields:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    return df


def get_net_value_number_formats() -> dict:
    """返回净值数值字段的 Excel number_format 映射"""
    return dict(NET_VALUE_NUMBER_FORMATS)


# v2.1.18 新增：唯一性检查键动态生成（净值数据导出底层逻辑 §13.3）
#   文档规范：
#     - sub（子产品）: ['子产品ID', '净值日期']
#     - product（母产品）: ['产品ID', '净值日期']
#   修复：v2.1.18 之前此函数仅在文档中定义，实际未实现，导致
#        R012 用户自定义字段组合检查时回退到默认 2 字段（[登记编码, 发行机构销售代码]），
#        出现误报"重复记录"（实际每个子产品的多日期数据是合法的）
def get_uniqueness_keys(dimension: str, history_mode: bool = False) -> list:
    """根据产品维度动态生成唯一性检查键（§13.3）

    Args:
        dimension: 'sub'（子产品）或 'product'（母产品）
        history_mode: 是否为区间历史模式（v2.1.18 新增）

    Returns:
        唯一性检查键列表
            - sub + history_mode=True: ['子产品ID', '净值日期']
            - sub + history_mode=False: ['子产品ID']
            - product + history_mode=True: ['产品ID', '净值日期']
            - product + history_mode=False: ['产品ID']
    """
    if dimension == 'sub':
        base_keys = ['子产品ID']
    elif dimension == 'product':
        base_keys = ['产品ID']
    else:
        raise ValueError(f'不支持的维度: {dimension}')

    if history_mode:
        base_keys.append('净值日期')

    return base_keys


def get_net_value_date_fields() -> set:
    """返回净值日期字段集合（用于 Excel 日期格式化）"""
    return set(NET_VALUE_DATE_FIELDS)


# ============================================================
# 净值新鲜度（样本时效）· 任务级口径（v1.1 新增）
#
# 性质：**任务级参数**，不是全局固定口径。
#   - 默认**不启用**（DEFAULT_NAV_FRESHNESS_ENABLED = False）；
#   - 仅当用户提出"净值更新及时性/停更/新鲜度"等要求时，由用户指定具体口径
#     （是否启用 + 窗口天数），经确认项『净值新鲜度口径』以 source='user' 登记后启用；
#   - 判定以所选**份额**的「最新净值日期」为准：保留 ∈ [统计日 - 窗口天数, 统计日] 的行；
#   - 与"存续"是叠加关系（到期剔除 ∧ 新鲜度剔除），不可互相替代。
# ============================================================

# 确认项名称（confirmation_checklist『样本口径确认项』）
CONFIRM_ITEM_NAV_FRESHNESS_CALIBER = '净值新鲜度口径'

# 口径内部标识
NAV_FRESHNESS_DISABLED = 'disabled'   # 不启用（默认）
NAV_FRESHNESS_ENABLED = 'enabled'     # 启用（窗口由用户指定）

# 默认值：不启用、无窗口
DEFAULT_NAV_FRESHNESS_ENABLED = False
DEFAULT_NAV_FRESHNESS_WINDOW_DAYS = None

# 用户可见中文选项 → 内部标识
NAV_FRESHNESS_LABEL_TO_CODE = {
    '不启用': NAV_FRESHNESS_DISABLED,
    '启用': NAV_FRESHNESS_ENABLED,
}

# 净值日期列候选（判定新鲜度所用列）
NAV_FRESHNESS_DATE_COLUMNS = ('最新净值日期', '未插值最新净值日期', '净值日期')


def _to_ts(value):
    """日期值归一化（兼容字符串/date/datetime/NaT），不可解析返回 pd.NaT。"""
    if value is None:
        return pd.NaT
    try:
        return pd.to_datetime(value, errors='coerce')
    except (ValueError, TypeError):
        return pd.NaT


def parse_nav_freshness_caliber(label, window_days=None):
    """把『净值新鲜度口径』确认项取值归一化为 (enabled, window_days)。

    兼容两种入参：
      ① 中文选项原文（含'不启用'/'启用'字样）；
      ② 已归一化的内部标识（disabled/enabled）。
    窗口天数可单独经 window_days 传入；也可在 label 中携带（如"启用 30 天"）。

    Args:
        label: 确认项取值
        window_days: 窗口天数（整数；启用时必填，未传则尝试从 label 解析）

    Returns:
        (enabled: bool, window_days: Optional[int])

    Raises:
        ValueError: 取值无法识别；或启用但窗口天数缺失/非法。
    """
    if label is None:
        raise ValueError('净值新鲜度口径为空：请通过 AskUserQuestion 确认「不启用」或「启用 + 窗口天数」')
    text = str(label).strip()
    enabled = None
    for key, code in NAV_FRESHNESS_LABEL_TO_CODE.items():
        if key in text:
            enabled = (code == NAV_FRESHNESS_ENABLED)
            break
    if enabled is None:
        low = text.lower()
        if low in (NAV_FRESHNESS_DISABLED, NAV_FRESHNESS_ENABLED):
            enabled = (low == NAV_FRESHNESS_ENABLED)
    if enabled is None:
        raise ValueError(f'无法识别的净值新鲜度口径：{text!r}（应为 不启用/启用 之一）')

    if not enabled:
        return False, None

    # 启用：窗口天数必填（优先显式入参，其次从文本解析，如 "启用 30 天"）
    days = window_days
    if days is None:
        import re
        m = re.search(r'(\d+)\s*天', text)
        if m:
            days = int(m.group(1))
    if days is None:
        raise ValueError('净值新鲜度口径启用时必须指定窗口天数（如 30 天），不得使用默认值')
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise ValueError(f'净值新鲜度窗口天数非法：{window_days!r}')
    if days <= 0:
        raise ValueError(f'净值新鲜度窗口天数必须为正整数：{days}')
    return True, days


def require_nav_freshness_caliber(required_enabled: bool,
                                  required_window_days=None):
    """K6 门禁：启用净值新鲜度过滤前，强制校验口径已由用户主动确认且一致。

    - required_enabled=False（不启用，默认）：直接返回 (False, None)，无需确认；
    - required_enabled=True：要求确认项『净值新鲜度口径』已以 source='user' 登记且为"启用"，
      窗口天数以**用户确认值**为准（required_window_days 仅作一致性校验，若给定则须相等）。

    Args:
        required_enabled: 本次代码是否要启用净值新鲜度过滤
        required_window_days: 本次代码声明的窗口天数（可选，用于一致性校验）

    Returns:
        (enabled: bool, window_days: Optional[int])

    Raises:
        RuntimeError: 需要启用但未由用户确认，或确认值与实现不一致。
        ImportError: 非 AI 人工环境（无 confirmation_status）时按 required 放行。
    """
    if not required_enabled:
        return False, None

    # 非 AI 人工终端（无确认模块）不阻断；仅 AI 任务链路强制执行。
    try:
        from confirmation_status import is_item_active_confirmed, get_records
    except ImportError:
        return True, required_window_days

    if not is_item_active_confirmed(CONFIRM_ITEM_NAV_FRESHNESS_CALIBER):
        raise RuntimeError(
            f'净值新鲜度门禁拦截：启用净值时效过滤前，必须由用户通过 AskUserQuestion '
            f'确认「是否启用 + 窗口天数」，并在 user_confirmation_context 内以 source="user" '
            f'注册「{CONFIRM_ITEM_NAV_FRESHNESS_CALIBER}」。默认不启用，不得静默启用。'
        )
    record = get_records().get(CONFIRM_ITEM_NAV_FRESHNESS_CALIBER)
    label = getattr(record, 'value', '') if record else ''
    enabled, days = parse_nav_freshness_caliber(label)
    if not enabled:
        raise RuntimeError(
            f'净值新鲜度口径与实现不符：用户确认为「不启用」，但本次代码要求启用过滤。'
        )
    if required_window_days is not None and int(required_window_days) != int(days):
        raise RuntimeError(
            f'净值新鲜度窗口与用户确认不一致：用户确认={days} 天，本次实现={required_window_days} 天。'
            f'请以用户确认值为准，或重新 AskUserQuestion 更改「{CONFIRM_ITEM_NAV_FRESHNESS_CALIBER}」。'
        )
    return True, days


def filter_by_nav_freshness(df, as_of_date, window_days=None,
                            enabled=DEFAULT_NAV_FRESHNESS_ENABLED,
                            nav_date_col=None):
    """按净值新鲜度剔除样本（任务级口径，v1.1 新增）。

    保留条件：所选份额的「最新净值日期」∈ `[统计日 - window_days, 统计日]`；
    最新净值日期为空、不可解析、早于下界或晚于统计日的行一律剔除（视为停更/异常）。

    Args:
        df: 底稿 DataFrame（需含净值日期列，默认按 NAV_FRESHNESS_DATE_COLUMNS 探测）
        as_of_date: 统计日期（YYYY-MM-DD，必填）
        window_days: 窗口天数（启用时必填，正整数）
        enabled: 是否启用（默认 False=不启用，原样返回）
        nav_date_col: 净值日期列名（None=自动探测）

    Returns:
        DataFrame：过滤后的底稿（index 已重置）；未启用时返回原 df（不复制语义变更）

    Raises:
        ValueError: enabled=True 但 as_of_date 缺失/非法，或 window_days 缺失/非法，
            或找不到净值日期列。
    """
    if not enabled:
        return df
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df

    as_of_ts = _to_ts(as_of_date)
    if pd.isna(as_of_ts):
        raise ValueError('净值新鲜度过滤启用时必须提供合法统计日期 as_of_date')
    if window_days is None:
        raise ValueError('净值新鲜度过滤启用时必须提供 window_days（窗口天数）')
    try:
        window_days = int(window_days)
    except (TypeError, ValueError):
        raise ValueError(f'净值新鲜度窗口天数非法：{window_days!r}')
    if window_days <= 0:
        raise ValueError(f'净值新鲜度窗口天数必须为正整数：{window_days}')

    col = nav_date_col
    if col is None:
        for cand in NAV_FRESHNESS_DATE_COLUMNS:
            if cand in df.columns:
                col = cand
                break
    if col is None or col not in df.columns:
        raise ValueError(
            f'找不到净值日期列（候选：{NAV_FRESHNESS_DATE_COLUMNS}），无法执行净值新鲜度过滤'
        )

    cutoff = as_of_ts - pd.Timedelta(days=window_days)
    nav_ts = df[col].apply(_to_ts)
    keep = nav_ts.notna() & (nav_ts >= cutoff) & (nav_ts <= as_of_ts)
    return df[keep].reset_index(drop=True)


# ============================================================
# 份额锚定唯一性 / 到期日边界（规范 40.7，v1.2 新增）
#
# K7-②：一行数据的 sub_id 锚点一旦确定，该行**所有以 sub_id 为主键的表**
#   （净值、指标、费率、业绩基准、评价、规模、申赎等）必须取**同一个 sub_id**；
#   禁止"资格用一个 sub_id、指标用另一个"或"用产品级宽表最新态"混排。
# K8：到期判定以实际到期日期为准——母产品维度看母产品自身的 actual_end_date，
#   子产品（份额）维度看子产品自身的 actual_end_date，各看各的字段；
#   **净值日期不得晚于本份额的实际到期日期**，晚于者属**底层数据有误**：
#   不参与后续处理（过滤剔除）并作为检查项提示。
# ============================================================

# 实际结束日期列候选（到期日边界判定用）
MATURITY_END_DATE_COLUMNS = (
    '子产品实际结束日期', '产品实际结束日期',
    '实际结束日期', 'actual_end_date',
)


def require_same_sub_id(anchor_sub_id, sub_ids, context: str = '') -> str:
    """K7-② 份额锚定唯一性：校验后续各表所用 sub_id 与锚点完全一致。

    锚点 sub_id 一旦确定，后续所有以 sub_id 为主键的表必须取同一 sub_id；
    出现任何不同 sub_id 即报错（禁止混排/错配）。

    Args:
        anchor_sub_id: 锚点 sub_id（本行确定使用的份额）
        sub_ids: 后续表实际使用的 sub_id 集合（可含 None，None 忽略）
        context: 出错时的上下文说明（可选，如"净值表/费率表"）

    Returns:
        归一化后的锚点 sub_id（字符串）

    Raises:
        ValueError: 锚点为空；或存在与锚点不一致的 sub_id。
    """
    if anchor_sub_id is None or str(anchor_sub_id).strip() == '':
        raise ValueError('份额锚点 sub_id 为空，无法校验份额锚定唯一性（规范 40.7）')
    anchor = str(anchor_sub_id)
    bad = sorted({str(s) for s in (sub_ids or [])
                  if s is not None and str(s).strip() != '' and str(s) != anchor})
    if bad:
        suffix = f'（{context}）' if context else ''
        raise ValueError(
            f'份额锚定不一致{suffix}：锚点 sub_id={anchor}，但出现了不同 sub_id：{bad}。'
            f'规范 40.7 要求同一行所有以 sub_id 为主键的表必须取同一 sub_id。'
        )
    return anchor


def split_nav_after_maturity(df, end_date_col=None, nav_date_col=None):
    """K8：分离"实际到期日之后仍有净值"的脏行（底层数据有误）。

    判定：结束日期非空 且 净值日期 > 结束日期 → 脏行（不参与后续处理）。
    净值日期为空、结束日期为空、或净值日期 ≤ 结束日期 → 视为正常保留。

    Args:
        df: 底稿 DataFrame
        end_date_col: 实际结束日期列（None=按 MATURITY_END_DATE_COLUMNS 探测）
        nav_date_col: 净值日期列（None=按 NAV_FRESHNESS_DATE_COLUMNS 探测）

    Returns:
        (clean_df, dirty_df)：干净行 / 脏行（均 reset_index）
        找不到日期列时返回 (df, 空 DataFrame)。
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df, pd.DataFrame()

    end_col = end_date_col
    if end_col is None:
        for cand in MATURITY_END_DATE_COLUMNS:
            if cand in df.columns:
                end_col = cand
                break
    nav_col = nav_date_col
    if nav_col is None:
        for cand in NAV_FRESHNESS_DATE_COLUMNS:
            if cand in df.columns:
                nav_col = cand
                break
    if end_col is None or nav_col is None or end_col not in df.columns or nav_col not in df.columns:
        return df, pd.DataFrame()

    end_ts = df[end_col].apply(_to_ts)
    nav_ts = df[nav_col].apply(_to_ts)
    dirty_mask = end_ts.notna() & nav_ts.notna() & (nav_ts > end_ts)
    clean = df[~dirty_mask].reset_index(drop=True)
    dirty = df[dirty_mask].reset_index(drop=True)
    return clean, dirty
