#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""申赎情况主题单元测试（v2.1.6 新增）"""
import importlib.util
import sys
import os
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'purchase_utils': ('scripts', 'purchase_utils.py'),
    'export_purchase': ('scripts', 'export_purchase.py'),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


purchase_utils = _load_local_module('purchase_utils')
export_purchase = _load_local_module('export_purchase')

from purchase_utils import (
    SCENARIO_DISTRIBUTOR,
    SCENARIO_PURCHASE,
    SCENARIO_REDEMPTION,
    SCENARIO_CUSTOM,
    DIMENSION_PRODUCT,
    DIMENSION_SUB,
    DISTRIBUTOR_FIELDS,
    PURCHASE_FIELDS,
    REDEMPTION_FIELDS,
    AMOUNT_FIELDS,
    is_consignment_effective,
    build_consignment_effective_condition,
    SHARE_FIELDS,
    FREQUENCY_UNIT_DICT,
    identify_scenario,
    validate_scenario_matches,
    build_sub_id_query_sql,
    merge_distributor_values,
    merge_distributor_by_dimension,
    merge_by_field,
    convert_frequency_unit,
    convert_amount_field,
    convert_share_field,
    convert_all_frequency_units_in_record,
    get_fields_by_scenario,
    filter_fields_by_user_request,
    get_column_label,
    get_column_labels,
    validate_customer_type_2fields,
    validate_amount_field_label,
    validate_share_field_label,
    validate_field_labels,
    validate_sql_no_is_initial_main_flag_filter,
    parse_on_shelf_source,
    require_on_shelf_source,
    ON_SHELF_SOURCE_CONSIGNMENT,
    ON_SHELF_SOURCE_SHELF,
    ON_SHELF_SOURCE_OTHER,
    CONFIRM_ITEM_ON_SHELF_SOURCE,
    format_sales_area,
    short_province_name,
    ALL_PROVINCE_CODES,
    SAR_TW_CODES,
    AREA_MISSING_INLINE_MAX,
)

from export_purchase import (
    export_purchase_scenario,
    validate_export_request,
    detect_scenario,
    build_sub_id_query,
    build_distributor_query,
    build_purchase_query,
    build_redemption_query,
)


class TestScenarioClassifier(unittest.TestCase):
    """场景识别测试"""

    def test_identify_distributor_scenario(self):
        """代销机构场景"""
        self.assertEqual(identify_scenario('查询代销机构'), SCENARIO_DISTRIBUTOR)
        self.assertEqual(identify_scenario('代销机构列表'), SCENARIO_DISTRIBUTOR)

    def test_identify_purchase_scenario(self):
        """购买场景"""
        self.assertEqual(identify_scenario('查询认购起点'), SCENARIO_PURCHASE)
        self.assertEqual(identify_scenario('申购起点'), SCENARIO_PURCHASE)
        self.assertEqual(identify_scenario('销售对象'), SCENARIO_PURCHASE)

    def test_identify_redemption_scenario(self):
        """赎回场景"""
        self.assertEqual(identify_scenario('查询赎回起点'), SCENARIO_REDEMPTION)
        self.assertEqual(identify_scenario('赎回频率'), SCENARIO_REDEMPTION)

    def test_identify_custom_scenario(self):
        """自定义场景"""
        self.assertEqual(identify_scenario('不相关需求'), SCENARIO_CUSTOM)


class TestSubIdQuery(unittest.TestCase):
    """sub_id 收集测试（不应用 is_initial/main_flag）"""

    def test_product_dimension_query(self):
        """母产品维度查询"""
        sql = build_sub_id_query_sql('product', 'A001')
        valid, errors = validate_sql_no_is_initial_main_flag_filter(sql)
        self.assertTrue(valid, f'母产品维度 SQL 应不包含 is_initial: {errors}')
        self.assertIn('product_code = ?', sql)
        self.assertIn('valid = 1', sql)

    def test_sub_dimension_query(self):
        """子产品维度查询"""
        sql = build_sub_id_query_sql('sub', 'A001', 'B001')
        valid, errors = validate_sql_no_is_initial_main_flag_filter(sql)
        self.assertTrue(valid, f'子产品维度 SQL 应不包含 is_initial: {errors}')
        self.assertIn('product_code = ?', sql)
        self.assertIn('sale_code = ?', sql)

    def test_sub_dimension_without_sale_code_fails(self):
        """子产品维度必须提供 sale_code"""
        with self.assertRaises(ValueError):
            build_sub_id_query_sql('sub', 'A001')

    def test_reject_is_initial_filter(self):
        """拒绝包含 is_initial 筛选的 SQL"""
        bad_sql = """
        SELECT s.sub_id FROM lh_dc_wealth_sub_product s
        WHERE s.product_code = ? AND s.is_initial = 1
        """
        valid, errors = validate_sql_no_is_initial_main_flag_filter(bad_sql)
        self.assertFalse(valid)

    def test_reject_main_flag_filter(self):
        """拒绝包含 main_flag 筛选的 SQL"""
        bad_sql = """
        SELECT s.sub_id FROM lh_dc_wealth_sub_product s
        WHERE s.product_code = ? AND s.main_flag = 1
        """
        valid, errors = validate_sql_no_is_initial_main_flag_filter(bad_sql)
        self.assertFalse(valid)


