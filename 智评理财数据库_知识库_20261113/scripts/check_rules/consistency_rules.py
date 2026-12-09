#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
consistency_rules - 一致性类规则

版本: v1.0
创建日期: 2026-07-18

规则清单：
  R008 字段名中文化检查（规范21）
  R009 费率字段过滤检查（规范19）
  R010 ES单位归一化检查（规范16）

依据：第四部分_已有数据验证与数据检查分析 v2.0 §5.2
"""

import re
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.0.0'


# 规范19 费率相关字段黑名单（默认不导出）
# v2.1.26 修复：移除"费率日期"
#   原因：固定费率信息导出主题的"费率日期"是业务对外字段（不是底层数据库时间戳）
#   用户最新要求"不允许过滤费率日期，在导出的字段里需要有费率统计日期"
#   仅保留数值类的费率字段
FEE_RELATED_CN = {
    # MySQL 中文字段
    '销售费', '托管费', '固定管理费', '申购费', '赎回费',
    '其他费用', '费率总计', '销售服务费', '销售费(%)', '托管费(%)',
    '固定管理费(%)', '申购费(%)', '赎回费(%)', '其他费用(%)', '费率总计(%)',
    '业绩报酬', '浮动费率', '超额业绩报酬', '固定管理费率', '销售服务费率',
    '管理费率', '托管费率', '认购费率', '申购费率', '赎回费率',
    # ES 基础费率字段
    'subscriptionFee', 'purchaseFee', 'redemptionFee',
    'fixedManagementFee', 'custodyFee', 'salesFee',
    'subscriptionAndPurchaseAndRedemptionFee',
    'salesAndManagementAndCustodyFee',
    # ES 浮动费率规则字段
    'floatingFeeDate', 'feeDate', 'feeSource',
    'feeBasis1', 'feeBasis2', 'feeBasis3', 'feeBasis4',
    'feeBasis5', 'feeBasis6',
    'feeMethod1', 'feeMethod2', 'feeMethod3', 'feeMethod4',
    'feeMethod5', 'feeMethod6',
    'feeRate1', 'feeRate2', 'feeRate3', 'feeRate4', 'feeRate5', 'feeRate6',
    'feeRate1And2And3',
    'feeRateCap1', 'feeRateCap2', 'feeRateCap3', 'feeRateCap4',
}


# ============================================================
# R008 字段名中文化检查
# ============================================================

# 允许的非中文缩写
ALLOWED_ABBREVIATIONS = {'ID', 'ES', 'API', 'URL'}


@register_check_rule(
    rule_id='R008',
    name='字段名中文化检查',
    description='列名应全中文（ID等通用缩写除外）= 100%（规范21）',
    severity='critical',
    category='consistency',
)
def check_field_name_chinese(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查列名中文化率

    判定规则：
      - 所有列名应为中文（ID等通用缩写除外）
      - 标记连续5个以上英文字母的列名
    """
    result = CheckResult(
        rule_id='R008',
        rule_name='字段名中文化检查',
        severity='critical',
        category='consistency',
    )

    en_cols = []
    for col in df.columns:
        col_str = str(col)
        # 跳过包含中文的列名
        if re.search(r'[\u4e00-\u9fa5]', col_str):
            continue
        # 检查是否为允许的缩写
        if col_str in ALLOWED_ABBREVIATIONS:
            continue
        # 检查连续5个以上英文字母
        if re.search(r'[a-zA-Z]{5,}', col_str):
            en_cols.append(col)

    anomalies: List[AnomalyRecord] = []
    if en_cols:
        anomalies.append(AnomalyRecord(
            anomaly_field=';'.join(en_cols),
            original_value='英文列名',
            expected_value='中文列名',
            anomaly_reason=f'存在未中文化列名（共{len(en_cols)}个）：'
                          f'{"、".join(en_cols)}',
            rule_id='R008',
            severity='critical',
        ))

    total_cols = len(df.columns)
    cn_count = total_cols - len(en_cols)
    rate = cn_count / total_cols if total_cols > 0 else 0

    result.passed = len(en_cols) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_columns': total_cols,
        'chinese_columns': cn_count,
        'english_columns': len(en_cols),
        'chinese_rate': round(rate * 100, 2),
        'english_column_list': en_cols,
    }
    return result


