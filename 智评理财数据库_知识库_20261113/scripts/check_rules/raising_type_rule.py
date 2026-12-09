#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
R026 募集方式空值检查（v4.13 新增）

检查规则：
- 触发条件：导出结果中包含"募集方式"字段
- 检查"募集方式"字段是否存在空值
- 任何空值都判定为重大错误（critical）
- 自动填充规则：
  - 登记编码为空 -> 不填充（保持空值）
  - 登记编码含字母A -> 填充"私募"
  - 登记编码不含字母A -> 填充"公募"
- 应用范围：所有系统检查流程和运行环节
"""

import pandas as pd
from typing import List
from . import register_check_rule
from .base_rule import (
    CheckResult,
    AnomalyRecord,
    CheckContext,
)


def auto_fill_raising_type(product_code, raising_type):
    """v4.13 募集方式自动填充函数

    规则：
    - 登记编码为空值 -> 不填充（返回原值）
    - 登记编码含字母A -> "私募"
    - 登记编码不含字母A -> "公募"

    Args:
        product_code: 登记编码
        raising_type: 原募集方式值

    Returns:
        str: 填充后的募集方式
    """
    if product_code is None:
        return raising_type
    try:
        if pd.isna(product_code):
            return raising_type
    except (TypeError, ValueError):
        pass
    code_str = str(product_code).strip()
    if not code_str:
        return raising_type
    if 'A' in code_str.upper():
        return '私募'
    return '公募'


@register_check_rule(
    rule_id='R027',
    name='募集方式空值检查',
    description='募集方式不应为空（v4.13新增，重大错误）',
    severity='critical',
    category='completeness',
)
def check_raising_type_not_null(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """募集方式空值检查（v4.13 新增）

    判定规则：
      - 若导出结果中包含"募集方式"字段，则触发本规则
      - "募集方式"字段不应为空（空值/None/NaN）
      - 若为空，判定为重大错误（critical）
      - 自动填充机制：
        1. 登记编码为空 -> 不填充
        2. 登记编码含字母A -> 填充"私募"
        3. 登记编码不含字母A -> 填充"公募"
    """
    result = CheckResult(
        rule_id='R027',
        rule_name='募集方式空值检查',
        severity='critical',
        category='completeness',
    )

    if '募集方式' not in df.columns:
        result.passed = True
        result.summary = {'message': '导出结果不包含"募集方式"字段，跳过检查'}
        return result

    # v2.1.5 修复：货架数据场景下，游客模式空行豁免
    #   原因：游客模式下的记录没有登记编码（业务真实数据），R027无法填充
    export_source = context.product_scope.get('export_source', '') if context.product_scope else ''
    task_category = context.product_scope.get('task_category', '') if context.product_scope else ''
    is_shelf_data = (
        'shelf' in export_source.lower() or
        task_category == '货架数据'
    )
    if is_shelf_data and '一级货架' in df.columns:
        check_df = df[~df['一级货架'].str.contains('游客模式', na=False)].copy()
    else:
        check_df = df

    anomalies: List[AnomalyRecord] = []
    stats = {
        'total': len(check_df),
        'null_count': 0,
        'fillable_count': 0,
        'filled_count': 0,
        'unfillable_count': 0,
        'by_rule': {
            '含A填充私募': 0,
            '不含A填充公募': 0,
            '登记编码为空': 0,
        },
    }

    for idx, row in check_df.iterrows():
        rt = row.get('募集方式')
        pc = row.get('登记编码')
        is_null = pd.isna(rt) if not isinstance(rt, str) else rt.strip() == ''

        if is_null:
            stats['null_count'] += 1
            # 应用自动填充规则
            if pc is not None and not (isinstance(pc, float) and pd.isna(pc)) and str(pc).strip() != '':
                stats['fillable_count'] += 1
                code_str = str(pc).strip().upper()
                if 'A' in code_str:
                    stats['by_rule']['含A填充私募'] += 1
                    fill_value = '私募'
                else:
                    stats['by_rule']['不含A填充公募'] += 1
                    fill_value = '公募'
                stats['filled_count'] += 1
            else:
                stats['unfillable_count'] += 1
                stats['by_rule']['登记编码为空'] += 1
                fill_value = None

            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(pc) if pc and not (isinstance(pc, float) and pd.isna(pc)) else '',
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field='募集方式',
                original_value='空值',
                expected_value='私募/公募（按登记编码规则）',
                anomaly_reason=(
                    f'募集方式为空，登记编码={pc}，'
                    f'自动填充规则：{fill_value if fill_value else "无（登记编码为空）"}'
                ),
                rule_id='R027',
                severity='critical',
            ))

    result.passed = stats['null_count'] == 0
    result.anomalies = anomalies
    result.summary = stats
    return result