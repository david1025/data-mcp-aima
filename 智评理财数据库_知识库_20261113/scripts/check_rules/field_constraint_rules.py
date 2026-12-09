#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
field_constraint_rules - 字段约束类规则

版本: v1.1
最后更新: 2026-10-09（版本元数据对齐）
创建日期: 2026-07-18

规则清单：
  R001 最短持有期限正整数检查（规范22 v3.2）
  R005 字典字段中文化检查（规范6）
  R012 唯一性检查（规范12）

依据：第四部分_已有数据验证与数据检查分析 v2.0 §5.2
"""

import math
from typing import List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.1.0'


# ============================================================
# R001 最短持有期限正整数检查
# ============================================================

@register_check_rule(
    rule_id='R001',
    name='最短持有期限（天）正整数检查',
    description='最短持有期限（天）字段必须为正整数（规范22 v3.2，v2.1.4 字段名规范）',
    severity='medium',
    category='field_constraint',
    applicable_fields=['最短持有期限（天）', '最短持有期限'],  # v2.1.4 兼容新旧字段名
)
def check_min_holding_period_positive_int(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查最短持有期限（天）是否为正整数

    判定规则：
      - 值必须为正整数（>0 且无小数部分）
      - 标记小数、负数、0、非数值

    v2.1.4 更新：字段名统一为"最短持有期限（天）"
    """
    # v2.1.4 兼容：新字段名优先，向后兼容旧字段名
    field = '最短持有期限（天）' if '最短持有期限（天）' in df.columns else '最短持有期限'
    result = CheckResult(
        rule_id='R001',
        rule_name='最短持有期限正整数检查',
        severity='medium',
        category='field_constraint',
    )

    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        reason = ''
        try:
            # 修复：先转字符串去掉小数点，再尝试转 int（兼容 Decimal / str）
            if isinstance(val, str):
                val_stripped = val.strip()
                if val_stripped == '':
                    continue
                try:
                    num = float(val_stripped)
                except ValueError:
                    reason = f'非数值（{val}）'
                    num = None
            else:
                num = float(val)

            if num is None:
                pass  # reason 已设置
            elif math.isnan(num):
                continue
            elif num <= 0:
                reason = f'出现非正数（{val}）'
            elif not float(num).is_integer():
                # 修复：容差 1e-9 判定整数（避免浮点精度问题）
                if abs(num - round(num)) > 1e-9:
                    reason = f'出现小数（{val}）'
        except (ValueError, TypeError):
            reason = f'非数值（{val}）'

        if reason:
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
                expected_value='正整数',
                anomaly_reason=reason,
                rule_id='R001',
                severity='medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': len(non_null),
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R005 字典字段中文化检查
# ============================================================

# 规范6 要求字典字段返回中文 dict_label
# 字典字段及其合法中文值由 context.field_constraints 或内置映射确定
# 内置字典字段：发行机构类型、募集方式、风险等级、投资性质、开放类型、募集币种
DICT_FIELDS_CN = {
    '发行机构类型': 'bank_classification',
    '募集方式': 'raising_type',
    '风险等级': 'internal_rating',
    '投资性质': 'investment_type',
    '开放类型': 'open_type',
    '募集币种': 'currency',
    # 规范12B v4.1：实际募集情况披露说明字段（按维度区分）
    '子产品实际募集情况披露说明': 'actual_raising_statement',
    '母产品实际募集情况披露说明': 'actual_raising_statement',
}


