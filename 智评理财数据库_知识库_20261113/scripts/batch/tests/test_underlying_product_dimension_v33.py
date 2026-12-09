#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v3.3 回归测试：底层资产产品维度下沉 + pandas 3.x 缺失值写盘修复

覆盖（2026-09-17）：
  1. export_underlying_asset_v2.dedupe_asset_rows_by_dimension
     - 母产品维度：键 = 登记编码 + 底层资产统计日期 + 底层资产序号（+ 投资方式），
       按规范 47 取代表性子产品（子产品主标识 DESC → 是否初始份额 DESC → 子产品ID ASC）
     - 子产品维度：键含发行机构销售代码，行为与历史一致（向后兼容）
  2. data_extraction_utils.normalize_missing_for_excel
     - pandas 可空扩展类型（Int64）缺失值 pd.NA → None，openpyxl 可写
     - float64 的 np.nan 保持原样（行为不变）
  3. 源码级接线断言：适配器读「产品维度」/导出范围路由、query_engine 写盘归一、
     Param_Data 兜底模式与注释对齐
"""
import importlib.util
import os
import sys
import tempfile
import unittest

import pandas as pd

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)
_KB_ROOT = os.path.dirname(_SCRIPTS_DIR)

if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'export_underlying_asset_v2': ('export_underlying_asset_v2.py',),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')
    module_path = os.path.join(_SCRIPTS_DIR, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


export_underlying_asset_v2 = _load_local_module('export_underlying_asset_v2')

_DEDUP_KEYS = ['底层资产序号', '底层资产统计日期', '投资方式']


def _sample_rows():
    """构造同一母产品下多份额 + 直接/间接的同序号资产行"""
    return pd.DataFrame([
        # 非主份额（旧份额）：产品维度下应被丢弃
        {'登记编码': 'A', '发行机构销售代码': 'S1', '子产品ID': 'sub_old',
         '子产品主标识': '否', '是否初始份额': '否',
         '底层资产序号': 1, '底层资产统计日期': '2026-06-30', '投资方式': '直接投资'},
        # 主份额且初始份额：应作为代表行
        {'登记编码': 'A', '发行机构销售代码': 'S2', '子产品ID': 'sub_rep',
         '子产品主标识': '是', '是否初始份额': '是',
         '底层资产序号': 1, '底层资产统计日期': '2026-06-30', '投资方式': '直接投资'},
        {'登记编码': 'A', '发行机构销售代码': 'S2', '子产品ID': 'sub_rep',
         '子产品主标识': '是', '是否初始份额': '是',
         '底层资产序号': 2, '底层资产统计日期': '2026-06-30', '投资方式': '直接投资'},
        # 主份额但非初始份额：main_flag 相同时应让位给初始份额（规范 47 第二排序键）
        {'登记编码': 'A', '发行机构销售代码': 'S3', '子产品ID': 'sub_main_not_initial',
         '子产品主标识': '是', '是否初始份额': '否',
         '底层资产序号': 1, '底层资产统计日期': '2026-06-30', '投资方式': '直接投资'},
        # 同序号但不同投资方式：合并展示下必须各自保留
        {'登记编码': 'A', '发行机构销售代码': 'S2', '子产品ID': 'sub_rep',
         '子产品主标识': '是', '是否初始份额': '是',
         '底层资产序号': 1, '底层资产统计日期': '2026-06-30', '投资方式': '间接投资'},
    ])


class TestDedupeAssetRowsByDimension(unittest.TestCase):
    """dedupe_asset_rows_by_dimension：子产品 / 母产品维度口径"""

    def test_001_function_exists(self):
        self.assertTrue(callable(export_underlying_asset_v2.dedupe_asset_rows_by_dimension))

    def test_002_product_dimension_keeps_representative_rows(self):
        """母产品维度：每个 (登记编码, 序号, 统计日期, 投资方式) 只保留代表性子产品行"""
        from export_underlying_asset_v2 import dedupe_asset_rows_by_dimension
        df = _sample_rows()
        out = dedupe_asset_rows_by_dimension(
            df, extra_dedup_keys=_DEDUP_KEYS, product_dimension='product')
        # 序号1-直接 / 序号1-间接 / 序号2-直接 → 3 行
        self.assertEqual(len(out), 3)
        self.assertEqual(set(out['子产品ID'].unique()), {'sub_rep'})
        # 代表行必须是初始份额（规范 47：主份额优先，其次初始份额）→ R079 不被误触发
        self.assertEqual(set(out['是否初始份额'].unique()), {'是'})

    def test_003_product_dimension_is_initial_priority(self):
        """main_flag 相同时，初始份额优先（规范 47 第二排序键）"""
        from export_underlying_asset_v2 import dedupe_asset_rows_by_dimension
        df = _sample_rows()
        out = dedupe_asset_rows_by_dimension(
            df, extra_dedup_keys=_DEDUP_KEYS, product_dimension='product')
        row_1_direct = out[(out['底层资产序号'] == 1) & (out['投资方式'] == '直接投资')]
        self.assertEqual(len(row_1_direct), 1)
        self.assertEqual(row_1_direct.iloc[0]['子产品ID'], 'sub_rep')

    def test_004_sub_dimension_behaviour_unchanged(self):
        """子产品维度：键含发行机构销售代码，多份额行全部保留（向后兼容）"""
        from export_underlying_asset_v2 import dedupe_asset_rows_by_dimension
        df = _sample_rows()
        out = dedupe_asset_rows_by_dimension(
            df, extra_dedup_keys=_DEDUP_KEYS, product_dimension='sub')
        self.assertEqual(len(out), len(df))
        self.assertEqual(set(out['子产品ID'].unique()),
                         {'sub_old', 'sub_rep', 'sub_main_not_initial'})

    def test_005_empty_and_none_safe(self):
        from export_underlying_asset_v2 import dedupe_asset_rows_by_dimension
        self.assertIsNone(dedupe_asset_rows_by_dimension(None))
        empty = pd.DataFrame(columns=['登记编码'])
        self.assertTrue(dedupe_asset_rows_by_dimension(empty).empty)

    def test_006_export_signature_accepts_product_dimension(self):
        """export_underlying_asset 必须新增 product_dimension 形参（默认 sub）"""
        import inspect
        sig = inspect.signature(export_underlying_asset_v2.export_underlying_asset)
        self.assertIn('product_dimension', sig.parameters)
        self.assertEqual(sig.parameters['product_dimension'].default, 'sub')
        self.assertIn('product_dimension',
                      inspect.signature(export_underlying_asset_v2._merge_with_invest_type).parameters)


class TestNormalizeMissingForExcel(unittest.TestCase):
    """pandas 3.x 可空扩展类型缺失值（pd.NA）写盘兼容"""

    def _df(self):
        return pd.DataFrame({
            '底层资产序号': pd.array([1, 2, None], dtype='Int64'),
            '数值列': [1.5, float('nan'), 3.5],
            '文本列': ['甲', None, '丙'],
        })

    def test_010_pd_na_is_not_writable_before_fix(self):
        """前置事实：未归一前 pd.NA 无法写入 Excel（openpyxl 抛 ValueError）"""
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        with self.assertRaises(ValueError):
            ws.cell(row=1, column=1, value=pd.NA)

    def test_011_normalize_removes_pd_na(self):
        from data_extraction_utils import normalize_missing_for_excel
        df = normalize_missing_for_excel(self._df())
        # 不再存在 pd.NA
        self.assertFalse(any(v is pd.NA for v in df['底层资产序号']))
        self.assertEqual(str(df['底层资产序号'].dtype), 'object')
        self.assertIsNone(df['底层资产序号'].iloc[2])

    def test_012_float_nan_untouched(self):
        """float64 列的 np.nan 保持原样（openpyxl 本就可写，行为不变）"""
        from data_extraction_utils import normalize_missing_for_excel
        df = normalize_missing_for_excel(self._df())
        self.assertTrue(pd.isna(df['数值列'].iloc[1]))

    def test_013_excel_write_succeeds_after_normalize(self):
        """归一后可正常写出 Excel（本次缺陷的直接回归）"""
        import openpyxl
        from data_extraction_utils import normalize_missing_for_excel
        df = normalize_missing_for_excel(self._df())
        wb = openpyxl.Workbook()
        ws = wb.active
        for i, row in enumerate(df.itertuples(index=False), start=1):
            for j, val in enumerate(row, start=1):
                ws.cell(row=i, column=j, value=val)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'x.xlsx')
            wb.save(path)
            self.assertTrue(os.path.exists(path))

    def test_014_empty_safe(self):
        from data_extraction_utils import normalize_missing_for_excel
        self.assertIsNone(normalize_missing_for_excel(None))
        self.assertTrue(normalize_missing_for_excel(pd.DataFrame()).empty)


class TestSourceWiringV33(unittest.TestCase):
    """源码级接线断言（防止后续改动把这几个口径再断掉）"""

    @staticmethod
    def _read(*rel):
        p = os.path.join(_KB_ROOT, *rel)
        with open(p, 'r', encoding='utf-8') as f:
            return f.read()

    def test_020_adapter_reads_product_dimension(self):
        content = self._read('scripts', 'batch', 'adapters', 'underlying_asset.py')
        self.assertIn("_records.get('产品维度')", content,
                      '适配器必须读取强制确认项「产品维度」')
        self.assertIn('product_dimension=product_dimension', content,
                      '适配器必须把产品维度透传给导出函数/去重')

    def test_021_adapter_uses_registry_defaults(self):
        content = self._read('scripts', 'batch', 'adapters', 'underlying_asset.py')
        self.assertIn('THEME_DEFAULT_UNIQUENESS_FIELDS', content,
                      '唯一键必须取 A0 注册表默认（母产品/子产品维度分流）')
        self.assertIn('THEME_DEFAULT_SORT_CONFIG', content,
                      '排序必须取 A0 注册表默认（母产品/子产品维度分流）')

    def test_022_adapter_picks_details_for_top10(self):
        content = self._read('scripts', 'batch', 'adapters', 'underlying_asset.py')
        self.assertIn("if export_type == 'top10'", content,
                      "导出范围 'top10'（底层资产详情）必须选用详情表")
        self.assertIn("'details' in tn", content,
                      '详情表按表名 details 选取')

    def test_023_query_engine_normalizes_before_write(self):
        content = self._read('scripts', 'query_engine.py')
        self.assertIn('normalize_missing_for_excel(df_fix', content,
                      '数据底稿写盘前必须调用缺失值归一')
        self.assertIn('def _is_missing(val)', content,
                      '_to_numeric/_to_integer 必须使用可识别 pd.NA 的缺失判定')

    def test_024_param_data_uses_persistent_connection_resolver(self):
        content = self._read('scripts', 'Param_Data.py')
        self.assertNotIn('_DB_CONNECT_MODE =', content)
        self.assertIn('resolve_connection', content)
        config = self._read('scripts', 'connection_config.py')
        self.assertIn("'崔彦达的电脑': 'IP'", config)
        self.assertIn('请先选择数据库连接方式', config)


if __name__ == '__main__':
    unittest.main(verbosity=2)
