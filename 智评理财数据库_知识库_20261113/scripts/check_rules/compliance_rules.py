#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
compliance_rules - 合规性类规则

版本: v1.1
最后更新: 2026-10-09（版本元数据对齐）
创建日期: 2026-07-18

规则清单：
  R013 发行机构合规性检查
  R014 投资性质合规性检查
  R015 存续状态合规性检查
  R016 维度合规性检查
  R017 统计日期合规性检查

说明：合规性规则基于 CheckContext.product_scope 中的预期值进行检查，
     若 product_scope 未提供对应字段，则跳过该规则。

依据：第四部分_已有数据验证与数据检查分析 v2.0 §4.1
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.1.0'


def _build_anomaly_from_row(row, field, actual, expected, reason, rule_id, severity):
    """从 DataFrame 行构建异常记录"""
    return AnomalyRecord(
        product_id=str(row.get('产品ID', '')),
        sales_code=str(row.get('发行机构销售代码', '') or ''),
        sub_product_id=str(row.get('子产品ID', '')),
        register_code=str(row.get('登记编码', '')),
        issuer=str(row.get('发行机构', '')),
        product_name=str(row.get('母产品名称', '')),
        sub_product_name=str(row.get('子产品名称', '')),
        anomaly_field=field,
        original_value=actual,
        expected_value=expected,
        anomaly_reason=reason,
        rule_id=rule_id,
        severity=severity,
    )


# ============================================================
# R013 发行机构合规性检查
# ============================================================

