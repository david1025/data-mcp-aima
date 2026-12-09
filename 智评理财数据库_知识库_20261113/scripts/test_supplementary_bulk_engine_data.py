# -*- coding: utf-8 -*-
"""
test_supplementary_bulk_engine_data - 引擎批量取数加速层单元测试

版本: v1.0.0
创建日期: 2026-09-15

覆盖范围：
  1. 投资性质 -> 所需年化表（规范 27：现金管理类复利 / 其他单利）
  2. 引擎 SQL 改写（单值谓词 -> IN 列表 + 追加 id 列 + LIMIT 1 语义处理），
     直接以 scripts/index_calculate/Wealth_Sql.py 的真实模板为输入
  3. SQL 归一化与缓存键（形状 + id）
  4. 批量结果按 id 拆分（列顺序、空行剔除、按 id 取首条）
  5. 日期解析复刻（与引擎 Get_DataBase_Data 同口径）
  6. 运行期包装命中/回落（离线：以假函数替换引擎取数函数）
  7. 最新记录取值（calculate_date <= 统计日）
  8. 连库实测（环境变量守卫，缺环境/连不上库自动跳过）：
     - L1 预筛可用性
     - 内存层与纯引擎逐值对账（最大绝对误差）与耗时对比

运行方式：
    python -m pytest scripts/test_supplementary_bulk_engine_data.py -q

连库用例依赖的环境变量：
    LH_DC_WEALTH_INVESTMENT_ACCOUNT / LH_DC_WEALTH_INVESTMENT_PASSWORD
    DB_CONNECT_MODE（本机无 .pc_name 时请设 OPENVPN）
    LH_BULK_ENGINE_PER_GROUP（每组抽样产品数，默认 2；验收实测取 30）
"""

import importlib.util
import os
import sys
import unittest

import numpy as np
import pandas as pd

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
import kb_path  # noqa: F401,E402

_LOCAL_MODULE_FILES = {
    'bulk_engine_data': ('scripts', 'supplementary_calc', 'bulk_engine_data.py'),
}


def _load_local_module(module_name: str):
    """按文件路径加载本地模块（避免依赖 import 顺序）"""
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


bulk = _load_local_module('bulk_engine_data')

# 连库实测参数
TARGET_DATE = '2026-09-14'
_CASH_MGMT_TYPE = 5


def _engine_available() -> bool:
    """引擎模块是否可加载（不连库）"""
    try:
        bulk._load_engine()
        return True
    except Exception:
        return False


def _live_ready() -> tuple:
    """连库可用性守卫：返回 (是否可用, 跳过原因)"""
    if not (os.getenv('LH_DC_WEALTH_INVESTMENT_ACCOUNT')
            and os.getenv('LH_DC_WEALTH_INVESTMENT_PASSWORD')):
        return False, '未设置 LH_DC_WEALTH_INVESTMENT_ACCOUNT/PASSWORD 环境变量'
    if not _engine_available():
        return False, 'index_calculate 引擎模块不可用'
    try:
        bulk.configure_engine_connection()
        db = bulk._load_engine()['mydb'].CMyDb(dbname=bulk._ENGINE_DB_NAME)
        if not db.connect_db():
            return False, '数据库连接失败'
        db.read_data('SELECT 1')
        return True, ''
    except Exception as error:
        return False, f'数据库不可用: {error}'
    finally:
        bulk._restore_param_data()


_LIVE_OK, _LIVE_SKIP_REASON = _live_ready() if _engine_available() else (False, '引擎不可用')
_ENGINE_OK = _engine_available()


# ============================================================
# 1. 投资性质 -> 所需年化表
# ============================================================
class TestNeededAnnualizedTable(unittest.TestCase):

    def test_cash_mgmt_is_compound(self):
        from bulk_engine_data import needed_annualized_table
        self.assertEqual(needed_annualized_table(5), 'annualized_compound_return_table')
        self.assertEqual(needed_annualized_table('5'), 'annualized_compound_return_table')
        self.assertEqual(needed_annualized_table('现金管理类'),
                         'annualized_compound_return_table')
        self.assertEqual(needed_annualized_table(5.0), 'annualized_compound_return_table')

    def test_others_are_simple(self):
        from bulk_engine_data import needed_annualized_table
        for value in (1, 2, 3, 4, 6, '1', '固定收益类', '权益类', None, ''):
            self.assertEqual(needed_annualized_table(value),
                             'annualized_simple_return_table', msg=f'value={value!r}')