class TestMergeFunctions(unittest.TestCase):
    """数据合并测试"""

    def test_distributor_merge_basic(self):
        """代销机构合并"""
        records = [
            {'sub_id': 's1', 'org_abbreviation': '平安银行'},
            {'sub_id': 's1', 'org_abbreviation': '招商银行'},
            {'sub_id': 's2', 'org_abbreviation': '平安银行'},
        ]
        result = merge_distributor_values(records)
        self.assertEqual(result['s1'], '平安银行、招商银行')
        self.assertEqual(result['s2'], '平安银行')

    def test_distributor_merge_deduplication(self):
        """代销机构合并去重"""
        records = [
            {'sub_id': 's1', 'org_abbreviation': '平安银行'},
            {'sub_id': 's1', 'org_abbreviation': '平安银行'},  # 重复
            {'sub_id': 's1', 'org_abbreviation': '招商银行'},
        ]
        result = merge_distributor_values(records)
        self.assertEqual(result['s1'], '平安银行、招商银行')

    def test_merge_by_field(self):
        """通用按字段合并"""
        records = [
            {'sub_id': 's1', 'sales_area': '北京'},
            {'sub_id': 's1', 'sales_area': '上海'},
            {'sub_id': 's2', 'sales_area': '广东'},
        ]
        result = merge_by_field(records, 'sales_area')
        self.assertEqual(result['s1'], '北京、上海')
        self.assertEqual(result['s2'], '广东')

    def test_merge_skip_none_values(self):
        """合并时跳过空值"""
        records = [
            {'sub_id': 's1', 'org_abbreviation': '平安银行'},
            {'sub_id': 's1', 'org_abbreviation': None},
            {'sub_id': 's1', 'org_abbreviation': '招商银行'},
        ]
        result = merge_distributor_values(records)
        self.assertEqual(result['s1'], '平安银行、招商银行')


class TestUnitConversion(unittest.TestCase):
    """单位转换测试"""

    def test_frequency_unit_conversion(self):
        """频率单位转换"""
        self.assertEqual(convert_frequency_unit(1), '天')
        self.assertEqual(convert_frequency_unit(2), '周')
        self.assertEqual(convert_frequency_unit(3), '月')
        self.assertEqual(convert_frequency_unit(4), '季')
        self.assertEqual(convert_frequency_unit(5), '年')

    def test_frequency_unit_none(self):
        """None 转换为空字符串"""
        self.assertEqual(convert_frequency_unit(None), '')

    def test_frequency_unit_invalid(self):
        """无效值返回原值"""
        self.assertEqual(convert_frequency_unit(99), '99')

    def test_amount_field_format(self):
        """金额字段格式化"""
        self.assertEqual(convert_amount_field(100.0), '100.00')
        self.assertEqual(convert_amount_field(1234.567), '1234.57')

    def test_share_field_format(self):
        """份额字段格式化"""
        self.assertEqual(convert_share_field(1000.0), '1000.00')

    def test_convert_all_frequency_units_in_record(self):
        """批量转换频率单位"""
        record = {
            'sub_id': 's1',
            'subscription_frequency_unit': 1,
            'subscription_period_unit': 3,
        }
        result = convert_all_frequency_units_in_record(record)
        self.assertEqual(result['subscription_frequency_unit'], '天')
        self.assertEqual(result['subscription_period_unit'], '月')