@register_check_rule(
    rule_id='R013',
    name='发行机构合规性检查',
    description='数据中发行机构（具体名）与发行机构类型（分类）应分别符合预期',
    severity='critical',
    category='compliance',
    applicable_fields=['发行机构', '发行机构类型'],
)
def check_issuer_compliance(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查发行机构 / 发行机构类型是否符合预期

    改进 #3：两套校验分离
      - 发行机构（如"杭银理财"）：用具体机构名白名单 product_scope.issuers
      - 发行机构类型（如"城商理财子"）：用类型分类白名单
        product_scope.issuer_types（无则回退到 bank_classification 数值列表）

    判定规则：
      - 数据中"发行机构"字段的去重值 vs 预期发行机构列表
      - 数据中"发行机构类型"字段的去重值 vs 预期机构类型列表
      - 标记非预期的发行机构或发行机构类型
      - 两类校验独立报告，summary 同时包含两者
    """
    result = CheckResult(
        rule_id='R013',
        rule_name='发行机构合规性检查',
        severity='critical',
        category='compliance',
    )

    expected_issuers = context.product_scope.get('issuers')
    expected_issuer_types = context.product_scope.get('issuer_types')

    if not expected_issuers and not expected_issuer_types:
        result.passed = True
        result.summary = {'message': '未提供预期发行机构/类型列表，跳过检查'}
        return result

    # v2.1.10 升级：发行机构类型等价映射（用户确认需求）
    #   需求：'国有理财公司' 与 '国有行理财子' 应视为同等合规状态
    #   原因：两者本质都是国有行旗下的理财子公司，只是叫法不同
    #   处理：扩展 expected_type_set 加入等价类型
    #   v2.1.11 扩展：全部5类理财子的双向等价映射
    #   v2.1.12 扩展：全部5类理财子均新增"简称"作为第三等价词
    #           （与 task_router.py::ORG_TYPE_KEYWORDS 中已识别的简称对齐）
    #           数据结构从 1-to-1 (str) 升级为 1-to-many (set)，支持同一类型的多个等价词
    #           每类理财子有 3 种等价表述：理财子全称 / 理财公司全称 / 简称
    #   v2.1.16 修复：泛指词'理财公司'/'理财子'应扩展为全部5类理财子
    #           根因：task_router.parse_org_scope 对'理财公司'返回 (None, '理财公司')，
    #           _exec_establishment 将 '理财公司' 放入 issuer_types 传入 R013。
    #           但 R013 的 ISSUER_TYPE_EQUIVALENCE 不含'理财公司'，导致全部5类理财子被误判为不合规。
    #           修复：检测到泛指词时，扩展为全部5类理财子的完整等价集。
    UNIVERSAL_ISSUER_TYPES = {
        '理财公司', '理财子', '理财子公司', '全部理财子', '所有理财子',
    }
    UNIVERSAL_ISSUER_TYPE_EXPANSION = {
        '国有行理财子', '国有理财公司', '国有理财',
        '股份行理财子', '股份理财公司', '股份制理财公司', '股份理财',
        '城商行理财子', '城商理财公司', '城商理财',
        '农商行理财子', '农商理财公司', '农商理财',
        '合资行理财子', '合资理财公司', '合资理财',
    }
    # v2.1.17 修复：补全带"制"字的变体（如"股份制理财公司"）
    #   根因：task_router.ORG_TYPE_KEYWORDS 新增了"股份制理财公司"键，
    #   但 ISSUER_TYPE_EQUIVALENCE 未同步更新，导致等价扩展失败，全部产品误判不合规。
    #   修复：每类理财子补充所有已知变体，确保等价扩展覆盖 ORG_TYPE_KEYWORDS 的全部键。
    ISSUER_TYPE_EQUIVALENCE = {
        # 国有行理财子：3 个等价词
        '国有行理财子': {'国有理财公司', '国有理财'},
        '国有理财公司': {'国有行理财子', '国有理财'},
        '国有理财': {'国有行理财子', '国有理财公司'},
        # 股份行理财子：4 个等价词（含"股份制理财公司"变体）
        '股份行理财子': {'股份理财公司', '股份制理财公司', '股份理财'},
        '股份理财公司': {'股份行理财子', '股份制理财公司', '股份理财'},
        '股份制理财公司': {'股份行理财子', '股份理财公司', '股份理财'},
        '股份理财': {'股份行理财子', '股份理财公司', '股份制理财公司'},
        # 城商行理财子：3 个等价词
        '城商行理财子': {'城商理财公司', '城商理财'},
        '城商理财公司': {'城商行理财子', '城商理财'},
        '城商理财': {'城商行理财子', '城商理财公司'},
        # 农商行理财子：3 个等价词
        '农商行理财子': {'农商理财公司', '农商理财'},
        '农商理财公司': {'农商行理财子', '农商理财'},
        '农商理财': {'农商行理财子', '农商理财公司'},
        # 合资行理财子：3 个等价词
        '合资行理财子': {'合资理财公司', '合资理财'},
        '合资理财公司': {'合资行理财子', '合资理财'},
        '合资理财': {'合资行理财子', '合资理财公司'},
    }
    if expected_issuer_types:
        expanded = set()
        for t in expected_issuer_types:
            expanded.add(t)
            # v2.1.16：泛指词扩展为全部5类理财子
            if t in UNIVERSAL_ISSUER_TYPES:
                expanded.update(UNIVERSAL_ISSUER_TYPE_EXPANSION)
                continue
            # 加入所有等价类型（v2.1.12 升级为 set，支持多个等价词）
            if t in ISSUER_TYPE_EQUIVALENCE:
                expanded.update(ISSUER_TYPE_EQUIVALENCE[t])
        expected_issuer_types = sorted(expanded)
        # v2.1.16 修复：用 getattr 安全访问 logger（CheckContext 无 logger 字段）
        _logger = getattr(context, 'logger', None)
        if _logger:
            _logger.info(f'  [R013 v2.1.10] 发行机构类型等价映射后: {expected_issuer_types}')

    anomalies: List[AnomalyRecord] = []
    summary_part = {}

    # ---- 校验 #1：发行机构（具体名）----
    if expected_issuers:
        if '发行机构' not in df.columns:
            anomalies.append(AnomalyRecord(
                anomaly_field='发行机构',
                original_value='字段不存在',
                expected_value=';'.join(expected_issuers),
                anomaly_reason='发行机构字段不存在',
                rule_id='R013',
                severity='critical',
            ))
            summary_part['issuer'] = {'field_missing': True}
        else:
            expected_set = set(expected_issuers)
            actual_issuers = df['发行机构'].dropna().astype(str).unique()
            non_compliant = [i for i in actual_issuers if i not in expected_set]
            for issuer in non_compliant:
                issuer_df = df[df['发行机构'].astype(str) == issuer]
                for idx, row in issuer_df.iterrows():
                    anomalies.append(_build_anomaly_from_row(
                        row, '发行机构', issuer,
                        ';'.join(expected_issuers),
                        f'非预期发行机构（实际：{issuer}，预期之一：{expected_issuers[:5]}）',
                        'R013', 'critical',
                    ))
            summary_part['issuer'] = {
                'expected': expected_issuers,
                'actual': list(actual_issuers),
                'non_compliant': non_compliant,
            }

    # ---- 校验 #2：发行机构类型（分类）----
    if expected_issuer_types:
        if '发行机构类型' not in df.columns:
            # v1.2 修复（非标资产复盘）：非标资产主题（母产品维度）当前导出不含
            #   「发行机构类型」列（P4 将补齐基础信息字段），不应将"字段不存在"记为严重异常。
            #   其他主题若设计上应含该列则保留原逻辑。
            _export_source = (
                context.product_scope.get('export_source', '')
                if getattr(context, 'product_scope', None)
                else ''
            )
            _task_category = (
                context.product_scope.get('task_category', '')
                if getattr(context, 'product_scope', None)
                else ''
            )
            _is_non_standard = (
                'non_standard_asset' in str(_export_source).lower()
                or str(_task_category) == '非标资产'
            )
            if _is_non_standard:
                summary_part['issuer_type'] = {
                    'field_missing': True,
                    'skipped': '非标资产主题暂不含发行机构类型列（P4 补齐），跳过字段缺失判定',
                }
                # 不将字段缺失计入 anomalies（避免 false critical）
            else:
                anomalies.append(AnomalyRecord(
                    anomaly_field='发行机构类型',
                    original_value='字段不存在',
                    expected_value=';'.join(expected_issuer_types),
                    anomaly_reason='发行机构类型字段不存在',
                    rule_id='R013',
                    severity='critical',
                ))
                summary_part['issuer_type'] = {'field_missing': True}
        else:
            expected_type_set = set(expected_issuer_types)
            actual_types = df['发行机构类型'].dropna().astype(str).unique()
            non_compliant_types = [t for t in actual_types if t not in expected_type_set]
            for itype in non_compliant_types:
                type_df = df[df['发行机构类型'].astype(str) == itype]
                for idx, row in type_df.iterrows():
                    anomalies.append(_build_anomaly_from_row(
                        row, '发行机构类型', itype,
                        ';'.join(expected_issuer_types),
                        f'非预期发行机构类型（实际：{itype}，预期之一：{expected_issuer_types}）',
                        'R013', 'critical',
                    ))
            summary_part['issuer_type'] = {
                'expected': expected_issuer_types,
                'actual': list(actual_types),
                'non_compliant': non_compliant_types,
            }

    total = len(df)
    compliant = total - len(anomalies)
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        **summary_part,
        'total_products': total,
        'compliant_products': compliant,
        'compliant_rate': round(compliant / total * 100, 2) if total > 0 else 0,
    }
    return result


# ============================================================
# R014 投资性质合规性检查
# ============================================================

@register_check_rule(
    rule_id='R014',
    name='投资性质合规性检查',
    description='数据中投资性质应符合预期投资性质列表',
    severity='critical',
    category='compliance',
    applicable_fields=['投资性质'],
)
def check_investment_type_compliance(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查投资性质是否符合预期"""
    result = CheckResult(
        rule_id='R014',
        rule_name='投资性质合规性检查',
        severity='critical',
        category='compliance',
    )

    expected_types = context.product_scope.get('investment_types')
    if not expected_types:
        result.passed = True
        result.summary = {'message': '未提供预期投资性质列表，跳过检查'}
        return result

    if '投资性质' not in df.columns:
        result.passed = False
        result.anomalies = [AnomalyRecord(
            anomaly_field='投资性质',
            original_value='字段不存在',
            expected_value=';'.join(expected_types),
            anomaly_reason='投资性质字段不存在',
            rule_id='R014',
            severity='critical',
        )]
        result.summary = {'message': '投资性质字段不存在'}
        return result

    expected_set = set(expected_types)
    actual_types = df['投资性质'].dropna().astype(str).unique()
    non_compliant = [t for t in actual_types if t not in expected_set]

    anomalies: List[AnomalyRecord] = []
    for itype in non_compliant:
        type_df = df[df['投资性质'].astype(str) == itype]
        for idx, row in type_df.iterrows():
            anomalies.append(_build_anomaly_from_row(
                row, '投资性质', itype,
                ';'.join(expected_types),
                f'非预期投资性质（实际：{itype}）',
                'R014', 'critical',
            ))

    total = len(df)
    compliant = total - len(anomalies)
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'expected_types': expected_types,
        'actual_types': list(actual_types),
        'non_compliant_types': non_compliant,
        'total_products': total,
        'compliant_products': compliant,
        'compliant_rate': round(compliant / total * 100, 2) if total > 0 else 0,
    }
    return result


