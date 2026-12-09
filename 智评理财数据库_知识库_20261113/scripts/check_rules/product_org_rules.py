#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
product_org_rules - 「产品机构」主题专项检查规则

版本: v1.0.0
创建日期: 2026-11-02

规则集：
  R108 产品机构多机构合并字段对齐检查
       合并单元格模式下，同一机构组的「ID / 名称 / 销售代码 / 委托起止日期」
       必须保持相同分段数量，避免「ID 两个、名称一个」的错位。
  R109 产品机构机构ID与名称成对完整性检查
       「代销机构ID ↔ 代销机构」「托管机构ID ↔ 托管机构」必须成对出现；
       任一为空而另一个非空，判定为机构匹配缺失。
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import CheckResult, AnomalyRecord
from .shelf_and_distributor_rules import _make_anomaly

__version__ = '1.0.0'

_DISTRIBUTOR_FIELDS = ('代销机构ID', '代销机构', '销售代码', '委托起始日期', '委托结束日期')
_CUSTODIAN_FIELDS = ('托管机构ID', '托管机构')
_ORG_GROUPS = (
    ('代销机构', _DISTRIBUTOR_FIELDS),
    ('托管机构', _CUSTODIAN_FIELDS),
)


def _present_fields(df: pd.DataFrame, fields) -> List[str]:
    return [f for f in fields if f in df.columns]


def _segment_count(value) -> int:
    """返回「、」分段数量；空值返回 0。"""
    if value is None or pd.isna(value):
        return 0
    text = str(value)
    if text.strip() == '':
        return 0
    return len(text.split('、'))


def _segments(value) -> List[str]:
    if value is None or pd.isna(value):
        return []
    text = str(value)
    if text.strip() == '':
        return []
    return text.split('、')


@register_check_rule(
    rule_id='R108',
    name='产品机构多机构合并字段对齐',
    description='产品机构主题：合并单元格模式下，同一机构组的各列「、」分段数量必须一致',
    severity='medium',
    category='format',
    applicable_fields=['代销机构ID', '代销机构', '销售代码', '委托起始日期', '委托结束日期',
                       '托管机构ID', '托管机构'],
)
def check_product_org_merged_alignment(df: pd.DataFrame, context) -> CheckResult:
    """检查多机构合并后的字段对齐。"""
    result = CheckResult(
        rule_id='R108', rule_name='产品机构多机构合并字段对齐',
        severity='medium', category='format',
    )

    anomalies: List[AnomalyRecord] = []
    checked_pairs = 0
    for group_name, fields in _ORG_GROUPS:
        cols = _present_fields(df, fields)
        if len(cols) < 2:
            continue
        checked_pairs += 1
        for idx, row in df.iterrows():
            counts = [(c, _segment_count(row.get(c))) for c in cols]
            counts = [(c, n) for c, n in counts if n > 0]
            if len(counts) < 2:
                continue
            distinct = {n for _, n in counts}
            if len(distinct) > 1:
                detail = '；'.join(f'{c}={n}' for c, n in counts)
                anomalies.append(_make_anomaly(
                    idx, cols[0], row.get(cols[0]), '各列分段数量一致',
                    f'{group_name}合并字段分段数量不一致：{detail}',
                    'R108', 'medium', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'group_count': checked_pairs,
        'anomaly_count': len(anomalies),
    }
    if checked_pairs == 0:
        result.summary['message'] = '无代销/托管机构字段，跳过检查'
    return result


@register_check_rule(
    rule_id='R109',
    name='产品机构机构ID与名称成对完整性',
    description='产品机构主题：代销机构ID与代销机构、托管机构ID与托管机构必须成对出现',
    severity='minor',
    category='completeness',
    applicable_fields=['代销机构ID', '代销机构', '托管机构ID', '托管机构'],
)
def check_product_org_id_name_pair(df: pd.DataFrame, context) -> CheckResult:
    """检查机构ID与机构名称是否成对。"""
    result = CheckResult(
        rule_id='R109', rule_name='产品机构机构ID与名称成对完整性',
        severity='minor', category='completeness',
    )

    anomalies: List[AnomalyRecord] = []
    checked_pairs = 0
    for group_name, fields in _ORG_GROUPS:
        id_col, name_col = fields[0], fields[1]
        if id_col not in df.columns or name_col not in df.columns:
            continue
        checked_pairs += 1
        for idx, row in df.iterrows():
            ids = _segments(row.get(id_col))
            names = _segments(row.get(name_col))
            # 分段数量不一致已由 R108 记录，这里只检查成对性
            for i in range(min(len(ids), len(names))):
                has_id = bool(ids[i].strip())
                has_name = bool(names[i].strip())
                if has_id != has_name:
                    anomalies.append(_make_anomaly(
                        idx, name_col if has_id else id_col,
                        row.get(name_col if has_id else id_col),
                        '机构ID与机构名称同时非空',
                        f'{group_name}ID与名称未成对：ID={ids[i]!r}，名称={names[i]!r}',
                        'R109', 'minor', df=df,
                    ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'group_count': checked_pairs,
        'anomaly_count': len(anomalies),
    }
    if checked_pairs == 0:
        result.summary['message'] = '无代销/托管机构字段，跳过检查'
    return result
