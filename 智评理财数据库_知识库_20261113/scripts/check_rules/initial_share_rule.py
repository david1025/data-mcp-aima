#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
R079 母产品维度代表性子产品初始份额检查（规范 47 新增）

背景（底层逻辑依据）：
  《数据提取规范》规范 47：母产品维度的数据统一按
  `main_flag DESC（主份额优先）→ is_initial DESC（初始份额优先）` 排序后取首条，
  作为该母产品的代表性子产品。
  若按此口径选出的代表性子产品「是否初始份额」仍为「否」，
  说明该母产品下**不存在初始份额子产品**（或初始份额子产品未被正确标记），
  属**底层数据错误**，需纳入检查清单进行专门修复。

检查规则：
- 触发条件：母产品维度导出（context.product_scope['dimension'] == 'product'，
  或未提供维度但「登记编码」唯一，即每母产品一行），且导出结果含「是否初始份额」字段。
- 判定：任一行的「是否初始份额」为「否」→ 记为异常。
- 严重等级：critical（底层数据错误，需专门修复）。
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    CheckResult,
    AnomalyRecord,
    CheckContext,
)


# 视为"否/非初始份额"的取值（含布尔/数值/字符串形态）
_FALSE_VALUES = {'否', '0', 'false', 'False', 'no', 'No', 'N', 'n'}
# 视为"是/初始份额"的取值
_TRUE_VALUES = {'是', '1', 'true', 'True', 'yes', 'Yes', 'Y', 'y'}


def _is_no(value) -> bool:
    """判断「是否初始份额」取值是否为"否"（非初始份额）"""
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return value is False
    if isinstance(value, (int, float)):
        return int(value) == 0
    s = str(value).strip()
    if s in _FALSE_VALUES:
        return True
    if s in _TRUE_VALUES:
        return False
    return False


def _is_product_dimension(df: pd.DataFrame, context: CheckContext) -> bool:
    """判断当前导出是否为母产品维度（每母产品一行）"""
    scope = getattr(context, 'product_scope', None) or {}
    dimension = scope.get('dimension')
    if dimension:
        return str(dimension).lower() == 'product'
    # 未提供维度时，回退：登记编码唯一 => 母产品维度
    if '登记编码' not in df.columns or df.empty:
        return False
    return int(df['登记编码'].nunique(dropna=True)) == int(df.shape[0])


@register_check_rule(
    rule_id='R079',
    name='母产品维度代表性子产品初始份额检查',
    description=('母产品维度按 main_flag DESC, is_initial DESC 取首条后，'
                 '代表性子产品的「是否初始份额」不应为「否」（规范 47，底层数据错误）'),
    severity='critical',
    category='compliance',
    applicable_fields=['是否初始份额'],
)
def check_representative_initial_share(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """母产品维度代表性子产品初始份额检查（规范 47）

    判定规则：
      - 仅对母产品维度导出生效（子产品维度下 is_initial 可为「否」，属正常）；
      - 导出结果含「是否初始份额」字段时触发；
      - 任一行「是否初始份额」为「否」→ 记为异常（底层数据错误，需专门修复）。
    """
    result = CheckResult(
        rule_id='R079',
        rule_name='母产品维度代表性子产品初始份额检查',
        severity='critical',
        category='compliance',
    )

    if '是否初始份额' not in df.columns:
        result.passed = True
        result.summary = {'message': '导出结果不包含「是否初始份额」字段，跳过检查'}
        return result

    if not _is_product_dimension(df, context):
        result.passed = True
        result.summary = {'message': '非母产品维度导出（或登记编码非唯一），跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for _, row in df.iterrows():
        if not _is_no(row.get('是否初始份额')):
            continue
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '') or ''),
            sub_product_id=str(row.get('子产品ID', '') or ''),
            register_code=str(row.get('登记编码', '') or ''),
            sales_code=str(row.get('发行机构销售代码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            sub_product_name=str(row.get('子产品名称', '') or ''),
            anomaly_field='是否初始份额',
            original_value='否',
            expected_value='是',
            anomaly_reason=(
                '母产品维度按 main_flag DESC, is_initial DESC 取首条后，'
                '代表性子产品「是否初始份额」仍为「否」；'
                '说明该母产品不存在初始份额子产品，属底层数据错误，需专门修复（规范 47）'
            ),
            rule_id='R079',
            severity='critical',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total': int(df.shape[0]),
        'non_initial_count': len(anomalies),
    }
    return result
