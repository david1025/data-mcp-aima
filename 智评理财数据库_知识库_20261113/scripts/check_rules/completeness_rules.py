#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
completeness_rules - 完整性类规则

版本: v1.1
创建日期: 2026-07-18
最后更新: 2026-09-23（v1.1：新增 R101 最大回撤时间字段配对完整性检查）

规则清单：
  R006 默认字段完整性检查（规范12）
  R007 主键非空检查（规范12）
  R101 最大回撤时间字段配对完整性检查（存在最大回撤>0 ⇒ 开始/结束日期、持续时间非空）

依据：第四部分_已有数据验证与数据检查分析 v2.0 §5.2
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

# 关键改进：默认字段清单从 query_engine 导入（单一权威源）
# 避免重复定义导致的 drift 风险
# query_engine.DEFAULT_BASIC_FIELDS_ORDER 是规范 12 v3.1 的权威字段清单（19+1=20 个）
from query_engine import DEFAULT_BASIC_FIELDS_ORDER

__version__ = '1.1.0'


# ============================================================
# R006 默认字段完整性检查
# ============================================================

# v4.1 修订：按产品维度区分必填字段
# 母产品维度下，子产品特有字段（子产品ID/发行机构销售代码/子产品名称）不算缺失
# 注意：是否初始份额/子产品主标识/最短持有期限 字段虽然在子产品表中，但 DIMENSION_FIELD_RULES
# 规定母产品维度也保留，所以 R006 不应将它们列入"子产品特有字段"
# 注意：min_holding_period 字段定义在子产品表中，母产品表 lh_dc_wealth_product 没有此字段
SUB_PRODUCT_ONLY_FIELDS = {
    '子产品ID', '发行机构销售代码', '子产品名称',
}

# v2.1.15 修订：按「导出主题」区分默认字段集
#   DEFAULT_BASIC_FIELDS_ORDER 在 v2.1.13 新增了「募集开始日期/募集结束日期」，
#   这两个字段是**发行信息主题专属**必查字段（[发行信息导出底层逻辑 §3.1]）。
#   成立情况/到期表现/净值数据/基础信息 等其它主题**不需要**这两个字段，
#   R006 不应把它们列入「必填默认字段」清单，否则会导致非发行信息主题
#   必然报「默认字段缺失」异常（不合理）。
#
# 解决：按 context.export_source（导出主题）过滤必填字段集
#   - 发行信息主题：使用全量 DEFAULT_BASIC_FIELDS_ORDER（含募集日期）
#   - 其它主题：从默认字段集剔除「募集开始日期」「募集结束日期」
ISSUE_INFO_ONLY_FIELDS = {
    '募集开始日期', '募集结束日期',
}

# v4.2 修订：按「导出主题」调整母产品维度基础信息字段集
#   投资范围主题的产品基本信息为母产品维度 14 字段（[投资范围导出底层逻辑 §3.2]）：
#   产品ID/登记编码/母产品名称/发行机构类型/发行机构/募集方式/产品实际成立日期/
#   产品实际结束日期/实际募集情况说明/投资性质/投资性质二级/开放类型/募集币种/是否多份额。
#   风险等级/最短持有期限（天）/是否初始份额/子产品主标识 不在该主题导出范围内，
#   R006 不应将它们计入必填默认字段（否则母产品维度投资范围导出必然误报缺失）。
INVESTMENT_SCOPE_EXCLUDED_FIELDS = {
    '风险等级', '最短持有期限（天）', '是否初始份额', '子产品主标识',
}
_INVESTMENT_SCOPE_THEMES = ('investment_scope', '投资范围')

# v1.2 修复（非标资产复盘）：非标资产主题为母产品维度，基础信息仅含母产品字段集，
#   不含子产品特有字段与部分母产品不导出字段。与投资范围主题一致，复用排除清单。
#   防止母产品维度非标导出必然误报 R006 默认字段缺失。
_NON_STANDARD_THEMES = ('non_standard_asset', '非标资产')
NON_STANDARD_EXCLUDED_FIELDS = INVESTMENT_SCOPE_EXCLUDED_FIELDS | SUB_PRODUCT_ONLY_FIELDS

