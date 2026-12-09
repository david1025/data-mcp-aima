#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""单元测试：规范33（日期字段处理）+ 规范34（排序顺序确认）"""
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
from datetime import datetime
from export_confirmation import confirm_sort_order, _parse_custom_sort


def test_sort_order_sub_dimension_no_date():
    """测试1：子产品维度基础排序（无日期字段）"""
    print('=' * 60)
    print('测试1：子产品维度基础排序（无日期字段）')
    print('=' * 60)
    import io
    old_stdin = sys.stdin
    sys.stdin = io.StringIO('1')  # 选择选项1
    try:
        result = confirm_sort_order(product_dimension='sub', has_date_fields=False)
    finally:
        sys.stdin = old_stdin

    print(f'结果: {result}')
    assert result['sort_columns'] == [('登记编码', True), ('发行机构销售代码', True)], \
        f'子产品选项1应为登记编码+销售代码升序, got {result["sort_columns"]}'
    assert result['date_sort_config'] is None
    print('结果: PASS\n')


def test_sort_order_product_dimension():
    """测试2：母产品维度排序"""
    print('=' * 60)
    print('测试2：母产品维度排序')
    print('=' * 60)
    import io
    old_stdin = sys.stdin
    # 选择选项3（用户自行输入），并输入"产品实际成立日期:升序"自定义规则
    sys.stdin = io.StringIO('3\n产品实际成立日期:升序')
    try:
        result = confirm_sort_order(product_dimension='product', has_date_fields=False)
    finally:
        sys.stdin = old_stdin

    print(f'结果: {result}')
    assert result['sort_columns'] == [('产品实际成立日期', True)], \
        f'母产品选项3应为成立日期升序, got {result["sort_columns"]}'
    print('结果: PASS\n')


def test_sort_order_with_date_fields():
    """测试3：涉及日期字段的排序确认（含日期排序）"""
    print('=' * 60)
    print('测试3：涉及日期字段的排序确认')
    print('=' * 60)
    import io
    # 输入：基础选项1，然后选择日期字段1（费率日期），方向升序
    old_stdin = sys.stdin
    sys.stdin = io.StringIO('1\n1\n升序')
    try:
        result = confirm_sort_order(
            product_dimension='sub',
            has_date_fields=True,
            date_field_names=['费率日期', '收益率统计日期'],
        )
    finally:
        sys.stdin = old_stdin

    print(f'结果: {result}')
    assert result['sort_columns'][0] == ('登记编码', True), '基础排序应包含登记编码升序'
    assert result['sort_columns'][1] == ('发行机构销售代码', True), '基础排序应包含销售代码升序'
    assert ('费率日期', True) in result['sort_columns'], '应包含费率日期升序'
    assert result['date_sort_config'] is not None, '应有日期排序配置'
    print('结果: PASS\n')


def test_sort_order_date_fields_skip():
    """测试4：涉及日期字段但跳过日期排序"""
    print('=' * 60)
    print('测试4：涉及日期字段但跳过日期排序')
    print('=' * 60)
    import io
    old_stdin = sys.stdin
    sys.stdin = io.StringIO('1\n')  # 基础选项1，日期字段直接回车跳过
    try:
        result = confirm_sort_order(
            product_dimension='sub',
            has_date_fields=True,
            date_field_names=['费率日期'],
        )
    finally:
        sys.stdin = old_stdin

    print(f'结果: {result}')
    assert result['date_sort_config'] is None, '跳过日期排序时 date_sort_config 应为 None'
    print('结果: PASS\n')


def test_custom_sort_parsing():
    """测试5：自定义排序解析"""
    print('=' * 60)
    print('测试5：自定义排序解析')
    print('=' * 60)
    result = _parse_custom_sort('登记编码:升序,产品实际成立日期:降序')
    print(f'解析结果: {result}')
    assert result is not None
    assert ('登记编码', True) in result
    assert ('产品实际成立日期', False) in result
    print('结果: PASS\n')


