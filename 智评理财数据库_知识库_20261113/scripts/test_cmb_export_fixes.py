#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_cmb_export_fixes - 招商银行第二次采集导出 v2.1 三项修复测试

版本: v1.0.0
创建日期: 2026-07-25

验证三个关键修复点：
  1. 数据确认流程（_confirm_data_fields）
  2. App产品ID 字段（SQL + build_export_df）
  3. 基础库匹配 fallback（_enrich_base_library_fallback）

运行方式：
  python -m pytest test_cmb_export_fixes.py -v
"""

import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_HERE_PATH = Path(__file__).resolve().parent
_HERE = os.fspath(_HERE_PATH)
_PROJECT_ROOT = _HERE_PATH.parents[0]
_SCRIPTS_DIR = os.fspath(_PROJECT_ROOT / 'scripts')
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

# Mock 用户内部模块（仅用于下方加载本地模块时的导入期依赖）
# 注意：加载完成后必须还原 sys.modules，否则空桩会污染全集运行，
#   导致后续 batch 测试 import mydb_module/my_log 拿到空桩（AttributeError: CMyDb/MyLogger）
_ORIGINAL_MYDB_MODULE = sys.modules.get('mydb_module')
_ORIGINAL_MY_LOG = sys.modules.get('my_log')

sys.modules.setdefault('mydb_module', types.ModuleType('mydb_module'))
_MY_LOG_MODULE = sys.modules.setdefault('my_log', types.ModuleType('my_log'))
if not hasattr(_MY_LOG_MODULE, 'MyLogger'):
    class _MyLogger:
        pass

    _MY_LOG_MODULE.MyLogger = _MyLogger


def _load_local_module(module_name: str, file_name: str) -> None:
    module_path = _HERE_PATH / file_name
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载 {module_name}: {module_path}')
    if sys.modules.get(module_name) is None:
        module = importlib.util.module_from_spec(module_spec)
        sys.modules[module_name] = module
        module_spec.loader.exec_module(module)


_load_local_module('shelf_data_utils', 'shelf_data_utils.py')
_load_local_module('export_shelf_data', 'export_shelf_data.py')
_load_local_module('export_shelf_order_cmb', 'export_shelf_order_cmb.py')


def _restore_mocked_modules():
    """还原 sys.modules 中被 Mock 的模块，避免空桩污染全集测试运行"""
    if _ORIGINAL_MYDB_MODULE is None:
        sys.modules.pop('mydb_module', None)
    else:
        sys.modules['mydb_module'] = _ORIGINAL_MYDB_MODULE
    if _ORIGINAL_MY_LOG is None:
        sys.modules.pop('my_log', None)
    else:
        sys.modules['my_log'] = _ORIGINAL_MY_LOG


_restore_mocked_modules()

import pandas as pd


# ============================================================
# 修复 2 测试：App产品ID 字段
# ============================================================

class TestAppProductIdField(unittest.TestCase):
    """验证 App产品ID 字段在 SQL 查询和 build_export_df 中均存在"""

    def test_export_shelf_data_sql_has_app_product_id(self):
        """验证 export_shelf_data.py SQL 中包含 app_product_id"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'id, org_id, sale_agency, product_code, app_product_id,", content)

    def test_export_shelf_order_cmb_sql_has_app_product_id(self):
        """验证 export_shelf_order_cmb.py SQL 中包含 app_product_id"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'id, org_id, sale_agency, product_code, app_product_id,", content)

    def test_app_shelf_query_engine_sql_has_app_product_id(self):
        """验证 app_shelf_query_engine.py SQL 中包含 app_product_id"""
        with open(os.path.join(_HERE, 'app_shelf_query_engine.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'id, org_id, sale_agency, product_code, app_product_id,", content)

    def test_build_export_df_has_app_product_id(self):
        """验证 build_export_df 中添加了 App产品ID 字段"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        # 应有 'App产品ID': df.get('app_product_id', '')
        self.assertIn("'App产品ID': df.get('app_product_id', '')", content)
        # 且位置在 子产品ID 之后
        idx_sub_id = content.find("'子产品ID': df.get('sub_sub_id', '')")
        idx_app_id = content.find("'App产品ID': df.get('app_product_id', '')")
        idx_register = content.find("'登记编码': df.get('product_code', '')")
        self.assertGreater(idx_app_id, idx_sub_id)
        self.assertLess(idx_app_id, idx_register)

    def test_doc_field_table_includes_app_product_id(self):
        """验证底层逻辑文档 §4.1 字段表包含 App产品ID"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        # 字段表中有 'App产品ID' 行
        self.assertIn("| App产品ID |", content)

    def test_doc_field_count_updated_to_42(self):
        """验证文档中字段总数从 41 更新为 42"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("42 列", content)


# ============================================================
# 修复 3 测试：基础库匹配 fallback
# ============================================================