@register_check_rule(
    rule_id='R006',
    name='默认字段完整性检查',
    description='规范12的默认字段应全部存在（按产品维度+导出主题调整）',
    severity='critical',
    category='completeness',
    applicable_fields=DEFAULT_BASIC_FIELDS_ORDER,
)
def check_default_fields_completeness(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查规范12的默认字段是否全部存在

    判定规则（v4.1）：
      - 子产品维度：规范12 v3.9 的20个默认字段应全部存在
      - 母产品维度：去除子产品特有字段后的字段集应全部存在
      - 缺失字段记为 critical 异常
    """
    result = CheckResult(
        rule_id='R006',
        rule_name='默认字段完整性检查',
        severity='critical',
        category='completeness',
    )

    # 空 DataFrame 跳过检查（无数据行时不判定字段缺失）
    if df.empty:
        result.passed = True
        result.summary = {'message': '数据为空，跳过默认字段完整性检查', 'skip_reason': 'empty_dataframe'}
        return result

    # v4.1：根据产品维度调整必填字段清单
    product_dimension = context.product_scope.get('dimension', 'sub')

    # v2.1.15：根据导出主题剔除发行信息专属字段
    product_scope = context.product_scope or {}
    export_source = product_scope.get('export_source', '')
    is_issue_info_theme = export_source in (
        'issue_info', 'issue', '发行信息', '发行情况',
    )

    # 先按产品维度过滤
    if product_dimension == 'product':
        # 母产品维度：去除子产品特有字段
        required_fields = [f for f in DEFAULT_BASIC_FIELDS_ORDER if f not in SUB_PRODUCT_ONLY_FIELDS]
    elif product_dimension == 'both':
        # v2.1.17 修复：混合维度——"实际募集情况说明"被拆为
        #   "母产品实际募集情况说明"+"子产品实际募集情况说明"
        #   "实际募集规模（万元）"被拆为
        #   "母产品实际募集规模（万元）"+"子产品实际募集规模（万元）"
        # 从必填清单中移除被拆分的通用字段，改为检查拆分后的字段是否存在
        _split_fields = {'实际募集情况说明', '实际募集规模（万元）'}
        required_fields = [f for f in DEFAULT_BASIC_FIELDS_ORDER if f not in _split_fields]
        # 追加混合维度专属字段为必填
        required_fields.extend([
            '母产品实际募集情况说明',
            '子产品实际募集情况说明',
        ])
    else:
        # 子产品维度：全部默认字段（后接主题过滤）
        required_fields = list(DEFAULT_BASIC_FIELDS_ORDER)

    # 再按导出主题过滤（非发行信息主题剔除募集日期）
    if not is_issue_info_theme:
        required_fields = [f for f in required_fields if f not in ISSUE_INFO_ONLY_FIELDS]

    # v4.2：投资范围主题剔除其基础信息不含的字段
    if export_source in _INVESTMENT_SCOPE_THEMES:
        required_fields = [
            f for f in required_fields if f not in INVESTMENT_SCOPE_EXCLUDED_FIELDS
        ]

    # v1.2 修复（非标资产复盘）：非标资产主题（母产品维度）剔除其基础信息不含的字段，
    #   消除 R006 默认字段缺失误报。
    if export_source in _NON_STANDARD_THEMES:
        required_fields = [
            f for f in required_fields if f not in NON_STANDARD_EXCLUDED_FIELDS
        ]

    existing_cols = set(df.columns)
    missing_fields = [f for f in required_fields if f not in existing_cols]

    anomalies: List[AnomalyRecord] = []
    if missing_fields:
        # 缺失字段异常（无具体行，用占位行）
        anomalies.append(AnomalyRecord(
            product_id='',
            sub_product_id='',
            register_code='',
            issuer='',
            product_name='',
            sub_product_name='',
            anomaly_field=';'.join(missing_fields),
            original_value='缺失',
            expected_value='存在',
            anomaly_reason=f'默认字段缺失（共{len(missing_fields)}个）：'
                          f'{"、".join(missing_fields)}',
            rule_id='R006',
            severity='critical',
        ))

    result.passed = len(missing_fields) == 0
    result.anomalies = anomalies
    result.summary = {
        'default_fields_version': 'v3.9',
        'total_default_fields': len(DEFAULT_BASIC_FIELDS_ORDER),
        'filtered_required_fields': len(required_fields),
        'existing_count': len(required_fields) - len(missing_fields),
        'missing_count': len(missing_fields),
        'missing_fields': missing_fields,
        'export_source': export_source,
        'dimension': product_dimension,
    }
    return result


# ============================================================
# R007 主键非空检查
# ============================================================

@register_check_rule(
    rule_id='R007',
    name='主键非空检查',
    description='产品ID/子产品ID 非空率 = 100%（规范12）',
    severity='critical',
    category='completeness',
    applicable_fields=['产品ID', '子产品ID'],
)
def check_primary_key_not_null(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查主键字段非空率

    判定规则：
      - 产品ID 非空率 = 100%
      - 子产品ID 非空率 = 100%（子产品维度时）
    """
    result = CheckResult(
        rule_id='R007',
        rule_name='主键非空检查',
        severity='critical',
        category='completeness',
    )

    dimension = context.product_scope.get('dimension', 'sub')
    if dimension == 'sub':
        key_fields = ['产品ID', '子产品ID']
    else:
        key_fields = ['产品ID']

    # v2.1.5 修复：货架数据场景下，游客模式空行豁免
    #   原因：游客模式（'活钱管理（游客模式）' / '全部（游客模式）'）下的记录
    #         只有App产品ID，没有子产品ID/登记编码/母产品名称（业务真实数据）
    #   排除这些行后R007才适用于货架数据的主键检查
    export_source = context.product_scope.get('export_source', '') if context.product_scope else ''
    task_category = context.product_scope.get('task_category', '') if context.product_scope else ''
    is_shelf_data = (
        'shelf' in export_source.lower() or
        task_category == '货架数据'
    )
    if is_shelf_data and '一级货架' in df.columns:
        # 排除游客模式（这些是业务真实数据，主键为空是预期）
        check_df = df[~df['一级货架'].str.contains('游客模式', na=False)].copy()
        _excluded = len(df) - len(check_df)
    else:
        check_df = df
        _excluded = 0

    anomalies: List[AnomalyRecord] = []
    stats = {}
    for field in key_fields:
        if field not in check_df.columns:
            stats[field] = {'non_null': 0, 'total': 0, 'rate': 0,
                            'missing': '字段不存在'}
            continue
        non_null = check_df[field].apply(
            lambda x: pd.notna(x) and str(x).strip() != ''
        ).sum()
        total = len(check_df)
        rate = non_null / total if total > 0 else 0
        stats[field] = {'non_null': int(non_null), 'total': int(total),
                        'rate': round(rate * 100, 2)}

        if rate < 1.0:
            null_mask = check_df[field].isna() | (check_df[field].astype(str).str.strip() == '')
            null_df = check_df[null_mask]
            for idx, row in null_df.iterrows():
                anomalies.append(AnomalyRecord(
                    product_id=str(row.get('产品ID', '')),
                    sales_code=str(row.get('发行机构销售代码', '') or ''),
                    sub_product_id=str(row.get('子产品ID', '')),
                    register_code=str(row.get('登记编码', '')),
                    issuer=str(row.get('发行机构', '')),
                    product_name=str(row.get('母产品名称', '')),
                    sub_product_name=str(row.get('子产品名称', '')),
                    anomaly_field=field,
                    original_value='空',
                    expected_value='非空',
                    anomaly_reason=f'{field} 主键为空（非空率 {rate*100:.2f}%）',
                    rule_id='R007',
                    severity='critical',
                ))

    if _excluded > 0:
        stats['_excluded_visitor_rows'] = _excluded

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'key_fields': key_fields,
        'dimension': dimension,
        'field_stats': stats,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R101 最大回撤时间字段配对完整性检查（v1.1 新增，2026-09-23）
# ============================================================
# 口径（用户确认 2026-09-23）：
#   同一统计周期内「最大回撤值」存在且 > 0（即确有回撤）时，该周期的
#   「最大回撤开始日期」「最大回撤结束日期」「最大回撤持续时间（天）」
#   不应为空——回撤时间字段必须与最大回撤值配对完整。
#   注：修复日期/修复时间为空属正常（尚未修复），不在本规则检查范围内。
# 列名按窗口前缀自动配对：`{窗口}最大回撤（%）` ←→ `{窗口}最大回撤开始日期` 等。
# ============================================================

_DRAWDOWN_VALUE_SUFFIX = '最大回撤（%）'
_DRAWDOWN_REQUIRED_SUFFIXES = ('最大回撤开始日期', '最大回撤结束日期', '最大回撤持续时间（天）')


@register_check_rule(
    rule_id='R101',
    name='最大回撤时间字段配对完整性检查',
    description='存在最大回撤（>0）时，同统计周期应同时具备最大回撤开始日期/结束日期/持续时间（天）',
    severity='critical',
    category='completeness',
)
def check_max_drawdown_time_completeness(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """R101：最大回撤值与其发生/持续时间的配对完整性。"""
    result = CheckResult(
        rule_id='R101',
        rule_name='最大回撤时间字段配对完整性检查',
        severity='critical',
        category='completeness',
    )

    if df.empty:
        result.passed = True
        result.summary = {'message': '数据为空，跳过最大回撤时间字段配对检查', 'skip_reason': 'empty_dataframe'}
        return result

    value_cols = [
        c for c in df.columns
        if isinstance(c, str) and c.endswith(_DRAWDOWN_VALUE_SUFFIX)
        and '基准' not in c and '偏离' not in c
    ]
    if not value_cols:
        result.passed = True
        result.summary = {'message': '无最大回撤值列，跳过检查', 'skip_reason': 'no_max_drawdown_column'}
        return result

    def _blank(v) -> bool:
        if v is None:
            return True
        try:
            if pd.isna(v):
                return True
        except (TypeError, ValueError):
            pass
        return isinstance(v, str) and not v.strip()

    anomalies: List[AnomalyRecord] = []
    checked_rows = 0
    for vcol in value_cols:
        window = vcol[:-len(_DRAWDOWN_VALUE_SUFFIX)]
        pair_cols = [f'{window}{suf}' for suf in _DRAWDOWN_REQUIRED_SUFFIXES]
        present = [c for c in pair_cols if c in df.columns]
        if not present:
            continue
        vals = pd.to_numeric(df[vcol], errors='coerce')
        hit_idx = df.index[vals.notna() & (vals > 0)]
        checked_rows += len(hit_idx)
        for idx in hit_idx:
            row = df.loc[idx]
            missing = [c for c in present if _blank(row.get(c))]
            if not missing:
                continue
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '') or ''),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '') or ''),
                register_code=str(row.get('登记编码', '') or ''),
                issuer=str(row.get('发行机构', '') or ''),
                product_name=str(row.get('母产品名称', '') or ''),
                sub_product_name=str(row.get('子产品名称', '') or ''),
                anomaly_field=';'.join(missing),
                original_value=f'{vcol}>0',
                expected_value='最大回撤开始日期/结束日期/持续时间（天）均非空',
                anomaly_reason=(
                    f'统计周期「{window or "未指定"}」存在最大回撤（>0），但 '
                    f'{"、".join(missing)} 为空（回撤时间字段须与最大回撤值配对完整）'
                ),
                rule_id='R101',
                severity='critical',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'max_drawdown_value_columns': value_cols,
        'checked_rows': checked_rows,
        'anomaly_count': len(anomalies),
    }
    return result
