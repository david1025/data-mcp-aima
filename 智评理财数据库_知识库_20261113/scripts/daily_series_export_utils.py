#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
daily_series_export_utils - 逐日序列宽表导出共享工具

版本: v1.4.0
创建日期: 2026-09-17
最后更新: 2026-10-09

功能（「指定字段在日期序列形式下展示」的通用能力，纯函数 + 可单测）：
  1. 逐日网格构建            build_daily_grid()
  2. 成立日截断基准解析      resolve_establishment_field() / resolve_cutoff_spec()
  3. 成立日截断映射与过滤    build_cutoff_map() / apply_cutoff()
  4. 当日精确匹配 + 向左前向填充（含跨年回溯） build_daily_matrix()
  5. 按日期分块组装宽表      build_daily_wide()
  6. 两行表头写入（日期横向合并 + 指标名）   write_daily_sheet()
  7. 首日为空原因核查（4 情形判定，连库回溯由调用方注入） first_day_audit()
  8. 逐日序列检查（R096/R097/R098）run_daily_series_checks()
  9. 禁填充字段识别（单位/累计净值、万份收益 / 七日年化：空值即空值） is_no_fill_value() / resolve_fill_mode()
 10. 到期日右边界截断（到期后无逐日数据，一律空值） resolve_maturity_field() /
     build_end_cutoff_map() / apply_end_cutoff() / mask_after_end()

依据：
  - 用户 2026-09-17 裁定：「主要面对的是指定字段在日期序列的形式下展示」
  - 用户 2026-09-17 补充口径：「使用母产品规模，则使用母产品的实际成立日期；
    使用子产品规模，则使用子产品的实际成立日期进行相关的限制和检查」
  - 用户 2026-09-17 追加口径①：「万分收益、7日年化收益率不能进行向后填充，空值就是空值」
  - 用户 2026-09-17 追加口径②：「产品已到期，到期日之后不应再有逐日序列数据，应均为空值」
    （到期基准与成立日基准同维度：母产品规模 → 母产品实际结束日期；其余 → 产品实际结束日期）
  - 用户 2026-10-09 追加：「单位净值 / 累计净值为当日披露值，不填充；逐日序列展示支持净值指标」
    （FILL_POLICY_BY_METRIC 观察型新增 单位净值 / 累计净值）
  - 《逐日序列展示导出底层逻辑》（2、业务数据导出/逐日序列展示/）
  - 检查规则 R096（数据日期不得早于成立日）/ R097（逐日宽表首日空值与序列连续性）/ R098（存续右边界：到期日后仍有值）——同落 `temporal_consistency_rules.py`
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

__version__ = '1.4.0'

# ============================================================
# 确认项选项注册表（逐日序列确认项 4 项，与 confirmation_checklist 同源）
# ============================================================

# ① 行维度（用户确认驱动；与通用确认项「产品维度」同源）
#    行维度是全部后续口径的分叉点，见《逐日序列展示导出底层逻辑》§3.1 决策流
ROW_DIMENSIONS: Dict[str, Dict[str, Any]] = {
    'sub': {
        'name': '子产品维度',
        'row_grain': '一行 = 一个子产品（sub_id）',
        'key_cols': ('登记编码', '发行机构销售代码'),
        'sort_cols': (('登记编码', True), ('发行机构销售代码', True)),
        'product_dimension': 'sub',
        'scale_dimension': 'sub',
        'needs_representative_sub': False,
        'basic_block_kind': 'sub',      # 21 默认 + 2 派生 + 过滤字段
    },
    'product': {
        'name': '母产品维度',
        'row_grain': '一行 = 一个母产品（product_id / product_code）',
        'key_cols': ('登记编码',),
        'sort_cols': (('登记编码', True),),
        'product_dimension': 'product',
        'scale_dimension': 'product',
        'needs_representative_sub': True,   # 规范 47：main_flag DESC → is_initial DESC → sub_id ASC 取首条
        'basic_block_kind': 'product',      # 21 默认 + 过滤字段（无 2 派生字段）
    },
}
DEFAULT_ROW_DIMENSION = 'sub'


def resolve_row_dimension(value: Optional[str], default: str = DEFAULT_ROW_DIMENSION) -> str:
    """归一化行维度取值（兼容中英文与常见别名），非法值回落默认并保持稳定。"""
    if not value:
        return default
    s = str(value).strip().lower()
    if s in ROW_DIMENSIONS:
        return s
    if s in ('母产品', '母产品维度', 'product_id', 'parent'):
        return 'product'
    if s in ('子产品', '子产品维度', 'sub_id', 'child', 'sub'):
        return 'sub'
    return default


def row_dimension_spec(dimension: Optional[str]) -> Dict[str, Any]:
    """返回行维度联动的完整口径（唯一性键 / 排序 / 规模数据源维度 / 代表性子产品 / 字段块）。"""
    return dict(ROW_DIMENSIONS[resolve_row_dimension(dimension)])


# 逐日矩阵**键列**（底稿列名）：
#   - 母产品级指标（母产品规模）→ 母产品键「登记编码」；
#   - 子产品级指标（子产品规模 / 万份收益 / 七日年化 / 固定费率）→ 子产品键「子产品ID」。
PRODUCT_KEY_COL = '登记编码'
REPRESENTATIVE_SUB_COL = '子产品ID'


