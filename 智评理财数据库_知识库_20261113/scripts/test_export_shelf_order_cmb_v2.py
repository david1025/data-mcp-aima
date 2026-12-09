#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_export_shelf_order_cmb_v2 - 招商银行货架顺序导出 v2.0 集成测试

版本: v1.0.0
创建日期: 2026-07-25

验证 v2.0 重构版解决的6类问题：
  1. 导出路径规范（path_manager 规范37/38/39）
  2. 用户确认机制（confirm_before_export 集成）
  3. 字段顺序完整性（35字段）
  4. 数据完整性（跨库关联函数复用）
  5. 概览MD文件生成
  6. 检查报告标准引擎

运行方式：
  python -m pytest test_export_shelf_order_cmb_v2.py -v
"""

import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime
from pathlib import Path

import pandas as pd

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_HERE_PATH = Path(__file__).resolve().parent
_HERE = os.fspath(_HERE_PATH)
_SCRIPTS_DIR = os.fspath(_HERE_PATH.parents[0] / 'scripts')
_KB_PATH_FILE = Path(_SCRIPTS_DIR) / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import types

# 注意：本文件不在模块级 Mock mydb_module/my_log——
#   运行测试时通过 mock.patch.dict(sys.modules, ...) 在 _load_c002_target_module 内局部注入假模块；
#   模块级空桩会污染全集运行（导致后续 batch 测试 import mydb_module/my_log 拿到空桩，
#   AttributeError: CMyDb/MyLogger）。


class TestPathManagement(unittest.TestCase):
    """验证点1：导出路径规范（规范37/38/39）"""

    def test_uses_path_manager(self):
        """验证：脚本导入并使用 path_manager"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'export_shelf_order_cmb',
            os.path.join(_HERE, 'export_shelf_order_cmb.py'),
        )
        # 仅检查源码包含 path_manager 导入
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('from path_manager import', content)
        self.assertIn('get_default_export_root', content)
        self.assertIn('resolve_export_path', content)
        self.assertIn('sanitize_folder_name', content)

    def test_default_export_root_is_kb_exports(self):
        """验证：默认导出根目录为 智评理财数据库/exports/"""
        from path_manager import get_default_export_root
        root = get_default_export_root()
        self.assertTrue(root.endswith('exports'))
        self.assertIn('智评理财数据库', root)

    def test_resolve_export_path_structure(self):
        """验证：导出路径结构为 {root}/{项目名}/{filename}"""
        from path_manager import resolve_export_path, get_default_export_root
        path = resolve_export_path('test_project', 'data.xlsx')
        root = get_default_export_root()
        expected = os.path.join(root, 'test_project', 'data.xlsx')
        self.assertEqual(path, expected)

    def test_check_path_has_subdir(self):
        """验证：检查报告与导出文件同目录（无 检查报告/ 子目录）"""
        from path_manager import resolve_check_path
        path = resolve_check_path('test_project', 'report.md')
        self.assertNotIn('检查报告', path)

    def test_no_hardcoded_relative_exports(self):
        """验证：脚本不再使用硬编码 ./exports 相对路径"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # 不应出现硬编码的 ./exports/{export_name} 模式
        self.assertNotIn("'./exports/{export_name}'", content)
        self.assertNotIn('f\'./exports/{export_name}\'', content)


class TestUserConfirmation(unittest.TestCase):
    """验证点2：用户确认机制"""

    def test_imports_confirm_before_export(self):
        """验证：脚本导入 confirm_before_export"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('from export_confirmation import', content)
        self.assertIn('confirm_before_export', content)

    def test_calls_confirm_in_interactive_mode(self):
        """验证：交互模式下调用 confirm_before_export"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("confirm_before_export(", content)

    def test_has_non_interactive_mode(self):
        """验证：提供 --non-interactive 参数用于测试"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('--non-interactive', content)
        self.assertIn('non_interactive', content)

    def test_audit_log_called(self):
        """验证：调用 log_confirm_audit 审计日志"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('log_confirm_audit', content)


class TestFieldOrderCompleteness(unittest.TestCase):
    """验证点3：字段顺序完整性（35字段）"""

    REQUIRED_FIELDS = [
        '产品ID', '子产品ID', '货架顺序', '销售银行', '销售渠道',
        '货架统计日期', '第几次更新', '货架标签', '一级货架', '二级货架',
        '三级货架', '四级货架', '代销机构销售代码', 'App产品名称',
        '销售状态（原始）', '销售状态（标准）', '展示收益率类型',
        '展示收益率分类', '展示收益率下限（%）', '展示收益率上限（%）', '购买人次',
    ]

    def test_reuses_build_export_df(self):
        """验证：复用 export_shelf_data.build_export_df（含完整字段）"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('from export_shelf_data import', content)
        self.assertIn('build_export_df', content)

    def test_required_fields_list_defined(self):
        """验证：脚本定义了 required_fields 验证清单"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        for field in ['产品ID', '子产品ID', '货架顺序', '一级货架', '购买人次']:
            self.assertIn(field, content)

    def test_field_renamed_to_shelf_order(self):
        """验证：字段名为'货架顺序'而非'产品排序'"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('货架顺序', content)
        # build_export_df 来自 export_shelf_data，已更名
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            shelf_content = f.read()
        self.assertIn("'货架顺序'", shelf_content)
        self.assertNotIn("'产品排序'", shelf_content)


