#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
new_share_rule - 「新增份额」相关检查规则

版本: v1.1
创建日期: 2026-09-14
最后更新: 2026-09-15

规则清单：
  R092 新增份额成立日期一致性检查（2026-09-14 新增）
  R094 「是否为新增份额」与「是否初始份额」互斥检查（2026-09-15 新增）

R092 背景（业务口径）：
  「新增份额」= 该份额（发行机构销售代码）的实际成立日期与**母产品实际成立日期**
  不一致的份额（即产品成立后开放期追加发行的份额）；一致则为非新增份额。
  派生字段「是否为新增份额」由共享函数
  `basic_info_fields.derive_new_share_flag()` 生成，「母产品实际成立日期」为配套基准列，
  二者仅随**子产品维度**的基础信息字段集一并导出。

检查规则（用户确认 2026-09-14）：
- 触发条件：导出结果同时含「产品实际成立日期」（子产品）与「母产品实际成立日期」，
  且为子产品维度（或未标注维度）。
- 判定：
  ① 子产品实际成立日期 **小于** 母产品实际成立日期 → 异常。
     逻辑上份额成立不应早于母产品成立，属**底层数据错误**（critical），需检查底层数据。
  ② 母产品实际成立日期 / 子产品实际成立日期 **任一缺失** → 异常。
     无法判定新增份额（导出列"是否为新增份额"为空），属**底层数据问题**（critical），
     需检查底层数据。
- 严重等级：critical。
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    CheckResult,
    AnomalyRecord,
    CheckContext,
)

__version__ = '1.1.0'

_SUB_DATE_FIELD = '产品实际成立日期'
_PROD_DATE_FIELD = '母产品实际成立日期'
_FLAG_FIELD = '是否为新增份额'


def _is_sub_dimension(context: CheckContext) -> bool:
    """判断当前导出是否为子产品维度（未标注维度时视为子产品维度）"""
    scope = getattr(context, 'product_scope', None) or {}
    dimension = scope.get('dimension')
    if not dimension:
        return True
    return str(dimension).lower() != 'product'


