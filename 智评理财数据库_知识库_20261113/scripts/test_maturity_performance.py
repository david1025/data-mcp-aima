#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.5 到期表现主题单元测试"""
import importlib.util
import sys
import os
import unittest
from datetime import datetime, timedelta

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_ASSET_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_ASSET_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'export_maturity_performance': ('scripts', 'export_maturity_performance.py'),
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


export_maturity_performance = _load_local_module('export_maturity_performance')

import export_confirmation as ec
import check_rules
from check_rules.base_rule import CheckContext


class TestMaturityCaliberConfirm(unittest.TestCase):
    """到期含义确认函数测试"""

    def test_constants_defined(self):
        """到期含义常量已定义"""
        self.assertEqual(ec.MATURITY_MEANING_INVESTMENT_CYCLE, 'investment_cycle')
        self.assertEqual(ec.MATURITY_MEANING_PRODUCT, 'product')

    def test_caliber_routing(self):
        """到期含义路由逻辑正确"""
        # 选项一（推荐）→ investment_cycle, INNER JOIN, 按 revenue_end_date 筛选
        # 选项二 → product, INNER JOIN, 按 actual_end_date 筛选且 revenue_end_date = actual_end_date
        meaning = ec.MATURITY_MEANING_INVESTMENT_CYCLE
        self.assertEqual(meaning, 'investment_cycle')

        meaning = ec.MATURITY_MEANING_PRODUCT
        self.assertEqual(meaning, 'product')

    def test_normalize_meaning(self):
        """历史口径值到新到期含义的归一化"""
        from export_maturity_performance import _normalize_maturity_meaning
        # 历史 'actual_end_date' → product（产品到期）
        self.assertEqual(_normalize_maturity_meaning('actual_end_date'), ec.MATURITY_MEANING_PRODUCT)
        # 历史 'revenue_end_date' → investment_cycle（投资周期到期）
        self.assertEqual(_normalize_maturity_meaning('revenue_end_date'), ec.MATURITY_MEANING_INVESTMENT_CYCLE)
        # 新常量直接识别
        self.assertEqual(_normalize_maturity_meaning(ec.MATURITY_MEANING_PRODUCT), ec.MATURITY_MEANING_PRODUCT)
        self.assertEqual(_normalize_maturity_meaning(ec.MATURITY_MEANING_INVESTMENT_CYCLE), ec.MATURITY_MEANING_INVESTMENT_CYCLE)


class TestBuildQuerySql(unittest.TestCase):
    """build_query_sql 到期含义 SQL 路由测试"""

    def _build(self, caliber):
        from export_maturity_performance import build_query_sql
        return build_query_sql(
            caliber=caliber,
            start_date='2026-06-01',
            end_date='2026-06-30',
            yield_types=[ec.PAYMENT_YIELD_COMBINED],
        )

    def test_investment_cycle_uses_left_join(self):
        """投资周期到期：LEFT JOIN + 产品实际到期日落在统计区间（产品维度不缩减）"""
        sql = self._build(ec.MATURITY_MEANING_INVESTMENT_CYCLE)
        # 兑付表一律 LEFT JOIN，非 INNER JOIN
        self.assertIn('LEFT JOIN lh_dc_wealth_payment_summary ps', sql)
        self.assertNotIn('INNER JOIN lh_dc_wealth_payment_summary', sql)
        # 产品基础集合：按产品实际到期日落在统计区间
        self.assertIn("s.actual_end_date >= '2026-06-01'", sql)
        self.assertIn("s.actual_end_date <= '2026-06-30'", sql)
        # ON 匹配条件：投资周期结束日落在统计区间，且不限制到期日=产品实际到期日
        self.assertIn("ps.revenue_end_date >= '2026-06-01'", sql)
        self.assertIn("ps.revenue_end_date <= '2026-06-30'", sql)
        self.assertNotIn('ps.revenue_end_date = s.actual_end_date', sql)

    def test_机构类型不再硬编码理财子公司(self):
        """v2.7：未传 bank_classifications 时不得出现 bank_classification IN (1,2,3,4,5)"""
        sql = self._build(ec.MATURITY_MEANING_INVESTMENT_CYCLE)
        self.assertNotIn('o.bank_classification IN', sql)
        self.assertNotIn('IN (1, 2, 3, 4, 5)', sql)

    def test_机构类型由入参决定(self):
        """v2.7：bank_classifications 入参决定机构类型范围（如国有银行=6）"""
        from export_maturity_performance import build_query_sql
        sql = build_query_sql(
            caliber=ec.MATURITY_MEANING_INVESTMENT_CYCLE,
            start_date='2026-06-01',
            end_date='2026-06-30',
            yield_types=[ec.PAYMENT_YIELD_COMBINED],
            bank_classifications=[6],
        )
        self.assertIn('o.bank_classification IN (6)', sql)

    def test_product_uses_left_join_and_match_actual_end(self):
        """产品到期：LEFT JOIN + 仅匹配到期日=产品实际到期日的兑付记录"""
        sql = self._build(ec.MATURITY_MEANING_PRODUCT)
        self.assertIn('LEFT JOIN lh_dc_wealth_payment_summary ps', sql)
        self.assertNotIn('INNER JOIN lh_dc_wealth_payment_summary', sql)
        # 产品基础集合：按产品实际到期日落在统计区间
        self.assertIn("s.actual_end_date >= '2026-06-01'", sql)
        self.assertIn("s.actual_end_date <= '2026-06-30'", sql)
        # ON 匹配条件：到期日 = 产品实际到期日
        self.assertIn('ps.revenue_end_date = s.actual_end_date', sql)
        # 不应再按投资周期结束日作为产品筛选字段
        self.assertNotIn("AND s.actual_end_date >= '2026-06-01' AND ps.revenue_end_date", sql)