# ============================================================
# 2. 引擎 SQL 改写（以真实 Wealth_Sql 模板为输入）
# ============================================================
@unittest.skipUnless(_ENGINE_OK, 'index_calculate 引擎模块不可用')
class TestSqlRewrite(unittest.TestCase):

    def setUp(self):
        module = bulk._load_engine()
        self.Wealth_Sql = module['sql']
        self.ids = ['id_aaa', 'id_bbb']

    def test_all_groups_rewrite(self):
        from bulk_engine_data import _GROUP_SPECS, _normalize_sql, _rewrite_sql, _sql_shape
        for spec in _GROUP_SPECS:
            builder = getattr(self.Wealth_Sql, spec['builder'])
            base_sql = builder(bulk._TEMPLATE_SAMPLE_ID)
            batch_sql = _rewrite_sql(base_sql, self.ids, spec['id_column'], spec['take_first'])
            with self.subTest(group=spec['name']):
                self.assertIn("IN ('id_aaa', 'id_bbb')", batch_sql)
                self.assertIn(' AS id,', batch_sql)
                self.assertNotIn('LIMIT 1', batch_sql.upper())
                if spec['take_first']:
                    self.assertRegex(batch_sql, r'ORDER BY \S+product_id,\s')
                # 形状与 id 无关（缓存键只认 SQL 原文形状）
                self.assertEqual(_sql_shape(builder('x')), _sql_shape(builder('y')))
                self.assertIn("'<ID>'", _sql_shape(builder('x')))
                self.assertEqual(_normalize_sql(batch_sql), batch_sql)

    def test_net_value_columns_kept(self):
        from bulk_engine_data import _rewrite_sql
        base_sql = self.Wealth_Sql.net_value(bulk._TEMPLATE_SAMPLE_ID)
        batch_sql = _rewrite_sql(base_sql, ['p1'], 'product_id', False)
        self.assertIn('p.product_id AS id,', batch_sql)
        for column in ('net_worth_date', 'net_worth', 'accumulated_net',
                       'dividend_amount', 'revenue_per_10k_share', 'yield_7d'):
            self.assertIn(f"AS '{column}'", batch_sql)

    def test_product_start_date_uses_product_code(self):
        from bulk_engine_data import _rewrite_sql
        base_sql = self.Wealth_Sql.product_start_date_sql(bulk._TEMPLATE_SAMPLE_ID)
        batch_sql = _rewrite_sql(base_sql, ['C1080325000617'], 'product_code', False)
        self.assertIn("product_code IN ('C1080325000617')", batch_sql)
        self.assertIn('SELECT product_code AS id,', batch_sql)

    def test_line_comment_stripped_from_batch_sql(self):
        """product_code_sql 带 `--` 行注释：折叠换行后必须去掉注释，否则整条语句被注释掉"""
        from bulk_engine_data import _rewrite_sql, _sql_shape
        base_sql = self.Wealth_Sql.product_code_sql(bulk._TEMPLATE_SAMPLE_ID)
        self.assertIn('--', base_sql)
        batch_sql = _rewrite_sql(base_sql, ['a', 'b'], 'product_id', False)
        self.assertNotIn('--', batch_sql)
        self.assertTrue(batch_sql.startswith('SELECT'))
        self.assertIn("product_id AS id, product_code", batch_sql)
        self.assertIn("product_id IN ('a', 'b')", batch_sql)
        # 引擎侧带注释/换行的原文与批量改写后形状一致（缓存键可命中）
        self.assertNotIn('--', _sql_shape(base_sql))

    def test_rewrite_rejects_sql_without_predicate(self):
        from bulk_engine_data import _rewrite_sql
        with self.assertRaises(ValueError):
            _rewrite_sql('SELECT 1 FROM app_lc_product', ['p1'], 'product_id', False)


