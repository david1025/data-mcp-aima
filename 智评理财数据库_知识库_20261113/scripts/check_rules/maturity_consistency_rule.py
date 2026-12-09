#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
R025 兑付到期日与产品到期日一致性检查（v4.10 新增）

检查逻辑：
- 触发条件：导出结果中包含"兑付到期日"字段
- 验证规则：子产品的"产品实际结束日期"应 >= 兑付表记录的"兑付到期日"
- 若 actual_end_date < revenue_end_date，判定为异常

应用场景：
- 任务13（指定机构产品区间到期产品表现）
- 其他涉及兑付情况导出任务
"""

import datetime
import pandas as pd
from typing import List
from . import register_check_rule
from .base_rule import (
    CheckResult,
    AnomalyRecord,
    CheckContext,
)


@register_check_rule(
    rule_id='R028',
    name='兑付到期日与产品到期日一致性检查',
    description='产品实际到期日应 >= 兑付到期日（v4.10，原R025调整为R028避免与数据冲突规则冲突）',
    severity='medium',
    category='consistency',
)
def check_payment_maturity_consistency(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """兑付到期日与产品到期日一致性检查

    判定规则：
      - 若导出结果包含"兑付到期日"字段，则触发本规则
      - 子产品"产品实际结束日期"（actual_end_date）应 >= 兑付表"兑付到期日"（revenue_end_date）
      - 若 actual_end_date < revenue_end_date，判定为异常
    """
    result = CheckResult(
        rule_id='R028',
        rule_name='兑付到期日与产品到期日一致性检查',
        severity='medium',
        category='consistency',
    )

    # 字段名检查
    if '兑付到期日' not in df.columns:
        result.passed = True
        result.summary = {'message': '导出结果不包含"兑付到期日"字段，跳过检查'}
        return result
    if '产品实际结束日期' not in df.columns:
        result.passed = True
        result.summary = {'message': '导出结果不包含"产品实际结束日期"字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []

    # 准备数据
    df_check = df[['产品ID', '子产品ID', '登记编码', '发行机构',
                    '产品实际结束日期', '兑付到期日']].copy()

    # 日期转换（兼容 datetime/date/string/NaT/None）
    def _to_date(val):
        if val is None:
            return None
        # pandas NaT 处理
        if isinstance(val, (pd.NaT.__class__,)) or (hasattr(val, '__class__') and val.__class__.__name__ == 'NaTType'):
            return None
        if isinstance(val, float) and pd.isna(val):
            return None
        if isinstance(val, str) and val.strip() in ('', 'NaT', 'nan', 'None'):
            return None
        if isinstance(val, str):
            try:
                return pd.to_datetime(val).date()
            except Exception:
                return None
        if isinstance(val, pd.Timestamp):
            try:
                if pd.isna(val):
                    return None
            except (ValueError, TypeError):
                pass
            return val.date()
        if isinstance(val, datetime.datetime):
            return val.date()
        if isinstance(val, datetime.date):
            return val
        # 其他类型尝试 pandas 转换
        try:
            ts = pd.to_datetime(val)
            if pd.isna(ts):
                return None
            return ts.date()
        except Exception:
            return None

    df_check['_actual_end'] = df_check['产品实际结束日期'].apply(_to_date)
    df_check['_revenue_end'] = df_check['兑付到期日'].apply(_to_date)

    # 统计
    pass_count = 0
    skip_count = 0
    fail_count = 0
    fail_rows = []

    for idx, row in df_check.iterrows():
        actual_end = row['_actual_end']
        revenue_end = row['_revenue_end']

        # 任一为空 -> 跳过
        if actual_end is None or revenue_end is None:
            skip_count += 1
            continue

        # 正常情况：actual_end >= revenue_end -> 通过
        if actual_end >= revenue_end:
            pass_count += 1
        else:
            # 异常：actual_end < revenue_end
            fail_count += 1
            fail_rows.append((idx, row, actual_end, revenue_end))

    # 构建异常记录
    for idx, row, actual_end, revenue_end in fail_rows:
        diff_days = (revenue_end - actual_end).days
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            sales_code=str(row.get('发行机构销售代码', '') or ''),
            sub_product_id=str(row.get('子产品ID', '')),
            register_code=str(row.get('登记编码', '')),
            issuer=str(row.get('发行机构', '')),
            product_name=str(row.get('母产品名称', '')),
            sub_product_name=str(row.get('子产品名称', '')),
            anomaly_field='产品实际结束日期',
            original_value=str(actual_end),
            expected_value=f'>= {revenue_end}',
            anomaly_reason=(
                f'产品实际到期日({actual_end})早于兑付到期日({revenue_end})，'
                f'相差 {diff_days} 天'
            ),
            rule_id='R028',
            severity='medium',
        ))

    total = len(df)
    result.passed = fail_count == 0
    result.anomalies = anomalies
    result.summary = {
        'total': total,
        'pass_count': pass_count,
        'skip_count': skip_count,
        'fail_count': fail_count,
        'rule': '产品实际结束日期 >= 兑付到期日',
    }
    return result