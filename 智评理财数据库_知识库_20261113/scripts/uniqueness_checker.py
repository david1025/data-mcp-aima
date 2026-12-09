#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
uniqueness_checker - 唯一性检查引擎

版本: v1.0.0
创建日期: 2026-07-24

功能：
  根据用户通过互动确认项确认的唯一性检查字段组合，
  对导出数据进行重复检测，生成异常记录供检查报告使用。

核心流程：
  1. 用户通过 AskUserQuestion 确认唯一性检查字段组合
  2. 导出数据后，本引擎按确认的字段组合检测重复
  3. 发现重复 -> 记录异常 -> AI 判断是否需要重新导出

默认选项（多选）：
  ①登记编码
  ②发行机构销售代码
  ③涉及的统计日期（净值统计日期、货架统计日期等，可多选）
  ④用户自行输入
"""

__version__ = '1.0.0'

import pandas as pd
from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass, field


# ============================================================
# 常量定义
# ============================================================

# 预置唯一性检查字段选项
UNIQUENESS_OPTION_REGISTER_CODE = '登记编码'
UNIQUENESS_OPTION_SALE_CODE = '发行机构销售代码'
UNIQUENESS_OPTION_STAT_DATE = '涉及的统计日期'
UNIQUENESS_OPTION_CUSTOM = '用户自行输入'

# 常见统计日期字段候选
STAT_DATE_CANDIDATES = [
    '净值统计日期', '净值日期',
    '货架统计日期', '采集日期',
    '收益率统计日期', '万份收益统计日期',
    '最大回撤统计日期',
    '规模统计日期',
    '费率日期',
    '统计日期', '指标日期', '数据日期',
]

# 默认唯一性检查字段组合（用户未确认时使用）
DEFAULT_UNIQUENESS_FIELDS = [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_SALE_CODE]


# ============================================================
# 数据结构
# ============================================================

@dataclass
class UniquenessViolation:
    """唯一性违规记录"""
    row_index: int                    # 行索引
    key_values: Dict[str, Any]        # 重复的字段值组合
    duplicate_count: int              # 该组合的重复行数
    duplicate_row_indices: List[int]  # 所有重复行的索引
    message: str = ''                 # 违规描述


@dataclass
class UniquenessCheckResult:
    """唯一性检查结果"""
    passed: bool
    key_fields: List[str]             # 实际用于检查的字段列表
    total_rows: int
    unique_rows: int
    duplicate_rows: int
    violations: List[UniquenessViolation] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# 唯一性检查字段解析
# ============================================================

def resolve_uniqueness_fields(
    selected_options: List[str],
    stat_date_types: Optional[List[str]] = None,
    custom_fields: Optional[List[str]] = None,
    available_columns: Optional[List[str]] = None,
) -> List[str]:
    """将用户确认的选项解析为实际字段列表

    Args:
        selected_options: 用户选择的基础选项（①登记编码 ②发行机构销售代码 ③涉及的统计日期 ④用户自行输入）
        stat_date_types: 选择的统计日期类型（当选择了③时，具体哪些统计日期）
        custom_fields: 用户自行输入的字段（当选择了④时）
        available_columns: 数据中实际存在的列名（用于过滤不存在的字段）

    Returns:
        List[str]: 实际用于唯一性检查的字段列表
    """
    fields = []

    for opt in selected_options:
        if opt == UNIQUENESS_OPTION_REGISTER_CODE:
            if UNIQUENESS_OPTION_REGISTER_CODE not in fields:
                fields.append(UNIQUENESS_OPTION_REGISTER_CODE)
        elif opt == UNIQUENESS_OPTION_SALE_CODE:
            if UNIQUENESS_OPTION_SALE_CODE not in fields:
                fields.append(UNIQUENESS_OPTION_SALE_CODE)
        elif opt == UNIQUENESS_OPTION_STAT_DATE:
            # 添加用户选择的具体统计日期字段
            if stat_date_types:
                for sd in stat_date_types:
                    if sd not in fields:
                        fields.append(sd)
            else:
                # 未指定具体统计日期，自动检测数据中存在的统计日期字段
                if available_columns:
                    for col in available_columns:
                        if col in STAT_DATE_CANDIDATES and col not in fields:
                            fields.append(col)
        elif opt == UNIQUENESS_OPTION_CUSTOM:
            if custom_fields:
                for cf in custom_fields:
                    if cf not in fields:
                        fields.append(cf)

    # 过滤掉数据中不存在的字段
    if available_columns:
        fields = [f for f in fields if f in available_columns]

    # 如果解析后为空，回退到默认组合
    if not fields:
        fields = list(DEFAULT_UNIQUENESS_FIELDS)
        if available_columns:
            fields = [f for f in fields if f in available_columns]

    return fields


def resolve_uniqueness_combo(
    choice: str,
    stat_date_types: Optional[List[str]] = None,
    custom_fields: Optional[List[str]] = None,
    available_columns: Optional[List[str]] = None,
) -> List[str]:
    """v2.1.17 新增：从5种预置组合选项编号解析为实际字段列表

    替代旧的"多选单字段"模式，支持新的5种预置组合选项：
      ①登记编码 + 发行机构销售代码
      ②登记编码
      ③登记编码 + 发行机构销售代码 + 特定日期
      ④登记编码 + 特定日期
      ⑤用户自行输入

    Args:
        choice: 选项编号（'1'-'5'）
        stat_date_types: 当选择③或④时，具体的统计日期类型列表
        custom_fields: 当选择⑤时，用户自行输入的字段列表
        available_columns: 数据中实际存在的列名（用于过滤不存在的字段）

    Returns:
        List[str]: 实际用于唯一性检查的字段列表
    """
    combo_map = {
        '1': [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_SALE_CODE],
        '2': [UNIQUENESS_OPTION_REGISTER_CODE],
        '3': [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_SALE_CODE,
              UNIQUENESS_OPTION_STAT_DATE],
        '4': [UNIQUENESS_OPTION_REGISTER_CODE, UNIQUENESS_OPTION_STAT_DATE],
        '5': [UNIQUENESS_OPTION_CUSTOM],
    }

    if choice not in combo_map:
        choice = '1'  # 回退到默认

    selected_options = combo_map[choice]
    return resolve_uniqueness_fields(
        selected_options=selected_options,
        stat_date_types=stat_date_types,
        custom_fields=custom_fields,
        available_columns=available_columns,
    )


# ============================================================
# 唯一性检查引擎
# ============================================================

def check_uniqueness(df: pd.DataFrame, key_fields: List[str]) -> UniquenessCheckResult:
    """对数据执行唯一性检查

    检查 key_fields 字段组合是否存在重复。
    如果存在重复，生成违规记录，AI 根据结果判断是否需要重新导出。

    Args:
        df: 导出的数据
        key_fields: 唯一性检查字段列表

    Returns:
        UniquenessCheckResult: 检查结果
    """
    # 验证字段存在性
    missing_fields = [f for f in key_fields if f not in df.columns]
    if missing_fields:
        return UniquenessCheckResult(
            passed=True,
            key_fields=key_fields,
            total_rows=len(df),
            unique_rows=len(df),
            duplicate_rows=0,
            summary={
                'message': f'字段 {missing_fields} 不存在于数据中，跳过唯一性检查',
                'missing_fields': missing_fields,
                'skip_reason': 'missing_fields',
            },
        )

    # 检测重复
    dup_mask = df.duplicated(subset=key_fields, keep=False)
    dup_df = df[dup_mask]

    violations: List[UniquenessViolation] = []
    if not dup_df.empty:
        # 按重复键分组
        for key_tuple, group in dup_df.groupby(key_fields, dropna=False):
            key_values = {f: v for f, v in zip(key_fields, key_tuple) if isinstance(key_tuple, tuple)}
            if not isinstance(key_tuple, tuple):
                key_values = {key_fields[0]: key_tuple}

            violations.append(UniquenessViolation(
                row_index=int(group.index[0]),
                key_values=key_values,
                duplicate_count=len(group),
                duplicate_row_indices=[int(i) for i in group.index],
                message=f'字段组合 {key_fields} 存在重复：{key_values}，共 {len(group)} 行',
            ))

    total = len(df)
    unique_count = total - len(dup_df)
    duplicate_count = len(dup_df)

    return UniquenessCheckResult(
        passed=len(violations) == 0,
        key_fields=key_fields,
        total_rows=total,
        unique_rows=unique_count,
        duplicate_rows=duplicate_count,
        violations=violations,
        summary={
            'key_fields': key_fields,
            'total_rows': total,
            'unique_rows': unique_count,
            'duplicate_rows': duplicate_count,
            'violation_count': len(violations),
            'needs_reexport': len(violations) > 0,
        },
    )


# ============================================================
# 重新导出判断
# ============================================================

def should_reexport(result: UniquenessCheckResult) -> Tuple[bool, str]:
    """根据唯一性检查结果判断是否需要重新导出

    Args:
        result: 唯一性检查结果

    Returns:
        (needs_reexport, reason) 元组
    """
    if result.passed:
        return (False, '唯一性检查通过，无需重新导出')

    if result.summary.get('skip_reason') == 'missing_fields':
        return (False, '字段缺失跳过检查，无需重新导出')

    violation_count = len(result.violations)
    duplicate_rows = result.duplicate_rows
    reason = (
        f'唯一性检查未通过：{violation_count} 组重复键，共 {duplicate_rows} 行重复数据。'
        f'检查字段：{result.key_fields}。需要排查数据查询逻辑或调整去重策略后重新导出。'
    )
    return (True, reason)


# ============================================================
# 便捷函数：一步完成检查
# ============================================================

def run_uniqueness_check(
    df: pd.DataFrame,
    selected_options: Optional[List[str]] = None,
    stat_date_types: Optional[List[str]] = None,
    custom_fields: Optional[List[str]] = None,
) -> Tuple[UniquenessCheckResult, bool, str]:
    """一步完成唯一性检查（解析字段 + 检查 + 判断重导）

    Args:
        df: 导出的数据
        selected_options: 用户选择的选项（None 时使用默认组合）
        stat_date_types: 统计日期类型
        custom_fields: 用户自定义字段

    Returns:
        (result, needs_reexport, reason) 元组
    """
    if selected_options is None:
        selected_options = list(DEFAULT_UNIQUENESS_FIELDS)

    available_columns = list(df.columns) if df is not None and not df.empty else []
    key_fields = resolve_uniqueness_fields(
        selected_options, stat_date_types, custom_fields, available_columns,
    )

    result = check_uniqueness(df, key_fields)
    needs_reexport, reason = should_reexport(result)

    return (result, needs_reexport, reason)
