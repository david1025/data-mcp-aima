#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
daily_evaluation_rules - 每日评价结果主题专项检查规则

版本: v1.0
创建日期: 2026-08-21

规则清单（§4.9 每日评价结果检查机制，用户确认 2026-08-21）：
  R_DE_BEAT_RATE_RANGE  击败比率（%）值域检查：ES 原始值即 0-100 百分数（导出前置校验，
                        2026-09-26 起不再 ×100），导出后列（含"（%）"后缀）值域 0-100（含 0/100 边界）
  R_DE_BEAT_RATE_TYPE   击败比率列数值类型检查：非空值必须可转为数值（允许空值）
  R_DE_COLUMN_ORDER     导出列序检查：基本信息 → 同类产品类型 → 同类同期限产品类型
                        → 每日评价其他信息 → XX评分 → XX同类击败比率（评分后紧跟对应击败）

依据：《每日评价结果导出底层逻辑.md》§4.2/§4.7.2/§4.9
"""

from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.0.0'


def _load_fields_module():
    """延迟加载 daily_evaluation_fields（避免模块加载时序问题）

    data_check_analyzer 运行时 scripts 目录已在 sys.path；导入失败时返回 None，
    由各规则函数做降级处理（标记不适用/跳过）。
    """
    try:
        from daily_evaluation_fields import (
            is_beat_rate_cn_column, is_score_field,
            OUTPUT_BASIC_ORDER, OUTPUT_ES_ANCHOR_ORDER, MYSQL_BASIC_FIELDS,
            SCORE_PAIR_ORDER, SCORE_PAIR_OPTIONS, FIELD_CN,
        )
        return dict(
            is_beat_rate_cn_column=is_beat_rate_cn_column,
            is_score_field=is_score_field,
            OUTPUT_BASIC_ORDER=OUTPUT_BASIC_ORDER,
            OUTPUT_ES_ANCHOR_ORDER=OUTPUT_ES_ANCHOR_ORDER,
            MYSQL_BASIC_FIELDS=MYSQL_BASIC_FIELDS,
            SCORE_PAIR_ORDER=SCORE_PAIR_ORDER,
            SCORE_PAIR_OPTIONS=SCORE_PAIR_OPTIONS,
            FIELD_CN=FIELD_CN,
        )
    except Exception:
        return None


def _list_beat_rate_cols(df: pd.DataFrame, fields_mod: dict) -> List[str]:
    """识别 df 中的击败比率列（含（%）后缀 / 击败比率 / 跑赢比率，非评分列）"""
    is_beat = fields_mod['is_beat_rate_cn_column']
    return [c for c in df.columns if is_beat(str(c))]


# ============================================================
# R_DE_BEAT_RATE_RANGE 击败比率（%）值域检查
# ============================================================

@register_check_rule(
    rule_id='R_DE_BEAT_RATE_RANGE',
    name='击败比率（%）值域检查',
    description='击败比率导出后（含（%）后缀）值域应在 0-100（含边界）（§4.9）',
    severity='medium',
    category='value_range',
)
def check_beat_rate_range(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查击败比率列值域

    判定规则：
      - 击败比率列（含"（%）"后缀或含"击败比率"/"跑赢比率"且非评分列）非空值
        应在 0-100 范围（含 0 与 100 两个边界值）
      - 越界值（<0 或 >100）标记异常
    """
    result = CheckResult(
        rule_id='R_DE_BEAT_RATE_RANGE',
        rule_name='击败比率（%）值域检查',
        severity='medium',
        category='value_range',
    )
    fields_mod = _load_fields_module()
    if fields_mod is None:
        result.summary = {'skipped': True, 'reason': 'daily_evaluation_fields 导入失败'}
        return result

    # v1.2 修复（非标资产复盘）：仅对真正含"击败比率"/"跑赢比率"关键词的列执行。
    #   原 is_beat_rate_cn_column 对所有以"（%）"结尾的列均判定为击败比率列，
    #   导致非标资产导出中的「组合占比（%）」「资产收益率（%）」被误判为击败比率列。
    #   用关键词门控确保仅每日评价主题（含击败比率列）才会触发本检查。
    _raw_beat_cols = _list_beat_rate_cols(df, fields_mod)
    beat_cols = [
        c for c in _raw_beat_cols
        if ('击败比率' in str(c)) or ('跑赢比率' in str(c))
    ]
    if not beat_cols:
        result.passed = True
        result.summary = {'note': '当前导出不含击败比率列（含"击败比率"/"跑赢比率"关键词），跳过'}
        return result

    anomalies: List[AnomalyRecord] = []
    stats = {}

    for field in beat_cols:
        non_null = df[field].dropna()
        if len(non_null) == 0:
            continue
        numeric_vals = pd.to_numeric(non_null, errors='coerce').dropna()
        if len(numeric_vals) == 0:
            continue
        out_of_range = numeric_vals[
            (numeric_vals < 0) | (numeric_vals > 100)
        ]
        stats[field] = {
            'total': len(numeric_vals),
            'out_of_range': int(len(out_of_range)),
            'min': float(numeric_vals.min()),
            'max': float(numeric_vals.max()),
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
                expected_value='0-100（含 0/100 边界）',
                anomaly_reason=f'击败比率值 {row[field]} 超出 0-100 范围（§4.9）',
                rule_id='R_DE_BEAT_RATE_RANGE',
                severity='medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'beat_rate_fields': beat_cols,
        'field_stats': stats,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R_DE_BEAT_RATE_TYPE 击败比率列数值类型检查
# ============================================================

@register_check_rule(
    rule_id='R_DE_BEAT_RATE_TYPE',
    name='击败比率列数值类型检查',
    description='击败比率（%）列非空值必须为数值格式，允许空值（§4.9）',
    severity='medium',
    category='value_range',
)
def check_beat_rate_numeric_type(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查击败比率列数值类型

    判定规则：
      - 击败比率列允许空值（None/NaN）
      - 非空值必须可转为数值类型（字符串型数值标记为潜在异常）
    """
    result = CheckResult(
        rule_id='R_DE_BEAT_RATE_TYPE',
        rule_name='击败比率列数值类型检查',
        severity='medium',
        category='value_range',
    )
    fields_mod = _load_fields_module()
    if fields_mod is None:
        result.summary = {'skipped': True, 'reason': 'daily_evaluation_fields 导入失败'}
        return result

    # v1.2 修复（非标资产复盘）：与 R_DE_BEAT_RATE_RANGE 一致，仅对真正含
    #   "击败比率"/"跑赢比率"关键词的列执行，避免非标导出百分比列被误判。
    _raw_beat_cols = _list_beat_rate_cols(df, fields_mod)
    beat_cols = [
        c for c in _raw_beat_cols
        if ('击败比率' in str(c)) or ('跑赢比率' in str(c))
    ]
    if not beat_cols:
        result.passed = True
        result.summary = {'note': '当前导出不含击败比率列，跳过'}
        return result

    anomalies: List[AnomalyRecord] = []
    stats = {}

    for field in beat_cols:
        non_null = df[field].dropna()
        if len(non_null) == 0:
            stats[field] = {'total': 0, 'non_numeric': 0, 'all_null': True}
            continue
        converted = pd.to_numeric(non_null, errors='coerce')
        failed_mask = converted.isna() & non_null.notna()
        failed_count = int(failed_mask.sum())
        stats[field] = {
            'total': len(non_null),
            'non_numeric': failed_count,
            'all_null': False,
        }
        if failed_count > 0:
            failed_rows = non_null[failed_mask].head(5)
            for idx, val in failed_rows.items():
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
                    original_value=val,
                    expected_value='数值类型（允许空值）',
                    anomaly_reason=f'击败比率值 "{val}" 无法转为数值类型（§4.9）',
                    rule_id='R_DE_BEAT_RATE_TYPE',
                    severity='medium',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'beat_rate_fields': beat_cols,
        'field_stats': stats,
        'total_anomalies': len(anomalies),
    }
    return result


# ============================================================
# R_DE_COLUMN_ORDER 导出列序检查
# ============================================================

@register_check_rule(
    rule_id='R_DE_COLUMN_ORDER',
    name='导出列序检查',
    description='列序：基本信息 → 同类产品类型 → 同类同期限产品类型 → 其他信息 → XX评分 → XX同类击败比率（§4.2/§4.7.2）',
    severity='medium',
    category='consistency',
)
def check_column_order(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查导出列序是否符合固定顺序

    判定规则（§4.2 字段顺序 + §4.7.2 评分组合字段顺序）：
      1. 基本信息段（OUTPUT_BASIC_ORDER + MYSQL_BASIC_FIELDS）内部相对顺序；
      2. "同类产品类型" 必须在 "同类同期限产品类型" 之前（两者都存在时）；
      3. 同类锚点列必须在所有评分/击败比率列之前；
      4. 评分组合配对：评分组合字段（如"收益预测模型评分"）后必须**紧跟**
         其"同类击败比率（%）"列（如"收益预测模型评分同类跑赢比率（%）"）。
    """
    result = CheckResult(
        rule_id='R_DE_COLUMN_ORDER',
        rule_name='导出列序检查',
        severity='medium',
        category='consistency',
    )
    fields_mod = _load_fields_module()
    if fields_mod is None:
        result.summary = {'skipped': True, 'reason': 'daily_evaluation_fields 导入失败'}
        return result

    # v1.2 修复（非标资产复盘）：本规则仅适用于每日评价结果导出（含击败比率/评分/锚点列）。
    #   非标资产等其它主题导出不含每日评价专属列，直接判为不适用，避免列序误报。
    _anchor_cn_check = []
    for _en in fields_mod['OUTPUT_ES_ANCHOR_ORDER']:
        try:
            from es_client import en_to_cn
            _cn = en_to_cn(_en, default=_en)
        except Exception:
            _cn = _en
        _anchor_cn_check.append(_cn)
    has_daily_eval_anchor = any(c in df.columns for c in _anchor_cn_check)
    # 严格判定每日评价专属列：击败比率须含"击败比率/跑赢比率"关键词；评分列用 is_score_field
    # 避免非标导出中的"组合占比（%）"等（%）列被 is_beat_rate_cn_column 泛匹配而绕过门控
    has_beat_or_score = any(
        ('击败比率' in str(c)) or ('跑赢比率' in str(c))
        or fields_mod['is_score_field'](str(c))
        for c in df.columns
    )
    if not has_daily_eval_anchor and not has_beat_or_score:
        result.passed = True
        result.summary = {'note': '当前导出不含每日评价专属列（锚点/评分/击败比率），跳过列序检查'}
        return result

    cols = list(df.columns)
    pos = {c: i for i, c in enumerate(cols)}
    anomalies: List[AnomalyRecord] = []
    details = []

    # 1) 基本信息段相对顺序
    basic_order = []
    for c in fields_mod['OUTPUT_BASIC_ORDER']:
        if c not in basic_order:
            basic_order.append(c)
    for c in fields_mod['MYSQL_BASIC_FIELDS']:
        if c not in basic_order:
            basic_order.append(c)
    present_basic = [c for c in basic_order if c in pos]
    basic_positions = [pos[c] for c in present_basic]
    if basic_positions != sorted(basic_positions):
        _violated = [
            f'{present_basic[i]}({basic_positions[i]})'
            for i in range(len(present_basic))
            if i > 0 and basic_positions[i] < basic_positions[i - 1]
        ]
        anomalies.append(AnomalyRecord(
            anomaly_field='、'.join(_violated[:5]),
            original_value='基本信息列未按固定顺序排列',
            expected_value='基本信息段相对顺序（§4.2）',
            anomaly_reason='基本信息列顺序错乱（§4.2/§4.9）',
            rule_id='R_DE_COLUMN_ORDER',
            severity='medium',
        ))
        details.append('基本信息段顺序错乱')

    # 2) 同类产品类型 在 同类同期限产品类型 之前
    anchor_cn = [fields_mod['OUTPUT_ES_ANCHOR_ORDER'][0], fields_mod['OUTPUT_ES_ANCHOR_ORDER'][1]]
    # 锚点中文名经 es_client.en_to_cn 映射（与导出一致）；此处同时兼容直用英文短名场景
    _anchor_actual = []
    for _en in fields_mod['OUTPUT_ES_ANCHOR_ORDER']:
        try:
            from es_client import en_to_cn
            _cn = en_to_cn(_en, default=_en)
        except Exception:
            _cn = _en
        if _cn in pos:
            _anchor_actual.append(_cn)
    if len(_anchor_actual) == 2:
        if pos[_anchor_actual[0]] >= pos[_anchor_actual[1]]:
            anomalies.append(AnomalyRecord(
                anomaly_field='同类产品类型/同类同期限产品类型',
                original_value=f'{_anchor_actual[0]}@{pos[_anchor_actual[0]]}, {_anchor_actual[1]}@{pos[_anchor_actual[1]]}',
                expected_value='同类产品类型 在 同类同期限产品类型 之前',
                anomaly_reason='强制锚点列序错误（§4.2/§4.9）',
                rule_id='R_DE_COLUMN_ORDER',
                severity='medium',
            ))
            details.append('同类锚点列序错误')
        # 3) 锚点必须在评分/击败列之前
        is_beat = fields_mod['is_beat_rate_cn_column']
        is_score = fields_mod['is_score_field']
        _first_score_idx = min(
            (i for i, c in enumerate(cols)
             if (is_score(str(c)) or is_beat(str(c))) and c not in _anchor_actual),
            default=None,
        )
        if _first_score_idx is not None and pos[_anchor_actual[1]] > _first_score_idx:
            anomalies.append(AnomalyRecord(
                anomaly_field='同类同期限产品类型',
                original_value=f'锚点@{pos[_anchor_actual[1]]}, 首个评分/击败列@{_first_score_idx}',
                expected_value='同类锚点在评分/击败列之前',
                anomaly_reason='同类锚点应位于评分/击败列之前（§4.2/§4.9）',
                rule_id='R_DE_COLUMN_ORDER',
                severity='medium',
            ))
            details.append('锚点位于评分/击败列之后')

    # 4) 评分组合配对：XX评分 → XX同类击败比率（%）紧随其后
    score_pair_order = fields_mod['SCORE_PAIR_ORDER']
    score_pair_options = fields_mod['SCORE_PAIR_OPTIONS']
    field_cn = fields_mod['FIELD_CN']
    beat_suffix = '（%）'
    _pair_violations = []
    for pair in score_pair_order:
        fields = score_pair_options.get(pair, [])
        for i in range(0, len(fields) - 1, 2):
            _score_en, _beat_en = fields[i], fields[i + 1]
            _score_cn = field_cn.get(_score_en, _score_en)
            _beat_cn = field_cn.get(_beat_en, _beat_en)
            if not _beat_cn.endswith(beat_suffix):
                _beat_cn = f'{_beat_cn}{beat_suffix}'
            if _score_cn not in pos or _beat_cn not in pos:
                continue
            if pos[_beat_cn] != pos[_score_cn] + 1:
                _pair_violations.append(
                    f'{_score_cn}@{pos[_score_cn]} 后应紧跟 {_beat_cn}@{pos[_beat_cn]}'
                )
    if _pair_violations:
        anomalies.append(AnomalyRecord(
            anomaly_field='评分组合配对列',
            original_value='；'.join(_pair_violations[:5]),
            expected_value='XX评分 后紧跟 XX_同类击败比率（%）（§4.7.2）',
            anomaly_reason='评分列后未紧跟对应同类击败比率列（§4.7.2/§4.9）',
            rule_id='R_DE_COLUMN_ORDER',
            severity='medium',
        ))
        details.append('评分/击败配对列序错误')

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'column_count': len(cols),
        'basic_present': present_basic,
        'anchors': _anchor_actual,
        'check_details': details,
        'total_anomalies': len(anomalies),
    }
    return result