@register_check_rule(
    rule_id='R005',
    name='字典字段中文化检查',
    description='字典字段应返回中文 dict_label（规范6）',
    severity='medium',
    category='format',
    applicable_fields=list(DICT_FIELDS_CN.keys()),
)
def check_dict_field_chinese(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查字典字段是否已中文化

    判定规则：
      - 字典字段值应为中文（含中文汉字）
      - 标记英文/数字原始值
    """
    import re
    result = CheckResult(
        rule_id='R005',
        rule_name='字典字段中文化检查',
        severity='medium',
        category='format',
    )

    anomalies: List[AnomalyRecord] = []
    total_checked = 0
    for field in DICT_FIELDS_CN:
        if field not in df.columns:
            continue
        non_null = df[field].dropna()
        for idx, val in non_null.items():
            if pd.isna(val) or str(val).strip() == '':
                continue
            total_checked += 1
            val_str = str(val)
            # 中文判定：包含中文字符
            if not re.search(r'[\u4e00-\u9fa5]', val_str):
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
                    expected_value='中文 dict_label',
                    anomaly_reason=f'字典字段未中文化（原始值：{val}）',
                    rule_id='R005',
                    severity='medium',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'dict_fields': list(DICT_FIELDS_CN.keys()),
        'total_checked': total_checked,
        'anomaly_count': len(anomalies),
        'affected_products': result.affected_product_count,
    }
    return result


# ============================================================
# R012 唯一性检查
# ============================================================

@register_check_rule(
    rule_id='R012',
    name='唯一性检查',
    description='根据用户确认的唯一性检查字段组合检测重复数据（支持登记编码+销售代码+统计日期+自定义）',
    severity='critical',
    category='field_constraint',
    applicable_fields=['登记编码', '发行机构销售代码', '统计日期'],
)
def check_register_code_uniqueness(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """唯一性检查（用户确认字段组合）

    判定规则：
      - 用户通过互动确认项"唯一性检查字段组合"确认检查字段
      - 默认组合：登记编码 + 发行机构销售代码
      - 可选追加：涉及的统计日期（净值统计日期、货架统计日期等）、用户自定义字段
      - 检查选中的字段组合是否存在重复行
      - 发现重复 -> 记录异常 -> AI 判断是否需要重新导出
    """
    result = CheckResult(
        rule_id='R012',
        rule_name='唯一性检查',
        severity='critical',
        category='field_constraint',
    )

    if '登记编码' not in df.columns:
        result.passed = True
        result.summary = {'message': '字段 登记编码 不存在，跳过检查'}
        return result

    # v2.1.6 修复：先判断是否为货架数据场景——货架数据**优先**用默认的 DAILY_PRODUCT_UNIQUE_FIELDS
    #   原因：原来只有"key_cols 为空"时才走货架默认逻辑，但 data_check_analyzer._parse_requirement_spec
    #         默认把 uniqueness_fields 设为 ['登记编码', '发行机构销售代码']，导致 key_cols 不为空，
    #         货架数据场景也无法用默认的 7 字段组合。
    #   修复：先判断 is_shelf_data，如果是则**强制**使用 DAILY_PRODUCT_UNIQUE_FIELDS
    export_source = context.product_scope.get('export_source', '') if context.product_scope else ''
    task_category = context.product_scope.get('task_category', '') if context.product_scope else ''
    is_shelf_data = (
        'shelf' in export_source.lower() or
        task_category == '货架数据'
    )

    # 从 context 获取用户确认的唯一性检查字段
    # context.uniqueness_fields 由导出流程在确认阶段写入
    # 若未设置，使用默认组合（登记编码 + 发行机构销售代码）
    # v2.1.5 修复：货架数据场景下默认使用 DAILY_PRODUCT_UNIQUE_FIELDS（9 字段组合）
    # v2.1.6 修复：货架数据场景**强制**使用 DAILY_PRODUCT_UNIQUE_FIELDS，不再受默认 key_cols 影响
    # v2.1.40 修正：当用户通过 requirement_spec 显式确认了「非默认」唯一性字段组合时，
    #   优先采用用户确认的组合（如 登记编码+销售银行+代销机构销售代码），
    #   避免货架预设组合（销售银行+销售渠道+货架统计日期）在去重后误报重复。
    _user_fields = getattr(context, 'uniqueness_fields', None)
    _is_default_uniqueness = (
        not _user_fields or
        _user_fields == ['登记编码', '发行机构销售代码']
    )
    key_cols = None
    if is_shelf_data and _is_default_uniqueness:
        # 货架数据且未显式自定义唯一性：按表类型取唯一性字段（与各自默认排序一致）
        #   v1.3.0 口径修正（2026-09-22）：货架详情表=货架统计日期+第几次更新+一~四级货架+货架顺序；
        #   每日货架表=销售银行+销售渠道+货架统计日期+代销机构销售代码
        try:
            from shelf_data_utils import resolve_shelf_unique_fields
            # 按表类型返回适用字段，并只保留数据中实际存在的列
            _shelf_fields = resolve_shelf_unique_fields(df)
            if len(_shelf_fields) >= 2:
                key_cols = _shelf_fields
            else:
                # 退化：货架数据但字段不足
                key_cols = ['登记编码', '发行机构销售代码']
        except ImportError:
            key_cols = ['登记编码', '发行机构销售代码']
    else:
        # 非货架数据，或用户显式自定义了唯一性字段：使用 context 中的唯一性字段
        key_cols = _user_fields
        if not key_cols:
            dimension = context.product_scope.get('dimension', 'sub')
            if dimension == 'sub' and '发行机构销售代码' in df.columns:
                key_cols = ['登记编码', '发行机构销售代码']
            else:
                key_cols = ['登记编码']

    # 过滤数据中不存在的字段
    available_key_cols = [c for c in key_cols if c in df.columns]
    if not available_key_cols:
        result.passed = True
        result.summary = {
            'message': f'确认的唯一性字段 {key_cols} 均不存在于数据中，跳过检查',
            'skip_reason': 'missing_fields',
        }
        return result

    # v2.1.5 修复：先剔除空行（产品ID/子产品ID 为空的行不参与唯一性检查）
    #   原因：NaN 与 NaN 在 duplicated() 中会被判定为相等，导致空行之间互相"重复"
    check_df = df.copy()
    if '产品ID' in check_df.columns:
        check_df = check_df[check_df['产品ID'].notna()]
    if '子产品ID' in check_df.columns:
        check_df = check_df[check_df['子产品ID'].notna()]
    # 唯一性键字段本身为空时也不能参与
    for c in available_key_cols:
        if c in check_df.columns:
            check_df = check_df[check_df[c].notna() | (check_df[c] == '')]

    # 检测重复
    dup_mask = check_df.duplicated(subset=available_key_cols, keep=False)
    dup_df = check_df[dup_mask]

    anomalies: List[AnomalyRecord] = []
    if not dup_df.empty:
        for key_tuple, group in dup_df.groupby(available_key_cols, dropna=False):
            for idx in group.index:
                row = df.loc[idx]
                key_values = {c: row.get(c, '') for c in available_key_cols}
                key_str = ' + '.join(str(v) for v in key_values.values())
                anomalies.append(AnomalyRecord(
                    product_id=str(row.get('产品ID', '')),
                    sales_code=str(row.get('发行机构销售代码', '') or ''),
                    sub_product_id=str(row.get('子产品ID', '')),
                    register_code=str(row.get('登记编码', '')),
                    issuer=str(row.get('发行机构', '')),
                    product_name=str(row.get('母产品名称', '')),
                    sub_product_name=str(row.get('子产品名称', '')),
                    anomaly_field=' + '.join(available_key_cols),
                    original_value=key_str,
                    expected_value='唯一组合',
                    anomaly_reason=(
                        f'唯一性检查未通过：字段组合 [{"+".join(available_key_cols)}] 重复'
                        f'（值：{key_str}，该组合共 {len(group)} 行）'
                    ),
                    rule_id='R012',
                    severity='critical',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'key_columns': available_key_cols,
        'confirmed_fields': key_cols,
        'duplicate_count': len(anomalies),
        'duplicate_groups': dup_df.groupby(available_key_cols, dropna=False).ngroups if not dup_df.empty else 0,
        'affected_products': result.affected_product_count,
        'needs_reexport': len(anomalies) > 0,
        'total_checked': len(df),  # v1.5 修复：补充 total_checked 字段
    }
    return result


# ============================================================
# R_UNQ_NET_DIMENSION 产品维度唯一性检查（§15.1 联动）
# 适用场景：用户选择导出"统计日期及以前的最新单条净值"
# ============================================================

@register_check_rule(
    rule_id='R_UNQ_NET_DIMENSION',
    name='净值产品维度唯一性检查（§15.1）',
    description='产品维度（sub/product）下每个产品仅有 1 条最新净值记录；用户通过互动确认项 UNIQUENESS_PRODUCT_DIMENSION 选择维度',
    severity='low',
    category='uniqueness',
    applicable_fields=['产品ID', '子产品ID', '净值日期'],
)
def check_net_value_dimension_uniqueness(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """§15.1 联动规则：检查产品维度唯一性

    适用场景：单条最新净值快照（§15.1）
    维度选择：用户通过互动确认项 UNIQUENESS_PRODUCT_DIMENSION 选择 'sub' 或 'product'
    默认维度：'sub'（子产品）

    v2.1.31 修正：severity 从 'critical' 降为 'low'（参考性检查）
      原因：§15.1/§15.2 为净值导出算法的参考性检查，实际业务唯一性应以
      R012 用户自定义字段组合为准。降为 'low' 后不影响 CheckReport.conclusion。
    """
    result = CheckResult(
        rule_id='R_UNQ_NET_DIMENSION',
        rule_name='净值产品维度唯一性检查（§15.1）',
        severity='low',
        category='uniqueness',
    )

    # v2.1.19 修复：底层资产场景跳过此规则
    #   原 bug：底层资产每个子产品有多条资产记录，子产品ID天然不唯一，
    #         导致 6513 条误报。此规则仅适用于净值数据导出场景。
    # v1.2 扩展：非标资产主题（母产品维度）每个产品有多条非标项目记录，同样不适用本规则。
    export_source = context.product_scope.get('export_source', '')
    _task_category = context.product_scope.get('task_category', '')
    is_shelf = 'shelf' in str(export_source).lower() or _task_category == '货架数据'
    if export_source in ('underlying_asset', 'non_standard_asset') or is_shelf:
        result.passed = True
        result.is_skipped = True
        _label = '货架数据' if is_shelf else export_source
        result.summary = {
            'message': f'{_label} 场景不适用净值产品维度唯一性检查（一个产品可对应多条货架记录）',
            'skip_reason': f'export_source={export_source}, task_category={_task_category}',
        }
        return result

    # 从 context 获取用户通过互动确认项选择的维度
    dimension = getattr(context, 'uniqueness_dimension', None)
    if not dimension:
        # 回退到 product_scope 中的 dimension
        dimension = context.product_scope.get('dimension', 'sub')

    # 字段映射
    if dimension == 'sub':
        dimension_field = '子产品ID'
    elif dimension == 'product':
        dimension_field = '产品ID'
    else:
        result.passed = True
        result.summary = {'message': f'不支持的维度: {dimension}，跳过检查'}
        return result

    if dimension_field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {dimension_field} 不存在，跳过检查'}
        return result

    # 检测重复
    dup_mask = df.duplicated(subset=[dimension_field], keep=False)
    dup_df = df[dup_mask]

    anomalies: List[AnomalyRecord] = []
    if not dup_df.empty:
        for key_value, group in dup_df.groupby(dimension_field, dropna=False):
            for idx in group.index:
                row = df.loc[idx]
                anomalies.append(AnomalyRecord(
                    product_id=str(row.get('产品ID', '')),
                    sales_code=str(row.get('发行机构销售代码', '') or ''),
                    sub_product_id=str(row.get('子产品ID', '')),
                    register_code=str(row.get('登记编码', '')),
                    issuer=str(row.get('发行机构', '')),
                    product_name=str(row.get('母产品名称', '')),
                    sub_product_name=str(row.get('子产品名称', '')),
                    anomaly_field=dimension_field,
                    original_value=str(key_value),
                    expected_value='唯一',
                    anomaly_reason=(
                        f'§15.1 唯一性检查未通过：{dimension_field}={key_value} '
                        f'有 {len(group)} 条最新净值记录（应在选定维度下仅 1 条）'
                    ),
                    rule_id='R_UNQ_NET_DIMENSION',
                ))

    result.passed = len(anomalies) == 0
    result.summary = {
        'dimension': dimension,
        'dimension_field': dimension_field,
        'total_checked': len(df),
        'anomaly_count': len(anomalies),
        'affected_products': len(set(a.product_id for a in anomalies)),
    }
    return result


# ============================================================
# R_UNQ_NET_COMPOSITE 复合维度唯一性检查（§15.2 联动）
# 适用场景：用户选择导出"统计区间内的多条净值数据"
# ============================================================

@register_check_rule(
    rule_id='R_UNQ_NET_COMPOSITE',
    name='净值复合维度唯一性检查（§15.2）',
    description='在 产品维度+净值日期 复合维度下数据记录唯一；用户通过互动确认项 UNIQUENESS_COMPOSITE_KEYS 和 UNIQUENESS_DATE_TYPE 控制',
    severity='low',
    category='uniqueness',
    applicable_fields=['产品ID', '子产品ID', '净值日期'],
)
def check_net_value_composite_uniqueness(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """§15.2 联动规则：检查复合维度唯一性

    适用场景：区间多条净值导出（§15.2）
    复合维度：[dimension_field, date_field]
    日期类型：用户通过 UNIQUENESS_DATE_TYPE 选择（默认'净值日期'）

    v2.1.31 修正：severity 从 'high' 降为 'low'（参考性检查）
      原因：§15.1/§15.2 为净值导出算法的参考性检查，实际业务唯一性应以
      R012 用户自定义字段组合为准。降为 'low' 后不影响 CheckReport.conclusion。
    """
    result = CheckResult(
        rule_id='R_UNQ_NET_COMPOSITE',
        rule_name='净值复合维度唯一性检查（§15.2）',
        severity='low',
        category='uniqueness',
    )

    # v1.2 修复（非标资产复盘）：底层资产/非标资产（一个产品多条记录）不适用净值复合唯一性
    export_source = context.product_scope.get('export_source', '')
    _task_category = context.product_scope.get('task_category', '')
    is_shelf = 'shelf' in str(export_source).lower() or _task_category == '货架数据'
    if export_source in ('underlying_asset', 'non_standard_asset') or is_shelf:
        result.passed = True
        result.is_skipped = True
        _label = '货架数据' if is_shelf else export_source
        result.summary = {
            'message': f'{_label} 场景不适用净值复合维度唯一性检查（一个产品可对应多条货架记录）',
            'skip_reason': f'export_source={export_source}, task_category={_task_category}',
        }
        return result

    # 维度选择
    dimension = getattr(context, 'uniqueness_dimension', None)
    if not dimension:
        dimension = context.product_scope.get('dimension', 'sub')

    if dimension == 'sub':
        dimension_field = '子产品ID'
    elif dimension == 'product':
        dimension_field = '产品ID'
    else:
        result.passed = True
        result.summary = {'message': f'不支持的维度: {dimension}，跳过检查'}
        return result

    # 日期类型选择
    date_type = getattr(context, 'uniqueness_date_type', None)
    if not date_type:
        date_type = '净值日期'

    date_field_map = {
        '净值日期': '净值日期',
        '采集日期': '采集日期',
        '统计日期': '统计日期',
        '指标日期': '指标日期',
    }
    date_field = date_field_map.get(date_type, '净值日期')

    # 检查字段是否存在
    if dimension_field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {dimension_field} 不存在，跳过检查'}
        return result
    if date_field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {date_field} 不存在，跳过检查'}
        return result

    # 检测重复
    dup_mask = df.duplicated(subset=[dimension_field, date_field], keep=False)
    dup_df = df[dup_mask]

    anomalies: List[AnomalyRecord] = []
    if not dup_df.empty:
        for (dim_val, date_val), group in dup_df.groupby([dimension_field, date_field], dropna=False):
            for idx in group.index:
                row = df.loc[idx]
                anomalies.append(AnomalyRecord(
                    product_id=str(row.get('产品ID', '')),
                    sales_code=str(row.get('发行机构销售代码', '') or ''),
                    sub_product_id=str(row.get('子产品ID', '')),
                    register_code=str(row.get('登记编码', '')),
                    issuer=str(row.get('发行机构', '')),
                    product_name=str(row.get('母产品名称', '')),
                    sub_product_name=str(row.get('子产品名称', '')),
                    anomaly_field=f'{dimension_field} + {date_field}',
                    original_value=f'{dim_val} + {date_val}',
                    expected_value='复合唯一',
                    anomaly_reason=(
                        f'§15.2 复合唯一性检查未通过：{dimension_field}={dim_val} + '
                        f'{date_field}={date_val} 有 {len(group)} 条记录（应仅 1 条）'
                    ),
                    rule_id='R_UNQ_NET_COMPOSITE',
                ))

    result.passed = len(anomalies) == 0
    result.summary = {
        'dimension': dimension,
        'dimension_field': dimension_field,
        'date_field': date_field,
        'total_checked': len(df),
        'anomaly_count': len(anomalies),
        'affected_products': len(set(a.product_id for a in anomalies)),
    }
    return result
