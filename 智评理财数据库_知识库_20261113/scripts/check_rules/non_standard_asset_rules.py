#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
non_standard_asset_rules - 非标资产投资管理主题专项检查规则

版本: v1.0
创建日期: 2026-08-24

规则清单（编号采用主题前缀 R_NON_，避免与既有规则编号冲突）：
  R_NON_001 变更类型非空检查（规范 §6.1.4：change_type 不允许为空，为空判定为异常数据）
  R_NON_002 变更类型值域检查（change_type ∈ {1=增加, 2=减少, 3=存续}）
  R_NON_003 序号正整数检查（serial_number >= 1，规范 §6.1.1）
  R_NON_004 资产收益率范围检查（return_of_assets 数据库已 ×100，应 >= 0）
  R_NON_005 组合占比范围检查（proportion_of_portfolio 数据库已 ×100，应在 0-100）
  R_NON_006 非标资产投资状态判定一致性检查（规范 §3.2：组合占比为 0/0.00/空 → 未投资非标资产）
  R_NON_007 月末存续规模/变动规模单位合理性检查（non_scale：asset_amount/change_amount 元→万元，应非负）

依据：《非标资产投资业务主题专项内容开发与实施指南》§6.1 / §6.2
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.0.0'


# 变更类型合法值集合（dict_type='change_type'）
VALID_CHANGE_TYPES = {1, 2, 3}
CHANGE_TYPE_LABEL = {1: '增加', 2: '减少', 3: '存续'}

# 非标资产投资状态值
STATUS_NON_INVEST = '未投资非标资产'
STATUS_INVEST = '投资非标资产'


def _num_series(series):
    """转为数值序列，非法值置 NaN"""
    return pd.to_numeric(series, errors='coerce')


def _build_non_record_extra(row, df_columns) -> dict:
    """构建非标资产记录级复合豁免键的 extra 字段（v1.2）

    记录级豁免需（登记编码+发行机构销售代码+变更日期+非标序号）全命中。
    导出字段名随模式不同而不同：
      - change 模式：'变更日期' / '序号'
      - point 模式：'非标统计日期' / '非标资产序号'
    本函数将实际存在的数据列映射到规范化的豁免键名 '变更日期' / '非标序号'。

    Args:
        row: 当前行（pd.Series）
        df_columns: DataFrame 列名列表

    Returns:
        dict，含 '变更日期' 与 '非标序号'（无可解析值时为空字符串）
    """
    def _pick(candidates):
        for c in candidates:
            if c in df_columns:
                v = row.get(c)
                if pd.isna(v):
                    return ''
                s = str(v).strip()
                return '' if s.lower() in ('nan', 'none', 'null') else s
        return ''

    def _norm_serial(v):
        """将非标序号归一化为整数字符串（1.0/1.00 → '1'）"""
        if not v:
            return v
        try:
            f = float(v)
            if f == int(f):
                return str(int(f))
            return v
        except (ValueError, TypeError):
            return v

    def _norm_date(v):
        """归一化日期为 YYYY-MM-DD（去除 Timestamp 时间部分）"""
        if not v:
            return v
        if hasattr(v, 'strftime'):
            try:
                return v.strftime('%Y-%m-%d')
            except Exception:
                return v
        if ' ' in v and '-' in v:
            return v.split(' ')[0]
        return v

    date_val = _norm_date(_pick(['变更日期', '非标统计日期']))
    serial_val = _norm_serial(_pick(['序号', '非标资产序号']))
    return {'变更日期': date_val, '非标序号': serial_val}


# ============================================================
# R_NON_001 变更类型非空检查（规范 §6.1.4）
# ============================================================