def test_date_formatting_in_export():
    """测试6：日期字段格式化逻辑（模拟 export_unified_excel 中的处理）"""
    print('=' * 60)
    print('测试6：日期字段格式化逻辑')
    print('=' * 60)
    # 模拟 export_unified_excel 中的日期格式化
    df = pd.DataFrame({
        '产品实际成立日期': [datetime(2026, 7, 1), datetime(2026, 7, 15), None],
        '费率日期': [pd.Timestamp('2026-06-15'), pd.Timestamp('2026-07-20'), None],
        '产品名称': ['A产品', 'B产品', 'C产品'],
    })

    DATE_COL_KEYWORDS = ('日期', 'date')
    default_date_fmt = '%Y-%m-%d'

    def _format_date(val, fmt='%Y-%m-%d'):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return None
        try:
            if isinstance(val, str):
                parsed = pd.to_datetime(val, errors='coerce')
                if pd.isna(parsed):
                    return val
                return parsed.strftime(fmt)
            if isinstance(val, (pd.Timestamp, datetime)):
                return val.strftime(fmt)
            if hasattr(val, 'strftime'):
                return val.strftime(fmt)
            return val
        except Exception:
            return val

    df_fix = df.astype('object')
    for col in df_fix.columns:
        is_date_col = any(kw in col.lower() for kw in DATE_COL_KEYWORDS)
        if is_date_col:
            df_fix[col] = df_fix[col].apply(lambda v: _format_date(v, default_date_fmt))

    print(f'产品实际成立日期: {df_fix["产品实际成立日期"].tolist()}')
    print(f'费率日期: {df_fix["费率日期"].tolist()}')
    print(f'产品名称（非日期）: {df_fix["产品名称"].tolist()}')

    assert df_fix['产品实际成立日期'].iloc[0] == '2026-07-01', '日期应格式化为 YYYY-MM-DD'
    assert df_fix['产品实际成立日期'].iloc[1] == '2026-07-15'
    # None 经过 astype('object') 后可能变为 NaT 或 None，都表示空值
    assert pd.isna(df_fix['产品实际成立日期'].iloc[2]), '空值应保持为空'
    assert df_fix['费率日期'].iloc[0] == '2026-06-15'
    assert df_fix['费率日期'].iloc[1] == '2026-07-20'
    assert df_fix['产品名称'].iloc[0] == 'A产品', '非日期列不应被修改'
    print('结果: PASS\n')


def test_sorting_application():
    """测试7：排序应用逻辑"""
    print('=' * 60)
    print('测试7：排序应用逻辑')
    print('=' * 60)
    df = pd.DataFrame({
        '登记编码': ['Z003', 'Z001', 'Z002'],
        '发行机构销售代码': ['S2', 'S1', 'S3'],
        '产品实际成立日期': ['2026-07-15', '2026-07-01', '2026-07-20'],
        '费率日期': ['2026-06-15', '2026-07-20', '2026-06-25'],
    })

    # 测试：登记编码升序 + 发行机构销售代码升序
    sort_config = {
        'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
        'description': '登记编码升序 + 发行机构销售代码升序',
    }
    valid_cols = [(c, a) for c, a in sort_config['sort_columns'] if c in df.columns]
    col_names = [c for c, _ in valid_cols]
    ascending_list = [a for _, a in valid_cols]
    df_sorted = df.sort_values(by=col_names, ascending=ascending_list).reset_index(drop=True)

    print(f'排序后登记编码: {df_sorted["登记编码"].tolist()}')
    assert df_sorted['登记编码'].tolist() == ['Z001', 'Z002', 'Z003'], '登记编码应升序排列'
    print('结果: PASS\n')


if __name__ == '__main__':
    print()
    print('#' * 60)
    print('#  规范33（日期字段处理）+ 规范34（排序顺序确认）单元测试')
    print('#' * 60)
    print()
    test_count = 0
    pass_count = 0
    for test in [test_sort_order_sub_dimension_no_date, test_sort_order_product_dimension,
                 test_sort_order_with_date_fields, test_sort_order_date_fields_skip,
                 test_custom_sort_parsing, test_date_formatting_in_export,
                 test_sorting_application]:
        test_count += 1
        try:
            test()
            pass_count += 1
        except Exception as e:
            print(f'结果: FAIL - {e}\n')

    print('=' * 60)
    print(f'测试总结: {pass_count}/{test_count} 通过')
    print('=' * 60)