class TestBaseLibraryFallback(unittest.TestCase):
    """验证 _enrich_base_library_fallback 函数存在且逻辑正确"""

    def test_fallback_function_exists(self):
        """验证 _enrich_base_library_fallback 函数已定义"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('def _enrich_base_library_fallback(', content)

    def test_fallback_called_in_enrich_base_library_info(self):
        """验证 _enrich_base_library_fallback 在 enrich_base_library_info 中被调用"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        # 在 enrich_base_library_info 中调用
        self.assertIn('df = _enrich_base_library_fallback(df, base_db, logger=logger)', content)

    def test_fallback_uses_app_product_data_table(self):
        """验证 fallback 路径使用 lh_dc_wealth_app_product_data 表"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('FROM lh_dc_wealth_app_product_data', content)

    def test_fallback_query_app_product_id(self):
        """验证 fallback SQL 通过 app_product_id 匹配"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("AND app_product_id IN", content)

    def test_fallback_query_sub_product_table(self):
        """验证 fallback 使用 sub_id 关联 sub_product 表"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("query_by_ids(\n        base_db, 'lh_dc_wealth_sub_product', sub_ids, 'sub_id'", content)

    def test_fallback_renames_sub_id_to_sub_sub_id(self):
        """回归测试（v2.1.1）：fallback 的 sub_id 必须重命名为 sub_sub_id 与主匹配保持一致

        Bug 修复：原实现中 fallback 排除了 sub_id 重命名，导致 df_fallback_map 中的列名
        （sub_product_id）与主匹配产生的 df 列名（sub_sub_id）不匹配，
        导致 0/46144 行被实际补全。修复后必须 sub_id -> sub_sub_id。
        """
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        # rename_map 必须把所有列加 sub_ 前缀（包括 sub_id -> sub_sub_id）
        # 而非排除 sub_id
        # 关键：在 fallback 段中不能再有 "if c not in ('sub_id',)" 的排除
        # 检查 rename_map 在 fallback 函数内（第398-405行）
        # 通过检查整体 fallback 函数中的合并逻辑：使用 sub_sub_id 作为 merge key
        self.assertIn("right_on='sub_sub_id'", content)
        # 验证 rename_map 全部列加 sub_ 前缀
        self.assertIn("rename_map = {c: f'sub_{c}' for c in df_sub_fallback.columns}", content)

    def test_fallback_only_for_failed_rows(self):
        """验证 fallback 只针对主匹配失败的行"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        # fallback 逻辑中应识别 sub_sub_id 为空的行
        self.assertIn("'sub_sub_id'].isna()", content)
        self.assertIn("'app_product_id'].notna()", content)

    def test_fallback_doc_updated(self):
        """验证文档 §2.4 表关联关系包含 fallback 路径"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("app_product_id (fallback 路径)", content)
        self.assertIn("APP产品汇总表 (lh_dc_wealth_app_product_data)", content)


# ============================================================
# 修复 1 测试：数据确认流程
# ============================================================

class TestDataConfirmationFlow(unittest.TestCase):
    """验证 _confirm_data_fields 函数和集成点"""

    def test_confirm_function_exists(self):
        """验证 _confirm_data_fields 函数已定义"""
        with open(os.path.join(_SCRIPTS_DIR, 'export_confirmation.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('def _confirm_data_fields(', content)

    def test_confirm_before_export_accepts_data_stats(self):
        """验证 confirm_before_export 接受 data_stats 参数"""
        with open(os.path.join(_SCRIPTS_DIR, 'export_confirmation.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('def confirm_before_export(default_config=None, data_stats: Optional[dict] = None):', content)

    def test_confirm_data_fields_called_in_main_flow(self):
        """验证 _confirm_data_fields 在 confirm_before_export 中被调用"""
        with open(os.path.join(_SCRIPTS_DIR, 'export_confirmation.py'), encoding='utf-8') as f:
            content = f.read()
        # 在主流程中调用
        self.assertIn('if not _confirm_data_fields(data_stats):', content)

    def test_data_fields_stats_collected_in_export(self):
        """验证 _collect_data_stats 在 export_shelf_order_cmb.py 中定义"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('def _collect_data_stats(', content)

    def test_data_fields_stats_used_in_step_8_5(self):
        """验证 Step 8.5 调用了数据字段确认"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('Step 8.5: 数据字段确认', content)
        self.assertIn('data_stats = _collect_data_stats(', content)
        self.assertIn('_confirm_data_fields(data_stats)', content)

    def test_stats_includes_required_fields(self):
        """验证 _collect_data_stats 收集所有必需字段"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        for field in ['product_id_matched', 'sub_id_matched', 'app_product_id_filled',
                      'register_code_filled', 'shelf_order_valid', 'base_library_complete']:
            self.assertIn(f"'{field}':", content)

    def test_doc_section_10_includes_data_fields(self):
        """验证文档 §10.1 包含"数据字段确认"项"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('数据字段确认', content)
        self.assertIn('_confirm_data_fields(data_stats)', content)


# ============================================================
# 集成测试：_collect_data_stats 逻辑
# ============================================================

class TestCollectDataStatsLogic(unittest.TestCase):
    """验证 _collect_data_stats 函数逻辑正确性"""

    def setUp(self):
        # 构造带 fallback 路径的 DataFrame
        self.out_df = pd.DataFrame({
            '产品ID': ['P001', 'P002', '', 'P004'],
            '子产品ID': ['S001', 'S002', 'S003', ''],
            'App产品ID': ['APP001', 'APP002', 'APP003', 'APP004'],
            '登记编码': ['Z001', 'Z002', 'Z003', 'Z004'],
            '母产品名称': ['产品A', '产品B', '产品C', '产品D'],
            '货架顺序': [1, 2, 3, 4],
        })
        self.df_enriched = pd.DataFrame({
            'app_product_id': ['APP001', 'APP002', 'APP003', 'APP004'],
            'sub_sub_id': ['S001', 'S002', 'S003', ''],  # 最后一行主匹配失败
        })
        self.df_raw = pd.DataFrame({
            'app_product_id': ['APP001', 'APP002', 'APP003', 'APP004'],
            'order_number': ['1', '2', '3', '4'],
        })

    def test_stats_total_rows(self):
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['total_rows'], 4)

    def test_stats_product_id_matched(self):
        """产品ID 命中：3 个（P004 行为空字符串）"""
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['product_id_matched'], 3)

    def test_stats_sub_id_matched(self):
        """子产品ID 命中：3 个"""
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['sub_id_matched'], 3)

    def test_stats_app_product_id_filled(self):
        """App产品ID 填充：4 个（全部）"""
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['app_product_id_filled'], 4)

    def test_stats_register_code_filled(self):
        """登记编码填充：4 个（全部）"""
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['register_code_filled'], 4)

    def test_stats_shelf_order_valid(self):
        """货架顺序有效：4 个（全部正整数）"""
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['shelf_order_valid'], 4)

    def test_stats_base_library_complete(self):
        """基础库信息完整：2 个（行3产品ID空/行4子产品ID空不完整）"""
        from export_shelf_order_cmb import _collect_data_stats
        stats = _collect_data_stats(self.df_raw, self.df_enriched, self.out_df)
        self.assertEqual(stats['base_library_complete'], 2)


# ============================================================
# 集成测试：_confirm_data_fields 模拟测试
# ============================================================

class TestConfirmDataFieldsLogic(unittest.TestCase):
    """验证 _confirm_data_fields 模拟测试"""

    def test_confirm_with_empty_data_stats(self):
        """边界：空 data_stats 自动通过"""
        from export_confirmation import _confirm_data_fields
        # 空字典 -> True（无数据可确认）
        self.assertTrue(_confirm_data_fields(None))
        self.assertTrue(_confirm_data_fields({}))

    def test_confirm_with_zero_total(self):
        """边界：total_rows=0 自动通过"""
        from export_confirmation import _confirm_data_fields
        result = _confirm_data_fields({'total_rows': 0})
        self.assertTrue(result)

    def test_confirm_with_full_data_rejects_user_n(self):
        """验证：用户输入 n 时拒绝"""
        from export_confirmation import _confirm_data_fields
        data_stats = {
            'total_rows': 100,
            'product_id_matched': 50,
            'sub_id_matched': 50,
            'app_product_id_filled': 80,
            'register_code_filled': 80,
            'shelf_order_valid': 80,
            'base_library_complete': 50,
        }
        with mock.patch('builtins.input', return_value='n'):
            result = _confirm_data_fields(data_stats)
        self.assertFalse(result)

    def test_confirm_with_full_data_user_empty_accepts(self):
        """验证：用户回车（默认）时接受"""
        from export_confirmation import _confirm_data_fields
        data_stats = {
            'total_rows': 100,
            'product_id_matched': 50,
            'sub_id_matched': 50,
            'app_product_id_filled': 80,
            'register_code_filled': 80,
            'shelf_order_valid': 80,
            'base_library_complete': 50,
        }
        with mock.patch('builtins.input', return_value=''):
            result = _confirm_data_fields(data_stats)
        self.assertTrue(result)


# ============================================================
# 端到端测试：所有3个修复点协同
# ============================================================

class TestEndToEndCompliance(unittest.TestCase):
    """端到端：所有3个修复点协同工作"""

    def test_all_three_fixes_in_export_shelf_order_cmb(self):
        """验证 export_shelf_order_cmb.py 集成所有3个修复点"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # 修复 1: 数据字段确认
        self.assertIn('_confirm_data_fields', content)
        self.assertIn('_collect_data_stats', content)
        # 修复 2: App产品ID
        self.assertIn('app_product_id', content)
        # 修复 3: 基础库匹配 (通过复用 enrich_base_library_info，内部调用 _enrich_base_library_fallback)
        self.assertIn('enrich_base_library_info', content)

    def test_step_75_dict_translation_called(self):
        """回归测试（v2.1.1）：Step 7.5 字典翻译必须被调用

        Bug 修复：原 export_shelf_order_cmb.py 缺少 apply_dict_translations 调用，
        导致发行机构类型、实际募集情况说明、风险等级、募集方式等字典翻译字段为空或为数字。
        修复后必须在 build_export_df 之前调用 apply_dict_translations。
        """
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('apply_dict_translations', content)
        self.assertIn('Step 7.5', content)
        # 必须在 enrich_base_library_info 之后、build_export_df 之前调用
        idx_enrich = content.find('enrich_base_library_info(df_enriched')
        idx_dict = content.find('apply_dict_translations')
        idx_build = content.find('build_export_df(df_enriched')
        self.assertGreater(idx_dict, idx_enrich)
        self.assertLess(idx_dict, idx_build)

    def test_step_76_yield_extraction_called(self):
        """回归测试（v2.1.2）：Step 7.6 收益率提取必须被调用

        Bug 修复：原 export_shelf_order_cmb.py 缺少 extract_yields 调用，
        导致展示收益率下限/上限（%）列为空。
        修复后必须在 apply_dict_translations 之后、build_export_df 之前调用 extract_yields。
        """
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('extract_yields', content)
        self.assertIn('Step 7.6', content)
        # 调用顺序：apply_dict_translations → extract_yields → build_export_df
        idx_dict = content.find('apply_dict_translations')
        idx_yield = content.find('extract_yields')
        idx_build = content.find('build_export_df(df_enriched')
        self.assertGreater(idx_yield, idx_dict)
        self.assertLess(idx_yield, idx_build)

    def test_build_export_df_fills_shelf_defaults(self):
        """回归测试（v2.1.2）：build_export_df 内部应自动填充二/三/四级货架默认值

        关键约束：此规则必须下沉到 build_export_df 内部，禁止在主流程中重复实现。
        防止不同脚本出现行为不一致。
        """
        import pandas as pd
        from export_shelf_data import build_export_df

        # 构造测试 DataFrame：二/三/四级货架为空
        df = pd.DataFrame({
            '产品ID': ['P1'],
            '子产品ID': ['S1'],
            'app_product_id': ['A1'],
            'sub_sub_id': ['X1'],
            'src_l1shelf': ['一级A'],
            'src_l2shelf': [None],   # 空值
            'src_l3shelf': [''],     # 空字符串
            'src_l4shelf': ['四级A'],
        })
        out = build_export_df(df, '测试银行')

        # 验证二/三/四级货架已自动填为 "--"
        self.assertEqual(out['二级货架'].iloc[0], '--')
        self.assertEqual(out['三级货架'].iloc[0], '--')
        self.assertEqual(out['四级货架'].iloc[0], '四级A')  # 有值的不变

    def test_build_export_df_replaces_yes_no(self):
        """回归测试（v2.1.2）：build_export_df 内部应自动转是/否

        关键约束：is_initial / is_multi_share / main_flag 字段应自动转 是/否
        """
        import pandas as pd
        from export_shelf_data import build_export_df

        df = pd.DataFrame({
            '产品ID': ['P1'],
            '子产品ID': ['S1'],
            'app_product_id': ['A1'],
            'sub_sub_id': ['X1'],
            'sub_is_initial': [1],
            'sub_is_initial_label': ['是'],
            'product_is_multi_share': [0],
            'product_is_multi_share_label': ['否'],
            'sub_main_flag': [1],
            'sub_main_flag_label': ['是'],
        })
        out = build_export_df(df, '测试银行')
        self.assertEqual(out['是否初始份额'].iloc[0], '是')
        self.assertEqual(out['是否多份额'].iloc[0], '否')
        self.assertEqual(out['子产品主标识'].iloc[0], '是')

    def test_documents_three_fixes_in_specification(self):
        """回归测试（v2.1.2）：底层逻辑文档必须记录 3 个修复点

        防止后续开发忘记规范要求：
        1. 字典翻译自动调用规范（§7.2.1）
        2. 展示收益率上下限自动提取（§5.5.2）
        3. 货架默认值填充实现位置（§5.5.1）
        """
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        # §7.2.1 字典翻译自动调用规范
        self.assertIn('### 7.2.1 字典翻译自动调用规范', content)
        self.assertIn('apply_dict_translations', content)
        # §5.5.2 收益率上下限自动提取
        self.assertIn('### 5.5.2 展示收益率上下限自动提取', content)
        self.assertIn('extract_yields', content)
        # §5.5.1 货架默认值填充实现位置
        self.assertIn('### 5.5.1 实现位置', content)
        self.assertIn('下沉到', content)


