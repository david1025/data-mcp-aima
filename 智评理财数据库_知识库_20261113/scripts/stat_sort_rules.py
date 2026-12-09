#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
stat_sort_rules - 统计结果展示排序规则

版本: v1.0
创建日期: 2026-08-26

职责：
  承接「统计结果展示规则」——强制用户明示排序方向（从高到低 / 从低到高 / 默认秩序），
  并提供 6 大维度的默认排序秩序与空值置尾的统一实现。

排序方向定义（强制用户三选一，见 confirm_sort_selection）：
  a) SORT_DIR_DESC  = 'desc'    从高到低（需用户指定排序列）
  b) SORT_DIR_ASC   = 'asc'     从低到高（需用户指定排序列）
  c) SORT_DIR_DEFAULT = 'default' 默认排序（按维度秩序，见 DEFAULT_ORDER_RULES）

默认秩序维度（DEFAULT_ORDER_RULES）：
  风险等级 / 投资性质 / 投资性质二级 / 开放类型 / 币种 / 最短持有期限。
  其中「最短持有期限」为数值类标签（1天 ~ 1097天及以上），按区间升序排列。

空值置尾硬性规则：
  所有排序（含默认秩序）一律将空值（None/NaN/空字符串）置于结果列表末尾，
  通过 apply_sort 的 na_position='last' 与秩映射中的 None 兜底共同保证。

接口速览：
  apply_sort(df, sort_col, direction, dimension/default_order)
  normalize_value(dimension, val) / build_default_rank(dimension)
  confirm_sort_selection(dimension, non_interactive, default)
