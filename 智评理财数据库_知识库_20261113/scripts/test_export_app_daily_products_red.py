#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_export_app_daily_products_red - export_app_daily_products.py 最小 RED 测试

目标：
  - 冻结“APP 每日货架全量导出”的最小行为契约

说明：
  - 仅新增 RED 测试，不修改生产代码
  - 当前预期失败，用于驱动后续最小实现
"""

import importlib.util
import os
import sys
import types
import unittest
from unittest import mock

import pandas as pd
from openpyxl import Workbook


_HERE = os.path.dirname(os.path.abspath(__file__))
# v3.2：生产代码不再内置目标银行，测试显式提供 7 家银行夹具
_TEST_BANKS = [
    {'name': '上海银行', 'aliases': ['上海银行股份有限公司']},
    {'name': '浦发银行', 'aliases': ['上海浦东发展银行股份有限公司']},
    {'name': '杭州银行', 'aliases': ['杭州银行股份有限公司']},
    {'name': '江苏银行', 'aliases': ['江苏银行股份有限公司']},
    {'name': '工商银行', 'aliases': ['中国工商银行股份有限公司']},
    {'name': '农业银行', 'aliases': ['中国农业银行股份有限公司']},
    {'name': '上海农商银行', 'aliases': ['上海农村商业银行股份有限公司']},
]
_TARGET_FILE = os.path.join(_HERE, 'export_app_daily_products.py')
_PROJECT_ROOT = os.path.abspath(os.path.join(_HERE, '..'))
_SCRIPTS_DIR = os.path.join(_PROJECT_ROOT, 'scripts')


def _load_export_app_daily_products_module(
    module_name='export_app_daily_products_red_contract',
    stub_kb_path=True,
):
    fake_modules = {}

    def _module(name, **attrs):
        mod = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(mod, key, value)
        fake_modules[name] = mod
        return mod

    class _DummyLogger:
        def info(self, *args, **kwargs):
            return None

        def warn(self, *args, **kwargs):
            return None

        def error(self, *args, **kwargs):
            return None

    if stub_kb_path:
        _module('kb_path', setup_path=lambda: None)
    _module('mydb_module', CMyDb=object)
    _module('my_log', MyLogger=_DummyLogger)
    _module('data_check_analyzer', run_data_check=lambda *args, **kwargs: None)
    _module(
        'check_report_runtime',
        generate_shelf_check_report_bundle=lambda **kwargs: {
            'sheet_names': [
                name for name in (kwargs.get('all_sheets') or {}).keys() if name != '汇总'
            ],
            'detail_output_dir': kwargs.get('export_dir'),
            'merged_report_path': os.path.join(kwargs.get('export_dir', '.'), 'mock-report.md'),
            'check_reports': [],
        },
    )
    _module(
        'data_extraction_utils',
        extract_yield_range=lambda *args, **kwargs: (None, None),
        extract_yield_value=lambda *args, **kwargs: None,
        query_by_ids=lambda *args, **kwargs: None,
        apply_dict_labels_batch=lambda df, *args, **kwargs: df,
        apply_yes_no_columns=lambda df, *args, **kwargs: df,
        yes_no=lambda value: value,
    )
    _module(
        'field_value_maps',
        FIELD_VALUE_MAPS={},
        apply_local_value_map=lambda df, *args, **kwargs: df,
    )
    _module('export_confirmation', log_confirm_audit=lambda *args, **kwargs: None)
    _module(
        'cross_db_join',
        CrossDbJoinExecutor=type('CrossDbJoinExecutor', (), {}),
        CrossDbJoinSpec=type('CrossDbJoinSpec', (), {}),
    )
    _module(
        'shelf_data_utils',
        classify_yield_type=lambda value: value,
        apply_conditional_yield_range=lambda lower, upper, category: (lower, upper),
        label_with_fallback=lambda df, label_col, raw_col: df.get(label_col, df.get(raw_col, '')),
        yes_no_fallback=lambda df, label_col, raw_col: df.get(label_col, df.get(raw_col, '')),
        RAISING_CURRENCY_LOCAL_MAP={},
        DAILY_PRODUCT_EXPORT_FIELDS=[],
    )

    def _fake_generate_shelf_export_overview(*args, **kwargs):
        wb = kwargs.get('wb')
        if wb is not None:
            if '导出概览' in wb.sheetnames:
                del wb['导出概览']
            ws = wb.create_sheet('导出概览', 0)
            ws['A1'] = '导出概览'
            row = 3
            overview_items = [
                ('导出名称', kwargs.get('export_name')),
                ('机构范围', kwargs.get('org_scope')),
                ('统计日期', kwargs.get('stats_date')),
                ('输出结果路径', os.path.abspath(kwargs.get('output_path', 'mock.xlsx'))),
                (
                    '概览结果路径',
                    os.path.splitext(os.path.abspath(kwargs.get('output_path', 'mock.xlsx')))[0] + '_概览.md',
                ),
                ('数据来源', kwargs.get('data_source')),
                ('基础库关联', kwargs.get('base_join_desc')),
                ('导出范围', kwargs.get('export_scope')),
                ('筛选规则', kwargs.get('filter_rule')),
            ]
            extra_info = kwargs.get('extra_info') or {}
            for key, value in overview_items + list(extra_info.items()):
                ws.cell(row=row, column=1, value=key)
                ws.cell(row=row, column=2, value=value)
                row += 1
        return ({}, None)

    _module('export_overview', generate_shelf_export_overview=_fake_generate_shelf_export_overview)

    with mock.patch.dict(sys.modules, fake_modules, clear=False):
        spec = importlib.util.spec_from_file_location(module_name, _TARGET_FILE)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module


class TestExportAppDailyProductsRed(unittest.TestCase):
    def test_module_does_not_expose_top10_only_helpers(self):
        module = _load_export_app_daily_products_module()

        for symbol in ['YIELD_TYPE_PATTERNS', 'TOP_N', 'parse_yield_type',
                       'filter_and_parse_yields', 'select_top_n_by_date']:
            self.assertFalse(hasattr(module, symbol), symbol)

    def test_build_export_df_excludes_top10_only_columns(self):
        module = _load_export_app_daily_products_module()
        df = pd.DataFrame({
            'app_product_id': ['AP001'],
            'sub_product_id': ['P001'],
            'sub_id': ['S001'],
            'sale_name': ['产品A'],
            'sale_agency': ['上海银行'],
            'app_name': ['手机银行'],
            'capture_date': ['2026-07-13'],
            'issue_org_sale_code': ['ISS001'],
            'shelf_yield_type': ['近一月年化'],
            'shelf_yield': ['3.50%'],
        })

        out = module.build_export_df(df, bank_name='上海银行')

        self.assertIn('展示收益率', out.columns)
        self.assertNotIn('收益率周期', out.columns)
        self.assertNotIn('排名', out.columns)

    def test_build_overview_sheet_uses_full_export_wording(self):
        module = _load_export_app_daily_products_module()
        wb = Workbook()
        ws = wb.active
        ws.title = '导出概览'

        module.build_overview_sheet(
            ws=ws,
            export_name='7家银行APP每日货架全量导出',
            timestamp='2026-07-31 23:30:00',
            target_banks=_TEST_BANKS,
            date_start='2026-07-13',
            date_end='2026-07-17',
            customer_sheet_count=8,
            total_records=1,
            logger=None,
        )

        ws = wb['导出概览']
        overview_values = [
            str(value)
            for row in ws.iter_rows(values_only=True)
            for value in row
            if value is not None
        ]

        self.assertEqual(ws['A1'].value, '导出概览')
        self.assertNotIn('Top10', ''.join(overview_values))
        self.assertIn('全量', ''.join(overview_values))
        for label in ['机构范围', '统计日期', '输出结果路径', '概览结果路径']:
            self.assertIn(label, overview_values)

    def test_build_overview_sheet_delegates_to_generate_shelf_export_overview(self):
        module = _load_export_app_daily_products_module()
        wb = Workbook()

        with mock.patch.object(
            module,
            'generate_shelf_export_overview',
            return_value=(
                {
                    '机构范围': '上海银行, 浦发银行',
                    '统计日期': '2026-07-13 ~ 2026-07-17',
                    '输出结果路径': os.path.abspath('7家银行APP每日货架全量导出_导出.xlsx'),
                    '概览结果路径': os.path.abspath('7家银行APP每日货架全量导出_导出_概览.md'),
                },
                os.path.abspath('7家银行APP每日货架全量导出_导出_概览.md'),
            ),
            create=True,
        ) as mocked_generate:
            module.build_overview_sheet(
                ws=wb.active,
                export_name='7家银行APP每日货架全量导出',
                timestamp='2026-07-31 23:30:00',
                target_banks=_TEST_BANKS,
                date_start='2026-07-13',
                date_end='2026-07-17',
                customer_sheet_count=8,
                total_records=2,
                logger=None,
            )

        mocked_generate.assert_called_once()
        kwargs = mocked_generate.call_args.kwargs
        self.assertIs(kwargs['wb'], wb)
        self.assertEqual(kwargs['export_name'], '7家银行APP每日货架全量导出')
        self.assertEqual(kwargs['org_scope'], '上海银行, 浦发银行, 杭州银行, 江苏银行, 工商银行, 农业银行, 上海农商银行')
        self.assertEqual(kwargs['stats_date'], '2026-07-13 ~ 2026-07-17')
        self.assertEqual(
            kwargs['data_source'],
            'APP货架数据表（lh_dc_wealth_app_daily_product_data）',
        )
        self.assertEqual(
            kwargs['base_join_desc'],
            '子产品表、母产品表、机构表、分类表',
        )
        self.assertEqual(kwargs['sheet_count'], 8)
        self.assertEqual(kwargs['total_records'], 2)
        self.assertEqual(kwargs['date_range'], '2026-07-13 ~ 2026-07-17')
        self.assertEqual(kwargs['export_scope'], '指定日期范围内的每日货架全量产品')
        self.assertEqual(
            kwargs['filter_rule'],
            '按银行范围与日期范围全量导出，不限制收益率类型，不限制排名',
        )
        self.assertEqual(kwargs['extra_info']['生成时间'], '2026-07-31 23:30:00')
        self.assertEqual(kwargs['extra_info']['目标银行'], kwargs['org_scope'])

    def test_build_summary_sheet_uses_full_export_wording_without_period_column(self):
        module = _load_export_app_daily_products_module()
        wb = Workbook()
        ws = wb.active
        ws.title = '汇总'

        all_sheets = {
            '上海银行': pd.DataFrame({
                '货架统计日期': ['2026-07-13', '2026-07-13'],
                '展示收益率下限（%）': [3.2, 3.8],
                '展示收益率上限（%）': [3.2, 3.8],
                '展示收益率': ['3.20%', '3.80%'],
            })
        }
        summary_rows = [{'银行': '上海银行', '导出记录数': 2, '原始记录数': 2}]

        module.build_summary_sheet(
            ws=ws,
            all_sheets=all_sheets,
            summary_rows=summary_rows,
            target_banks=_TEST_BANKS,
            target_date_start='2026-07-13',
            target_date_end='2026-07-17',
            logger=None,
        )

        summary_values = [
            str(value)
            for row in ws.iter_rows(values_only=True)
            for value in row
            if value is not None
        ]
        joined = ''.join(summary_values)

        self.assertEqual(
            ws['A1'].value,
            '7 家银行 APP 每日货架全量导出汇总（2026-07-13 ~ 2026-07-17）',
        )
        self.assertNotIn('Top10', joined)
        self.assertNotIn('收益率周期', summary_values)
        self.assertIn('导出记录数', summary_values)
        self.assertIn('全量', joined)

    def test_build_summary_sheet_delegates_to_shared_summary_runtime(self):
        module = _load_export_app_daily_products_module()
        wb = Workbook()
        ws = wb.active
        ws.title = '汇总'

        all_sheets = {
            '导出概览': pd.DataFrame(),
            '上海银行': pd.DataFrame({
                '货架统计日期': ['2026-07-13'],
                '展示收益率下限（%）': [3.2],
            }),
            '检查报告': pd.DataFrame(),
        }
        summary_rows = [{'银行': '上海银行', '导出记录数': 1, '原始记录数': 1}]

        with mock.patch.object(
            module,
            'select_delivery_sheet_names',
            return_value=['上海银行'],
            create=True,
        ) as mocked_select, mock.patch.object(
            module,
            'generate_shelf_summary_sheet',
            return_value=ws,
            create=True,
        ) as mocked_generate:
            module.build_summary_sheet(
                ws=ws,
                all_sheets=all_sheets,
                summary_rows=summary_rows,
                target_banks=_TEST_BANKS,
                target_date_start='2026-07-13',
                target_date_end='2026-07-17',
                logger=None,
            )

        mocked_select.assert_called_once_with(
            all_sheets,
            excluded_sheet_names={'汇总', '导出概览', '检查报告'},
        )
        mocked_generate.assert_called_once()
        kwargs = mocked_generate.call_args.kwargs
        self.assertEqual(
            kwargs['title_rows'][0],
            '7 家银行 APP 每日货架全量导出汇总（2026-07-13 ~ 2026-07-17）',
        )
        self.assertEqual(
            kwargs['base_summary_block']['title'],
            '【基础汇总】各银行全量导出数量统计',
        )

    def test_build_check_report_bundle_delegates_to_shared_runtime(self):
        module = _load_export_app_daily_products_module()
        all_sheets = {'汇总': object(), '上海银行': object(), '浦发银行': object()}

        with mock.patch.object(
            module,
            'generate_shelf_check_report_bundle',
            return_value={
                'sheet_names': ['上海银行', '浦发银行'],
                'detail_output_dir': 'mock-dir',
                'merged_report_path': 'mock-report.md',
                'check_reports': [('上海银行', object())],
            },
            create=True,
        ) as mocked_bundle:
            result = module.build_check_report_bundle(
                xlsx_path='mock.xlsx',
                export_dir='mock-export-dir',
                export_name='7家银行APP每日货架全量导出',
                timestamp='2026-07-31 23-59-00',
                all_sheets=all_sheets,
                customer_sheet_count=3,
                target_date_start='2026-07-13',
                target_date_end='2026-07-17',
                logger=None,
            )

        mocked_bundle.assert_called_once()
        kwargs = mocked_bundle.call_args.kwargs
        self.assertEqual(kwargs['excluded_sheet_names'], {'汇总'})
        self.assertEqual(kwargs['export_name'], '7家银行APP每日货架全量导出')
        self.assertEqual(kwargs['basic_info_rows'][0], ('导出名称', '7家银行APP每日货架全量导出'))
        self.assertEqual(result['merged_report_path'], 'mock-report.md')

    def test_script_bootstrap_can_import_real_kb_path(self):
        original_sys_path = list(sys.path)
        original_kb_path = sys.modules.pop('kb_path', None)
        try:
            sys.path[:] = [
                path for path in sys.path
                if os.path.abspath(path) != os.path.abspath(_SCRIPTS_DIR)
            ]
            module = _load_export_app_daily_products_module(
                module_name='export_app_daily_products_cli_bootstrap_contract',
                stub_kb_path=False,
            )
        finally:
            if original_kb_path is not None:
                sys.modules['kb_path'] = original_kb_path
            else:
                sys.modules.pop('kb_path', None)
            sys.path[:] = original_sys_path

        self.assertTrue(module.kb_path.__file__.endswith('scripts\\kb_path.py'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
