#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
value_range_rules - 值域类规则

版本: v1.0
创建日期: 2026-07-18

规则清单：
  R002 评分字段值域检查（规范22）
  R011 收益率合理范围检查（规范27）

依据：第四部分_已有数据验证与数据检查分析 v2.0 §5.2
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.0.0'


# ============================================================
# R002 评分字段值域检查
# ============================================================

# 评分字段模式：以"评分"结尾或包含"评分"
SCORE_FIELD_KEYWORDS = ['评分', 'Score', 'score']


def _is_score_field(col: str) -> bool:
    """判断是否为评分类字段"""
    return any(kw in str(col) for kw in SCORE_FIELD_KEYWORDS)


@register_check_rule(
    rule_id='R002',
    name='评分字段值域检查',
    description='评分应在 0-100 范围（规范22）',
    severity='medium',
    category='value_range',
)
def check_score_field_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查评分类字段值域

    判定规则：
      - 评分字段值应在 0-100 范围
      - 标记越界值
    """
    result = CheckResult(
        rule_id='R002',
        rule_name='评分字段值域检查',
        severity='medium',
        category='value_range',
    )

    score_fields = [c for c in df.columns if _is_score_field(c)]
    anomalies: List[AnomalyRecord] = []
    stats = {}

    for field in score_fields:
        non_null = df[field].dropna()
        if len(non_null) == 0:
            continue
        numeric_vals = pd.to_numeric(non_null, errors='coerce').dropna()
        if len(numeric_vals) == 0:
            continue
        out_of_range = numeric_vals[
            (numeric_vals < 0) | (numeric_vals > 100)
        ]
        stats[field] = {
            'total': len(numeric_vals),
            'out_of_range': len(out_of_range),
            'min': float(numeric_vals.min()),
            'max': float(numeric_vals.max()),
        }
        for idx in out_of_range.index:
            row = df.loc[idx]
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(row.get('登记编码', '')),
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field=field,
                original_value=row[field],
                expected_value='0-100',
                anomaly_reason=f'评分值 {row[field]} 超出 0-100 范围',
                rule_id='R002',
                severity='medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'score_fields': score_fields,
        'field_stats': stats,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R011 收益率合理范围检查
# ============================================================

# 异常占位值（非业务数据）
# 修复：只保留负向占位符（-1/-999 等），正向 999/9999 等可能是合法评分（如百分制）
PLACEHOLDER_VALUES = {-1, -999, -9999, -99999}

# 收益率字段关键字
YIELD_FIELD_KEYWORDS = ['收益率', '年化', 'Return', 'return', '回撤', 'Drawdown']
# 排除：日期型字段（即使包含"率"字也不当作收益率）
DATE_FIELD_SUFFIX = ('统计日期', '日期')
# 排除：胜率主题的统计列（胜率/填充率值域 0-100，计数列为非负整数，均非收益率）
WIN_RATE_STAT_SUFFIXES = (
    '胜率（%）', '填充率（%）',
    '达标观测数', '有效观测数', '有值观测数', '应有观测数', '基准缺失观测数',
)


def _is_yield_field(col: str) -> bool:
    """判断是否为收益率类字段

    修复：排除明显的日期字段（即使包含"率"字，如"收益率统计日期"也不当作收益率）
    修复（2026-11-11）：排除胜率主题统计列（如「近1月每日年化大于零胜率（%）」含"年化"，
    但其值域为 0-100 的百分比/计数，不适用收益率 [-1, 10] 区间，由 R110 专项校验）
    """
    col_str = str(col)
    # 如果字段以"统计日期"或"日期"结尾，则是日期字段，不是收益率字段
    if col_str.endswith(DATE_FIELD_SUFFIX):
        return False
    # 胜率主题统计列不按收益率校验
    if col_str.endswith(WIN_RATE_STAT_SUFFIXES):
        return False
    return any(kw in col_str for kw in YIELD_FIELD_KEYWORDS)


@register_check_rule(
    rule_id='R011',
    name='收益率合理范围检查',
    description='收益率应在合理区间，标记异常占位值（规范27）',
    severity='minor',
    category='value_range',
)
def check_yield_field_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查收益率字段是否包含异常占位值

    判定规则：
      - 收益率字段不应出现 -1/-999/-9999 等占位符
      - 收益率合理范围：-1.0 ~ 10.0（归一化后）
    """
    result = CheckResult(
        rule_id='R011',
        rule_name='收益率合理范围检查',
        severity='minor',
        category='value_range',
    )

    yield_fields = [c for c in df.columns if _is_yield_field(c)]
    anomalies: List[AnomalyRecord] = []
    stats = {}

    for field in yield_fields:
        non_null = df[field].dropna()
        if len(non_null) == 0:
            continue
        numeric_vals = pd.to_numeric(non_null, errors='coerce').dropna()
        if len(numeric_vals) == 0:
            continue

        # 检查占位值
        placeholder_mask = numeric_vals.isin(PLACEHOLDER_VALUES)
        placeholders = numeric_vals[placeholder_mask]

        # 检查极端值（超出 -1.0 ~ 10.0）
        extreme_mask = (numeric_vals < -1.0) | (numeric_vals > 10.0)
        extremes = numeric_vals[extreme_mask & ~placeholder_mask]

        stats[field] = {
            'total': len(numeric_vals),
            'placeholder_count': len(placeholders),
            'extreme_count': len(extremes),
            'min': float(numeric_vals.min()),
            'max': float(numeric_vals.max()),
        }

        for idx in placeholders.index:
            row = df.loc[idx]
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(row.get('登记编码', '')),
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field=field,
                original_value=row[field],
                expected_value='合法收益率值',
                anomaly_reason=f'异常占位值（{row[field]}）',
                rule_id='R011',
                severity='minor',
            ))

        for idx in extremes.index:
            row = df.loc[idx]
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(row.get('登记编码', '')),
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field=field,
                original_value=row[field],
                expected_value='[-1.0, 10.0]',
                anomaly_reason=f'极端值（{row[field]}）超出合理范围',
                rule_id='R011',
                severity='minor',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'yield_fields': yield_fields,
        'field_stats': stats,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result