"""

from dataclasses import dataclass
from typing import Any, List, Optional

import pandas as pd

__version__ = '1.0.0'


# ============================================================
# 排序方向常量
# ============================================================

SORT_DIR_DESC = 'desc'        # 从高到低
SORT_DIR_ASC = 'asc'          # 从低到高
SORT_DIR_DEFAULT = 'default'  # 默认秩序（维度秩序 / 传统业务口径）

SORT_DIR_OPTIONS = [
    {'key': '1', 'direction': SORT_DIR_DESC, 'need_sort_col': True,
     'description': '从高到低排序（需指定排序列）'},
    {'key': '2', 'direction': SORT_DIR_ASC, 'need_sort_col': True,
     'description': '从低到高排序（需指定排序列）'},
    {'key': '3', 'direction': SORT_DIR_DEFAULT, 'need_sort_col': False,
     'description': '默认排序方式（按维度秩序 / 业务口径）'},
]


# ============================================================
# 维度默认秩序（依据统计分析规范）
# ============================================================

RISK_LEVEL_ORDER = [
    '一级（低风险）', '二级（中低风险）', '三级（中风险）',
    '四级（中高风险）', '五级（高风险）',
]

INVESTMENT_NATURE_ORDER = [
    '现金管理类', '固定收益类', '混合类', '权益类', '商品及金融衍生品类',
]

INVESTMENT_NATURE_SECONDARY_ORDER = [
    '现金管理类', '纯固收类', '固收增强类', '其他固收类',
    '偏债混合类', '平衡混合类', '灵活配置类', '偏股混合类', '其他混合类',
    '权益类', '商品及金融衍生品类',
]

OPEN_TYPE_ORDER = [
    '活期型', '最短持有期型', '客户周期型', '申赎分离型', '定开型',
    '仅开放申购', '仅开放赎回', '其他开放式', '封闭式',
]

# 币种秩序：仅固定「人民币 → 美元」两个币种的先后顺序；
#   其余币种（欧元/英镑/澳元/港币等）彼此之间**无强制顺序**，也不合并为「其他币种」，
#   排序时统一映射到固定秩序之后（秩 = len(CURRENCY_ORDER)，秩相同、稳定排序保留原相对顺序）。
#   因此分布表中每条币种仍作为独立分类行展示，不合并。
CURRENCY_ORDER = [
    '人民币', '美元',
]

HOLDING_PERIOD_ORDER = [
    '1天', '2-7天', '8-31天', '32-92天', '93-184天',
    '185-366天', '367-1096天', '1097天及以上',
]

# 维度名 -> 默认秩序
DEFAULT_ORDER_RULES = {
    '风险等级': RISK_LEVEL_ORDER,
    '投资性质': INVESTMENT_NATURE_ORDER,
    '投资性质二级': INVESTMENT_NATURE_SECONDARY_ORDER,
    '开放类型': OPEN_TYPE_ORDER,
    '币种': CURRENCY_ORDER,
    '最短持有期限': HOLDING_PERIOD_ORDER,
}


# ============================================================
# 维度值归一化与秩映射
# ============================================================

# 风险等级别名归一化（数据可能出现 "一级"/"1级"/"1" 等变体）
_RISK_ALIAS = {
    '一级': '一级（低风险）', '1级': '一级（低风险）', '1': '一级（低风险）',
    '低风险': '一级（低风险）',
    '二级': '二级（中低风险）', '2级': '二级（中低风险）', '2': '二级（中低风险）',
    '中低风险': '二级（中低风险）',
    '三级': '三级（中风险）', '3级': '三级（中风险）', '3': '三级（中风险）',
    '中风险': '三级（中风险）',
    '四级': '四级（中高风险）', '4级': '四级（中高风险）', '4': '四级（中高风险）',
    '中高风险': '四级（中高风险）',
    '五级': '五级（高风险）', '5级': '五级（高风险）', '5': '五级（高风险）',
    '高风险': '五级（高风险）',
}


def normalize_value(dimension: str, val: Any) -> Optional[str]:
    """将维度取值归一化为默认秩序中的标准标签

    参数:
      dimension: 维度名（DEFAULT_ORDER_RULES 键）；
      val: 待归一化的取值。

    返回:
      str: 命中标准标签则返回之；无法识别返回 None（空值/未知值）。
    """
    if val is None:
        return None
    if isinstance(val, float) and pd.isna(val):
        return None
    s = str(val).strip()
    if not s:
        return None
    order = DEFAULT_ORDER_RULES.get(dimension)
    if not order:
        return None
    # 精确命中
    if s in order:
        return s
    # 风险等级别名
    if dimension == '风险等级' and s in _RISK_ALIAS:
        return _RISK_ALIAS[s]
    # 部分包含命中：某一标准标签包含该输入（如 "债券+非标类" 不在秩序中时按未知处理）
    for label in order:
        if label in s or s in label:
            return label
    return None


def build_default_rank(dimension: str) -> dict:
    """构建维度默认秩映射 {标准标签 -> 秩}

    返回:
      dict: 秩越小越靠前；未知标签不在映射中（apply_sort 会将其置于已识别值之后、
            空值之前）。
    """
    order = DEFAULT_ORDER_RULES.get(dimension, [])
    return {label: i for i, label in enumerate(order)}


def _null_mask(series: pd.Series) -> pd.Series:
    """判定序列空值（None/NaN/空字符串）"""
    return series.map(lambda x: (
        x is None
        or (isinstance(x, float) and pd.isna(x))
        or (isinstance(x, str) and x.strip() in ('', 'nan', 'NaN', 'None', '<NA>'))
    ))


# ============================================================
# 核心排序
# ============================================================

def apply_sort(df: pd.DataFrame, sort_col: str,
               direction: str = SORT_DIR_DEFAULT,
               dimension: Optional[str] = None,
               default_order: Optional[List[str]] = None) -> pd.DataFrame:
    """应用排序规则（含空值置尾）

    参数:
      df: 待排序数据底稿；
      sort_col: 排序列名；
      direction: SORT_DIR_DESC / SORT_DIR_ASC / SORT_DIR_DEFAULT；
      dimension: 方向为 default 时，按该维度的 DEFAULT_ORDER_RULES 秩序排序
                 （优先级高于 default_order）；
      default_order: 方向为 default 且未提供 dimension 时的自定义秩序列表。

    返回:
      pd.DataFrame: 排序后的副本（不修改原 df）。

    规则:
      - direction == desc/asc：按 sort_col 数值直接升降序，na_position='last'；
      - direction == default：先归一化到标准标签并映射秩，按秩升序，
        空值与未识别值一并置尾；
      - 所有模式下空值一律置尾。
    """
    if df is None or sort_col not in df.columns:
        raise ValueError(f'排序列不存在或 df 为空: {sort_col!r}')

    if direction not in (SORT_DIR_DESC, SORT_DIR_ASC, SORT_DIR_DEFAULT):
        raise ValueError(f'非法排序方向: {direction!r}')

    if direction in (SORT_DIR_DESC, SORT_DIR_ASC):
        ascending = direction == SORT_DIR_ASC
        return df.sort_values(by=sort_col, ascending=ascending,
                              na_position='last', kind='mergesort')

    # default 秩序
    order = None
    if dimension and dimension in DEFAULT_ORDER_RULES:
        order = DEFAULT_ORDER_RULES[dimension]
    elif default_order:
        order = default_order
    if not order:
        # 无秩序定义时退化为按列升序，空值置尾
        return df.sort_values(by=sort_col, ascending=True,
                              na_position='last', kind='mergesort')

    rank_map = {label: i for i, label in enumerate(order)}
    series = df[sort_col]

    def _rank(val: Any):
        if _null_mask(pd.Series([val])).iloc[0]:
            return None
        norm = normalize_value(dimension, val) if dimension else None
        if norm is not None:
            return rank_map.get(norm)
        return rank_map.get(str(val).strip(), len(order))

    rank_series = series.map(_rank)
    work = df.copy()
    work['__rank__'] = rank_series
    # 秩为 None 的（空值）通过 na_position='last' 置尾；秩为 len(order) 的未知值排在已识别之后
    result = work.sort_values(by='__rank__', ascending=True,
                              na_position='last', kind='mergesort')
    return result.drop(columns=['__rank__'])


# ============================================================
# 强制排序选择确认
# ============================================================

@dataclass
class SortSelection:
    """排序选择结果（用户确认后生成）"""
    direction: str
    sort_col: Optional[str] = None
    dimension: Optional[str] = None
    description: str = ''


def confirm_sort_selection(dimension: Optional[str] = None,
                           default_sort_col: Optional[str] = None,
                           non_interactive: bool = False,
                           default: str = SORT_DIR_DEFAULT,
                           logger=None) -> SortSelection:
    """强制排序选择机制

    在 TRAE 环境中，主 Agent 必须将 a/b/c 三种顺序完整展示给用户，
    由用户明确选择以下之一：
      a) 从高到低排序（需用户指定排序列）
      b) 从低到高排序（需用户指定排序列）
      c) 默认排序方式（按维度秩序 / 业务口径）

    参数:
      dimension: 统计维度名（风险等级/投资性质/投资性质二级/开放类型/币种/最短持有期限），
                 用于默认秩序（方向 c）；
      default_sort_col: 默认排序列（方向 a/b 缺省时使用）；
      non_interactive: 非交互模式；True 时不读取 input，直接按 default 返回；
      default: 默认方向（SORT_DIR_DESC/ASC/DEFAULT）；
      logger: 日志记录器。

    返回:
      SortSelection: 用户确认的排序选择。

    异常:
      ValueError: 非交互模式选择了需要排序列的方向但未提供 default_sort_col。
    """
    if logger:
        logger.info('【统计排序确认】请用户明确选择展示顺序（a/b/c）：')
        for opt in SORT_DIR_OPTIONS:
            logger.info(f'  [{opt["key"]}] {"从高到低" if opt["direction"]==SORT_DIR_DESC else ("从低到高" if opt["direction"]==SORT_DIR_ASC else "默认排序")}'
                        f'：{opt["description"]}')

    default_key = next((o['key'] for o in SORT_DIR_OPTIONS
                        if o['direction'] == default), '3')
    try:
        choice = input('  请输入排序选择（1=从高到低，2=从低到高，3=默认，默认 '
                       + default_key + '）：').strip() or default_key
    except (EOFError, KeyboardInterrupt):
        choice = default_key
        non_interactive = True

    mapped = {o['key']: o for o in SORT_DIR_OPTIONS}
    opt = mapped.get(choice, mapped[default_key])
    direction = opt['direction']
    sort_col = default_sort_col

    if opt['need_sort_col'] and not sort_col and non_interactive:
        raise ValueError(
            f'排序方向 {direction!r} 需要指定排序列，但未提供 default_sort_col，'
            '请通过 AskUserQuestion 明确排序列'
        )

    if opt['need_sort_col'] and not sort_col:
        try:
            sort_col = input('  请输入排序列名：').strip() or None
        except (EOFError, KeyboardInterrupt):
            sort_col = None
        if not sort_col:
            raise ValueError('排序方向需要排序列，请提供排序列后再执行')

    desc = opt['description']
    if direction == SORT_DIR_DEFAULT:
        desc += f'（维度秩序：{dimension or "自定义"}）'
    else:
        desc += f'（排序列：{sort_col}）'

    if logger:
        logger.info(f'排序确认完成: direction={direction}, sort_col={sort_col}, '
                    f'dimension={dimension}, desc={desc}')
    return SortSelection(direction=direction, sort_col=sort_col,
                         dimension=dimension, description=desc)
