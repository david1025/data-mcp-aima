#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
yield_sufficiency_rule - 收益率计算充足率检查（v2.0，v2.6.0 恢复启用）

版本: v2.1.0
最后更新: 2026-10-09（版本元数据对齐）
创建日期: 2026-07-19（v1.1）
恢复启用: 2026-08-05（v2.6.0）

v2.0 修订（v2.6.0 恢复启用）：
  - 停用历史：v1.1 于 v2.3 停用（当时近7日年化为披露数据非计算值，不适用此检查）
  - 本次按用户最新口径恢复：**只有计算的指标参与，披露/展示的 7 日年化收益率指标不参与**
    （字段名含"披露"/"展示"/"兑付"关键词的年化收益率列一律排除）
  - 口径收敛为 7 类（用户明确逻辑）：
      近7日年化收益率：统计日期 - 产品成立日期 > 7 天
      近1月年化收益率：统计日期 - 产品成立日期 > 30 天
      近3月年化收益率：统计日期 - 产品成立日期 > 90 天
      本月以来年化收益率：统计日期 - 本月初 > 1 天
      本季以来年化收益率：统计日期 - 本季初 > 1 天
      今年以来年化收益率：统计日期 - 今年初 > 1 天
      成立以来年化收益率：统计日期 - 产品实际成立日期 > 2 天
  - 动态适配导出字段：仅检查数据中实际存在的收益率字段，未导出的字段不检查

规则逻辑：
  1) 私募产品自动豁免此项检查
  2) 公募产品按以下步骤统计（设公募产品总数为 A）：
     a. 按不同收益率类型统计满足硬性条件的产品数量 B
     b. 在满足条件 B 的产品中，统计有有效收益率结果（非空值）的产品数量 C
  3) 结果呈现要求：
     - 生成汇总表，展示各收益率指标的充足率 C/B 与缺失率 1-C/B
     - 对缺失率 > 0.5% 的指标进行醒目提示
     - 为高缺失率指标生成包含对应产品清单的附表（无高缺失率指标时可不提供）