class TestFieldFiltering(unittest.TestCase):
    """字段筛选测试"""

    def test_filter_fields_by_user_request(self):
        """按用户要求筛选字段"""
        available = ['sub_id', 'org_abbreviation', 'consignment_start_date']
        requested = ['sub_id', 'org_abbreviation']
        result = filter_fields_by_user_request(available, requested)
        self.assertEqual(result, ['sub_id', 'org_abbreviation'])

    def test_filter_fields_no_request(self):
        """无用户要求时返回所有字段"""
        available = ['sub_id', 'org_abbreviation']
        result = filter_fields_by_user_request(available, None)
        self.assertEqual(result, available)

    def test_filter_fields_invalid_request(self):
        """用户要求非法字段时过滤掉"""
        available = ['sub_id', 'org_abbreviation']
        requested = ['sub_id', 'invalid_field']
        result = filter_fields_by_user_request(available, requested)
        self.assertEqual(result, ['sub_id'])

    def test_get_fields_by_scenario(self):
        """按场景获取默认字段"""
        distributor_fields = get_fields_by_scenario(SCENARIO_DISTRIBUTOR)
        self.assertIn('sub_id', distributor_fields)
        self.assertIn('org_abbreviation', distributor_fields)

        purchase_fields = get_fields_by_scenario(SCENARIO_PURCHASE)
        self.assertIn('init_subscription_start_amount', purchase_fields)

        redemption_fields = get_fields_by_scenario(SCENARIO_REDEMPTION)
        self.assertIn('max_redemption_share', redemption_fields)


class TestCustomerTypeValidation(unittest.TestCase):
    """销售对象联动校验"""

    def test_both_customer_type_remark(self):
        """同时导出两者"""
        valid, msg = validate_customer_type_2fields(['customer_type', 'customer_remark'])
        self.assertTrue(valid)

    def test_only_customer_type(self):
        """仅导出 customer_type 应失败"""
        valid, msg = validate_customer_type_2fields(['customer_type'])
        self.assertFalse(valid)
        self.assertIn('customer_remark', msg)

    def test_only_customer_remark(self):
        """仅导出 customer_remark 应失败"""
        valid, msg = validate_customer_type_2fields(['customer_remark'])
        self.assertFalse(valid)
        self.assertIn('customer_type', msg)

    def test_neither_customer_type(self):
        """都不导出应通过"""
        valid, msg = validate_customer_type_2fields(['sub_id', 'amount'])
        self.assertTrue(valid)


class TestFieldLabelValidation(unittest.TestCase):
    """字段列名校验"""

    def test_amount_field_label(self):
        """金额字段列名应包含"（元）"标识"""
        self.assertTrue(validate_amount_field_label('认购起点（元）'))
        self.assertFalse(validate_amount_field_label('认购起点'))

    def test_share_field_label(self):
        """份额字段列名应包含"（份）"标识"""
        self.assertTrue(validate_share_field_label('最低持有份额（份）'))
        self.assertFalse(validate_share_field_label('最低持有份额'))

    def test_validate_field_labels_amount(self):
        """验证金额字段列名"""
        valid, errors = validate_field_labels(['init_subscription_start_amount'])
        self.assertTrue(valid)

    def test_get_column_label(self):
        """获取字段中文列名"""
        self.assertEqual(get_column_label('init_subscription_start_amount'), '认购起点（元）')
        self.assertEqual(get_column_label('min_holding_share'), '最低持有份额（份）')
        self.assertEqual(get_column_label('max_redemption_share'), '单一客户赎回上限（份）')


class TestScenarioMatchValidation(unittest.TestCase):
    """场景字段匹配性校验"""

    def test_distributor_with_purchase_fields_invalid(self):
        """代销机构场景不应导出购买字段"""
        valid, msg = validate_scenario_matches(
            SCENARIO_DISTRIBUTOR,
            ['sub_id', 'init_subscription_start_amount']
        )
        self.assertFalse(valid)

    def test_distributor_with_only_distributor_fields_valid(self):
        """代销机构场景仅导出代销字段应通过"""
        valid, msg = validate_scenario_matches(
            SCENARIO_DISTRIBUTOR,
            ['sub_id', 'org_abbreviation']
        )
        self.assertTrue(valid)

    def test_purchase_with_redemption_fields_invalid(self):
        """购买场景不应导出赎回字段"""
        valid, msg = validate_scenario_matches(
            SCENARIO_PURCHASE,
            ['sub_id', 'max_redemption_share']
        )
        self.assertFalse(valid)

    def test_redemption_with_purchase_fields_invalid(self):
        """赎回场景不应导出购买字段"""
        valid, msg = validate_scenario_matches(
            SCENARIO_REDEMPTION,
            ['sub_id', 'init_subscription_start_amount']
        )
        self.assertFalse(valid)


class TestExportRequestValidation(unittest.TestCase):
    """导出请求验证"""

    def test_valid_distributor_request(self):
        """合法代销机构请求"""
        valid, errors = validate_export_request(
            SCENARIO_DISTRIBUTOR,
            DIMENSION_SUB,
            'A001',
            'B001',
            ['sub_id', 'org_abbreviation']
        )
        self.assertTrue(valid)

    def test_missing_sale_code_in_sub(self):
        """子产品维度缺少 sale_code"""
        valid, errors = validate_export_request(
            SCENARIO_DISTRIBUTOR,
            DIMENSION_SUB,
            'A001',
            None,
            ['sub_id']
        )
        self.assertFalse(valid)

    def test_invalid_scenario(self):
        """无效场景"""
        valid, errors = validate_export_request(
            'invalid_scenario',
            DIMENSION_SUB,
            'A001',
            'B001',
            ['sub_id']
        )
        self.assertFalse(valid)


