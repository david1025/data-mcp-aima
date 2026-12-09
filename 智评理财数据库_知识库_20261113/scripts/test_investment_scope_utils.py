#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_investment_scope_utils - 投资范围主题工具模块单元测试（v1.0）

覆盖：
  1. 11 类导出字段分组完整性
  2. 字段 -> 中文列名（比例类"（%）"后缀 / 是否类中文名）
  3. 是否类字段值转换（是/否）
  4. 最新生效记录选择规则（execute_date 倒序取第一条，空值排最后）
  5. 分类选择 -> 字段列表解析
"""

import sys
import os
import unittest

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from investment_scope_utils import (
    SCOPE_CATEGORY_FIELDS,
    SCOPE_CATEGORY_ORDER,
    SCOPE_FIELD_LABELS,
    RATIO_FIELDS,
    BOOL_FIELDS,
    get_all_fields,
    get_field_label,
    get_column_labels,
    resolve_fields_from_categories,
    select_latest_by_product,
    convert_yes_no,
    is_ratio_field,
    is_bool_field,
)
from datetime import date, datetime


class TestScopeCategoryFields(unittest.TestCase):
    """11 类导出字段分组完整性"""

    def test_eleven_categories(self):
        """必须包含 11 个分类"""
        self.assertEqual(len(SCOPE_CATEGORY_ORDER), 11)
        expected = ['货币类', '固定收益类', '标债类', '非标类', '权益类',
                    '商品类', '其他类', '是否类', '优先股类', '国债期货类', '其他字段']
        self.assertEqual(list(SCOPE_CATEGORY_ORDER), expected)

    def test_monetary_category_three_fields(self):
        """货币类：min/max/remark 三字段（需求原稿重复项已按数据库实际字段修正）"""
        self.assertEqual(
            SCOPE_CATEGORY_FIELDS['货币类'],
            ['monetary_asset_min', 'monetary_asset_max', 'monetary_asset_remark'],
        )

    def test_bool_category_five_fields(self):
        """是否类：数据库实际 5 个 is_* 字段"""
        self.assertEqual(
            SCOPE_CATEGORY_FIELDS['是否类'],
            ['is_non_std_debt', 'is_preference', 'is_other_equity',
             'is_hedging_instrument', 'is_other_derivative_asset'],
        )

    def test_all_fields_unique(self):
        """全部字段无重复"""
        all_fields = get_all_fields()
        self.assertEqual(len(all_fields), len(set(all_fields)))

    def test_all_fields_have_labels(self):
        """所有字段都有中文列名"""
        for field in get_all_fields():
            self.assertIn(field, SCOPE_FIELD_LABELS, f'字段 {field} 缺少中文列名')


class TestFieldLabels(unittest.TestCase):
    """字段 -> 中文列名"""

    def test_ratio_label_with_percent_suffix(self):
        """比例类字段列名带"（%）"后缀"""
        self.assertEqual(get_field_label('monetary_asset_min'), '货币类资产投资比例下限（%）')
        self.assertEqual(get_field_label('fixed_income_asset_max'), '固定收益类资产投资比例上限（%）')
        self.assertEqual(get_field_label('hook_rate_min'), '投向比例下限（%）')

    def test_ratio_field_detection(self):
        """比例类字段判定"""
        self.assertTrue(is_ratio_field('monetary_asset_min'))
        self.assertTrue(is_ratio_field('preference_stock_max'))
        self.assertFalse(is_ratio_field('is_non_std_debt'))
        self.assertFalse(is_ratio_field('monetary_asset_remark'))

    def test_bool_field_label(self):
        """是否类字段中文列名"""
        self.assertEqual(get_field_label('is_non_std_debt'), '是否投资非标准化债权类资产')
        self.assertEqual(get_field_label('valid'), '是否有效')

    def test_bool_field_detection(self):
        """是否类字段判定"""
        self.assertTrue(is_bool_field('is_other_equity'))
        self.assertTrue(is_bool_field('is_hook_target'))
        self.assertTrue(is_bool_field('valid'))
        self.assertFalse(is_bool_field('execute_date'))
        self.assertFalse(is_bool_field('monetary_asset_min'))

    def test_column_labels_batch(self):
        """批量获取中文列名"""
        labels = get_column_labels(['monetary_asset_min', 'is_other_equity'])
        self.assertEqual(labels['monetary_asset_min'], '货币类资产投资比例下限（%）')
        self.assertEqual(labels['is_other_equity'], '是否投资于（除优先股外）权益类资产')


class TestYesNoConversion(unittest.TestCase):
    """是否类字段值转换（是/否）"""

    def test_convert_1_0(self):
        self.assertEqual(convert_yes_no(1), '是')
        self.assertEqual(convert_yes_no(0), '否')
        self.assertEqual(convert_yes_no('1'), '是')
        self.assertEqual(convert_yes_no('0'), '否')
        self.assertEqual(convert_yes_no(True), '是')
        self.assertEqual(convert_yes_no(False), '否')

    def test_convert_none_empty(self):
        self.assertEqual(convert_yes_no(None), '')
        self.assertEqual(convert_yes_no(''), '')
        self.assertEqual(convert_yes_no('  '), '')

    def test_convert_unknown(self):
        self.assertEqual(convert_yes_no('未知'), '未知')


class TestSelectLatestByProduct(unittest.TestCase):
    """最新生效记录选择规则"""

    def test_execute_date_desc_first(self):
        """execute_date 倒序取第一条"""
        records = [
            {'product_id': 'A', 'execute_date': '2026-03-31'},
            {'product_id': 'A', 'execute_date': '2026-06-30'},
            {'product_id': 'A', 'execute_date': '2026-01-31'},
        ]
        result = select_latest_by_product(records)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['execute_date'], '2026-06-30')

    def test_empty_date_last(self):
        """空值记录排在最后，仅无有效日期时才被选中"""
        records = [
            {'product_id': 'A', 'execute_date': '2026-03-31'},
            {'product_id': 'A', 'execute_date': None},
            {'product_id': 'A', 'execute_date': '2026-06-30'},
        ]
        result = select_latest_by_product(records)
        self.assertEqual(result[0]['execute_date'], '2026-06-30')

    def test_only_empty_date_falls_back(self):
        """仅有空值记录时选择该记录"""
        records = [
            {'product_id': 'B', 'execute_date': None},
            {'product_id': 'B', 'execute_date': ''},
        ]
        result = select_latest_by_product(records)
        self.assertEqual(len(result), 1)
        self.assertIsNone(result[0]['execute_date'])

    def test_multiple_products(self):
        """多个 product_id 分组独立选择"""
        records = [
            {'product_id': 'A', 'execute_date': '2026-03-31'},
            {'product_id': 'A', 'execute_date': '2026-06-30'},
            {'product_id': 'B', 'execute_date': '2026-01-31'},
        ]
        result = select_latest_by_product(records)
        self.assertEqual(len(result), 2)
        by_pid = {r['product_id']: r['execute_date'] for r in result}
        self.assertEqual(by_pid['A'], '2026-06-30')
        self.assertEqual(by_pid['B'], '2026-01-31')

    def test_date_and_datetime_types(self):
        """支持 date / datetime / 字符串日期"""
        records = [
            {'product_id': 'A', 'execute_date': datetime(2026, 6, 30, 10, 0, 0)},
            {'product_id': 'A', 'execute_date': date(2026, 7, 1)},
        ]
        result = select_latest_by_product(records)
        self.assertEqual(result[0]['execute_date'], date(2026, 7, 1))


class TestResolveFields(unittest.TestCase):
    """分类选择 -> 字段列表解析"""

    def test_resolve_categories(self):
        fields = resolve_fields_from_categories(['货币类', '是否类'])
        self.assertEqual(fields[:3], ['monetary_asset_min', 'monetary_asset_max', 'monetary_asset_remark'])
        self.assertEqual(fields[3:], SCOPE_CATEGORY_FIELDS['是否类'])

    def test_resolve_all_when_empty(self):
        """空分类兜底返回全部字段"""
        self.assertEqual(resolve_fields_from_categories(None), get_all_fields())
        self.assertEqual(resolve_fields_from_categories([]), get_all_fields())

    def test_resolve_dedup(self):
        """重复选择不重复输出"""
        fields = resolve_fields_from_categories(['货币类', '货币类'])
        self.assertEqual(fields, SCOPE_CATEGORY_FIELDS['货币类'])

    def test_resolve_custom_field(self):
        """自定义补充字段支持"""
        fields = resolve_fields_from_categories(['monetary_asset_min'])
        self.assertEqual(fields, ['monetary_asset_min'])


if __name__ == '__main__':
    unittest.main()
