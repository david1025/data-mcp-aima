#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_export_shelf_data_red - export_shelf_data.py 最小 RED 测试

目标：
  - 冻结 C-002 共享概览字段契约
  - 冻结 Excel 概览页必须暴露这些共享字段的契约

说明：
  - 仅新增 RED 测试，不修改生产代码
  - 当前预期失败，用于驱动后续最小实现
"""

import importlib.util
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from openpyxl import Workbook


_HERE = os.path.dirname(os.path.abspath(__file__))
_TARGET_FILE = os.path.join(_HERE, 'export_shelf_data.py')
_PROJECT_ROOT = os.path.abspath(os.path.join(_HERE, '..'))
_SCRIPTS_DIR = os.path.join(_PROJECT_ROOT, 'scripts')


def _load_export_shelf_data_module(stub_kb_path=True, module_name='export_shelf_data_red_contract'):
    """以最小 fake 依赖加载 export_shelf_data.py。"""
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
        _module('kb_path')
    _module('mydb_module', CMyDb=object)
    _module('my_log', MyLogger=_DummyLogger)
    _module('data_check_analyzer', run_data_check=lambda *args, **kwargs: None)
    _module(
        'check_report_runtime',
        generate_shelf_check_report_bundle=lambda **kwargs: {
            'sheet_names': list((kwargs.get('all_sheets') or {}).keys()),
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
        apply_dict_labels=lambda df, *args, **kwargs: df,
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
        'export_overview',
        generate_shelf_export_overview=lambda *args, **kwargs: ({}, None),
    )
    _module(
        'shelf_data_utils',
        classify_yield_type=lambda *args, **kwargs: '收益',
        apply_conditional_yield_range=lambda df, *args, **kwargs: df,
        validate_order_number=lambda value: value,
        label_with_fallback=lambda df, label_col, raw_col: df.get(label_col, df.get(raw_col, '')),
        yes_no_fallback=lambda df, label_col, raw_col: df.get(label_col, df.get(raw_col, '')),
        RAISING_CURRENCY_LOCAL_MAP={},
        resolve_data_source=lambda *args, **kwargs: 'fake_source',
        apply_default_sort_and_uniqueness_check=lambda df, *args, **kwargs: df,
        SHELF_DETAIL_SORT_CONFIG=[],
        SHELF_DETAIL_UNIQUE_FIELDS=[],
    )

    with mock.patch.dict(sys.modules, fake_modules, clear=False):
        spec = importlib.util.spec_from_file_location(module_name, _TARGET_FILE)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module


class TestExportShelfDataOverviewRed(unittest.TestCase):
    """最小 RED：冻结 export_shelf_data.py 的概览契约缺口。"""

    def test_build_overview_sheet_delegates_to_generate_shelf_export_overview(self):
        """导出概览应委托共享包装器生成，而不是本地重复拼装。"""
        module = _load_export_shelf_data_module()
        wb = Workbook()

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = os.path.join(temp_dir, 'shelf.xlsx')

            with mock.patch.object(
                module,
                'generate_shelf_export_overview',
                return_value=(
                    {
                        '机构范围': '民生银行（org_id=11）',
                        '统计日期': '2026-01-01',
                        '输出结果路径': os.path.abspath(output_path),
                        '概览结果路径': os.path.abspath(output_path).replace('.xlsx', '_概览.md'),
                    },
                    os.path.abspath(output_path).replace('.xlsx', '_概览.md'),
                ),
            ) as mocked_generate:
                module.build_overview_sheet(
                    wb=wb,
                    output_path=output_path,
                    export_name='民生银行货架数据',
                    timestamp='2026-07-31 22:00:00',
                    org_id=11,
                    bank_name='民生银行',
                    shelf_label='1034-7',
                    date_start='2026-01-01',
                    customer_sheet_count=1,
                    total_records=2,
                    logger=None,
                )

            mocked_generate.assert_called_once()
            kwargs = mocked_generate.call_args.kwargs
            self.assertIs(kwargs['wb'], wb)
            self.assertEqual(kwargs['output_path'], output_path)
            self.assertEqual(kwargs['export_name'], '民生银行货架数据')
            self.assertEqual(kwargs['org_scope'], '民生银行（org_id=11）')
            self.assertEqual(kwargs['stats_date'], '2026-01-01')
            self.assertEqual(
                kwargs['data_source'],
                'APP货架数据表（lh_dc_wealth_app_shelf_label_data）',
            )
            self.assertEqual(
                kwargs['base_join_desc'],
                '子产品表、母产品表、机构表、分类表',
            )
            self.assertEqual(kwargs['sheet_count'], 1)
            self.assertEqual(kwargs['total_records'], 2)
            self.assertEqual(kwargs['date_range'], '2026-01-01 至今')
            self.assertIn('货架标签', kwargs['extra_info'])
            self.assertIn('采集频次', kwargs['extra_info'])

    def test_build_check_report_bundle_delegates_to_shared_runtime(self):
        """检查报告应委托共享运行时，而不是在业务脚本内联拼装。"""
        module = _load_export_shelf_data_module()
        all_sheets = {'上海银行': object()}

        with mock.patch.object(
            module,
            'generate_shelf_check_report_bundle',
            return_value={
                'sheet_names': ['上海银行'],
                'detail_output_dir': 'mock-dir',
                'merged_report_path': 'mock-report.md',
                'check_reports': [('上海银行', object())],
            },
            create=True,
        ) as mocked_bundle:
            result = module.build_check_report_bundle(
                xlsx_path='mock.xlsx',
                export_dir='mock-export-dir',
                export_name='上海银行APP货架数据导出',
                timestamp='2026-07-31 23-59-00',
                all_sheets=all_sheets,
                customer_sheet_count=1,
                total_records=2,
                date_start='2026-07-13',
                logger=None,
            )

        mocked_bundle.assert_called_once()
        kwargs = mocked_bundle.call_args.kwargs
        self.assertEqual(kwargs['xlsx_path'], 'mock.xlsx')
        self.assertEqual(kwargs['export_dir'], 'mock-export-dir')
        self.assertEqual(kwargs['export_name'], '上海银行APP货架数据导出')
        self.assertIs(kwargs['all_sheets'], all_sheets)
        self.assertEqual(kwargs['excluded_sheet_names'], set())
        self.assertEqual(kwargs['basic_info_rows'][0], ('导出名称', '上海银行APP货架数据导出'))
        self.assertEqual(result['merged_report_path'], 'mock-report.md')

    def test_script_bootstrap_can_import_real_kb_path(self):
        """脚本自身的 sys.path 引导应能导入真实 kb_path。"""
        original_sys_path = list(sys.path)
        try:
            sys.path[:] = [
                path for path in sys.path
                if os.path.abspath(path) != os.path.abspath(_SCRIPTS_DIR)
            ]
            module = _load_export_shelf_data_module(
                stub_kb_path=False,
                module_name='export_shelf_data_cli_bootstrap_contract',
            )
        finally:
            sys.path[:] = original_sys_path

        self.assertTrue(module.kb_path.__file__.endswith('scripts\\kb_path.py'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
