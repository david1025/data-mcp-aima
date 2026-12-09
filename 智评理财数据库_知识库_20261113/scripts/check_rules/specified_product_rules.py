# -*- coding: utf-8 -*-
"""指定产品导出主题检查规则（R107）。

版本: v1.0
创建日期: 2026-09-24
最后更新: 2026-09-24

R107「指定产品匹配结果提醒」：统一提醒 ①匹配失败（未命中）②匹配重复（同产品键多行）
③匹配募集失败（实际募集情况说明=5）。属"提醒"而非"判错"，不阻断导出。

设计依据：2、业务数据导出/指定产品导出/指定产品导出底层逻辑.md §5/§6.2
"""
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import AnomalyRecord, CheckResult, CheckContext

__version__ = '1.0'


@register_check_rule(
    rule_id='R107',
    name='指定产品匹配结果提醒',
    description='统一提醒：①匹配失败（未命中）②匹配重复（同产品键多行）③匹配募集失败（实际募集情况说明=5）',
    severity='medium',
    category='data_conflict',
    applicable_fields=[],
)
def check_specified_product_reminder(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    result = CheckResult(
        rule_id='R107',
        rule_name='指定产品匹配结果提醒',
        severity='medium',
        category='data_conflict',
    )

    scope = getattr(context, 'product_scope', None) or {}
    rem = scope.get('specified_product_reminder')
    if not rem:
        result.passed = True
        result.summary = {'message': '非指定产品导出场景，不适用本检查', 'not_applicable': True}
        result.is_skipped = True
        return result

    anomalies: List[AnomalyRecord] = []

    for item in rem.get('unmatched', []):
        anomalies.append(AnomalyRecord(
            register_code=str(item.get('登记编码', '')),
            sales_code=str(item.get('销售机构销售代码') or item.get('发行机构销售代码') or ''),
            anomaly_field='产品匹配',
            original_value=(f"清单序号={item.get('清单序号', '')}; "
                            f"销售机构={item.get('销售机构', '')}; "
                            f"销售机构销售代码={item.get('销售机构销售代码', '')}"),
            expected_value='应能匹配到库内产品',
            anomaly_reason='匹配失败：清单产品未命中库内产品',
            rule_id='R107',
            severity='medium',
        ))

    for item in rem.get('ambiguous', []):
        anomalies.append(AnomalyRecord(
            register_code=str(item.get('登记编码', '')),
            sales_code=str(item.get('发行机构销售代码') or ''),
            anomaly_field='销售代码匹配',
            original_value=str(item.get('发行机构销售代码', '')),
            expected_value='唯一命中',
            anomaly_reason='匹配多义：同一销售代码命中多个产品，待确认',
            rule_id='R107',
            severity='medium',
        ))

    for key in rem.get('duplicates', []):
        anomalies.append(AnomalyRecord(
            anomaly_field='产品键',
            original_value=str(key),
            expected_value='唯一',
            anomaly_reason='匹配重复：多条输入映射到同一产品键',
            rule_id='R107',
            severity='medium',
        ))

    for item in rem.get('raising_failed', []):
        anomalies.append(AnomalyRecord(
            register_code=str(item.get('登记编码', '')),
            sales_code=str(item.get('发行机构销售代码', '')),
            anomaly_field='实际募集情况说明',
            original_value=str(item.get('实际募集情况说明', '')),
            expected_value='（用户清单指定，不剔除）',
            anomaly_reason='匹配募集失败：产品实际募集情况说明=募集失败',
            rule_id='R107',
            severity='medium',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'unmatched_count': len(rem.get('unmatched', [])),
        'ambiguous_count': len(rem.get('ambiguous', [])),
        'duplicate_count': len(rem.get('duplicates', [])),
        'raising_failed_count': len(rem.get('raising_failed', [])),
    }
    return result