def resolve_matrix_key_col(metric_dimension: Optional[str]) -> str:
    """返回逐日矩阵的**键列**（底稿中实际存在的列名），供 `build_cutoff_map` /
    `build_end_cutoff_map` / `build_daily_matrix` / `build_daily_wide` 统一使用。

    - `metric_dimension='product'`（母产品级，如母产品规模）→ `登记编码`（母产品键）；
    - 其余（子产品级：子产品规模 / 净值 / 万份收益 / 七日年化 / 固定费率）→ `子产品ID`。

    **行维度＝母产品 且 指标为子产品级**时：母产品底稿每行的 `子产品ID` 即**代表性子产品**
    （`mysql_query_basic_info(product_dimension='product')` 按**规范 47**
    `main_flag DESC → is_initial DESC → sub_id ASC` 排序后每母产品取首条），
    故直接以其 `sub_id` 作矩阵键即可——底稿保留该列供 JOIN，不额外新增列。
    """
    if metric_dimension == 'product':
        return PRODUCT_KEY_COL
    return REPRESENTATIVE_SUB_COL


# ① 日期范围与粒度
GRANULARITIES: Dict[str, Dict[str, Any]] = {
    'calendar': {'name': '自然日', 'description': '含周末与节假日，逐日各占一列'},
    'trading': {'name': '交易日', 'description': '仅含交易日（以数据源实际有记录的日期为准）'},
}
DEFAULT_GRANULARITY = 'calendar'

# ② 空值填充规则
FILL_MODES: Dict[str, Dict[str, Any]] = {
    'ffill': {'name': '前向填充', 'description': '空值用左侧最近一个非空值向后填充（默认）'},
    'none': {'name': '不填充', 'description': '仅展示当日精确匹配值，空值保持为空'},
}
DEFAULT_FILL_MODE = 'ffill'

# ②-2 禁填充字段（空值即空值，**不参与前向填充**；用户 2026-09-17 明确）
#   万份收益 / 七日年化收益率为「当日披露值」，非累计值：无披露日必须为空，
#   前向填充会凭空造出当日并未披露的收益数据。
#   ⚠️ 口径**唯一来源** = 本文件后段 `FILL_POLICY_BY_METRIC`（观察型 fill_mode='none'）；
#   下方 `NO_FILL_FIELD_KEYWORDS` 为其**派生别名**，严禁单独维护第二份。

# ②-3 到期日右边界截断（产品到期后不再有逐日数据；用户 2026-09-17 明确，**强制启用**）
#   基准与成立日同维度（本文档 §5.2「基准按数据维度选择」、规范 40.7）：
#   母产品规模 → 母产品实际结束日期；净值 / 万份收益 / 七日年化 / 费率 → 产品实际结束日期（子产品）。
END_CUTOFF_BY_DIMENSION: Dict[str, str] = {
    'product': '母产品实际结束日期',
    'sub': '产品实际结束日期',
}
END_CUTOFF_ENABLED = True

# ③ 成立日截断基准（按数据维度选择；用户 2026-09-17 明确口径）
CUTOFF_BY_DIMENSION: Dict[str, str] = {
    'product': '母产品实际成立日期',   # 母产品维度（母产品规模等）
    'sub': '产品实际成立日期',         # 子产品维度（子产品规模、净值、费率等）
}
CUTOFF_DIMENSION_LABELS: Dict[str, str] = {
    'product': '母产品维度',
    'sub': '子产品维度',
}
DEFAULT_CUTOFF_DIMENSION = 'sub'
CUTOFF_DISABLED = '__none__'   # 显式选择「不截断」（保留成立日之前的数据）

# ④ 历史前值回溯范围
TRACE_MODES: Dict[str, Dict[str, Any]] = {
    'earliest': {'name': '倒序回溯至最早年份', 'description': '逐年分表倒序回溯至 EARLIEST_YEAR（默认）'},
    'prev_year': {'name': '仅回溯上一年', 'description': '仅回溯上一年分表'},
    'none': {'name': '不回溯', 'description': '仅使用展示区间当年的分表，年初可能为空'},
}
DEFAULT_TRACE_MODE = 'earliest'
EARLIEST_YEAR = 2019

# 首日为空原因核查（4 情形）
FIRST_DAY_CASE_HAS_VALUE = '首日有值'
FIRST_DAY_CASE_ON_START_DATE = '合法①：首个非空日=参考成立日期'
FIRST_DAY_CASE_ALL_NULL = '合法②：全空（底层无数据）'
FIRST_DAY_CASE_NO_HISTORY = '合法②：历史年份无数据可回填'
FIRST_DAY_ANOMALY_NOT_BACKFILLED = '异常：历史年份存在非空记录却未回填'
FIRST_DAY_ANOMALY_BEFORE_START = '异常：首个非空日早于参考成立日期'


# ============================================================
# 1. 逐日网格
# ============================================================
def build_daily_grid(start_date: str, end_date: str, granularity: str = DEFAULT_GRANULARITY,
                     observed_dates: Optional[Sequence[str]] = None) -> List[str]:
    """构建逐日网格（YYYY-MM-DD 升序）。

    Args:
        start_date/end_date: 展示区间（闭区间）
        granularity: 'calendar' 自然日 / 'trading' 交易日
        observed_dates: granularity='trading' 时的可用日期集合（取自数据源实际记录日期）
    """
    if granularity not in GRANULARITIES:
        raise ValueError(f'未知粒度: {granularity}，可选 {sorted(GRANULARITIES)}')
    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)
    if pd.isna(start) or pd.isna(end) or start > end:
        raise ValueError(f'日期区间非法: {start_date} ~ {end_date}')
    if granularity == 'calendar':
        return [d.strftime('%Y-%m-%d') for d in pd.date_range(start, end, freq='D')]
    if observed_dates is None:
        raise ValueError("granularity='trading' 必须提供 observed_dates")
    obs = {str(x)[:10] for x in observed_dates}
    return [d.strftime('%Y-%m-%d') for d in pd.date_range(start, end, freq='D')
            if d.strftime('%Y-%m-%d') in obs]