@register_check_rule(
    rule_id='R092',
    name='新增份额成立日期一致性检查',
    description=('子产品实际成立日期不得早于母产品实际成立日期（底层数据错误）；'
                 '母/子产品实际成立日期任一缺失时无法判定新增份额（底层数据问题），'
                 '须检查底层数据；'
                 '日期齐全时「是否为新增份额」必须与派生口径一致'
                 '（子==母 → 否；子!=母 → 是），为空或取值不符视为导出侧派生缺陷'),
    severity='critical',
    category='consistency',
    applicable_fields=[_SUB_DATE_FIELD, _PROD_DATE_FIELD, _FLAG_FIELD],
)
def check_new_share_establish_date_consistency(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """新增份额成立日期一致性检查（R092）

    判定：
      - 子产品实际成立日期 < 母产品实际成立日期 → 异常（底层数据错误）
      - 母/子产品实际成立日期任一缺失 → 异常（底层数据问题；此时「是否为新增份额」为空）
      - 日期齐全但「是否为新增份额」为空或与派生口径不符 → 异常
        （2026-09-15 加固：可捕获导出侧派生列索引错位缺陷）
    """
    result = CheckResult(
        rule_id='R092',
        rule_name='新增份额成立日期一致性检查',
        severity='critical',
        category='consistency',
    )

    if df is None or df.empty:
        result.passed = True
        result.summary = {'message': '数据为空，跳过检查'}
        return result

    if _SUB_DATE_FIELD not in df.columns or _PROD_DATE_FIELD not in df.columns:
        result.passed = True
        result.summary = {
            'message': f'导出结果不含「{_SUB_DATE_FIELD}」/「{_PROD_DATE_FIELD}」，'
                       f'非子产品维度基础信息导出，跳过检查',
        }
        return result

    if not _is_sub_dimension(context):
        result.passed = True
        result.summary = {'message': '非子产品维度导出，跳过检查'}
        return result

    sub_dates = pd.to_datetime(df[_SUB_DATE_FIELD], errors='coerce')
    prod_dates = pd.to_datetime(df[_PROD_DATE_FIELD], errors='coerce')
    missing_mask = sub_dates.isna() | prod_dates.isna()
    earlier_mask = (~missing_mask) & (sub_dates < prod_dates)

    # 2026-09-15 加固：日期齐全时，派生列必须与口径一致（子==母 → 否；子!=母 → 是）。
    #   背景：导出侧曾出现「日期齐全但派生列为空 / 取值错位」的缺陷
    #   （mysql_query_basic_info 把稠密索引 Series 按标签赋给稀疏索引 DataFrame 导致），
    #   原断言只覆盖"日期缺失"，无法捕获该缺陷，故补充本断言。
    def _normalize_flag(value) -> str:
        if value is None:
            return ''
        try:
            if pd.isna(value):
                return ''
        except (TypeError, ValueError):
            pass
        return str(value).strip()

    if _FLAG_FIELD in df.columns:
        flag_norm = df[_FLAG_FIELD].map(_normalize_flag)
    else:
        flag_norm = pd.Series('', index=df.index, dtype=object)
    expected_flag = pd.Series('', index=df.index, dtype=object)
    expected_flag[(~missing_mask) & (sub_dates == prod_dates)] = '否'
    expected_flag[(~missing_mask) & (sub_dates != prod_dates)] = '是'
    mismatch_mask = (~missing_mask) & (~earlier_mask) & (flag_norm != expected_flag)

    def _fmt(v) -> str:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return ''
        return str(v)

    anomalies: List[AnomalyRecord] = []
    for idx in df.index:
        is_earlier = bool(earlier_mask.loc[idx]) if idx in earlier_mask.index else False
        is_missing = bool(missing_mask.loc[idx]) if idx in missing_mask.index else False
        is_mismatch = bool(mismatch_mask.loc[idx]) if idx in mismatch_mask.index else False
        if not (is_earlier or is_missing or is_mismatch):
            continue

        row = df.loc[idx]
        if is_earlier:
            expected = f'≥ {_fmt(row.get(_PROD_DATE_FIELD))}（不早于母产品实际成立日期）'
            reason = (
                f'子产品实际成立日期（{_fmt(row.get(_SUB_DATE_FIELD))}）早于母产品实际成立日期'
                f'（{_fmt(row.get(_PROD_DATE_FIELD))}），属底层数据错误，需检查底层数据'
            )
        elif is_missing:
            missing_side = []
            if pd.isna(sub_dates.loc[idx]):
                missing_side.append('子产品实际成立日期')
            if pd.isna(prod_dates.loc[idx]):
                missing_side.append('母产品实际成立日期')
            expected = '母产品/子产品实际成立日期均非空'
            reason = (
                f'{"、".join(missing_side)}缺失，无法判定「是否为新增份额」，'
                f'属底层数据问题，需检查底层数据'
            )
        else:
            expected = expected_flag.loc[idx]
            got = _normalize_flag(row.get(_FLAG_FIELD))
            reason = (
                f'子/母产品实际成立日期均齐全（子 {_fmt(row.get(_SUB_DATE_FIELD))} / '
                f'母 {_fmt(row.get(_PROD_DATE_FIELD))}），但「{_FLAG_FIELD}」'
                f'{"为空" if got == "" else f"为「{got}」"}，与派生口径（应为「{expected}」）不符，'
                f'属导出侧派生缺陷或底层数据问题，需检查'
            )

        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '') or ''),
            sub_product_id=str(row.get('子产品ID', '') or ''),
            register_code=str(row.get('登记编码', '') or ''),
            sales_code=str(row.get('发行机构销售代码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            sub_product_name=str(row.get('子产品名称', '') or ''),
            anomaly_field=_FLAG_FIELD,
            original_value=_fmt(row.get(_FLAG_FIELD)),
            expected_value=expected,
            anomaly_reason=reason,
            rule_id='R092',
            severity='critical',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total': int(df.shape[0]),
        'earlier_than_product_count': int(earlier_mask.sum()),
        'missing_date_count': int(missing_mask.sum()),
        'flag_mismatch_count': int(mismatch_mask.sum()),
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R094 「是否为新增份额」与「是否初始份额」互斥检查（新增，2026-09-15）
#   业务约束（业务方确认 2026-09-15）：
#     「是否为新增份额」与「是否初始份额」**理论上不能同时为「是」**。
#     正常情形：初始份额 = 产品成立时最早发行的份额，故它不是新增份额。
#     少数例外：最早成立的份额提前结束时，"初始份额"标记会**转移**到当前
#     仍存续且存续时间最长的份额上 —— 该份额可能同时被标为新增份额与初始份额，
#     属经人工核实的正常情形（由豁免名单覆盖，见豁免登记表）。
#   故本规则对"同时为是"报**待核对**级异常，提示核对底层数据；
#   已核实无误的可加入 `R094_豁免名单.xlsx`。
# ============================================================

_NEW_SHARE_FLAG = '是否为新增份额'
_INITIAL_SHARE_FLAG = '是否初始份额'

# 判定为「是」的取值（含布尔/数值/字符串形态）
_TRUE_FLAG_VALUES = {'是', '1', '1.0', 'true', 'True', 'yes', 'Yes', 'Y', 'y'}


def _is_yes(value) -> bool:
    """判断标记字段取值是否为「是」（兼容 是/1/True 等形态）"""
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return int(value) == 1
    return str(value).strip() in _TRUE_FLAG_VALUES


@register_check_rule(
    rule_id='R094',
    name='新增份额与初始份额互斥检查',
    description=('「是否为新增份额」与「是否初始份额」不应同时为「是」；'
                 '同时为「是」属底层数据存疑，需核对底层数据'
                 '（例外：最早份额提前结束、初始份额标记转移至存续最久份额，'
                 '经人工核实者走豁免名单）'),
    severity='medium',
    category='consistency',
    applicable_fields=['是否为新增份额', '是否初始份额'],
)
def check_new_share_vs_initial_share_mutex(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """「是否为新增份额」与「是否初始份额」互斥检查（R094）

    判定：
      - 仅当两列均存在时触发（「是否为新增份额」仅子产品维度派生，缺列即不适用）；
      - 两列同时为「是」→ 异常（底层数据存疑，需核对底层数据）。
    """
    result = CheckResult(
        rule_id='R094',
        rule_name='新增份额与初始份额互斥检查',
        severity='medium',
        category='consistency',
    )

    if _NEW_SHARE_FLAG not in df.columns or _INITIAL_SHARE_FLAG not in df.columns:
        result.passed = True
        result.summary = {
            'message': f'导出结果不含「{_NEW_SHARE_FLAG}」/「{_INITIAL_SHARE_FLAG}」，'
                       f'跳过检查',
        }
        return result

    anomalies: List[AnomalyRecord] = []
    for _, row in df.iterrows():
        if not (_is_yes(row.get(_NEW_SHARE_FLAG))
                and _is_yes(row.get(_INITIAL_SHARE_FLAG))):
            continue
        anomalies.append(AnomalyRecord(
            product_id=str(row.get('产品ID', '') or ''),
            sub_product_id=str(row.get('子产品ID', '') or ''),
            register_code=str(row.get('登记编码', '') or ''),
            sales_code=str(row.get('发行机构销售代码', '') or ''),
            issuer=str(row.get('发行机构', '') or ''),
            product_name=str(row.get('母产品名称', '') or ''),
            sub_product_name=str(row.get('子产品名称', '') or ''),
            anomaly_field=f'{_NEW_SHARE_FLAG} + {_INITIAL_SHARE_FLAG}',
            original_value=f'{_NEW_SHARE_FLAG}=是；{_INITIAL_SHARE_FLAG}=是',
            expected_value='两字段不应同时为「是」',
            anomaly_reason=(
                '「是否为新增份额」与「是否初始份额」同时为「是」；'
                '正常情形下初始份额非新增份额，二者互斥。'
                '若为"最早份额提前结束、初始份额标记转移至存续最久份额"的情形，'
                '核实无误后可加入 R094 豁免名单；否则属底层数据存疑，需核对底层数据'
            ),
            rule_id='R094',
            severity='medium',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total': int(df.shape[0]),
        'mutex_violation_count': len(anomalies),
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result
