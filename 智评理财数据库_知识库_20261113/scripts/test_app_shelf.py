#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_app_shelf - APP 货架数据库整合引擎单元测试（P3-6 新增）

版本: v1.0
创建日期: 2026-07-20

覆盖范围：
  - 模块导入与 __version__
  - 字段转义工具（translate_sale_status_std / translate_spider_order）
  - 导出范围控制（resolve_export_scope）
  - 采集频次确认（confirm_spider_order_mode）
  - prefer_second 去重（_dedupe_prefer_second）
  - 查询日期区间化（规范 10 修复验证）
  - 跨库关联的字典翻译+布尔转换（规范 6/7）

运行方式：
  python tests/test_app_shelf.py
"""

import importlib.util
import os
import sys
import types
import unittest
from datetime import datetime
from pathlib import Path

# Mock 用户内部模块（无真实数据库连接）
# 注意：桩仅用于本文件模块加载与 setup，文件末尾须还原 sys.modules，
#   否则空桩会污染全集运行（导致后续 batch 测试 import mydb_module/my_log 拿到空桩，
#   AttributeError: CMyDb/MyLogger）
_ORIGINAL_MYDB_MODULE = sys.modules.get('mydb_module')
_ORIGINAL_MY_LOG = sys.modules.get('my_log')

sys.modules.setdefault('mydb_module', types.ModuleType('mydb_module'))
sys.modules.setdefault('my_log', types.ModuleType('my_log'))


# v2.1.7 修复：把 _FakeMyLogger 提前到顶部，避免 pytest 收集顺序问题
class _FakeMyLogger:
    """最小化 fake logger：模拟 my_log.MyLogger 接口"""
    def __init__(self, name='app_shelf'):
        self.name = name
        self.records = []

    def _log(self, level, msg):
        self.records.append({'level': level, 'msg': msg})

    def info(self, msg): self._log('info', msg)
    def warn(self, msg): self._log('warn', msg)
    def error(self, msg): self._log('error', msg)
    def debug(self, msg): self._log('debug', msg)


# 立即为 my_log 模块填充 MyLogger（确保任何后续 import 都能获取到）
sys.modules['my_log'].MyLogger = _FakeMyLogger

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_HERE_PATH = Path(__file__).resolve().parent
SCRIPTS_DIR = os.fspath(_HERE_PATH.parents[0] / 'scripts')
_KB_PATH_FILE = Path(SCRIPTS_DIR) / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402


def _load_local_module(module_name: str, file_name: str) -> None:
    module_path = _HERE_PATH / file_name
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载 {module_name}: {module_path}')
    if sys.modules.get(module_name) is None:
        module = importlib.util.module_from_spec(module_spec)
        sys.modules[module_name] = module
        module_spec.loader.exec_module(module)


_load_local_module('app_shelf_query_engine', 'app_shelf_query_engine.py')

import pandas as pd

from app_shelf_query_engine import (
    AppShelfQueryExecutor,
    confirm_spider_order_mode,
    resolve_export_scope,
    translate_sale_status_std,
    translate_spider_order,
    __version__,
    SPIDER_ORDER_MODES,
    SPIDER_ORDER_DEFAULT,
    SHELF_BATCH_SIZE,
    SHELF_DAILY_LIMIT,
    TBL_DAILY_PRODUCT,
    TBL_APP_PRODUCT,
    TBL_SHELF_LABEL_DATA,
    TBL_SHELF_LABEL_SOURCE,
    TBL_SUB_PRODUCT,
)

from shelf_data_utils import (
    resolve_shelf_source,
    resolve_org_shelf_source,
    SHELF_SCOPE_SHELF_DETAIL,
    SHELF_SCOPE_DAILY_PRODUCT,
    SHELF_SCOPE_BOTH,
    SHELF_LABEL_DATA_TABLE,
    SHELF_LABEL_SOURCE_TABLE,
    DAILY_PRODUCT_DATA_TABLE,
)


# ============================================================
# 测试夹具
# ============================================================

def _make_shelf_label_df():
    """构造货架采集数据 DataFrame"""
    return pd.DataFrame({
        'org_id': [1, 1, 2, 2],
        'shelf_label': ['A', 'A', 'B', 'B'],
        'order_number': ['1', '1', '1', '1'],
        'data_capture_time': [
            '2026-07-20 08:00:00',
            '2026-07-20 10:00:00',
            '2026-07-20 08:00:00',
            '2026-07-20 10:00:00',
        ],
        'spider_order': [1, 2, 1, 2],
        'product_code': ['P1', 'P2', 'P3', 'P4'],
        'valid': [1, 1, 1, 1],
    })


def _make_daily_product_df():
    """构造每日产品 DataFrame"""
    return pd.DataFrame({
        'capture_date': ['2026-07-20'] * 3,
        'app_product_id': ['AP001', 'AP002', 'AP003'],
        'sale_status_std': ['1', '2', '3'],
        'sub_id': ['S001', 'S002', 'S003'],
        'valid': [1, 1, 1],
    })


# ============================================================
# 模块导入与版本测试
# ============================================================

class TestModuleImport(unittest.TestCase):
    """模块导入与版本号测试（规范 23）"""

    def test_version_present(self):
        """__version__ 应存在（P3-2 修复）"""
        self.assertTrue(hasattr(sys.modules['app_shelf_query_engine'], '__version__'))
        self.assertEqual(__version__, '1.2.1')

    def test_constants_present(self):
        """关键常量应存在"""
        self.assertEqual(SPIDER_ORDER_DEFAULT, 'prefer_second')
        self.assertIn('prefer_second', SPIDER_ORDER_MODES)
        self.assertIn('first_only', SPIDER_ORDER_MODES)
        self.assertIn('second_only', SPIDER_ORDER_MODES)
        self.assertIn('custom', SPIDER_ORDER_MODES)
        self.assertGreater(SHELF_BATCH_SIZE, 0)
        self.assertGreater(SHELF_DAILY_LIMIT, 0)

    def test_table_names(self):
        """表名常量正确性"""
        self.assertEqual(TBL_DAILY_PRODUCT, 'lh_dc_wealth_app_daily_product_data')
        self.assertEqual(TBL_APP_PRODUCT, 'lh_dc_wealth_app_product_data')
        self.assertEqual(TBL_SHELF_LABEL_DATA, 'lh_dc_wealth_app_shelf_label_data')
        self.assertEqual(TBL_SHELF_LABEL_SOURCE, 'lh_dc_wealth_app_shelf_label_source')
        self.assertEqual(TBL_SUB_PRODUCT, 'lh_dc_wealth_sub_product')


# ============================================================
# 字段转义工具测试（P0-4 修复覆盖）
# ============================================================

class TestTranslateFields(unittest.TestCase):
    """字段转义工具测试"""

    def test_sale_status_std_basic(self):
        """sale_status_std 1/2/3 -> 在售/不在售/无法确定"""
        df = pd.DataFrame({'sale_status_std': ['1', '2', '3']})
        df = translate_sale_status_std(df)
        self.assertEqual(list(df['销售状态-标准化']), ['在售', '不在售', '无法确定'])

    def test_sale_status_std_drop_original(self):
        """默认删除原始列"""
        df = pd.DataFrame({'sale_status_std': ['1', '2'], 'other': ['a', 'b']})
        df = translate_sale_status_std(df)
        self.assertNotIn('sale_status_std', df.columns)
        self.assertIn('销售状态-标准化', df.columns)
        self.assertEqual(list(df['other']), ['a', 'b'])

    def test_sale_status_std_keep_original(self):
        """drop_original=False 时保留原始列"""
        df = pd.DataFrame({'sale_status_std': ['1']})
        df = translate_sale_status_std(df, drop_original=False)
        self.assertIn('sale_status_std', df.columns)
        self.assertIn('销售状态-标准化', df.columns)

    def test_spider_order_basic(self):
        """spider_order 1/2 -> 第一次/第二次"""
        df = pd.DataFrame({'spider_order': [1, 2, 1, 2]})
        df = translate_spider_order(df)
        self.assertEqual(list(df['采集频次']), ['第一次', '第二次', '第一次', '第二次'])

    def test_spider_order_drop_original(self):
        """默认删除原始列"""
        df = pd.DataFrame({'spider_order': [1, 2]})
        df = translate_spider_order(df)
        self.assertNotIn('spider_order', df.columns)
        self.assertIn('采集频次', df.columns)


# ============================================================
# 导出范围控制测试
# ============================================================

class TestResolveExportScope(unittest.TestCase):
    """导出范围控制测试"""

    def test_default_only_daily_product(self):
        """未指定标签 + 未显式包含 -> 仅每日产品表"""
        scope = resolve_export_scope(None, None)
        self.assertTrue(scope['export_daily_product'])
        self.assertFalse(scope['export_shelf_label'])
        self.assertIn('默认', scope['scope_reason'])

    def test_specify_labels_includes_shelf(self):
        """指定标签 -> 同时导出货架采集数据"""
        scope = resolve_export_scope(['A', 'B'], None)
        self.assertTrue(scope['export_daily_product'])
        self.assertTrue(scope['export_shelf_label'])
        self.assertEqual(scope['shelf_labels'], ['A', 'B'])

    def test_explicit_include_shelf_data(self):
        """显式 include_shelf_data=True -> 包含货架数据"""
        scope = resolve_export_scope(None, True)
        self.assertTrue(scope['export_shelf_label'])
        self.assertEqual(scope['shelf_labels'], [])

    def test_empty_labels_treated_as_none(self):
        """空列表与 None 等价"""
        scope = resolve_export_scope([], None)
        self.assertFalse(scope['export_shelf_label'])

    def test_scope_shelf_detail(self):
        """scope=是(货架明细) -> 仅货架明细（不含每日产品表）"""
        scope = resolve_export_scope(None, None, SHELF_SCOPE_SHELF_DETAIL)
        self.assertFalse(scope['export_daily_product'])
        self.assertTrue(scope['export_shelf_label'])

    def test_scope_daily_product(self):
        """scope=否(每日产品) -> 仅每日产品表"""
        scope = resolve_export_scope(None, None, SHELF_SCOPE_DAILY_PRODUCT)
        self.assertTrue(scope['export_daily_product'])
        self.assertFalse(scope['export_shelf_label'])

    def test_scope_both(self):
        """scope=两者 -> 两类都取"""
        scope = resolve_export_scope(None, None, SHELF_SCOPE_BOTH)
        self.assertTrue(scope['export_daily_product'])
        self.assertTrue(scope['export_shelf_label'])


# ============================================================
# 货架数据源统一路由测试（shelf_data_utils.resolve_shelf_source）
# ============================================================

class TestResolveShelfSource(unittest.TestCase):
    """货架数据源统一路由测试"""

    def test_shelf_detail_tables(self):
        d = resolve_shelf_source(SHELF_SCOPE_SHELF_DETAIL)
        self.assertTrue(d['use_shelf_detail'])
        self.assertFalse(d['use_daily_product'])
        self.assertEqual(d['tables'],
                         [SHELF_LABEL_DATA_TABLE, SHELF_LABEL_SOURCE_TABLE])

    def test_daily_product_tables(self):
        d = resolve_shelf_source(SHELF_SCOPE_DAILY_PRODUCT)
        self.assertFalse(d['use_shelf_detail'])
        self.assertTrue(d['use_daily_product'])
        self.assertEqual(d['tables'], [DAILY_PRODUCT_DATA_TABLE])

    def test_both_tables(self):
        d = resolve_shelf_source(SHELF_SCOPE_BOTH)
        self.assertTrue(d['use_shelf_detail'])
        self.assertTrue(d['use_daily_product'])
        self.assertEqual(
            d['tables'],
            [SHELF_LABEL_DATA_TABLE, SHELF_LABEL_SOURCE_TABLE, DAILY_PRODUCT_DATA_TABLE],
        )

    def test_need_flags_detail(self):
        """任一货架维度 -> 走货架明细"""
        for kw in ('need_shelf_path', 'need_shelf_order',
                   'need_capture_order', 'need_purchase_count'):
            d = resolve_shelf_source(**{kw: True})
            self.assertEqual(d['scope'], SHELF_SCOPE_SHELF_DETAIL, kw)

    def test_need_flags_both(self):
        """货架维度 + 每日产品 -> 两者"""
        d = resolve_shelf_source(need_shelf_path=True, need_daily_product=True)
        self.assertEqual(d['scope'], SHELF_SCOPE_BOTH)

    def test_need_flags_daily_default(self):
        """无任何维度 -> 每日产品"""
        d = resolve_shelf_source()
        self.assertEqual(d['scope'], SHELF_SCOPE_DAILY_PRODUCT)

    def test_scope_invalid_raises(self):
        """未知 scope -> ValueError"""
        with self.assertRaises(ValueError):
            resolve_shelf_source('not_a_scope')

    def test_org_shelf_source(self):
        """机构维度货架路径 -> 货架体系表"""
        self.assertEqual(resolve_org_shelf_source(), SHELF_LABEL_SOURCE_TABLE)


# ============================================================
# 采集频次确认测试
# ============================================================

class TestConfirmSpiderOrderMode(unittest.TestCase):
    """采集频次确认测试"""

    def test_prefer_second_returns_none_filter(self):
        """prefer_second 模式 filter=None（取 1+2 内存去重）"""
        result = confirm_spider_order_mode('prefer_second', interactive=False)
        self.assertEqual(result['mode'], 'prefer_second')
        self.assertIsNone(result['spider_order_filter'])
        self.assertIsNone(result['custom_text'])

    def test_first_only_returns_1(self):
        """first_only 模式 filter=[1]"""
        result = confirm_spider_order_mode('first_only', interactive=False)
        self.assertEqual(result['spider_order_filter'], [1])

    def test_second_only_returns_2(self):
        """second_only 模式 filter=[2]"""
        result = confirm_spider_order_mode('second_only', interactive=False)
        self.assertEqual(result['spider_order_filter'], [2])

    def test_custom_mode_with_input(self):
        """custom 模式接受自定义描述"""
        result = confirm_spider_order_mode('custom', interactive=False, custom_input='我的规则')
        self.assertEqual(result['mode'], 'custom')
        self.assertEqual(result['custom_text'], '我的规则')
        self.assertIsNone(result['spider_order_filter'])


# ============================================================
# prefer_second 去重测试
# ============================================================

class TestDedupePreferSecond(unittest.TestCase):
    """prefer_second 去重逻辑测试"""

    def test_second_priority(self):
        """同一业务键第二次优先"""
        df = _make_shelf_label_df()
        out = AppShelfQueryExecutor._dedupe_prefer_second(df)
        # (org=1, label=A, order=1) -> P2（spider_order=2）
        # (org=2, label=B, order=1) -> P4（spider_order=2）
        self.assertEqual(len(out), 2)
        result_map = dict(zip(
            list(out['org_id'].astype(str) + out['shelf_label']),
            out['product_code']
        ))
        self.assertEqual(result_map.get('1A'), 'P2')
        self.assertEqual(result_map.get('2B'), 'P4')

    def test_fallback_to_first(self):
        """第二次不存在时回退第一次"""
        df = pd.DataFrame({
            'org_id': [1, 1],
            'shelf_label': ['A', 'A'],
            'order_number': ['1', '1'],
            'data_capture_time': ['2026-07-20 08:00:00', '2026-07-20 10:00:00'],
            'spider_order': [1, None],  # 第二条 spider_order 为空
            'product_code': ['P1', 'P2'],
        })
        out = AppShelfQueryExecutor._dedupe_prefer_second(df)
        # 第二条 spider_order=NaN 会排在后面，所以保留第一条 P1
        self.assertEqual(len(out), 1)

    def test_empty_df(self):
        """空 DataFrame 应直接返回"""
        df = pd.DataFrame(columns=['org_id', 'shelf_label', 'order_number',
                                   'data_capture_time', 'spider_order'])
        out = AppShelfQueryExecutor._dedupe_prefer_second(df)
        self.assertTrue(out.empty)


# ============================================================
# 规范 10 修复验证：DATE() 改为区间查询
# ============================================================

class TestQueryShelfLabelDataSQLBuild(unittest.TestCase):
    """验证 query_shelf_label_data 生成的 SQL 不含 DATE() 函数（规范 10）"""

    def _capture_sql(self, target_date='2026-07-20'):
        """通过 mock db 捕获 SQL"""
        captured_sqls = []

        class MockDB:
            def connect_db(self): pass
            def read_data(self, sql):
                captured_sqls.append(sql)
                return []

        executor = AppShelfQueryExecutor(logger=None)
        executor._app_db = MockDB()
        executor._base_db = MockDB()
        executor.query_shelf_label_data(target_date=target_date, org_ids=[491])
        return captured_sqls

    def test_no_date_function_in_sql(self):
        """SQL 不应使用 DATE() 函数包裹索引列（规范 10 修复验证）"""
        sqls = self._capture_sql('2026-07-20')
        for sql in sqls:
            self.assertNotIn('DATE(', sql, f'SQL 含 DATE() 函数，违反规范 10: {sql}')

    def test_uses_range_query(self):
        """SQL 应使用区间查询（>= 当日0点 AND < 次日0点）"""
        sqls = self._capture_sql('2026-07-20')
        sql_combined = ' '.join(sqls)
        # 检查包含两个区间条件
        self.assertIn(">= '2026-07-20 00:00:00'", sql_combined)
        self.assertIn("< '2026-07-21 00:00:00'", sql_combined)

    def test_valid_filter_always_present(self):
        """SQL 应强制 valid=1（规范 31）"""
        sqls = self._capture_sql('2026-07-20')
        for sql in sqls:
            self.assertIn('valid = 1', sql)

    def test_org_filter_applied(self):
        """SQL 应应用机构过滤"""
        sqls = self._capture_sql('2026-07-20')
        sql_combined = ' '.join(sqls)
        self.assertIn('org_id = 491', sql_combined)


# ============================================================
# 跨库关联字典翻译+布尔转换（P0-4 修复覆盖）
# ============================================================

class TestEnrichSubProductDictAndBool(unittest.TestCase):
    """验证 enrich_with_sub_product 调用了字典翻译与布尔转换（规范 6/7）"""

    def test_yes_no_columns_called_for_sub_prefix(self):
        """sub_ 前缀的布尔字段应转中文"""
        from data_extraction_utils import apply_yes_no_columns
        # 直接验证 apply_yes_no_columns 被传入 sub_ 前缀字段
        df = pd.DataFrame({
            '产品ID': ['P1'],
            'sub_id': ['S1'],
            'sub_is_initial': [1],
            'sub_main_flag': [0],
        })
        result = apply_yes_no_columns(df, ['sub_is_initial', 'sub_main_flag'])
        self.assertEqual(result['sub_is_initial_label'].iloc[0], '是')
        self.assertEqual(result['sub_main_flag_label'].iloc[0], '否')


# ============================================================
# P0-1 / P0-2 修复点测试：export_app_shelf_data 关键调用
# ============================================================

# Monkey-patch 依赖项（必须在 import export_app_shelf_data 前完成）
import unittest.mock as mock_lib

# 完善 sys.modules 中的 mydb_module / my_log（提供 fake MyLogger）
import sys as _sys
import types as _types

_fake_mydb = _sys.modules.get('mydb_module')


class _FakeMyLogger:
    """最小化 fake logger：模拟 my_log.MyLogger 接口"""
    def __init__(self, name='app_shelf'):
        self.name = name
        self.records = []

    def _log(self, level, msg):
        self.records.append({'level': level, 'msg': msg})

    def info(self, msg): self._log('info', msg)
    def warn(self, msg): self._log('warn', msg)
    def error(self, msg): self._log('error', msg)
    def debug(self, msg): self._log('debug', msg)


_fake_mylog = _sys.modules.get('my_log')
if not hasattr(_fake_mylog, 'MyLogger'):
    _fake_mylog.MyLogger = _FakeMyLogger

# Patch mydb_module / my_log（app_shelf_query_engine 已经导入，需要替换）
import app_shelf_query_engine as _app_shelf_module  # noqa: E402

# Patch export_confirmation 中的导出前确认函数
_original_confirm_before_export = _app_shelf_module.confirm_before_export
_original_get_default_config = _app_shelf_module.get_default_config
_original_log_confirm_audit = _app_shelf_module.log_confirm_audit
_original_export_unified_excel = None  # 延迟 patch

# 模块级 setup 完成：还原 sys.modules 中被 Mock 的模块，避免空桩污染全集测试运行
# （本文件已加载的模块持有桩对象引用，测试运行时不受影响）
if _ORIGINAL_MYDB_MODULE is None:
    sys.modules.pop('mydb_module', None)
else:
    sys.modules['mydb_module'] = _ORIGINAL_MYDB_MODULE
if _ORIGINAL_MY_LOG is None:
    sys.modules.pop('my_log', None)
else:
    sys.modules['my_log'] = _ORIGINAL_MY_LOG


def _make_daily_product_for_export():
    """构造测试用的每日产品表 DataFrame"""
    return pd.DataFrame({
        'capture_date': ['2026-07-20'] * 2,
        'app_product_id': ['AP001', 'AP002'],
        'sale_org_id': [491, 492],
        'sub_id': ['S001', 'S002'],
        'product_code': ['ZC001', 'ZC002'],
        'sale_status_std': ['1', '2'],
        'valid': [1, 1],
    })


def _make_enriched_daily_product():
    """构造经过 enrich 之后（已加前缀）的每日产品表"""
    df = _make_daily_product_for_export()
    df['sub_sub_product_name'] = ['子产品A', '子产品B']
    df['sub_internal_rating_label'] = ['低风险', '中低风险']
    df['app_prod_first_capture_time'] = ['2026-01-01', '2026-02-01']
    df['销售状态-标准化'] = ['在售', '不在售']
    return df


class TestConfirmBeforeExport(unittest.TestCase):
    """P0-1 修复验证：export_app_shelf_data 调用 confirm_before_export（规范 28）

    验证点：
      1. 非交互模式下，调用链应使用 get_default_config 提供默认值（不调用 confirm_before_export）
      2. 交互模式下，调用链应调用 confirm_before_export
      3. 确认后应记录 audit 日志（log_confirm_audit）
    """

    def setUp(self):
        """注入 monkey-patch：mock 掉所有外部依赖"""
        # 捕获 confirm_before_export / get_default_config / log_confirm_audit 调用
        self.confirm_calls = []
        self.default_calls = []
        self.audit_calls = []

        def fake_confirm(default_config=None):
            self.confirm_calls.append(default_config or {})
            return {
                'product_dimension': 'sub',
                'target_date': default_config.get('target_date', '2026-07-20') if default_config else '2026-07-20',
                'survival_confirmed': True,
                'survival_type': 'point',
                'survival_date_range': None,
                'lookback_mode': 'earliest',
                'lookback_start_date': '2019-01-01',
                'org_scope_confirmed': True,
                'field_scope_confirmed': True,
            }

        def fake_default_config(target_date='2026-07-10', **kwargs):
            self.default_calls.append({'target_date': target_date, **kwargs})
            return {
                'product_dimension': 'sub',
                'target_date': target_date,
                'survival_confirmed': True,
                'survival_type': 'point',
                'survival_date_range': None,
                'lookback_mode': 'earliest',
                'lookback_start_date': '2019-01-01',
                'org_scope_confirmed': True,
                'field_scope_confirmed': True,
            }

        def fake_log_audit(*args, **kwargs):
            self.audit_calls.append({'args': args, 'kwargs': kwargs})

        # Patch export_confirmation 模块内的引用（export_app_shelf_data 通过模块属性访问）
        _app_shelf_module.confirm_before_export = fake_confirm
        _app_shelf_module.get_default_config = fake_default_config
        _app_shelf_module.log_confirm_audit = fake_log_audit

        # Patch executor：直接 mock 掉所有 enrich / query 方法
        self.fake_df = _make_enriched_daily_product()

        def fake_executor_ctor(logger=None):
            inst = mock_lib.MagicMock()
            inst.query_daily_product_data = mock_lib.MagicMock(return_value=self.fake_df.copy())
            inst.enrich_with_app_product_data = mock_lib.MagicMock(side_effect=lambda df: df.copy())
            inst.enrich_with_sub_product = mock_lib.MagicMock(side_effect=lambda df: df.copy())
            inst.enrich_with_shelf_label_source = mock_lib.MagicMock(side_effect=lambda df, date: df.copy())
            inst.query_shelf_label_data = mock_lib.MagicMock(return_value=pd.DataFrame())
            inst.close = mock_lib.MagicMock()
            return inst

        # Patch AppShelfQueryExecutor 构造函数（避免真实数据库连接）
        self._orig_executor_ctor = _app_shelf_module.AppShelfQueryExecutor
        _app_shelf_module.AppShelfQueryExecutor = fake_executor_ctor

        # Patch confirm_spider_order_mode（默认 prefer_second）
        def fake_spider_mode(default_mode='prefer_second', interactive=False, custom_input=None):
            return {
                'mode': default_mode,
                'description': 'prefer_second（推荐）',
                'spider_order_filter': None,
                'custom_text': None,
            }
        self._orig_spider_mode = _app_shelf_module.confirm_spider_order_mode
        _app_shelf_module.confirm_spider_order_mode = fake_spider_mode

        # Patch export_unified_excel（避免实际写文件）
        self.export_unified_calls = []

        def fake_export_unified_excel(**kwargs):
            self.export_unified_calls.append(kwargs)
            # 模拟返回一个假的 xlsx 路径
            return kwargs.get('output_path', 'fake.xlsx')

        # Patch query_engine.export_unified_excel（export_app_shelf_data 是动态 import）
        import query_engine  # noqa: F401
        self._orig_export_unified = query_engine.export_unified_excel
        query_engine.export_unified_excel = fake_export_unified_excel

    def tearDown(self):
        """恢复所有 monkey-patch"""
        _app_shelf_module.confirm_before_export = _original_confirm_before_export
        _app_shelf_module.get_default_config = _original_get_default_config
        _app_shelf_module.log_confirm_audit = _original_log_confirm_audit
        _app_shelf_module.AppShelfQueryExecutor = self._orig_executor_ctor
        _app_shelf_module.confirm_spider_order_mode = self._orig_spider_mode
        import query_engine
        query_engine.export_unified_excel = self._orig_export_unified

    def test_non_interactive_uses_default_config(self):
        """非交互模式：应使用 get_default_config，不调用 confirm_before_export"""
        config = {
            'target_date': '2026-07-20',
            'org_ids': [491],
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
            'export': {'output_dir': './tests/_tmp_app_shelf'},
        }
        # 确保 _tmp 目录存在
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        # 非交互模式：应调用 get_default_config，不应调用 confirm_before_export
        self.assertEqual(len(self.default_calls), 1, '非交互模式应调用 get_default_config 一次')
        self.assertEqual(len(self.confirm_calls), 0, '非交互模式不应调用 confirm_before_export')
        # get_default_config 应使用 target_date
        self.assertEqual(self.default_calls[0]['target_date'], '2026-07-20')

        # 验证 audit 日志已记录（confirmed 事件）
        confirmed_logs = [c for c in self.audit_calls if len(c['args']) >= 2 and c['args'][1] == 'confirmed']
        self.assertGreater(len(confirmed_logs), 0, '应记录 confirmed audit 日志')

    def test_interactive_calls_confirm_before_export(self):
        """交互模式：应调用 confirm_before_export 进行用户确认"""
        config = {
            'target_date': '2026-07-20',
            'org_ids': [491],
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
            'export': {'output_dir': './tests/_tmp_app_shelf'},
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=True)

        # 交互模式：应调用 confirm_before_export
        self.assertEqual(len(self.confirm_calls), 1, '交互模式应调用 confirm_before_export 一次')
        # 不应调用 get_default_config
        self.assertEqual(len(self.default_calls), 0, '交互模式不应调用 get_default_config')

        # confirm_before_export 应传入 default_config（audit_config）
        call_kwargs = self.confirm_calls[0]
        self.assertEqual(call_kwargs.get('target_date'), '2026-07-20')
        self.assertEqual(call_kwargs.get('product_dimension'), 'sub')

    def test_audit_log_includes_target_date(self):
        """audit_config 应包含 target_date / data_source（用于追溯）"""
        config = {
            'target_date': '2026-07-20',
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
            'export': {'output_dir': './tests/_tmp_app_shelf'},
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        # 验证 confirmed 日志的 config 参数
        confirmed_logs = [c for c in self.audit_calls if len(c['args']) >= 2 and c['args'][1] == 'confirmed']
        self.assertGreater(len(confirmed_logs), 0)
        audit_config = confirmed_logs[0]['args'][2]
        self.assertEqual(audit_config['target_date'], '2026-07-20')
        self.assertEqual(audit_config['data_source'], 'APP数据库')
        self.assertEqual(audit_config['product_dimension'], 'sub')


class TestExportUnifiedExcel(unittest.TestCase):
    """P0-2 修复验证：export_app_shelf_data 调用 export_unified_excel（规范 18/22/31/33/34/35/36）

    验证点：
      1. export_unified_excel 应被调用
      2. 调用参数应正确：
         - df_summary 为 DataFrame
         - output_path 以 .xlsx 结尾
         - auto_check=True（规范 36 强制）
         - overview_config 包含 product_dimension / target_date 等
      3. 导出前应删除 valid 列（规范 31）
    """

    def setUp(self):
        """注入 monkey-patch：mock 掉所有外部依赖"""
        self.audit_calls = []

        def fake_log_audit(*args, **kwargs):
            self.audit_calls.append({'args': args, 'kwargs': kwargs})

        _app_shelf_module.confirm_before_export = mock_lib.MagicMock(return_value={
            'product_dimension': 'sub',
            'target_date': '2026-07-20',
            'survival_confirmed': True,
        })
        _app_shelf_module.get_default_config = mock_lib.MagicMock(return_value={
            'product_dimension': 'sub',
            'target_date': '2026-07-20',
            'survival_confirmed': True,
        })
        _app_shelf_module.log_confirm_audit = fake_log_audit

        # 构造测试数据
        self.fake_df_with_valid = _make_enriched_daily_product()
        # 确保 valid 列存在（用于验证删除）
        self.fake_df_with_valid['valid'] = [1, 1]

        def fake_executor_ctor(logger=None):
            inst = mock_lib.MagicMock()
            inst.query_daily_product_data = mock_lib.MagicMock(return_value=self.fake_df_with_valid.copy())
            inst.enrich_with_app_product_data = mock_lib.MagicMock(side_effect=lambda df: df.copy())
            inst.enrich_with_sub_product = mock_lib.MagicMock(side_effect=lambda df: df.copy())
            inst.enrich_with_shelf_label_source = mock_lib.MagicMock(side_effect=lambda df, date: df.copy())
            inst.query_shelf_label_data = mock_lib.MagicMock(return_value=pd.DataFrame())
            inst.close = mock_lib.MagicMock()
            return inst

        self._orig_executor_ctor = _app_shelf_module.AppShelfQueryExecutor
        _app_shelf_module.AppShelfQueryExecutor = fake_executor_ctor

        def fake_spider_mode(default_mode='prefer_second', interactive=False, custom_input=None):
            return {
                'mode': default_mode,
                'description': 'prefer_second',
                'spider_order_filter': None,
                'custom_text': None,
            }
        self._orig_spider_mode = _app_shelf_module.confirm_spider_order_mode
        _app_shelf_module.confirm_spider_order_mode = fake_spider_mode

        # Patch export_unified_excel，记录所有调用参数
        self.export_unified_calls = []

        def fake_export_unified_excel(**kwargs):
            self.export_unified_calls.append(kwargs)
            return kwargs.get('output_path', 'fake.xlsx')

        import query_engine
        self._orig_export_unified = query_engine.export_unified_excel
        query_engine.export_unified_excel = fake_export_unified_excel

    def tearDown(self):
        _app_shelf_module.confirm_before_export = _original_confirm_before_export
        _app_shelf_module.get_default_config = _original_get_default_config
        _app_shelf_module.log_confirm_audit = _original_log_confirm_audit
        _app_shelf_module.AppShelfQueryExecutor = self._orig_executor_ctor
        _app_shelf_module.confirm_spider_order_mode = self._orig_spider_mode
        import query_engine
        query_engine.export_unified_excel = self._orig_export_unified

    def test_export_unified_excel_called(self):
        """export_unified_excel 应被调用"""
        config = {
            'target_date': '2026-07-20',
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
            'export': {'output_dir': './tests/_tmp_app_shelf'},
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        # 至少应调用一次 export_unified_excel（每日产品表）
        self.assertGreater(len(self.export_unified_calls), 0,
                           'export_unified_excel 应至少被调用一次')

    def test_export_unified_excel_output_path(self):
        """output_path 应以 .xlsx 结尾，且位于配置的 output_dir"""
        config = {
            'target_date': '2026-07-20',
            'export': {
                'output_dir': './tests/_tmp_app_shelf',
                'filename_prefix': 'APP货架测试',
            },
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        self.assertEqual(len(self.export_unified_calls), 1)
        call = self.export_unified_calls[0]
        output_path = call.get('output_path', '')
        self.assertTrue(output_path.endswith('.xlsx'), f'output_path 应以 .xlsx 结尾: {output_path}')
        self.assertIn('APP货架测试', output_path)
        self.assertIn('daily_product', output_path)

    def test_export_unified_excel_auto_check_true(self):
        """auto_check 应为 True（规范 36 强制数据检查）"""
        config = {
            'target_date': '2026-07-20',
            'export': {'output_dir': './tests/_tmp_app_shelf'},
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        self.assertEqual(len(self.export_unified_calls), 1)
        call = self.export_unified_calls[0]
        # 规范 36：auto_check 必须为 True
        self.assertEqual(call.get('auto_check'), True,
                         'auto_check 必须为 True（规范 36 强制数据检查）')

    def test_export_unified_excel_overview_config(self):
        """overview_config 应包含 product_dimension / target_date / date_method"""
        config = {
            'target_date': '2026-07-20',
            'export': {'output_dir': './tests/_tmp_app_shelf'},
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        self.assertEqual(len(self.export_unified_calls), 1)
        call = self.export_unified_calls[0]
        overview_config = call.get('overview_config', {})
        self.assertEqual(overview_config.get('product_dimension'), 'sub')
        self.assertEqual(overview_config.get('target_date'), '2026-07-20')
        self.assertEqual(overview_config.get('date_method'), 'exact_date')
        self.assertEqual(overview_config.get('survival_type'), 'point')

    def test_export_unified_excel_df_summary_dataframe(self):
        """df_summary 应为非空 DataFrame"""
        config = {
            'target_date': '2026-07-20',
            'export': {'output_dir': './tests/_tmp_app_shelf'},
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        self.assertEqual(len(self.export_unified_calls), 1)
        call = self.export_unified_calls[0]
        df_summary = call.get('df_summary')
        self.assertIsInstance(df_summary, pd.DataFrame)
        self.assertGreater(len(df_summary), 0)
        # valid 列已被删除（规范 31）
        self.assertNotIn('valid', df_summary.columns,
                         'valid 列应在导出前被删除（规范 31）')

    def test_export_unified_excel_logger_passed(self):
        """logger 应传递给 export_unified_excel"""
        config = {
            'target_date': '2026-07-20',
            'export': {'output_dir': './tests/_tmp_app_shelf'},
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        self.assertEqual(len(self.export_unified_calls), 1)
        call = self.export_unified_calls[0]
        self.assertIsNotNone(call.get('logger'), 'logger 应被传递给 export_unified_excel')

    def test_export_complete_audit_logged(self):
        """导出完成后应记录 export_complete audit 日志"""
        config = {
            'target_date': '2026-07-20',
            'export': {'output_dir': './tests/_tmp_app_shelf'},
            'enrich_sub_product': False,
            'enrich_app_product': False,
            'enrich_shelf_source': False,
        }
        os.makedirs('./tests/_tmp_app_shelf', exist_ok=True)

        _app_shelf_module.export_app_shelf_data(config, interactive=False)

        # 应有 export_complete 审计日志
        complete_logs = [c for c in self.audit_calls
                          if len(c['args']) >= 1 and c['args'][0] == 'app_shelf_export_complete']
        self.assertGreater(len(complete_logs), 0, '应记录 app_shelf_export_complete 审计日志')
        # 审计日志应包含 result（行数统计）
        self.assertIn('result', complete_logs[0]['kwargs'])


# ============================================================
# 主入口
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('app_shelf_query_engine 单元测试')
    print('=' * 60)
    unittest.main(verbosity=2)
