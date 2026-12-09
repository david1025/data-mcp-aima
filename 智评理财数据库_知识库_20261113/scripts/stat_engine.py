#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
stat_engine - 通用统计算法库

版本: v1.0
创建日期: 2026-08-26

定位：
  面向智评理财数据库「数据统计」环节的纯算法层，提供求和、计数、中位数、平均数、
  众数、极差、标准差、方差、分位数、加权均值等基础统计能力，以及加权确认机制和
  统计结果验证流程。模块不依赖数据库连接，仅依赖 pandas / numpy / 标准库，可在任意
  数据底稿（DataFrame）上直接运行，是 stat_pipeline / stat_sort_rules / stat_table_format
  的共同底层。

设计约定（与知识库既有规范一致）：
  - 空值（None / NaN / 空字符串）一律视为缺失值，默认参与 drop_na 处理；
  - 除明确标注的统计项（如 count(include_na=True)、求和空集返回 0）外，
    计算结果为空时返回 None，避免将"无数据"误报为"数值 0"；
  - 所有函数保持纯函数风格，不修改传入的 Series / DataFrame；
  - 加权统计必须在用户明确指定「加权方式 / 权重来源 / 计算逻辑」后才允许执行，
    否则抛出 WeightedStatConfigError，用于在 TRAE 环境中强制 AskUserQuestion 确认。

接口速览：
  stat_sum(value) / stat_count(value) / stat_mean(value) / stat_median(value)
  stat_mode(value) / stat_min(value) / stat_max(value) / stat_range(value)
  stat_variance(value) / stat_std(value) / stat_quantile(value, q)
  weighted_mean(value, weights) / stat_weighted_mean(value, weight_spec, df=None)
  describe(value) / stat_distribution(value)
  verify_stat_result(name, computed, reference, tol)

  WeightSpec（加权配置） / confirm_weighted_stat（加权确认机制，强制）
