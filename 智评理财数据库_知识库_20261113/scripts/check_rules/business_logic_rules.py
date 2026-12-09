#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
business_logic_rules - 业务逻辑验证规则

版本: v1.2
创建日期: 2026-07-19
最后更新: 2026-09-21

规则清单：
  R023 投资性质联动验证（现金管理类/固定收益类/混合类/权益类/商品及金融衍生品类）
  R024 开放类型联动验证（封闭式/活期型）
  R078 初始份额必须为主份额校验
  R093 最短持有期限=1天应为活期类产品（2026-09-15 新增）
  R099 现金管理类产品必须为公募产品（2026-09-21 新增，专用化拆出）

依据：用户定义的业务约束规则
"""

import math
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.2.0'


def _build_anomaly(row, field, actual, expected, reason, rule_id, severity):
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


def _get_val(row, col):
    """安全获取字段值，返回字符串"""
    v = row.get(col)
    if pd.isna(v):
        return ''
    return str(v).strip()


def _get_num(row, col):
    """安全获取数值字段值"""
    v = row.get(col)
    if pd.isna(v) or v is None:
        return None
    try:
        f = float(v)
        if math.isnan(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


def _resolve_min_holding_field(df):
    """返回"最短持有期限（天）"列名（优先新字段，向后兼容旧字段）

    Returns:
        str: 实际存在的字段名（"最短持有期限（天）" 或 "最短持有期限"）
        None: 字段都不存在
    """
    if '最短持有期限（天）' in df.columns:
        return '最短持有期限（天）'
    if '最短持有期限' in df.columns:
        return '最短持有期限'
    return None


# ============================================================
# R023 投资性质联动验证
# ============================================================

# 固定收益类合法二级
FIXED_INCOME_L2 = {'其他固收类', '纯固收类', '固收增强类'}

# 混合类合法二级
MIXED_L2 = {'平衡混合类', '灵活配置类', '偏债混合类', '偏股混合类', '其他混合类'}

# 现金管理类禁止的风险等级
CASH_MGMT_FORBIDDEN_RISK = {'三级', '四级', '五级'}


@register_check_rule(
    rule_id='R023',
    name='投资性质联动验证',
    description='根据投资性质验证关联字段约束（最短持有期限（天）/开放类型/投资性质二级/风险等级/募集方式）',
    severity='critical',
    category='field_constraint',
    applicable_fields=['投资性质', '投资性质二级', '最短持有期限（天）', '最短持有期限', '开放类型', '风险等级', '募集方式'],
)
def check_investment_type_logic(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """投资性质联动验证

    1.1 现金管理类：
        - 最短持有期限=1（critical）
        - 开放类型=活期型（critical）
        - 投资性质二级=现金管理类（critical）
        - 风险等级不得为三级/四级/五级（critical），二级为medium
        - 募集方式=公募（critical）
    1.2 固定收益类：投资性质二级 ∈ {其他固收类, 纯固收类, 固收增强类}
    1.3 混合类：投资性质二级 ∈ {平衡混合类, 灵活配置类, 偏债混合类, 偏股混合类, 其他混合类}
    1.4 权益类：投资性质二级=权益类
    1.5 商品及金融衍生品类：投资性质二级=商品及金融衍生品类
    """
    result = CheckResult(
        rule_id='R023',
        rule_name='投资性质联动验证',
        severity='critical',
        category='field_constraint',
    )

    if '投资性质' not in df.columns:
        result.passed = True
        result.summary = {'message': '字段 投资性质 不存在，跳过检查'}
        return result

    # 循环前预解析 holding_field，避免子函数内 _resolve_min_holding_field(df) NameError
    #   原 bug：_check_cash_management(row) 在子函数作用域内访问 df 导致 NameError，
    #         进而被 data_check_analyzer 当作规则执行异常捕获，anomalies=[] 但 passed=False。
    #   修复方案：主函数内一次性解析 holding_field，传给子函数
    holding_field = _resolve_min_holding_field(df)

    anomalies: List[AnomalyRecord] = []
    stats = {'total': 0, 'cash_mgmt': 0, 'fixed_income': 0,
             'mixed': 0, 'equity': 0, 'commodity': 0, 'other': 0}

    for idx, row in df.iterrows():
        inv_type = _get_val(row, '投资性质')
        if not inv_type:
            continue
        stats['total'] += 1
        row_anomalies = []

        if inv_type == '现金管理类':
            stats['cash_mgmt'] += 1
            row_anomalies.extend(_check_cash_management(row, holding_field))

        elif inv_type == '固定收益类':
            stats['fixed_income'] += 1
            l2 = _get_val(row, '投资性质二级')
            if l2 and l2 not in FIXED_INCOME_L2:
                row_anomalies.append(_build_anomaly(
                    row, '投资性质二级', l2,
                    '、'.join(sorted(FIXED_INCOME_L2)),
                    f'固定收益类的投资性质二级（{l2}）不在合法集合中',
                    'R023', 'critical'))

        elif inv_type == '混合类':
            stats['mixed'] += 1
            l2 = _get_val(row, '投资性质二级')
            if l2 and l2 not in MIXED_L2:
                row_anomalies.append(_build_anomaly(
                    row, '投资性质二级', l2,
                    '、'.join(sorted(MIXED_L2)),
                    f'混合类的投资性质二级（{l2}）不在合法集合中',
                    'R023', 'critical'))

        elif inv_type == '权益类':
            stats['equity'] += 1
            l2 = _get_val(row, '投资性质二级')
            if l2 and l2 != '权益类':
                row_anomalies.append(_build_anomaly(
                    row, '投资性质二级', l2, '权益类',
                    f'权益类的投资性质二级（{l2}）应为"权益类"',
                    'R023', 'critical'))

        elif inv_type == '商品及金融衍生品类':
            stats['commodity'] += 1
            l2 = _get_val(row, '投资性质二级')
            if l2 and l2 != '商品及金融衍生品类':
                row_anomalies.append(_build_anomaly(
                    row, '投资性质二级', l2, '商品及金融衍生品类',
                    f'商品及金融衍生品类的投资性质二级（{l2}）应为"商品及金融衍生品类"',
                    'R023', 'critical'))

        else:
            stats['other'] += 1

        anomalies.extend(row_anomalies)

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': stats['total'],
        'type_distribution': {k: v for k, v in stats.items() if k != 'total'},
        'anomaly_count': len(anomalies),
        'critical_count': sum(1 for a in anomalies if a.severity == 'critical'),
        'medium_count': sum(1 for a in anomalies if a.severity == 'medium'),
        'affected_products': result.affected_product_count,
    }
    return result


def _check_cash_management(row, holding_field) -> List[AnomalyRecord]:
    """现金管理类的联动检查（1.1）

    Args:
        row: 当前行（pd.Series）
        holding_field: 最短持有期限字段名（None=字段不存在，跳过该检查）
            原版在子函数内 _resolve_min_holding_field(df) 报 NameError，
            现改为由调用方预解析后传入。
    """
    anomalies = []

    # 最短持有期限必须严格等于1
    # holding_field 改为参数传入
    if holding_field is not None:
        holding = _get_num(row, holding_field)
        if holding is not None and holding != 1:
            anomalies.append(_build_anomaly(
                row, holding_field, holding, '1',
                f'现金管理类的最短持有期限（{holding}）必须严格等于1',
                'R023', 'critical'))

    # 开放类型必须严格为"活期型"
    open_type = _get_val(row, '开放类型')
    if open_type and open_type != '活期型':
        anomalies.append(_build_anomaly(
            row, '开放类型', open_type, '活期型',
            f'现金管理类的开放类型（{open_type}）必须为"活期型"',
            'R023', 'critical'))

    # 投资性质二级必须严格为"现金管理类"
    l2 = _get_val(row, '投资性质二级')
    if l2 and l2 != '现金管理类':
        anomalies.append(_build_anomaly(
            row, '投资性质二级', l2, '现金管理类',
            f'现金管理类的投资性质二级（{l2}）必须为"现金管理类"',
            'R023', 'critical'))

    # 风险等级不得为三级、四级或五级
    risk = _get_val(row, '风险等级')
    if risk:
        # 提取风险等级关键字（如"三级（中风险）"->"三级"）
        risk_key = risk.split('（')[0].strip()
        if risk_key in CASH_MGMT_FORBIDDEN_RISK:
            anomalies.append(_build_anomaly(
                row, '风险等级', risk, '不得为三级/四级/五级',
                f'现金管理类的风险等级（{risk}）不得为三级、四级或五级',
                'R023', 'critical'))
        elif risk_key == '二级':
            # 若风险等级为二级，判定为中等错误
            anomalies.append(_build_anomaly(
                row, '风险等级', risk, '建议为一级',
                f'现金管理类的风险等级为二级，属于中等异常',
                'R023', 'medium'))

    # 募集方式必须严格为"公募"
    raising = _get_val(row, '募集方式')
    if raising and raising != '公募':
        anomalies.append(_build_anomaly(
            row, '募集方式', raising, '公募',
            f'现金管理类的募集方式（{raising}）必须为"公募"',
            'R023', 'critical'))

    return anomalies


# ============================================================
# R024 开放类型联动验证
# ============================================================

@register_check_rule(
    rule_id='R024',
    name='开放类型联动验证',
    description='根据开放类型验证关联字段约束（封闭式/活期型）；活期型最短持有期限（天）必须为1，空值或非1均属数据库数据问题',
    severity='critical',
    category='field_constraint',
    applicable_fields=['开放类型', '产品实际结束日期', '最短持有期限', '最短持有期限（天）'],
)
def check_open_type_logic(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """开放类型联动验证

    2.1 封闭式：
        - 产品实际结束日期不得为空（critical）
        - 最短持有期限不得小于90天（critical）
    2.2 活期型：
        - 最短持有期限（天）必须严格等于1（critical）
        - 空值或非1均属于数据库数据问题，必须记入检查清单
        - 空值修正策略：回填为1（见 correct_r024_min_holding_backfill）
    """
    result = CheckResult(
        rule_id='R024',
        rule_name='开放类型联动验证',
        severity='critical',
        category='field_constraint',
    )

    if '开放类型' not in df.columns:
        result.passed = True
        result.summary = {'message': '字段 开放类型 不存在，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    stats = {'total': 0, 'closed': 0, 'demand': 0, 'other': 0}

    for idx, row in df.iterrows():
        open_type = _get_val(row, '开放类型')
        if not open_type:
            continue
        stats['total'] += 1

        if open_type == '封闭式':
            stats['closed'] += 1
            # 产品实际结束日期不得为空
            end_date = _get_val(row, '产品实际结束日期')
            if not end_date:
                anomalies.append(_build_anomaly(
                    row, '产品实际结束日期', '空', '非空',
                    '封闭式产品的产品实际结束日期不得为空',
                    'R024', 'critical'))
            # 最短持有期限不得小于90天
            # 支持新旧字段名
            holding_field = _resolve_min_holding_field(df)
            if holding_field is not None:
                holding = _get_num(row, holding_field)
                if holding is not None and holding < 90:
                    anomalies.append(_build_anomaly(
                        row, holding_field, holding, '≥90',
                        f'封闭式产品的最短持有期限（{holding}）不得小于90天',
                        'R024', 'critical'))

        elif open_type == '活期型':
            stats['demand'] += 1
            # 最短持有期限必须严格等于1
            # 支持新旧字段名
            # v1.2：空值也属于数据库数据问题，必须记入检查清单（原实现仅校验非空值）
            #   特殊规则：空值可在修正环节回填为1（对应 correct_r024_min_holding_backfill）
            holding_field = _resolve_min_holding_field(df)
            if holding_field is not None:
                holding = _get_num(row, holding_field)
                if holding is None:
                    anomalies.append(_build_anomaly(
                        row, holding_field, '空', '1',
                        '活期型产品的最短持有期限（空值）必须为1，属于数据库数据问题，'
                        '修正策略：回填为1',
                        'R024', 'critical'))
                elif holding != 1:
                    anomalies.append(_build_anomaly(
                        row, holding_field, holding, '1',
                        f'活期型产品的最短持有期限（{holding}）必须严格等于1',
                        'R024', 'critical'))

        else:
            stats['other'] += 1

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': stats['total'],
        'type_distribution': {k: v for k, v in stats.items() if k != 'total'},
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R078 初始份额必须为主份额（新增，2026-09-04）
#   业务约束：初始份额（is_initial=1，产品成立时首次发行的基准份额）必须同时为主份额（main_flag=1）。
#   若初始份额的 main_flag 不是1，属于底层数据问题，需要调整（修正策略：修正为 main_flag=1）。
# ============================================================
@register_check_rule(
    rule_id='R078',
    name='初始份额必须为主份额校验',
    description='所有初始份额（是否初始份额=是）的子产品主标识必须为「是」（main_flag=1）；否则属数据问题，需调整。',
    severity='medium',
    category='consistency',
    applicable_fields=['是否初始份额', '子产品主标识'],
)
def check_initial_share_is_main(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """初始份额必须为主份额（R078）

    遍历数据中「是否初始份额=是」的行，校验其「子产品主标识」必须为「是」（main_flag=1）。
    若初始份额的 子产品主标识 为「否」，说明主份额标识与初始份额属性不一致，属于数据问题，需调整。
    """
    result = CheckResult(
        rule_id='R078',
        rule_name='初始份额必须为主份额校验',
        severity='medium',
        category='consistency',
    )
    if '是否初始份额' not in df.columns or '子产品主标识' not in df.columns:
        result.passed = True
        result.summary = {'message': '字段 是否初始份额/子产品主标识 不存在，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    init_count = 0
    for idx, row in df.iterrows():
        is_init = _get_val(row, '是否初始份额')
        main_flag = _get_val(row, '子产品主标识')
        if is_init != '是':
            continue
        init_count += 1
        if main_flag != '是':
            anomalies.append(_build_anomaly(
                row, '子产品主标识', main_flag or '空', '是',
                f'初始份额（是否初始份额=是）的子产品主标识为"{main_flag or "空"}"，要求必须为「是」（main_flag=1）',
                'R078', 'medium'))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'initial_share_count': init_count,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R093 最短持有期限=1天 应为活期类产品（新增，2026-09-15）
#   业务约束（业务方确认 2026-09-15）：
#     「最短持有期限（天）」= 1 的产品，只应是**活期类**产品
#     （即「开放类型」= 活期型）；若开放类型为其它类型，属底层数据存疑，
#     检查报告须**提示核对底层数据**。
#   与 R024 的关系（互补，不重复）：
#     - R024 校验「开放类型 → 最短持有期限」（活期型 ⇒ 最短持有期限=1）；
#     - 本规则校验其**反向蕴含**（最短持有期限=1 ⇒ 活期型），
#       原实现缺此方向，故"最短持有期=1 的定开型/仅开放申购产品"会漏检。
# ============================================================

# 活期类产品的唯一开放类型取值（与 R023/R024、data_corrector 一致）
DEMAND_OPEN_TYPE = '活期型'

# 视为"最短持有期限 = 1 天"的数值容差（库内为整数天，容差仅为浮点稳健性）
_HOLDING_ONE_TOLERANCE = 1e-9


@register_check_rule(
    rule_id='R093',
    name='最短持有期限为1天须为活期类检查',
    description=('最短持有期限（天）为 1 的产品，开放类型必须为「活期型」（活期类）；'
                 '出现其它开放类型（定开型/最短持有期型/封闭式/仅开放申购等）'
                 '属底层数据存疑，需核对底层数据'),
    severity='medium',
    category='consistency',
    applicable_fields=['最短持有期限（天）', '最短持有期限', '开放类型'],
)
def check_min_holding_one_is_demand_type(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """最短持有期限=1天 应为活期类产品（R093）

    判定：
      - 仅当「最短持有期限（天）」与「开放类型」两列均存在时触发；
      - 「最短持有期限（天）」= 1 且「开放类型」≠ 活期型 → 异常
        （底层数据存疑，需核对底层数据）；
      - 「开放类型」为空 → 无法判定，跳过该行；
      - 「最短持有期限（天）」≠ 1 → 不属本规则范围（由 R023/R024 覆盖）。
    """
    result = CheckResult(
        rule_id='R093',
        rule_name='最短持有期限为1天须为活期类检查',
        severity='medium',
        category='consistency',
    )

    holding_field = _resolve_min_holding_field(df)
    if holding_field is None or '开放类型' not in df.columns:
        result.passed = True
        result.summary = {
            'message': '导出结果不含「最短持有期限（天）」/「开放类型」，跳过检查',
        }
        return result

    anomalies: List[AnomalyRecord] = []
    holding_one_count = 0

    for _, row in df.iterrows():
        holding = _get_num(row, holding_field)
        if holding is None or abs(holding - 1) > _HOLDING_ONE_TOLERANCE:
            continue
        holding_one_count += 1

        open_type = _get_val(row, '开放类型')
        if not open_type:
            # 开放类型缺失，无判定依据（属 R007 主键/必填类规则范围）
            continue
        if open_type == DEMAND_OPEN_TYPE:
            continue

        anomalies.append(_build_anomaly(
            row, '开放类型', open_type, DEMAND_OPEN_TYPE,
            f'最短持有期限（天）为 1 的产品，开放类型应为"{DEMAND_OPEN_TYPE}"（活期类），'
            f'实际为"{open_type}"；属底层数据存疑，需核对底层数据',
            'R093', 'medium'))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total': int(df.shape[0]),
        'holding_one_count': holding_one_count,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R099 现金管理类产品必须为公募产品（新增，2026-09-21）
#   业务约束（业务方 2026-09-21 确认）：
#     「投资性质」= 现金管理类 的产品，「募集方式」**必须为「公募」**；
#     出现私募（典型：机构专属私募现金管理类产品）即属底层数据 / 口径问题，
#     判 **critical / compliance**（合规性），需核对底层数据。
#   与 R023 的关系（互补 + 专用化，不重复计异常）：
#     - R023「投资性质联动验证」已内含本约束（现金管理类募集方式必须为公募），
#       但 R023 为**多项联动校验的聚合规则**、且其豁免名单覆盖面较宽（含历史机构专属产品），
#       该约束在 R023 下实际上长期被宽豁免掩盖；
#     - 本规则把该约束**独立拆出**，使之可被单独判定与**最小豁免**——
#       唯一豁免 = 当前任务已人工核实的机构专属私募现金管理类产品，
#       落 `4、已有数据检查/豁免名单/R099_豁免名单.xlsx`（豁免登记表同步登记）。
# ============================================================

# 现金管理类投资性质取值（与 R023、`data_corrector` 一致）
CASH_MGMT_INVEST_TYPE = '现金管理类'

# 现金管理类产品唯一合法的募集方式
PUBLIC_RAISING_TYPE = '公募'


@register_check_rule(
    rule_id='R099',
    name='现金管理类产品必须为公募产品',
    description=('「投资性质」为「现金管理类」的产品，「募集方式」必须为「公募」；'
                 '出现私募即属底层数据 / 口径问题，需核对底层数据。'
                 '唯一豁免 = 已人工核实的机构专属私募现金管理类产品（`R099_豁免名单.xlsx`）'),
    severity='critical',
    category='compliance',
    applicable_fields=['投资性质', '投资性质二级', '募集方式'],
)
def check_cash_mgmt_must_be_public(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """现金管理类产品必须为公募产品（R099）

    判定：
      - 仅当「投资性质」（或「投资性质二级」）与「募集方式」列均存在时触发；否则不适用；
      - 「投资性质」= 现金管理类 且「募集方式」≠ 公募 → 异常（critical，合规性）；
      - 「募集方式」为空 → 无判定依据（属 R027 募集方式空值检查范围），跳过该行；
      - 非现金管理类 → 不属本规则范围。
    """
    result = CheckResult(
        rule_id='R099',
        rule_name='现金管理类产品必须为公募产品',
        severity='critical',
        category='compliance',
    )

    has_invest = '投资性质' in df.columns or '投资性质二级' in df.columns
    if not has_invest or '募集方式' not in df.columns:
        result.passed = True
        result.summary = {
            'message': '导出结果不含「投资性质」（或「投资性质二级」）/「募集方式」，本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    cash_mgmt_count = 0
    private_products = 0

    for _, row in df.iterrows():
        invest = _get_val(row, '投资性质') or _get_val(row, '投资性质二级')
        if invest != CASH_MGMT_INVEST_TYPE:
            continue
        cash_mgmt_count += 1

        raising = _get_val(row, '募集方式')
        if not raising or raising == PUBLIC_RAISING_TYPE:
            continue
        private_products += 1

        anomalies.append(_build_anomaly(
            row, '募集方式', raising, PUBLIC_RAISING_TYPE,
            f'现金管理类产品的募集方式（{raising}）必须为"{PUBLIC_RAISING_TYPE}"；'
            f'私募现金管理类属底层数据 / 口径问题，需核对底层数据',
            'R099', 'critical'))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total': int(df.shape[0]),
        'cash_mgmt_count': cash_mgmt_count,
        'private_count': private_products,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result
