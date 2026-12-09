#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
multi_date_export_utils - 相同指标多统计日期导出工具（v1.0）

背景：
  用户可对同一组指标指定多个统计日期（如 2026-07-01 / 07-07 / 07-14 / 07-21）。
  本模块提供四种输出方式（用户强制选择）+ 数据去重 + 字段顺序方案 + 区间存续范围推导，
  供导出脚本与数据检查端共享使用，是"相同指标多个统计日期"处理机制的共享实现。

四种输出方式（OUTPUT_MODES）：
  1. multi_sheet           多Sheet页输出：每个统计日期一个 Sheet，时点判定
  2. multi_file            多文件输出：每个统计日期一个独立 Excel 文件，时点判定
  3. single_sheet_vertical 单Sheet纵向：新增"统计日期"列，数据纵向堆叠，区间判定
  4. single_sheet_horizontal 单Sheet横向：按列横向排列（列名带统计日期前缀），区间判定

字段顺序方案（仅单Sheet横向模式）：
  - by_metric（方案一）：按指标类型集中排列
      A1收益率统计日期 + A2收益率统计日期 + A1近1月年化收益率（%） + A2近1月年化收益率（%） + ...
  - by_date（方案二）：按统计日期集中排列
      A1收益率统计日期 + A1近1月年化收益率（%） + A1近3月年化收益率（%） + A2收益率统计日期 + ...

存续期/检查逻辑：
  - 时点模式（multi_sheet / multi_file）：严格依据各 Sheet/文件对应的统计日期做时点存续判定；
  - 区间模式（single_sheet_vertical / single_sheet_horizontal）：基于统计日期的最小日期 A1 与
    最大日期 A4 计算时间范围，按区间语义判定（成立 <= A4 且 (结束为空 或 结束 > A1) 且 募集情况 != 5）。

模块约定：
  - 仅依赖 pandas / openpyxl / 标准库，可独立测试；
  - 所有对外函数均带类型/取值校验，非法输入抛出 ValueError 并给出可读提示；
  - 内置 logging，便于在导出流程中追溯。