# ============================================================
# 2. 成立日截断基准
# ============================================================
def resolve_establishment_field(dimension: str = DEFAULT_CUTOFF_DIMENSION) -> str:
    """按数据维度返回截断/检查所用的成立日期字段。

    用户口径（2026-09-17）：使用母产品规模 → 母产品实际成立日期；
    使用子产品规模（及其他子产品级指标）→ 子产品实际成立日期。
    """
    return CUTOFF_BY_DIMENSION.get(dimension, CUTOFF_BY_DIMENSION[DEFAULT_CUTOFF_DIMENSION])


def dimension_from_daily_columns(daily_columns: Sequence[str]) -> str:
    """从逐日列名推断数据维度：含「母产品规模」→ product；含「子产品规模」→ sub；否则 sub。"""
    joined = '|'.join(str(c) for c in daily_columns)
    if '母产品规模' in joined:
        return 'product'
    if '子产品规模' in joined:
        return 'sub'
    return DEFAULT_CUTOFF_DIMENSION


def resolve_cutoff_spec(dimension: str = DEFAULT_CUTOFF_DIMENSION,
                        enabled: bool = True,
                        end_enabled: bool = END_CUTOFF_ENABLED) -> Dict[str, Any]:
    """返回截断任务的口径描述（供概览/检查上下文留痕）。

    含一段左边界 + 一段右边界：
      - `enabled` / `field`         → 成立日截断（左边界，可由确认项关闭）
      - `end_enabled` / `end_field`  → 到期日截断（右边界，**强制启用**）
    """
    return {
        'enabled': bool(enabled),
        'dimension': dimension,
        'dimension_label': CUTOFF_DIMENSION_LABELS.get(dimension, dimension),
        'field': resolve_establishment_field(dimension),
        'end_enabled': bool(end_enabled),
        'end_field': resolve_maturity_field(dimension),
    }


# ============================================================
# 3. 成立日截断
# ============================================================
def build_cutoff_map(df_basic: pd.DataFrame, key_col: str, date_col: str) -> Dict[str, pd.Timestamp]:
    """构造 {key: 成立日期}（同一 key 多行取最早）；缺失日期不入表。"""
    cut: Dict[str, pd.Timestamp] = {}
    if key_col not in df_basic.columns or date_col not in df_basic.columns:
        return cut
    for k, d in zip(df_basic[key_col].astype(str), df_basic[date_col]):
        if pd.isna(d):
            continue
        ts = pd.Timestamp(d)
        if k not in cut or ts < cut[k]:
            cut[k] = ts
    return cut


def apply_cutoff(long_df: pd.DataFrame, key_col: str, date_col: str,
                 cutoffs: Optional[Dict[str, pd.Timestamp]],
                 parsed_date_col: str = '_ds_date') -> pd.DataFrame:
    """剔除「数据日期 < 成立日期」的记录（不参与前向填充）；cutoffs 为空则原样返回。"""
    if long_df is None or long_df.empty or not cutoffs:
        return long_df
    df = long_df.copy()
    df[parsed_date_col] = pd.to_datetime(df[date_col], errors='coerce')
    cut = df[key_col].astype(str).map(cutoffs)
    return df[cut.isna() | (df[parsed_date_col] >= cut)].drop(columns=[parsed_date_col])


# ============================================================
# 3-2. 禁填充字段（空值即空值）
# ============================================================
def is_no_fill_value(value_col: Any) -> bool:
    """判断指标列是否属「禁填充字段」（万份收益 / 七日年化收益率 等当日披露值）。

    兼容入口——口径唯一来源为 `FILL_POLICY_BY_METRIC`（观察型 `fill_mode='none'`）。
    """
    return resolve_fill_policy(value_col, DEFAULT_METRIC_FILL_MODE) == 'none'


def resolve_fill_mode(value_col: Any, fill_mode: str = DEFAULT_FILL_MODE) -> str:
    """按指标列解析**实际生效**的填充规则。

    仅「观察型」指标强制退化为 `'none'`（空值即空值）；其余指标一律沿用调用方传入的
    `fill_mode`（即用户确认项「空值填充规则」），**不因登记表把状态型改写成 ffill**。
    """
    return 'none' if resolve_fill_policy(value_col, fill_mode) == 'none' else fill_mode


# ============================================================
# 3-3. 到期日右边界截断
# ============================================================
def resolve_maturity_field(dimension: str = DEFAULT_CUTOFF_DIMENSION) -> str:
    """按数据维度返回截断所用的到期日字段（**与成立日基准同维度**；规范 40.7）。"""
    return END_CUTOFF_BY_DIMENSION.get(
        dimension, END_CUTOFF_BY_DIMENSION[DEFAULT_CUTOFF_DIMENSION])


def build_end_cutoff_map(df_basic: pd.DataFrame, key_col: str,
                         date_col) -> Dict[str, pd.Timestamp]:
    """构造 {key: 到期日}。

    Args:
        date_col: 单个列名，或**候选列序列**（按序优先、该列为空则回落下一列）。
            典型用法 `('母产品实际结束日期', '产品实际结束日期')`——母产品规模优先取母产品口径，
            取不到时回落子产品口径。

    同一 key 多行取**最晚**（避免个别行日期偏早/缺失而误截有效数据）；缺失日期不入表——
    未入表的 key 不做右截断（存续期产品 `actual_end_date` 为空属正常）。
    """
    end: Dict[str, pd.Timestamp] = {}
    if df_basic is None or key_col not in df_basic.columns:
        return end
    cands = [date_col] if isinstance(date_col, str) else [c for c in (date_col or [])]
    cands = [c for c in cands if c in df_basic.columns]
    if not cands:
        return end
    keys = df_basic[key_col].astype(str).tolist()
    cols = [df_basic[c].tolist() for c in cands]
    for i, k in enumerate(keys):
        ts = None
        for col in cols:
            v = col[i]
            if not pd.isna(v):
                ts = pd.Timestamp(v)
                break
        if ts is None:
            continue
        if k not in end or ts > end[k]:
            end[k] = ts
    return end


