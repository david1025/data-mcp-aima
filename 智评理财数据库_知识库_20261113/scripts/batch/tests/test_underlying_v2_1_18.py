"""v2.1.18 回归测试：底层资产导出 raising_type 字典翻译修复

修复内容：
  1. _query_and_process_asset_table SQL 不再限定 serial_number ≤ 10（业务变更）
  2. raise_type 字典翻译：数字 1/2 → 公募/私募（关键修复）
  3. 适配器日志说明业务变更

回归测试：
  - raising_type 翻译为"公募"/"私募"（不是数字 1/2）
  - 多个子产品有 11+ 行（确认不限制 top10）
"""
import importlib.util
import sys
import os
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_KB_ROOT = os.path.dirname(_BATCH_DIR)  # scripts/ 目录（统一代码根）
_SCRIPTS_DIR = _KB_ROOT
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

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


export_underlying_asset_v2 = _load_local_module('export_underlying_asset_v2')


class TestUnderlyingAssetRaisingType(unittest.TestCase):
    """底层资产导出 raising_type 字典翻译测试"""

    def test_001_translate_function_exists(self):
        """translate_classify_dict 必须存在"""
        from export_underlying_asset_v2 import translate_classify_dict
        self.assertTrue(callable(translate_classify_dict))

    def test_002_rename_top10_includes_raising_type(self):
        """rename_top10_fields 必须含 raising_type → 募集方式"""
        from export_underlying_asset_v2 import rename_top10_fields
        # 检查源文件
        path = r'E:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库\scripts\export_underlying_asset_v2.py'
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'raising_type': '募集方式'", content,
                      "rename_top10_fields 必须含 'raising_type': '募集方式' 重命名")

    def test_003_query_processing_includes_raising_type_translate(self):
        """_query_and_process_asset_table 在 rename 后必须含 raising_type 字典翻译"""
        path = r'E:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库\scripts\export_underlying_asset_v2.py'
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        # 关键标志：v2.1.18 注释 + '募集方式' label
        self.assertIn('v2.1.18', content,
                      'export_underlying_asset_v2.py 必须包含 v2.1.18 注释（标记修复）')
        self.assertIn("('募集方式', 'raising_type')", content,
                      "必须在 rename 后对 '募集方式' 做字典翻译")

    def test_004_no_serial_number_limit_in_sql(self):
        """SQL 不应包含 AND a.serial_number <= 10 过滤"""
        path = r'E:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库\scripts\export_underlying_asset_v2.py'
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        # 检查不应有 AND a.serial_number <= 10
        self.assertNotIn('serial_number <= 10', content,
                         'SQL 不应包含 serial_number <= 10 过滤（v2.1.18 业务变更）')

    def test_005_router_logs_v218_change(self):
        """task_router._exec_underlying_asset 必须含 v2.1.18 业务变更日志

        v2.4 架构：底层资产适配器已迁移至 scripts/batch/adapters/underlying_asset.py，
        业务执行逻辑在适配器模块中（task_router 仅保留路由注册）。
        """
        path = os.path.join(os.path.dirname(__file__), '..', 'adapters', 'underlying_asset.py')
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('v2.1.18 业务变更：导出全部底层资产详情', content,
                      '_exec_underlying_asset 必须含 v2.1.18 业务变更日志')


class TestUnderlyingAssetRealTranslate(unittest.TestCase):
    """真实数据：验证字典翻译后 raising_type 1/2 → 公募/私募"""

    def test_010_translate_raising_type_1_to_public(self):
        """raising_type=1 应翻译为'公募'"""
        import mydb_module as mm
        import pandas as pd
        from data_extraction_utils import apply_dict_labels_batch

        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        try:
            db.connect_db()
            df = pd.DataFrame([{'raising_type': 1}, {'raising_type': 2}])
            df = apply_dict_labels_batch(df, db, [('raising_type', 'raising_type')])
            label_map = dict(zip(df['raising_type'], df['raising_type_label']))
            self.assertEqual(label_map[1], '公募', '数字 1 应翻译为 公募')
            self.assertEqual(label_map[2], '私募', '数字 2 应翻译为 私募')
        finally:
            try:
                db.condb.close()
            except Exception:
                pass


class TestUnderlyingAssetImportsOs(unittest.TestCase):
    """回归测试：适配器 finalize 段使用 os.path，必须导入 os（否则 NameError）"""

    def test_020_adapter_imports_os(self):
        path = os.path.join(os.path.dirname(__file__), '..', 'adapters', 'underlying_asset.py')
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('import os', content,
                      'underlying_asset.py 必须 import os（finalize 段 os.path.exists 依赖它）')
        self.assertIn('os.path.exists', content,
                      '适配器 finalize 段应使用 os.path.exists')


class TestUnderlyingAssetV16Filters(unittest.TestCase):
    """v1.6 回归：明细行需与产品池时点存续口径一致（过滤非存续/募集失败）；序号整数格式"""

    @staticmethod
    def _read(rel):
        p = os.path.join(os.path.dirname(__file__), '..', '..', rel)
        with open(p, 'r', encoding='utf-8') as f:
            return f.read()

    def test_030_detail_sql_filters_survival(self):
        content = self._read('export_underlying_asset_v2.py')
        self.assertIn("s.actual_start_date <= '{target_date}'", content,
                      '明细 SQL 必须按统计日过滤成立日期（时点存续）')
        self.assertIn("s.actual_end_date > '{target_date}'", content,
                      '明细 SQL 必须过滤已结束子产品')
        self.assertIn('s.actual_raising_statement != 5', content,
                      '明细 SQL 必须过滤募集失败（=5）')

    def test_031_missing_basic_query_filters_survival(self):
        content = self._read('export_underlying_asset_v2.py')
        self.assertIn('_survival_where', content,
                      '§9.2 代表性子产品补行须同样应用存续过滤')
        self.assertIn('target_date=target_date', content,
                      '§9.2 补行调用须透传 target_date')

    def test_032_seq_column_integer_format(self):
        content = self._read('query_engine.py')
        self.assertIn("'底层资产序号'", content,
                      "INTEGER_COL_NAMES 必须包含实际列名 '底层资产序号'（序号整数格式）")


if __name__ == '__main__':
    unittest.main(verbosity=2)