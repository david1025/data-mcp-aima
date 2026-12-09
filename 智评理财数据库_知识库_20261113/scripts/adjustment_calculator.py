#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调整幅度计算模块（v4.6）

当任务涉及导出调整前字段与调整后字段且需在同一行展示时，
系统必须默认自动同步计算字段调整幅度。

计算逻辑：
  - 数值型字段：调整幅度 = 调整后字段值 - 调整前字段值
  - 非数值型字段：文本差异对比
    - 调整前 ≠ 调整后 -> 标记"已变更"
    - 调整前 = 调整后 -> 标记"无变化"
    - 任一为空 -> 标记 None（留空）

空值处理规则：
  - 调整前/调整后任一为 None/NaN -> 调整幅度为 None
  - 调整前/调整后都为 None -> 调整幅度为 None
  - 非数值字符串 -> 按文本差异对比处理
"""

import pandas as pd
import numpy as np
from typing import Union, Tuple


# 文本差异对比的标记值
TEXT_CHANGED = '已变更'
TEXT_UNCHANGED = '无变化'


def _is_null(val) -> bool:
    """判断值是否为空（None/NaN/空字符串）"""
    if val is None:
        return True
    if isinstance(val, float) and pd.isna(val):
        return True
    if isinstance(val, str) and val.strip() in ('', 'nan', 'NaN', 'None'):
        return True
    return False


def _is_numeric(val) -> bool:
    """判断值是否可转为数值"""
    if _is_null(val):
        return False
    try:
        float(val)
        return True
    except (ValueError, TypeError):
        return False


def calc_adjustment(before_val, after_val) -> Union[float, str, None]:
    """计算单个字段的调整幅度

    参数:
        before_val: 调整前字段值
        after_val: 调整后字段值

    返回:
        - 数值型字段：float（调整后 - 调整前），保留4位小数
        - 非数值型字段：'已变更' 或 '无变化'
        - 任一为空：None

    计算规则:
        1. 任一为空 -> None
        2. 两者都为数值型 -> 调整后 - 调整前（保留4位小数）
        3. 两者都为非数值型 -> 文本差异对比
        4. 一数值一非数值 -> 尝试数值计算，失败则文本对比
    """
    # 空值处理
    if _is_null(before_val) or _is_null(after_val):
        return None

    # 数值型计算
    if _is_numeric(before_val) and _is_numeric(after_val):
        try:
            diff = float(after_val) - float(before_val)
            return round(diff, 4)
        except (ValueError, TypeError):
            pass

    # 非数值型：文本差异对比
    before_str = str(before_val).strip()
    after_str = str(after_val).strip()

    if before_str == after_str:
        return TEXT_UNCHANGED
    else:
        return TEXT_CHANGED


def calc_adjustment_series(df: pd.DataFrame, before_col: str, after_col: str) -> pd.Series:
    """对 DataFrame 计算调整幅度列

    参数:
        df: 待计算的 DataFrame
        before_col: 调整前列名
        after_col: 调整后列名

    返回:
        pd.Series：与 df 等长的调整幅度序列
    """
    return df.apply(
        lambda row: calc_adjustment(row.get(before_col), row.get(after_col)),
        axis=1
    )


def add_adjustment_column(df: pd.DataFrame, before_col: str, after_col: str,
                          target_col: str) -> pd.DataFrame:
    """为 DataFrame 添加调整幅度列（v4.6 统一入口）

    参数:
        df: 待处理的 DataFrame
        before_col: 调整前列名
        after_col: 调整后列名
        target_col: 新增的调整幅度列名

    返回:
        添加了 target_col 列的 DataFrame

    使用示例:
        df = add_adjustment_column(df, '调整前固定管理费(%)', '调整后固定管理费(%)', '固定管理费调整幅度(%)')
    """
    df = df.copy()
    df[target_col] = calc_adjustment_series(df, before_col, after_col)
    return df


def add_adjustment_columns_batch(df: pd.DataFrame, field_groups: list) -> pd.DataFrame:
    """批量添加多个字段组的调整幅度列

    参数:
        df: 待处理的 DataFrame
        field_groups: 字段组列表，每个元素为 (before_col, after_col, target_col) 元组

    返回:
        添加了所有调整幅度列的 DataFrame

    使用示例:
        df = add_adjustment_columns_batch(df, [
            ('调整前固定管理费(%)', '调整后固定管理费(%)', '固定管理费调整幅度(%)'),
            ('调整前销售费(%)', '调整后销售费(%)', '销售费调整幅度(%)'),
        ])
    """
    df = df.copy()
    for before_col, after_col, target_col in field_groups:
        if before_col in df.columns and after_col in df.columns:
            df[target_col] = calc_adjustment_series(df, before_col, after_col)
        else:
            # 字段不存在时，调整幅度列填充 None
            df[target_col] = None
    return df


# ============================================================
# 单元测试
# ============================================================
def _run_self_tests():
    """自检函数：验证计算逻辑正确性"""
    print('=' * 70)
    print('调整幅度计算单元测试（v4.6）')
    print('=' * 70)

    test_cases = [
        # (名称, before, after, 期望结果)
        # --- 数值型测试 ---
        ('数值-正常求差', 0.1, 0.01, -0.09),
        ('数值-正值变动', 0.05, 0.08, 0.03),
        ('数值-零变动', 0.1, 0.1, 0.0),
        ('数值-从零增加', 0.0, 0.5, 0.5),
        ('数值-减少到零', 0.5, 0.0, -0.5),
        ('数值-字符串数字', '0.1', '0.01', -0.09),

        # --- 空值测试 ---
        ('空值-调整前为None', None, 0.1, None),
        ('空值-调整后为None', 0.1, None, None),
        ('空值-都为None', None, None, None),
        ('空值-调整前为NaN', float('nan'), 0.1, None),
        ('空值-空字符串', '', 0.1, None),

        # --- 非数值型测试（文本差异对比）---
        ('文本-已变更', '产品说明书', '费率调整', TEXT_CHANGED),
        ('文本-无变化', '产品说明书', '产品说明书', TEXT_UNCHANGED),
        ('文本-大小写不同', 'ABC', 'abc', TEXT_CHANGED),
        ('文本-前后空格', 'ABC ', 'ABC', TEXT_UNCHANGED),

        # --- 边界值测试 ---
        ('边界-大数', 999999.99, 1000000.01, 0.02),
        ('边界-极小数', 0.00001, 0.00002, 0.0),  # round(0.00001, 4) = 0.0
        ('边界-负数', -0.5, -0.3, 0.2),
        ('边界-负到正', -0.5, 0.5, 1.0),
    ]

    passed = 0
    failed = 0

    for idx, (name, before, after, expected) in enumerate(test_cases, 1):
        try:
            result = calc_adjustment(before, after)

            # 判定
            if result is None and expected is None:
                is_pass = True
            elif result is None or expected is None:
                is_pass = False
            elif isinstance(expected, float):
                is_pass = isinstance(result, float) and abs(result - expected) < 1e-6
            else:
                is_pass = result == expected

            if is_pass:
                print(f'  [PASS] {name}: before={before}, after={after} -> {result}')
                passed += 1
            else:
                print(f'  [FAIL] {name}: before={before}, after={after} -> {result}, 期望 {expected}')
                failed += 1
        except Exception as e:
            print(f'  [ERROR] {name}: before={before}, after={after} -> 异常: {e}')
            failed += 1

    # DataFrame 批量测试
    print()
    print('DataFrame 批量计算测试')
    df_test = pd.DataFrame([
        {'调整前固定管理费(%)': 0.1, '调整后固定管理费(%)': 0.01, '调整前销售费(%)': 0.5, '调整后销售费(%)': 0.5},
        {'调整前固定管理费(%)': 0.2, '调整后固定管理费(%)': None, '调整前销售费(%)': 0.3, '调整后销售费(%)': 0.4},
    ])
    df_result = add_adjustment_columns_batch(df_test, [
        ('调整前固定管理费(%)', '调整后固定管理费(%)', '固定管理费调整幅度(%)'),
        ('调整前销售费(%)', '调整后销售费(%)', '销售费调整幅度(%)'),
    ])

    # 验证第一行
    r0_mgmt = df_result['固定管理费调整幅度(%)'].iloc[0]
    r0_sales = df_result['销售费调整幅度(%)'].iloc[0]
    r1_mgmt = df_result['固定管理费调整幅度(%)'].iloc[1]
    r1_sales = df_result['销售费调整幅度(%)'].iloc[1]

    batch_pass = (
        r0_mgmt == -0.09 and r0_sales == 0.0 and
        pd.isna(r1_mgmt) and r1_sales == 0.1
    )
    if batch_pass:
        print(f'  [PASS] 批量计算: 管理费={r0_mgmt},{r1_mgmt}; 销售费={r0_sales},{r1_sales}')
        passed += 1
    else:
        print(f'  [FAIL] 批量计算: 管理费={r0_mgmt},{r1_mgmt}; 销售费={r0_sales},{r1_sales}')
        failed += 1

    print()
    print('=' * 70)
    print(f'测试结果：{passed} 个通过，{failed} 个失败')
    print('=' * 70)

    return failed == 0


if __name__ == '__main__':
    import sys
    success = _run_self_tests()
    sys.exit(0 if success else 1)