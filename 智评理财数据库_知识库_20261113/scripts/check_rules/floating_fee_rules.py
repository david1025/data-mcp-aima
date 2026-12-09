#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
floating_fee_rules - 浮动费率主题专项检查规则

版本: v1.1
创建日期: 2026-09-23
最后更新: 2026-09-24

主题：浮动费率（浮动管理费率 / 超额业绩报酬），数据源
      lh_dc_wealth_floating_commision_charge。

规则集（R102-R106）：
  R102 浮动费率比例合理范围检查（比例（%）∈ [0, 100]）
  R103 浮动费率上限合理性检查（费率上限（%）≥ 0；与比例（%）无任何关系、不做大小比较）
  R104 浮动费用日期与产品到期日期一致性检查（浮动费用日期不得晚于产品实际结束日期）
  R105 浮动费率类型值域检查（费率类型 ∈ {说明书费率, 费率调整}）
  R106 浮动费率序号组内连续性检查（同一 登记编码+发行机构销售代码+浮动费率日期+浮动费率来源
       分组内，浮动费率序号须从 1 开始且连续；用户 2026-09-24 新增）

口径统一（与固定费率信息主题一致）：
  "费率调整（费率变更）"= 从对应日期之后**实际执行**的费率；
  "说明书费率" = 当前最新说明书展示的费率信息。