# ============================================================
# 3. SQL 归一化 / 缓存键
# ============================================================
class TestSqlShape(unittest.TestCase):

    def test_shape_ignores_id_and_whitespace(self):
        from bulk_engine_data import _normalize_sql, _sql_shape
        sql_a = "SELECT product_code\n FROM `app_lc_product` WHERE product_id = 'aaa'"
        sql_b = "SELECT   product_code FROM `app_lc_product`   WHERE product_id = 'bbb' ;"
        self.assertEqual(_sql_shape(sql_a), _sql_shape(sql_b))
        self.assertIn("'<ID>'", _sql_shape(sql_a))
        self.assertFalse(_normalize_sql(sql_b).endswith(';'))

    def test_shape_without_predicate_is_normalized_sql(self):
        from bulk_engine_data import _normalize_sql, _sql_shape
        sql = 'SELECT 1   FROM t'
        self.assertEqual(_sql_shape(sql), _normalize_sql(sql))

    def test_strip_sql_comments(self):
        from bulk_engine_data import _normalize_sql, _strip_sql_comments
        self.assertEqual(_strip_sql_comments('-- 注释\nSELECT 1 -- 尾注\n').strip(), 'SELECT 1')
        self.assertEqual(_normalize_sql('-- 注释\nSELECT 1 FROM t;'), 'SELECT 1 FROM t')
        self.assertEqual(_strip_sql_comments('SELECT 1 FROM t'), 'SELECT 1 FROM t')


# ============================================================
# 4. 按 id 拆分
# ============================================================
class TestSplitById(unittest.TestCase):

    def test_split_removes_id_and_keeps_order(self):
        from bulk_engine_data import _split_by_id
        data = pd.DataFrame([
            {'id': 'p1', 'net_worth_date': '2026-01-01', 'net_worth': 1.0},
            {'id': 'p2', 'net_worth_date': '2026-01-02', 'net_worth': 2.0},
            {'id': 'p1', 'net_worth_date': '2026-01-03', 'net_worth': 3.0},
        ])
        result = _split_by_id(data, take_first=False)
        self.assertEqual(set(result), {'p1', 'p2'})
        self.assertEqual(list(result['p1'].columns), ['net_worth_date', 'net_worth'])
        self.assertEqual(result['p1']['net_worth'].tolist(), [1.0, 3.0])
        self.assertEqual(list(result['p1'].index), [0, 1])

    def test_split_take_first_and_drop_empty(self):
        from bulk_engine_data import _split_by_id
        data = pd.DataFrame([
            {'id': 'p1', 'v': 1.0},
            {'id': 'p1', 'v': 2.0},
            {'id': 'p2', 'v': np.nan},
        ])
        result = _split_by_id(data, take_first=True)
        self.assertEqual(result['p1']['v'].tolist(), [1.0])
        self.assertNotIn('p2', result)
        self.assertEqual(_split_by_id(pd.DataFrame(), False), {})


# ============================================================
# 5. 日期解析复刻
# ============================================================
class TestApplyParseDates(unittest.TestCase):

    def test_parse_dates_false(self):
        from bulk_engine_data import _apply_parse_dates
        data = pd.DataFrame({'d': ['2026-01-01', None], 'v': [1, 2]})
        result = _apply_parse_dates(data, {'d': False}, '净值')
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(result['d']))
        self.assertTrue(pd.isna(result['d'].iloc[1]))

    def test_parse_dates_true_fills_2099(self):
        from bulk_engine_data import _apply_parse_dates
        data = pd.DataFrame({'d': ['2026-01-01', None]})
        result = _apply_parse_dates(data, {'d': True}, '到期日')
        self.assertEqual(pd.Timestamp(result['d'].iloc[1]), pd.Timestamp('2099-12-31'))

    def test_missing_column_raises(self):
        from bulk_engine_data import _apply_parse_dates
        data = pd.DataFrame({'v': [1]})
        with self.assertRaises(ValueError):
            _apply_parse_dates(data, {'d': False}, '净值')

    def test_none_parse_dates_returns_copy(self):
        from bulk_engine_data import _apply_parse_dates
        data = pd.DataFrame({'v': [1]})
        result = _apply_parse_dates(data, None, '净值')
        self.assertIs(result, data)