class TestDataCompleteness(unittest.TestCase):
    """验证点4：数据完整性（跨库关联）"""

    def test_reuses_enrich_shelf_label_source(self):
        """验证：复用货架体系表关联函数"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('enrich_shelf_label_source', content)

    def test_reuses_enrich_base_library_info(self):
        """验证：复用基础库关联函数（子产品+母产品+机构+分类）"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('enrich_base_library_info', content)

    def test_no_single_table_query_only(self):
        """验证：不再仅查询单表（有跨库关联步骤）"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # 应包含 Step 6（货架体系关联）和 Step 7（基础库关联）
        self.assertIn('关联货架体系表', content)
        self.assertIn('关联基础库', content)

    def test_limit_increased(self):
        """验证：LIMIT 从 10000 提升到 200000"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('LIMIT 200000', content)
        self.assertNotIn('LIMIT 10000', content)


class TestOverviewMdGeneration(unittest.TestCase):
    """验证点5：概览MD文件生成"""

    def test_imports_export_overview(self):
        """验证：导入 export_overview 模块"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('from export_overview import', content)
        self.assertIn('generate_shelf_export_overview', content)

    def test_has_generate_overview_md_function(self):
        """验证：有 generate_overview_md 函数"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('def generate_overview_md', content)

    def test_overview_md_path_endswith_md(self):
        """验证：概览MD路径以 _概览.md 结尾"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("_概览.md", content)

    def test_has_fallback_overview_generation(self):
        """验证：有兜底概览生成（防止标准模块失败）"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('兜底', content)


