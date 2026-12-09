#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
win_rate_rules - 「胜率计算」主题专项检查规则

版本: v2.0.0
创建日期: 2026-11-09
最后更新: 2026-11-10（适配多口径/多对象/多周期列名，新增 R112/R113/R114）

规则集：
  R110 胜率值域与分母完备性检查
       每个「...胜率（%）」列取值必须在 0-100；
       有效观测数为 0/空时胜率必须为空，不得写 0。
  R111 胜率分子分母一致性检查
       达标观测数 ≤ 有效观测数；胜率 = 达标观测数 ÷ 有效观测数 × 100（容差 0.01）。
  R112 胜率观测完备性（填充率）检查
       应有观测数 = 区间内该指标表记录行数；填充率 = 有效观测数 ÷ 应有观测数；
       填充率 < 95% 或缺口 > 7 天时提示（轻度，不阻断导出）。
  R113 同口径跨对象一致性检查
       同一产品、同一周期、同一口径下，与基准下限比较的胜率 ≥ 与基准上限比较的胜率。
  R114 胜率列结构完整性检查
       每个「...胜率（%）」列必须有配套的达标观测数 / 有效观测数 / 应有观测数 /
       填充率（%）/ 基准缺失观测数，确保口径可复核留痕。

兜底（v2.0.1，2026-11-11）：
  当 context.product_scope['export_source'] == 'win_rate'（胜率主题导出）却读不到任何
  「...胜率（%）」列时，R110–R114 一律判「未通过」并给出结构异常记录，
  防止多 Sheet 表头错位等交付缺陷被静默当成「无胜率列 → 通过」。
  非胜率主题导出无胜率列时仍标记 is_skipped（不适用），不影响其他主题。