"""
import logging
import os
import re
from datetime import date as _date
from typing import Dict, List, Optional, Sequence, Tuple

from disclaimer_sheet import add_disclaimer_sheet

import pandas as pd

__version__ = '1.0.0'

logger = logging.getLogger('multi_date_export')

# ============================================================
# 常量定义
# ============================================================

# 输出方式
OUTPUT_MODE_MULTI_SHEET = 'multi_sheet'
OUTPUT_MODE_MULTI_FILE = 'multi_file'
OUTPUT_MODE_SINGLE_VERT = 'single_sheet_vertical'
OUTPUT_MODE_SINGLE_HORIZ = 'single_sheet_horizontal'

# 字段顺序方案（仅横向模式）
SCHEME_BY_METRIC = 'by_metric'
SCHEME_BY_DATE = 'by_date'

# 输出方式注册表：key -> {名称, 存续判定模式(point/range), 说明}
OUTPUT_MODES: Dict[str, Dict[str, object]] = {
    OUTPUT_MODE_MULTI_SHEET: {
        'name': '多Sheet页输出',
        'survival_mode': 'point',
        'description': (
            '将不同统计日期的结果分别放置到 Excel 文件的不同 Sheet 页中；'
            '存续期判断与检查逻辑使用时点结果，严格依据各 Sheet 页对应的统计日期计算；'
            'Sheet 页命名包含统计日期信息。'
        ),
    },
    OUTPUT_MODE_MULTI_FILE: {
        'name': '多文件输出',
        'survival_mode': 'point',
        'description': (
            '将不同统计日期的结果分别生成独立的 Excel 文件；'
            '存续期判断与检查逻辑使用时点结果，严格依据各文件对应的统计日期计算；'
            '文件名包含统计日期信息，确保文件区分度。'
        ),
    },
    OUTPUT_MODE_SINGLE_VERT: {
        'name': '单Sheet页纵向扩展',
        'survival_mode': 'range',
        'description': (
            '在单个 Sheet 页中新增"统计日期"列展示各条数据对应的统计日期；'
            '与统计日期相关的指标均保留对应的统计日期列（如"收益率统计日期"、"最大回撤统计日期"）；'
            '数据行数随统计日期数量成比例增加；存续期判断与检查逻辑使用区间结果，'
            '基于统计日期最小/最大日期计算时间范围。'
        ),
    },
    OUTPUT_MODE_SINGLE_HORIZ: {
        'name': '单Sheet页横向扩展',
        'survival_mode': 'range',
        'description': (
            '在单个 Sheet 页中按列横向排列不同统计日期的指标数据；'
            '所有指标名称增加统计日期标识（如"2026-07-01收益率统计日期"）；'
            '数据行数为多个统计日期统计的产品并集；存续期判断与检查逻辑使用区间结果，'
            '基于统计日期最小/最大日期计算时间范围。'
        ),
    },
}

# 字段顺序方案注册表：key -> {名称, 说明}
FIELD_ORDER_SCHEMES: Dict[str, Dict[str, str]] = {
    SCHEME_BY_METRIC: {
        'name': '方案一：按指标类型集中排列',
        'description': (
            '基本信息 + 与统计日期无关的信息 + A1收益率统计日期 + A2收益率统计日期 '
            '+ A1近1月年化收益率（%） + A2近1月年化收益率（%） + A1近3月年化收益率（%） + A2近3月年化收益率（%）'
            '（先按指标类型分组，组内按统计日期排列）'
        ),
    },
    SCHEME_BY_DATE: {
        'name': '方案二：按统计日期集中排列',
        'description': (
            '基本信息 + 与统计日期无关的信息 + A1收益率统计日期 + A1近1月年化收益率（%） '
            '+ A1近3月年化收益率（%） + A2收益率统计日期 + A2近1月年化收益率（%） + A2近3月年化收益率（%）'
            '（先按统计日期分组，组内按指标排列）'
        ),
    },
}

# 确认项名称（与 confirmation_checklist 保持一致）
CONFIRM_ITEM_OUTPUT_MODE = '多统计日期输出方式'
CONFIRM_ITEM_FIELD_SCHEME = '多统计日期字段顺序方案'

# 与统计日期无关的基础信息默认去重键
DEFAULT_DEDUP_KEYS = ('登记编码', '发行机构销售代码')

# 日期字符串格式
_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


# ============================================================
# 通用校验与解析
# ============================================================

def parse_multi_dates(value: str) -> List[str]:
    """解析用户确认的多个统计日期。

    Args:
        value: 统计日期描述，支持分隔符：、 ， , ; ； 空格 换行。例如
            "2026-07-01、2026-07-07、2026-07-14、2026-07-21"。

    Returns:
        升序去重后的日期字符串列表（YYYY-MM-DD）。

    Raises:
        ValueError: 输入为空、无合法日期或日期格式非法。
    """
    if value is None or not str(value).strip():
        raise ValueError('统计日期不能为空：请提供至少 1 个统计日期（YYYY-MM-DD）')
    tokens = re.split(r'[\s,;，；、]+', str(value).strip())
    dates = []
    seen = set()
    for tok in tokens:
        tok = tok.strip()
        if not tok:
            continue
        # 兼容 "2026-07-01至2026-07-21" 之类的范围写法：只取左侧起点，避免误解析
        tok = tok.split('至')[0].split('~')[0].strip()
        if not _DATE_RE.match(tok):
            raise ValueError(f'统计日期格式非法："{tok}"，应为 YYYY-MM-DD')
        if tok not in seen:
            seen.add(tok)
            dates.append(tok)
    if not dates:
        raise ValueError(f'统计日期解析为空："{value}"')
    return sorted(dates)


def is_multi_date(value: str) -> bool:
    """判断用户是否提交了多个统计日期（触发新功能的条件）。"""
    try:
        return len(parse_multi_dates(value)) >= 2
    except ValueError:
        return False


def compute_range_scope(dates: Sequence[str]) -> Tuple[str, str]:
    """计算区间存续范围：返回 (最小日期 A1, 最大日期 A4)。

    Raises:
        ValueError: dates 为空。
    """
    dates = parse_multi_dates(_join_dates(dates))
    if len(dates) < 1:
        raise ValueError('统计日期列表为空，无法计算区间范围')
    return dates[0], dates[-1]


def _join_dates(dates: Sequence[str]) -> str:
    """把日期序列拼成可解析的描述串。"""
    if dates is None:
        return ''
    return '、'.join(str(d) for d in dates)


# ============================================================
# 输出方式选择
# ============================================================

def resolve_output_mode(confirmed_value: str = None) -> str:
    """解析并校验用户确认的输出方式（强制选择）。

    Args:
        confirmed_value: 用户确认值，需为 OUTPUT_MODES 的 key（或其中文名称）。

    Returns:
        输出方式 key。

    Raises:
        ValueError: 未确认/非法取值时抛出，并列出可选方式。
    """
    if not confirmed_value:
        raise ValueError(
            f'未确认"相同指标多统计日期输出方式"（必填）：可选 {list(OUTPUT_MODES.keys())}，'
            f'中文名称：{[v["name"] for v in OUTPUT_MODES.values()]}'
        )
    val = str(confirmed_value).strip()
    if val in OUTPUT_MODES:
        return val
    # 兼容中文名称
    for key, meta in OUTPUT_MODES.items():
        if val == meta['name']:
            return key
    raise ValueError(
        f'输出方式非法："{confirmed_value}"。可选：{list(OUTPUT_MODES.keys())} '
        f'（中文名称：{[v["name"] for v in OUTPUT_MODES.values()]}）'
    )


def resolve_field_scheme(confirmed_value: str = None) -> str:
    """解析并校验用户确认的字段顺序方案（仅单Sheet横向模式必填）。

    Raises:
        ValueError: 未确认/非法取值。
    """
    if not confirmed_value:
        raise ValueError(
            f'未确认"多统计日期字段顺序方案"（单Sheet横向模式必填）：可选 {list(FIELD_ORDER_SCHEMES.keys())}'
        )
    val = str(confirmed_value).strip()
    if val in FIELD_ORDER_SCHEMES:
        return val
    for key, meta in FIELD_ORDER_SCHEMES.items():
        if val == meta['name'] or val.startswith('方案一') and key == SCHEME_BY_METRIC \
                or val.startswith('方案二') and key == SCHEME_BY_DATE:
            return key
    raise ValueError(
        f'字段顺序方案非法："{confirmed_value}"。可选：{list(FIELD_ORDER_SCHEMES.keys())}'
    )


def get_confirmed_mode_from_registry() -> Tuple[Optional[str], Optional[str]]:
    """从确认注册表（confirmation_status）读取已确认的输出方式与字段顺序方案。

    供 AI 交互模式使用；未注册或注册表不可用时返回 (None, None)，由调用方走 AskUserQuestion。
    """
    mode, scheme = None, None
    try:
        from confirmation_status import get_records
        records = get_records()
        rec = records.get(CONFIRM_ITEM_OUTPUT_MODE)
        if rec is not None:
            mode = rec.value
        rec = records.get(CONFIRM_ITEM_FIELD_SCHEME)
        if rec is not None:
            scheme = rec.value
    except Exception as e:  # 注册表不可用时静默降级
        logger.debug('读取确认注册表失败（降级为 None）：%s', e)
    return mode, scheme


def validate_confirmation(mode: str, dates: Sequence[str], scheme: str = None) -> None:
    """校验"输出方式 + 统计日期 + 字段顺序方案"组合的合法性。

    Raises:
        ValueError: 组合不合法（含明确提示）。
    """
    mode = resolve_output_mode(mode)
    parsed = parse_multi_dates(_join_dates(dates))
    survival_mode = OUTPUT_MODES[mode]['survival_mode']

    if survival_mode == 'range' and len(parsed) < 2:
        raise ValueError(
            f'输出方式"{OUTPUT_MODES[mode]["name"]}"为区间判定，需要至少 2 个统计日期，当前：{parsed}'
        )
    if mode == OUTPUT_MODE_SINGLE_HORIZ:
        if not scheme:
            raise ValueError(
                f'输出方式"{OUTPUT_MODES[mode]["name"]}"必须确认字段顺序方案：{list(FIELD_ORDER_SCHEMES.keys())}'
            )
        resolve_field_scheme(scheme)


# ============================================================
# 检查范围推导
# ============================================================

def build_point_scope(target_date: str, multi_point_dates: Sequence[str] = None) -> Dict[str, object]:
    """构造时点模式的检查范围（多Sheet/多文件模式按日期分别调用）。"""
    return {
        'survival_type': 'point',
        'target_date': target_date,
        'multi_point_dates': list(multi_point_dates) if multi_point_dates else None,
    }


def build_range_scope(dates: Sequence[str]) -> Dict[str, object]:
    """构造区间模式的检查范围（单Sheet纵向/横向模式）。

    基于统计日期最小日期 A1 与最大日期 A4：
      survival_type = 'range'
      survival_date_range = (A1, A4)
    """
    a1, a4 = compute_range_scope(dates)
    return {
        'survival_type': 'range',
        'survival_date_range': (a1, a4),
        'multi_point_dates': parse_multi_dates(_join_dates(dates)),
    }


def build_check_scope(mode: str, dates: Sequence[str]) -> Dict[str, object]:
    """按输出方式返回统一的检查范围配置（供 overview_config / 检查上下文使用）。

    - 时点模式：返回 {survival_type:'point', multi_point_dates:[...], target_date:...}，
      其中 target_date 取最大日期作为概览展示锚点；逐日期检查由检查端按各 Sheet/文件日期执行。
    - 区间模式：返回 {survival_type:'range', survival_date_range:(A1,A4), multi_point_dates:[...]}。
    """
    mode = resolve_output_mode(mode)
    dates = parse_multi_dates(_join_dates(dates))
    if OUTPUT_MODES[mode]['survival_mode'] == 'range':
        return build_range_scope(dates)
    return build_point_scope(dates[-1], dates)


# ============================================================
# 字段顺序（问题2修复 + 2.2.3 字段顺序确认机制）
# ============================================================

# 默认指标块定义：指标块名 -> (统计日期列, 指标列列表)
# 导出脚本可传入自定义 metric_blocks 覆盖
DEFAULT_METRIC_BLOCKS: List[Dict[str, object]] = [
    {
        'block_name': '收益率',
        'stat_date_col': '收益率统计日期',
        'metric_cols': ['近1月年化收益率（%）', '近3月年化收益率（%）'],
    },
    {
        'block_name': '最大回撤',
        'stat_date_col': '最大回撤统计日期',
        'metric_cols': ['近1月最大回撤（%）', '近3月最大回撤（%）'],
    },
]


def build_horizontal_plan(
    metric_blocks: Sequence[Dict[str, object]],
    dates: Sequence[str],
    scheme: str = SCHEME_BY_DATE,
) -> List[str]:
    """构造单Sheet横向模式的列顺序（问题2修复：统计日期紧跟所属指标）。

    Args:
        metric_blocks: 指标块列表，每块为 {'block_name', 'stat_date_col', 'metric_cols'}。
        dates: 统计日期列表（升序）。
        scheme: SCHEME_BY_METRIC（方案一：按指标类型集中）或 SCHEME_BY_DATE（方案二：按统计日期集中）。

    Returns:
        按方案排列的完整列名列表（含日期前缀）。

    示例（dates=[2026-07-01, 2026-07-07]，默认指标块）：
      方案一(by_metric)：
        2026-07-01收益率统计日期, 2026-07-07收益率统计日期,
        2026-07-01近1月年化收益率（%）, 2026-07-07近1月年化收益率（%）,
        2026-07-01近3月年化收益率（%）, 2026-07-07近3月年化收益率（%）, ...
      方案二(by_date)：
        2026-07-01收益率统计日期, 2026-07-01近1月年化收益率（%）, 2026-07-01近3月年化收益率（%）,
        2026-07-07收益率统计日期, 2026-07-07近1月年化收益率（%）, 2026-07-07近3月年化收益率（%）, ...
    """
    if not metric_blocks:
        raise ValueError('metric_blocks 不能为空')
    scheme = resolve_field_scheme(scheme)
    dates = parse_multi_dates(_join_dates(dates))

    plan: List[str] = []
    if scheme == SCHEME_BY_METRIC:
        # 方案一：先按指标类型分组，组内按统计日期排列
        for block in metric_blocks:
            stat_col = _require_block_field(block, 'stat_date_col')
            for d in dates:
                plan.append(f'{d}{stat_col}')
            for metric_col in _require_block_field(block, 'metric_cols'):
                for d in dates:
                    plan.append(f'{d}{metric_col}')
    else:
        # 方案二：先按统计日期分组，组内按指标排列
        for d in dates:
            for block in metric_blocks:
                plan.append(f'{d}{_require_block_field(block, "stat_date_col")}')
                for metric_col in _require_block_field(block, 'metric_cols'):
                    plan.append(f'{d}{metric_col}')
    return plan


def _require_block_field(block: Dict[str, object], key: str):
    val = block.get(key)
    if val is None:
        raise ValueError(f'指标块缺少字段"{key}"：{block}')
    return val


# ============================================================
# 数据去重（2.2.2 单Sheet输出方式去重机制）
# ============================================================

def extract_metric_columns(
    columns: Sequence[str],
    metric_blocks: Sequence[Dict[str, object]],
) -> List[str]:
    """从列名集合中识别属于指标块的列（含日期前缀列名）。"""
    if not metric_blocks:
        return []
    base_names = set()
    for block in metric_blocks:
        base_names.add(_require_block_field(block, 'stat_date_col'))
        base_names.update(_require_block_field(block, 'metric_cols'))
    result = []
    for col in columns:
        col_str = str(col)
        for base in base_names:
            if base in col_str:
                result.append(col_str)
                break
    return result


def dedupe_basic_info(
    df: pd.DataFrame,
    key_cols: Sequence[str] = DEFAULT_DEDUP_KEYS,
    metric_blocks: Sequence[Dict[str, object]] = None,
) -> pd.DataFrame:
    """去重"与统计日期无关"的产品基本信息（2.2.2）。

    逻辑：
      - 先剔除指标列（含日期前缀列），仅保留基础信息列；
      - 按 key_cols（默认登记编码+发行机构销售代码）去重，保留首行。

    Args:
        df: 原始 DataFrame（可能含日期前缀指标列）。
        key_cols: 去重键。
        metric_blocks: 指标块定义（用于识别指标列）；None 时不剔除指标列。

    Returns:
        去重后的基础信息 DataFrame（列顺序保持原样）。
    """
    if df is None or df.empty:
        return df.copy() if df is not None else df
    df_copy = df.copy()
    metric_cols = extract_metric_columns(df_copy.columns, metric_blocks or [])
    basic_cols = [c for c in df_copy.columns if c not in metric_cols]
    df_basic = df_copy[basic_cols]
    keys = [c for c in key_cols if c in df_basic.columns]
    if not keys:
        raise ValueError(f'去重键 {list(key_cols)} 均不在数据列中，实际列：{list(df_basic.columns)}')
    df_basic = df_basic.drop_duplicates(subset=keys, keep='first').reset_index(drop=True)
    return df_basic


def merge_wide_master(
    per_date_dfs: Dict[str, pd.DataFrame],
    key_cols: Sequence[str] = DEFAULT_DEDUP_KEYS,
    priority: str = 'latest',
    metric_blocks: Sequence[Dict[str, object]] = None,
) -> pd.DataFrame:
    """合并多统计日期的基础信息为宽表主表（产品并集）。

    同一产品在多统计日期的基础信息取"最新统计日期"（priority='latest'）或"最早统计日期"（'earliest'），
    保证产品实际结束日期等信息与最新状态一致。

    Args:
        per_date_dfs: {统计日期: DataFrame}
        key_cols: 去重键（默认登记编码+发行机构销售代码）
        priority: 'latest'（最新统计日期优先）/ 'earliest'
        metric_blocks: 指标块定义；提供时剔除指标列，仅保留与统计日期无关的基础信息列。

    Returns:
        主表 DataFrame（按 key_cols 去重；metric_blocks 提供时仅含基础信息列）。
    """
    if not per_date_dfs:
        raise ValueError('per_date_dfs 不能为空')
    frames = []
    for d, df in sorted(per_date_dfs.items()):
        if df is None or df.empty:
            continue
        tmp = df.copy()
        tmp['_统计日期'] = d
        frames.append(tmp)
    if not frames:
        return pd.DataFrame()
    merged = pd.concat(frames, ignore_index=True)
    merged = merged.sort_values('_统计日期', ascending=(priority != 'latest'))
    merged = merged.drop_duplicates(subset=[c for c in key_cols if c in merged.columns], keep='first')
    merged = merged.drop(columns=['_统计日期'])
    if metric_blocks:
        metric_base = _collect_metric_base_names(metric_blocks)
        keep_cols = [c for c in merged.columns if c not in metric_base]
        merged = merged[keep_cols]
    return merged.reset_index(drop=True)


def _collect_metric_base_names(metric_blocks: Sequence[Dict[str, object]]) -> set:
    """汇总指标块的全部基础列名（统计日期列 + 指标列）。"""
    base = set()
    for block in metric_blocks or []:
        base.add(_require_block_field(block, 'stat_date_col'))
        base.update(_require_block_field(block, 'metric_cols'))
    return base


# ============================================================
# 数据形态转换（单Sheet纵向 / 单Sheet横向）
# ============================================================

def to_vertical_long(
    per_date_dfs: Dict[str, pd.DataFrame],
    date_col: str = '统计日期',
) -> pd.DataFrame:
    """把多统计日期数据转换为单Sheet纵向格式（2.2.1c）。

    为每个统计日期追加 date_col 列（如"统计日期"），纵向拼接；
    各统计日期 DataFrame 需使用同一套指标列名（不含日期前缀）。

    Returns:
        纵向 DataFrame，行数 = 各统计日期行数之和，列数不变（新增 date_col）。
    """
    if not per_date_dfs:
        raise ValueError('per_date_dfs 不能为空')
    frames = []
    ref_cols = None
    for d, df in sorted(per_date_dfs.items()):
        if df is None or df.empty:
            continue
        if ref_cols is None:
            ref_cols = list(df.columns)
        elif list(df.columns) != ref_cols:
            raise ValueError(
                f'各统计日期列结构不一致：{d} 的列为 {list(df.columns)}，基准列为 {ref_cols}'
            )
        tmp = df.copy()
        tmp[date_col] = d
        frames.append(tmp)
    if not frames:
        return pd.DataFrame(columns=ref_cols or [date_col])
    return pd.concat(frames, ignore_index=True)


def to_horizontal_wide(
    per_date_dfs: Dict[str, pd.DataFrame],
    metric_blocks: Sequence[Dict[str, object]],
    dates: Sequence[str] = None,
    scheme: str = SCHEME_BY_DATE,
    key_cols: Sequence[str] = DEFAULT_DEDUP_KEYS,
    basic_df: pd.DataFrame = None,
) -> pd.DataFrame:
    """把多统计日期数据转换为单Sheet横向宽表（2.2.1d + 问题2字段顺序修复）。

    - 产品基本信息（与统计日期无关）去重，取产品并集（basic_df 未提供时自动 merge_wide_master）；
    - 各统计日期指标列加日期前缀，按 build_horizontal_plan 指定的顺序横向排列；
    - 数据行数 = 多统计日期产品并集。

    Returns:
        宽表 DataFrame（基础信息列 + 按方案排列的日期前缀指标列）。
    """
    if not per_date_dfs:
        raise ValueError('per_date_dfs 不能为空')
    dates = parse_multi_dates(_join_dates(dates)) if dates else sorted(per_date_dfs.keys())
    plan = build_horizontal_plan(metric_blocks, dates, scheme)

    if basic_df is None:
        basic_df = merge_wide_master(
            per_date_dfs, key_cols=key_cols, priority='latest',
            metric_blocks=metric_blocks,
        )
    if basic_df.empty:
        return basic_df
    # 防御：确保主表不含指标基础列（避免指标列混入基础信息）
    metric_base = _collect_metric_base_names(metric_blocks)
    basic_df = basic_df[[c for c in basic_df.columns if c not in metric_base]]

    master = basic_df.copy()
    id_key = '子产品ID' if '子产品ID' in master.columns else (
        key_cols[0] if key_cols and key_cols[0] in master.columns else None)
    if id_key is None:
        raise ValueError(f'无法确定主键列（子产品ID 或去重键 {key_cols}）')

    for d in dates:
        df = per_date_dfs.get(d)
        if df is None or df.empty:
            for col in plan:
                if col.startswith(d):
                    master[col] = pd.NA
            continue
        rename = {}
        for block in metric_blocks:
            rename[_require_block_field(block, 'stat_date_col')] = f'{d}{_require_block_field(block, "stat_date_col")}'
            for mc in _require_block_field(block, 'metric_cols'):
                rename[mc] = f'{d}{mc}'
        df_ren = df[[id_key] + list(rename.keys())].rename(columns=rename)
        master = master.merge(df_ren, on=id_key, how='left')

    # 列顺序：基础信息列 + 横向方案列
    basic_cols = [c for c in master.columns if c not in set(plan)]
    ordered = [c for c in plan if c in master.columns]
    return master[basic_cols + ordered].reset_index(drop=True)


# ============================================================
# 输出（多Sheet / 多文件）
# ============================================================

def _write_data_sheet(wb, sheet_name: str, df: pd.DataFrame, header_row: int = 4) -> None:
    """按框架统一表头规范（第 header_row 行写入列名）写入一个数据 Sheet。"""
    from openpyxl.styles import Font, PatternFill
    ws = wb.create_sheet(title=str(sheet_name)[:31])
    ws['A1'] = f'生成时间：{pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}'
    ws['A2'] = f'统计日期：{sheet_name}；共 {len(df)} 行 x {len(df.columns)} 列'
    for j, col in enumerate(df.columns, start=1):
        cell = ws.cell(row=header_row, column=j, value=col)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='4472C4')
    df_fix = df.astype('object')
    for i, row in enumerate(df_fix.itertuples(index=False), start=header_row + 1):
        for j, val in enumerate(row, start=1):
            ws.cell(row=i, column=j, value=val)


def export_multi_sheet(
    per_date_dfs: Dict[str, pd.DataFrame],
    output_path: str,
    header_row: int = 4,
) -> str:
    """多Sheet页输出（2.2.1a）：每个统计日期一个 Sheet，Sheet 名含统计日期。"""
    from openpyxl import Workbook
    if not per_date_dfs:
        raise ValueError('per_date_dfs 不能为空')
    wb = Workbook()
    wb.remove(wb.active)
    for d, df in sorted(per_date_dfs.items()):
        _write_data_sheet(wb, d, df, header_row=header_row)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or '.', exist_ok=True)
    # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
    add_disclaimer_sheet(wb)
    wb.save(output_path)
    logger.info('多Sheet输出完成：%s（%d 个统计日期）', output_path, len(per_date_dfs))
    return output_path


def export_multi_file(
    per_date_dfs: Dict[str, pd.DataFrame],
    output_dir: str,
    base_name: str,
    header_row: int = 4,
) -> List[str]:
    """多文件输出（2.2.1b）：每个统计日期一个独立 Excel 文件，文件名含统计日期。"""
    from openpyxl import Workbook
    if not per_date_dfs:
        raise ValueError('per_date_dfs 不能为空')
    os.makedirs(output_dir, exist_ok=True)
    paths = []
    for d, df in sorted(per_date_dfs.items()):
        wb = Workbook()
        wb.remove(wb.active)
        _write_data_sheet(wb, d, df, header_row=header_row)
        fname = f'{base_name}_{d}.xlsx'
        fpath = os.path.join(output_dir, fname)
        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        add_disclaimer_sheet(wb)
        wb.save(fpath)
        paths.append(fpath)
        logger.info('多文件输出完成：%s', fpath)
    return paths