"""

from datetime import datetime
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '2.1.0'


# ============================================================
# 7 个收益率口径配置（v2.1 按用户逻辑收敛，动态适配导出字段）
# ============================================================

# 每个口径的配置：
# - metric: 口径中文名（用于报告展示）
# - field_patterns: 字段名匹配模式（任一匹配即视为该口径字段）
# - date_field: 用于硬性条件判定的成立日期字段（None 时用 special 期间起始日）
# - min_days: 硬性条件最小天数
# - special: 特殊处理类型（this_month/this_quarter/this_year）
YIELD_SUFFICIENCY_RULES = [
    {
        'metric': '近7日年化收益率',
        'field_patterns': ['近7日年化收益率', '近七日年化收益率'],
        'date_field': '产品实际成立日期',
        'min_days': 7,
        'description': '近7日年化收益率（统计日期-成立日期>7天才应计算）',
    },
    {
        'metric': '近1月年化收益率',
        'field_patterns': ['近1月年化收益率', '近1个月年化收益率'],
        'date_field': '产品实际成立日期',
        'min_days': 30,
        'description': '近1月年化收益率（统计日期-成立日期>30天才应计算，月度滚动窗口）',
    },
    {
        'metric': '近3月年化收益率',
        'field_patterns': ['近3月年化收益率', '近3个月年化收益率'],
        'date_field': '产品实际成立日期',
        'min_days': 90,
        'description': '近3月年化收益率（统计日期-成立日期>90天才应计算，季度滚动窗口）',
    },
    {
        'metric': '本月以来年化收益率',
        'field_patterns': ['本月以来年化收益率'],
        'min_days': 1,
        'description': '本月以来年化收益率（统计日期-本月初>1天才应计算）',
        'special': 'this_month',
    },
    {
        'metric': '本季以来年化收益率',
        'field_patterns': ['本季以来年化收益率'],
        'min_days': 1,
        'description': '本季以来年化收益率（统计日期-本季初>1天才应计算）',
        'special': 'this_quarter',
    },
    {
        'metric': '今年以来年化收益率',
        'field_patterns': ['今年以来年化收益率', '本年以来年化收益率'],
        'min_days': 1,
        'description': '今年以来年化收益率（统计日期-今年初>1天才应计算）',
        'special': 'this_year',
    },
    {
        'metric': '成立以来年化收益率',
        'field_patterns': ['成立以来年化收益率', '成立年化收益率'],
        'date_field': '产品实际成立日期',
        'min_days': 2,
        'description': '成立以来年化收益率（统计日期-成立日期>2天才应计算）',
    },
]

# 募资方式字段 -> 公募/私募判定
PUBLIC_FUND_VALUES = {'公募', '公开募集'}
PRIVATE_FUND_VALUES = {'私募', '非公开募集'}

# 醒目提示阈值（缺失率 > 0.5%）
HIGH_MISSING_RATE_THRESHOLD = 0.005

# v2.0：仅计算口径收益率指标参与检查，披露/展示/兑付类收益率列一律排除
# 披露 7 日年化收益率（如"披露7日年化收益率（%）"）、展示收益率（货架）等不参与
CALC_EXCLUDE_KEYWORDS = ('披露', '展示', '兑付')

# 展示/披露收益率字段识别关键词（用于"仅含此类字段时跳过检查"判定）
DISPLAY_FIELD_KEYWORDS = ('展示收益率', '收益率取值', '收益率下限', '收益率上限', '披露', '兑付收益率')


def _to_date(val):
    """将值转为 datetime.date，无法转换返回 None"""
    if pd.isna(val):
        return None
    try:
        if isinstance(val, datetime):
            return val.date()
        return pd.to_datetime(val).date()
    except Exception:
        return None


def _compute_period_start(target_date, period='month'):
    """计算本月/本季/本年起始日期"""
    if period == 'month':
        return target_date.replace(day=1)
    if period == 'quarter':
        q_start_month = ((target_date.month - 1) // 3) * 3 + 1
        return target_date.replace(month=q_start_month, day=1)
    if period == 'year':
        return target_date.replace(month=1, day=1)
    return target_date


def _find_yield_field(df_columns, field_patterns):
    """在 DataFrame 列名中查找匹配的收益率字段

    动态适配：仅返回数据中实际存在的字段，未导出的字段返回 None
    """
    for col in df_columns:
        col_str = str(col)
        for pattern in field_patterns:
            if pattern in col_str:
                return col
    return None


@register_check_rule(
    rule_id='R018',
    name='收益率计算充足率检查',
    description='v2.6.0 公募产品收益率计算充足率（私募豁免，覆盖7个口径，仅计算口径指标参与，披露/展示 7 日年化收益率豁免；动态适配导出字段）',
    severity='medium',
    category='completeness',
    applicable_fields=[],  # 动态适配，不固定
)
def check_yield_sufficiency(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查收益率计算充足率（v2.0）

    规则：
      1. 私募产品豁免
      2. 仅计算口径收益率指标参与：字段名含"年化收益率"且不含"披露"/"展示"/"兑付"；
         若数据仅含披露/展示收益率字段而无计算口径字段，跳过检查
      3. 公募产品对 5 个收益率口径分别检查：
         a. 满足硬性条件 B（统计日期 - 期间起始日 > 最小天数差）
         b. 满足 B 的产品中，有效结果数 C
         c. 充足率 = C / B，缺失率 = 1 - C / B
      4. 缺失率 > 0.5% 触发醒目提示
      5. 为高缺失率指标生成包含对应产品清单的附表
      6. 仅检查数据中实际存在的收益率字段（动态适配导出范围）
    """
    result = CheckResult(
        rule_id='R018',
        rule_name='收益率计算充足率检查',
        severity='medium',
        category='completeness',
    )

    target_date_str = context.product_scope.get('target_date')
    if not target_date_str:
        result.passed = True
        result.summary = {
            'message': '未提供统计日期，跳过检查',
            'skip_reason': '未提供统计日期（检查上下文 product_scope.target_date 为空）',
        }
        return result

    target_date = _to_date(target_date_str)
    if target_date is None:
        result.passed = True
        result.summary = {
            'message': f'统计日期格式无效: {target_date_str}',
            'skip_reason': f'统计日期格式无效: {target_date_str}',
        }
        return result

    # 计算口径 vs 披露/展示口径分流（v2.0：仅计算口径参与）
    standard_yield_fields = []
    display_yield_fields = []
    for col in df.columns:
        col_str = str(col)
        if '年化收益率' in col_str and not any(k in col_str for k in CALC_EXCLUDE_KEYWORDS):
            standard_yield_fields.append(col)
        elif any(kw in col_str for kw in DISPLAY_FIELD_KEYWORDS):
            display_yield_fields.append(col)

    # 没有计算口径收益率字段，只有披露/展示字段 → 跳过检查（披露 7 日年化不参与）
    if not standard_yield_fields and display_yield_fields:
        result.passed = True
        result.anomalies = []
        result.summary = {
            'skip_reason': '数据仅含披露/展示收益率字段（披露 7 日年化不参与充足率检查），跳过',
            'display_yield_fields': display_yield_fields,
            'standard_yield_fields': standard_yield_fields,
        }
        return result

    # 成立日期字段（兼容"产品实际成立日期"/"产品成立日期"两种命名）
    start_date_col = None
    for cand in ['产品实际成立日期', '产品成立日期']:
        if cand in df.columns:
            start_date_col = cand
            break
    if start_date_col is None:
        result.passed = True
        result.summary = {
            'message': '成立日期字段不存在，跳过检查',
            'skip_reason': '数据中不存在成立日期字段（产品实际成立日期/产品成立日期）',
        }
        return result

    # 公募 / 私募分流
    public_df = df.copy()
    private_count = 0
    if '募集方式' in df.columns:
        public_mask = df['募集方式'].astype(str).isin(PUBLIC_FUND_VALUES)
        private_mask = df['募集方式'].astype(str).isin(PRIVATE_FUND_VALUES)
        private_count = int(private_mask.sum())
        public_df = df[public_mask].copy()

    if public_df.empty:
        result.passed = True
        result.summary = {
            'message': '无公募产品，全部豁免',
            'skip_reason': '数据中无公募产品，全部豁免',
            'public_count': 0,
            'private_count': private_count,
        }
        return result

    # 预计算成立日期与天数差
    public_df['_start_date'] = public_df[start_date_col].apply(_to_date)
    public_df['_days_since_start'] = public_df['_start_date'].apply(
        lambda d: (target_date - d).days if d else None
    )
    month_start = _compute_period_start(target_date, 'month')
    quarter_start = _compute_period_start(target_date, 'quarter')
    year_start = _compute_period_start(target_date, 'year')

    # 动态查找数据中存在的计算口径收益率字段
    df_columns = list(df.columns)
    matched_rules = []
    for rule in YIELD_SUFFICIENCY_RULES:
        field = _find_yield_field(df_columns, rule['field_patterns'])
        if field is not None:
            matched_rules.append({**rule, 'field': field})

    if not matched_rules:
        result.passed = True
        result.summary = {
            'message': '数据中未找到任何计算口径收益率字段，跳过检查',
            'skip_reason': '数据中未找到任何计算口径收益率字段（近7日/近1月/近3月/本月以来/本季以来/今年以来/成立以来年化收益率）',
            'public_count': len(public_df),
            'private_count': private_count,
            'metric_stats': [],
            'high_missing_indicators': [],
        }
        return result

    # 计算每个口径的充足率
    metric_stats = []
    anomalies: List[AnomalyRecord] = []
    high_missing_indicators = []  # 用于附表清单

    for rule in matched_rules:
        metric = rule['metric']
        field = rule['field']
        min_days = rule['min_days']
        special = rule.get('special')

        # 满足硬性条件 B 的产品数
        if special == 'this_month':
            period_start = month_start
            days_diff = (target_date - month_start).days
            b_mask = public_df['_days_since_start'].apply(
                lambda d: d is not None and days_diff > min_days
            )
        elif special == 'this_quarter':
            period_start = quarter_start
            days_diff = (target_date - quarter_start).days
            b_mask = public_df['_days_since_start'].apply(
                lambda d: d is not None and days_diff > min_days
            )
        elif special == 'this_year':
            period_start = year_start
            days_diff = (target_date - year_start).days
            b_mask = public_df['_days_since_start'].apply(
                lambda d: d is not None and days_diff > min_days
            )
        else:
            period_start = None
            b_mask = public_df['_days_since_start'].apply(
                lambda d: d is not None and d > min_days
            )

        b_count = int(b_mask.sum())
        if b_count == 0:
            metric_stats.append({
                'metric': metric,
                'field': field,
                'b_count': 0,
                'c_count': 0,
                'sufficiency_rate': 0,
                'missing_rate': 0,
                'high_missing': False,
                'note': f'无满足硬性条件（>{min_days}天）的产品',
            })
            continue

        # 规范（禁止空值填充）：字段全空时显式标记
        field_not_all_null = public_df[field].notna().any() if field in public_df.columns else False
        if not field_not_all_null:
            metric_stats.append({
                'metric': metric,
                'field': field,
                'b_count': b_count,
                'c_count': 0,
                'sufficiency_rate': 0,
                'missing_rate': 1.0,
                'high_missing': True,
                'note': f'字段 {field} 在数据中全为空',
            })
            high_missing_indicators.append({
                'metric': metric,
                'field': field,
                'missing_rate': 1.0,
            })
            continue

        # 有效结果：可转为数值且非 NaN
        valid_result = pd.to_numeric(public_df[field], errors='coerce').notna()
        c_mask = b_mask & valid_result
        c_count = int(c_mask.sum())
        sufficiency_rate = round(c_count / b_count * 100, 2) if b_count > 0 else 0
        missing_rate = round((b_count - c_count) / b_count, 4) if b_count > 0 else 0

        is_high_missing = missing_rate > HIGH_MISSING_RATE_THRESHOLD
        if is_high_missing:
            high_missing_indicators.append({
                'metric': metric,
                'field': field,
                'missing_rate': missing_rate,
            })

        metric_stats.append({
            'metric': metric,
            'field': field,
            'b_count': b_count,
            'c_count': c_count,
            'sufficiency_rate': sufficiency_rate,
            'missing_rate': missing_rate,
            'high_missing': is_high_missing,
        })

        # 为缺失记录生成异常（仅触发高缺失率指标）→ 对应产品清单附表
        if is_high_missing:
            missing_df = public_df[b_mask & ~valid_result]
            for idx, row in missing_df.iterrows():
                anomalies.append(_build_yield_anomaly(
                    row, metric, field, target_date, min_days, period_start,
                    b_count, c_count, missing_rate,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'target_date': target_date_str,
        'public_count': len(public_df),
        'private_count': private_count,
        'note': '私募产品自动豁免' if private_count > 0 else '',
        'metric_stats': metric_stats,
        'high_missing_indicators': high_missing_indicators,
        'high_missing_threshold': HIGH_MISSING_RATE_THRESHOLD,
        'high_missing_appendix_ready': len(high_missing_indicators) > 0,
        'checked_metrics_count': len(matched_rules),
        'total_metrics_count': len(YIELD_SUFFICIENCY_RULES),
    }
    return result


def _build_yield_anomaly(
    row, metric, field, target_date, min_days, period_start,
    b_count, c_count, missing_rate,
):
    """构建收益率缺失异常记录"""
    if period_start:
        reason = (f'{metric} 缺失：统计日期({target_date}) - '
                  f'期间起始({period_start}) = {(target_date - period_start).days}天 > {min_days}天 '
                  f'应计算该指标（缺失率 {missing_rate * 100:.2f}%，'
                  f'B={b_count}, C={c_count}）')
    else:
        start_date = row.get('产品实际成立日期')
        reason = (f'{metric} 缺失：产品成立日期({start_date}) 不满足 '
                  f'> {min_days}天 硬性条件后仍无有效结果 '
                  f'（缺失率 {missing_rate * 100:.2f}%，'
                  f'B={b_count}, C={c_count}）')
    return AnomalyRecord(
        product_id=str(row.get('产品ID', '')),
        sales_code=str(row.get('发行机构销售代码', '') or ''),
        sub_product_id=str(row.get('子产品ID', '')),
        register_code=str(row.get('登记编码', '')),
        issuer=str(row.get('发行机构', '')),
        product_name=str(row.get('母产品名称', '')),
        sub_product_name=str(row.get('子产品名称', '')),
        anomaly_field=field,
        original_value=row.get(field),
        expected_value=f'{metric} 非空（公募应计算）',
        anomaly_reason=reason,
        rule_id='R018',
        severity='medium',
    )