class TestExportPurchase(unittest.TestCase):
    """主模块导出测试"""

    def test_export_distributor(self):
        """导出代销机构"""
        result = export_purchase_scenario(
            scenario=SCENARIO_DISTRIBUTOR,
            product_dimension=DIMENSION_SUB,
            product_code='A001',
            sale_code='B001',
            user_requested_fields=['sub_id', 'org_abbreviation'],
        )
        self.assertEqual(result['scenario'], SCENARIO_DISTRIBUTOR)
        self.assertEqual(result['dimension'], DIMENSION_SUB)
        self.assertIn('sub_id', result['fields'])
        self.assertIn('org_abbreviation', result['fields'])

    def test_export_purchase(self):
        """导出购买"""
        result = export_purchase_scenario(
            scenario=SCENARIO_PURCHASE,
            product_dimension=DIMENSION_SUB,
            product_code='A001',
            sale_code='B001',
            user_requested_fields=[
                'sub_id', 'init_subscription_start_amount',
                'customer_type', 'customer_remark',  # 必须联动
            ],
        )
        self.assertEqual(result['scenario'], SCENARIO_PURCHASE)
        self.assertIn('init_subscription_start_amount', result['fields'])

    def test_export_redemption(self):
        """导出赎回"""
        result = export_purchase_scenario(
            scenario=SCENARIO_REDEMPTION,
            product_dimension=DIMENSION_SUB,
            product_code='A001',
            sale_code='B001',
            user_requested_fields=['sub_id', 'max_redemption_share'],
        )
        self.assertEqual(result['scenario'], SCENARIO_REDEMPTION)
        self.assertIn('max_redemption_share', result['fields'])

    def test_export_customer_type_2fields_required(self):
        """销售对象联动导出失败"""
        with self.assertRaises(ValueError):
            export_purchase_scenario(
                scenario=SCENARIO_PURCHASE,
                product_dimension=DIMENSION_SUB,
                product_code='A001',
                sale_code='B001',
                user_requested_fields=['sub_id', 'customer_type'],  # 仅 customer_type
            )

    def test_export_invalid_scenario(self):
        """无效场景"""
        with self.assertRaises(ValueError):
            export_purchase_scenario(
                scenario='invalid',
                product_dimension=DIMENSION_SUB,
                product_code='A001',
                sale_code='B001',
            )


class TestThemeLinkageIntegration(unittest.TestCase):
    """联动集成测试（v2.1.6 主题联动）"""

    def test_purchase_theme_in_registry(self):
        """申赎情况主题在联动注册表"""
        import theme_linkage_registry as tlr
        funcs = tlr.get_funcs_by_theme('申赎情况确认项')
        self.assertIn('confirm_purchase_scenario', funcs)
        self.assertIn('confirm_purchase_dimension', funcs)
        self.assertIn('confirm_purchase_fields', funcs)
        self.assertIn('confirm_customer_type_linked', funcs)
        self.assertIn('confirm_purchase_unit_format', funcs)

    def test_purchase_rules_in_registry(self):
        """申赎情况规则在联动注册表"""
        import theme_linkage_registry as tlr
        rules = tlr.get_rules_by_theme('申赎情况确认项')
        self.assertIn('R062', rules)
        self.assertIn('R063', rules)
        self.assertIn('R064', rules)
        self.assertIn('R065', rules)

    def test_purchase_theme_in_checklist(self):
        """申赎情况主题在确认清单"""
        import confirmation_checklist as cc
        self.assertIn('申赎情况确认项', cc.TOPIC_ORDER)

    def test_purchase_theme_count(self):
        """业务主题总数以 runtime_stats_check 为准（2026-11-02 新增「产品机构确认项」后为 35）"""
        import confirmation_checklist as cc
        self.assertEqual(len(cc.TOPIC_ORDER), 35)

    def test_purchase_rules_registered(self):
        """4 条申赎规则已注册"""
        import check_rules
        all_rules = check_rules.list_rules()
        rule_ids = {r['rule_id'] for r in all_rules}
        self.assertIn('R062', rule_ids)
        self.assertIn('R063', rule_ids)
        self.assertIn('R064', rule_ids)
        self.assertIn('R065', rule_ids)