class TestCheckReportStandardEngine(unittest.TestCase):
    """验证点6：检查报告使用共享运行时"""

    def test_imports_shared_check_report_runtime(self):
        """验证：导入 check_report_runtime 共享运行时"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('from check_report_runtime import', content)
        self.assertIn('generate_shelf_check_report_bundle', content)

    def test_calls_shared_check_report_runtime(self):
        """验证：调用共享检查运行时"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('generate_shelf_check_report_bundle(', content)

    def test_no_custom_check_report(self):
        """验证：移除自定义 generate_check_report 函数"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # 不应再有自定义的 generate_check_report 函数定义
        self.assertNotIn('def generate_check_report(', content)

    def test_check_bundle_uses_project_dir(self):
        """验证：调用方将检查报告委托给共享运行时，并使用项目目录作为输出根目录"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("build_check_report_bundle(", content)
        self.assertIn("export_dir=project_dir", content)


class TestSourceDataRouting(unittest.TestCase):
    """验证：数据源路由使用 resolve_shelf_order_source"""

    def test_uses_resolve_shelf_order_source(self):
        """验证：使用 resolve_shelf_order_source() 路由数据源"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('resolve_shelf_order_source', content)
        self.assertIn('from shelf_data_utils import', content)

    def test_query_uses_routed_table(self):
        """验证：查询SQL使用路由后的表名"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('source_table = resolve_shelf_order_source()', content)
        self.assertIn('FROM {source_table}', content)


class TestC002OverviewContracts(unittest.TestCase):
    """C-002：冻结共享概览数据、Excel 概览页、MD 概览文件三层契约"""

    def test_module_does_not_keep_c002_manual_patch_helpers(self):
        """共享字段已下沉后，不应再保留 C-002 手工补丁辅助函数。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            module = self._load_c002_target_module(temp_dir)

        self.assertFalse(hasattr(module, '_build_c002_shared_overview_items'))
        self.assertFalse(hasattr(module, '_append_c002_shared_overview_rows'))

    def _load_c002_target_module(self, temp_dir, use_real_export_shelf_data=False):
        target_file = os.path.join(_HERE, 'export_shelf_order_cmb.py')
        export_shelf_data_file = os.path.join(_HERE, 'export_shelf_data.py')
        module_name = f'export_shelf_order_cmb_c002_{abs(hash((temp_dir, use_real_export_shelf_data)))}'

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

        _module(
            'kb_path',
            setup_path=lambda: None,
            get_project_root=lambda: temp_dir,
        )
        _module(
            'mydb_module',
            CMyDb=object,
        )
        _module(
            'my_log',
            MyLogger=_DummyLogger,
        )
        _module(
            'path_manager',
            get_default_export_root=lambda: temp_dir,
            resolve_export_path=lambda export_name, filename: os.path.join(temp_dir, export_name, filename),
            resolve_check_path=lambda export_name, filename: os.path.join(temp_dir, export_name, filename),
            sanitize_folder_name=lambda name: name,
        )
        _module(
            'export_confirmation',
            confirm_before_export=lambda *args, **kwargs: None,
            log_confirm_audit=lambda *args, **kwargs: None,
        )

        def _generate_shelf_export_overview_stub(**kwargs):
            md_path = kwargs['output_path'].replace('.xlsx', '_概览.md')
            wb = kwargs.get('wb')
            if wb is not None:
                if '导出概览' in wb.sheetnames:
                    del wb['导出概览']
                ws = wb.create_sheet('导出概览', 0)
                ws['A1'] = '导出概览'
                ws['A3'] = '机构范围'
                ws['B3'] = kwargs['org_scope']
                ws['A4'] = '统计日期'
                ws['B4'] = kwargs['stats_date']
                ws['A5'] = '输出结果路径'
                ws['B5'] = kwargs['output_path']
                ws['A6'] = '概览结果路径'
                ws['B6'] = md_path
            return ({'概览结果路径': md_path}, md_path)

        _module(
            'export_overview',
            generate_and_save_overview=lambda **kwargs: (
                {'概览结果路径': kwargs['output_path'].replace('.xlsx', '_概览.md')},
                kwargs['output_path'].replace('.xlsx', '_概览.md'),
            ),
            generate_shelf_export_overview=_generate_shelf_export_overview_stub,
        )
        _module(
            'data_check_analyzer',
            run_data_check=lambda *args, **kwargs: None,
        )
        _module(
            'check_report_runtime',
            generate_shelf_check_report_bundle=lambda **kwargs: {
                'merged_report_path': os.path.join(temp_dir, 'shared_check_report.md'),
                'detail_output_dir': temp_dir,
                'sheet_names': ['数据底稿'],
                'check_reports': [],
            },
        )
        _module(
            'data_extraction_utils',
            extract_yield_range=lambda *args, **kwargs: (None, None),
            extract_yield_value=lambda *args, **kwargs: None,
            query_by_ids=lambda *args, **kwargs: pd.DataFrame(),
            apply_yes_no_columns=lambda df, *args, **kwargs: df,
            apply_dict_labels_batch=lambda df, *args, **kwargs: df,
            apply_dict_labels=lambda df, *args, **kwargs: df,
            yes_no=lambda value: value,
        )
        _module(
            'field_value_maps',
            FIELD_VALUE_MAPS={},
            apply_local_value_map=lambda df, *args, **kwargs: df,
        )
        _module(
            'cross_db_join',
            CrossDbJoinExecutor=type('CrossDbJoinExecutor', (), {}),
            CrossDbJoinSpec=type('CrossDbJoinSpec', (), {}),
        )
        _module(
            'shelf_data_utils',
            resolve_shelf_order_source=lambda: 'fake_shelf_source',
            resolve_data_source=lambda *args, **kwargs: 'fake_shelf_source',
            validate_order_number=lambda value: value,
            classify_yield_type=lambda *args, **kwargs: '收益',
            apply_conditional_yield_range=lambda df, *args, **kwargs: df,
            label_with_fallback=lambda value, *args, **kwargs: value,
            yes_no_fallback=lambda value, *args, **kwargs: value,
            RAISING_CURRENCY_LOCAL_MAP={},
            SHELF_LABEL_DATA_TABLE='fake_shelf_label_data',
            apply_default_sort_and_uniqueness_check=lambda df, *args, **kwargs: df,
            SHELF_DETAIL_SORT_CONFIG=[],
            SHELF_DETAIL_UNIQUE_FIELDS=[],
        )

        if not use_real_export_shelf_data:
            def _build_overview_sheet(ws, export_name, timestamp, org_id, bank_name,
                                      shelf_label, date_start, customer_sheet_count,
                                      total_records, logger=None):
                ws['A1'] = '导出概览'
                ws['A3'] = '总记录数'
                ws['B3'] = total_records

            _module(
                'export_shelf_data',
                enrich_shelf_label_source=lambda df, *args, **kwargs: df,
                enrich_base_library_info=lambda df, *args, **kwargs: df,
                build_export_df=lambda df, *args, **kwargs: df,
                build_overview_sheet=_build_overview_sheet,
            )

        with mock.patch.dict(sys.modules, fake_modules, clear=False):
            if use_real_export_shelf_data:
                import importlib.util
                export_shelf_spec = importlib.util.spec_from_file_location(
                    f'export_shelf_data_for_{module_name}',
                    export_shelf_data_file,
                )
                export_shelf_module = importlib.util.module_from_spec(export_shelf_spec)
                sys.modules['export_shelf_data'] = export_shelf_module
                export_shelf_spec.loader.exec_module(export_shelf_module)

            import importlib.util
            spec = importlib.util.spec_from_file_location(module_name, target_file)
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            return module

    def test_generate_overview_md_passes_expected_shared_contract(self):
        """共享概览数据层应传递完整的共享包装器参数集合。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            module = self._load_c002_target_module(temp_dir)
            xlsx_path = os.path.join(temp_dir, '招商银行货架顺序_导出_20260731_160000.xlsx')
            out_df = pd.DataFrame([
                {'货架顺序': 1, '产品ID': 'P001'},
                {'货架顺序': 2, '产品ID': 'P002'},
            ])
            df_raw = pd.DataFrame([{'raw': 1}, {'raw': 2}, {'raw': 3}])
            captured = {}

            def fake_generate_shelf_export_overview(**kwargs):
                captured.update(kwargs)
                return (
                    {'概览结果路径': os.path.join(temp_dir, 'shared_概览.md')},
                    os.path.join(temp_dir, 'shared_概览.md'),
                )

            module.generate_shelf_export_overview = fake_generate_shelf_export_overview

            md_path = module.generate_overview_md(
                export_name='招商银行货架顺序',
                timestamp='20260731_160000',
                xlsx_path=xlsx_path,
                org_id=1001,
                bank_name='招商银行',
                target_date='2026-07-20',
                spider_order=2,
                out_df=out_df,
                df_raw=df_raw,
            )

            self.assertTrue(md_path.endswith('_概览.md'))
            self.assertEqual(captured['export_name'], '招商银行货架顺序')
            self.assertEqual(captured['output_path'], xlsx_path)
            self.assertEqual(captured['org_scope'], '招商银行（org_id=1001）')
            self.assertEqual(captured['stats_date'], '2026-07-20')
            self.assertEqual(captured['sheet_count'], 1)
            self.assertEqual(captured['total_records'], 2)
            self.assertIn('每日货架详情表', captured['data_source'])
            self.assertIn('子产品表+母产品表+机构表+分类表+货架体系表', captured['base_join_desc'])
            self.assertEqual(
                list(captured['df_summary'].columns),
                ['银行', '货架统计日期', '采集频次', '记录数', '字段数'],
            )
            self.assertEqual(captured['extra_info']['查询原始行数'], 3)
            self.assertEqual(captured['extra_info']['导出字段数'], len(out_df.columns))
            self.assertEqual(captured['extra_info']['采集频次'], '第2次')

    def test_generate_overview_md_calls_generate_shelf_export_overview(self):
        """generate_overview_md 应委托共享包装器输出货架概览。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            module = self._load_c002_target_module(temp_dir)
            xlsx_path = os.path.join(temp_dir, '招商银行货架顺序.xlsx')
            out_df = pd.DataFrame([{'货架顺序': 1, '产品ID': 'P001'}])
            df_raw = pd.DataFrame([{'raw': 1}])
            captured = {}

            def fake_generate_shelf_export_overview(**kwargs):
                captured.update(kwargs)
                return (
                    {'概览结果路径': os.path.join(temp_dir, 'shared_概览.md')},
                    os.path.join(temp_dir, 'shared_概览.md'),
                )

            module.generate_shelf_export_overview = fake_generate_shelf_export_overview

            md_path = module.generate_overview_md(
                export_name='招商银行货架顺序',
                timestamp='20260731_160000',
                xlsx_path=xlsx_path,
                org_id=1001,
                bank_name='招商银行',
                target_date='2026-07-20',
                spider_order=2,
                out_df=out_df,
                df_raw=df_raw,
            )

            self.assertEqual(md_path, os.path.join(temp_dir, 'shared_概览.md'))
            self.assertEqual(captured['org_scope'], '招商银行（org_id=1001）')
            self.assertEqual(captured['stats_date'], '2026-07-20')
            self.assertEqual(captured['sheet_count'], 1)
            self.assertEqual(captured['extra_info']['采集频次'], '第2次')
            self.assertEqual(captured['extra_info']['查询原始行数'], 1)
            self.assertEqual(captured['extra_info']['导出字段数'], len(out_df.columns))

    def test_write_excel_with_overview_exposes_shared_overview_fields(self):
        """Excel 概览页应暴露共享概览契约中的核心字段。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            module = self._load_c002_target_module(temp_dir, use_real_export_shelf_data=True)
            out_df = pd.DataFrame([
                {'货架顺序': 1, '产品ID': 'P001', '货架统计日期': '2026-07-20'},
            ])

            xlsx_path, _ = module.write_excel_with_overview(
                out_df=out_df,
                export_dir=temp_dir,
                export_name='招商银行货架顺序',
                timestamp='20260731_160001',
                org_id=1001,
                bank_name='招商银行',
                target_date='2026-07-20',
                spider_order=2,
            )

            import openpyxl

            wb = openpyxl.load_workbook(xlsx_path)
            overview_sheet = wb['导出概览']
            overview_values = [
                str(value)
                for row in overview_sheet.iter_rows(values_only=True)
                for value in row
                if value is not None
            ]

            # 规范 R（法律声明）：第一个 sheet 必须为法律声明页
            self.assertEqual(wb.sheetnames[0], '声明页')
            self.assertEqual(wb['声明页']['B5'].value, '法律声明')
            self.assertEqual(wb.sheetnames[1], '导出概览')
            self.assertEqual(wb.sheetnames[2], '数据底稿')
            self.assertEqual(wb['数据底稿']['A1'].value, '货架顺序')
            self.assertIn('机构范围', overview_values)
            self.assertIn('统计日期', overview_values)
            self.assertIn('输出结果路径', overview_values)
            self.assertIn('概览结果路径', overview_values)

    def test_write_excel_with_overview_calls_generate_shelf_export_overview(self):
        """Excel 概览主路径应委托共享包装器写入，而不是本地手工补丁。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            module = self._load_c002_target_module(temp_dir)
            out_df = pd.DataFrame([
                {'货架顺序': 1, '产品ID': 'P001', '货架统计日期': '2026-07-20'},
            ])
            captured = {}

            def fake_generate_shelf_export_overview(**kwargs):
                captured.update(kwargs)
                wb = kwargs['wb']
                ws = wb.create_sheet('导出概览', 0)
                ws['A1'] = '导出概览'
                ws['A3'] = '机构范围'
                ws['B3'] = kwargs['org_scope']
                return (
                    {'概览结果路径': kwargs['output_path'].replace('.xlsx', '_概览.md')},
                    kwargs['output_path'].replace('.xlsx', '_概览.md'),
                )

            module.generate_shelf_export_overview = fake_generate_shelf_export_overview

            xlsx_path, wb = module.write_excel_with_overview(
                out_df=out_df,
                export_dir=temp_dir,
                export_name='招商银行货架顺序',
                timestamp='20260731_160003',
                org_id=1001,
                bank_name='招商银行',
                target_date='2026-07-20',
                spider_order=2,
            )

            self.assertEqual(captured['wb'], wb)
            self.assertEqual(captured['output_path'], xlsx_path)
            self.assertEqual(captured['export_name'], '招商银行货架顺序')
            self.assertEqual(captured['org_scope'], '招商银行（org_id=1001）')
            self.assertEqual(captured['stats_date'], '2026-07-20')
            self.assertEqual(captured['sheet_count'], 1)
            self.assertEqual(captured['total_records'], 1)
            self.assertEqual(captured['extra_info']['采集频次'], '第2次')
            self.assertEqual(captured['extra_info']['导出字段数'], len(out_df.columns))
            # 规范 R（法律声明）：第一个 sheet 必须为法律声明页
            self.assertEqual(wb.sheetnames[0], '声明页')
            self.assertEqual(wb.sheetnames[1], '导出概览')
            self.assertEqual(wb.sheetnames[2], '数据底稿')

    def test_generate_overview_md_fallback_matches_shared_markdown_sections(self):
        """MD 兜底文档也应保留共享概览契约中的关键字段名。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            module = self._load_c002_target_module(temp_dir)
            xlsx_path = os.path.join(temp_dir, '招商银行货架顺序_导出_20260731_160002.xlsx')
            out_df = pd.DataFrame([
                {'货架顺序': 1, '产品ID': 'P001'},
                {'货架顺序': 2, '产品ID': 'P002'},
            ])
            df_raw = pd.DataFrame([{'raw': 1}])

            module.generate_shelf_export_overview = mock.Mock(side_effect=RuntimeError('boom'))

            md_path = module.generate_overview_md(
                export_name='招商银行货架顺序',
                timestamp='20260731_160002',
                xlsx_path=xlsx_path,
                org_id=1001,
                bank_name='招商银行',
                target_date='2026-07-20',
                spider_order=2,
                out_df=out_df,
                df_raw=df_raw,
            )

            with open(md_path, encoding='utf-8') as f:
                content = f.read()

            self.assertIn('# 招商银行货架顺序 - 导出概览', content)
            self.assertIn('货架顺序', content)
            self.assertIn('| 机构范围 |', content)
            self.assertIn('| 统计日期 |', content)
            self.assertIn('| 输出结果路径 |', content)
            self.assertIn('| 概览结果路径 |', content)


class TestEndToEndCompliance(unittest.TestCase):
    """端到端合规性验证"""

    def test_all_six_issues_addressed(self):
        """验证：6类问题全部有对应修复"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()

        # 1. 路径管理
        self.assertIn('path_manager', content)
        self.assertIn('resolve_export_path', content)

        # 2. 用户确认
        self.assertIn('confirm_before_export', content)

        # 3. 字段顺序
        self.assertIn('build_export_df', content)
        self.assertIn('required_fields', content)

        # 4. 数据完整性
        self.assertIn('enrich_shelf_label_source', content)
        self.assertIn('enrich_base_library_info', content)

        # 5. 概览MD
        self.assertIn('generate_shelf_export_overview', content)
        self.assertIn('generate_overview_md', content)

        # 6. 检查报告
        self.assertIn('generate_shelf_check_report_bundle', content)

    def test_version_is_v2(self):
        """验证：版本号为 v2.x.x（v2.1.7 修复：已升级到 v2.1.0）"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # 检查版本号以 v2. 开头即可（v2.0.0 / v2.1.0 / v2.1.7 都算 v2）
        import re
        match = re.search(r"__version__\s*=\s*['\"]v?(\d+\.\d+)", content)
        self.assertIsNotNone(match, '未找到 __version__ 声明')
        self.assertTrue(match.group(1).startswith('2.'), f'版本号应为 v2.x，当前: {match.group(1)}')

    def test_main_flow_has_11_steps(self):
        """验证：主流程包含11个步骤"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        for step in range(1, 12):
            self.assertIn(f'[Step {step}]', content)


if __name__ == '__main__':
    unittest.main(verbosity=2)
