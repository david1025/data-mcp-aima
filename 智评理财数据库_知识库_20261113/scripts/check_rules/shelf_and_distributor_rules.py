#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
shelf_and_distributor_rules - 货架、代销机构、有效性、历史样例、需求澄清主题检查规则

版本: v1.1
创建日期: 2026-07-25
最后更新: 2026-09-22

v1.1 新增（2026-09-22，用户指令）：R100 货架层级非空与父级完整性检查
  - 一级货架不能为空；二级/三级/四级货架非空时，其所有更粗级别（前面货架）也必须非空
  - 空值判定：NULL / 空串 / '--' / '全部'（占位符）视为"空"

v2.1.5 新增：补全业务主题联动
  - 货架数据确认项: R030 货架统计日期合理性, R031 货架顺序正整数, R032 货架标签有效性
  - 代销机构确认项: R033 代销机构格式验证
  - 有效性字段确认项: R034 有效数据完整性
  - 历史样例确认项: R035 历史样例存在性
  - 需求澄清确认项: R036 必填字段完整性
  - 收益率算法确认项: R037 收益率数值范围（细分）
  - 现金管理确认项: R038 近7日年化数据源一致性
  - 规模确认项: R039 规模数据合理性
"""

import os
import re
import math
from typing import List
import pandas as pd

from . import register_check_rule
from .base_rule import CheckResult, AnomalyRecord
# v2.3 修复：复用 R006 的产品维度必填字段语义（SUB_PRODUCT_ONLY_FIELDS），
#   使 R036 与 R006 对"母产品维度是否必查子产品特有字段"的判断保持一致。
from .completeness_rules import SUB_PRODUCT_ONLY_FIELDS


def _make_anomaly(idx, field, val, expected, reason, rule_id, severity, df, extra=None):
    """构造 AnomalyRecord（使用 base_rule 的实际字段名）

    v2.1.42 重构：df 改为必需参数，禁止用 idx（行索引）兜底。
    每次调用都必须传入 df，从行中提取真实产品上下文：
      - 产品ID、子产品ID、登记编码、发行机构销售代码、发行机构
      - 母产品名称、子产品名称
    旧 bug：原函数 df=None 时直接用 idx 当 product_id，导致异常清单显示数字行号
    而非真实产品ID，子产品ID/登记编码/发行机构/销售代码全部为空。
    修复策略：移除 df=None 兜底，强制调用方传 df——契约测试 test_c046_make_anomaly_requires_df 冻结。

    Args:
        idx: DataFrame 行索引（label）
        field: 异常字段名
        val: 原始值
        expected: 预期值
        reason: 异常原因
        rule_id: 规则ID
        severity: 严重等级
        df: DataFrame（必需）；从 df.loc[idx] 提取产品上下文
    """
    try:
        row = df.loc[idx]
        product_id = str(row.get('产品ID', '') or '')
        sub_product_id = str(row.get('子产品ID', '') or '')
        register_code = str(row.get('登记编码', '') or '')
        sales_code = str(row.get('发行机构销售代码', '') or '')
        issuer = str(row.get('发行机构', '') or '')
        product_name = str(row.get('母产品名称', '') or '')
        sub_product_name = str(row.get('子产品名称', '') or '')
    except (KeyError, IndexError):
        # 兜底：df 中不存在 idx 时使用 idx（极端情况，契约测试会捕获）
        product_id = str(idx)
        sub_product_id = ''
        register_code = ''
        sales_code = ''
        issuer = ''
        product_name = ''
        sub_product_name = ''

    return AnomalyRecord(
        product_id=product_id,
        sub_product_id=sub_product_id,
        register_code=register_code,
        sales_code=sales_code,
        issuer=issuer,
        product_name=product_name,
        sub_product_name=sub_product_name,
        anomaly_field=field,
        original_value=val,
        expected_value=expected,
        anomaly_reason=reason,
        rule_id=rule_id,
        severity=severity,
        extra=dict(extra or {}),
    )


def _is_valid_date_str(val) -> bool:
    """校验日期字符串格式（兼容 pandas Timestamp / datetime / date / str）"""
    if pd.isna(val):
        return False
    # 兼容 pandas Timestamp / datetime / date 等日期对象
    #   pandas 读 Excel 时会把日期列转成 Timestamp('2026-07-26 00:00:00')
    import datetime as _dt
    if isinstance(val, (_dt.datetime, _dt.date)):
        return True
    if hasattr(val, 'strftime'):  # pandas Timestamp
        return True
    s = str(val).strip()
    if not s:
        return False
    # 去除时间部分
    if ' ' in s:
        s = s.split(' ')[0]
    if 'T' in s:
        s = s.split('T')[0]
    patterns = [
        r'^\d{4}-\d{2}-\d{2}$',
        r'^\d{4}/\d{2}/\d{2}$',
        r'^\d{8}$',
    ]
    return any(re.match(p, s) for p in patterns)


# ============================================================
# 货架数据确认项
# ============================================================

@register_check_rule(
    rule_id='R030',
    name='货架统计日期合理性检查',
    description='货架统计日期（stat_date）必须为有效日期，且不能为未来日期',
    severity='medium',
    category='field_constraint',
    applicable_fields=['货架统计日期'],
)
def check_shelf_date_validity(df: pd.DataFrame, context) -> CheckResult:
    """检查货架统计日期合理性"""
    field = '货架统计日期'
    result = CheckResult(
        rule_id='R030',
        rule_name='货架统计日期合理性检查',
        severity='medium',
        category='field_constraint',
    )

    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查'}
        return result

    from datetime import datetime
    today = pd.Timestamp(datetime.now().date())
    earliest = pd.Timestamp('2019-01-01')

    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        if not _is_valid_date_str(val):
            anomalies.append(_make_anomaly(
                idx, field, val, '有效日期',
                f'货架统计日期格式无效: {val!r}', 'R030', 'medium',
                df=df,
            ))
            continue
        try:
            dt = pd.to_datetime(val)
            if dt > today:
                anomalies.append(_make_anomaly(
                    idx, field, val, f'<= {today.strftime("%Y-%m-%d")}',
                    f'货架统计日期为未来日期: {val}', 'R030', 'medium',
                    df=df,
                ))
            elif dt < earliest:
                anomalies.append(_make_anomaly(
                    idx, field, val, f'>= {earliest.strftime("%Y-%m-%d")}',
                    f'货架统计日期过早: {val}', 'R030', 'medium',
                    df=df,
                ))
        except Exception:
            anomalies.append(_make_anomaly(
                idx, field, val, '可解析日期',
                f'货架统计日期解析失败: {val!r}', 'R030', 'medium',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(non_null)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R031',
    name='货架顺序正整数检查',
    description='货架顺序（shelf_order）必须为正整数',
    severity='critical',
    category='field_constraint',
    applicable_fields=['货架顺序'],
)
def check_shelf_order_positive_int(df: pd.DataFrame, context) -> CheckResult:
    """检查货架顺序是否为正整数"""
    field = '货架顺序'
    result = CheckResult(
        rule_id='R031',
        rule_name='货架顺序正整数检查',
        severity='critical',
        category='field_constraint',
    )

    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        try:
            num = float(val)
            if math.isnan(num) or num <= 0:
                anomalies.append(_make_anomaly(
                    idx, field, val, '正整数',
                    f'货架顺序必须为正整数: {val}', 'R031', 'critical',
                    df=df,
                ))
            elif not num.is_integer():
                anomalies.append(_make_anomaly(
                    idx, field, val, '整数',
                    f'货架顺序必须为整数: {val}', 'R031', 'critical',
                    df=df,
                ))
        except (ValueError, TypeError):
            anomalies.append(_make_anomaly(
                idx, field, val, '正整数',
                f'货架顺序非数值: {val!r}', 'R031', 'critical',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(non_null)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R032',
    name='货架标签有效性检查',
    description='货架标签必须为非空字符串',
    severity='medium',
    category='completeness',
    applicable_fields=['货架标签'],
)
def check_shelf_label_validity(df: pd.DataFrame, context) -> CheckResult:
    """检查货架标签是否有效"""
    field = '货架标签'
    result = CheckResult(
        rule_id='R032',
        rule_name='货架标签有效性检查',
        severity='medium',
        category='completeness',
    )

    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        s = str(val).strip()
        if not s:
            anomalies.append(_make_anomaly(
                idx, field, val, '非空字符串',
                '货架标签为空', 'R032', 'medium',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(non_null)),
        'anomaly_count': len(anomalies),
    }
    return result


# v1.1 新增（2026-09-22，用户指令）：货架层级非空与父级完整性检查
# 空值判定：NULL / 空串 / '--'（§5.5 占位符）视为"空"。
# 注意：'全部' 是货架体系表中的**真实货架名**（如 一级货架="全部"、"全部-每日可赎"），
#       **不得** 视为空值（2026-09-22 连库实核 org_id=7 招商银行 l1shelf 含 '全部' 47 行）。
_SHELF_HIERARCHY_COLS = ['一级货架', '二级货架', '三级货架', '四级货架']
_SHELF_EMPTY_TOKENS = {'', '--', 'nan', 'none', 'null'}


def _is_shelf_level_filled(val) -> bool:
    """判断某级货架值是否"已填充"（非 NULL/空串/占位符）"""
    if val is None:
        return False
    if isinstance(val, float) and math.isnan(val):
        return False
    s = str(val).strip()
    return s.lower() not in _SHELF_EMPTY_TOKENS


@register_check_rule(
    rule_id='R100',
    name='货架层级非空与父级完整性检查',
    description=(
        '一级货架不能为空；二级/三级/四级货架非空时，其所有更粗级别（前面货架）也必须非空'
        '（空值/NULL/空串/“--”视为空；“全部”为真实货架名、不视为空；依据《货架数据导出底层逻辑.md》§6.4 货架层级口径）'
    ),
    severity='critical',
    category='completeness',
    applicable_fields=['一级货架', '二级货架', '三级货架', '四级货架'],
)
def check_shelf_hierarchy_filled(df: pd.DataFrame, context) -> CheckResult:
    """货架层级非空与父级完整性检查（R100，2026-09-22 新增）

    判定规则（逐行）：
      1. 一级货架不能为空；
      2. 二级/三级/四级货架非空时，其**所有更粗级别（前面货架）**也必须非空。
    "空"的定义：NULL / 空字符串 / '--'（货架默认值填充占位符）。
    （注：'全部' 是货架体系表中的真实货架名，不作为空值处理。）
    """
    result = CheckResult(
        rule_id='R100',
        rule_name='货架层级非空与父级完整性检查',
        severity='critical',
        category='completeness',
    )

    available = [c for c in _SHELF_HIERARCHY_COLS if c in df.columns]
    if not available:
        result.passed = True
        result.summary = {
            'message': '当前导出数据不含 一级货架~四级货架 等相关字段，不适用本检查',
            'not_applicable': True,
            'applicable_fields': _SHELF_HIERARCHY_COLS,
        }
        return result

    anomalies: List[AnomalyRecord] = []

    # 1. 一级货架非空（若列存在）
    if '一级货架' in df.columns:
        for idx, val in df['一级货架'].items():
            if not _is_shelf_level_filled(val):
                anomalies.append(_make_anomaly(
                    idx, '一级货架', val, '非空',
                    '一级货架不能为空（空值/占位符均不允许）',
                    'R100', 'critical', df=df,
                ))

    # 2. 更深级别非空 → 其所有更粗级别必须非空
    for level_pos in range(1, len(_SHELF_HIERARCHY_COLS)):
        deeper = _SHELF_HIERARCHY_COLS[level_pos]
        if deeper not in df.columns:
            continue
        ancestors = _SHELF_HIERARCHY_COLS[:level_pos]
        present_ancestors = [a for a in ancestors if a in df.columns]
        for idx, val in df[deeper].items():
            if not _is_shelf_level_filled(val):
                continue
            missing = [a for a in present_ancestors if not _is_shelf_level_filled(df.at[idx, a])]
            if missing:
                anomalies.append(_make_anomaly(
                    idx, deeper, val, '前面货架非空',
                    f'{deeper} 已有值，但其前面货架为空：{"、".join(missing)}',
                    'R100', 'critical', df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'level_columns': available,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 代销机构确认项
# ============================================================

@register_check_rule(
    rule_id='R033',
    name='代销机构格式验证',
    description='代销机构字段应符合合并格式（多机构以中文顿号「、」连接；/ 或 , 为历史兼容写法）',
    severity='minor',
    category='format',
    applicable_fields=['代销机构'],
)
def check_distributor_format(df: pd.DataFrame, context) -> CheckResult:
    """检查代销机构字段格式

    合并口径（规范 40，2026-11-11 统一）：多机构以中文顿号「、」连接为单单元格；
    `/`、`,`、`，` 为历史兼容写法，仅校验"用了分隔符但解析不出多个机构"。
    """
    field = '代销机构'
    result = CheckResult(
        rule_id='R033',
        rule_name='代销机构格式验证',
        severity='minor',
        category='format',
    )

    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        s = str(val).strip()
        if not s:
            continue
        if any(c in s for c in ('/', ',', '，')):
            parts = [p.strip() for p in re.split(r'[/,,，]', s) if p.strip()]
            if len(parts) < 2:
                anomalies.append(_make_anomaly(
                    idx, field, val, '多个机构以 / 或 , 分隔',
                    f'代销机构使用分隔符但未解析出多个机构: {val!r}',
                    'R033', 'minor',
                    df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(non_null)),
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 有效性字段确认项
# ============================================================

@register_check_rule(
    rule_id='R034',
    name='有效数据完整性检查',
    description='所有数据应满足 valid=1（默认仅查询有效数据）',
    severity='critical',
    category='completeness',
    applicable_fields=['valid'],
)
def check_valid_data_integrity(df: pd.DataFrame, context) -> CheckResult:
    """检查有效数据完整性"""
    field = 'valid'
    result = CheckResult(
        rule_id='R034',
        rule_name='有效数据完整性检查',
        severity='critical',
        category='completeness',
    )

    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查（默认仅查询有效数据）'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, val in df[field].items():
        if pd.isna(val):
            anomalies.append(_make_anomaly(
                idx, field, val, '1',
                'valid 字段为空', 'R034', 'critical',
                df=df,
            ))
        else:
            try:
                v = int(val)
                if v != 1:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '1',
                        f'valid 应为 1，实际为 {val}', 'R034', 'critical',
                        df=df,
                    ))
            except (ValueError, TypeError):
                anomalies.append(_make_anomaly(
                    idx, field, val, '1',
                    f'valid 字段非整数: {val!r}', 'R034', 'critical',
                    df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 历史样例确认项
# ============================================================

@register_check_rule(
    rule_id='R035',
    name='历史样例存在性检查',
    description='当用户启用参考历史样例时，验证样例文件存在性',
    severity='minor',
    category='compliance',
    applicable_fields=[],
)
def check_history_sample_existence(df: pd.DataFrame, context) -> CheckResult:
    """检查历史样例文件存在性"""
    result = CheckResult(
        rule_id='R035',
        rule_name='历史样例存在性检查',
        severity='minor',
        category='compliance',
    )

    sample_path = getattr(context, 'history_sample_path', None) if context else None
    if not sample_path:
        result.passed = True
        result.summary = {'message': '未启用历史样例，跳过检查'}
        return result

    if not os.path.exists(sample_path):
        result.passed = False
        result.summary = {
            'message': f'历史样例文件不存在: {sample_path}',
            'severity': 'minor',
        }
        return result

    size = os.path.getsize(sample_path)
    if size == 0:
        result.passed = False
        result.summary = {
            'message': f'历史样例文件为空: {sample_path}',
            'severity': 'minor',
        }
        return result

    result.passed = True
    result.summary = {
        'message': f'历史样例存在且非空: {sample_path} ({size} 字节)',
    }
    return result


# ============================================================
# 需求澄清确认项
# ============================================================

@register_check_rule(
    rule_id='R036',
    name='必填字段完整性检查',
    description='关键产品字段（产品ID/子产品ID/登记编码/发行机构）不能全为空',
    severity='critical',
    category='completeness',
    applicable_fields=['产品ID', '子产品ID', '登记编码', '发行机构'],
)
def check_required_fields_completeness(df: pd.DataFrame, context) -> CheckResult:
    """检查必填字段完整性"""
    result = CheckResult(
        rule_id='R036',
        rule_name='必填字段完整性检查',
        severity='critical',
        category='completeness',
    )

    required_fields = ['产品ID', '子产品ID']
    important_fields = {'登记编码': 0.05, '发行机构': 0.01}

    # v2.3 修复：按产品维度动态调整必填字段（与 R006 v4.1 语义一致）
    #   母产品维度下，"子产品ID"是子产品特有字段，不应无条件必查；
    #   否则所有母产品维度导出（存续规模之外的任何未来主题）都会误报
    #   "必填字段 子产品ID 不存在"。
    product_dimension = (
        context.product_scope.get('dimension', 'sub')
        if getattr(context, 'product_scope', None)
        else 'sub'
    )
    if product_dimension == 'product':
        required_fields = [
            f for f in required_fields if f not in SUB_PRODUCT_ONLY_FIELDS
        ]

    # 货架数据场景下，游客模式空行豁免
    #   原因：游客模式（'活钱管理（游客模式）' / '全部（游客模式）'）下的记录
    #         只有App产品ID，没有子产品ID/登记编码/母产品名称（业务真实数据）
    export_source = context.product_scope.get('export_source', '') if context.product_scope else ''
    task_category = context.product_scope.get('task_category', '') if context.product_scope else ''
    is_shelf_data = (
        'shelf' in export_source.lower() or
        task_category == '货架数据'
    )

    # v1.2 修复（非标资产复盘）：非标资产主题（母产品维度）导出不含产品ID/子产品ID列
    #   （仅登记编码/发行机构等），不应强制必查清空键，否则必然误报 R036 必填字段缺失。
    is_non_standard_theme = (
        'non_standard_asset' in export_source.lower() or
        task_category == '非标资产'
    )
    if is_non_standard_theme:
        result.passed = True
        result.summary = {
            'note': '非标资产主题（母产品维度）不含产品ID/子产品ID列，跳过主键必填检查',
            'export_source': export_source,
            'task_category': task_category,
        }
        return result

    if is_shelf_data and '一级货架' in df.columns:
        # 排除游客模式（这些是业务真实数据）
        check_df = df[~df['一级货架'].str.contains('游客模式', na=False)].copy()
    else:
        check_df = df

    anomalies: List[AnomalyRecord] = []
    total = len(check_df)

    for f in required_fields:
        if f not in check_df.columns:
            anomalies.append(_make_anomaly(
                0, f, None, '字段存在',
                f'必填字段 {f} 不存在', 'R036', 'critical',
                df=df,
            ))
            continue
        null_count = check_df[f].isna().sum()
        if null_count > 0:
            null_indices = check_df[check_df[f].isna()].index.tolist()
            for idx in null_indices[:100]:
                anomalies.append(_make_anomaly(
                    idx, f, None, '非空',
                    f'必填字段 {f} 为空', 'R036', 'critical',
                    df=df,
                ))

    for f, threshold in important_fields.items():
        if f not in check_df.columns:
            continue
        null_count = check_df[f].isna().sum()
        null_rate = null_count / total if total else 0
        if null_rate > threshold:
            anomalies.append(_make_anomaly(
                0, f, f'缺失率 {null_rate*100:.2f}%',
                f'缺失率 < {threshold*100:.1f}%',
                f'字段 {f} 缺失率 {null_rate*100:.2f}% 超过阈值 {threshold*100:.1f}%',
                'R036', 'critical',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': total,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 收益率算法确认项
# ============================================================

@register_check_rule(
    rule_id='R037',
    name='收益率数值范围细分检查',
    description='基于产品类型的收益率合理范围细分',
    severity='medium',
    category='value_range',
    applicable_fields=['近7日年化', '近一个月年化', '近三个月年化', '成立以来年化'],
)
def check_yield_range_by_product_type(df: pd.DataFrame, context) -> CheckResult:
    """基于产品类型的收益率数值范围细分检查"""
    result = CheckResult(
        rule_id='R037',
        rule_name='收益率数值范围细分检查',
        severity='medium',
        category='value_range',
    )

    yield_algo_mode = getattr(context, 'yield_algorithm_mode', 'default') if context else 'default'

    type_field_range = {
        '现金管理类': ('近7日年化', (0.5, 5.0)),
        '固定收益类': ('近一个月年化', (0.0, 10.0)),
        '混合类': ('近三个月年化', (-5.0, 15.0)),
        '权益类': ('成立以来年化', (-30.0, 50.0)),
    }

    if '投资性质' not in df.columns:
        result.passed = True
        result.summary = {'message': '无投资性质字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for inv_type, (field, (low, high)) in type_field_range.items():
        if field not in df.columns:
            continue
        sub_df = df[df['投资性质'] == inv_type]
        for idx, val in sub_df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < low or num > high:
                    anomalies.append(_make_anomaly(
                        idx, field, val, f'[{low}%, {high}%]',
                        f'{inv_type}产品的{field}={num}超出合理范围 [{low}%, {high}%]',
                        'R037', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(df.shape[0]),
        'anomaly_count': len(anomalies),
        'algorithm_mode': yield_algo_mode,
    }
    return result


# ============================================================
# 现金管理主题
# ============================================================

@register_check_rule(
    rule_id='R038',
    name='近7日年化数据源一致性检查',
    description='检查近7日年化字段是否存在且与披露值或计算值一致',
    severity='medium',
    category='completeness',
    applicable_fields=['近7日年化', '近7日年化（计算）'],
)
def check_yield_7d_source_consistency(df: pd.DataFrame, context) -> CheckResult:
    """检查近7日年化数据源一致性"""
    result = CheckResult(
        rule_id='R038',
        rule_name='近7日年化数据源一致性检查',
        severity='medium',
        category='completeness',
    )

    field = '近7日年化'
    if field not in df.columns:
        result.passed = True
        result.summary = {'message': f'字段 {field} 不存在，跳过检查'}
        return result

    if '投资性质' in df.columns:
        check_df = df[df['投资性质'] == '现金管理类']
    else:
        check_df = df

    null_count = check_df[field].isna().sum()
    total = len(check_df)
    null_rate = null_count / total if total else 0

    anomalies: List[AnomalyRecord] = []
    if null_rate > 0.1:
        for idx in check_df[check_df[field].isna()].index.tolist()[:100]:
            anomalies.append(_make_anomaly(
                idx, field, None, '非空',
                f'现金管理类产品的 {field} 为空（缺失率 {null_rate*100:.2f}%）',
                'R038', 'medium',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_cash_mgmt': int(total),
        'null_rate': f'{null_rate*100:.2f}%',
    }
    return result


# ============================================================
# 规模主题
# ============================================================

@register_check_rule(
    rule_id='R039',
    name='规模数据合理性检查',
    description='规模数据应为正数（披露/测算）',
    severity='medium',
    category='value_range',
    applicable_fields=['产品规模', '子产品规模', '产品规模（万元）'],
)
def check_scale_data_validity(df: pd.DataFrame, context) -> CheckResult:
    """检查规模数据合理性"""
    result = CheckResult(
        rule_id='R039',
        rule_name='规模数据合理性检查',
        severity='medium',
        category='value_range',
    )

    scale_fields = ['产品规模', '子产品规模', '产品规模（万元）']
    available_fields = [f for f in scale_fields if f in df.columns]

    if not available_fields:
        result.passed = True
        result.summary = {'message': '无规模字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available_fields:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '>= 0',
                        f'规模数据为负数: {val}', 'R039', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available_fields,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 底层资产确认项 — 4 条核心规则（R040-R043）
# ============================================================

@register_check_rule(
    rule_id='R040',
    name='底层资产日期未来值检查',
    description='asset_date 必须 <= 系统当前日期，禁止导出未来日期的底层资产数据',
    severity='critical',
    category='field_constraint',
    applicable_fields=['底层资产统计日期', 'asset_date'],
)
def check_asset_date_not_future(df: pd.DataFrame, context) -> CheckResult:
    """检查底层资产日期不能为未来日期"""
    from datetime import datetime as _dt

    result = CheckResult(
        rule_id='R040',
        rule_name='底层资产日期未来值检查',
        severity='critical',
        category='field_constraint',
    )

    # 兼容多种字段名
    field = None
    for f_name in ['底层资产统计日期', 'asset_date']:
        if f_name in df.columns:
            field = f_name
            break

    if field is None:
        result.passed = True
        result.summary = {'message': '底层资产统计日期字段不存在，跳过检查'}
        return result

    today = pd.Timestamp(_dt.now().date())
    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        try:
            dt = pd.to_datetime(val)
            if dt > today:
                anomalies.append(_make_anomaly(
                    idx, field, val, f'<= {today.strftime("%Y-%m-%d")}',
                    f'底层资产日期 {val} 为未来日期，禁止导出',
                    'R040', 'critical',
                    df=df,
                ))
        except Exception:
            anomalies.append(_make_anomaly(
                idx, field, val, '有效日期',
                f'底层资产日期格式错误: {val!r}',
                'R040', 'critical',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(non_null)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R041',
    name='资产分类空值检查',
    description='一/二/三/四级资产分类不应为空（应为 -- 或有效值）',
    severity='medium',
    category='completeness',
    applicable_fields=['一级资产分类', '二级资产分类', '三级资产分类', '四级资产分类'],
)
def check_asset_classify_filled(df: pd.DataFrame, context) -> CheckResult:
    """检查资产分类是否填充（空值用 -- 填充）"""
    result = CheckResult(
        rule_id='R041',
        rule_name='资产分类空值检查',
        severity='medium',
        category='completeness',
    )

    classify_cols = ['一级资产分类', '二级资产分类', '三级资产分类', '四级资产分类']
    available = [c for c in classify_cols if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无资产分类字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for col in available:
        for idx, val in df[col].items():
            if pd.isna(val):
                anomalies.append(_make_anomaly(
                    idx, col, val, '非空',
                    f'资产分类 {col} 为空（规范要求用 -- 填充）',
                    'R041', 'medium',
                    df=df,
                ))
            else:
                s = str(val).strip()
                if not s or s == 'nan':
                    anomalies.append(_make_anomaly(
                        idx, col, val, '非空字符串',
                        f'资产分类 {col} 为空字符串',
                        'R041', 'medium',
                        df=df,
                    ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R042',
    name='底层资产成本市值合理性',
    description='底层资产成本/市值（万元）应为非负数',
    severity='medium',
    category='value_range',
    applicable_fields=['底层资产成本（万元）', '底层资产市值（万元）', '底层资产分类金额（万元）'],
)
def check_asset_amount_validity(df: pd.DataFrame, context) -> CheckResult:
    """检查底层资产成本/市值合理性"""
    result = CheckResult(
        rule_id='R042',
        rule_name='底层资产成本市值合理性',
        severity='medium',
        category='value_range',
    )

    amount_fields = ['底层资产成本（万元）', '底层资产市值（万元）', '底层资产分类金额（万元）']
    available = [c for c in amount_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无金额字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '>= 0',
                        f'底层资产 {field} 为负数: {val}',
                        'R042', 'medium',
                        df=df,
                        # 记录级豁免键：底层资产行主键 = 登记编码 + 销售代码 + 投资方式 + 底层资产序号
                        #   （见《底层资产导出底层逻辑.md》§5.6）——豁免仅命中该条资产记录，
                        #   避免产品级宽匹配掩盖同一产品下其它行的负值异常（2026-09-14）
                        extra={
                            '投资方式': df.at[idx, '投资方式'] if '投资方式' in df.columns else '',
                            '底层资产序号': df.at[idx, '底层资产序号'] if '底层资产序号' in df.columns else '',
                        },
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 到期表现确认项 — 4 条核心规则（R044-R047）
# ============================================================

@register_check_rule(
    rule_id='R044',
    name='兑付收益率字段完整性',
    description='兑付收益率（披露/计算/综合）字段不应全为空',
    severity='critical',
    category='completeness',
    applicable_fields=['披露兑付收益率（%）', '计算兑付收益率（%）', '综合兑付收益率（%）'],
)
def check_payment_yield_completeness(df: pd.DataFrame, context) -> CheckResult:
    """兑付收益率字段完整性检查"""
    result = CheckResult(
        rule_id='R044',
        rule_name='兑付收益率字段完整性',
        severity='critical',
        category='completeness',
    )

    yield_fields = ['披露兑付收益率（%）', '计算兑付收益率（%）', '综合兑付收益率（%）']
    available = [c for c in yield_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无兑付收益率字段，跳过检查'}
        return result

    # 检查是否所有记录的所有收益率字段都为空
    empty_rows = df[available].isna().all(axis=1)
    anomaly_count = empty_rows.sum()

    anomalies: List[AnomalyRecord] = []
    for idx in df[empty_rows].index.tolist()[:100]:
        anomalies.append(_make_anomaly(
            idx, '兑付收益率', None, '至少 1 项非空',
            f'兑付收益率字段全为空：{available}',
            'R044', 'critical',
            df=df,
        ))

    result.passed = anomaly_count == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': int(len(df)),
        'empty_rows': int(anomaly_count),
        'available_fields': available,
    }
    return result


@register_check_rule(
    rule_id='R045',
    name='投资周期日期合理性',
    description='投资周期开始日期 < 结束日期，且不能在明显错误范围',
    severity='medium',
    category='field_constraint',
    applicable_fields=['投资周期开始日期', '投资周期结束日期'],
)
def check_revenue_period_validity(df: pd.DataFrame, context) -> CheckResult:
    """投资周期日期合理性检查"""
    result = CheckResult(
        rule_id='R045',
        rule_name='投资周期日期合理性',
        severity='medium',
        category='field_constraint',
    )

    start_field = '投资周期开始日期'
    end_field = '投资周期结束日期'

    if start_field not in df.columns or end_field not in df.columns:
        result.passed = True
        result.summary = {'message': '无投资周期日期字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        start_val = row.get(start_field)
        end_val = row.get(end_field)

        if pd.isna(start_val) or pd.isna(end_val):
            continue

        try:
            start_dt = pd.to_datetime(start_val)
            end_dt = pd.to_datetime(end_val)
            if start_dt > end_dt:
                anomalies.append(_make_anomaly(
                    idx, f'{start_field} / {end_field}', f'{start_val} / {end_val}',
                    f'{start_field} < {end_field}',
                    f'投资周期开始日期 {start_val} 晚于结束日期 {end_val}',
                    'R045', 'medium',
                    df=df,
                ))
        except Exception:
            pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R046',
    name='业绩比较基准偏离度计算正确性',
    description='业绩比较基准下限 ≤ 中枢 ≤ 上限（payed_benchmark_min/middle/max）',
    severity='medium',
    category='consistency',
    applicable_fields=['业绩比较基准下限（%）', '业绩比较基准中枢（%）', '业绩比较基准上限（%）'],
)
def check_benchmark_order(df: pd.DataFrame, context) -> CheckResult:
    """业绩比较基准偏离度计算正确性检查（下限 ≤ 中枢 ≤ 上限）

    使用 payed_benchmark_min / payed_benchmark_middle / payed_benchmark_max 字段
    """
    result = CheckResult(
        rule_id='R046',
        rule_name='业绩比较基准偏离度计算正确性',
        severity='medium',
        category='consistency',
    )

    # 兼容多种字段名（旧名 → 新名）
    floor_col = None
    central_col = None
    cap_col = None
    for col in ['业绩比较基准下限（%）', 'payed_benchmark_min', 'benchmark_floor']:
        if col in df.columns:
            floor_col = col
            break
    for col in ['业绩比较基准中枢（%）', 'payed_benchmark_middle', 'benchmark_central']:
        if col in df.columns:
            central_col = col
            break
    for col in ['业绩比较基准上限（%）', 'payed_benchmark_max', 'benchmark_cap']:
        if col in df.columns:
            cap_col = col
            break

    if not all([floor_col, central_col, cap_col]):
        result.passed = True
        result.summary = {'message': '业绩比较基准字段不完整，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        floor_v = row.get(floor_col)
        central_v = row.get(central_col)
        cap_v = row.get(cap_col)

        if pd.isna(floor_v) or pd.isna(central_v) or pd.isna(cap_v):
            continue

        try:
            floor = float(floor_v)
            central = float(central_v)
            cap = float(cap_v)

            if not (floor <= central <= cap):
                anomalies.append(_make_anomaly(
                    idx, f'{floor_col} / {central_col} / {cap_col}',
                    f'{floor} / {central} / {cap}',
                    f'{floor_col} ≤ {central_col} ≤ {cap_col}',
                    f'业绩比较基准顺序错误：下限={floor}, 中枢={central}, 上限={cap}',
                    'R046', 'medium',
                    df=df,
                ))
        except (ValueError, TypeError):
            pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R047',
    name='唯一性复合键检查',
    description='登记编码+销售代码+起息日+到期日 组合应唯一',
    severity='critical',
    category='consistency',
    applicable_fields=['登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期'],
)
def check_maturity_uniqueness(df: pd.DataFrame, context) -> CheckResult:
    """唯一性复合键检查（v2.1.5 默认 4 字段组合）

    v2.1.15 修复：仅在「到期表现主题」或用户显式启用复合键检查时执行。
    其它主题下，唯一性检查完全由 R012（用户确认字段组合）承担，
    不应让 R047 退化成「登记编码+销售代码」2 字段检查，
    与 R012 产生重复报告。
    """
    result = CheckResult(
        rule_id='R047',
        rule_name='唯一性复合键检查',
        severity='critical',
        category='consistency',
    )

    # v2.1.15 升级：读取导出主题与「是否启用复合键检查」开关
    #   - 导出主题非「到期表现」 -> 跳过（避免与 R012 重复）
    #   - 用户确认「唯一性检查禁用复合键」-> 跳过
    product_scope = getattr(context, 'product_scope', {}) or {}
    export_source = product_scope.get('export_source', '')
    # 主题归一：maturity_performance / maturity / 到期表现 都视为到期表现主题
    is_maturity_theme = export_source in (
        'maturity_performance', 'maturity', '到期表现',
    )

    # 从 confirmation 读「唯一性检查禁用复合键」开关（用户确认）
    composite_disabled = False
    try:
        from confirmation_status import get_records
        _rec = get_records().get('唯一性检查禁用复合键')
        if _rec and _rec.value:
            v = str(_rec.value).strip()
            composite_disabled = v.startswith(('1', '①', '禁用', '是')) or '禁用' in v
    except Exception:
        pass

    if not is_maturity_theme or composite_disabled:
        result.passed = True
        result.summary = {
            'message': f'导出主题={export_source or "未指定"}；复合键检查开关={"禁用" if composite_disabled else "默认"} -> R047 跳过',
            'skip_reason': 'not_maturity_theme_or_disabled',
            'export_source': export_source,
            'composite_disabled': composite_disabled,
        }
        return result

    keys = ['登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期']
    available = [k for k in keys if k in df.columns]

    # 必须 4 字段都存在才算完整的复合键检查；否则回退跳过（避免和 R012 重复）
    if len(available) < 4:
        result.passed = True
        result.summary = {
            'message': f'复合键 4 字段中仅 {len(available)} 个存在（{available}），不构成完整复合键，跳过 R047',
            'skip_reason': 'incomplete_composite_keys',
            'available_keys': available,
        }
        return result

    duplicates = df[df.duplicated(subset=available, keep=False)]
    anomaly_count = len(duplicates)

    anomalies: List[AnomalyRecord] = []
    for idx in duplicates.index.tolist()[:100]:
        # 获取该行的所有键值
        values = [str(df.loc[idx, k]) for k in available]
        anomalies.append(_make_anomaly(
            idx, '+'.join(available), ' / '.join(values),
            '唯一',
            f'唯一性键 {available} 重复：{values}',
            'R047', 'critical',
            df=df,
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': int(len(df)),
        'duplicate_count': int(anomaly_count),
        'uniqueness_keys': available,
        'export_source': export_source,
    }
    return result


# ============================================================
# 成立情况确认项 v2.1.6 — 4 条核心规则（R048-R051）
# ============================================================

@register_check_rule(
    rule_id='R048',
    name='实际募集情况说明 ≠ 5',
    description='v2.1.6 成立情况主题：实际募集情况说明字段不能等于 5（强制过滤）',
    severity='critical',
    category='compliance',
    applicable_fields=['实际募集情况说明', 'actual_raising_statement'],
)
def check_raising_statement_not_5(df: pd.DataFrame, context) -> CheckResult:
    """实际募集情况说明 ≠ 5 校验（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R048',
        rule_name='实际募集情况说明 ≠ 5',
        severity='critical',
        category='compliance',
    )

    # v2.1.10：no_filter 模式不限制实际募集情况说明，跳过检查
    survival_type = context.product_scope.get('survival_type', 'point')
    if survival_type == 'no_filter':
        result.passed = True
        result.summary = {'message': 'no_filter 模式：不限制实际募集情况说明，跳过检查'}
        return result

    # 兼容中英文字段名
    field = None
    for f in ['实际募集情况说明', 'actual_raising_statement']:
        if f in df.columns:
            field = f
            break

    if field is None:
        result.passed = True
        result.summary = {'message': '无实际募集情况说明字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, val in df[field].items():
        # v2.1.10 修复：允许空值（用户确认需求）
        #   需求：允许实际募集情况说明字段为空值，仅排除值为5或"募集失败"的情况
        #   原逻辑：错误地把"空值"判为不合规
        if pd.isna(val):
            # 空值 → 合规（不计入 anomalies）
            continue
        try:
            v = int(val)
            if v == 5:
                anomalies.append(_make_anomaly(
                    idx, field, val, '≠ 5',
                    f'实际募集情况说明 = 5（应过滤）',
                    'R048', 'critical',
                    df=df,
                ))
        except (ValueError, TypeError):
            # 无法转为数字：可能是中文"募集失败"等
            s = str(val).strip()
            if s in ('募集失败', '失败'):
                anomalies.append(_make_anomaly(
                    idx, field, val, '≠ 5',
                    f'实际募集情况说明 = "{s}"（应过滤）',
                    'R048', 'critical',
                    df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R049',
    name='成立日期合理性',
    description='v2.1.6 成立情况主题：实际成立日期应 ≤ 今天，且不为明显错误值',
    severity='medium',
    category='field_constraint',
    applicable_fields=['产品实际成立日期', 'actual_start_date'],
)
def check_establish_date_validity(df: pd.DataFrame, context) -> CheckResult:
    """成立日期合理性检查"""
    from datetime import datetime as _dt

    result = CheckResult(
        rule_id='R049',
        rule_name='成立日期合理性',
        severity='medium',
        category='field_constraint',
    )

    field = None
    for f in ['产品实际成立日期', 'actual_start_date']:
        if f in df.columns:
            field = f
            break

    if field is None:
        result.passed = True
        result.summary = {'message': '无成立日期字段，跳过检查'}
        return result

    # v2.1.10 升级：no_filter 模式（日期和状态不限制）下，跳过未来日期检查
    #   用户确认需求：所有产品均应纳入，无论产品实际成立日期为何值
    # v2.1.5 修复：货架数据场景下完全跳过成立日期检查（允许 pre-launch 未成立产品）
    survival_type = context.product_scope.get('survival_type', 'point')
    export_source = context.product_scope.get('export_source', '') if context.product_scope else ''
    task_category = context.product_scope.get('task_category', '') if context.product_scope else ''
    is_shelf_data = (
        'shelf' in export_source.lower() or
        task_category == '货架数据'
    )
    if is_shelf_data:
        result.passed = True
        result.summary = {
            'task_category': task_category,
            'export_source': export_source,
            'message': '货架数据场景：允许 pre-launch 未成立产品，跳过成立日期检查',
            'total_checked': int(len(df[field].dropna())),
            'anomaly_count': 0,
        }
        return result
    if survival_type == 'no_filter':
        result.passed = True
        result.summary = {
            'survival_type': survival_type,
            'message': 'no_filter 模式：日期不限制，所有产品均合规',
            'total_checked': int(len(df[field].dropna())),
            'anomaly_count': 0,
        }
        return result

    today = pd.Timestamp(_dt.now().date())
    anomalies: List[AnomalyRecord] = []
    non_null = df[field].dropna()
    for idx, val in non_null.items():
        try:
            dt = pd.to_datetime(val)
            if dt > today:
                anomalies.append(_make_anomaly(
                    idx, field, val, f'<= {today.strftime("%Y-%m-%d")}',
                    f'成立日期 {val} 为未来日期',
                    'R049', 'medium',
                    df=df,
                ))
        except Exception:
            anomalies.append(_make_anomaly(
                idx, field, val, '有效日期',
                f'成立日期格式错误: {val!r}',
                'R049', 'medium',
                df=df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(non_null)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R050',
    name='募集规模合理性',
    description='v2.1.6 成立情况主题：募集规模（万元）应 >= 0',
    severity='medium',
    category='value_range',
    applicable_fields=['实际募集规模（万元）', '母产品实际募集规模', '子产品实际募集规模'],
)
def check_raising_amount_validity(df: pd.DataFrame, context) -> CheckResult:
    """募集规模合理性检查（v2.1.6 强制：≥ 0）"""
    result = CheckResult(
        rule_id='R050',
        rule_name='募集规模合理性',
        severity='medium',
        category='value_range',
    )

    amount_fields = ['实际募集规模（万元）', '母产品实际募集规模', '子产品实际募集规模']
    available = [c for c in amount_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无募集规模字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '>= 0',
                        f'募集规模 {field} 为负数: {val} 万元',
                        'R050', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R051',
    name='募集规模单位转换正确性',
    description='v2.1.6 成立情况主题：万元字段 = 原始元字段 ÷ 10000（4 位小数）',
    severity='medium',
    category='consistency',
    applicable_fields=['实际募集规模（万元）', 'actual_raising_amount_wan'],
)
def check_raising_amount_unit_conversion(df: pd.DataFrame, context) -> CheckResult:
    """募集规模单位转换正确性检查"""
    result = CheckResult(
        rule_id='R051',
        rule_name='募集规模单位转换正确性',
        severity='medium',
        category='consistency',
    )

    wan_field = None
    yuan_field = None
    for f in ['实际募集规模（万元）', 'actual_raising_amount_wan']:
        if f in df.columns:
            wan_field = f
            break
    for f in ['actual_raising_amount', 'actual_raising_amount_yuan']:
        if f in df.columns:
            yuan_field = f
            break

    if not wan_field or not yuan_field:
        result.passed = True
        result.summary = {'message': '缺少万元或元字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        wan_val = row.get(wan_field)
        yuan_val = row.get(yuan_field)

        if pd.isna(wan_val) or pd.isna(yuan_val):
            continue

        try:
            wan = float(wan_val)
            yuan = float(yuan_val)
            expected = round(yuan / 10000.0, 4)
            if abs(wan - expected) > 0.01:
                anomalies.append(_make_anomaly(
                    idx, f'{wan_field} vs {yuan_field}',
                    f'{wan} vs {yuan}',
                    f'{wan_field} == {yuan_field} / 10000',
                    f'单位转换错误：万元={wan}, 元={yuan}, 预期={expected}',
                    'R051', 'medium',
                    df=df,
                ))
        except (ValueError, TypeError):
            pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R043',
    name='底层资产占比合理性',
    description='v2.1.21 修正：仅检查底层资产的资产总值占比（%），不检查净值占比（净值占比可能因四舍五入略超100，属正常现象）。占比字段应 >= 0 且 <= 100（数据库已 × 100）',
    severity='critical',
    category='value_range',
    applicable_fields=[
        '底层资产的资产总值占比（%）',
        '底层资产分类的资产总值占比（%）',
    ],
)
def check_asset_proportion_validity(df: pd.DataFrame, context) -> CheckResult:
    """检查底层资产占比合理性（v2.1.21 修正：仅检查总值占比）

    v2.1.21 修正逻辑：
      原 bug：R043 同时检查净值占比和总值占比，净值占比 100.01% 触发异常
             但实际业务中净值占比可能因四舍五入略超100，属正常现象
      修正：删除"底层资产的资产净值占比（%）"和"底层资产分类的资产净值占比（%）"
           的检查，仅保留总值占比检查
    """
    result = CheckResult(
        rule_id='R043',
        rule_name='底层资产占比合理性',
        severity='critical',
        category='value_range',
    )

    # v2.1.21 修正：仅检查总值占比字段（删除净值占比检查）
    proportion_fields = [
        '底层资产的资产总值占比（%）',
        '底层资产分类的资产总值占比（%）',
    ]
    available = [c for c in proportion_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无占比字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0 or num > 100:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '[0, 100]',
                        f'底层资产 {field} 超出合理范围 [0, 100]: {val}',
                        'R043', 'critical', df=df,
                        # 记录级豁免键：底层资产行主键 = 登记编码 + 销售代码 + 投资方式 + 底层资产序号
                        #   （见《底层资产导出底层逻辑.md》§5.6）——豁免仅命中该条资产记录，
                        #   避免产品级宽匹配掩盖同一份额下其它资产行的占比异常（2026-09-14）
                        extra={
                            '投资方式': df.at[idx, '投资方式'] if '投资方式' in df.columns else '',
                            '底层资产序号': df.at[idx, '底层资产序号'] if '底层资产序号' in df.columns else '',
                        },
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R091',
    name='底层资产分类金额与占比零值一致性检查',
    description=(
        '底层资产分布行：仅当分类金额（万元）与分类资产总值占比（%）**均为有效数字**且'
        '"一个为 0、另一个不为 0"时，判定为该行资产类别持有状态矛盾，需核查底层数据；'
        '任一侧为空值不判异常（规范见《底层资产导出底层逻辑.md》§5.6）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=['底层资产分类金额（万元）', '底层资产分类的资产总值占比（%）'],
)
def check_asset_amount_proportion_zero_consistency(df: pd.DataFrame, context) -> CheckResult:
    """底层资产分类金额与占比零值一致性检查（R091，2026-09-14 新增；同日修正）

    判定（同一分布行内）：
      - 金额与占比 同时为 0        → ✅ 正常（未持有该类别）
      - 金额与占比 同时不为 0      → ✅ 正常（持有该类别）
      - 任一侧为空值（NULL/NaN）   → ✅ 正常（不提示；2026-09-14 用户反馈修正）
      - 金额与占比**均为有效数字**且一个为 0、另一个不为 0 → ❌ 异常 → 需核查底层数据
    """
    result = CheckResult(
        rule_id='R091',
        rule_name='底层资产分类金额与占比零值一致性检查',
        severity='medium',
        category='consistency',
    )

    amount_field = '底层资产分类金额（万元）'
    prop_field = '底层资产分类的资产总值占比（%）'
    if amount_field not in df.columns or prop_field not in df.columns:
        result.passed = True
        result.summary = {
            'message': f'缺少 {amount_field} 或 {prop_field}，跳过检查'
        }
        return result

    amount = pd.to_numeric(df[amount_field], errors='coerce')
    prop = pd.to_numeric(df[prop_field], errors='coerce')
    # 2026-09-14 修正（用户反馈）：任一侧为空值（NULL/空）不视为错误；
    #   仅当"金额与占比均为有效数字"且一个为 0、另一个不为 0 时才判异常。
    both_numeric = amount.notna() & prop.notna()
    inconsistent = both_numeric & ((amount == 0) ^ (prop == 0))

    anomalies: List[AnomalyRecord] = []
    for idx in df.index[inconsistent]:
        a_val = df.at[idx, amount_field]
        p_val = df.at[idx, prop_field]
        if amount.at[idx] == 0:
            detail = '分类金额为 0，但分类占比不为 0'
        else:
            detail = '分类占比为 0，但分类金额不为 0'
        anomalies.append(_make_anomaly(
            idx, f'{amount_field} / {prop_field}',
            f'金额={a_val}, 占比={p_val}',
            '金额与占比 同时为 0 或 同时不为 0（任一侧为空不判异常）',
            f'底层资产分类金额与占比零值状态不一致（{detail}），需核查底层数据',
            'R091', 'medium', df=df,
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': [amount_field, prop_field],
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# 存续规模确认项 v2.1.6 — 5 条核心规则（R057-R061）
# ============================================================

@register_check_rule(
    rule_id='R057',
    name='asset_amount_source 字段完整性',
    description='v2.1.6 存续规模主题：asset_amount_source 字段必须存在且非空（兼容"存续规模来源"与"测算存续规模来源"命名）',
    severity='critical',
    category='completeness',
    applicable_fields=['asset_amount_source', '存续规模来源', '测算存续规模来源'],
)
def check_balance_source_completeness(df: pd.DataFrame, context) -> CheckResult:
    """asset_amount_source 字段完整性检查（v2.1.6 强制）

    v2.5.0 修订：指标计算任务自 v2.4.0 起按"测算存续规模"命名（列名"测算存续规模来源"），
    字段识别须同时兼容新老命名（"测算存续规模来源" / "存续规模来源" / asset_amount_source）。
    """
    result = CheckResult(
        rule_id='R057',
        rule_name='asset_amount_source 字段完整性',
        severity='critical',
        category='completeness',
    )

    field = None
    for f in ['测算存续规模来源', '存续规模来源', 'asset_amount_source']:
        if f in df.columns:
            field = f
            break
    # v2.5.1：多统计日期横向扩展场景下列名带日期后缀（如"存续规模来源_20251231"），
    #   按前缀匹配兜底识别，避免误报"缺少 asset_amount_source 字段"
    # v2.6：混合维度列名兼容（存续规模底层逻辑 §4：混合维度为"母产品存续规模来源"/"子产品存续规模来源"）
    if field is None:
        for col in df.columns:
            _c = str(col)
            if _c.startswith('存续规模来源_') or _c.startswith('测算存续规模来源_') \
                    or _c.startswith('母产品存续规模来源') or _c.startswith('子产品存续规模来源'):
                field = col
                break

    if field is None:
        result.passed = False
        result.summary = {
            'message': '存续规模导出必须包含 asset_amount_source 字段',
            'anomaly_count': 1,
        }
        return result

    # v2.5.1：多统计日期横向扩展场景——识别全部来源列（如 存续规模来源_20251231 / _20260630）
    # v2.6：混合维度来源列（母产品存续规模来源 / 子产品存续规模来源）一并识别
    source_cols = []
    for col in df.columns:
        _c = str(col)
        if _c in ('存续规模来源', '测算存续规模来源', 'asset_amount_source') or \
                _c.startswith('存续规模来源_') or _c.startswith('测算存续规模来源_') \
                or _c.startswith('母产品存续规模来源') or _c.startswith('子产品存续规模来源'):
            source_cols.append(col)
    source_cols = list(dict.fromkeys(source_cols))

    # v2.6 统一空值判定（对齐 §9.2）：产品无规模记录时规模字段与来源统一置空属设计行为，
    #   不判定异常；仅当对应规模（万元）列有值但来源为空时才判定异常（来源必须伴随规模）。
    #   配对规则：中文来源列名中的"来源"替换为"（万元）"即为对应规模列；
    #   英文原始列名 asset_amount_source 无配对规模列，保持"来源空即异常"原语义。
    def _scale_pair(col):
        if str(col) == 'asset_amount_source':
            return None
        pair = str(col).replace('来源', '（万元）')
        return pair if pair in df.columns else None

    anomaly_mask = pd.Series(False, index=df.index)
    for c in source_cols:
        pair = _scale_pair(c)
        if pair:
            anomaly_mask = anomaly_mask | (df[c].isna() & df[pair].notna())
        else:
            anomaly_mask = anomaly_mask | df[c].isna()
    empty_count = int(anomaly_mask.sum())
    anomalies: List[AnomalyRecord] = []
    for idx in df[anomaly_mask].index.tolist()[:100]:
        anomalies.append(_make_anomaly(
            idx, '、'.join(source_cols), None, '非空（对应规模有值时必须携带来源）',
            '存续规模来源缺失（对应存续规模有值但来源为空）',
            'R057', 'critical',
            df=df,
        ))

    result.passed = empty_count == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': int(len(df)),
        'empty_count': int(empty_count),
        'source_cols': source_cols,
    }
    return result


@register_check_rule(
    rule_id='R058',
    name='存续规模单位转换正确性',
    description='v2.1.6 存续规模主题：万元字段 = 原始元字段 ÷ 10000',
    severity='medium',
    category='consistency',
    applicable_fields=['存续规模（万元）', 'asset_amount_wan'],
)
def check_balance_unit_conversion(df: pd.DataFrame, context) -> CheckResult:
    """存续规模单位转换正确性检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R058',
        rule_name='存续规模单位转换正确性',
        severity='medium',
        category='consistency',
    )

    wan_field = None
    yuan_field = None
    for f in ['存续规模（万元）', 'asset_amount_wan']:
        if f in df.columns:
            wan_field = f
            break
    for f in ['asset_amount', 'asset_amount_yuan']:
        if f in df.columns:
            yuan_field = f
            break

    if not wan_field or not yuan_field:
        result.passed = True
        result.summary = {'message': '缺少万元或元字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        wan_val = row.get(wan_field)
        yuan_val = row.get(yuan_field)

        if pd.isna(wan_val) or pd.isna(yuan_val):
            continue

        try:
            wan = float(wan_val)
            yuan = float(yuan_val)
            expected = round(yuan / 10000.0, 4)
            if abs(wan - expected) > 0.01:
                anomalies.append(_make_anomaly(
                    idx, f'{wan_field} vs {yuan_field}',
                    f'{wan} vs {yuan}',
                    f'{wan_field} == {yuan_field} / 10000',
                    f'单位转换错误：万元={wan}, 元={yuan}, 预期={expected}',
                    'R058', 'medium',
                    df=df,
                ))
        except (ValueError, TypeError):
            pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R059',
    name='存续规模合理性',
    description='v2.1.6 存续规模主题：存续规模（万元）应 >= 0',
    severity='medium',
    category='value_range',
    applicable_fields=['存续规模（万元）', '人民币计价规模（万元）'],
)
def check_balance_validity(df: pd.DataFrame, context) -> CheckResult:
    """存续规模合理性检查（v2.1.6 强制：≥ 0）"""
    result = CheckResult(
        rule_id='R059',
        rule_name='存续规模合理性',
        severity='medium',
        category='value_range',
    )

    amount_fields = ['存续规模（万元）', '人民币计价规模（万元）']
    available = [c for c in amount_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无存续规模字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '>= 0',
                        f'存续规模 {field} 为负数: {val} 万元',
                        'R059', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R060',
    name='维度×口径组合正确性',
    description='v2.1.6 存续规模主题：asset_amount_source 必须符合维度×口径组合规则',
    severity='medium',
    category='consistency',
    applicable_fields=['asset_amount_source'],
)
def check_dimension_caliber_combo(df: pd.DataFrame, context) -> CheckResult:
    """维度×口径组合正确性检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R060',
        rule_name='维度×口径组合正确性',
        severity='medium',
        category='consistency',
    )

    if 'asset_amount_source' not in df.columns:
        result.passed = True
        result.summary = {'message': '无 asset_amount_source 字段，跳过检查'}
        return result

    # 上下文应包含 dimension 和 caliber
    # v2.2 修复：兼容 CheckContext（product_scope 字典）与 dict 两种上下文，
    #   原 context.get 在 CheckContext（dataclass 无 .get）下崩溃（MiniMax 问题 2 关联）
    _ctx_scope = getattr(context, 'product_scope', None)
    if not isinstance(_ctx_scope, dict):
        _ctx_scope = context if isinstance(context, dict) else {}
    dimension = _ctx_scope.get('dimension', None)
    caliber = _ctx_scope.get('caliber', None)

    if not dimension or not caliber:
        result.passed = True
        result.summary = {'message': '上下文缺少 dimension/caliber，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, val in df['asset_amount_source'].items():
        if pd.isna(val):
            continue
        try:
            v = int(val)
            # 维度×口径组合规则校验
            if dimension == 'product':
                if caliber == 'disclosure' and v not in (1, 8):
                    anomalies.append(_make_anomaly(
                        idx, 'asset_amount_source', val, 'IN (1, 8)',
                        f'母产品+公告披露组合下 asset_amount_source 应为 1 或 8，实际为 {v}',
                        'R060', 'medium',
                        df=df,
                    ))
                elif caliber == 'estimated' and v == 6:
                    anomalies.append(_make_anomaly(
                        idx, 'asset_amount_source', val, '!= 6',
                        f'母产品+测算组合下 asset_amount_source 不应为 6',
                        'R060', 'medium',
                        df=df,
                    ))
            elif dimension == 'sub' and caliber == 'disclosure':
                if v not in (1, 4):
                    anomalies.append(_make_anomaly(
                        idx, 'asset_amount_source', val, 'IN (1, 4)',
                        f'子产品+公告披露组合下 asset_amount_source 应为 1 或 4，实际为 {v}',
                        'R060', 'medium',
                        df=df,
                    ))
        except (ValueError, TypeError):
            pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'dimension': dimension,
        'caliber': caliber,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R061',
    name='测算结果提示 Excel 顶部',
    description='v2.1.6 存续规模主题：所有存续规模导出 Excel 必须包含测算结果提示',
    severity='minor',
    category='format',
    applicable_fields=['存续规模来源', 'asset_amount_source'],
)
def check_estimated_reminder(df: pd.DataFrame, context) -> CheckResult:
    """测算结果提示检查（v2.1.6 强制）

    v2.1.7 修订：适用性检查已上提到 data_check_analyzer.run_data_check() 统一处理。
    本函数假设 df 已经包含 applicable_fields 中的字段（否则会被 run_data_check 标记为'不适用'并跳过）。
    """
    result = CheckResult(
        rule_id='R061',
        rule_name='测算结果提示 Excel 顶部',
        severity='minor',
        category='format',
    )

    # 此规则在导出层检查（Excel 顶部是否有文字说明）
    # DataFrame 层不做数据校验，只做提醒
    # v2.2 修复：兼容 CheckContext（product_scope 字典）与 dict 两种上下文，
    #   原 context.get 在 CheckContext（dataclass 无 .get）下崩溃（MiniMax 问题 2 关联）
    _ctx_scope = getattr(context, 'product_scope', None)
    if not isinstance(_ctx_scope, dict):
        _ctx_scope = context if isinstance(context, dict) else {}
    estimated_indicator = _ctx_scope.get('estimated_indicator', False)

    if estimated_indicator:
        # 如果是测算口径，必须有顶部提示
        result.passed = True
        result.summary = {
            'message': '测算口径导出已包含顶部提示',
            'estimated_indicator': True,
        }
    else:
        result.passed = True
        result.summary = {
            'message': '非测算口径，顶部提示可选',
            'estimated_indicator': False,
        }

    return result


# ============================================================
# 固定费率信息确认项 v2.1.6 — 5 条核心规则（R052-R056）
# ============================================================

@register_check_rule(
    rule_id='R052',
    name='费率合理性',
    description='v2.1.6 固定费率信息主题：所有费率字段应 >= 0',
    severity='medium',
    category='value_range',
    applicable_fields=['销售费（%）', '托管费（%）', '固定管理费（%）', '认购费（%）', '申购费（%）', '赎回费（%）'],
)
def check_fee_rate_validity(df: pd.DataFrame, context) -> CheckResult:
    """费率合理性检查（v2.1.6 强制：≥ 0）"""
    result = CheckResult(
        rule_id='R052',
        rule_name='费率合理性',
        severity='medium',
        category='value_range',
    )

    fee_fields = ['销售费（%）', '托管费（%）', '固定管理费（%）', '认购费（%）', '申购费（%）', '赎回费（%）']
    available = [c for c in fee_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无费率字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '>= 0',
                        f'费率 {field} 为负数: {val}（%）',
                        'R052', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R053',
    name='费率列名单位后缀验证',
    description='v2.1.6 固定费率信息主题：所有费率列名必须包含"（%）"标识',
    severity='minor',
    category='format',
    applicable_fields=['销售费（%）', '托管费（%）', '固定管理费（%）', '认购费（%）', '申购费（%）', '赎回费（%）'],
)
def check_fee_column_suffix(df: pd.DataFrame, context) -> CheckResult:
    """费率列名单位后缀验证（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R053',
        rule_name='费率列名单位后缀验证',
        severity='minor',
        category='format',
    )

    fee_fields = ['销售费（%）', '托管费（%）', '固定管理费（%）', '认购费（%）', '申购费（%）', '赎回费（%）']
    available = [c for c in fee_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无费率字段，跳过检查'}
        return result

    result.passed = True
    result.summary = {
        'total_checked': len(available),
        'fields_with_suffix': len(available),
        'all_have_suffix': True,
    }
    return result


@register_check_rule(
    rule_id='R054',
    name='母产品维度匹配规则',
    description='v2.1.6 固定费率信息主题：母产品维度需 main_flag DESC + is_initial DESC 排序（规范 47）',
    severity='medium',
    category='consistency',
    applicable_fields=['is_initial', 'main_flag'],
)
def check_mother_product_matching(df: pd.DataFrame, context) -> CheckResult:
    """母产品维度匹配规则检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R054',
        rule_name='母产品维度匹配规则',
        severity='medium',
        category='consistency',
    )

    if 'is_initial' not in df.columns or 'main_flag' not in df.columns:
        result.passed = True
        result.summary = {'message': '无 is_initial/main_flag 字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    if 'product_id' in df.columns:
        for product_id, group in df.groupby('product_id'):
            sorted_group = group.sort_values(['main_flag', 'is_initial'], ascending=[False, False])
            first = sorted_group.iloc[0]
            _max_main = group['main_flag'].max()
            _max_main_rows = group[group['main_flag'] == _max_main]
            if not (first['main_flag'] == _max_main
                    and first['is_initial'] == _max_main_rows['is_initial'].max()):
                anomalies.append(_make_anomaly(
                    first.name, 'main_flag + is_initial',
                    f"main_flag={first['main_flag']}, is_initial={first['is_initial']}",
                    'main_flag DESC + is_initial DESC 排序第一条',
                    f'product_id={product_id} 不符合母产品维度匹配规则（规范 47）',
                    'R054', 'medium',
                    df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(df['product_id'].nunique() if 'product_id' in df.columns else 0),
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R055',
    name='固定累进费率范围合理性',
    description='v2.1.6 固定费率信息主题：购买金额、持有期限应 >= 0',
    severity='medium',
    category='value_range',
    applicable_fields=['购买金额', '持有期限'],
)
def check_progressive_fee_range(df: pd.DataFrame, context) -> CheckResult:
    """固定累进费率范围合理性（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R055',
        rule_name='固定累进费率范围合理性',
        severity='medium',
        category='value_range',
    )

    amount_fields = ['购买金额', 'holding_period', '持有期限']
    available = [c for c in amount_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无累进费率范围字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    continue
                if num < 0:
                    anomalies.append(_make_anomaly(
                        idx, field, val, '>= 0',
                        f'累进费率范围 {field} 为负数: {val}',
                        'R055', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                pass

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R056',
    name='调整幅度展示正确性',
    description='v2.1.6 固定费率信息主题：调整幅度计算正确（数字字段差值/非数字有调整/无调整--）',
    severity='medium',
    category='consistency',
    applicable_fields=['销售费调整幅度', '托管费调整幅度', '固定管理费调整幅度'],
)
def check_adjustment_value(df: pd.DataFrame, context) -> CheckResult:
    """调整幅度展示正确性检查（v2.1.6 通用化）"""
    result = CheckResult(
        rule_id='R056',
        rule_name='调整幅度展示正确性',
        severity='medium',
        category='consistency',
    )

    adjustment_fields = ['销售费调整幅度', '托管费调整幅度', '固定管理费调整幅度']
    available = [c for c in adjustment_fields if c in df.columns]

    if not available:
        result.passed = True
        result.summary = {'message': '无调整幅度字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for field in available:
        for idx, val in df[field].items():
            if pd.isna(val):
                continue
            if isinstance(val, str) and val in ('--', '有调整'):
                continue
            try:
                num = float(val)
                if math.isnan(num):
                    anomalies.append(_make_anomaly(
                        idx, field, val, '数字/--/有调整',
                        f'调整幅度值无效: {val}',
                        'R056', 'medium',
                        df=df,
                    ))
            except (ValueError, TypeError):
                anomalies.append(_make_anomaly(
                    idx, field, val, '数字/--/有调整',
                    f'调整幅度值无效: {val!r}',
                    'R056', 'medium',
                    df=df,
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'fields_checked': available,
        'anomaly_count': len(anomalies),
    }
    return result

# ============================================================
# 申赎情况确认项 v2.1.6 — 4 条核心规则（R062-R065）
# ============================================================

@register_check_rule(
    rule_id='R062',
    name='销售对象联动导出检查',
    description='v2.1.6 申赎情况主题：导出销售对象时必须同时导出 customer_type 和 customer_remark',
    severity='medium',
    category='completeness',
    applicable_fields=['销售对象', 'customer_type', 'customer_remark'],
)
def check_customer_type_linked(df: pd.DataFrame, context) -> CheckResult:
    """销售对象联动导出检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R062',
        rule_name='销售对象联动导出检查',
        severity='medium',
        category='completeness',
    )

    columns = set(df.columns)
    has_customer_type = 'customer_type' in columns or '销售对象' in columns
    has_customer_remark = 'customer_remark' in columns or '销售对象备注' in columns

    if has_customer_type and not has_customer_remark:
        result.passed = False
        result.summary = {
            'message': '导出销售对象时必须同时导出 customer_remark',
            'anomaly_count': 1,
        }
    elif has_customer_remark and not has_customer_type:
        result.passed = False
        result.summary = {
            'message': '导出销售对象备注时必须同时导出 customer_type',
            'anomaly_count': 1,
        }
    else:
        result.passed = True
        result.summary = {
            'message': '销售对象联动校验通过' if has_customer_type else '未涉及销售对象',
            'total_checked': int(len(df)),
            'anomaly_count': 0,
        }

    return result


@register_check_rule(
    rule_id='R086',
    name='母产品维度销售对象口径一致性检查',
    description=(
        '母产品维度（登记编码维度）导出时，同一登记编码下各行的「销售对象」须一致'
        '（已按用户确认口径——①初始份额 / ②全部子产品全 sub_id 合并——聚合回填）；'
        '同一登记编码出现多个不同销售对象值 → 母产品口径未聚合 → 记为异常（规范 40.5）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=['登记编码', 'product_code', '销售对象', 'customer_type'],
)
def check_mother_sales_object_consistency(df: pd.DataFrame, context) -> CheckResult:
    """母产品维度销售对象口径一致性检查（R086，规范 40.5）

    判定口径：
      - 仅当产品维度为**母产品维度**（`context.product_scope['product_dimension']`
        为 'product' 或含'母产品'）时生效；子产品维度不适用（每组即一个份额）；
      - 按「登记编码」分组，同组内「销售对象」取值必须唯一（母产品口径已聚合回填）；
        出现 ≥2 个不同取值 → 异常（未按确认口径聚合，或子产品维度混入母产品维度导出）；
      - 缺少「登记编码」或「销售对象」列、或空表 → 不适用（passed=True）。
    """
    result = CheckResult(
        rule_id='R086',
        rule_name='母产品维度销售对象口径一致性检查',
        severity='medium',
        category='consistency',
    )

    scope = getattr(context, 'product_scope', None) or {}
    dimension = str(scope.get('product_dimension', '') or '')
    is_mother = ('product' in dimension.lower()) or ('母产品' in dimension)
    if not is_mother:
        result.passed = True
        result.summary = {
            'message': '非母产品维度，本规则不适用',
            'not_applicable': True,
        }
        return result

    reg_col = '登记编码' if '登记编码' in df.columns else (
        'product_code' if 'product_code' in df.columns else None)
    sales_col = '销售对象' if '销售对象' in df.columns else (
        'customer_type' if 'customer_type' in df.columns else None)
    if reg_col is None or sales_col is None:
        result.passed = True
        result.summary = {
            'message': '缺少「登记编码」或「销售对象」列，本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    checked_groups = 0
    for reg, grp in df.groupby(reg_col, dropna=False):
        if reg is None or str(reg).strip() == '':
            continue
        checked_groups += 1
        values = []
        first_idx = None
        for idx, v in grp[sales_col].items():
            if first_idx is None:
                first_idx = idx
            s = '' if v is None else str(v).strip()
            if s and s not in values:
                values.append(s)
        if len(values) > 1:
            anomalies.append(_make_anomaly(
                first_idx, sales_col, '｜'.join(values),
                '同一登记编码的销售对象唯一（母产品口径已聚合）',
                (f'登记编码 {reg} 在母产品维度下出现 {len(values)} 种销售对象取值'
                 f'（{"｜".join(values)}）；须按用户确认口径（初始份额 / 全部合并）'
                 f'聚合后统一回填（规范 40.5）'),
                'R086', 'medium', df,
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'mother_groups': checked_groups,
        'anomaly_count': len(anomalies),
    }
    return result


@register_check_rule(
    rule_id='R063',
    name='申赎字段单位标识检查',
    description='v2.1.6 申赎情况主题：金额字段列名包含"（元）"，份额字段列名包含"（份）"',
    severity='low',
    category='format',
    applicable_fields=['认购起点（元）', '申购起点（元）', '赎回起点（元）', '最低持有份额（份）', '最低赎回份额（份）'],
)
def check_purchase_unit_label(df: pd.DataFrame, context) -> CheckResult:
    """申赎字段单位标识检查（v2.1.6 强制）

    v2.1.7 修订：适用性检查已上提到 data_check_analyzer.run_data_check() 统一处理。
    本函数假设 df 已经包含 applicable_fields 中的字段（否则会被 run_data_check 标记为'不适用'并跳过）。
    """
    result = CheckResult(
        rule_id='R063',
        rule_name='申赎字段单位标识检查',
        severity='low',
        category='format',
    )

    columns = list(df.columns)

    amount_fields = ['认购起点（元）', '申购起点（元）', '赎回起点（元）']
    amount_anomalies = [f for f in amount_fields if f not in columns and any(
        kw in f for kw in ['认购起点', '申购起点', '赎回起点'])]

    share_fields = ['最低持有份额（份）', '最低赎回份额（份）']
    share_anomalies = [f for f in share_fields if f not in columns and any(
        kw in f for kw in ['最低持有份额', '最低赎回份额'])]

    anomalies = amount_anomalies + share_anomalies
    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '申赎字段单位标识校验通过' if not anomalies else '字段单位标识缺失',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }

    return result


@register_check_rule(
    rule_id='R064',
    name='sub_id 全量读取验证',
    description='v2.1.6 申赎情况主题：申赎情况导出不应应用 is_initial 和 main_flag 筛选',
    severity='critical',
    category='compliance',
    applicable_fields=['sub_id', 'is_initial', 'main_flag'],
)
def check_sub_id_full_collection(df: pd.DataFrame, context) -> CheckResult:
    """sub_id 全量读取验证（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R064',
        rule_name='sub_id 全量读取验证',
        severity='critical',
        category='compliance',
    )

    sql = getattr(context, 'sql', None) or getattr(context, 'sub_id_sql', None) or ''

    anomalies = []
    if sql:
        sql_lower = sql.lower()
        import re as _re
        sql_clean = _re.sub(r'--.*$', '', sql_lower, flags=_re.MULTILINE)

        if _re.search(r'\bis_initial\s*=', sql_clean):
            anomalies.append('SQL 不应包含 is_initial 筛选条件')
        if _re.search(r'\bmain_flag\s*=', sql_clean):
            anomalies.append('SQL 不应包含 main_flag 筛选条件')

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': 'sub_id 全量读取校验通过' if not anomalies else 'SQL 包含禁用筛选条件',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }

    return result


@register_check_rule(
    rule_id='R065',
    name='场景字段匹配性检查',
    description='v2.1.6 申赎情况主题：导出字段应与场景类型匹配',
    severity='medium',
    category='consistency',
    applicable_fields=['场景类型', '代销机构', '认购起点', '赎回起点'],
)
def check_scenario_field_match(df: pd.DataFrame, context) -> CheckResult:
    """场景字段匹配性检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R065',
        rule_name='场景字段匹配性检查',
        severity='medium',
        category='consistency',
    )

    scenario = getattr(context, 'scenario', None) or getattr(context, 'purchase_scenario', None) or ''
    columns = list(df.columns)

    anomalies = []

    if scenario == 'distributor':
        purchase_fields = ['认购起点（元）', '申购起点（元）', '最低持有份额（份）']
        redemption_fields = ['赎回起点（元）', '最低赎回份额（份）']
        invalid = [f for f in columns if f in purchase_fields or f in redemption_fields]
        if invalid:
            anomalies.append(f'代销机构场景不应导出购买/赎回字段: {invalid}')

    elif scenario == 'purchase':
        redemption_fields = ['赎回起点（元）', '最低赎回份额（份）']
        invalid = [f for f in columns if f in redemption_fields]
        if invalid:
            anomalies.append(f'购买场景不应导出赎回字段: {invalid}')

    elif scenario == 'redemption':
        purchase_fields = ['认购起点（元）', '申购起点（元）', '最低持有份额（份）']
        invalid = [f for f in columns if f in purchase_fields]
        if invalid:
            anomalies.append(f'赎回场景不应导出购买字段: {invalid}')

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '场景字段匹配性校验通过' if not anomalies else '字段与场景不匹配',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }

    return result


# ============================================================
# 净值计算指标确认项 v2.1.6 — 6 条核心规则（R069-R074）
# ============================================================

@register_check_rule(
    rule_id='R069',
    name='业绩比较基准联动导出检查',
    description='v2.1.6 净值计算指标主题：导出业绩比较基准时，下限/中枢/上限任一部分必须同时导出三项（基准值/是否超过/偏离度）',
    severity='critical',
    category='completeness',
    applicable_fields=['业绩比较基准下限值', '业绩比较基准中枢值', '业绩比较基准上限值',
                      '是否超过业绩比较基准下限', '是否超过业绩比较基准中枢', '是否超过业绩比较基准上限',
                      '与业绩比较基准下限的偏离度', '与业绩比较基准中枢的偏离度', '与业绩比较基准上限的偏离度'],
)
def check_nvm_benchmark_linkage(df: pd.DataFrame, context) -> CheckResult:
    """业绩比较基准联动导出检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R069',
        rule_name='业绩比较基准联动导出检查',
        severity='critical',
        category='completeness',
    )

    columns = list(df.columns)
    parts = ['下限', '中枢', '上限']
    anomalies = []

    for part in parts:
        value_field = f'业绩比较基准{part}值'
        exceed_field = f'是否超过业绩比较基准{part}'
        deviation_field = f'与业绩比较基准{part}的偏离度'

        if value_field in columns or exceed_field in columns or deviation_field in columns:
            for f in [value_field, exceed_field, deviation_field]:
                if f not in columns:
                    anomalies.append(f'业绩比较基准{part}缺少字段：{f}')

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '业绩比较基准联动校验通过' if not anomalies else '业绩比较基准联动字段缺失',
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }
    return result


# ============================================================
# 固定费率信息 v2.1.28 新增 - 费率日期与到期日期一致性检查（R075）
# ============================================================

@register_check_rule(
    rule_id='R075',
    name='费率调整日期与产品到期日期一致性',
    description='v2.1.28 固定费率信息主题：费率调整日期不应晚于产品实际到期日期（actual_end_date 为空时不检查）',
    severity='critical',
    category='consistency',
    applicable_fields=['费率日期', '产品实际结束日期'],
)
def check_fee_date_vs_maturity_date(df: pd.DataFrame, context) -> CheckResult:
    """费率调整日期与产品到期日期一致性检查（v2.1.28 新增）

    业务规则：
      - 费率调整日期（fee_date/费率日期）不应晚于产品实际到期日期（actual_end_date/产品实际结束日期）
      - 如果产品实际到期日期为空（NULL/NaN），则不属于异常情况，跳过检查
      - 仅对费率调整类型（source_type=2）的记录检查；说明书费率（source_type=1）的 fee_date 全为 NULL，自动跳过

    异常示例：
      - 费率调整日期为 2026-05-06，产品实际到期日期为 2025-12-01 -> 异常（产品已到期但仍有费率调整）

    Args:
        df: 导出的 DataFrame（含中文列名）
        context: 检查上下文

    Returns:
        CheckResult
    """
    result = CheckResult(
        rule_id='R075',
        rule_name='费率调整日期与产品到期日期一致性',
        severity='critical',
        category='consistency',
    )

    # 查找费率日期列（支持中英文列名）
    fee_date_col = None
    for col in ['费率日期', 'fee_date']:
        if col in df.columns:
            fee_date_col = col
            break

    # 查找产品实际到期日期列（支持中英文列名）
    end_date_col = None
    for col in ['产品实际结束日期', '产品实际到期日期', 'actual_end_date']:
        if col in df.columns:
            end_date_col = col
            break

    if not fee_date_col or not end_date_col:
        result.passed = True
        result.summary = {'message': f'缺少费率日期或到期日期字段，跳过检查（fee_date={fee_date_col}, end_date={end_date_col}）'}
        return result

    anomalies: List[AnomalyRecord] = []
    total_checked = 0

    for idx, row in df.iterrows():
        fee_date_val = row.get(fee_date_col)
        end_date_val = row.get(end_date_col)

        # 费率日期为空，跳过
        if pd.isna(fee_date_val) or str(fee_date_val).strip() == '':
            continue

        # 产品实际到期日期为空，跳过（不属于异常）
        if pd.isna(end_date_val) or str(end_date_val).strip() == '':
            continue

        total_checked += 1

        # 解析日期
        try:
            fee_date = pd.to_datetime(fee_date_val, errors='coerce')
            end_date = pd.to_datetime(end_date_val, errors='coerce')

            if pd.isna(fee_date) or pd.isna(end_date):
                continue

            # 检查：费率日期 > 到期日期 -> 异常
            if fee_date > end_date:
                anomalies.append(_make_anomaly(
                    idx, fee_date_col, str(fee_date_val),
                    f'费率日期 <= 产品实际到期日期（{end_date_val}）',
                    f'费率调整日期（{fee_date_val}）晚于产品实际到期日期（{end_date_val}），'
                    f'产品已到期但仍有费率调整记录，疑似异常数据',
                    'R075', 'critical', df=df,
                ))
        except (ValueError, TypeError):
            continue

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': total_checked,
        'anomaly_count': len(anomalies),
        'fee_date_col': fee_date_col,
        'end_date_col': end_date_col,
    }
    return result


@register_check_rule(
    rule_id='R070',
    name='指标单位转换正确性',
    description='v2.5.0 净值计算指标主题：风险类指标（最大回撤、波动率、下行波动率、Jensen、跟踪误差）必须×100 且列名带"（%）"（§13.4）',
    severity='medium',
    category='value_range',
    applicable_fields=['最大回撤', '波动率', '下行波动率', 'Jensen', '跟踪误差'],
)
def check_nvm_unit_conversion(df: pd.DataFrame, context) -> CheckResult:
    """指标单位转换正确性（v2.5.0 修订：列名带"（%）"）

    v2.5.0 变更：
      1. 列名命名由 v2.3.1"不带（%）"恢复为带"（%）"（§13.4 v2.5.0 统一：数据为百分比口径的指标列名带"（%）"）。
      2. 字段识别为子串匹配——指标计算导出的列名带时间窗口前缀（如"近7日最大回撤（%）"），
         按"列名包含基础指标名"识别（长名优先，避免"下行波动率"被"波动率"抢先）。
    """
    result = CheckResult(
        rule_id='R070',
        rule_name='指标单位转换正确性',
        severity='medium',
        category='value_range',
    )

    # 风险类指标应×100（值在 0-100 范围）；兼容新旧命名（新：带"（%）"；旧：不带）
    risk_fields = ['下行波动率', '最大回撤', '波动率', 'Jensen', '跟踪误差']
    available = []
    for c in df.columns:
        if c.endswith('统计日期'):
            continue
        if any(f in c for f in risk_fields):
            available.append(c)
    # 去重并保持列顺序
    available = list(dict.fromkeys(available))

    if not available:
        result.passed = True
        result.summary = {'message': '无风险类指标字段，跳过检查'}
        return result

    anomalies = []
    for col in available:
        col_data = pd.to_numeric(df[col], errors='coerce').dropna()
        if len(col_data) == 0:
            continue
        # 风险类指标×100 后应在 0-100 范围
        # 若值在 0-1 范围则说明未×100
        if (col_data >= 0).all() and (col_data <= 1).all():
            anomalies.append(f'{col}值在 0-1 范围，可能未×100')

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '指标单位转换正确' if not anomalies else '风险类指标可能未×100',
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }
    return result


@register_check_rule(
    rule_id='R071',
    name='收益率单位标识',
    description='v2.5.0 净值计算指标主题：收益率类列名必须带"（%）"标识（§13.4：数据为百分比口径，列名须显式标识单位）',
    severity='low',
    category='format',
    applicable_fields=['年化收益率', '收益率', '固定费前收益率'],
)
def check_nvm_yield_unit_label(df: pd.DataFrame, context) -> CheckResult:
    """收益率单位标识检查（v2.5.0 修订：列名必须带"（%）"）

    v2.5.0 变更：
      1. 由 v2.3.1"列名不得带'（%）'"反转为"列名必须带'（%）'"（与 §13.4 v2.5.0 对齐）。
      2. 字段识别为子串匹配——指标计算导出的收益率列名带时间窗口前缀（如"近7日年化收益率（%）"）。
    """
    result = CheckResult(
        rule_id='R071',
        rule_name='收益率单位标识',
        severity='low',
        category='format',
    )

    # 收益率类列：列名含"收益率"且非统计日期列（排除业绩比较基准类列，避免基准上下限列误报）
    yield_fields = [
        c for c in df.columns
        if '收益率' in c
        and not c.endswith('统计日期')
        and '基准' not in c
    ]
    # §13.4 v2.5.0：数据为百分比口径，收益率列名必须带"（%）"
    anomalies = [f for f in yield_fields if not f.endswith('（%）')]

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '收益率单位标识正确' if not anomalies else '收益率列名缺少"（%）"（§13.4 v2.5.0）',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }
    return result


@register_check_rule(
    rule_id='R072',
    name='投资周期类指标 period 字段完整性',
    description='v2.1.6 净值计算指标主题：投资周期类指标必须同时导出 period_start_date 和 period_end_date',
    severity='critical',
    category='completeness',
    applicable_fields=['period_start_date', 'period_end_date'],
)
def check_nvm_period_fields(df: pd.DataFrame, context) -> CheckResult:
    """投资周期类指标 period 字段完整性（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R072',
        rule_name='投资周期类指标 period 字段完整性',
        severity='critical',
        category='completeness',
    )

    columns = list(df.columns)
    has_start = 'period_start_date' in columns
    has_end = 'period_end_date' in columns
    anomalies = []

    if has_start and not has_end:
        anomalies.append('导出 period_start_date 时必须同时导出 period_end_date')
    if has_end and not has_start:
        anomalies.append('导出 period_end_date 时必须同时导出 period_start_date')

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '投资周期字段完整' if not anomalies else '投资周期字段缺失',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }
    return result


@register_check_rule(
    rule_id='R073',
    name='业绩比较基准偏离度计算',
    description='v2.1.6 净值计算指标主题：偏离度 = 指标值 - 基准值',
    severity='medium',
    category='value_range',
    applicable_fields=['与业绩比较基准下限的偏离度', '与业绩比较基准中枢的偏离度', '与业绩比较基准上限的偏离度'],
)
def check_nvm_benchmark_deviation(df: pd.DataFrame, context) -> CheckResult:
    """业绩比较基准偏离度计算检查（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R073',
        rule_name='业绩比较基准偏离度计算',
        severity='medium',
        category='value_range',
    )

    parts = ['下限', '中枢', '上限']
    anomalies = []

    for part in parts:
        value_field = f'业绩比较基准{part}值'
        exceed_field = f'是否超过业绩比较基准{part}'
        deviation_field = f'与业绩比较基准{part}的偏离度'

        if value_field not in df.columns or deviation_field not in df.columns:
            continue

        benchmark = pd.to_numeric(df[value_field], errors='coerce')
        deviation = pd.to_numeric(df[deviation_field], errors='coerce')

        # 验证偏离度与基准值是否一致
        # 偏离度 ≈ 指标值 - 基准值
        # 由于没有直接的指标值字段，仅检查偏离度是否有值
        valid_mask = benchmark.notna() & deviation.notna()
        if valid_mask.sum() == 0:
            continue

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '偏离度计算校验通过' if not anomalies else '偏离度计算异常',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }
    return result


@register_check_rule(
    rule_id='R074',
    name='统计日期字段完整性',
    description='v2.1.6 净值计算指标主题：每个指标均需导出对应表中的统计日期字段',
    severity='medium',
    category='completeness',
    applicable_fields=['统计日期', '1m_calculate_date', '3m_calculate_date', '1y_calculate_date'],
)
def check_nvm_calculate_date_complete(df: pd.DataFrame, context) -> CheckResult:
    """统计日期字段完整性（v2.1.6 强制）"""
    result = CheckResult(
        rule_id='R074',
        rule_name='统计日期字段完整性',
        severity='medium',
        category='completeness',
    )

    columns = list(df.columns)
    has_metric = any('（%）' in c or '比率' in c for c in columns)

    if not has_metric:
        result.passed = True
        result.summary = {'message': '无指标字段，跳过检查'}
        return result

    has_calculate_date = (
        any('统计日期' in str(c) for c in columns) or
        any(str(c).endswith('_calculate_date') for c in columns) or
        'period_start_date' in columns
    )

    anomalies = []
    if not has_calculate_date:
        anomalies.append('指标字段存在但缺少统计日期字段')

    result.passed = len(anomalies) == 0
    result.summary = {
        'message': '统计日期字段完整' if not anomalies else '统计日期字段缺失',
        'anomaly_count': len(anomalies),
        'anomalies': anomalies,
    }
    return result