def apply_end_cutoff(long_df: pd.DataFrame, key_col: str, date_col: str,
                     end_cutoffs: Optional[Dict[str, pd.Timestamp]],
                     parsed_date_col: str = '_ds_date') -> pd.DataFrame:
    """剔除「数据日期 > 到期日」的记录（不参与前向填充）；end_cutoffs 为空则原样返回。"""
    if long_df is None or long_df.empty or not end_cutoffs:
        return long_df
    df = long_df.copy()
    df[parsed_date_col] = pd.to_datetime(df[date_col], errors='coerce')
    end = df[key_col].astype(str).map(end_cutoffs)
    return df[end.isna() | (df[parsed_date_col] <= end)].drop(columns=[parsed_date_col])


def mask_after_end(pivot: pd.DataFrame, end_cutoffs: Optional[Dict[str, pd.Timestamp]],
                   grid_ts: Sequence[Any]) -> pd.DataFrame:
    """逐行把「日期 > 该行到期日」的逐日列置为空值（到期后一律空值）。

    仅剔除底层记录不足以保证右边界为空：前向填充会把到期日当天的值向右铺开，
    因此必须在填充**之后**再按行把到期日之后的列显式置空——与 §5.1「先剔除、后填充」
    共同构成完整的两端截断。
    """
    if pivot is None or pivot.empty or not end_cutoffs:
        return pivot
    ends = pd.to_datetime(pd.Index(pivot.index.astype(str)).map(end_cutoffs))
    if ends.isna().all():
        return pivot
    col_dates = pd.to_datetime(pd.Index(list(grid_ts)))
    mask = col_dates.values[None, :] > ends.values[:, None]
    return pivot.mask(mask)


# ============================================================
# 4. 逐日矩阵（当日精确匹配 + 向左前向填充；禁填充字段自动跳过填充）
# ============================================================
def build_daily_matrix(long_df: pd.DataFrame, key_col: str, date_col: str, value_col: str,
                       grid: Sequence[str],
                       cutoffs: Optional[Dict[str, pd.Timestamp]] = None,
                       end_cutoffs: Optional[Dict[str, pd.Timestamp]] = None,
                       fill_mode: str = DEFAULT_FILL_MODE,
                       include_before_grid: bool = True) -> pd.DataFrame:
    """构建逐日矩阵：index=key，columns=grid。

    - 当日精确匹配：某天存在记录 → 取该天值（同日多条取最后一条，应按业务口径先自行去重）；
    - **左边界（成立日）截断**：`cutoffs` 剔除「数据日期 < 成立日期」的记录使其不参与填充；
    - **右边界（到期日）截断**：`end_cutoffs` 剔除「数据日期 > 到期日」的记录，并在填充后把
      「日期 > 该行到期日」的列**逐行置空**（到期后不得再有逐日数据，口径②）；
    - **禁填充字段**：`value_col` 命中 `NO_FILL_FIELD_KEYWORDS`（万份收益 / 七日年化收益率）时
      **自动退化为不填充**（空值即空值，口径①），不受传入 `fill_mode` 影响；
    - fill_mode='ffill'：空值用左侧最近非空值填充；`include_before_grid=True` 时允许引用
      展示区间之前的历史前值（由调用方在查询阶段倒序回溯分表提供）；
    - fill_mode='none'：不填充，仅当日精确匹配。

    `include_before_grid` 仅作调用契约保留：无论取值如何，参与 pivot 的日期列始终包含
    展示区间之前的历史日期（否则无法跨区间引用前值），最终再 reindex 回 `grid`。
    """
    if fill_mode not in FILL_MODES:
        raise ValueError(f'未知填充规则: {fill_mode}，可选 {sorted(FILL_MODES)}')
    eff_fill = resolve_fill_mode(value_col, fill_mode)
    if long_df is None or long_df.empty:
        return pd.DataFrame(index=pd.Index([], name=key_col), columns=list(grid), dtype='float64')

    part = long_df[[key_col, date_col, value_col]].copy()
    part['_ds_date'] = pd.to_datetime(part[date_col], errors='coerce')
    part = part.dropna(subset=['_ds_date', value_col])
    if cutoffs:
        cut = part[key_col].astype(str).map(cutoffs)
        part = part[cut.isna() | (part['_ds_date'] >= cut)]
    if end_cutoffs:
        end = part[key_col].astype(str).map(end_cutoffs)
        part = part[end.isna() | (part['_ds_date'] <= end)]
    if part.empty:
        return pd.DataFrame(index=pd.Index([], name=key_col), columns=list(grid), dtype='float64')

    part = part.sort_values('_ds_date')
    pivot = part.pivot_table(index=key_col, columns='_ds_date', values=value_col, aggfunc='last')
    grid_ts = pd.to_datetime(list(grid))
    pivot = pivot.reindex(columns=sorted(set(pivot.columns) | set(grid_ts)))
    if eff_fill == 'ffill':
        pivot = pivot.ffill(axis=1)
    pivot = pivot.reindex(columns=grid_ts)
    if end_cutoffs:
        pivot = mask_after_end(pivot, end_cutoffs, grid_ts)
    pivot.columns = list(grid)
    return pivot


