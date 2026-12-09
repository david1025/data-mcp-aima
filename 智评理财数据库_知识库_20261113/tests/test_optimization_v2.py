#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""单元测试：字段值转换 + 日期统计逻辑（不依赖数据库）"""
import importlib.util
import sys
import os

_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path

import pandas as pd
from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map


def test_source_type_conversion():
    """测试1：source_type 字段值转换（含 2.0 兼容）"""
    print('=' * 60)
    print('测试1：source_type 字段值转换')
    print('=' * 60)
    df = pd.DataFrame({'source_type': [1, 2, 1, 2.0, 1.0, None]})
    df = apply_local_value_map(df, 'source_type', FIELD_VALUE_MAPS['source_type'], '费率来源类型')

    print(f'输入: {df["source_type"].tolist()}')
    print(f'输出: {df["费率来源类型"].tolist()}')

    # 断言
    assert df['费率来源类型'].iloc[0] == '产品说明书', '1 应映射为 产品说明书'
    assert df['费率来源类型'].iloc[1] == '费率调整', '2 应映射为 费率调整'
    assert df['费率来源类型'].iloc[3] == '费率调整', '2.0 应映射为 费率调整'
    assert df['费率来源类型'].iloc[4] == '产品说明书', '1.0 应映射为 产品说明书'
    print('结果: PASS\n')


def test_date_method_range_options():
    """测试2：时间段存续日期统计方式确认函数（非交互模式）"""
    print('=' * 60)
    print('测试2：时间段存续日期统计方式确认函数')
    print('=' * 60)
    from export_confirmation import confirm_date_method_for_range

    date_range = ('2026-07-01', '2026-07-31')
    # 非交互模式（EOFError 触发默认值）
    import io
    old_stdin = sys.stdin
    sys.stdin = io.StringIO('')  # 模拟空输入 -> 使用默认
    try:
        result = confirm_date_method_for_range(date_range, metric_fields=['销售费', '托管费'])
    finally:
        sys.stdin = old_stdin

    print(f'默认选项结果: {result}')
    assert result['method'] == 'latest_before_b', '默认应为 latest_before_b'
    assert result['date_a'] == '2026-07-01'
    assert result['date_b'] == '2026-07-31'
    print('结果: PASS\n')


def test_unified_entry_point():
    """测试3：统一日期统计方式入口（point/range 分流）"""
    print('=' * 60)
    print('测试3：统一日期统计方式入口 point/range 分流')
    print('=' * 60)
    from query_engine import prompt_metric_date_method_unified

    import io

    # point 模式
    old_stdin = sys.stdin
    sys.stdin = io.StringIO('')
    try:
        result = prompt_metric_date_method_unified(
            survival_type='point',
            target_date='2026-07-31',
            metric_fields=['销售费'],
        )
    finally:
        sys.stdin = old_stdin
    print(f'point 模式结果: {result}')
    assert result['survival_type'] == 'point'
    assert result['method'] == 'latest_before'
    print('point 模式: PASS')

    # range 模式
    old_stdin = sys.stdin
    sys.stdin = io.StringIO('')
    try:
        result = prompt_metric_date_method_unified(
            survival_type='range',
            target_date=None,
            date_range=('2026-07-01', '2026-07-31'),
            metric_fields=['销售费', '托管费'],
        )
    finally:
        sys.stdin = old_stdin
    print(f'range 模式结果: {result}')
    assert result['survival_type'] == 'range'
    assert result['method'] == 'latest_before_b'
    print('range 模式: PASS\n')


def test_overview_generation():
    """测试4：概览生成（不依赖数据库，仅测试 generate_overview 逻辑）"""
    print('=' * 60)
    print('测试4：概览生成逻辑')
    print('=' * 60)
    from export_overview import generate_overview

    config = {
        'org_scope': '所有理财公司 (bank_classification IN [1,2,3,4,5])',
        'target_date': '2026-07-31',
        'survival_type': 'range',
        'survival_date_range': ('2026-07-01', '2026-07-31'),
        'product_dimension': 'sub',
    }
    df_summary = pd.DataFrame({'产品ID': [1, 2], '子产品ID': ['a', 'b'], '销售费(%)': [0.1, 0.2]})
    overview = generate_overview(config, df_summary, '/tmp/test.xlsx', extra_info={'数据源': 'MySQL'})

    print(f'概览字段: {list(overview.keys())}')
    assert '机构范围' in overview
    assert '统计日期' in overview
    assert '存续定义' in overview
    assert '产品数量' in overview
    assert overview['产品数量'] == 2
    assert '字段数量' in overview
    assert overview['字段数量'] == 3
    assert '区间存续' in overview['存续定义']
    assert '数据源' in overview
    print('结果: PASS\n')


def test_fee_query_logic_range_all():
    """测试5：range_all 模式的日期分割逻辑（不依赖数据库）"""
    print('=' * 60)
    print('测试5：range_all 日期分割逻辑')
    print('=' * 60)
    # 模拟费率数据
    df_fee = pd.DataFrame({
        'sub_id': ['s1', 's1', 's1', 's2', 's2'],
        'fee_date': pd.to_datetime(['2026-06-15', '2026-07-10', '2026-07-25', '2026-06-20', '2026-07-15']),
        'source_type': [1, 2, 1, 1, 2],
        'sales_fee': [0.1, 0.2, 0.3, 0.4, 0.5],
    })
    date_a = '2026-07-01'
    # 模拟 range_all 分割逻辑
    mask_before_a = df_fee['fee_date'] <= pd.Timestamp(date_a)
    df_before_a = df_fee[mask_before_a].copy()
    df_between = df_fee[~mask_before_a].copy()

    print(f'A之前记录: {len(df_before_a)} 条')
    print(f'A~B之间记录: {len(df_between)} 条')
    assert len(df_before_a) == 2, 'A之前应有2条(s1:6/15, s2:6/20)'
    assert len(df_between) == 3, 'A~B之间应有3条(s1:7/10, s1:7/25, s2:7/15)'

    # 去重A之前
    from data_extraction_utils import dedupe_by_key
    df_before_a = dedupe_by_key(df_before_a, key_cols=['sub_id'],
                                 sort_cols=[('fee_date', False), ('source_type', False)])
    print(f'A之前去重后: {len(df_before_a)} 条（每sub_id最新1条）')
    assert len(df_before_a) == 2, '去重后应2条(s1:6/15, s2:6/20)'

    # 合并
    df_result = pd.concat([df_before_a, df_between], ignore_index=True)
    print(f'合并结果: {len(df_result)} 条')
    assert len(df_result) == 5, '合并后5条(2+3)'
    print('结果: PASS\n')


if __name__ == '__main__':
    print()
    print('#' * 60)
    print('#  系统性优化单元测试报告')
    print('#' * 60)
    print()
    test_count = 0
    pass_count = 0
    for test in [test_source_type_conversion, test_date_method_range_options,
                 test_unified_entry_point, test_overview_generation,
                 test_fee_query_logic_range_all]:
        test_count += 1
        try:
            test()
            pass_count += 1
        except Exception as e:
            print(f'结果: FAIL - {e}\n')

    print('=' * 60)
    print(f'测试总结: {pass_count}/{test_count} 通过')
    print('=' * 60)