@register_check_rule(
    rule_id='R_NON_001',
    name='非标变更类型非空检查',
    description='导出数据中变更类型不允许为空；为空值时判定为异常数据并提示（规范 §6.1.4）',
    severity='critical',
    category='completeness',
    applicable_fields=['变更类型'],
)
def check_non_change_type_not_empty(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_001',
        rule_name='非标变更类型非空检查',
        severity='critical',
        category='completeness',
    )
    if '变更类型' not in df.columns:
        result.passed = True
        result.summary = {'note': '非时间段变动查询（无变更类型列），跳过'}
        return result

    # 产品全集语义（v1.3 不可丢产品）：无任何非标记录的产品，其非标字段（含变更类型）恒为空，
    # 属预期形态，不应判为异常。仅对「存在非标记录」的行校验变更类型非空。
    def _has_non_standard_data(row) -> bool:
        # 若投资状态为"投资非标资产"或任一非标标识字段非空，则视为存在非标记录
        if str(row.get('非标资产投资状态', '') or '').strip() == '投资非标资产':
            return True
        for c in ('非标统计日期', '非标资产序号', '项目代码', '项目名称',
                  '融资客户', '交易结构', '变动金额（万元）', '月末存续规模（万元）'):
            v = row.get(c)
            if v is None:
                continue
            try:
                if pd.isna(v):
                    continue
            except (ValueError, TypeError):
                pass
            s = str(v).strip()
            if s and s.lower() not in ('nan', 'none', 'nat', 'null'):
                return True
        return False

    col = df['变更类型']
    empty_mask = col.isna() | (col.astype(str).str.strip() == '')
    anomalies: List[AnomalyRecord] = []
    empty_idx = [i for i in df.index[empty_mask] if _has_non_standard_data(df.loc[i])]
    for idx in empty_idx:
        row = df.loc[idx]
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            register_code=str(row.get('登记编码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            anomaly_field='变更类型',
            original_value=str(row.get('变更类型', '')),
            expected_value='1=增加/2=减少/3=存续',
            anomaly_reason='变更类型为空值，判定为异常数据',
            rule_id='R_NON_001',
            severity='critical',
        ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': len(df),
        'empty_count': len(empty_idx),
        'anomaly_count': len(anomalies),
        'note': '仅对存在非标记录的行校验变更类型非空；无非标记录产品的空值属产品全集语义预期形态',
    }
    return result


# ============================================================
# R_NON_002 变更类型值域检查
# ============================================================

@register_check_rule(
    rule_id='R_NON_002',
    name='非标变更类型值域检查',
    description='变更类型必须为 1=增加/2=减少/3=存续（规范 §6.1.2，dict_type=change_type）',
    severity='medium',
    category='value_range',
    applicable_fields=['变更类型'],
)
def check_non_change_type_value_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_002',
        rule_name='非标变更类型值域检查',
        severity='medium',
        category='value_range',
    )
    if '变更类型' not in df.columns:
        result.passed = True
        result.summary = {'note': '无变更类型列，跳过'}
        return result

    col = df['变更类型']
    # 变更类型可能已翻译为中文（增加/减少/存续），也可能保留数字编码
    violations = []
    for idx, val in col.items():
        if pd.isna(val):
            continue
        s = str(val).strip()
        # 中文标签：必须是三种之一
        if s in ('增加', '减少', '存续'):
            continue
        # 数字编码：必须在 {1,2,3}
        numeric = _num_series(pd.Series([s]))[0]
        if pd.notna(numeric) and int(numeric) in VALID_CHANGE_TYPES:
            continue
        violations.append((idx, s))

    anomalies: List[AnomalyRecord] = []
    for idx, raw in violations:
        row = df.loc[idx]
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            register_code=str(row.get('登记编码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            anomaly_field='变更类型',
            original_value=raw,
            expected_value='1=增加/2=减少/3=存续',
            anomaly_reason=f'变更类型值 {raw} 超出合法值域',
            rule_id='R_NON_002',
            severity='medium',
        ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {'violation_count': len(anomalies)}
    return result


# ============================================================
# R_NON_003 序号正整数检查（规范 §6.1.1）
# ============================================================

@register_check_rule(
    rule_id='R_NON_003',
    name='非标资产序号正整数检查',
    description='非标资产序号必须为正整数（>=1，v1.4 对齐产品全集明细）',
    severity='medium',
    category='field_constraint',
    applicable_fields=['非标资产序号'],
)
def check_non_serial_number_positive(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_003',
        rule_name='非标资产序号正整数检查',
        severity='medium',
        category='field_constraint',
    )
    col = '非标资产序号'
    if col not in df.columns:
        result.passed = True
        result.summary = {'note': '无非标资产序号列，跳过'}
        return result

    numeric = _num_series(df[col])
    bad_mask = df[col].notna() & ((numeric.isna()) | (numeric < 1) | (numeric % 1 != 0))
    anomalies: List[AnomalyRecord] = []
    for idx in df.index[bad_mask.fillna(False)]:
        row = df.loc[idx]
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            register_code=str(row.get('登记编码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            anomaly_field=col,
            original_value=str(row.get(col, '')),
            expected_value='正整数（>=1）',
            anomaly_reason=f'非标资产序号值 {row.get(col)} 不是正整数',
            rule_id='R_NON_003',
            severity='medium',
        ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {'violation_count': len(anomalies)}
    return result


# ============================================================
# R_NON_004 资产收益率范围检查
# ============================================================

@register_check_rule(
    rule_id='R_NON_004',
    name='非标资产收益率范围检查',
    description='资产收益率（%）数据库已 ×100，应 >= 0（规范 §6.1.5/§6.2.2）',
    severity='medium',
    category='value_range',
    applicable_fields=['资产收益率（%）'],
)
def check_non_asset_return_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_004',
        rule_name='非标资产收益率范围检查',
        severity='medium',
        category='value_range',
    )
    col = '资产收益率（%）'
    if col not in df.columns:
        result.passed = True
        result.summary = {'note': '无资产收益率（%）列，跳过'}
        return result

    numeric = _num_series(df[col])
    bad_mask = df[col].notna() & (numeric < 0)
    anomalies: List[AnomalyRecord] = []
    for idx in df.index[bad_mask.fillna(False)]:
        row = df.loc[idx]
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            register_code=str(row.get('登记编码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            anomaly_field=col,
            original_value=str(row.get(col, '')),
            expected_value='>= 0',
            anomaly_reason=f'资产收益率 {row.get(col)} 为负值',
            rule_id='R_NON_004',
            severity='medium',
        ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {'violation_count': len(anomalies)}
    return result


# ============================================================
# R_NON_005 组合占比范围检查
# ============================================================

@register_check_rule(
    rule_id='R_NON_005',
    name='非标组合占比范围检查',
    description='组合占比（%）数据库已 ×100，应在 0-100（规范 §6.1.5/§6.2.2）',
    severity='medium',
    category='value_range',
    applicable_fields=['组合占比（%）'],
)
def check_non_proportion_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_005',
        rule_name='非标组合占比范围检查',
        severity='medium',
        category='value_range',
    )
    col = '组合占比（%）'
    if col not in df.columns:
        result.passed = True
        result.summary = {'note': '无组合占比（%）列，跳过'}
        return result

    numeric = _num_series(df[col])
    bad_mask = df[col].notna() & ((numeric > 100) | (numeric < 0))
    anomalies: List[AnomalyRecord] = []
    for idx in df.index[bad_mask.fillna(False)]:
        row = df.loc[idx]
        # v1.2 记录级复合豁免键：登记编码+销售代码+变更日期+非标序号 全命中才豁免
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            sub_product_id=str(row.get('子产品ID', '') or ''),
            register_code=str(row.get('登记编码', '') or ''),
            sales_code=str(row.get('发行机构销售代码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            sub_product_name=str(row.get('子产品名称', '') or ''),
            anomaly_field=col,
            original_value=str(row.get(col, '')),
            expected_value='0-100',
            anomaly_reason=f'组合占比 {row.get(col)} 超出 0-100 范围',
            rule_id='R_NON_005',
            severity='medium',
            extra=_build_non_record_extra(row, df.columns),
        ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {'violation_count': len(anomalies)}
    return result


# ============================================================
# R_NON_006 非标资产投资状态判定一致性检查（规范 §3.2）
# ============================================================

@register_check_rule(
    rule_id='R_NON_006',
    name='非标资产投资状态判定一致性检查',
    description='非标资产投资状态须与多条件判定结果一致（a/b/c 任一满足为投资，v1.3）',
    severity='medium',
    category='consistency',
    applicable_fields=['非标资产投资状态', '项目名称', '项目代码', '融资客户'],
)
def check_non_invest_status_consistency(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_006',
        rule_name='非标资产投资状态判定一致性检查',
        severity='medium',
        category='consistency',
    )
    if '非标资产投资状态' not in df.columns:
        result.passed = True
        result.summary = {'note': '缺少非标资产投资状态列，跳过'}
        return result

    # v1.3：判定基准切换为多条件 judge_non_invest_status（a/b/c 任一即投资）
    from export_non_standard_asset import judge_non_invest_status
    anomalies: List[AnomalyRecord] = []
    mismatches = 0
    for idx, row in df.iterrows():
        status = str(row.get('非标资产投资状态', '') or '').strip()
        expected = judge_non_invest_status(row.to_dict())
        if status != expected:
            mismatches += 1
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                register_code=str(row.get('登记编码', '') or ''),
                issuer=str(row.get('发行机构', '') or ''),
                product_name=str(row.get('母产品名称', '') or ''),
                anomaly_field='非标资产投资状态',
                original_value=status,
                expected_value=expected,
                anomaly_reason=f'多条件判定（a/b/c）应为"{expected}"，实际为"{status}"',
                rule_id='R_NON_006',
                severity='medium',
            ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {'mismatch_count': mismatches, 'judge_rule': 'judge_non_invest_status(a/b/c)'}
    return result


# ============================================================
# R_NON_007 存续规模值范围检查（v1.2 拆分口径，A.4 规范）
# ============================================================
# v1.2 拆分口径（用户确认 A.4）：
#   - 月末存续规模（万元）= 存量，< 0 → 底层数据逻辑错误（严重）；> 0 → 有效投资记录；= 0 → 未投资
#   - 较上月变动规模（万元）= 流量差值，正负均合法（负值=较上月下降），不参与本下界断言
# 说明：本规则仅校验「存量」字段的负值异常，与 A.4 第三级校验对齐。

@register_check_rule(
    rule_id='R_NON_007',
    name='非标存续规模值范围检查',
    description=(
        '月末存续规模（万元）为存量，应 >= 0：<0 判定为底层数据逻辑错误（规范 §6.2.1/a4）；'
        '较上月变动规模（万元）为流量差值，正负均合法，不参与下界断言（A.4）'
    ),
    severity='critical',
    category='value_range',
    applicable_fields=['月末存续规模（万元）', '较上月变动规模（万元）'],
)
def check_non_scale_amount_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_007',
        rule_name='非标存续规模值范围检查',
        severity='critical',
        category='value_range',
    )
    # 仅校验「存续规模」存量下界；「变动规模」为流量差值，正负均合法（A.4）
    balance_col = '月末存续规模（万元）'
    if balance_col not in df.columns:
        result.passed = True
        result.summary = {'note': '无月末存续规模（万元）列，跳过'}
        return result

    numeric = _num_series(df[balance_col])
    bad_mask = df[balance_col].notna() & (numeric < 0)
    anomalies: List[AnomalyRecord] = []
    for idx in df.index[bad_mask.fillna(False)]:
        row = df.loc[idx]
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            register_code=str(row.get('登记编码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('产品名称', '') or row.get('母产品名称', '') or ''),
            anomaly_field=balance_col,
            original_value=str(row.get(balance_col, '')),
            expected_value='>= 0（存量，负值=数据逻辑错误）',
            anomaly_reason=f'存续规模值 {row.get(balance_col)} 为负值，判定为底层数据逻辑错误（A.4）',
            rule_id='R_NON_007',
            severity='critical',
        ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {'violation_count': len(anomalies), 'rule_scope': '存量下界校验'}
    return result


# ============================================================
# R_NON_008 非标规模值非数字类型校验（v1.2 新增，A.4 第二级）
# ============================================================
# 规则：规模值不为空时必须为数值类型；非数字类型 → 底层数据逻辑错误 → 数据核对请求（A.4）


@register_check_rule(
    rule_id='R_NON_008',
    name='非标规模值非数字类型校验',
    description=(
        '月末存续规模（万元）/较上月变动规模（万元）非空值必须为数值类型；'
        '非数字类型值判定为底层数据逻辑错误，触发数据核对请求（A.4 第二级）'
    ),
    severity='critical',
    category='format',
    applicable_fields=['月末存续规模（万元）', '较上月变动规模（万元）'],
)
def check_non_scale_amount_non_numeric(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    result = CheckResult(
        rule_id='R_NON_008',
        rule_name='非标规模值非数字类型校验',
        severity='critical',
        category='format',
    )
    targets = ['月末存续规模（万元）', '较上月变动规模（万元）']
    present = [c for c in targets if c in df.columns]
    if not present:
        result.passed = True
        result.summary = {'note': '无规模字段列，跳过'}
        return result

    anomalies: List[AnomalyRecord] = []
    for col in present:
        for idx, val in df[col].items():
            if pd.isna(val):
                continue
            s = str(val).strip()
            if s == '':
                continue
            # 允许数值（int/float）与数值字符串；其余非空文本判定为非数字类型
            if isinstance(val, (int, float)):
                continue
            try:
                float(s)
                continue
            except (ValueError, TypeError):
                pass
            row = df.loc[idx]
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                register_code=str(row.get('登记编码', '') or ''),
                issuer=str(row.get('发行机构', '') or ''),
                product_name=str(row.get('产品名称', '') or row.get('母产品名称', '') or ''),
                anomaly_field=col,
                original_value=str(val),
                expected_value='数值类型（数字）',
                anomaly_reason=f'规模值 {val} 为非数字类型，判定为底层数据逻辑错误（A.4 第二级），触发数据核对请求',
                rule_id='R_NON_008',
                severity='critical',
            ))
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'violation_count': len(anomalies),
        'rule_scope': '非空规模值必须为数值类型（A.4 第二级）',
    }
    return result