# ============================================================
# 5. 按日期分块组装宽表
# ============================================================
def is_daily_column(col: Any) -> bool:
    """判断列名是否为逐日列（前缀 YYYY-MM-DD）。"""
    s = str(col)
    return len(s) >= 11 and s[:4].isdigit() and s[4:5] == '-' and s[7:8] == '-'


def build_daily_wide(df_basic: pd.DataFrame, matrices: Dict[str, pd.DataFrame], key_col: str,
                     col_specs: Sequence[Tuple[str, str]], grid: Sequence[str]) -> pd.DataFrame:
    """组装宽表：基础字段块 + 逐日列（**按日期分块**：每天紧随其各细分列）。

    Args:
        matrices: {矩阵键: DataFrame(index=key, columns=grid)}；单指标表可传 {'': matrix}
        col_specs: [(列名后缀, 矩阵键), ...]，决定每天的列序（如固定费率 4 列/天）
    """
    out = df_basic.reset_index(drop=True).copy()
    keys = out[key_col].astype(str).tolist()

    frames: Dict[str, pd.DataFrame] = {}
    for _, mkey in col_specs:
        if mkey in frames:
            continue
        frame = matrices.get(mkey, pd.DataFrame())
        frame = frame.copy()
        frame.index = frame.index.astype(str)
        frames[mkey] = frame.reindex(keys)

    daily: Dict[str, Any] = {}
    for d in grid:
        for suffix, mkey in col_specs:
            frame = frames[mkey]
            daily[f'{d}{suffix}'] = frame[d].to_numpy() if d in frame.columns else None
    sub = pd.DataFrame(daily, index=out.index)
    sub = sub.apply(pd.to_numeric, errors='coerce').astype('float64')
    return pd.concat([out, sub], axis=1)


# ============================================================
# 6. 两行表头写入
# ============================================================
def write_daily_sheet(df: pd.DataFrame, output_path: str, sheet_name: str,
                      top_notes: Optional[Sequence[str]] = None,
                      two_row_header: bool = True) -> Dict[str, Any]:
    """写出逐日宽表数据底稿（xlsxwriter 直写，逐列统一格式，边框全覆盖）。

    two_row_header=True：第一行日期（横向合并该日全部子列，仅日期内容），第二行指标名；
    基础字段块竖向合并两行。返回写入元信息（含 header_row/header_rows/note_rows）。
    """
    import xlsxwriter

    cols = list(df.columns)
    is_daily = [is_daily_column(c) for c in cols]
    n_basic = sum(1 for f in is_daily if not f)
    notes = list(top_notes or [])
    header_start = len(notes)
    header_rows = 2 if two_row_header else 1
    data_start = header_start + header_rows

    wbk = xlsxwriter.Workbook(output_path, {'strings_to_numbers': False})
    wsx = wbk.add_worksheet(sheet_name)

    hfmt = wbk.add_format({'bg_color': '#4472C4', 'font_color': '#FFFFFF', 'bold': True,
                           'border': 1, 'text_wrap': True, 'valign': 'vcenter', 'align': 'center'})
    numfmt = wbk.add_format({'font_size': 10, 'num_format': '0.0000', 'border': 1})
    datefmt = wbk.add_format({'font_size': 10, 'num_format': 'yyyy-mm-dd', 'border': 1})
    txtfmt = wbk.add_format({'font_size': 10, 'border': 1})
    intfmt = wbk.add_format({'font_size': 10, 'num_format': '0', 'border': 1})
    note_fmt = wbk.add_format({'font_color': '#C00000', 'bold': True, 'font_size': 10})

    # 「母产品实际结束日期」为本主题可选派生列（§3.3），与其余日期列同格式（yyyy-mm-dd）
    date_cols = {'产品实际成立日期', '产品实际结束日期', '母产品实际成立日期', '母产品实际结束日期'}
    int_cols = {'最短持有期限（天）'}

    for r, note in enumerate(notes):
        wsx.merge_range(r, 0, r, min(len(cols) - 1, 20), note, note_fmt)
        wsx.set_row(r, 18)

    if two_row_header:
        for j in range(n_basic):
            wsx.merge_range(header_start, j, header_start + 1, j, str(cols[j]), hfmt)
        i = n_basic
        while i < len(cols):
            d = str(cols[i])[:10]
            k = i
            while k < len(cols) and str(cols[k])[:10] == d:
                k += 1
            if k - 1 > i:
                wsx.merge_range(header_start, i, header_start, k - 1, d, hfmt)
            else:
                wsx.write(header_start, i, d, hfmt)
            for m in range(i, k):
                wsx.write(header_start + 1, m, str(cols[m])[10:], hfmt)
            i = k
    else:
        for j, c in enumerate(cols):
            wsx.write(header_start, j, str(c), hfmt)

    for j, c in enumerate(cols):
        s = df[c]
        if c in date_cols:
            vals = [None if pd.isna(v) else pd.Timestamp(v).to_pydatetime() for v in s]
            fmt = datefmt
        elif c in int_cols:
            vals = [None if pd.isna(v) else int(v) for v in s]
            fmt = intfmt
        elif is_daily[j]:
            vals = [None if v != v else float(v)
                    for v in pd.to_numeric(s, errors='coerce').to_numpy(dtype='float64')]
            fmt = numfmt
        else:
            vals = [None if pd.isna(v) else str(v) for v in s]
            fmt = txtfmt
        wsx.write_column(data_start, j, vals, fmt)

    for j, c in enumerate(cols):
        if c in date_cols:
            wsx.set_column(j, j, 14)
        elif c in int_cols or c in ('产品ID', '子产品ID'):
            wsx.set_column(j, j, 12)
        elif is_daily[j]:
            wsx.set_column(j, j, 13)
        else:
            wsx.set_column(j, j, 18)
    wsx.freeze_panes(data_start, 3)
    wsx.set_row(header_start, 30)
    if two_row_header:
        wsx.set_row(header_start + 1, 20)
    meta = (f'header_row={header_start + 1};header_rows={header_rows};note_rows={len(notes)};'
            f'protocol_version=v1.1;generated_at={dt.datetime.now():%Y-%m-%d %H:%M:%S}')
    # 环境元数据必须同时写入 Excel 文档属性（检查端 _detect_header_row_from_metadata 读取
    # workbook.properties.title，缺此标记会触发完整性校验 DI-META-001）
    wbk.set_properties({
        'title': meta,
        'subject': '逐日序列宽表导出',
        'comments': 'header_row 为数据表表头所在行（1-indexed）',
    })
    wsx.write(data_start + len(df) + 1, 0, meta)
    wbk.close()
    return {'header_row': header_start + 1, 'header_rows': header_rows,
            'note_rows': len(notes), 'data_start_row': data_start + 1,
            'daily_columns': sum(1 for f in is_daily if f), 'rows': len(df)}