class TestPaymentYieldTypesConfirm(unittest.TestCase):
    """兑付收益率类型多选测试"""

    def test_constants_defined(self):
        """兑付收益率类型常量已定义"""
        self.assertEqual(ec.PAYMENT_YIELD_DISCLOSED, 'disclosed')
        self.assertEqual(ec.PAYMENT_YIELD_CALCULATED, 'calculated')
        self.assertEqual(ec.PAYMENT_YIELD_COMBINED, 'combined')

    def test_field_map(self):
        """字段映射正确"""
        from export_maturity_performance import PAYMENT_YIELD_FIELD_MAP
        # 披露 → payment_yield
        self.assertEqual(PAYMENT_YIELD_FIELD_MAP[ec.PAYMENT_YIELD_DISCLOSED][0], 'payment_yield')
        # 计算 → cal_payment_yield
        self.assertEqual(PAYMENT_YIELD_FIELD_MAP[ec.PAYMENT_YIELD_CALCULATED][0], 'cal_payment_yield')
        # 综合 → combined_payment_yield
        self.assertEqual(PAYMENT_YIELD_FIELD_MAP[ec.PAYMENT_YIELD_COMBINED][0], 'combined_payment_yield')

    def test_validate_match(self):
        """兑付收益率与业绩比较基准匹配性校验"""
        # 正常情况
        self.assertTrue(ec.validate_yield_benchmark_match(
            [ec.PAYMENT_YIELD_COMBINED],
            [ec.BENCHMARK_DIM_EXCEED_FLOOR],
        ))
        # 空收益率
        self.assertFalse(ec.validate_yield_benchmark_match(
            [],
            [ec.BENCHMARK_DIM_EXCEED_FLOOR],
        ))
        # 空维度
        self.assertFalse(ec.validate_yield_benchmark_match(
            [ec.PAYMENT_YIELD_COMBINED],
            [],
        ))


class TestBenchmarkDimensionsConfirm(unittest.TestCase):
    """业绩比较基准维度多选测试"""

    def test_constants_defined(self):
        """业绩比较基准维度常量已定义"""
        self.assertEqual(ec.BENCHMARK_DIM_EXCEED_FLOOR, 'exceed_floor')
        self.assertEqual(ec.BENCHMARK_DIM_EXCEED_CENTRAL, 'exceed_central')
        self.assertEqual(ec.BENCHMARK_DIM_EXCEED_CAP, 'exceed_cap')
        self.assertEqual(ec.BENCHMARK_DIM_EXCEED_MAGNITUDE, 'exceed_magnitude')


class TestUniquenessKeysConfirm(unittest.TestCase):
    """唯一性判断条件测试"""

    def test_default_uniqueness_keys(self):
        """默认唯一性字段组合"""
        keys = ec.DEFAULT_MATURITY_UNIQUENESS_KEYS
        self.assertEqual(len(keys), 4)
        self.assertIn('登记编码', keys)
        self.assertIn('发行机构销售代码', keys)
        self.assertIn('投资周期开始日期', keys)
        self.assertIn('投资周期结束日期', keys)