class TestConsignmentEffective(unittest.TestCase):
    """代销起止日期空值语义测试（规范 40.3，v1.1 新增）"""

    def test_null_dates_treated_as_long_term_effective(self):
        """起止日期均为空 → 视为长期有效（K1 根因回归）"""
        self.assertTrue(is_consignment_effective(None, None, '2026-08-28'))
        self.assertTrue(is_consignment_effective('', None, '2026-08-28'))
        self.assertTrue(is_consignment_effective(None, '', '2026-08-28'))

    def test_start_only_effective_when_start_before_asof(self):
        """仅有开始日期：<= 统计日有效，> 统计日无效"""
        self.assertTrue(is_consignment_effective('2020-01-01', None, '2026-08-28'))
        self.assertTrue(is_consignment_effective('2026-08-28', None, '2026-08-28'))
        self.assertFalse(is_consignment_effective('2026-08-30', None, '2026-08-28'))

    def test_end_only_effective_when_end_after_asof(self):
        """仅有结束日期：>= 统计日有效，< 统计日无效"""
        self.assertTrue(is_consignment_effective(None, '2026-08-28', '2026-08-28'))
        self.assertTrue(is_consignment_effective(None, '2027-01-01', '2026-08-28'))
        self.assertFalse(is_consignment_effective(None, '2023-05-18', '2026-08-28'))

    def test_datetime_and_str_inputs(self):
        """兼容 datetime 与字符串（含时间部分、/ 分隔）"""
        from datetime import datetime, date
        self.assertTrue(is_consignment_effective(
            datetime(2021, 5, 13, 9, 30), None, date(2026, 8, 28)))
        self.assertTrue(is_consignment_effective('2021/05/13 09:30:00', None, '2026-08-28'))

    def test_invalid_asof_raises(self):
        with self.assertRaises(ValueError):
            is_consignment_effective(None, None, 'not-a-date')

    def test_sql_condition_contains_null_guard(self):
        """SQL 条件必须带 IS NULL（否则 NULL 记录会被丢弃）"""
        cond = build_consignment_effective_condition('2026-08-28')
        self.assertIn('consignment_start_date IS NULL', cond)
        self.assertIn('consignment_end_date IS NULL', cond)
        self.assertIn("<= '2026-08-28'", cond)
        self.assertIn(">= '2026-08-28'", cond)

    def test_distributor_query_without_date_unchanged(self):
        """不传 as_of_date → 不追加日期过滤（向后兼容）"""
        sql = build_distributor_query(['S1', 'S2'])
        self.assertNotIn('IS NULL', sql)
        self.assertIn('a.valid = 1', sql)

    def test_distributor_query_with_date_adds_null_guard(self):
        """传 as_of_date → SQL 带空值保护（K1 修复）"""
        sql = build_distributor_query(['S1'], as_of_date='2026-08-28')
        self.assertIn('a.consignment_start_date IS NULL', sql)
        self.assertIn('a.consignment_end_date IS NULL', sql)