# ============================================================
# 7. 首日为空原因核查
# ============================================================
def first_day_audit(df: pd.DataFrame, grid: Sequence[str],
                    suffixes: Sequence[str], key_col: str, ref_date_col: str,
                    prev_keys: Optional[set] = None) -> Dict[str, Any]:
    """逐行核查首日（grid[0]）为空的原因，返回统计 + 判定明细 + 异常清单。

    判定口径（用户 2026-09-17 确认，仅两种合法）：
      ① 首个非空日 == 参考成立日期；② 全空 或 历史年份无非空记录（无前值可回填）。
      其余（历史年份有记录却未回填、首个非空日早于成立日期）判异常。

    prev_keys：连库回溯得到「展示区间之前存在非空记录」的 key 集合（规则引擎无 DB 句柄，
    故由调用方注入；为 None 时跳过连库相关判定）。
    """
    daily_cols = [f'{d}{s}' for d in grid for s in suffixes]
    avail = [c for c in daily_cols if c in df.columns]
    if not avail:
        return {'表': key_col, '行数': len(df), '异常行数': 0, '异常明细': pd.DataFrame(), '全部行': pd.DataFrame()}

    sub = df[[key_col, ref_date_col]].copy() if ref_date_col in df.columns else pd.DataFrame(index=df.index)
    if ref_date_col not in df.columns:
        sub[ref_date_col] = None
    sub = sub.rename(columns={key_col: 'key'})
    pos = {d: i for i, d in enumerate(grid)}
    avail_day = [pos.get(str(c)[:10], -1) for c in avail]
    flags = df[avail].notna().to_numpy()
    all_null = ~flags.any(axis=1)
    raw_idx = flags.argmax(axis=1)
    day_idx = [-1 if an else avail_day[i] for i, an in zip(raw_idx, all_null)]
    sub['首个非空日'] = [grid[i] if i >= 0 else None for i in day_idx]

    first_has = pd.Series(False, index=df.index)
    first_cols = [f'{grid[0]}{s}' for s in suffixes if f'{grid[0]}{s}' in df.columns]
    if first_cols:
        first_has = df[first_cols].notna().any(axis=1)

    first_dt = pd.to_datetime(sub['首个非空日'], errors='coerce')
    ref_dt = pd.to_datetime(sub[ref_date_col], errors='coerce')
    case1 = (first_dt.notna() & ref_dt.notna() & (first_dt == ref_dt)).to_numpy()
    pending = (~first_has).to_numpy()

    has_prev = sub['key'].astype(str).isin(prev_keys or set()).to_numpy()
    if prev_keys is None:
        case2 = pending & (~case1)
        anomaly = pending & (~case1) & False
    else:
        case2 = pending & (~case1) & (~has_prev)
        anomaly = pending & (~case1) & has_prev
    early = (first_dt.notna() & ref_dt.notna() & (first_dt < ref_dt)).to_numpy()

    verdict = pd.Series(FIRST_DAY_CASE_HAS_VALUE, index=df.index, dtype=object)
    verdict[pending & case1] = FIRST_DAY_CASE_ON_START_DATE
    verdict[case2 & pd.Series(all_null, index=df.index)] = FIRST_DAY_CASE_ALL_NULL
    verdict[case2 & ~pd.Series(all_null, index=df.index)] = FIRST_DAY_CASE_NO_HISTORY
    verdict[pd.Series(anomaly, index=df.index)] = FIRST_DAY_ANOMALY_NOT_BACKFILLED
    verdict[pd.Series(early, index=df.index)] = FIRST_DAY_ANOMALY_BEFORE_START
    sub['判定'] = verdict
    sub['登记编码'] = df['登记编码'].to_numpy() if '登记编码' in df.columns else None
    sub['发行机构销售代码'] = df['发行机构销售代码'].to_numpy() if '发行机构销售代码' in df.columns else None
    sub['子产品ID'] = df['子产品ID'].to_numpy() if '子产品ID' in df.columns else None

    anomaly_rows = sub[sub['判定'].astype(str).str.startswith('异常')].copy()
    detail = sub[['子产品ID', '登记编码', '发行机构销售代码', ref_date_col, '首个非空日', '判定']]
    return {
        '表': key_col,
        '行数': int(len(df)),
        '首日有值行数': int(first_has.sum()),
        '首日为空行数': int(pending.sum()),
        '合法①成立日当天': int((pending & case1).sum()),
        '合法②全空': int((case2 & pd.Series(all_null, index=df.index).to_numpy()).sum()),
        '合法②无历史可回填': int((case2 & ~pd.Series(all_null, index=df.index).to_numpy()).sum()),
        '异常行数': int(len(anomaly_rows)),
        '异常明细': anomaly_rows[['子产品ID', '登记编码', '发行机构销售代码', ref_date_col, '首个非空日', '判定']],
        '全部行': detail,
    }