# ============================================================
# 6. 运行期包装命中 / 回落（离线，用假函数替换引擎取数函数）
# ============================================================
@unittest.skipUnless(_ENGINE_OK, 'index_calculate 引擎模块不可用')
class TestWrapperOffline(unittest.TestCase):

    def test_hit_and_fallback_and_uninstall(self):
        from bulk_engine_data import BulkEngineDataProvider, _sql_shape
        engine = bulk._load_engine()
        mydb = engine['mydb']
        original = mydb.Get_DataBase_Data
        calls = []

        def fake_get_data(database=None, sql=None, name=None, parse_dates=None,
                          use_log=None, blank=0):
            calls.append(sql)
            return pd.DataFrame([{'fallback': 1}])

        provider = BulkEngineDataProvider()
        cached = pd.DataFrame([{'net_worth_date': '2026-01-01', 'net_worth': 1.5}])
        net_value_sql = engine['sql'].net_value('p1')
        provider._by_id = {'net_value': {'p1': cached}}
        provider._requested = {'net_value': {'p1'}}
        provider._shape_to_group = {_sql_shape(net_value_sql): 'net_value'}
        try:
            mydb.Get_DataBase_Data = fake_get_data
            provider.install()
            self.assertIsNot(mydb.Get_DataBase_Data, fake_get_data)
            hit = mydb.Get_DataBase_Data(database=None, sql=net_value_sql,
                                         parse_dates={'net_worth_date': False})
            self.assertEqual(len(hit), 1)
            self.assertEqual(str(hit['net_worth_date'].iloc[0])[:10], '2026-01-01')
            self.assertEqual(calls, [])
            # 未参与 fetch 的产品：回落原始函数（宁可慢不可错）
            miss = mydb.Get_DataBase_Data(database=None, sql=engine['sql'].net_value('p2'))
            self.assertIn('fallback', miss.columns)
            self.assertEqual(len(calls), 1)
            # 完全未登记的 SQL：回落原始函数
            mydb.Get_DataBase_Data(database=None, sql='SELECT 1 FROM t')
            self.assertEqual(len(calls), 2)
            stats = provider.stats()
            self.assertEqual(stats['cache_hit'], 1)
            self.assertEqual(stats['cache_miss'], 2)
            self.assertEqual(stats['engine_sql_fallback'], 2)
            self.assertEqual(len(stats['unmatched_sqls']), 2)
        finally:
            provider.uninstall()
            self.assertIs(mydb.Get_DataBase_Data, fake_get_data)
            mydb.Get_DataBase_Data = original
        self.assertIs(mydb.Get_DataBase_Data, original)

    def test_install_uninstall_idempotent(self):
        from bulk_engine_data import BulkEngineDataProvider
        mydb = bulk._load_engine()['mydb']
        original = mydb.Get_DataBase_Data
        provider = BulkEngineDataProvider()
        try:
            provider.install()
            provider.install()
            provider.uninstall()
            provider.uninstall()
        finally:
            mydb.Get_DataBase_Data = original
        self.assertIs(mydb.Get_DataBase_Data, original)


# ============================================================
# 7. 最新记录取值
# ============================================================
class TestLatestRow(unittest.TestCase):

    def _frame(self):
        return pd.DataFrame({
            'calculate_date': ['2026-09-10', '2026-09-14', '2026-09-20'],
            'seven_day_annualized_simple_return': [1.0, 2.0, 3.0],
            'month_annualized_simple_return': [10.0, 20.0, 30.0],
        })

    def test_picks_latest_not_after_target(self):
        from bulk_engine_data import _latest_row
        row = _latest_row(self._frame(), '2026-09-14', 'annualized_simple_return')
        self.assertEqual(str(row['calc_date']), '2026-09-14')
        self.assertEqual(row['seven_day'], 2.0)
        self.assertEqual(row['month'], 20.0)

    def test_none_when_all_future(self):
        from bulk_engine_data import _latest_row
        self.assertIsNone(_latest_row(self._frame(), '2026-01-01',
                                      'annualized_simple_return'))

    def test_none_inputs(self):
        from bulk_engine_data import _latest_row
        self.assertIsNone(_latest_row(None, '2026-09-14', 'annualized_simple_return'))
        self.assertIsNone(_latest_row(pd.DataFrame(), '2026-09-14',
                                      'annualized_simple_return'))


# ============================================================
# 8. missing / stats 观测口径
# ============================================================
class TestMissingAndStats(unittest.TestCase):

    def test_missing_reports_ids_without_rows(self):
        from bulk_engine_data import BulkEngineDataProvider
        provider = BulkEngineDataProvider()
        provider._by_id = {'net_value': {'p1': pd.DataFrame([{'v': 1}])},
                           'benchmark_daily_growth': {}}
        provider._requested = {'net_value': {'p1', 'p2'},
                               'benchmark_daily_growth': {'p1'}}
        self.assertEqual(provider.missing(),
                         {'net_value': ['p2'], 'benchmark_daily_growth': ['p1']})

    def test_stats_for_empty_provider(self):
        from bulk_engine_data import BulkEngineDataProvider
        stats = BulkEngineDataProvider().stats()
        self.assertEqual(stats['products'], 0)
        self.assertEqual(stats['cache_hit'], 0)
        self.assertEqual(stats['engine_sql_fallback'], 0)
        self.assertEqual(stats['version'], bulk.__version__)