# ============================================================
# R009 费率字段过滤检查
# ============================================================

@register_check_rule(
    rule_id='R009',
    name='费率字段过滤检查',
    description='不该导出的费率字段（FEE_RELATED_CN）不应出现（规范19）',
    severity='minor',
    category='consistency',
)
def check_fee_field_filtered(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查费率字段是否被正确过滤

    判定规则：
      - 若 export_spec.fee_included = False（默认）
      - 则 FEE_RELATED_CN 中的字段不应出现在导出数据中
    """
    result = CheckResult(
        rule_id='R009',
        rule_name='费率字段过滤检查',
        severity='minor',
        category='consistency',
    )

    fee_included = context.export_spec.get('fee_included', False)
    if fee_included:
        result.passed = True
        result.summary = {'message': '已启用费率字段导出，跳过检查'}
        return result

    existing_cols = set(df.columns)
    leaked_fee_fields = [c for c in FEE_RELATED_CN if c in existing_cols]

    anomalies: List[AnomalyRecord] = []
    if leaked_fee_fields:
        anomalies.append(AnomalyRecord(
            anomaly_field=';'.join(leaked_fee_fields),
            original_value='存在',
            expected_value='不存在（默认过滤）',
            anomaly_reason=f'费率字段未过滤（共{len(leaked_fee_fields)}个）：'
                          f'{"、".join(leaked_fee_fields)}',
            rule_id='R009',
            severity='minor',
        ))

    result.passed = len(leaked_fee_fields) == 0
    result.anomalies = anomalies
    result.summary = {
        'fee_included': fee_included,
        'leaked_count': len(leaked_fee_fields),
        'leaked_fields': leaked_fee_fields,
    }
    return result


# ============================================================
# R010 ES单位归一化检查
# ============================================================

# 需要归一化（除以100）的ES字段（中文名）
ES_NORMALIZED_FIELDS = {
    '年化收益率', '最大回撤', '波动率', '下行波动率',
    '销售费', '托管费', '固定管理费',
}

# 合理范围（归一化后小数值）
NORMALIZED_FIELD_RANGES = {
    '年化收益率': (-1.0, 10.0),    # -100% ~ 1000%
    '最大回撤': (-1.0, 0.0),       # -100% ~ 0
    '波动率': (0.0, 5.0),          # 0 ~ 500%
    '下行波动率': (0.0, 5.0),
}


@register_check_rule(
    rule_id='R010',
    name='ES单位归一化检查',
    description='ES来源字段应已除以100归一化（规范16）',
    severity='medium',
    category='consistency',
)
def check_es_unit_normalized(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查ES字段单位是否已归一化

    判定规则：
      - ES 业绩指标+费率字段单位是"已 ×100"的结果
      - 整合后应为小数（已除以100）
      - 若值绝对值明显大于合理范围（如收益率 > 10），可能未归一化
    """
    result = CheckResult(
        rule_id='R010',
        rule_name='ES单位归一化检查',
        severity='medium',
        category='consistency',
    )

    if not context.export_spec.get('es_included', True):
        result.passed = True
        result.summary = {'message': '未包含ES字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    stats = {}
    for field, (lo, hi) in NORMALIZED_FIELD_RANGES.items():
        if field not in df.columns:
            continue
        non_null = df[field].dropna()
        if len(non_null) == 0:
            continue
        # 转为数值
        numeric_vals = pd.to_numeric(non_null, errors='coerce').dropna()
        if len(numeric_vals) == 0:
            continue
        out_of_range = numeric_vals[
            (numeric_vals < lo) | (numeric_vals > hi)
        ]
        stats[field] = {
            'total': len(numeric_vals),
            'out_of_range': len(out_of_range),
            'range': f'[{lo}, {hi}]',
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
                expected_value=f'归一化后范围 [{lo}, {hi}]',
                anomaly_reason=f'值 {row[field]} 超出归一化后合理范围，'
                              f'可能未除以100归一化',
                rule_id='R010',
                severity='medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'es_included': context.export_spec.get('es_included', True),
        'field_stats': stats,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result