class TestOnShelfSource(unittest.TestCase):
    """在架证据来源门禁测试（K2，purchase_utils v1.2 新增）"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()  # 重置确认注册表，避免测试间相互影响

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    # ---- parse_on_shelf_source ----
    def test_parse_label_chinese(self):
        self.assertEqual(parse_on_shelf_source('代销表'), ON_SHELF_SOURCE_CONSIGNMENT)
        self.assertEqual(parse_on_shelf_source('货架表'), ON_SHELF_SOURCE_SHELF)
        self.assertEqual(parse_on_shelf_source('其他'), ON_SHELF_SOURCE_OTHER)

    def test_parse_label_contains_keyword(self):
        self.assertEqual(
            parse_on_shelf_source('①代销表（lh_dc_wealth_affiliate_agencies）'),
            ON_SHELF_SOURCE_CONSIGNMENT)

    def test_parse_label_internal_code(self):
        self.assertEqual(parse_on_shelf_source('consignment'), ON_SHELF_SOURCE_CONSIGNMENT)
        self.assertEqual(parse_on_shelf_source('SHELF'), ON_SHELF_SOURCE_SHELF)

    def test_parse_invalid_raises(self):
        with self.assertRaises(ValueError):
            parse_on_shelf_source(None)
        with self.assertRaises(ValueError):
            parse_on_shelf_source('未知来源')

    # ---- require_on_shelf_source 门禁 ----
    def test_gate_blocks_when_not_confirmed(self):
        """未以 source='user' 确认 → 阻断（强制让用户确认）"""
        from confirmation_status import register_confirmed_with_value
        # 仅 batch 预置，非 user 主动确认 → 仍应阻断
        register_confirmed_with_value(CONFIRM_ITEM_ON_SHELF_SOURCE, '代销表', source='batch')
        with self.assertRaises(RuntimeError):
            require_on_shelf_source(ON_SHELF_SOURCE_CONSIGNMENT)

    def test_gate_passes_when_user_confirmed_consignment(self):
        """用户主动确认代销表 → 放行并返回 consignment"""
        from confirmation_status import (
            user_confirmation_context, register_active_user_confirmed)
        with user_confirmation_context():
            register_active_user_confirmed(CONFIRM_ITEM_ON_SHELF_SOURCE, '代销表')
        self.assertEqual(
            require_on_shelf_source(ON_SHELF_SOURCE_CONSIGNMENT),
            ON_SHELF_SOURCE_CONSIGNMENT)

    def test_gate_blocks_when_wrong_source(self):
        """用户确认为货架表，但代销在架判定需代销表 → 阻断"""
        from confirmation_status import (
            user_confirmation_context, register_active_user_confirmed)
        with user_confirmation_context():
            register_active_user_confirmed(CONFIRM_ITEM_ON_SHELF_SOURCE, '货架表')
        with self.assertRaises(RuntimeError):
            require_on_shelf_source(ON_SHELF_SOURCE_CONSIGNMENT)

    def test_gate_ignores_without_confirmation_module(self):
        """无 confirmation_status（非 AI 环境）→ 直接放行 required"""
        import importlib, sys

        def _block(_name):
            raise ImportError('blocked')
        orig = sys.modules.get('confirmation_status')
        sys.modules.pop('confirmation_status', None)
        import builtins
        orig_import = builtins.__import__

        def fake_import(name, *a, **k):
            if name == 'confirmation_status':
                raise ImportError('blocked')
            return orig_import(name, *a, **k)
        try:
            builtins.__import__ = fake_import
            self.assertEqual(
                require_on_shelf_source(ON_SHELF_SOURCE_CONSIGNMENT),
                ON_SHELF_SOURCE_CONSIGNMENT)
        finally:
            builtins.__import__ = orig_import
            if orig is not None:
                sys.modules['confirmation_status'] = orig


# ============================================================
# 销售对象三层维度口径（规范 40.1 / 40.5，purchase_utils v1.3 新增）
# ============================================================

def _sales_records():
    """构造三层维度样本：P1 有两个子产品 A/B，A 含 2 个 sub_id；P2 无初始份额。"""
    return [
        {'sub_id': 's1', 'product_code': 'P1', 'sale_code': 'A', 'is_initial': 1, 'main_flag': 1, 'value': '个人客户'},
        {'sub_id': 's2', 'product_code': 'P1', 'sale_code': 'A', 'is_initial': 0, 'main_flag': 0, 'value': '机构客户'},
        {'sub_id': 's3', 'product_code': 'P1', 'sale_code': 'B', 'is_initial': 0, 'main_flag': 0, 'value': '个人客户'},
        {'sub_id': 's4', 'product_code': 'P2', 'sale_code': 'C', 'is_initial': 0, 'main_flag': 0, 'value': '机构客户'},
    ]


class TestSalesObjectDimension(unittest.TestCase):
    """销售对象按维度合并（规范 40.1 / 40.5）"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    # ---- parse / require ----
    def test_parse_chinese(self):
        from purchase_utils import (parse_sales_object_mother_caliber,
                                    SALES_OBJECT_MOTHER_INITIAL,
                                    SALES_OBJECT_MOTHER_MERGE_ALL)
        self.assertEqual(parse_sales_object_mother_caliber('① 初始份额的销售对象'),
                         SALES_OBJECT_MOTHER_INITIAL)
        self.assertEqual(parse_sales_object_mother_caliber('② 全部合并'),
                         SALES_OBJECT_MOTHER_MERGE_ALL)

    def test_parse_internal_and_invalid(self):
        from purchase_utils import (parse_sales_object_mother_caliber,
                                    SALES_OBJECT_MOTHER_MERGE_ALL)
        self.assertEqual(parse_sales_object_mother_caliber('merge_all_sub_ids'),
                         SALES_OBJECT_MOTHER_MERGE_ALL)
        with self.assertRaises(ValueError):
            parse_sales_object_mother_caliber(None)
        with self.assertRaises(ValueError):
            parse_sales_object_mother_caliber('未知口径')

    def test_gate_blocks_when_not_user_confirmed(self):
        from purchase_utils import (require_sales_object_mother_caliber,
                                    CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER,
                                    SALES_OBJECT_MOTHER_MERGE_ALL)
        from confirmation_status import register_confirmed_with_value
        register_confirmed_with_value(CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER,
                                      '全部合并', source='batch')
        with self.assertRaises(RuntimeError):
            require_sales_object_mother_caliber(SALES_OBJECT_MOTHER_MERGE_ALL)

    def test_gate_passes_when_user_confirmed(self):
        from purchase_utils import (require_sales_object_mother_caliber,
                                    CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER,
                                    SALES_OBJECT_MOTHER_INITIAL)
        from confirmation_status import user_confirmation_context, register_active_user_confirmed
        with user_confirmation_context():
            register_active_user_confirmed(CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER, '初始份额')
        self.assertEqual(require_sales_object_mother_caliber(SALES_OBJECT_MOTHER_INITIAL),
                         SALES_OBJECT_MOTHER_INITIAL)

    def test_gate_blocks_when_mismatch(self):
        from purchase_utils import (require_sales_object_mother_caliber,
                                    CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER,
                                    SALES_OBJECT_MOTHER_MERGE_ALL)
        from confirmation_status import user_confirmation_context, register_active_user_confirmed
        with user_confirmation_context():
            register_active_user_confirmed(CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER, '初始份额')
        with self.assertRaises(RuntimeError):
            require_sales_object_mother_caliber(SALES_OBJECT_MOTHER_MERGE_ALL)

    # ---- merge ----
    def test_sub_dimension_merges_all_sub_ids(self):
        from purchase_utils import merge_sales_object_by_dimension, DIMENSION_SUB
        out = merge_sales_object_by_dimension(_sales_records(), DIMENSION_SUB)
        self.assertEqual(out[('P1', 'A')], '个人客户、机构客户')   # A 下 2 个 sub_id 合并
        self.assertEqual(out[('P1', 'B')], '个人客户')
        self.assertEqual(out[('P2', 'C')], '机构客户')

    def test_mother_dimension_merge_all(self):
        from purchase_utils import (merge_sales_object_by_dimension, DIMENSION_PRODUCT,
                                    SALES_OBJECT_MOTHER_MERGE_ALL)
        out = merge_sales_object_by_dimension(
            _sales_records(), DIMENSION_PRODUCT, mother_caliber=SALES_OBJECT_MOTHER_MERGE_ALL)
        self.assertEqual(out['P1'], '个人客户、机构客户')   # 全子产品全 sub_id 合并
        self.assertEqual(out['P2'], '机构客户')

    def test_mother_dimension_initial_share(self):
        from purchase_utils import (merge_sales_object_by_dimension, DIMENSION_PRODUCT,
                                    SALES_OBJECT_MOTHER_INITIAL)
        out = merge_sales_object_by_dimension(
            _sales_records(), DIMENSION_PRODUCT, mother_caliber=SALES_OBJECT_MOTHER_INITIAL)
        # P1 初始份额 = s1（is_initial=1, main_flag=1）→ 其销售对象
        self.assertEqual(out['P1'], '个人客户')
        # P2 无初始份额 → 回退合并全部 sub_id
        self.assertEqual(out['P2'], '机构客户')

    def test_invalid_dimension_and_missing_caliber(self):
        from purchase_utils import merge_sales_object_by_dimension, DIMENSION_PRODUCT
        with self.assertRaises(ValueError):
            merge_sales_object_by_dimension(_sales_records(), 'bad')
        with self.assertRaises(ValueError):
            merge_sales_object_by_dimension(_sales_records(), DIMENSION_PRODUCT)