"""

import re
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import AnomalyRecord, CheckResult
from .shelf_and_distributor_rules import _make_anomaly

__version__ = '2.0.1'

_WIN_RATE_COL = re.compile(r'^(.+)胜率（%）$')
_LOWER_SUFFIX = '基准下限胜率（%）'
_UPPER_SUFFIX = '基准上限胜率（%）'
_COMPANION_SUFFIXES = ('达标观测数', '有效观测数', '有值观测数', '应有观测数', '填充率（%）', '基准缺失观测数')


def _win_rate_columns(df: pd.DataFrame) -> List[str]:
    return [c for c in df.columns if _WIN_RATE_COL.match(str(c))]


def _win_rate_topic_expected(context) -> bool:
    """判定当前导出是否为「胜率计算」主题（据此要求必须存在胜率列）。

    胜率主题导出会通过 check_requirement_spec.product_scope.export_source='win_rate'
    传入上下文；此时若读不到任何「...胜率（%）」列，说明交付物结构已损坏
    （例如多 Sheet 拆分后表头错位），必须判失败而不是静默通过。
    """
    scope = getattr(context, 'product_scope', None) if context is not None else None
    if isinstance(scope, dict):
        return str(scope.get('export_source') or '') == 'win_rate'
    if isinstance(context, dict):
        if str(context.get('export_source') or '') == 'win_rate':
            return True
        inner = context.get('product_scope')
        if isinstance(inner, dict):
            return str(inner.get('export_source') or '') == 'win_rate'
    return False


def _no_column_anomaly(df: pd.DataFrame, result: CheckResult, context) -> bool:
    """胜率主题但完全没有胜率列时：标记失败并给出结构异常记录。

    Returns:
        True 表示已判定为结构异常（调用方应直接返回 result）。
    """
    if not _win_rate_topic_expected(context):
        result.summary['message'] = '无胜率列，非胜率主题导出，跳过检查'
        result.is_skipped = True
        return True
    result.passed = False
    result.summary['message'] = '胜率主题导出未检出任何「...胜率（%）」列，交付结构异常（如多 Sheet 表头错位）'
    result.anomalies = [AnomalyRecord(
        anomaly_field='胜率（%）',
        expected_value='至少 1 个「...胜率（%）」列',
        anomaly_reason='胜率主题导出未检出胜率列，无法执行本规则；请检查交付 Sheet 表头结构',
        rule_id=result.rule_id,
        severity=result.severity,
    )]
    result.summary['anomaly_count'] = 1
    return True


def _to_number(value):
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        if isinstance(value, str) and value.strip() == '':
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


@register_check_rule(
    rule_id='R110',
    name='胜率值域与分母完备性',
    description='胜率主题：胜率必须在 0-100 之间；有效观测数为 0 时胜率必须为空（规范 胜率计算 §5）',
    severity='medium',
    category='value_range',
)
def check_win_rate_range(df: pd.DataFrame, context) -> CheckResult:
    """检查胜率值域与分母完备性。"""
    result = CheckResult(
        rule_id='R110', rule_name='胜率值域与分母完备性',
        severity='medium', category='value_range',
    )
    columns = _win_rate_columns(df)
    anomalies = []
    for col in columns:
        label = _WIN_RATE_COL.match(col).group(1)
        denom_col = f'{label}有效观测数'
        for idx, row in df.iterrows():
            value = _to_number(row.get(col))
            denom = _to_number(row.get(denom_col)) if denom_col in df.columns else None

            if value is not None and (value < 0 or value > 100):
                anomalies.append(_make_anomaly(
                    idx, col, row.get(col), '0 ≤ 胜率 ≤ 100',
                    f'{col} 越界：{value}', 'R110', 'medium', df=df,
                ))
            if denom is not None and denom <= 0 and value is not None:
                anomalies.append(_make_anomaly(
                    idx, col, row.get(col), '有效观测数为 0 时胜率留空',
                    f'{denom_col}=0 但 {col}={value}', 'R110', 'medium', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'win_rate_columns': len(columns),
        'anomaly_count': len(anomalies),
    }
    if not columns:
        _no_column_anomaly(df, result, context)
    return result


@register_check_rule(
    rule_id='R111',
    name='胜率分子分母一致性',
    description='胜率主题：达标观测数 ≤ 有效观测数，且胜率与两者比值一致（容差 0.01）',
    severity='medium',
    category='consistency',
)
def check_win_rate_consistency(df: pd.DataFrame, context) -> CheckResult:
    """检查胜率与达标数/有效观测数是否自洽。"""
    result = CheckResult(
        rule_id='R111', rule_name='胜率分子分母一致性',
        severity='medium', category='consistency',
    )
    columns = _win_rate_columns(df)
    anomalies = []
    for col in columns:
        label = _WIN_RATE_COL.match(col).group(1)
        numer_col = f'{label}达标观测数'
        denom_col = f'{label}有效观测数'
        if numer_col not in df.columns or denom_col not in df.columns:
            continue
        for idx, row in df.iterrows():
            numer = _to_number(row.get(numer_col))
            denom = _to_number(row.get(denom_col))
            value = _to_number(row.get(col))
            if numer is None or denom is None:
                continue
            if numer < 0 or denom < 0 or numer > denom:
                anomalies.append(_make_anomaly(
                    idx, numer_col, row.get(numer_col), '0 ≤ 达标观测数 ≤ 有效观测数',
                    f'{numer_col}={numer}，{denom_col}={denom}',
                    'R111', 'medium', df=df,
                ))
                continue
            if denom == 0 or value is None:
                continue
            expected = round(numer / denom * 100, 4)
            if abs(expected - value) > 0.01:
                anomalies.append(_make_anomaly(
                    idx, col, row.get(col), f'{expected}（=达标数/有效数）',
                    f'{col}={value} 与 {numer}/{denom}={expected} 不一致',
                    'R111', 'medium', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'win_rate_columns': len(columns),
        'anomaly_count': len(anomalies),
    }
    if not columns:
        _no_column_anomaly(df, result, context)
    return result


@register_check_rule(
    rule_id='R112',
    name='胜率观测完备性（填充率）',
    description='胜率主题：填充率 = 有值观测数 ÷ 应有观测数；填充率 < 95% 或缺口 > 7 天时提示（轻度）',
    severity='minor',
    category='completeness',
)
def check_win_rate_fill_rate(df: pd.DataFrame, context) -> CheckResult:
    """检查区间内观测是否完整（以数据库实际记录行数为应有数）。"""
    result = CheckResult(
        rule_id='R112', rule_name='胜率观测完备性（填充率）',
        severity='minor', category='completeness',
    )
    columns = _win_rate_columns(df)
    anomalies = []
    for col in columns:
        label = _WIN_RATE_COL.match(col).group(1)
        expected_col = f'{label}应有观测数'
        filled_col = f'{label}有值观测数'
        if expected_col not in df.columns or filled_col not in df.columns:
            continue
        for idx, row in df.iterrows():
            expected = _to_number(row.get(expected_col))
            filled = _to_number(row.get(filled_col))
            if expected is None or filled is None or expected <= 0:
                continue
            gap = expected - filled
            fill = filled / expected * 100
            if fill < 95 or gap > 7:
                anomalies.append(_make_anomaly(
                    idx, expected_col, row.get(expected_col), '填充率 ≥ 95% 且缺口 ≤ 7',
                    f'{label} 应有={int(expected)}，有值={int(filled)}，缺口={int(gap)}，填充率={fill:.2f}%',
                    'R112', 'minor', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'win_rate_columns': len(columns),
        'anomaly_count': len(anomalies),
    }
    if not columns:
        _no_column_anomaly(df, result, context)
    return result


@register_check_rule(
    rule_id='R113',
    name='同口径跨对象一致性',
    description='胜率主题：同一产品/周期/口径下，与基准下限比较的胜率应 ≥ 与基准上限比较的胜率',
    severity='minor',
    category='consistency',
)
def check_win_rate_target_consistency(df: pd.DataFrame, context) -> CheckResult:
    """检查下限胜率不低于上限胜率。"""
    result = CheckResult(
        rule_id='R113', rule_name='同口径跨对象一致性',
        severity='minor', category='consistency',
    )
    anomalies = []
    for col in list(df.columns):
        name = str(col)
        if not name.endswith(_LOWER_SUFFIX):
            continue
        upper_col = name[:-len(_LOWER_SUFFIX)] + _UPPER_SUFFIX
        if upper_col not in df.columns:
            continue
        for idx, row in df.iterrows():
            lower = _to_number(row.get(name))
            upper = _to_number(row.get(upper_col))
            if lower is None or upper is None:
                continue
            if lower + 1e-9 < upper:
                anomalies.append(_make_anomaly(
                    idx, name, row.get(name), '下限胜率 ≥ 上限胜率',
                    f'{name}={lower} 低于 {upper_col}={upper}',
                    'R113', 'minor', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    if not _win_rate_columns(df):
        _no_column_anomaly(df, result, context)
    return result


@register_check_rule(
    rule_id='R114',
    name='胜率列结构完整性',
    description='胜率主题：每个胜率列必须有达标观测数/有效观测数/应有观测数/填充率/基准缺失观测数配套列',
    severity='minor',
    category='completeness',
)
def check_win_rate_column_structure(df: pd.DataFrame, context) -> CheckResult:
    """检查胜率列的配套列是否齐全，确保口径可复核。"""
    result = CheckResult(
        rule_id='R114', rule_name='胜率列结构完整性',
        severity='minor', category='completeness',
    )
    columns = _win_rate_columns(df)
    anomalies = []
    for col in columns:
        label = _WIN_RATE_COL.match(col).group(1)
        missing = [s for s in _COMPANION_SUFFIXES if f'{label}{s}' not in df.columns]
        if missing:
            anomalies.append(_make_anomaly(
                0, col, None, '五种配套列齐全',
                f'{col} 缺少配套列：{"、".join(missing)}',
                'R114', 'minor', df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'win_rate_columns': len(columns),
        'anomaly_count': len(anomalies),
    }
    if not columns:
        _no_column_anomaly(df, result, context)
    return result