# ============================================================
# 9. 连库实测（环境变量守卫）
# ============================================================
def _select_candidates(db, investment_type, target_date, limit):
    """从基础库取存续子产品候选（口径与 cash_mgmt_utils 存续过滤一致）"""
    condition = (f'c.investment_type = {int(investment_type)}'
                 if investment_type is not None else 'c.investment_type <> 5')
    sql = f"""
        SELECT DISTINCT s.sub_id
        FROM lh_dc_wealth_sub_product s
        INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id
        INNER JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id
        WHERE s.valid = 1 AND p.valid = 1 AND c.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
          AND s.actual_start_date <= '{target_date}'
          AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')
          AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement <> 5)
          AND {condition}
        ORDER BY s.sub_id
        LIMIT {int(limit)}
    """
    rows = db.read_data(sql)
    return [str(row['sub_id']) for row in rows] if rows else []


def _take_with_net_value(candidates, need):
    """用 L1 预筛保留有净值的候选，按候选顺序取前 need 个"""
    from bulk_engine_data import prefilter_ids_with_net_value
    found = prefilter_ids_with_net_value(db=None, sub_ids=candidates)
    picked = [pid for pid in candidates if pid in found]
    return picked[:need]


def _live_products(per_group):
    """取连库实测产品：per_group 个现金管理类 + per_group 个其他（均为存续且有净值）"""
    provider_db = bulk._load_engine()['mydb'].CMyDb(dbname='lh_dc_wealth_investment')
    provider_db.connect_db()
    try:
        cash_candidates = _select_candidates(provider_db, _CASH_MGMT_TYPE, TARGET_DATE,
                                            per_group * 4)
        other_candidates = _select_candidates(provider_db, None, TARGET_DATE, per_group * 4)
    finally:
        try:
            del provider_db
        except Exception:
            pass
    cash = _take_with_net_value(cash_candidates, per_group)
    other = _take_with_net_value(other_candidates, per_group)
    investment_types = {pid: _CASH_MGMT_TYPE for pid in cash}
    investment_types.update({pid: 1 for pid in other})
    return cash + other, investment_types


