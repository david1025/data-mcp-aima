#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
费用合计（%）计算模块（v4.5）

根据规范要求，费用合计（%）必须通过程序实时计算生成，禁止直接从数据库读取。

费用合计（%）的组成：
  销售费 + 托管费 + 固定管理费 + 认购费 + 申购费 + 赎回费 + 其他费用

数据库字段 `total_fixed_fee` 已被废弃，不再作为数据来源。
"""

import pandas as pd
from typing import Union, List


# 费率组成字段列表（按规范的费率求和顺序）
FEE_COMPONENTS = [
    'sales_fee',              # 销售费
    'custody_fee',            # 托管费
    'fixed_management_fee',   # 固定管理费
    'init_subscription_fee',  # 认购费
    'subscription_fee',       # 申购费
    'redemption_fee',         # 赎回费
    'other_fee',              # 其他费用
]

# 兼容的中文列名（如果调用方传入了中文重命名后的列）
FEE_COMPONENTS_CN_ALIAS = {
    'sales_fee': '销售费(%)',
    'custody_fee': '托管费(%)',
    'fixed_management_fee': '固定管理费(%)',
    'init_subscription_fee': '认购费(%)',
    'subscription_fee': '申购费(%)',
    'redemption_fee': '赎回费(%)',
    'other_fee': '其他费用(%)',
}


def calc_total_fixed_fee(row: Union[pd.Series, dict], use_cn_columns: bool = False) -> float:
    """计算单行费用合计（%）

    参数:
        row: DataFrame 的单行（pd.Series）或字典
        use_cn_columns: 是否使用中文列名查找字段（默认 False，使用英文字段名）

    返回:
        费用合计（%），保留 4 位小数；若所有字段都为空，返回 None

    实现说明:
        - 字段缺失或为 NaN 时，按 0 处理
        - 数据类型兼容：支持 int、float、Decimal、字符串数字
        - 非数值类型按 0 处理（避免崩溃）
    """
    total = 0.0
    has_any_value = False

    for en_field in FEE_COMPONENTS:
        # 选择英文或中文字段名
        if use_cn_columns and en_field in FEE_COMPONENTS_CN_ALIAS:
            col_name = FEE_COMPONENTS_CN_ALIAS[en_field]
        else:
            col_name = en_field

        # 字段不存在则跳过（视为 0）
        if isinstance(row, pd.Series):
            if col_name not in row.index:
                continue
            val = row[col_name]
        else:  # dict
            if col_name not in row:
                continue
            val = row[col_name]

        # 空值处理：None/NaN/空字符串视为 0
        if val is None:
            continue
        if isinstance(val, float) and pd.isna(val):
            continue
        if isinstance(val, str) and val.strip() in ('', 'nan', 'NaN', 'None'):
            continue

        # 转换为数值
        try:
            num_val = float(val)
            total += num_val
            has_any_value = True
        except (ValueError, TypeError):
            # 非数值类型按 0 处理
            continue

    # 所有字段都为空时返回 None（而非 0.0），方便区分
    if not has_any_value:
        return None

    return round(total, 4)


def calc_total_fixed_fee_series(df: pd.DataFrame, target_col: str = 'total_fixed_fee',
                                use_cn_columns: bool = False) -> pd.Series:
    """对整个 DataFrame 计算费用合计（%）

    参数:
        df: 待计算的 DataFrame
        target_col: 存储结果的目标列名（默认 'total_fixed_fee'）
        use_cn_columns: 是否使用中文列名查找字段

    返回:
        pd.Series：与 df 等长的计算结果序列
    """
    return df.apply(lambda row: calc_total_fixed_fee(row, use_cn_columns=use_cn_columns), axis=1)


def add_total_fixed_fee_column(df: pd.DataFrame, target_col: str = 'total_fixed_fee',
                               use_cn_columns: bool = False) -> pd.DataFrame:
    """为 DataFrame 添加费用合计列（v4.5 统一入口）

    参数:
        df: 待处理的 DataFrame
        target_col: 新增的目标列名（默认 'total_fixed_fee'）
        use_cn_columns: 是否使用中文列名查找字段

    返回:
        添加了 target_col 列的 DataFrame

    使用示例:
        df = add_total_fixed_fee_column(df, target_col='费用总计(%)', use_cn_columns=False)
    """
    df = df.copy()
    df[target_col] = calc_total_fixed_fee_series(df, target_col=target_col, use_cn_columns=use_cn_columns)
    return df


# ============================================================
# 单元测试（直接运行本文件可执行）
# ============================================================
def _run_self_tests():
    """自检函数：验证计算逻辑正确性"""
    import traceback

    print('=' * 70)
    print('费用合计（%）计算单元测试')
    print('=' * 70)

    # 测试用例列表
    test_cases = [
        # (名称, 输入行, 期望输出)
        (
            '用例1：正常求和',
            {'sales_fee': 0.5, 'custody_fee': 0.1, 'fixed_management_fee': 0.3,
             'init_subscription_fee': 0.0, 'subscription_fee': 0.0,
             'redemption_fee': 0.0, 'other_fee': 0.0},
            0.9,
        ),
        (
            '用例2：含空字段',
            {'sales_fee': 0.5, 'custody_fee': None, 'fixed_management_fee': 0.3,
             'init_subscription_fee': 0.0, 'subscription_fee': None,
             'redemption_fee': 0.0, 'other_fee': 0.0},
            0.8,
        ),
        (
            '用例3：所有字段为空',
            {'sales_fee': None, 'custody_fee': None, 'fixed_management_fee': None,
             'init_subscription_fee': None, 'subscription_fee': None,
             'redemption_fee': None, 'other_fee': None},
            None,
        ),
        (
            '用例4：字符串数值',
            {'sales_fee': '0.5', 'custody_fee': '0.1', 'fixed_management_fee': '0.3',
             'init_subscription_fee': '0', 'subscription_fee': '0',
             'redemption_fee': '0', 'other_fee': '0'},
            0.9,
        ),
        (
            '用例5：含非数值字段',
            {'sales_fee': 0.5, 'custody_fee': 'N/A', 'fixed_management_fee': 0.3,
             'init_subscription_fee': 0.0, 'subscription_fee': 0.0,
             'redemption_fee': 0.0, 'other_fee': 0.0},
            0.8,  # 'N/A' 应按 0 处理
        ),
        (
            '用例6：含 NaN',
            {'sales_fee': 0.5, 'custody_fee': float('nan'), 'fixed_management_fee': 0.3,
             'init_subscription_fee': 0.0, 'subscription_fee': 0.0,
             'redemption_fee': 0.0, 'other_fee': 0.0},
            0.8,
        ),
        (
            '用例7：字段缺失',
            {'sales_fee': 0.5, 'fixed_management_fee': 0.3},
            0.8,  # 缺失字段视为 0
        ),
        (
            '用例8：小数精度（4位）',
            {'sales_fee': 0.12345, 'custody_fee': 0.06789, 'fixed_management_fee': 0.11111,
             'init_subscription_fee': 0.0, 'subscription_fee': 0.0,
             'redemption_fee': 0.0, 'other_fee': 0.0},
            0.3024,  # 实际浮点 0.12345+0.06789+0.11111=0.30244999999... → round 4位 = 0.3024
        ),
        (
            '用例9：中文列名',
            {'销售费(%)': 0.5, '托管费(%)': 0.1, '固定管理费(%)': 0.3,
             '认购费(%)': 0.0, '申购费(%)': 0.0, '赎回费(%)': 0.0, '其他费用(%)': 0.0},
            0.9,
        ),
    ]

    passed = 0
    failed = 0

    for idx, (name, row, expected) in enumerate(test_cases, 1):
        try:
            use_cn = '销售费(%)' in row
            result = calc_total_fixed_fee(row, use_cn_columns=use_cn)

            # 处理浮点数比较精度
            if result is None and expected is None:
                is_pass = True
            elif result is None or expected is None:
                is_pass = False
            else:
                is_pass = abs(result - expected) < 1e-6

            if is_pass:
                print(f'  [PASS] {name}: {row} → {result}')
                passed += 1
            else:
                print(f'  [FAIL] {name}: {row} → {result}, 期望 {expected}')
                failed += 1
        except Exception as e:
            print(f'  [ERROR] {name}: {row} → 异常: {e}')
            traceback.print_exc()
            failed += 1

    # 边界测试：add_total_fixed_fee_column 函数
    print()
    print('边界测试：add_total_fixed_fee_column')
    df_test = pd.DataFrame([
        {'sales_fee': 0.5, 'custody_fee': 0.1, 'fixed_management_fee': 0.3},
        {'sales_fee': None, 'custody_fee': None, 'fixed_management_fee': None},
    ])
    df_result = add_total_fixed_fee_column(df_test, target_col='total_fixed_fee')
    if df_result['total_fixed_fee'].iloc[0] == 0.9 and pd.isna(df_result['total_fixed_fee'].iloc[1]):
        print(f'  [PASS] DataFrame批量计算：第一行={df_result["total_fixed_fee"].iloc[0]}, 第二行={df_result["total_fixed_fee"].iloc[1]}')
        passed += 1
    else:
        print(f'  [FAIL] DataFrame批量计算结果不符: {df_result["total_fixed_fee"].tolist()}')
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