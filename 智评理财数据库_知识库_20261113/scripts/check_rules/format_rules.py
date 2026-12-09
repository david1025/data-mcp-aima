#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
format_rules - 格式类规则

版本: v1.0
创建日期: 2026-07-18

规则清单：
  R003 布尔值格式检查（规范7）
  R004 日期字段格式检查（规范34）

依据：第四部分_已有数据验证与数据检查分析 v2.0 §5.2
"""

import re
from datetime import datetime
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.0.0'


# ============================================================
# R003 布尔值格式检查
# ============================================================

# 布尔字段（以"是否"开头或包含"主标识"）
def _is_boolean_field(col: str) -> bool:
    """判断是否为布尔型字段（规范7）

    判定规则：
    - 字段名以"是否"开头：是否初始份额、是否多份额等
    - 字段名为"主标识"或"子产品主标识"
    - 字段名包含"识别标识"但不是"底层资产识别标识"（避免误判）
    """
    col_str = str(col)
    # 排除"底层资产识别标识"等 wd_id 类字段
    if '识别标识' in col_str and '底层' in col_str:
        return False
    return col_str.startswith('是否') or '主标识' in col_str


# 合法布尔值（规范7）
VALID_BOOLEAN_VALUES = {'是', '否'}


@register_check_rule(
    rule_id='R003',
    name='布尔值格式检查',
    description='布尔字段应为"是/否"格式（规范7）',
    severity='medium',
    category='format',
)
def check_boolean_format(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查布尔字段格式

    判定规则：
      - 布尔字段值应为"是"或"否"
      - 标记 0/1/true/false/True/False 等非法格式
    """
    result = CheckResult(
        rule_id='R003',
        rule_name='布尔值格式检查',
        severity='medium',
        category='format',
    )

    bool_fields = [c for c in df.columns if _is_boolean_field(c)]
    anomalies: List[AnomalyRecord] = []
    stats = {}

    for field in bool_fields:
        non_null = df[field].dropna()
        if len(non_null) == 0:
            continue
        invalid_mask = ~non_null.astype(str).isin(VALID_BOOLEAN_VALUES)
        invalid_vals = non_null[invalid_mask]
        stats[field] = {
            'total': len(non_null),
            'invalid': len(invalid_vals),
            'valid_rate': round((1 - len(invalid_vals) / len(non_null)) * 100, 2)
                          if len(non_null) > 0 else 0,
        }
        for idx in invalid_vals.index:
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
                expected_value='是/否',
                anomaly_reason=f'布尔字段值 {row[field]} 非合法格式（应为"是/否"）',
                rule_id='R003',
                severity='medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'bool_fields': bool_fields,
        'field_stats': stats,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R004 日期字段格式检查
# ============================================================

# 日期字段关键字（规范34：列名包含"日期"关键字）
DATE_FIELD_KEYWORDS = ['日期', 'date', 'Date', 'DATE']


def _is_date_field(col: str) -> bool:
    """判断是否为日期型字段"""
    return any(kw in str(col) for kw in DATE_FIELD_KEYWORDS)


def _is_valid_date_value(val) -> bool:
    """检查值是否为合法的日期格式

    合法情况：
      - datetime/date/pd.Timestamp 对象（Excel 日期类型，规范34）
      - "YYYY-MM-DD" 格式的字符串
      - "YYYY/MM/DD" 等可被 pandas 解析的字符串

    非法情况：
      - 非日期字符串（如"2026年5月22日"）
      - 纯数字（如20260522）
      - None/NaN/空字符串（由调用方过滤）
    """
    import datetime as dt

    # datetime/date/Timestamp 对象：合法（Excel 日期类型）
    if isinstance(val, (dt.datetime, dt.date, pd.Timestamp)):
        return True

    # 字符串：检查是否能解析为日期
    if isinstance(val, str):
        val_str = val.strip()
        # 严格 YYYY-MM-DD 格式
        if re.match(r'^\d{4}-\d{2}-\d{2}$', val_str):
            try:
                datetime.strptime(val_str, '%Y-%m-%d')
                return True
            except ValueError:
                return False
        # 尝试 pandas 解析其他常见日期格式（YYYY/MM/DD 等）
        try:
            parsed = pd.to_datetime(val_str, errors='coerce')
            return not pd.isna(parsed)
        except Exception:
            return False

    # 其他类型（纯数字等）：非法
    return False


@register_check_rule(
    rule_id='R004',
    name='日期字段格式检查',
    description='日期应为 YYYY-MM-DD 格式或日期类型（规范34）',
    severity='medium',
    category='format',
)
def check_date_format(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查日期字段格式

    判定规则：
      - 日期字段值应为以下任一合法形式：
        1. datetime/date/Timestamp 对象（Excel 日期类型，规范34）
        2. "YYYY-MM-DD" 格式字符串
        3. "YYYY/MM/DD" 等可解析的日期字符串
      - 标记无法解析为日期的非法值
    """
    result = CheckResult(
        rule_id='R004',
        rule_name='日期字段格式检查',
        severity='medium',
        category='format',
    )

    date_fields = [c for c in df.columns if _is_date_field(c)]
    anomalies: List[AnomalyRecord] = []
    stats = {}

    for field in date_fields:
        non_null = df[field].dropna()
        if len(non_null) == 0:
            continue

        invalid_count = 0
        for idx, val in non_null.items():
            # 跳过空字符串
            if pd.isna(val) or str(val).strip() == '':
                continue
            if not _is_valid_date_value(val):
                invalid_count += 1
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
                    original_value=val,
                    expected_value='YYYY-MM-DD 或日期类型',
                    anomaly_reason=f'日期值 {val} 无法解析为合法日期',
                    rule_id='R004',
                    severity='medium',
                ))

        stats[field] = {
            'total': len(non_null),
            'invalid': invalid_count,
            'valid_rate': round((1 - invalid_count / len(non_null)) * 100, 2)
                          if len(non_null) > 0 else 0,
        }

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'date_fields': date_fields,
        'field_stats': stats,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result