class TestMaturityConfig(unittest.TestCase):
    """默认配置测试"""

    def test_get_default_config(self):
        """默认配置正确性（v2.1.25：默认基准维度 3 个；默认到期含义=投资周期到期）"""
        config = ec.get_maturity_performance_default_config()
        self.assertEqual(config['maturity_caliber'], 'investment_cycle')
        self.assertIn('combined', config['payment_yield_types'])
        self.assertEqual(len(config['benchmark_dimensions']), 3)
        self.assertEqual(len(config['maturity_uniqueness_keys']), 4)

    def test_get_default_config_custom(self):
        """自定义配置正确性"""
        config = ec.get_maturity_performance_default_config(
            caliber='product',
            yield_types=['disclosed', 'calculated'],
            benchmark_dims=['exceed_floor'],
            start_date='2026-07-01',
            end_date='2026-07-31',
        )
        self.assertEqual(config['maturity_caliber'], 'product')
        self.assertEqual(config['payment_yield_types'], ['disclosed', 'calculated'])
        self.assertEqual(config['benchmark_dimensions'], ['exceed_floor'])
        self.assertEqual(config['maturity_start_date'], '2026-07-01')
        self.assertEqual(config['maturity_end_date'], '2026-07-31')


class TestFieldOrder(unittest.TestCase):
    """字段顺序测试（v2.1.5 规范）"""

    def test_option_2_full_order(self):
        """选项一（投资周期到期）完整字段顺序"""
        from export_maturity_performance import get_final_field_order

        order = get_final_field_order(
            yield_types=[ec.PAYMENT_YIELD_COMBINED],
            benchmark_dims=[
                ec.BENCHMARK_EXPORT_FLOOR,
                ec.BENCHMARK_EXPORT_CENTRAL,
                ec.BENCHMARK_EXPORT_CAP,
            ],
            caliber=ec.MATURITY_MEANING_INVESTMENT_CYCLE,
        )

        # 基础信息字段
        self.assertIn('产品ID', order)
        self.assertIn('子产品ID', order)
        # 投资周期
        self.assertIn('投资周期开始日期', order)
        self.assertIn('投资周期结束日期', order)
        # 兑付类型
        self.assertIn('兑付类型', order)
        self.assertIn('兑付数据备注', order)
        # 兑付收益率
        self.assertIn('综合兑付收益率（%）', order)
        # 业绩比较基准判断
        self.assertIn('综合兑付收益率是否达到业绩比较基准下限', order)
        # 超过幅度（v2.1.17 列名含"幅度"）
        self.assertIn('综合兑付收益率超过业绩比较基准下限幅度（%）', order)
        self.assertIn('综合兑付收益率超过业绩比较基准中枢幅度（%）', order)
        self.assertIn('综合兑付收益率超过业绩比较基准上限幅度（%）', order)

        # 顺序检查
        idx_basic = order.index('产品ID')
        idx_period = order.index('投资周期开始日期')
        idx_yield = order.index('综合兑付收益率（%）')
        idx_magnitude = order.index('综合兑付收益率超过业绩比较基准下限幅度（%）')

        self.assertLess(idx_basic, idx_period)
        self.assertLess(idx_period, idx_yield)
        self.assertLess(idx_yield, idx_magnitude)

    def test_product_option_full_order(self):
        """选项二（产品到期）同样使用完整版字段顺序"""
        from export_maturity_performance import get_final_field_order

        order = get_final_field_order(
            yield_types=[ec.PAYMENT_YIELD_COMBINED],
            benchmark_dims=[ec.BENCHMARK_EXPORT_FLOOR],
            caliber=ec.MATURITY_MEANING_PRODUCT,
        )

        # 均匀为兑付记录，应含投资周期起止日期（完整版字段顺序）
        self.assertIn('投资周期开始日期', order)
        self.assertIn('投资周期结束日期', order)
        self.assertIn('兑付类型', order)
        self.assertIn('综合兑付收益率（%）', order)
        self.assertIn('业绩比较基准下限（%）', order)
        # 基础信息字段（产品实际结束日期）仍保留
        self.assertIn('产品实际结束日期', order)