# ============================================================
# 8. 逐日序列检查（R096 / R097 / R098）
# ============================================================
DAILY_SERIES_RULES = ['R096', 'R097', 'R098']

# 规范 40.2：按销售对象筛选时，结果集必须**成对**导出「销售对象」+「销售对象备注」
SALES_OBJECT_PAIR_FIELDS = ('销售对象', '销售对象备注')
SALES_OBJECT_MERGE_DELIMITER = '、'


def _join_dedupe(values, delimiter: str = SALES_OBJECT_MERGE_DELIMITER) -> Optional[str]:
    """去重保序拼接（跳过 None/NaN/空串），无有效值返回 None。"""
    seen: List[str] = []
    for x in values:
        if x is None:
            continue
        if isinstance(x, float) and pd.isna(x):
            continue
        s = str(x).strip()
        if not s or s.lower() in ('none', 'nan'):
            continue
        if s not in seen:
            seen.append(s)
    return delimiter.join(seen) if seen else None


def build_sales_object_columns(db, df_basic: pd.DataFrame,
                               key_cols: Tuple[str, str] = ('登记编码', '发行机构销售代码'),
                               purchase_table: str = 'lh_dc_wealth_purchase',
                               sub_table: str = 'lh_dc_wealth_sub_product',
                               dict_table: str = 'lh_dc_wealth_constant_dict',
                               logger=None) -> pd.DataFrame:
    """按规范 40 / 40.2 构建「销售对象」+「销售对象备注」成对列。

    - 读取该产品下**全部 sub_id**（不过滤 main_flag）的 `customer_type` 与 `customer_remark`；
    - `customer_type` 经字典表 `dict_table`(dict_type='customer_type') 译中文；
    - 按 `(product_code, sale_code)` 分组，各自去重后用顿号「、」连接为单个单元格值；
    - 返回列顺序固定为 `('销售对象', '销售对象备注')`，索引与 df_basic 对齐。
    """
    rows = db.read_data(f"SELECT * FROM {dict_table} WHERE dict_type = 'customer_type' AND valid = 1 LIMIT 100") or []
    label_map: Dict[int, str] = {}
    for r in rows:
        keys = list(r.keys())
        vk = next((k for k in keys if k.lower() in ('dict_value', 'dict_key', 'value', 'code')), None)
        lk = next((k for k in keys if k.lower() in ('dict_label', 'label', 'dict_name', 'name')), None)
        if vk is None or lk is None:
            raise RuntimeError(f'字典表 {dict_table} 字段名无法识别：{keys}')
        try:
            label_map[int(r[vk])] = r[lk]
        except (TypeError, ValueError):
            continue

    sub_keys = db.read_data(
        f"SELECT sub_id, product_code, sale_code FROM {sub_table} "
        f"WHERE valid = 1 AND is_test_sub_product = 0") or []
    sub_key_df = pd.DataFrame(sub_keys)
    if sub_key_df.empty:
        raise RuntimeError('子产品键查询为空')

    purchases = db.read_data(
        f"SELECT sub_id, customer_type, customer_remark FROM {purchase_table} "
        f"WHERE valid = 1 AND customer_type IS NOT NULL") or []
    pu_df = pd.DataFrame(purchases)
    if pu_df.empty:
        raise RuntimeError('购买规则（销售对象）查询为空')

    merged = pu_df.merge(sub_key_df, on='sub_id', how='inner')
    merged['_label'] = merged['customer_type'].map(
        lambda v: label_map.get(int(v)) if pd.notna(v) else None)
    merged = merged[merged['_label'].notna() | merged['customer_remark'].notna()]

    grouped = merged.groupby(['product_code', 'sale_code']).agg(
        **{SALES_OBJECT_PAIR_FIELDS[0]: ('_label', _join_dedupe),
           SALES_OBJECT_PAIR_FIELDS[1]: ('customer_remark', _join_dedupe)}
    ).reset_index()

    key_df = df_basic[[key_cols[0], key_cols[1]]].merge(
        grouped, left_on=[key_cols[0], key_cols[1]],
        right_on=['product_code', 'sale_code'], how='left')
    out = pd.DataFrame({
        SALES_OBJECT_PAIR_FIELDS[0]: key_df[SALES_OBJECT_PAIR_FIELDS[0]].reset_index(drop=True),
        SALES_OBJECT_PAIR_FIELDS[1]: key_df[SALES_OBJECT_PAIR_FIELDS[1]].reset_index(drop=True),
    })
    out.index = df_basic.index
    if logger:
        logger.info(f'  销售对象成对导出：销售对象非空 {int(out[SALES_OBJECT_PAIR_FIELDS[0]].notna().sum())} / {len(out)}；'
                    f'销售对象备注非空 {int(out[SALES_OBJECT_PAIR_FIELDS[1]].notna().sum())} / {len(out)}')
    return out


def attach_sales_object_columns(db, df_basic: pd.DataFrame, logger=None) -> pd.DataFrame:
    """把成对销售对象列并入 df_basic（返回新 DataFrame，列追加在末尾）。"""
    pair = build_sales_object_columns(db, df_basic, logger=logger)
    out = df_basic.copy()
    for col in SALES_OBJECT_PAIR_FIELDS:
        out[col] = pair[col].to_numpy()
    return out


