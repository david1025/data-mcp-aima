#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
issue_date_rules - 发行日期合理性检查规则

版本: v1.0.0
创建日期: 2026-07-25

规则清单：
  R029 发行日期合理性检查（规范41，主题P：新发/发行产品）

依据规范：
  - 规范 41（主题 P：新发/发行产品）
  - 发行信息导出底层逻辑.md §6
"""

__version__ = '1.0.0'

from typing import List
import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)


# ============================================================
# R029 发行日期合理性检查
# ============================================================

@register_check_rule(
    rule_id='R029',
    name='发行日期合理性检查',
    description='校验募集开始日期<=募集结束日期、成立日期>=募集开始日期，以及时间点/区间发行模式下日期范围合理性',
    severity='critical',
    category='compliance',
    applicable_fields=['募集开始日期', '募集结束日期', '产品实际成立日期'],
)
def check_issue_date_reasonableness(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """发行日期合理性检查

    校验规则：
      1. 募集开始日期 <= 募集结束日期
      2. 产品实际成立日期 >= 募集开始日期（如成立日期存在）
      3. 时间点发行模式：target_date 应在 [募集开始日期, 募集结束日期] 区间内
      4. 区间发行模式：募集开始日期应在 [date_start, date_end] 区间内

    context.product_scope 中读取以下字段：
      - target_date: 时间点发行的目标日期（point模式）
      - issue_type: 发行类型（point/range/custom）
      - date_start / date_end: 区间发行的起止日期（range模式）
    """
    result = CheckResult(
        rule_id='R029',
        rule_name='发行日期合理性检查',
        severity='critical',
        category='compliance',
    )

    start_col = '募集开始日期'
    end_col = '募集结束日期'
    establish_col = '产品实际成立日期'

    required_cols = [c for c in [start_col, end_col] if c in df.columns]
    if not required_cols:
        result.passed = True
        result.summary = {'message': '募集日期字段不存在，跳过检查'}
        return result

    # 转换为日期类型
    df_check = df.copy()
    for col in [start_col, end_col, establish_col]:
        if col in df_check.columns:
            df_check[col] = pd.to_datetime(df_check[col], errors='coerce').dt.date

    # 从context读取发行类型和日期参数
    issue_type = context.product_scope.get('issue_type', '')
    target_date_str = context.product_scope.get('target_date', '')
    date_start_str = context.product_scope.get('date_start', '')
    date_end_str = context.product_scope.get('date_end', '')

    anomalies: List[AnomalyRecord] = []

    # 校验1：募集开始日期 <= 募集结束日期
    if start_col in df_check.columns and end_col in df_check.columns:
        mask = (
            (df_check[start_col].notna()) &
            (df_check[end_col].notna()) &
            (df_check[start_col] > df_check[end_col])
        )
        for idx in df_check[mask].index:
            row = df_check.loc[idx]
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(row.get('登记编码', '')),
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field=f'{start_col} / {end_col}',
                original_value=f"{row[start_col]} / {row[end_col]}",
                expected_value='募集开始日期 <= 募集结束日期',
                anomaly_reason=(
                    f'发行日期合理性异常：募集开始日期 {row[start_col]} '
                    f'晚于募集结束日期 {row[end_col]}'
                ),
                rule_id='R029',
                severity='critical',
            ))

    # 校验2：产品实际成立日期 >= 募集开始日期
    if establish_col in df_check.columns and start_col in df_check.columns:
        mask = (
            (df_check[establish_col].notna()) &
            (df_check[start_col].notna()) &
            (df_check[establish_col] < df_check[start_col])
        )
        for idx in df_check[mask].index:
            row = df_check.loc[idx]
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(row.get('登记编码', '')),
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field=f'{establish_col} / {start_col}',
                original_value=f"{row[establish_col]} / {row[start_col]}",
                expected_value='产品实际成立日期 >= 募集开始日期',
                anomaly_reason=(
                    f'发行日期合理性异常：产品实际成立日期 {row[establish_col]} '
                    f'早于募集开始日期 {row[start_col]}'
                ),
                rule_id='R029',
                severity='critical',
            ))

    # 校验3：时间点发行模式 - target_date 应在募集期内
    if issue_type == 'point' and target_date_str:
        try:
            target_date = pd.to_datetime(target_date_str).date()
            if start_col in df_check.columns and end_col in df_check.columns:
                mask = (
                    (df_check[start_col].notna()) &
                    (df_check[end_col].notna()) &
                    ~((df_check[start_col] <= target_date) & (df_check[end_col] >= target_date))
                )
                for idx in df_check[mask].index:
                    row = df_check.loc[idx]
                    anomalies.append(AnomalyRecord(
                        product_id=str(row.get('产品ID', '')),
                        sales_code=str(row.get('发行机构销售代码', '') or ''),
                        sub_product_id=str(row.get('子产品ID', '')),
                        register_code=str(row.get('登记编码', '')),
                        issuer=str(row.get('发行机构', '')),
                        product_name=str(row.get('母产品名称', '')),
                        sub_product_name=str(row.get('子产品名称', '')),
                        anomaly_field=f'{start_col} / {end_col}',
                        original_value=f"{row[start_col]} ~ {row[end_col]}",
                        expected_value=f'包含时间点 {target_date_str}',
                        anomaly_reason=(
                            f'发行日期合理性异常：时间点 {target_date_str} '
                            f'不在募集期 [{row[start_col]}, {row[end_col]}] 内'
                        ),
                        rule_id='R029',
                        severity='critical',
                    ))
        except (ValueError, TypeError):
            pass

    # 校验4：区间发行模式 - 募集开始日期应在 [A, B] 内
    if issue_type == 'range' and date_start_str and date_end_str:
        try:
            date_start = pd.to_datetime(date_start_str).date()
            date_end = pd.to_datetime(date_end_str).date()
            if start_col in df_check.columns:
                mask = (
                    (df_check[start_col].notna()) &
                    ~((df_check[start_col] >= date_start) & (df_check[start_col] <= date_end))
                )
                for idx in df_check[mask].index:
                    row = df_check.loc[idx]
                    anomalies.append(AnomalyRecord(
                        product_id=str(row.get('产品ID', '')),
                        sales_code=str(row.get('发行机构销售代码', '') or ''),
                        sub_product_id=str(row.get('子产品ID', '')),
                        register_code=str(row.get('登记编码', '')),
                        issuer=str(row.get('发行机构', '')),
                        product_name=str(row.get('母产品名称', '')),
                        sub_product_name=str(row.get('子产品名称', '')),
                        anomaly_field=start_col,
                        original_value=str(row[start_col]),
                        expected_value=f'在区间 [{date_start_str}, {date_end_str}] 内',
                        anomaly_reason=(
                            f'发行日期合理性异常：募集开始日期 {row[start_col]} '
                            f'不在区间 [{date_start_str}, {date_end_str}] 内'
                        ),
                        rule_id='R029',
                        severity='critical',
                    ))
        except (ValueError, TypeError):
            pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': len(df),
        'anomaly_count': len(anomalies),
        'issue_type': issue_type,
        'target_date': target_date_str,
        'date_range': f'{date_start_str}~{date_end_str}' if date_start_str else '',
        'checks_performed': {
            'start_le_end': start_col in df.columns and end_col in df.columns,
            'establish_ge_start': establish_col in df.columns and start_col in df.columns,
            'point_in_range': issue_type == 'point' and bool(target_date_str),
            'range_in_range': issue_type == 'range' and bool(date_start_str),
        },
    }
    return result