"""

import math
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import CheckResult, AnomalyRecord
from .shelf_and_distributor_rules import _make_anomaly

__version__ = '1.1'


# 浮动费率字段的列名候选（兼容是否含单位后缀）
_PROPORTION_COLS = ('比例（%）', '比例')
_RATE_MAX_COLS = ('费率上限（%）', '费率上限')
_FLOATING_DATE_COLS = ('浮动费率日期', '浮动费用日期')
_MATURITY_COLS = ('产品实际结束日期', 'actual_end_date')
_SOURCE_COLS = ('费率类型', '浮动费率来源')
_SERIAL_COLS = ('浮动费率序号', '序号')


def _first_existing(df, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None


@register_check_rule(
    rule_id='R102',
    name='浮动费率比例合理范围',
    description='浮动费率主题：比例（%）应在 [0, 100] 区间内',
    severity='medium',
    category='value_range',
    applicable_fields=['比例（%）'],
)
def check_floating_proportion_range(df: pd.DataFrame, context) -> CheckResult:
    """浮动费率比例合理范围检查（0-100）。"""
    result = CheckResult(
        rule_id='R102', rule_name='浮动费率比例合理范围',
        severity='medium', category='value_range',
    )
    col = _first_existing(df, _PROPORTION_COLS)
    if col is None:
        result.passed = True
        result.summary = {'message': '无比例字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, val in df[col].items():
        if pd.isna(val):
            continue
        try:
            num = float(val)
        except (ValueError, TypeError):
            continue
        if math.isnan(num):
            continue
        if num < 0 or num > 100:
            anomalies.append(_make_anomaly(
                idx, col, val, '0 <= 比例 <= 100',
                f'浮动费率比例超出合理范围: {val}（%）', 'R102', 'medium', df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'field_checked': col,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R103',
    name='浮动费率上限合理性',
    description='浮动费率主题：费率上限（%）应 ≥ 0（费率上限与比例（%）无任何关系，不做大小比较）',
    severity='medium',
    category='value_range',
    applicable_fields=['费率上限（%）'],
)
def check_floating_rate_max(df: pd.DataFrame, context) -> CheckResult:
    """浮动费率上限合理性检查（默认字段口径下若未导出费率上限则跳过）。

    口径说明（用户 2026-09-23 确认）：费率上限（%）与比例（%）**没有任何关系**，
    两者相互独立，不进行大小比较；本规则仅校验 费率上限（%）≥ 0。
    """
    result = CheckResult(
        rule_id='R103', rule_name='浮动费率上限合理性',
        severity='medium', category='value_range',
    )
    rate_col = _first_existing(df, _RATE_MAX_COLS)
    if rate_col is None:
        result.passed = True
        result.summary = {'message': '未导出费率上限字段（默认字段口径），跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, val in df[rate_col].items():
        if pd.isna(val):
            continue
        try:
            num = float(val)
        except (ValueError, TypeError):
            continue
        if math.isnan(num):
            continue
        if num < 0:
            anomalies.append(_make_anomaly(
                idx, rate_col, val, '费率上限 >= 0',
                f'浮动费率上限为负数: {val}（%）', 'R103', 'medium', df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'field_checked': rate_col,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R104',
    name='浮动费用日期与产品到期日期一致性',
    description='浮动费率主题：浮动费用日期不得晚于产品实际结束日期（到期后不应再有浮动费率记录）',
    severity='critical',
    category='consistency',
    applicable_fields=['浮动费用日期', '产品实际结束日期'],
)
def check_floating_date_vs_maturity(df: pd.DataFrame, context) -> CheckResult:
    """浮动费用日期与产品到期日期一致性检查。"""
    result = CheckResult(
        rule_id='R104', rule_name='浮动费用日期与产品到期日期一致性',
        severity='critical', category='consistency',
    )
    date_col = _first_existing(df, _FLOATING_DATE_COLS)
    mat_col = _first_existing(df, _MATURITY_COLS)
    if date_col is None or mat_col is None:
        result.passed = True
        result.summary = {'message': '无浮动费用日期/产品实际结束日期字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        fdate = pd.to_datetime(row.get(date_col), errors='coerce')
        mdate = pd.to_datetime(row.get(mat_col), errors='coerce')
        if pd.isna(fdate) or pd.isna(mdate):
            continue
        if fdate > mdate:
            anomalies.append(_make_anomaly(
                idx, date_col, row.get(date_col), '浮动费用日期 <= 产品实际结束日期',
                f'浮动费用日期 {fdate.date()} 晚于产品实际结束日期 {mdate.date()}',
                'R104', 'critical', df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'date_field': date_col,
        'maturity_field': mat_col,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R105',
    name='浮动费率类型值域',
    description='浮动费率主题：费率类型仅取「说明书费率」或「费率调整」',
    severity='minor',
    category='value_range',
    applicable_fields=['费率类型'],
)
def check_floating_source_type_value(df: pd.DataFrame, context) -> CheckResult:
    """浮动费率类型值域检查（说明书费率 / 费率调整）。"""
    result = CheckResult(
        rule_id='R105', rule_name='浮动费率类型值域',
        severity='minor', category='value_range',
    )
    col = _first_existing(df, _SOURCE_COLS)
    if col is None:
        result.passed = True
        result.summary = {'message': '无费率类型字段，跳过检查'}
        return result

    allowed = {'说明书费率', '费率调整', '产品说明书', '费率变更'}
    anomalies: List[AnomalyRecord] = []
    for idx, val in df[col].items():
        if pd.isna(val) or str(val).strip() == '':
            continue
        if str(val).strip() not in allowed:
            anomalies.append(_make_anomaly(
                idx, col, val, '说明书费率 / 费率调整',
                f'浮动费率类型取值异常: {val}', 'R105', 'minor', df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'field_checked': col,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R106',
    name='浮动费率序号组内连续性',
    description='浮动费率主题：同一（登记编码+发行机构销售代码+浮动费率日期+浮动费率来源）分组内，'
                '浮动费率序号须从 1 开始且连续（1,2,3…，无跳号、无重复）',
    severity='medium',
    category='completeness',
    applicable_fields=['浮动费率序号'],
)
def check_floating_serial_continuity(df: pd.DataFrame, context) -> CheckResult:
    """浮动费率序号组内连续性检查（用户 2026-09-24 确认）。

    口径：以（登记编码、发行机构销售代码、浮动费率日期、浮动费率来源）为分组键，
    组内「浮动费率序号」排序后应等于 [1, 2, 3, ..., N]（从 1 开始、连续、无重复）。
    序号为空的行（如无费率记录补行）不参与判定。
    """
    result = CheckResult(
        rule_id='R106', rule_name='浮动费率序号组内连续性',
        severity='medium', category='completeness',
    )
    serial_col = _first_existing(df, _SERIAL_COLS)
    if serial_col is None:
        result.passed = True
        result.summary = {'message': '无浮动费率序号字段，跳过检查'}
        return result

    key_candidates = [
        ('登记编码',),
        ('发行机构销售代码',),
        ('浮动费率日期', '浮动费用日期'),
        ('浮动费率来源', '费率类型'),
    ]
    key_cols = [_first_existing(df, c) for c in key_candidates]
    if any(k is None for k in key_cols):
        result.passed = True
        result.summary = {'message': '缺少分组键（登记编码/发行机构销售代码/浮动费率日期/浮动费率来源），跳过检查'}
        return result

    tmp = df.copy()
    tmp['__serial_num__'] = pd.to_numeric(tmp[serial_col], errors='coerce')
    anomalies: List[AnomalyRecord] = []
    group_count = 0
    for _key, g in tmp.groupby(key_cols, dropna=False):
        valid = g['__serial_num__'].dropna()
        if valid.empty:
            continue
        group_count += 1
        serials = sorted(valid.astype(int).tolist())
        expected = list(range(1, len(serials) + 1))
        if serials != expected:
            for idx in g.index:
                val = tmp.at[idx, '__serial_num__']
                if pd.isna(val):
                    continue
                anomalies.append(_make_anomaly(
                    idx, serial_col, df.at[idx, serial_col], '组内序号从 1 起连续（1,2,3…）',
                    f'组内浮动费率序号不满足从 1 开始且连续：实际 {serials}，期望 {expected}',
                    'R106', 'medium', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'field_checked': serial_col,
        'group_keys': key_cols,
        'group_count': group_count,
        'anomaly_count': len(anomalies),
    }
    return result