"""

from dataclasses import dataclass, field
from typing import Any, List, Optional, Union

import numpy as np
import pandas as pd

__version__ = '1.0.0'


# ============================================================
# 异常与常量
# ============================================================

class StatError(Exception):
    """统计异常基类"""


class WeightedStatConfigError(StatError):
    """加权统计未获用户确认时抛出

    用于在 TRAE 环境中强制要求用户通过 AskUserQuestion 指定：
      1. 加权方式（均匀 / 用户权重 / 数据列权重 / 频次权重）
      2. 权重来源（用户输入 / 底稿字段 / 自动推导）
      3. 计算逻辑描述
    未指定前不得执行加权计算。
    """


# 加权方式
WEIGHT_METHOD_UNIFORM = 'uniform'      # 均匀加权（等价于算术平均）
WEIGHT_METHOD_USER = 'user'            # 用户逐一指定权重
WEIGHT_METHOD_COLUMN = 'column'        # 使用底稿指定权重列
WEIGHT_METHOD_FREQUENCY = 'frequency'  # 依据取值频次加权

# 权重来源
WEIGHT_SOURCE_USER = 'user'            # 用户输入
WEIGHT_SOURCE_DATA = 'data'            # 底稿字段
WEIGHT_SOURCE_AUTO = 'auto'            # 自动推导（频率等）


# ============================================================
# 加权配置结构
# ============================================================

@dataclass
class WeightSpec:
    """加权统计配置（用户确认后的结构）

    字段说明：
      method: 加权方式，取值见 WEIGHT_METHOD_*；
      source: 权重来源，取值见 WEIGHT_SOURCE_*；
      weight_column: 当 method == WEIGHT_METHOD_COLUMN 时的权重列名；
      user_weights: 当 method == WEIGHT_METHOD_USER 时的 {取值 -> 权重} 映射，
                    若为标量数字则统一应用于所有取值；
      logic_desc: 计算逻辑描述（必填，用于审计与核对）。
    """

    method: str
    source: str
    weight_column: Optional[str] = None
    user_weights: Optional[Union[dict, float]] = None
    logic_desc: str = ''

    def __post_init__(self):
        valid_methods = {
            WEIGHT_METHOD_UNIFORM, WEIGHT_METHOD_USER,
            WEIGHT_METHOD_COLUMN, WEIGHT_METHOD_FREQUENCY,
        }
        if self.method not in valid_methods:
            raise WeightedStatConfigError(
                f'非法加权方式: {self.method!r}，可选 {sorted(valid_methods)}'
            )
        valid_sources = {WEIGHT_SOURCE_USER, WEIGHT_SOURCE_DATA, WEIGHT_SOURCE_AUTO}
        if self.source not in valid_sources:
            raise WeightedStatConfigError(
                f'非法权重来源: {self.source!r}，可选 {sorted(valid_sources)}'
            )


# ============================================================
# 空值与数值工具
# ============================================================

def _is_null(val) -> bool:
    """判断单值是否为空（None / NaN / 空字符串 / 'nan'）"""
    if val is None:
        return True
    if isinstance(val, float) and pd.isna(val):
        return True
    if isinstance(val, str) and val.strip() in ('', 'nan', 'NaN', 'None', '<NA>'):
        return True
    return False


def _to_series(value: Any) -> pd.Series:
    """将输入统一转换为 pandas Series

    支持：Series、一维可迭代对象（list / tuple / numpy.ndarray）、标量。
    """
    if isinstance(value, pd.Series):
        return value
    if isinstance(value, (list, tuple, np.ndarray)):
        return pd.Series(value)
    if np.isscalar(value):
        return pd.Series([value])
    raise StatError(f'不支持的统计输入类型: {type(value)!r}')


def _clean_series(value: Any, drop_na: bool = True) -> pd.Series:
    """清洗统计序列：可选剔除空值，并统一为数值型（无法转数值的剔除）"""
    s = _to_series(value)
    non_null = s.map(lambda x: (not _is_null(x)))
    s = s[non_null]
    if drop_na:
        # 统一转数值，转不掉的剔除（避免混入文本干扰均值/方差）
        numeric = pd.to_numeric(s, errors='coerce')
        s = s[numeric.notna()]
    return s.reset_index(drop=True)


def _require_non_empty(s: pd.Series, name: str) -> None:
    """非空校验：空序列抛异常，避免静默返回错误统计值"""
    if len(s) == 0:
        raise StatError(f'统计序列为空，无法计算 {name}')


# ============================================================
# 基础统计原语
# ============================================================

def stat_sum(value: Any, drop_na: bool = True) -> float:
    """求和

    参数:
      value: 数值 Series / 一维可迭代对象；
      drop_na: 是否剔除空值（默认 True）。

    返回:
      float: 求和结果；当剔除空值后为空序列时返回 0.0（与 pandas 约定一致）。
    """
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return 0.0
    return float(s.sum())


def stat_count(value: Any, include_na: bool = False) -> int:
    """计数

    参数:
      value: Series / 一维可迭代对象；
      include_na: 是否含空值（默认 False，含空值则返回总行数）。

    返回:
      int: 计数结果。
    """
    s = _to_series(value)
    if include_na:
        return int(len(s))
    return int(s.map(lambda x: not _is_null(x)).sum())


def stat_mean(value: Any, drop_na: bool = True) -> Optional[float]:
    """算术平均数

    参数:
      value: 数值 Series / 一维可迭代对象；
      drop_na: 是否剔除空值（默认 True）。

    返回:
      float: 平均数；空序列返回 None。
    """
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return None
    return float(s.mean())


def stat_median(value: Any, drop_na: bool = True) -> Optional[float]:
    """中位数

    参数:
      value: 数值 Series / 一维可迭代对象；
      drop_na: 是否剔除空值（默认 True）。

    返回:
      float: 中位数；空序列返回 None。
    """
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return None
    return float(s.median())


def stat_mode(value: Any, drop_na: bool = True) -> Optional[List[Any]]:
    """众数（出现频次最高的取值）

    参数:
      value: Series / 一维可迭代对象；
      drop_na: 是否剔除空值（默认 True）。

    返回:
      list: 众数列表（唯一值统计，可能有多个）；无众数时返回 None。
    """
    s = _to_series(value)
    s = s[s.map(lambda x: not _is_null(x))] if drop_na else s
    if len(s) == 0:
        return None
    counts = s.value_counts(dropna=False)
    if len(counts) == 0:
        return None
    max_cnt = counts.iloc[0]
    modes = counts[counts == max_cnt].index.tolist()
    return modes if modes else None


def stat_min(value: Any, drop_na: bool = True) -> Optional[float]:
    """最小值"""
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return None
    return float(s.min())


def stat_max(value: Any, drop_na: bool = True) -> Optional[float]:
    """最大值"""
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return None
    return float(s.max())


def stat_range(value: Any, drop_na: bool = True) -> Optional[float]:
    """极差（最大值 - 最小值）"""
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return None
    return float(s.max() - s.min())


def stat_variance(value: Any, drop_na: bool = True, ddof: int = 1) -> Optional[float]:
    """方差（样本方差，ddof=1）

    参数:
      value: 数值 Series / 一维可迭代对象；
      drop_na: 是否剔除空值（默认 True）；
      ddof: 自由度修正，默认 1（样本方差）。

    返回:
      float: 方差；样本量不足时返回 None。
    """
    s = _clean_series(value, drop_na)
    if len(s) <= ddof:
        return None
    return float(s.var(ddof=ddof))


def stat_std(value: Any, drop_na: bool = True, ddof: int = 1) -> Optional[float]:
    """标准差（样本标准差，ddof=1）"""
    s = _clean_series(value, drop_na)
    if len(s) <= ddof:
        return None
    return float(s.std(ddof=ddof))


def stat_quantile(value: Any, q: float, drop_na: bool = True) -> Optional[float]:
    """分位数

    参数:
      value: 数值 Series / 一维可迭代对象；
      q: 分位点，取值 0~1（如 0.5 为中位数，0.25 为下四分位数）；
      drop_na: 是否剔除空值（默认 True）。

    返回:
      float: 分位数；空序列返回 None。
    """
    s = _clean_series(value, drop_na)
    if len(s) == 0:
        return None
    return float(s.quantile(q))


def describe(value: Any, drop_na: bool = True) -> dict:
    """汇总描述性统计（一次返回全套基础指标）

    返回:
      dict: 包含 count / sum / mean / median / mode / min / max / range /
            variance / std / q25 / q50 / q75 的核心指标。
    """
    s = _clean_series(value, drop_na)
    return {
        'count': stat_count(s, include_na=not drop_na),
        'sum': stat_sum(s, drop_na=drop_na),
        'mean': stat_mean(s, drop_na=drop_na),
        'median': stat_median(s, drop_na=drop_na),
        'mode': stat_mode(s, drop_na=drop_na),
        'min': stat_min(s, drop_na=drop_na),
        'max': stat_max(s, drop_na=drop_na),
        'range': stat_range(s, drop_na=drop_na),
        'variance': stat_variance(s, drop_na=drop_na),
        'std': stat_std(s, drop_na=drop_na),
        'q25': stat_quantile(s, 0.25, drop_na=drop_na),
        'q50': stat_quantile(s, 0.50, drop_na=drop_na),
        'q75': stat_quantile(s, 0.75, drop_na=drop_na),
    }


def stat_distribution(value: Any, drop_na: bool = True) -> pd.Series:
    """取值分布（分类统计频次）

    参数:
      value: Series / 一维可迭代对象；
      drop_na: 是否剔除空值（默认 True）。

    返回:
      pd.Series: index=取值，value=频次，按频次降序。
    """
    s = _to_series(value)
    s = s[s.map(lambda x: not _is_null(x))] if drop_na else s
    return s.value_counts(dropna=False)


# ============================================================
# 加权统计
# ============================================================

def weighted_mean(value: Any, weights: Any) -> float:
    """加权算术平均（底层实现）

    参数:
      value: 取值序列；
      weights: 与 value 等长的权重序列（标量时统一权重）。

    返回:
      float: 加权均值；权重和为 0 或序列为空时返回 0.0。

    计算公式：
      weighted_mean = Σ(v_i * w_i) / Σ(w_i)
    """
    vals = _clean_series(value, drop_na=True)
    w = _to_series(weights)
    if len(w) == 1 and len(vals) > 1:
        w = pd.Series([float(w.iloc[0])] * len(vals))
    elif len(w) != len(vals):
        # 权重与取值错位时统一取前 N 项（与清洗后取值对齐）
        w = _to_series(weights).reindex(range(len(vals))).fillna(0.0)
    total_w = float(w.sum())
    if total_w == 0 or len(vals) == 0:
        return 0.0
    return float((vals * w).sum() / total_w)


def _resolve_weights(series: pd.Series, weight_spec: WeightSpec,
                     df: Optional[pd.DataFrame]) -> pd.Series:
    """根据 WeightSpec 解析权重序列

    未获得合法配置时抛出 WeightedStatConfigError，强制用户确认后再执行。
    """
    if weight_spec is None:
        raise WeightedStatConfigError('加权统计必须提供 WeightSpec（用户确认后生成）')

    method = weight_spec.method

    if method == WEIGHT_METHOD_UNIFORM:
        return pd.Series([1.0] * len(series), index=series.index)

    if method == WEIGHT_METHOD_USER:
        if weight_spec.user_weights is None:
            raise WeightedStatConfigError(
                '加权方式为「用户权重」但未提供 user_weights，请明确每个取值的权重'
            )
        if isinstance(weight_spec.user_weights, dict):
            return series.map(
                lambda v: float(weight_spec.user_weights.get(v, 0.0))
            )
        # 标量权重统一应用
        return pd.Series([float(weight_spec.user_weights)] * len(series),
                         index=series.index)

    if method == WEIGHT_METHOD_FREQUENCY:
        counts = series.value_counts(dropna=True)
        return series.map(lambda v: float(counts.get(v, 0.0)))

    if method == WEIGHT_METHOD_COLUMN:
        if df is None or not weight_spec.weight_column:
            raise WeightedStatConfigError(
                '加权方式为「数据列权重」必须提供底稿 df 与 weight_column'
            )
        w = df[weight_spec.weight_column]
        return _clean_series(w, drop_na=True).reset_index(drop=True)

    raise WeightedStatConfigError(f'未实现的加权方式: {method!r}')


def stat_weighted_mean(value: Any, weight_spec: WeightSpec,
                       df: Optional[pd.DataFrame] = None) -> float:
    """按 WeightSpec 计算加权平均（强制确认后调用）

    参数:
      value: 取值序列（Series / 一维可迭代）；
      weight_spec: 加权配置（WeightSpec），由 confirm_weighted_stat 生成；
      df: 当采用「数据列权重」时的数据底稿（必须与 value 行序一致）。

    返回:
      float: 加权均值。

    异常:
      WeightedStatConfigError: 加权配置缺失/非法，或所需权重未提供。

    频次加权计算公式（按去重值聚合，避免重复计权）：
      weighted_mean = Σ(freq(v) * v) / Σ(freq(v))
      示例：[1,1,1,2] -> (3*1 + 1*2) / (3+1) = 5/4 = 1.25
    """
    vals = _clean_series(value, drop_na=True)
    if len(vals) == 0:
        return 0.0
    if weight_spec is not None and weight_spec.method == WEIGHT_METHOD_FREQUENCY:
        counts = vals.value_counts(dropna=True)
        if len(counts) == 0 or counts.sum() == 0:
            return 0.0
        idx = pd.to_numeric(counts.index, errors='coerce')
        return float((idx * counts).sum() / counts.sum())
    weights = _resolve_weights(vals, weight_spec, df)
    return weighted_mean(vals, weights)


# ============================================================
# 加权确认机制（强制）
# ============================================================

WEIGHT_METHOD_OPTIONS = [
    {'key': '1', 'method': WEIGHT_METHOD_UNIFORM, 'source': WEIGHT_SOURCE_AUTO,
     'description': '均匀加权（等价于算术平均），无需额外权重'},
    {'key': '2', 'method': WEIGHT_METHOD_USER, 'source': WEIGHT_SOURCE_USER,
     'description': '用户逐一指定每个取值的权重，需提供 user_weights'},
    {'key': '3', 'method': WEIGHT_METHOD_COLUMN, 'source': WEIGHT_SOURCE_DATA,
     'description': '引用数据底稿中的权重列（需提供 weight_column）'},
    {'key': '4', 'method': WEIGHT_METHOD_FREQUENCY, 'source': WEIGHT_SOURCE_AUTO,
     'description': '以各取值在底稿中的出现频次作为权重'},
]


def confirm_weighted_stat(default_method: str = WEIGHT_METHOD_UNIFORM,
                          non_interactive: bool = False,
                          logger=None) -> WeightSpec:
    """加权统计强制确认机制

    在 TRAE 环境中，主 Agent 必须将 4 种加权方式完整展示给用户，
    由用户通过 AskUserQuestion 明确选择「加权方式 / 权重来源 / 计算逻辑」后，
    才允许调用 stat_weighted_mean 执行加权统计。

    参数:
      default_method: 默认加权方式（WEIGHT_METHOD_*）；
      non_interactive: 非交互模式。为 True 且采用「用户权重」时应由调用方
                       预填 user_weights，否则默认分支仅返回均匀加权；
      logger: 日志记录器。

    返回:
      WeightSpec: 用户确认后的加权配置。

    异常:
      WeightedStatConfigError: 非交互模式下选择了「用户权重」却未提供权重，
                               强制要求用户确认。
    """
    if logger:
        logger.info('【加权统计确认】请用户明确指定加权方式：')
        for opt in WEIGHT_METHOD_OPTIONS:
            logger.info(f'  [{opt["key"]}] {opt["method"]}（来源={opt["source"]}）'
                        f'：{opt["description"]}')

    try:
        choice = input('  请输入加权方式编号（1/2/3/4）：').strip() or '1'
    except (EOFError, KeyboardInterrupt):
        choice = '1'
        if not non_interactive and default_method != WEIGHT_METHOD_UNIFORM:
            non_interactive = True

    mapped = {o['key']: o for o in WEIGHT_METHOD_OPTIONS}
    opt = mapped.get(choice, mapped['1'])
    method = opt['method']
    source = opt['source']

    spec = WeightSpec(method=method, source=source, logic_desc=opt['description'])

    if method == WEIGHT_METHOD_USER:
        # 用户权重必须显式提供
        weight_input = ''
        try:
            weight_input = input('  请输入权重（JSON 字典如 {"一级":2} 或标量 2）：').strip()
        except (EOFError, KeyboardInterrupt):
            weight_input = ''
        if weight_input:
            import json
            try:
                parsed = json.loads(weight_input)
                spec.user_weights = parsed
                spec.logic_desc += f'；用户权重: {parsed}'
            except (ValueError, TypeError):
                if logger:
                    logger.warn(f'用户权重解析失败，保持为空: {weight_input}')
        if spec.user_weights is None and non_interactive:
            raise WeightedStatConfigError(
                '用户权重缺失：非交互模式下采用「用户权重」必须提供 user_weights，'
                '请通过 AskUserQuestion 明确每个取值的权重后再执行'
            )

    elif method == WEIGHT_METHOD_COLUMN:
        try:
            col = input('  请输入权重列名：').strip()
        except (EOFError, KeyboardInterrupt):
            col = ''
        spec.weight_column = col
        spec.logic_desc += f'；权重列: {col}'

    if logger:
        logger.info(f'加权统计确认完成: method={spec.method}, source={spec.source}, '
                    f'logic=【{spec.logic_desc}】')
    return spec


# ============================================================
# 分布统计表构建（需求：汇总行 + 口径描述 + 币种不合并不强制顺序）
# ============================================================

# 汇总行标识（与 stat_table_format.SUMMARY_LABEL 保持一致，此处独立定义以保持 stat_engine 纯算法层）
SUMMARY_LABEL = '合计'


def stat_distribution_table(df: pd.DataFrame, dim_col: str, value_col: str,
                            canonical_fn: Optional[Any] = None,
                            dim_label: Optional[str] = None,
                            proportion_label: Optional[str] = None) -> pd.DataFrame:
    """构建单维度分布统计表（含汇总行，不排序，不合并分类值）

    参数:
      df: 数据底稿 DataFrame；
      dim_col: 分类列名；
      value_col: 度量列名（如 '存续规模（万元）'）；
      canonical_fn: 分类值归一化函数（如持有期限按天分桶；币种保留各币种不合并），
                    None 则直接使用 dim_col 原值；
      dim_label: 分类列显示名（表首列列名，需求 5：左上角单元格标注分类列名），None 取 dim_col；
      proportion_label: 占比列名（如 '规模占比(%)'），None 则不计算占比列。

    返回:
      DataFrame：列 = [dim_label, '数量', value_col, (proportion_label)]，
                 末行为汇总行（首列 = SUMMARY_LABEL '合计'，数量为总数、度量为合计、占比为 100）。
    """
    label = dim_label or dim_col
    vals = df[dim_col].map(canonical_fn) if canonical_fn else df[dim_col]
    tmp = pd.DataFrame({'__cat__': vals, '_n': 1, '_v': df[value_col]})
    grp = tmp.groupby('__cat__', dropna=False).agg(
        _n=('_n', 'count'),
        _v=('_v', lambda s: s.sum()),
    ).reset_index()
    grp.rename(columns={'__cat__': label}, inplace=True)
    grp['数量'] = grp['_n'].astype(int)
    grp[value_col] = grp['_v'].round(2)
    cols = [label, '数量', value_col]
    grp[label] = grp[label].fillna('（空值）')
    if proportion_label:
        total = grp[value_col].sum()
        grp[proportion_label] = (grp[value_col] / total * 100).round(2) if total else 0.0
        cols = [label, '数量', value_col, proportion_label]
    grp = grp[cols]
    # 汇总行（遵循整体逻辑：数量=总数、度量=合计、占比=100%）
    summary = {label: SUMMARY_LABEL, '数量': int(grp['数量'].sum()),
               value_col: float(grp[value_col].sum())}
    if proportion_label:
        summary[proportion_label] = 100.0
    grp = pd.concat([grp, pd.DataFrame([summary])], ignore_index=True)
    grp['数量'] = grp['数量'].astype(int)
    return grp.reset_index(drop=True)


def stat_frequency_table(df: pd.DataFrame, dim_col: str, value_col: Optional[str] = None,
                         canonical_fn: Optional[Any] = None,
                         dim_label: Optional[str] = None,
                         proportion_label: Optional[str] = None) -> pd.DataFrame:
    """分布统计便捷入口：仅计数（不带度量列）时，value_col 传 None 或与 dim_col 相同。

    参数与 stat_distribution_table 一致；value_col 为 None 时仅输出数量与占比（按数量占比）。
    """
    if value_col is None:
        value_col = dim_col
    out = stat_distribution_table(df, dim_col, value_col, canonical_fn=canonical_fn,
                                  dim_label=dim_label, proportion_label=proportion_label)
    return out


def build_caliber_remark(dim_label: str, metric_columns: list,
                         method: str, extra: Optional[str] = None) -> str:
    """构建标准化的统计口径描述区块（需求 6，多行，供 StatTable.remark 使用）

    参数:
      dim_label: 分类指标列名（如 '募集币种'）；
      metric_columns: 统计结果列名列表（如 ['数量', '规模之和（万元）', '规模占比(%)']）；
      method: 具体统计方法描述（如 '求和：规模之和 = Σ(存续规模（万元）)'）；
      extra: 附加说明（如 '币种按各币种独立展示，不合并为其他币种；仅人民币、美元顺序固定'）。

    返回:
      多行字符串（口径描述区块）。
    """
    lines = [
        f'【口径描述】{dim_label} 分布统计',
        f'- 分类指标列：{dim_label}',
        f'- 统计结果列：{"、".join(metric_columns)}',
        f'- 统计方法：{method}',
    ]
    if extra:
        lines.append(f'- 补充说明：{extra}')
    return '\n'.join(lines)


def build_distribution_method(method: str = '求和', value_col: Optional[str] = None) -> str:
    """生成统计方法描述字符串（需求 6：求和/算术平均/规模加权平均等）。"""
    if value_col:
        return f'{method}：{value_col} = Σ({value_col})'
    return method


# ============================================================
# 统计结果验证流程
# ============================================================

def verify_stat_result(name: str, computed: Any, reference: Any,
                       tol: float = 1e-9) -> dict:
    """统计结果验证

    将手工 / 自研计算值与权威参考值（如 pandas 内置方法、行业标准公式结果）比对，
    判定是否在容差范围内一致，返回结构化的验证结论。

    参数:
      name: 验证项名称（如 '风险等级一级产品数'）；
      computed: 待验证的计算结果；
      reference: 权威参考结果；
      tol: 容差（绝对误差阈值）。

    返回:
      dict: {name, computed, reference, diff, passed, message}。
    """
    diff = None
    passed = False
    message = ''
    if computed is None and reference is None:
        passed = True
        diff = 0.0
        message = '两者均为空，视为一致'
    elif computed is None or reference is None:
        diff = None
        message = '一侧为空，不一致'
    else:
        try:
            diff = abs(float(computed) - float(reference))
            passed = diff <= tol
            message = f'绝对误差 {diff:.2e} ≤ {tol:.2e}'
        except (TypeError, ValueError):
            # 非数值（文本/对象）采用字符串相等比较
            passed = str(computed) == str(reference)
            message = '非数值比较（字符串/对象相等）'

    return {
        'name': name,
        'computed': computed,
        'reference': reference,
        'diff': diff,
        'passed': bool(passed),
        'message': message,
    }


def verify_stat_series(value: Any, drop_na: bool = True, tol: float = 1e-9) -> dict:
    """批量验证基础统计指标与 pandas 参考值是否一致

    返回:
      dict: 每个指标的 verify_stat_result 结论，汇总为 {passed_all, results}。
    """
    s = _clean_series(value, drop_na)
    checks = {
        'sum': (stat_sum(s, drop_na), float(s.sum()) if len(s) else 0.0),
        'mean': (stat_mean(s, drop_na), float(s.mean()) if len(s) else None),
        'median': (stat_median(s, drop_na), float(s.median()) if len(s) else None),
        'min': (stat_min(s, drop_na), float(s.min()) if len(s) else None),
        'max': (stat_max(s, drop_na), float(s.max()) if len(s) else None),
        'std': (stat_std(s, drop_na), float(s.std(ddof=1)) if len(s) > 1 else None),
        'variance': (stat_variance(s, drop_na),
                     float(s.var(ddof=1)) if len(s) > 1 else None),
    }
    results = {
        k: verify_stat_result(f'stat_{k}', c, r, tol=tol)
        for k, (c, r) in checks.items()
    }
    passed_all = all(r['passed'] for r in results.values())
    return {'passed_all': passed_all, 'results': results}