# ============================================================
# R086 母产品维度销售对象口径一致性检查
# ============================================================

class TestR086MotherSalesObject(unittest.TestCase):

    def _run(self, df, dimension='product'):
        from check_rules.base_rule import CheckContext
        from check_rules.shelf_and_distributor_rules import check_mother_sales_object_consistency
        ctx = CheckContext(product_scope={'product_dimension': dimension})
        return check_mother_sales_object_consistency(df, ctx)

    def test_mother_multiple_values_fails(self):
        import pandas as pd
        df = pd.DataFrame({
            '登记编码': ['Z1', 'Z1'],
            '销售对象': ['个人客户', '个人客户、机构客户'],
        })
        result = self._run(df)
        self.assertFalse(result.passed)
        self.assertEqual(result.anomalies[0].rule_id, 'R086')

    def test_mother_single_value_passes(self):
        import pandas as pd
        df = pd.DataFrame({
            '登记编码': ['Z1', 'Z1'],
            '销售对象': ['个人客户、机构客户', '个人客户、机构客户'],
        })
        result = self._run(df)
        self.assertTrue(result.passed)

    def test_sub_dimension_not_applicable(self):
        import pandas as pd
        df = pd.DataFrame({'登记编码': ['Z1', 'Z1'], '销售对象': ['个人客户', '机构客户']})
        result = self._run(df, dimension='sub')
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('not_applicable'))

    def test_missing_columns_not_applicable(self):
        import pandas as pd
        result = self._run(pd.DataFrame({'foo': [1]}))
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('not_applicable'))