class TestBenchmarkJudgment(unittest.TestCase):
    """业绩比较基准判断计算测试"""

    def test_compute_judgment(self):
        """判断结果计算正确性（v2.1.6 使用 payed_benchmark_* 字段）"""
        import pandas as pd
        from export_maturity_performance import compute_benchmark_judgment

        df = pd.DataFrame({
            'payment_yield': [5.0, 3.0, 8.0],
            'payed_benchmark_min': [2.0, 4.0, 6.0],
            'payed_benchmark_middle': [4.0, 5.0, 7.0],
            'payed_benchmark_max': [6.0, 7.0, 9.0],
        })

        df = compute_benchmark_judgment(
            df,
            yield_types=[ec.PAYMENT_YIELD_DISCLOSED],
            benchmark_dims=[
                ec.BENCHMARK_EXPORT_FLOOR,
                ec.BENCHMARK_EXPORT_CENTRAL,
                ec.BENCHMARK_EXPORT_CAP,
            ],
        )

        # 检查判断结果
        self.assertEqual(df['披露兑付收益率是否达到业绩比较基准下限'].iloc[0], '是')  # 5 ≥ 2
        self.assertEqual(df['披露兑付收益率是否达到业绩比较基准下限'].iloc[1], '否')  # 3 < 4
        self.assertEqual(df['披露兑付收益率是否达到业绩比较基准中枢'].iloc[0], '是')  # 5 ≥ 4
        self.assertEqual(df['披露兑付收益率是否达到业绩比较基准上限'].iloc[0], '否')  # 5 < 6
        self.assertEqual(df['披露兑付收益率是否达到业绩比较基准上限'].iloc[2], '否')  # 8 < 9

        # 检查超过幅度（v2.1.17 列名含"幅度"）
        self.assertAlmostEqual(df['披露兑付收益率超过业绩比较基准下限幅度（%）'].iloc[0], 3.0)  # 5 - 2
        self.assertAlmostEqual(df['披露兑付收益率超过业绩比较基准下限幅度（%）'].iloc[1], -1.0)  # 3 - 4
        self.assertAlmostEqual(df['披露兑付收益率超过业绩比较基准中枢幅度（%）'].iloc[0], 1.0)  # 5 - 4
        self.assertAlmostEqual(df['披露兑付收益率超过业绩比较基准上限幅度（%）'].iloc[0], -1.0)  # 5 - 6
        self.assertAlmostEqual(df['披露兑付收益率超过业绩比较基准上限幅度（%）'].iloc[2], -1.0)  # 8 - 9

    def test_compute_judgment_nulls_not_false(self):
        """v2.1.26 空值修正：收益率或基准任一为空 → 判断列为空，不得判"否"（空值规范§2.4）"""
        import pandas as pd
        from export_maturity_performance import compute_benchmark_judgment

        df = pd.DataFrame({
            'combined_payment_yield': [None, 3.0, None, 5.0],
            'payed_benchmark_min': [2.9, None, None, 2.0],
        })
        df = compute_benchmark_judgment(
            df,
            yield_types=[ec.PAYMENT_YIELD_COMBINED],
            benchmark_dims=[ec.BENCHMARK_EXPORT_FLOOR],
        )
        col = '综合兑付收益率是否达到业绩比较基准下限'
        # 任一为空 → 保留空值（不是"否"）
        self.assertTrue(pd.isna(df[col].iloc[0]))  # 收益率空
        self.assertTrue(pd.isna(df[col].iloc[1]))  # 基准空
        self.assertTrue(pd.isna(df[col].iloc[2]))  # 两侧都空（原 NaN>=NaN→False 的缺陷场景）
        # 两侧均有值 → 正常判断
        self.assertEqual(df[col].iloc[3], '是')
        # 幅度列同样保留空值
        self.assertTrue(pd.isna(df['综合兑付收益率超过业绩比较基准下限幅度（%）'].iloc[2]))