def run_daily_series_checks(df: pd.DataFrame, data_file_path: str, grid: Sequence[str],
                            requirement_spec: Optional[Dict] = None,
                            granularity: str = DEFAULT_GRANULARITY,
                            fill_mode: str = DEFAULT_FILL_MODE,
                            cutoff_dimension: str = DEFAULT_CUTOFF_DIMENSION,
                            cutoff_enabled: bool = True,
                            trace_mode: str = DEFAULT_TRACE_MODE,
                            stage_title: str = '日期序列（逐日宽表）检查',
                            logger=None):
    """对逐日宽表执行 R096/R097/R098，返回 CheckReport（不落盘，供主报告作为"任务专属检查段"接入）。

    第 1 段（产品数据/基础信息块）由调用方按标准链路检查；
    本函数产出第 2 段（日期序列）的 CheckReport。
    """
    from data_check_analyzer import run_data_check

    spec = dict(requirement_spec or {})
    spec.setdefault('product_scope', {})
    spec['product_scope'].setdefault('export_source', 'daily_series')
    # 规模维度显式声明，供 R096 解析规模统计日期的基准成立日
    spec['product_scope']['metric_dimension'] = cutoff_dimension

    daily_columns = int(sum(1 for c in df.columns if is_daily_column(c)))
    date_series = {
        'granularity': granularity,
        'granularity_label': GRANULARITIES.get(granularity, {}).get('name', granularity),
        'fill_mode': fill_mode,
        'fill_mode_label': FILL_MODES.get(fill_mode, {}).get('name', fill_mode),
        'cutoff_enabled': bool(cutoff_enabled),
        'cutoff_dimension': cutoff_dimension,
        'cutoff_dimension_label': CUTOFF_DIMENSION_LABELS.get(cutoff_dimension, cutoff_dimension),
        'cutoff_field': resolve_establishment_field(cutoff_dimension),
        'trace_mode': trace_mode,
        'trace_mode_label': TRACE_MODES.get(trace_mode, {}).get('name', trace_mode),
        'grid_start': str(grid[0]) if len(grid) else '',
        'grid_end': str(grid[-1]) if len(grid) else '',
        'grid_days': len(grid),
        'daily_columns': daily_columns,
    }
    spec['date_series'] = date_series

    report = run_data_check(
        data_file_path=data_file_path,
        requirement_spec=spec,
        sheet_name=None,
        df=df,
        enabled_rules=list(DAILY_SERIES_RULES),
        generate_report=False,
        auto_correct=False,
        logger=logger,
    )
    if report is not None:
        report.summary = dict(report.summary or {})
        report.summary['date_series'] = date_series
        report.summary['stage_title'] = stage_title
    return report


def summarize_check_results(results) -> List[Dict[str, Any]]:
    """把 CheckResult 列表压成报告段落可用的摘要行。"""
    out = []
    for r in results or []:
        out.append({
            'rule_id': getattr(r, 'rule_id', ''),
            'rule_name': getattr(r, 'rule_name', ''),
            'severity': getattr(r, 'severity', ''),
            'category': getattr(r, 'category', ''),
            'passed': bool(getattr(r, 'passed', True)),
            'anomaly_count': int(getattr(r, 'anomaly_count', 0)),
            'summary': dict(getattr(r, 'summary', {}) or {}),
        })
    return out


# ============================================================
# 2026-09-17 增补：按指标区分填充策略（用户明确口径）
#   - 观察型指标（万份收益、七日年化收益率：每日时点观测，缺失即未披露）
#     → 一律不填充（空值就是空值）；
#   - 状态型指标（规模、固定费率：一段时间内持续有效）→ 前向填充。
#   导出与检查共用本注册表，避免两处口径漂移。
# ============================================================
FILL_POLICY_BY_METRIC = [
    {'keywords': ('单位净值', '累计净值', 'net_worth', 'accumulated_net'),
     'fill_mode': 'none', 'kind': '\u89c2\u5bdf\u578b'},
    {'keywords': ('万份收益', 'revenue_per_10k', 'per_10k'),
     'fill_mode': 'none', 'kind': '\u89c2\u5bdf\u578b'},
    {'keywords': ('七日年化', 'yield_7d', 'seven_day'),
     'fill_mode': 'none', 'kind': '\u89c2\u5bdf\u578b'},
    {'keywords': ('规模', 'balance', 'asset_amount'),
     'fill_mode': 'ffill', 'kind': '\u72b6\u6001\u578b'},
    {'keywords': ('费率', 'fee', 'commission'),
     'fill_mode': 'ffill', 'kind': '\u72b6\u6001\u578b'},
]
DEFAULT_METRIC_FILL_MODE = 'ffill'

# 兼容别名（**由 FILL_POLICY_BY_METRIC 派生，勿单独维护**）
NO_FILL_FIELD_KEYWORDS: Tuple[str, ...] = tuple(
    kw for rule in FILL_POLICY_BY_METRIC if rule['fill_mode'] == 'none'
    for kw in rule['keywords']
)


def resolve_fill_policy(column_name, default=DEFAULT_METRIC_FILL_MODE):
    """按逐日列名（或指标名）解析填充策略；未命中规则时返回 default（全局 fill_mode）。"""
    s = str(column_name).lower()
    for rule in FILL_POLICY_BY_METRIC:
        if any(k.lower() in s for k in rule['keywords']):
            return rule['fill_mode']
    return default


def fill_policy_of_columns(columns, default=DEFAULT_METRIC_FILL_MODE):
    """返回 {逐日列名: 填充策略}，供导出与检查共用同一口径。

    仅「观察型」列强制 `'none'`；其余列沿用 `default`（用户确认项「空值填充规则」），
    与 `resolve_fill_mode` 语义保持一致。
    """
    return {c: resolve_fill_mode(c, default) for c in columns if is_daily_column(c)}
