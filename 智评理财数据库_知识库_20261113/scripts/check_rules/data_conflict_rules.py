#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
data_conflict_rules - 数据冲突类检查规则

版本: v1.0
创建日期: 2026-07-19

规则清单：
  R025 募集失败与净值数据冲突检查
    - 实际募集情况说明=募集失败（字典值5）时
    - 若同时存在净值数据（单位净值/最新单位净值非空且>0）
    - 属于底层数据重度错误
    - 建议修正为"未找到成立公告"（字典值4）

  R026 登记编码与募集方式冲突检查
    - 登记编码为空 → 允许募集方式为空
    - 登记编码含字母A → 募集方式只能为"私募"，否则重度错误
    - 登记编码不含字母A → 募集方式只能为"公募"，否则重度错误

依据：用户定义的业务约束规则（重度错误：底层数据矛盾）
"""

import math
from typing import List, Optional

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.0.0'


# 实际募集情况披露说明的字典值
RAISING_STATEMENT_DICT = {
    1: '未成立',
    2: '有公告有数据',
    3: '有公告无数据',
    4: '未找到成立公告',
    5: '募集失败',
}

# 募集失败对应的字典值
RAISING_FAILED_VALUE = 5
# 建议修正为"未找到成立公告"
SUGGESTED_FIX_VALUE = 4

# 净值字段候选列表（按优先级匹配）
NET_WORTH_FIELDS = [
    '单位净值',
    '最新单位净值',
    '最新净值',
    'net_worth',
    'latest_net_worth',
    'recent_net_worth',
]

# 净值日期字段候选列表
NET_WORTH_DATE_FIELDS = [
    '净值日期',
    '最新净值日期',
    'net_worth_date',
    'latest_net_worth_date',
    'recent_net_worth_date',
]


@register_check_rule(
    rule_id='R025',
    name='募集失败与净值数据冲突检查',
    description='实际募集情况说明=募集失败时，不得存在净值数据（重度错误：底层数据矛盾）',
    severity='critical',
    category='data_conflict',
    applicable_fields=['实际募集情况披露说明', '实际募集情况说明'],
)
def check_raising_failed_with_net_worth(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """募集失败与净值数据冲突检查

    判定规则：
      - 实际募集情况披露说明 = 募集失败（字典值5）
      - 净值数据存在（单位净值/最新单位净值 非空且>0）
      - 触发条件：同时满足以上两条

    错误等级：critical（重度错误：底层数据矛盾）
    修正建议：将"实际募集情况披露说明"改为"未找到成立公告"（字典值4）
    """
    result = CheckResult(
        rule_id='R025',
        rule_name='募集失败与净值数据冲突检查',
        severity='critical',
        category='data_conflict',
    )

    # 定位实际募集情况说明字段
    raising_field = _find_column(df, ['实际募集情况披露说明', '实际募集情况说明',
                                       'actual_raising_statement'])
    if not raising_field:
        result.passed = True
        result.summary = {'message': '字段 实际募集情况披露说明 不存在，跳过检查'}
        return result

    # 定位净值字段（可能多个）
    net_worth_field = _find_column(df, NET_WORTH_FIELDS)
    net_worth_date_field = _find_column(df, NET_WORTH_DATE_FIELDS)

    if not net_worth_field:
        result.passed = True
        result.summary = {
            'message': f'净值字段不存在（候选：{NET_WORTH_FIELDS}），跳过检查',
            'raising_field': raising_field,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    stats = {
        'total_raising_failed': 0,
        'with_net_worth': 0,
        'conflict_count': 0,
    }

    for idx, row in df.iterrows():
        raising_val = row.get(raising_field)
        if pd.isna(raising_val):
            continue

        # 解析募集情况说明的字典值（支持数字和中文两种形式）
        raising_int = _parse_raising_value(raising_val)
        if raising_int != RAISING_FAILED_VALUE:
            continue

        stats['total_raising_failed'] += 1

        # 检查净值数据是否存在
        net_worth_val = row.get(net_worth_field)
        net_worth_date_val = row.get(net_worth_date_field) if net_worth_date_field else None

        has_net_worth = _has_valid_net_worth(net_worth_val, net_worth_date_val)
        if not has_net_worth:
            continue

        stats['with_net_worth'] += 1
        stats['conflict_count'] += 1

        # 构建异常记录（critical：重度错误）
        reason = (
            f'实际募集情况说明="募集失败"，但同时存在净值数据'
            f'（{net_worth_field}={net_worth_val}）'
            f'，属于底层数据矛盾'
        )
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '')),
            sales_code=str(row.get('发行机构销售代码', '') or ''),
            sub_product_id=str(row.get('子产品ID', '')),
            register_code=str(row.get('登记编码', '')),
            issuer=str(row.get('发行机构', '')),
            product_name=str(row.get('母产品名称', '')),
            sub_product_name=str(row.get('子产品名称', '')),
            anomaly_field=f'{raising_field} + {net_worth_field}',
            original_value=f'募集说明={raising_val}; 净值={net_worth_val}',
            expected_value=f'募集说明="未找到成立公告"（字典值{SUGGESTED_FIX_VALUE}）; 净值=空',
            anomaly_reason=reason,
            rule_id='R025',
            severity='critical',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'raising_field': raising_field,
        'net_worth_field': net_worth_field,
        'net_worth_date_field': net_worth_date_field or '(无)',
        'total_raising_failed': stats['total_raising_failed'],
        'with_net_worth': stats['with_net_worth'],
        'conflict_count': stats['conflict_count'],
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
        'suggested_fix': (
            f'将"实际募集情况披露说明"改为"未找到成立公告"（字典值{SUGGESTED_FIX_VALUE}）'
        ),
    }
    return result


def _find_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """在 DataFrame 列中查找第一个存在的候选列名"""
    for col in candidates:
        if col in df.columns:
            return col
    return None


def _parse_raising_value(val) -> Optional[int]:
    """解析实际募集情况说明的字典值

    支持以下形式：
      - 数字：5
      - 字符串数字："5"
      - 中文："募集失败"
    """
    if pd.isna(val):
        return None
    val_str = str(val).strip()
    # 尝试转为数字
    try:
        return int(val_str)
    except (ValueError, TypeError):
        pass
    # 通过中文反向查找字典值
    for k, v in RAISING_STATEMENT_DICT.items():
        if v == val_str:
            return k
    return None


def _has_valid_net_worth(net_worth_val, net_worth_date_val) -> bool:
    """判断净值数据是否有效（非空且>0）

    Args:
        net_worth_val: 净值字段值
        net_worth_date_val: 净值日期字段值（可选，进一步佐证）

    Returns:
        True 表示存在有效净值数据
    """
    if pd.isna(net_worth_val) or net_worth_val is None:
        return False
    val_str = str(net_worth_val).strip()
    if val_str == '' or val_str.lower() in ('nan', 'none', 'null'):
        return False
    try:
        f = float(net_worth_val)
        if math.isnan(f):
            return False
        # 净值 > 0 才算有效（=0 通常是初始未填值）
        if f > 0:
            return True
    except (ValueError, TypeError):
        # 非数值但非空（如文字"无"），视为无效
        return False
    return False


# ============================================================
# R026 登记编码与募集方式冲突检查
# ============================================================

# 募集方式候选列表
RAISING_TYPE_PUBLIC = '公募'
RAISING_TYPE_PRIVATE = '私募'


@register_check_rule(
    rule_id='R026',
    name='登记编码与募集方式冲突检查',
    # v2.1.18 调整：提示底层数据库 raising_type 是数字 1/2，导出时已通过字典翻译转为中文
    description='登记编码含字母A对应私募、不含A对应公募；冲突时为底层数据重度错误。注：底层数据库 raising_type 是数字 1/2，v2.1.18 字典翻译已修复导出显示。',
    severity='critical',
    category='data_conflict',
    applicable_fields=['登记编码', '募集方式'],
)
def check_register_code_with_raising_type(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """登记编码与募集方式冲突检查

    判定规则：
      1. 登记编码为空 → 允许募集方式为空（不触发）
      2. 登记编码含字母A → 募集方式只能为"私募"，否则为重度错误
      3. 登记编码不含字母A → 募集方式只能为"公募"，否则为重度错误

    错误等级：critical（重度错误：底层数据矛盾）
    修正建议：根据登记编码调整募集方式
    """
    result = CheckResult(
        rule_id='R026',
        rule_name='登记编码与募集方式冲突检查',
        severity='critical',
        category='data_conflict',
    )

    register_field = _find_column(df, ['登记编码', 'register_code', 'registerCode'])
    raising_field = _find_column(df, ['募集方式', 'raising_type', 'raisingType'])

    if not register_field:
        result.passed = True
        result.summary = {'message': '字段 登记编码 不存在，跳过检查'}
        return result
    if not raising_field:
        result.passed = True
        result.summary = {
            'message': f'字段 募集方式 不存在（{register_field}存在），跳过检查',
            'register_field': register_field,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    stats = {
        'total': 0,
        'register_empty': 0,
        'contains_A': 0,
        'not_contains_A': 0,
        'conflict_count': 0,
    }

    for idx, row in df.iterrows():
        register_val = row.get(register_field)
        raising_val = row.get(raising_field)
        stats['total'] += 1

        # 1. 登记编码为空 → 允许募集方式为空
        register_str = str(register_val).strip() if not pd.isna(register_val) else ''
        if not register_str or register_str.lower() in ('nan', 'none', 'null'):
            stats['register_empty'] += 1
            continue

        # 2. 登记编码含字母A → 募集方式只能为"私募"
        if 'A' in register_str.upper():
            stats['contains_A'] += 1
            expected = RAISING_TYPE_PRIVATE
        else:
            # 3. 登记编码不含字母A → 募集方式只能为"公募"
            stats['not_contains_A'] += 1
            expected = RAISING_TYPE_PUBLIC

        # 募集方式为空也视为冲突（应填未填）
        raising_str = str(raising_val).strip() if not pd.isna(raising_val) else ''
        if not raising_str or raising_str.lower() in ('nan', 'none', 'null'):
            raising_str = '空'

        if raising_str != expected:
            stats['conflict_count'] += 1
            has_A = 'A' in register_str.upper()
            reason = (
                f'登记编码"{register_str}"'
                f'{"含字母A" if has_A else "不含字母A"}，'
                f'对应募集方式应为"{expected}"，但实际为"{raising_str}"，'
                f'属于底层数据矛盾'
            )
            anomalies.append(AnomalyRecord(
                product_id=str(row.get('产品ID', '')),
                sales_code=str(row.get('发行机构销售代码', '') or ''),
                sub_product_id=str(row.get('子产品ID', '')),
                register_code=str(register_val),
                issuer=str(row.get('发行机构', '')),
                product_name=str(row.get('母产品名称', '')),
                sub_product_name=str(row.get('子产品名称', '')),
                anomaly_field=f'{register_field} + {raising_field}',
                original_value=f'登记编码={register_str}; 募集方式={raising_str}',
                expected_value=f'募集方式={expected}',
                anomaly_reason=reason,
                rule_id='R026',
                severity='critical',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'register_field': register_field,
        'raising_field': raising_field,
        'total': stats['total'],
        'register_empty': stats['register_empty'],
        'contains_A': stats['contains_A'],
        'not_contains_A': stats['not_contains_A'],
        'conflict_count': stats['conflict_count'],
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
        'suggested_fix': '根据登记编码是否含字母A调整募集方式（含A→私募；不含A→公募）',
    }
    return result