class TestSalesAreaChineseization(unittest.TestCase):
    """销售区域中文化（v1.4 唯一共享实现 format_sales_area）"""

    AREA = {
        '110000': '北京市', '120000': '天津市', '130000': '河北省',
        '650000': '新疆维吾尔自治区', '710000': '台湾省',
        '810000': '香港特别行政区', '820000': '澳门特别行政区',
    }

    def _all_except(self, exclude):
        return ','.join(c for c in sorted(ALL_PROVINCE_CODES) if c not in exclude)

    def test_full_coverage_is_national(self):
        self.assertEqual(
            format_sales_area(','.join(sorted(ALL_PROVINCE_CODES))), '全国')

    def test_missing_sar_tw(self):
        """缺港澳台三地 → 全国（除港澳台）"""
        self.assertEqual(
            format_sales_area(self._all_except(SAR_TW_CODES), self.AREA),
            '全国（除港澳台）')

    def test_missing_sar_tw_and_xinjiang(self):
        """缺港澳台 + 新疆 → 全国（除港澳台、新疆）"""
        raw = self._all_except(set(SAR_TW_CODES) | {'650000'})
        self.assertEqual(format_sales_area(raw, self.AREA), '全国（除港澳台、新疆）')

    def test_missing_over_threshold_lists_provinces(self):
        """缺失 > 阈值 → 列举覆盖省份（简写）"""
        raw = self._all_except({'130000', '540000', '650000',
                                '710000', '810000', '820000'})
        out = format_sales_area(raw, self.AREA)
        self.assertNotIn('全国（除', out)
        self.assertIn('北京', out)

    def test_empty(self):
        self.assertEqual(format_sales_area(''), '')
        self.assertEqual(format_sales_area(None), '')

    def test_short_province_name(self):
        self.assertEqual(short_province_name('新疆维吾尔自治区'), '新疆')
        self.assertEqual(short_province_name('广西壮族自治区'), '广西')
        self.assertEqual(short_province_name('香港特别行政区'), '香港')
        self.assertEqual(short_province_name('北京市'), '北京')

    def test_no_area_map_falls_back_to_code(self):
        """未提供 area_map：仍能识别全国，缺失项以区域码展示"""
        self.assertEqual(format_sales_area(self._all_except({'650000'})),
                         '全国（除650000）')


# ============================================================
# merge_distributor_by_dimension：按维度合并代销机构（规范 40）
# ============================================================

class TestMergeDistributorByDimension(unittest.TestCase):
    """母产品维度必须汇总全部有效份额的代销机构（2026-11-11 用户确认口径）"""

    @staticmethod
    def _records():
        # 母产品 A：B1 份额下 s1/s2，B2 份额下 s3（仅副份额上架光大银行）
        return [
            {'sub_id': 's1', 'product_code': 'A', 'sale_code': 'B1', 'org_id': 2, 'org_abbreviation': '建设银行'},
            {'sub_id': 's1', 'product_code': 'A', 'sale_code': 'B1', 'org_id': 5, 'org_abbreviation': '招商银行'},
            {'sub_id': 's2', 'product_code': 'A', 'sale_code': 'B1', 'org_id': 2, 'org_abbreviation': '建设银行'},
            {'sub_id': 's3', 'product_code': 'A', 'sale_code': 'B2', 'org_id': 7, 'org_abbreviation': '光大银行'},
        ]

    def test_product_dimension_merges_all_shares(self):
        """母产品维度：拼全部份额、去重、按机构ID升序、顿号连接"""
        out = merge_distributor_by_dimension(self._records(), 'product')
        self.assertEqual(out['A'], '建设银行、招商银行、光大银行')

    def test_product_dimension_dedupes(self):
        """同一机构在多份额出现只保留一次（建设银行出现 2 次）"""
        out = merge_distributor_by_dimension(self._records(), 'product')
        self.assertEqual(out['A'].count('建设银行'), 1)

    def test_sub_dimension_groups_by_sale_code(self):
        """子产品维度：按 (product_code, sale_code) 分组，互不串味"""
        out = merge_distributor_by_dimension(self._records(), 'sub')
        self.assertEqual(out[('A', 'B1')], '建设银行、招商银行')
        self.assertEqual(out[('A', 'B2')], '光大银行')

    def test_skips_blank_org(self):
        """空机构名称跳过"""
        recs = [{'sub_id': 's1', 'product_code': 'A', 'sale_code': 'B1',
                 'org_id': 2, 'org_abbreviation': ''}]
        self.assertEqual(merge_distributor_by_dimension(recs, 'product'), {})

    def test_invalid_dimension_raises(self):
        with self.assertRaises(ValueError):
            merge_distributor_by_dimension([], 'invalid')


if __name__ == '__main__':
    unittest.main()