@unittest.skipUnless(_LIVE_OK, f'连库用例跳过：{_LIVE_SKIP_REASON}')
class TestLiveEngine(unittest.TestCase):

    def test_live_prefilter_returns_subset(self):
        from bulk_engine_data import prefilter_ids_with_net_value
        provider_db = bulk._load_engine()['mydb'].CMyDb(dbname='lh_dc_wealth_investment')
        provider_db.connect_db()
        try:
            candidates = _select_candidates(provider_db, _CASH_MGMT_TYPE, TARGET_DATE, 20)
        finally:
            try:
                del provider_db
            except Exception:
                pass
        budget = set(['00000000000000000000000000000000'] + candidates)
        found = prefilter_ids_with_net_value(db=None, sub_ids=sorted(budget))
        self.assertTrue(found.issubset(budget))
        self.assertNotIn('00000000000000000000000000000000', found)
        self.assertGreater(len(found), 0)

    def test_live_bulk_matches_engine(self):
        from bulk_engine_data import run_annualized_bulk, verify_against_engine
        per_group = int(os.getenv('LH_BULK_ENGINE_PER_GROUP', '2'))
        ids, investment_types = _live_products(per_group)
        self.assertEqual(len(ids), per_group * 2,
                         msg=f'抽样不足：现金+其他共取到 {len(ids)} 个（期望 {per_group * 2}）')

        report = verify_against_engine(ids, TARGET_DATE)
        stats = report['provider_stats']
        print('\n' + '=' * 68)
        print(f'[连库实测] 统计日={TARGET_DATE} 产品数={report["n_products"]} '
              f'(每组 {per_group} 个：现金管理类 + 其他)')
        print(f'  批量取数 SQL={stats["fetch_sql"]} 条 / 取回 {stats["fetch_rows"]} 行 '
              f'/ 耗时 {report["elapsed_fetch_sec"]}s')
        for detail in stats['fetch_detail']:
            print(f'    - {detail["group"]:<24} ids={detail["ids"]:<5} rows={detail["rows"]:<8} '
                  f'products={detail["products_with_rows"]:<5} {detail["seconds"]}s')
        print(f'  内存层命中={stats["cache_hit"]}（其中空结果 {stats["cache_hit_empty"]}）'
              f' / 未命中回落={stats["engine_sql_fallback"]} / 未登记 SQL={len(stats["unmatched_sqls"])}')
        print(f'  对账：比较 {report["n_compared"]} 条，值不一致 {report["n_value_mismatch"]} 条，'
              f'日期不一致 {report["n_calc_date_mismatch"]} 条')
        print(f'  最大绝对误差：7日={report["max_abs_diff_seven_day"]} '
              f'1月={report["max_abs_diff_month"]} (容差 {report["tolerance"]})')
        print(f'  耗时：批量内存层 取数 {report["elapsed_fetch_sec"]}s + 现算 '
              f'{report["elapsed_batch_sec"]}s = {report["elapsed_batch_total_sec"]}s；'
              f'纯引擎 {report["elapsed_engine_sec"]}s；加速比 {report["speedup"]}x')
        print(f'  错误：批量 {report["n_batch_error"]} / 纯引擎 {report["n_engine_error"]}')
        if report['batch_error_samples']:
            print(f'  批量错误样本：{report["batch_error_samples"]}')
        if report['mismatch_samples']:
            print(f'  不一致样本：{report["mismatch_samples"]}')
        print('=' * 68)

        self.assertEqual(report['n_compared'], report['n_products'],
                         msg='应逐产品各比较一条记录')
        self.assertEqual(report['n_only_in_batch'], 0)
        self.assertEqual(report['n_only_in_engine'], 0)
        self.assertEqual(report['n_value_mismatch'], 0,
                         msg=f'内存层与纯引擎结果应完全一致，实际不一致样本：'
                             f'{report["mismatch_samples"]}')
        self.assertEqual(report['n_calc_date_mismatch'], 0)
        self.assertLessEqual(report['max_abs_diff_seven_day'], report['tolerance'])
        self.assertLessEqual(report['max_abs_diff_month'], report['tolerance'])
        # 两条路径的失败点必须完全一致（引擎自身的数据/依赖版本问题会在两条路径同时出现，
        # 若不一致则说明内存层改坏了取数口径）
        self.assertEqual(report['batch_error_signature'], report['engine_error_signature'],
                         msg='内存层与纯引擎的报错产品必须逐条一致')
        self.assertEqual(report['n_batch_error'], report['n_engine_error'],
                         msg=f'报错条数应一致：批量 {report["n_batch_error"]} / '
                             f'纯引擎 {report["n_engine_error"]}')
        # 内存层应全程命中（未命中回落 0 条），否则说明分组口径与引擎不一致
        self.assertEqual(stats['engine_sql_fallback'], 0,
                         msg=f'存在未命中回落的 SQL：{stats["unmatched_sqls"]}')

    def test_live_run_annualized_bulk_with_own_provider(self):
        from bulk_engine_data import BulkEngineDataProvider, run_annualized_bulk
        per_group = int(os.getenv('LH_BULK_ENGINE_PER_GROUP', '2'))
        ids, investment_types = _live_products(per_group)
        provider = BulkEngineDataProvider()
        provider.fetch(ids)
        try:
            frame = run_annualized_bulk(ids, investment_types, TARGET_DATE,
                                        provider=provider, only_needed_table=True)
            self.assertEqual(len(frame), len(ids))
            # 每个产品只算所需的那一张表
            for sub_id, investment_type in investment_types.items():
                expected = ('annualized_compound_return_table'
                            if investment_type == _CASH_MGMT_TYPE
                            else 'annualized_simple_return_table')
                rows = frame[frame['sub_id'] == sub_id]
                self.assertEqual(rows['table_type'].tolist(), [expected],
                                 msg=f'{sub_id} 应只算所需表 {expected}')
            failed = frame[frame['error'].astype(str) != '']
            succeeded = frame[frame['error'].astype(str) == '']
            print(f'\n[连库实测-单批] 产品={len(ids)} 成功={len(succeeded)} 失败={len(failed)}')
            # 报错行走 error 通道、不产出统计日期
            self.assertTrue(failed['calc_date'].isna().all(), msg='报错行不应有统计日期')
            self.assertGreater(len(succeeded), 0, msg='应至少有一个产品计算成功')
            # 少量失败来自引擎自身数据/依赖版本问题（与纯引擎一致，见对账用例），
            # 但批量路径不应出现大面积失败
            self.assertLessEqual(len(failed), max(1, len(ids) // 10),
                                 msg=f'失败产品过多：{failed.to_dict("records")}')
            self.assertGreater(succeeded['calc_date'].notna().sum(), len(succeeded) // 2,
                               msg=f'成功行多数应有统计日期：{succeeded.to_dict("records")}')
        finally:
            provider.uninstall()
            provider.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