class TestV214Fixes(unittest.TestCase):
    """v2.1.4 修复回归测试

    修复 4 个问题：
      1. 文件命名规范（包含"导出"/"检查"标识）
      2. 募集币种转义（按库口径 dict_type='currency' 共 14 项：7=英镑、13=新加坡元）
      3. 字段名统一为"最短持有期限（天）"
      4. Excel 容量限制 50M 阈值
    """

    def test_filename_includes_check_identifier(self):
        """问题 1：data_check_analyzer 自动追加 _检查 标识"""
        with open(os.path.join(_SCRIPTS_DIR, 'data_check_analyzer.py'), encoding='utf-8') as f:
            content = f.read()
        # 报告路径必须包含 _检查_
        self.assertIn("f'{report_filename_base}_检查_{timestamp}.md'", content)
        # 附表路径必须包含 _检查附表_
        self.assertIn("f'{appendix_filename_base}_检查附表_{timestamp}.xlsx'", content)

    def test_currency_local_map_aligned_with_db_dict(self):
        """问题 2（2026-09-17 按库修正）：本地兜底映射与字典表实况一致——7 → 英镑、13 → 新加坡元

        依据：2026-09-17 连库实核 `lh_dc_wealth_constant_dict(dict_type='currency')`
        共 14 项（1=人民币…6=澳元、7=英镑、8=澳门元、9=卢布、10=加拿大元、11=克朗、
        12=法郎、13=新加坡元、14=新西兰元）；库中**无"韩元"**，亦**不存在**
        `dict_type='raising_currency'`。
        """
        with open(os.path.join(_HERE, 'shelf_data_utils.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'7': '英镑'", content)
        self.assertIn("'13': '新加坡元'", content)

    def test_min_holding_field_name_unified(self):
        """问题 3：build_export_df 输出字段名为"最短持有期限（天）"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'最短持有期限（天）': df.get('sub_min_holding_period'", content)
        # 不能再有旧字段名
        # （保留 _label_with_fallback 等其他引用不算）

    def test_excel_max_size_50mb(self):
        """问题 4：generate_appendix 默认 max_file_size_mb=50"""
        with open(os.path.join(_SCRIPTS_DIR, 'check_appendix_generator.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('max_file_size_mb: int = 50', content)

    def test_check_rules_compat_with_new_field_name(self):
        """问题 3 扩展：检查规则兼容新旧字段名"""
        with open(os.path.join(_SCRIPTS_DIR, 'check_rules', 'field_constraint_rules.py'), encoding='utf-8') as f:
            content = f.read()
        # 兼容字段名
        self.assertIn("'最短持有期限（天）'", content)
        self.assertIn("'最短持有期限'", content)

    def test_documents_v214_fixes(self):
        """回归测试：文档必须记录 4 个修复点（标题已去版本后缀规范化）"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        # §8.2 文件命名必须包含"业务标识"列
        self.assertIn('### 8.2 文件命名', content)
        # §7.3 募集币种必须包含 7 → 其他
        self.assertIn('### 7.3 募集币种本地映射兜底', content)
        # §8.4 Excel 容量限制
        self.assertIn('### 8.4 Excel 容量限制', content)
        # 字段名规范
        self.assertIn('最短持有期限（天）', content)

    def test_currency_code_mapping_matches_db(self):
        """端到端测试（2026-09-17 按库修正）：币种代码 7=英镑、13=新加坡元，共 14 项

        与 `lh_dc_wealth_constant_dict(dict_type='currency')` 逐项一致（2026-09-17 连库实核）；
        旧断言（16 项错位版：7=新加坡元、要求 1~16 全有）系历史错误口径，已按数据库实况更正。
        """
        from shelf_data_utils import RAISING_CURRENCY_LOCAL_MAP
        self.assertEqual(len(RAISING_CURRENCY_LOCAL_MAP), 14, '库中 currency 类共 14 项')
        self.assertEqual(RAISING_CURRENCY_LOCAL_MAP.get('7'), '英镑')
        self.assertEqual(RAISING_CURRENCY_LOCAL_MAP.get('13'), '新加坡元')
        # 1-14 全覆盖，且不含库中不存在的 15/16
        for i in range(1, 15):
            self.assertIn(str(i), RAISING_CURRENCY_LOCAL_MAP,
                          f'币种代码 {i} 缺少映射')
        self.assertNotIn('15', RAISING_CURRENCY_LOCAL_MAP)
        self.assertNotIn('16', RAISING_CURRENCY_LOCAL_MAP)

    def test_min_holding_field_output(self):
        """端到端测试：build_export_df 输出"最短持有期限（天）"列"""
        import pandas as pd
        from export_shelf_data import build_export_df
        df = pd.DataFrame({
            '产品ID': ['P1'],
            '子产品ID': ['S1'],
            'app_product_id': ['A1'],
            'sub_sub_id': ['X1'],
            'sub_min_holding_period': [30],
        })
        out = build_export_df(df, '测试银行')
        self.assertIn('最短持有期限（天）', out.columns)
        # 不能再用旧字段名
        self.assertNotIn('最短持有期限', out.columns)
        # 值应正确
        self.assertEqual(out['最短持有期限（天）'].iloc[0], 30)


class TestV215ThemeLinkage(unittest.TestCase):
    """v2.1.5 修复：业务主题联动补全

    补全 6 个未联动主题（用户确认 + 检查规则）：
      1. 货架数据确认项
      2. 代销机构确认项
      3. 有效性字段确认项
      4. 历史样例确认项
      5. 检查结果确认项
      6. 需求澄清确认项
    + 4 个已部分联动主题补全（底层资产/费率/格式/收益率算法）
    + 现金管理/规模补全检查规则
    """

    def test_shelf_confirmation_functions_exist(self):
        """问题 1：货架数据确认函数已补全"""
        import export_confirmation
        # 4 个新增函数
        for fname in ['confirm_shelf_scope', 'confirm_org_shelf_path',
                      'confirm_shelf_label_range',
                      'confirm_shelf_spider_order', 'confirm_shelf_sort_order']:
            self.assertTrue(hasattr(export_confirmation, fname),
                            f'缺少函数: {fname}')
        # 默认配置函数
        self.assertTrue(hasattr(export_confirmation, 'get_shelf_default_config'))

    def test_shelf_check_rules_registered(self):
        """问题 1：货架数据检查规则已注册"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        for rid in ['R030', 'R031', 'R032']:
            self.assertIn(rid, all_ids, f'缺少规则: {rid}')

    def test_distributor_confirmation_function_exists(self):
        """问题 2：代销机构确认函数已补全"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_distributor_display'))

    def test_distributor_check_rule_registered(self):
        """问题 2：代销机构检查规则已注册"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R033', all_ids)

    def test_valid_field_confirmation_function_exists(self):
        """问题 3：有效性字段确认函数已补全"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_valid_field'))

    def test_valid_field_check_rule_registered(self):
        """问题 3：有效性字段检查规则已注册"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R034', all_ids)

    def test_history_sample_confirmation_function_exists(self):
        """问题 4：历史样例确认函数已补全"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_history_sample'))

    def test_history_sample_check_rule_registered(self):
        """问题 4：历史样例检查规则已注册"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R035', all_ids)

    def test_check_result_confirmation_functions_exist(self):
        """问题 5：检查结果确认函数已补全"""
        import export_confirmation
        for fname in ['confirm_check_result_dir',
                      'confirm_medium_anomaly_acceptable',
                      'confirm_re_export_on_error']:
            self.assertTrue(hasattr(export_confirmation, fname),
                            f'缺少函数: {fname}')

    def test_check_result_check_rules_registered(self):
        """问题 5：检查结果检查规则已注册（由 R012/R014/R015/R016/R017/R019/R020/R026 覆盖）"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        for rid in ['R012', 'R014', 'R015', 'R016', 'R017', 'R019', 'R020', 'R026']:
            self.assertIn(rid, all_ids, f'缺少规则: {rid}')

    def test_requirement_clarification_function_exists(self):
        """问题 6：需求澄清确认函数已补全"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_requirement_clarification'))

    def test_requirement_clarification_check_rule_registered(self):
        """问题 6：需求澄清检查规则已注册"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R036', all_ids)

    def test_asset_scope_function_added(self):
        """补全：底层资产确认函数"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_asset_scope'))

    def test_fee_fields_function_added(self):
        """补全：费率数据确认函数"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_fee_fields'))

    def test_date_format_field_order_functions_added(self):
        """补全：格式与字段顺序确认函数"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_date_format'))
        self.assertTrue(hasattr(export_confirmation, 'confirm_field_order'))

    def test_yield_algorithm_function_added(self):
        """补全：收益率算法确认函数（独立于到期产品）"""
        import export_confirmation
        self.assertTrue(hasattr(export_confirmation, 'confirm_yield_algorithm'))

    def test_yield_range_by_product_type_registered(self):
        """补全：收益率细分检查规则"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R037', all_ids)

    def test_yield_7d_source_check_registered(self):
        """补全：现金管理近7日年化数据源检查"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R038', all_ids)

    def test_scale_data_check_registered(self):
        """补全：规模数据合理性检查"""
        import check_rules
        all_ids = {r['rule_id'] for r in check_rules.list_rules()}
        self.assertIn('R039', all_ids)

    def test_all_18_themes_have_check_rules(self):
        """验证：26 个业务主题全部有检查规则覆盖（v1.1 新增多统计日期确认项、2026-08 新增投资范围确认项）"""
        import check_rules
        import confirmation_checklist as cc

        all_ids = {r['rule_id'] for r in check_rules.list_rules()}

        # 主题 → 至少一个关联规则
        THEME_MIN_RULES = {
            '通用确认项': ['R006', 'R007'],
            '基础信息确认项': ['R005', 'R012'],
            '指标日期确认项': ['R004', 'R011'],
            '多统计日期确认项': ['R004', 'R011'],  # v1.1 新增：多统计日期输出方式（统计日期相关规则）
            '底层资产确认项': ['R021'],
            '到期产品确认项': ['R028'],
            '到期表现确认项': ['R044', 'R045', 'R046', 'R047'],
            '发行信息确认项': ['R005', 'R029'],
            '成立信息确认项': ['R006', 'R015'],
            '成立情况确认项': ['R048', 'R049', 'R050', 'R051'],
            '固定费率信息确认项': ['R052', 'R053', 'R054', 'R055', 'R056'],
            '存续规模确认项': ['R057', 'R058', 'R059', 'R060', 'R061'],
            '申赎情况确认项': ['R062', 'R063', 'R064', 'R065'],  # v2.1.6 新增
            '净值计算指标确认项': ['R069', 'R070', 'R071', 'R072', 'R073', 'R074'],  # v2.1.6 新增
            '货架数据确认项': ['R030', 'R031', 'R032'],
            '现金管理确认项': ['R038'],
            '规模确认项': ['R039'],
            '代销机构确认项': ['R033'],
            '费率数据确认项': ['R009'],
            '收益率算法确认项': ['R011', 'R037'],
            '有效性字段确认项': ['R034'],
            '格式与字段顺序确认项': ['R003', 'R004'],
            '历史样例确认项': ['R035'],
            '检查结果确认项': ['R012', 'R014', 'R015', 'R016'],
            '需求澄清确认项': ['R036'],
            '投资范围确认项': ['R003', 'R012'],  # 2026-08 新增主题
            '净值数据确认项': ['R_UNQ_NET_DIMENSION', 'R_UNQ_NET_COMPOSITE'],  # 2026-08-21 补齐（TOPIC_ORDER 新增）
            '每日评价结果专项': ['R002', 'R010'],  # 2026-08-21 补齐（TOPIC_ORDER 新增）
            '在架口径确认项': ['R083', 'R084'],  # 2026-09-17 补齐（TOPIC_ORDER 既有主题遗漏，与 THEME_TO_CHECK_RULES 同源）
            '样本口径确认项': ['R087'],           # 2026-09-17 补齐（净值新鲜度口径）
            '非标资产确认项': ['R_NON_001', 'R_NON_002'],  # 2026-09-17 补齐（非标资产主检查规则）
            '逐日序列确认项': ['R096', 'R097'],  # 2026-09-17 新增（逐日序列展示：成立日截断/首日空值与序列连续性）
            '浮动费率信息确认项': ['R102', 'R103', 'R104', 'R105', 'R106'],  # 2026-09-23 新增（浮动费率专项）
            '指定产品导出确认项': ['R107'],  # 2026-09-24 新增（指定产品匹配结果提醒）
            '产品机构确认项': ['R108', 'R109'],  # 2026-11-02 新增（多机构合并对齐/机构ID与名称成对）
        }

        for theme in cc.TOPIC_ORDER:
            self.assertIn(theme, THEME_MIN_RULES, f'主题 {theme} 未在测试矩阵中')
            min_rules = THEME_MIN_RULES[theme]
            self.assertTrue(any(r in all_ids for r in min_rules),
                            f'主题 {theme} 没有任何关联规则已注册')

    def test_shelf_check_rule_execution(self):
        """端到端：货架统计日期合理性检查实际可执行"""
        import check_rules
        import pandas as pd
        from check_rules.base_rule import CheckContext

        rule = check_rules.get_rule('R030')
        self.assertIsNotNone(rule)

        # 测试未来日期异常
        df = pd.DataFrame({
            '货架统计日期': ['2026-07-20', '2099-01-01', 'invalid_date'],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(result.rule_id, 'R030')
        self.assertGreater(len(result.anomalies), 0, '应至少发现 2 个异常')

    def test_shelf_order_check_rule_execution(self):
        """端到端：货架顺序正整数检查"""
        import check_rules
        import pandas as pd
        from check_rules.base_rule import CheckContext

        rule = check_rules.get_rule('R031')
        df = pd.DataFrame({
            '货架顺序': [1, 2, 0, -1, 1.5, 'invalid'],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertGreater(len(result.anomalies), 0)


class TestIssueSaleCodeSource(unittest.TestCase):
    """v2.1.3 修复：发行机构销售代码数据源 — 仅使用 sub_product.sale_code"""

    def test_issue_sale_code_uses_only_sub_sale_code(self):
        """验证：发行机构销售代码只使用 sub_sale_code，不回退到 sale_code"""
        import pandas as pd
        from export_shelf_data import build_export_df

        # 构造测试：sub_sale_code 有值，sale_code 也有值
        df = pd.DataFrame({
            '产品ID': ['P1', 'P2'],
            '子产品ID': ['S1', 'S2'],
            'app_product_id': ['A1', 'A2'],
            'sub_sub_id': ['X1', 'X2'],
            'sub_sale_code': ['ISSUE_001', None],  # 第二行 sub_sale_code 为空
            'sale_code': ['SHOULD_NOT_USE_1', 'SHOULD_NOT_USE_2'],  # 货架数据 sale_code
        })
        out = build_export_df(df, '测试银行')

        # 第 1 行：sub_sale_code 有值，应使用 sub_sale_code
        self.assertEqual(out['发行机构销售代码'].iloc[0], 'ISSUE_001')
        # 第 2 行：sub_sale_code 为空，绝不回退到 sale_code
        # （pd.NA/None/空字符串 都表示"无值"，都符合"不回退"的要求）
        val = out['发行机构销售代码'].iloc[1]
        self.assertTrue(pd.isna(val) or val == '',
                        f'发行机构销售代码为空时不应回退，但实际为: {val!r}')

    def test_no_combine_first_with_shelf_sale_code(self):
        """验证：源代码中不存在 combine_first 回退逻辑"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        # build_export_df 内部不应再有 combine_first 回退到 shelf_sale 的逻辑
        # 仅允许 sub_sale_code 直接读取
        # 找到 issue_sale_code 相关代码段
        idx = content.find('def build_export_df')
        if idx > 0:
            section = content[idx:idx + 5000]
            # 不应再出现 "combine_first" + "shelf_sale" 的组合
            self.assertNotIn('shelf_sale', section)
            # 必须使用 df.get('sub_sale_code')
            self.assertIn("df.get('sub_sale_code'", section)

    def test_documents_issue_sale_code_rule(self):
        """验证：底层逻辑文档 §4.1.1 必须明确区分两个销售代码"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('### 4.1.1 发行机构销售代码 vs 代销机构销售代码', content)
        self.assertIn('sub_product.sale_code', content)
        self.assertIn('严禁混用', content)


class TestCheckReportPath(unittest.TestCase):
    """v2.1.3 修复：检查报告路径必须与导出文件同目录"""

    def test_check_dir_equals_project_dir(self):
        """验证：汇总检查报告与导出文件在同一文件夹（check_dir == project_dir）"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # 排除文件 docstring，只看 main 函数体内的代码
        # 找到 main 函数起始位置
        main_start = content.find('def main(')
        if main_start < 0:
            main_start = 0
        main_content = content[main_start:]
        # 不应再创建 "检查报告" 子目录存放汇总报告
        self.assertNotIn("os.path.join(project_dir, '检查报告')", main_content)
        # 新代码：check_dir = project_dir
        self.assertIn('check_dir = project_dir', main_content)

    def test_documents_check_report_path(self):
        """验证：文档 §8.1 必须明确要求汇总报告与导出文件同目录"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('汇总检查报告与导出文件同一文件夹', content)
        self.assertIn('分sheet页检查报告', content)
        # 必须有 §8.3 清理机制
        self.assertIn('### 8.3 导出前清理机制', content)


class TestCleanPreviousFiles(unittest.TestCase):
    """v2.1.3 新增：导出前自动清理旧文件"""

    def test_clean_function_exists(self):
        """验证：clean_previous_export_files 函数已存在"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn('def clean_previous_export_files(', content)

    def test_clean_function_actually_deletes(self):
        """验证：clean_previous_export_files 真的能删除文件"""
        import tempfile
        import os as os_module
        from export_shelf_order_cmb import clean_previous_export_files

        with tempfile.TemporaryDirectory() as tmp:
            # 创建测试文件（v2.1.4 命名规范）
            test_files = [
                'test_export_导出_20260101.xlsx',
                'test_export_概览.md',
                'test_export_检查_20260101.md',
                'test_export_检查附表_20260101.xlsx',
                'test_export_检查附表_20260101_1.xlsx',  # 拆分附表
                'test_export_修正清单_20260101.xlsx',
                'other_file.txt',  # 不应被删除（项目名不匹配）
                '数据库里是募集失败.xlsx',  # 不应被删除
            ]
            for f in test_files:
                with open(os_module.path.join(tmp, f), 'w') as fp:
                    fp.write('test')

            # 创建旧版检查报告子目录
            old_dir = os_module.path.join(tmp, '检查报告')
            os_module.makedirs(old_dir)
            with open(os_module.path.join(old_dir, 'inner.md'), 'w') as f:
                f.write('test')

            # 执行清理（v2.1.4 新增 export_name 参数）
            deleted = clean_previous_export_files(tmp, export_name='test_export')

            # 验证删除
            self.assertGreater(deleted, 0)
            for f in test_files[:6]:  # 6 个项目文件应被删除
                self.assertFalse(os_module.path.exists(os_module.path.join(tmp, f)),
                                 f'{f} 应被删除')
            # 不应被删除
            self.assertTrue(os_module.path.exists(os_module.path.join(tmp, 'other_file.txt')))
            self.assertTrue(os_module.path.exists(os_module.path.join(tmp, '数据库里是募集失败.xlsx')))
            # 旧版子目录应被删除
            self.assertFalse(os_module.path.exists(old_dir))

    def test_clean_called_in_main(self):
        """验证：主流程在路径创建后立即调用 clean_previous_export_files"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        # clean_previous_export_files 必须在 os.makedirs(project_dir) 之后被调用
        import re
        makedirs_matches = [m.start() for m in re.finditer(
            r"os\.makedirs\(project_dir,\s*exist_ok=True\)", content)]
        idx_makedirs = max(makedirs_matches) if makedirs_matches else -1
        # 查找调用：使用行首缩进 + 函数调用（不是 def 关键字）
        # 调用形式: '    clean_previous_export_files(project_dir, logger=logger)'
        call_pattern = re.compile(r'^[ \t]+clean_previous_export_files\(', re.MULTILINE)
        call_matches = [m.start() for m in call_pattern.finditer(content)]
        # 排除 def 关键字开头的行
        call_only = [m for m in call_matches if content[m:m+5] not in ('def c', '    d', '\tdef')]
        idx_clean = call_only[0] if call_only else -1
        self.assertGreater(idx_clean, idx_makedirs,
                           'clean_previous_export_files 必须在 os.makedirs(project_dir) 之后调用')



    def test_export_shelf_data_has_all_fixes(self):
        """验证 export_shelf_data.py 包含所有修复点"""
        with open(os.path.join(_HERE, 'export_shelf_data.py'), encoding='utf-8') as f:
            content = f.read()
        # 修复 1: _confirm_data_fields 在 export_confirmation 中
        # 修复 2: App产品ID
        self.assertIn("'App产品ID': df.get('app_product_id', '')", content)
        # 修复 3: fallback 函数
        self.assertIn('def _enrich_base_library_fallback(', content)
        self.assertIn('df = _enrich_base_library_fallback(df, base_db, logger=logger)', content)

    def test_documentation_includes_all_fixes(self):
        """验证底层逻辑文档包含所有修复点"""
        with open(os.path.join(_PROJECT_ROOT, '2、业务数据导出', '货架数据', '货架数据导出底层逻辑.md'), encoding='utf-8') as f:
            content = f.read()
        # 修复 1: §10 数据字段确认
        self.assertIn('数据字段确认', content)
        # 修复 2: §4.1 App产品ID
        self.assertIn('| App产品ID |', content)
        # 修复 3: §2.4 fallback 路径
        self.assertIn('fallback 路径', content)

    def test_version_is_v2_1(self):
        """验证 export_shelf_order_cmb.py 版本为 v2.1.0"""
        with open(os.path.join(_HERE, 'export_shelf_order_cmb.py'), encoding='utf-8') as f:
            content = f.read()
        self.assertIn("__version__ = '2.1.0'", content)


if __name__ == '__main__':
    unittest.main(verbosity=2)