# ============================================================
# R015 存续状态合规性检查
# ============================================================

@register_check_rule(
    rule_id='R015',
    name='存续状态合规性检查',
    description='基于产品实际成立/结束日期或募集开始/结束日期验证存续判定',
    severity='critical',
    category='compliance',
    applicable_fields=['产品实际成立日期', '产品实际结束日期', '募集开始日期', '募集结束日期',
                       '母产品实际成立日期', '母产品实际结束日期'],
)
def check_survival_status_compliance(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查存续状态是否符合预期

    判定规则：
      - 基于 target_date 和 survival_type 验证存续判定
      - point：actual_start_date <= target_date 且
               (actual_end_date IS NULL OR actual_end_date > target_date)
      - range：actual_start_date <= B 且
               (actual_end_date IS NULL OR actual_end_date > A)
      - new_issue（v2.1.14 修复）：按 new_issue_date_field 字段检查 ∈ [A, B]，
        而非固定检查 actual_start_date <= B。该字段由 task_router 通过
        product_scope.new_issue_date_field 传入，取值：
          - 'actual_start_date'（默认）-> 检查"产品实际成立日期"
          - 'first_raising_start_date'（发行信息主题默认）-> 检查"募集开始日期"
          - 'first_raising_end_date' -> 检查"募集结束日期"
        new_issue 模式不检查"结束日期"（新发语义不考虑产品是否已结束）。
      - 改进 #4：actual_end_date = target_date 时不判定为存续（产品已结束）

    v2.1.14 修复背景：
      原实现对 new_issue 模式固定检查 actual_start_date <= date_b，
      但 SQL 筛选用的是 first_raising_start_date（募集开始日期，发行信息主题默认），
      导致募集开始日期在区间内但成立日期跨月的产品被误判为异常（任务 13 触发 110 条假阳性）。
    """
    result = CheckResult(
        rule_id='R015',
        rule_name='存续状态合规性检查',
        severity='critical',
        category='compliance',
    )

    survival_type = context.product_scope.get('survival_type', 'point')
    target_date = context.product_scope.get('target_date')
    date_range = context.product_scope.get('survival_date_range')
    # v2.1.14 新增：new_issue 模式实际筛选用的日期字段
    #   默认 'actual_start_date'（向后兼容基础信息模块的 new_issue 用法）
    #   发行信息主题由 _exec_issue_info 传入 'first_raising_start_date'
    new_issue_date_field = context.product_scope.get('new_issue_date_field', 'actual_start_date')

    if not target_date and not date_range:
        result.passed = True
        result.summary = {'message': '未提供统计日期，跳过存续状态检查'}
        return result

    # 到期产品专属处理：如果存在"投资周期开始日期"和"投资周期结束日期"，
    # 说明是到期产品数据，不适用于存续状态检查，跳过
    MATURITY_DATE_FIELDS = {'投资周期开始日期', '投资周期结束日期'}
    if MATURITY_DATE_FIELDS.issubset(set(df.columns)):
        result.passed = True
        result.summary = {
            'message': '到期产品数据含投资周期开始/结束日期，不适用于存续状态检查，跳过',
            'maturity_date_fields': list(MATURITY_DATE_FIELDS),
            'skip_reason': 'maturity_product_data',
        }
        return result

    # v2.1.14：new_issue 模式实际检查字段中文映射
    #   new_issue_date_field -> DataFrame 列名
    NEW_ISSUE_DATE_FIELD_CN = {
        'actual_start_date': '产品实际成立日期',
        'first_raising_start_date': '募集开始日期',
        'first_raising_end_date': '募集结束日期',
    }
    # new_issue 模式实际检查字段（中文列名）
    new_issue_check_field_cn = NEW_ISSUE_DATE_FIELD_CN.get(
        new_issue_date_field, '产品实际成立日期'
    )

    # 非 new_issue 模式仍以成立日期为基准
    # v2.2 新增：混合维度按母产品成立日期筛选时（结果含"母产品实际成立日期"列，
    #   export_establishment_situation parent_date_filter=True），存续判定以母产品
    #   实际成立/结束日期为基准；否则用子产品"产品实际成立/结束日期"。
    #   场景示例：母产品 2026-07 成立、子份额 2026-08 才成立——按母产品口径导出时
    #   子产品成立日期晚于统计日期属正常业务形态，不得按子产品日期误报存续异常。
    start_field = '母产品实际成立日期' if '母产品实际成立日期' in df.columns else '产品实际成立日期'
    end_field = '母产品实际结束日期' if start_field == '母产品实际成立日期' else '产品实际结束日期'

    if survival_type != 'new_issue':
        if start_field not in df.columns:
            result.passed = True
            result.summary = {'message': f'{start_field}字段不存在，跳过检查'}
            return result
    else:
        # new_issue 模式：以实际筛选字段为基准
        if new_issue_check_field_cn not in df.columns:
            result.passed = True
            result.summary = {
                'message': f'new_issue 模式检查字段 {new_issue_check_field_cn} 不存在，跳过检查',
                'new_issue_date_field': new_issue_date_field,
                'new_issue_check_field_cn': new_issue_check_field_cn,
            }
            return result

    # v2.1.10 升级：扩展存续模式支持
    #   range / new_issue：区间内（[A, B]）
    #   no_date_established：不限定日期但需"已成立"（actual_start_date <= target_date）
    #   no_date_founded：不限定日期但需"已成立且未募集失败"（SQL 仅 != 5，不检查日期；
    #     R015 跳过日期比较，但仍检查 actual_start_date 非空；募集失败由 R048 判）
    #   no_filter：日期和状态不限制（所有产品都允许）
    if survival_type in ('range', 'new_issue') and date_range:
        date_a, date_b = date_range
    elif survival_type == 'point_today':
        # point_today 模式：以当前日期为校验基准（SQL 用 CURRENT_DATE 过滤）
        # v2.1.17 修复：使用字符串而非 datetime.date 对象
        #   根因：date_a/date_b 为 datetime.date 时，与 df 中的字符串日期列比较会抛 TypeError，
        #   被检查引擎 except 捕获后生成 passed=False, anomalies=[] 的 error_result。
        #   修复：统一使用字符串格式（与其他分支一致），确保 str > str 比较正常。
        import datetime as _dt
        date_a = _dt.date.today().strftime('%Y-%m-%d')
        date_b = _dt.date.today().strftime('%Y-%m-%d')
    elif survival_type in ('no_date_established', 'no_date_founded', 'no_filter'):
        # v2.1.10：单点存续（仅 target_date，end_date 检查在 R015 跳过）
        date_a = target_date
        date_b = target_date
    else:
        date_a = target_date
        date_b = target_date

    # v2.1.10：模式标志位
    is_new_issue = (survival_type == 'new_issue')
    is_no_filter = (survival_type in ('no_filter',))  # 全部允许，不检查任何项
    is_no_date_established = (survival_type == 'no_date_established')
    is_no_date_founded = (survival_type == 'no_date_founded')  # SQL 仅 != 5，不检查日期
    # 注：no_date_founded 实际语义 = "已成立 AND 未募集失败"（SQL 仅 != 5，不检查日期）
    #   R015 跳过日期比较，但仍检查 actual_start_date 非空；募集失败由 R048 判

    # v2.1.19 新增：开放区间支持
    #   "2026年以来"等语义下 date_range=(start, None)，date_b=None 表示无截止日期限制
    #   此时跳过 date_b 相关的比较（避免 str > None 抛 TypeError）
    has_date_a = date_a is not None
    has_date_b = date_b is not None

    # v2.1.10：no_filter 模式直接通过（日期和状态都不限制）
    if is_no_filter:
        result.passed = True
        result.summary = {
            'survival_type': survival_type,
            'target_date': target_date,
            'date_range': date_range,
            'total_products': len(df),
            'compliant_products': len(df),
            'compliant_rate': 100.0,
            'message': f'no_filter 模式：日期和状态不限制，所有产品均合规',
        }
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        # v2.1.14：new_issue 模式按实际筛选字段取值；其他模式仍用"产品实际成立日期"
        if is_new_issue:
            check_date = row.get(new_issue_check_field_cn)
            check_field_label = new_issue_check_field_cn
        else:
            check_date = row.get(start_field)
            check_field_label = start_field
        end_date = row.get(end_field)

        # 修复：check_date 为空记录异常（不应纳入存续结果集）
        if pd.isna(check_date) or str(check_date).strip() == '':
            # v3.1 修复（2026-08-04 全主题审计）："未成立"（actual_raising_statement=1）产品
            #   无成立日期属正常状态——未成立不属于存续过滤范畴（存续过滤仅排除募集失败=5，
            #   见数据完整性校验器 v1.1.0 / 存续规模底层逻辑 §8.5）。
            #   no_date_founded 模式 SQL 仅排除募集失败，未成立产品会进入结果集，
            #   此处放行，避免对未成立产品误报 critical"成立日期为空，不应纳入结果集"。
            _raising_val = row.get('实际募集情况说明', row.get('actual_raising_statement'))
            if _raising_val is not None and str(_raising_val).strip() in ('1', '未成立'):
                continue
            anomalies.append(_build_anomaly_from_row(
                row, check_field_label,
                '空值', f'非空（存续/新发需基于{check_field_label}判定）',
                f'{check_field_label}为空，不应纳入结果集', 'R015', 'critical',
            ))
            continue

        check_str = str(check_date)[:10]
        violation = ''

        # v2.1.14：new_issue 模式按实际筛选字段检查 ∈ [A, B]（两端都校验）
        #   原 range 模式仅检查 start <= B（区间存续语义，允许跨段开始）
        #   new_issue 语义：筛选字段值应落在区间 [A, B] 内
        # v2.1.19 修复：处理开放区间（date_a 或 date_b 为 None）
        #   "2026年以来"语义下 date_b=None，表示无截止日期限制，跳过 date_b 比较
        if is_new_issue:
            if has_date_a and check_str < date_a:
                violation = f'{check_field_label}({check_str})早于起始日期({date_a})'
            elif has_date_b and check_str > date_b:
                violation = f'{check_field_label}({check_str})晚于截止日期({date_b})'
        elif not is_no_date_founded and has_date_b and check_str > date_b:
            # v2.1.10：no_date_founded 模式不检查日期（SQL 仅 != 5），跳过日期比较
            # v2.1.19：date_b=None 时跳过（开放右区间，无截止日期限制）
            violation = f'成立日期({check_str})晚于截止日期({date_b})'

        # v2.1.10：no_date_established / no_date_founded / new_issue 模式不检查"结束日期"
        #   no_date_established：检查成立日 <= target_date，不检查结束日
        #   no_date_founded：不检查任何日期（SQL 仅 != 5）
        #   new_issue：新发语义不考虑产品是否已结束
        if (not is_new_issue and not is_no_date_established and not is_no_date_founded
                and not violation
                and has_date_a  # v2.1.19：date_a=None 时跳过结束日期比较
                and pd.notna(end_date) and str(end_date).strip() != ''):
            end_str = str(end_date)[:10]
            # 改进 #4：actual_end_date = target_date 不判定为存续（产品已结束）
            if end_str <= date_a:
                violation = (f'结束日期({end_str})早于或等于起始日期({date_a})，'
                             f'产品已结束，不应纳入存续')

        if violation:
            # v2.1.14：异常记录的字段标签和预期值描述随模式调整
            if is_new_issue:
                anomaly_field = check_field_label
                actual_desc = f'{check_field_label}:{check_date}'
                expected_desc = f'{check_field_label} ∈ [{date_a}, {date_b}]'
            else:
                anomaly_field = f'{start_field}/{end_field}'
                actual_desc = f'成立:{check_date} 结束:{end_date}'
                expected_desc = f'存续于[{date_a}, {date_b}]'
            anomalies.append(_build_anomaly_from_row(
                row, anomaly_field,
                actual_desc, expected_desc,
                violation, 'R015', 'critical',
            ))

    total = len(df)
    compliant = total - len(anomalies)
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'survival_type': survival_type,
        'target_date': target_date,
        'date_range': date_range,
        'new_issue_date_field': new_issue_date_field if is_new_issue else None,
        'new_issue_check_field_cn': new_issue_check_field_cn if is_new_issue else None,
        'total_products': total,
        'compliant_products': compliant,
        'compliant_rate': round(compliant / total * 100, 2) if total > 0 else 0,
    }
    return result


# ============================================================
# R016 维度合规性检查
# ============================================================

@register_check_rule(
    rule_id='R016',
    name='维度合规性检查',
    description='检查数据粒度是否符合预期维度（母产品/子产品）',
    severity='medium',
    category='compliance',
)
def check_dimension_compliance(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查数据粒度是否符合预期维度

    判定规则：
      - 子产品维度：每行应有唯一"子产品ID"
      - 母产品维度：每行应有唯一"产品ID"
    """
    result = CheckResult(
        rule_id='R016',
        rule_name='维度合规性检查',
        severity='medium',
        category='compliance',
    )

    dimension = context.product_scope.get('dimension', 'sub')
    if dimension == 'sub':
        key_field = '子产品ID'
        expected_dim = '子产品维度（每行=1个sub_id）'
    else:
        key_field = '产品ID'
        expected_dim = '母产品维度（每行=1个product_id）'

    if key_field not in df.columns:
        result.passed = True
        result.summary = {'message': f'{key_field} 字段不存在，跳过检查'}
        return result

    # v2.1.6 修复：货架数据场景**强制**使用 DAILY_PRODUCT_UNIQUE_FIELDS
    #   与 R012 修复保持一致
    export_source = context.product_scope.get('export_source', '') if context.product_scope else ''
    task_category = context.product_scope.get('task_category', '') if context.product_scope else ''
    is_shelf_data = (
        'shelf' in export_source.lower() or
        task_category == '货架数据'
    )

    # v2.1.40 修正：用户通过 requirement_spec 显式确认了「非默认」唯一性字段组合时优先采用，
    #   避免货架预设组合（销售银行+销售渠道+货架统计日期）在产品级去重后误报重复。
    _user_fields = getattr(context, 'uniqueness_fields', None)
    _is_default_uniqueness = (
        not _user_fields or
        _user_fields == ['登记编码', '发行机构销售代码']
    )
    if is_shelf_data and _is_default_uniqueness:
        # 货架数据且未显式自定义唯一性：按表类型取唯一性字段（与各自默认排序一致）
        #   v1.3.0 口径修正（2026-09-22）：货架详情表 / 每日货架表 各用其默认排序同组字段
        try:
            from shelf_data_utils import resolve_shelf_unique_fields
            _shelf_fields = resolve_shelf_unique_fields(df)
            if len(_shelf_fields) >= 2:
                key_cols = _shelf_fields
            else:
                key_cols = [key_field]
        except ImportError:
            key_cols = [key_field]
    else:
        # 非货架数据，或用户显式自定义了唯一性字段
        # 若已设置 uniqueness_fields，使用用户确认的字段组合替代默认维度字段
        # 若未设置，回退到默认维度字段（子产品ID / 产品ID）
        uniqueness_fields = _user_fields
        if uniqueness_fields:
            # 使用用户确认的字段组合，过滤不存在的字段
            key_cols = [c for c in uniqueness_fields if c in df.columns]
            if not key_cols:
                key_cols = [key_field]
        else:
            key_cols = [key_field]

    # v2.1.5 修复：先剔除空行（产品ID/子产品ID 为空的行不参与唯一性检查）
    check_df = df.copy()
    if '产品ID' in check_df.columns:
        check_df = check_df[check_df['产品ID'].notna()]
    if '子产品ID' in check_df.columns:
        check_df = check_df[check_df['子产品ID'].notna()]

    dup_mask = check_df.duplicated(subset=key_cols, keep=False)
    dup_count = dup_mask.sum()

    anomalies: List[AnomalyRecord] = []
    if dup_count > 0:
        dup_df = check_df[dup_mask]
        for idx, row in dup_df.iterrows():
            key_str = ' + '.join(str(row[c]) for c in key_cols)
            anomalies.append(_build_anomaly_from_row(
                row, ' + '.join(key_cols), key_str,
                '唯一组合',
                f'维度唯一性检查未通过：字段组合 [{"+".join(key_cols)}] 重复（维度：{expected_dim}）',
                'R016', 'medium',
            ))

    total = len(df)
    unique_count = df[key_cols[0]].nunique() if len(key_cols) == 1 else df.groupby(key_cols).ngroups
    result.passed = dup_count == 0
    result.anomalies = anomalies
    result.summary = {
        'dimension': dimension,
        'key_field': key_field,
        'key_columns': key_cols,
        'total_rows': total,
        'unique_keys': unique_count,
        'duplicate_rows': int(dup_count),
        'needs_reexport': dup_count > 0,
    }
    return result


# ============================================================
# R017 统计日期合规性检查
# ============================================================

@register_check_rule(
    rule_id='R017',
    name='统计日期合规性检查',
    description='数据日期应与目标统计日期一致（exact_date）或≤（latest_before）',
    severity='medium',
    category='compliance',
)
def check_stat_date_compliance(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查统计日期合规性

    改进 #7：基于 date_method 动态调整校验规则
      - date_method = 'exact_date'：收益率统计日期必须等于 target_date
        仅在日期不一致时触发重点错误提示
      - date_method = 'latest_before'：收益率统计日期应≤ target_date（≤最新一条）
        仅在收益率日期 > target_date 时触发重点错误提示

    判定规则：
      - 查找"收益率统计日期/最大回撤统计日期/波动率统计日期"等日期字段
      - 根据 date_method 选择不同违规条件
      - 若存在"费率日期"等日期字段，记录其分布
    """
    result = CheckResult(
        rule_id='R017',
        rule_name='统计日期合规性检查',
        severity='medium',
        category='compliance',
    )

    target_date = context.product_scope.get('target_date')
    if not target_date:
        result.passed = True
        result.summary = {'message': '未提供目标统计日期，跳过检查'}
        return result

    date_method = context.product_scope.get('date_method', 'exact_date')

    # 查找统计日期字段（按优先级）
    date_field = None
    for candidate in ['收益率统计日期', '统计日期', '数据日期', '日期']:
        if candidate in df.columns:
            date_field = candidate
            break

    # 到期产品专属处理：如果存在"投资周期开始日期"和"投资周期结束日期"，
    # 则视为收益率统计日期有效性判断依据，不再检查统计日期合规性
    MATURITY_DATE_FIELDS = {'投资周期开始日期', '投资周期结束日期'}
    if not date_field and MATURITY_DATE_FIELDS.issubset(set(df.columns)):
        result.passed = True
        result.summary = {
            'message': '到期产品数据含投资周期开始/结束日期，视为统计日期有效，跳过检查',
            'maturity_date_fields': list(MATURITY_DATE_FIELDS),
            'skip_reason': 'has_maturity_dates',
        }
        return result

    if not date_field:
        result.passed = True
        result.summary = {'message': '未找到统计日期字段，跳过检查'}
        return result

    actual_dates = df[date_field].dropna().astype(str).unique()

    # 改进 #7：动态违规判定
    if date_method == 'latest_before':
        # latest_before 模式：仅当日期 > target_date 才违规
        non_compliant = [d for d in actual_dates if d[:10] > target_date[:10]]
        rule_desc = f'日期 > target_date（latest_before 模式）'
    else:
        # exact_date 模式：日期 ≠ target_date 即违规
        non_compliant = [d for d in actual_dates if d[:10] != target_date[:10]]
        rule_desc = f'日期 ≠ target_date（exact_date 模式）'

    anomalies: List[AnomalyRecord] = []
    for date_val in non_compliant:
        date_df = df[df[date_field].astype(str) == date_val]
        for idx, row in date_df.iterrows():
            anomalies.append(_build_anomaly_from_row(
                row, date_field, date_val, target_date,
                f'统计日期({date_val})违规：{rule_desc}',
                'R017', 'medium',
            ))

    total = len(df)
    compliant = total - len(anomalies)
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'target_date': target_date,
        'date_method': date_method,
        'rule': rule_desc,
        'date_field': date_field,
        'actual_dates': list(actual_dates),
        'non_compliant_dates': non_compliant,
        'total_products': total,
        'compliant_products': compliant,
        'compliant_rate': round(compliant / total * 100, 2) if total > 0 else 0,
    }
    return result