class TestUniquenessCheck(unittest.TestCase):
    """唯一性检查测试"""

    def test_check_uniqueness(self):
        """唯一性检查逻辑"""
        import pandas as pd
        from export_maturity_performance import check_uniqueness

        df = pd.DataFrame({
            '登记编码': ['P1', 'P1', 'P2'],
            '发行机构销售代码': ['S1', 'S1', 'S2'],
            '投资周期开始日期': ['2026-01-01', '2026-01-01', '2026-01-01'],
            '投资周期结束日期': ['2026-06-30', '2026-06-30', '2026-06-30'],
        })

        result = check_uniqueness(df, [
            '登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期',
        ])
        self.assertFalse(result['passed'])
        self.assertEqual(result['anomaly_count'], 2)  # 2 条重复

    def test_check_uniqueness_pass(self):
        """唯一性检查通过"""
        import pandas as pd
        from export_maturity_performance import check_uniqueness

        df = pd.DataFrame({
            '登记编码': ['P1', 'P2'],
            '发行机构销售代码': ['S1', 'S2'],
            '投资周期开始日期': ['2026-01-01', '2026-01-01'],
            '投资周期结束日期': ['2026-06-30', '2026-06-30'],
        })

        result = check_uniqueness(df, [
            '登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期',
        ])
        self.assertTrue(result['passed'])
        self.assertEqual(result['anomaly_count'], 0)


class TestMaturityCheckRules(unittest.TestCase):
    """到期表现检查规则测试"""

    def test_R044_registered(self):
        """R044 兑付收益率字段完整性已注册"""
        rule = check_rules.get_rule('R044')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'critical')

    def test_R044_empty_yields_caught(self):
        """R044 拦截全空记录"""
        import pandas as pd
        rule = check_rules.get_rule('R044')
        df = pd.DataFrame({
            '披露兑付收益率（%）': [None, 5.0, None],
            '计算兑付收益率（%）': [None, 4.0, None],
            '综合兑付收益率（%）': [None, 4.5, None],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 2)

    def test_R045_registered(self):
        """R045 投资周期日期合理性已注册"""
        rule = check_rules.get_rule('R045')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'medium')

    def test_R045_invalid_order_caught(self):
        """R045 拦截开始 > 结束"""
        import pandas as pd
        rule = check_rules.get_rule('R045')
        df = pd.DataFrame({
            '投资周期开始日期': ['2026-12-31', '2026-01-01'],
            '投资周期结束日期': ['2026-06-30', '2026-06-30'],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R046_registered(self):
        """R046 业绩比较基准偏离度计算正确性已注册"""
        rule = check_rules.get_rule('R046')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'medium')

    def test_R046_invalid_order_caught(self):
        """R046 拦截下限 > 中枢（v2.1.6 使用 payed_benchmark_* 字段）"""
        import pandas as pd
        rule = check_rules.get_rule('R046')
        df = pd.DataFrame({
            'payed_benchmark_min': [5.0, 2.0],
            'payed_benchmark_middle': [4.0, 5.0],
            'payed_benchmark_max': [6.0, 7.0],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R047_registered(self):
        """R047 唯一性复合键检查已注册"""
        rule = check_rules.get_rule('R047')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'critical')

    def test_R047_duplicate_caught(self):
        """R047 拦截重复记录（v2.1.15：需在到期表现主题上下文下执行）"""
        import pandas as pd
        rule = check_rules.get_rule('R047')
        df = pd.DataFrame({
            '登记编码': ['P1', 'P1', 'P2'],
            '发行机构销售代码': ['S1', 'S1', 'S2'],
            '投资周期开始日期': ['2026-01-01', '2026-01-01', '2026-01-01'],
            '投资周期结束日期': ['2026-06-30', '2026-06-30', '2026-06-30'],
        })
        ctx = CheckContext()
        ctx.product_scope = {'export_source': '到期表现'}
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 2)  # 2 条重复


class TestDictTypeCurrency(unittest.TestCase):
    """v2.2 修复回归：募集币种字典类型必须为 'currency'（非 'raising_currency'）。

    背景：原代码用 dict_type='raising_currency'，而字典表该类型无数据，
    apply_dict_labels 映射后全为 NaN 并覆盖原列，导致「募集币种」整列为空。
    """

    def test_currency_dict_type_in_source(self):
        import io
        src_path = os.path.join(_SCRIPT_DIR, 'export_maturity_performance.py')
        with io.open(src_path, encoding='utf-8') as f:
            src = f.read()
        self.assertIn("('募集币种', 'currency')", src)
        self.assertNotIn("('募集币种', 'raising_currency')", src)


if __name__ == '__main__':
    unittest.main()
