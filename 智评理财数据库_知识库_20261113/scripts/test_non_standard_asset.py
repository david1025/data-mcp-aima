#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_non_standard_asset - 非标资产投资管理主题测试（v1.0）

覆盖：
  1. 规范 §3.2：非标资产投资状态判定（0 / 0.00 / None / NaN / 空串 / 正常值）
  2. 金额单位转换（元 → 万元）
  3. 导出参数校验（非法类型 / 缺日期 / 非法区间）
  4. 专项检查规则 R_NON_001~R_NON_007（正常 + 异常）
  5. 连库集成（选项一特定时点 / 选项二时间段变动）—— 无法连库时自动跳过
"""

import sys
import os
import unittest

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import pandas as pd

from export_non_standard_asset import (
    classify_non_invest_status,
    _round_wan,
    export_non_standard_asset,
    NON_EXPORT_POINT,
    NON_EXPORT_CHANGE,
)


# ============================================================
# 1. 规范 §3.2：非标资产投资状态判定
# ============================================================

class TestClassifyNonInvestStatus(unittest.TestCase):
    def test_zero_values_are_non_invest(self):
        """0 / 0.0 / '0' / '0.00' → 未投资非标资产"""
        for v in [0, 0.0, '0', '0.00', '0.0']:
            with self.subTest(v=v):
                self.assertEqual(classify_non_invest_status(v), '未投资非标资产')

    def test_empty_values_are_non_invest(self):
        """None / NaN / 空串 / 'nan' / 'none' → 未投资非标资产"""
        for v in [None, float('nan'), '', 'nan', 'none', 'null']:
            with self.subTest(repr(v)):
                self.assertEqual(classify_non_invest_status(v), '未投资非标资产')

    def test_normal_values_are_invest(self):
        """正比例值 → 投资非标资产"""
        for v in [7.67, 6.89, '7.67', 0.01]:
            with self.subTest(v=v):
                self.assertEqual(classify_non_invest_status(v), '投资非标资产')

    def test_pandas_nan(self):
        """pandas NaN 应判定为未投资"""
        self.assertEqual(classify_non_invest_status(pd.NA), '未投资非标资产')
        self.assertEqual(classify_non_invest_status(pd.NaT), '未投资非标资产')

    def test_series_apply(self):
        """对整列 apply 的批量判定"""
        s = pd.Series([0, 0.00, None, float('nan'), 7.67])
        result = s.apply(classify_non_invest_status)
        self.assertListEqual(
            list(result),
            ['未投资非标资产', '未投资非标资产', '未投资非标资产', '未投资非标资产', '投资非标资产'],
        )


# ============================================================
# 2. 金额单位转换（元 → 万元）
# ============================================================

class TestRoundWan(unittest.TestCase):
    def test_basic_conversion(self):
        """3100000 元 → 310.0 万元"""
        self.assertEqual(_round_wan(3100000), 310.0)

    def test_decimal_places(self):
        """12095833.33 元 → 1209.5833 万元（保留 4 位小数）"""
        self.assertEqual(_round_wan(12095833.33), 1209.5833)

    def test_zero(self):
        self.assertEqual(_round_wan(0), 0.0)

    def test_none_passthrough(self):
        self.assertIsNone(_round_wan(None))
        self.assertIsNone(_round_wan(''))


# ============================================================
# 3. 导出参数校验
# ============================================================

class TestExportValidation(unittest.TestCase):
    def test_bad_export_type(self):
        with self.assertRaisesRegex(ValueError, '导出类型非法'):
            export_non_standard_asset(export_type='bad_type')

    def test_point_requires_date(self):
        with self.assertRaisesRegex(ValueError, 'target_date'):
            export_non_standard_asset(export_type=NON_EXPORT_POINT)

    def test_change_requires_dates(self):
        with self.assertRaisesRegex(ValueError, 'start_date'):
            export_non_standard_asset(export_type=NON_EXPORT_CHANGE, end_date='2026-06-30')

    def test_change_invalid_range(self):
        with self.assertRaisesRegex(ValueError, 'start_date'):
            export_non_standard_asset(
                export_type=NON_EXPORT_CHANGE,
                start_date='2026-08-01', end_date='2026-06-01',
            )


# ============================================================
# 4. 专项检查规则
# ============================================================

class TestCheckRules(unittest.TestCase):
    def _anomalous_df(self):
        return pd.DataFrame({
            '产品ID': ['p1', 'p2', 'p3', 'p4'],
            '登记编码': ['C1', 'C2', 'C3', 'C4'],
            '母产品名称': ['A', 'B', 'C', 'D'],
            '发行机构': ['X', 'Y', 'Z', 'W'],
            '序号': [1, 2, 0, 3],
            '变更日期': ['2026-01-01'] * 4,
            '变更类型': ['存续', '', '存续', '9'],   # 空值 + 非法值
            '变动金额（元）': [100.0, 200.0, 300.0, 400.0],
            '资产收益率（%）': [5.2, 3.1, -1.0, 2.0],
            '组合占比（%）': [7.67, None, 150.0, 0.0],
            '非标资产投资状态': ['投资非标资产', '未投资非标资产', '未投资非标资产', '未投资非标资产'],
        })

    def _run_rule(self, fn, df):
        from check_rules.base_rule import CheckContext
        return fn(df, CheckContext(df=df))

    def test_rnon001_change_type_not_empty(self):
        from check_rules.non_standard_asset_rules import check_non_change_type_not_empty
        df = self._anomalous_df()
        res = self._run_rule(check_non_change_type_not_empty, df)
        self.assertFalse(res.passed)
        # 空值仅 1 条（第 2 行）
        self.assertEqual(len(res.anomalies), 1)

    def test_rnon002_change_type_value_range(self):
        from check_rules.non_standard_asset_rules import check_non_change_type_value_range
        df = self._anomalous_df()
        res = self._run_rule(check_non_change_type_value_range, df)
        self.assertFalse(res.passed)
        raw = sorted(a.original_value for a in res.anomalies)
        self.assertIn('9', raw)
        self.assertIn('', raw)

    def test_rnon003_serial_positive(self):
        from check_rules.non_standard_asset_rules import check_non_serial_number_positive
        df = self._anomalous_df()
        res = self._run_rule(check_non_serial_number_positive, df)
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)  # 序号=0

    def test_rnon004_return_range(self):
        from check_rules.non_standard_asset_rules import check_non_asset_return_range
        df = self._anomalous_df()
        res = self._run_rule(check_non_asset_return_range, df)
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)  # -1.0

    def test_rnon005_proportion_range(self):
        from check_rules.non_standard_asset_rules import check_non_proportion_range
        df = self._anomalous_df()
        res = self._run_rule(check_non_proportion_range, df)
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)  # 150

    def test_rnon006_status_consistency(self):
        from check_rules.non_standard_asset_rules import check_non_invest_status_consistency
        df = self._anomalous_df()
        res = self._run_rule(check_non_invest_status_consistency, df)
        self.assertFalse(res.passed)
        # 组合占比=150 时应为"投资非标资产"，但状态是"未投资" → 1 条不一致
        self.assertEqual(len(res.anomalies), 1)

    def test_rnon007_scale_amount_range(self):
        from check_rules.non_standard_asset_rules import check_non_scale_amount_range
        df = pd.DataFrame({
            '登记编码': ['C1'],
            '月末存续规模（万元）': [-5.0],
            '较上月变动规模（万元）': [1.0],
        })
        res = self._run_rule(check_non_scale_amount_range, df)
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)

    def test_rules_registered(self):
        """R_NON_001~007 均已注册"""
        from check_rules import load_all_rules, get_rule
        load_all_rules(force=True)
        for rid in ['R_NON_001', 'R_NON_002', 'R_NON_003',
                    'R_NON_004', 'R_NON_005', 'R_NON_006', 'R_NON_007']:
            with self.subTest(rid=rid):
                self.assertIsNotNone(get_rule(rid))


# ============================================================
# 5. 连库集成（无法连库时跳过）
# ============================================================

def _db_available():
    try:
        import mydb_module as mm
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        ok = db.connect_db()
        if ok:
            db.condb.close()
        return ok
    except Exception:
        return False


# ============================================================
# 6. 固收非标口径强制确认（关键词触发 / 场景解析 / 分流联动）
# ============================================================

class TestGushouNonConfirmation(unittest.TestCase):
    """「固收非标口径确认」机制：任务内容**同时**含"固收"与"非标"关键词时强制确认（AND 语义）"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def _infer(self, category, content):
        from confirmation_inference import infer_required_confirmations
        return infer_required_confirmations({'任务分类': category, '任务内容': content})

    def test_both_gushou_and_feibiao_triggers(self):
        """同时含"固收"+"非标"-> 触发固收非标口径确认（AND）"""
        self.assertIn('固收非标口径确认', self._infer('基础信息', '固收产品非标资产数据'))

    def test_only_gushou_not_triggers(self):
        """仅含"固收"（无"非标"）-> 不触发（AND 语义）"""
        self.assertNotIn('固收非标口径确认', self._infer('基础信息', '固收产品的存续规模'))

    def test_only_feibiao_not_triggers(self):
        """仅含"非标"（无"固收"）-> 不触发（AND 语义）"""
        self.assertNotIn('固收非标口径确认', self._infer('基础信息', '非标资产数据导出'))

    def test_no_keyword_not_triggers(self):
        """无关关键词不触发"""
        self.assertNotIn('固收非标口径确认', self._infer('基础信息', '权益类产品净值数据'))

    def test_non_asset_category_exempt(self):
        """任务分类=非标资产时豁免（该主题本身就是情况二）"""
        required = self._infer('非标资产', '银行 非标资产变动查询')
        self.assertNotIn('固收非标口径确认', required)
        # 同时非标资产专项必填项生效
        self.assertIn('非标资产导出类型', required)

    def test_non_asset_category_mandatory_items(self):
        """非标资产分类专项必填项完整（5 项）"""
        required = self._infer('非标资产', '银行 2026-06-30 非标资产变动')
        for item in ['机构范围', '非标资产导出类型', '非标资产统计日期',
                     '非标资产变动起始日期', '非标资产变动结束日期']:
            with self.subTest(item=item):
                self.assertIn(item, required)

    def test_confirmation_item_registered(self):
        """确认项已注册到清单（需求澄清确认项主题）"""
        import confirmation_checklist as C
        items = {i.name: i for i in C.get_all_items()}
        self.assertIn('固收非标口径确认', items)
        self.assertEqual(items['固收非标口径确认'].theme, '需求澄清确认项')

    def test_unconfirmed_blocks_gate(self):
        """未确认时进入未确认清单（门禁阻断依据）"""
        from confirmation_inference import infer_unconfirmed_confirmations
        unconfirmed = infer_unconfirmed_confirmations(
            {'任务分类': '基础信息', '任务内容': '固收产品非标资产数据'}
        )
        self.assertIn('固收非标口径确认', unconfirmed)


class TestGushouNonScenarioParse(unittest.TestCase):
    """「固收非标口径确认」取值解析"""

    def _parse(self, value):
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import _parse_gushou_non_scenario
        return _parse_gushou_non_scenario(value)

    def test_scenario1_variants(self):
        """情况一取值变体解析"""
        for v in ['①情况一：债+非标--通过投资性质三级进行筛选',
                  '情况一：债+非标', '债加非标', '投资性质三级筛选']:
            with self.subTest(v=v):
                self.assertEqual(self._parse(v), 'scenario1')

    def test_scenario2_variants(self):
        """情况二取值变体解析"""
        for v in ['②情况二：非标资产--进入非标资产业务主题内容进行导出',
                  '情况二：非标资产业务主题导出', '非标资产业务主题']:
            with self.subTest(v=v):
                self.assertEqual(self._parse(v), 'scenario2')

    def test_unparseable(self):
        """无法解析的取值返回 None"""
        for v in ['', '随便写的', None]:
            with self.subTest(v=v):
                self.assertIsNone(self._parse(v))


class TestGushouNonRoute(unittest.TestCase):
    """「固收非标口径确认」dispatch 分流联动"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def _apply(self, task):
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import _apply_gushou_non_route
        return _apply_gushou_non_route(task)

    def _register(self, value):
        from confirmation_status import register_confirmed_with_value
        register_confirmed_with_value('固收非标口径确认', value)

    def test_scenario1_injects_filter_word(self):
        """情况一：向任务内容注入「债券+非标类」标准筛选词"""
        self._register('①情况一：债+非标--通过投资性质三级进行筛选')
        task = {'任务分类': '基础信息', '任务内容': '固收产品非标资产 2026年6月底 数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)
        self.assertIn('债券+非标类', task['任务内容'])
        # 注入后可被 parse_field_filters 解析为投资性质三级筛选
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import parse_field_filters
        filters, _ = parse_field_filters(task['任务内容'])
        self.assertEqual(filters.get('投资性质三级'), ['债券+非标类'])

    def test_scenario1_no_duplicate_injection(self):
        """情况一：内容已含标准词时不重复注入"""
        self._register('情况一：债+非标')
        task = {'任务分类': '基础信息', '任务内容': '固收产品 债券+非标类 数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)
        self.assertEqual(task['任务内容'].count('债券+非标类'), 1)

    def test_scenario2_reroutes_category(self):
        """情况二：任务分类重路由为「非标资产」"""
        self._register('②情况二：非标资产--进入非标资产业务主题内容进行导出')
        task = {'任务分类': '基础信息', '任务内容': '固收产品非标资产 2026年6月底 数据'}
        rerouted = self._apply(task)
        self.assertTrue(rerouted)
        self.assertEqual(task['任务分类'], '非标资产')

    def test_scenario2_no_reroute_if_already_non_asset(self):
        """情况二：分类已是非标资产时不重路由"""
        self._register('情况二：非标资产业务主题导出')
        task = {'任务分类': '非标资产', '任务内容': '银行 非标资产数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)

    def test_unconfirmed_no_route(self):
        """未确认口径时不分流（由门禁拦截）"""
        task = {'任务分类': '基础信息', '任务内容': '固收产品非标资产 2026年6月底 数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)
        self.assertEqual(task['任务分类'], '基础信息')

    def test_no_keyword_no_route(self):
        """任务内容无固收/非标关键词时不分流"""
        self._register('①情况一：债+非标--通过投资性质三级进行筛选')
        task = {'任务分类': '基础信息', '任务内容': '权益类产品 2026年6月底 数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)
        self.assertNotIn('债券+非标类', task['任务内容'])


class TestInvestmentTertiaryFilter(unittest.TestCase):
    """情况一（债+非标）：投资性质三级筛选能力"""

    def test_field_filter_map_registered(self):
        """FIELD_FILTER_MAP 注册投资性质三级（lh_secondary_classification2，c 表）"""
        import basic_info_fields as B
        spec = B.FIELD_FILTER_MAP.get('投资性质三级')
        self.assertIsNotNone(spec)
        self.assertEqual(spec['field'], 'lh_secondary_classification2')
        self.assertEqual(spec['table_alias'], 'c')

    def test_field_alias_registered(self):
        """FIELD_ALIAS_MAP 含投资性质三级别名（含债+非标口语变体）"""
        import basic_info_fields as B
        aliases = B.FIELD_ALIAS_MAP.get('投资性质三级', [])
        for alias in ['债券+非标类', '债+非标', '债加非标']:
            with self.subTest(alias=alias):
                self.assertIn(alias, aliases)

    def test_parse_field_filters_variants(self):
        """parse_field_filters 识别债券+非标类口语变体"""
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import parse_field_filters
        for content in ['债券+非标类产品', '债加非标', '债+非标产品规模', '债券加非标数据']:
            with self.subTest(content=content):
                filters, _ = parse_field_filters(content)
                self.assertEqual(filters.get('投资性质三级'), ['债券+非标类'])

    def test_parse_secondary_unchanged(self):
        """既有二级识别不受影响"""
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import parse_field_filters
        filters, _ = parse_field_filters('纯固收类产品')
        self.assertEqual(filters.get('投资性质二级'), ['纯固收类'])
        self.assertNotIn('投资性质三级', filters)

    def test_sql_conditions_cross_table(self):
        """build_filter_sql_conditions 产出 c 表跨表筛选参数"""
        import basic_info_fields as B
        cond, cross = B.build_filter_sql_conditions({'投资性质三级': ['债券+非标类']})
        self.assertEqual(cond, '')
        self.assertEqual(len(cross), 1)
        alias, field, values, match_mode = cross[0]
        self.assertEqual(alias, 'c')
        self.assertEqual(field, 'lh_secondary_classification2')
        self.assertEqual(values, ['债券+非标类'])

    def test_scoped_sql_includes_join_and_condition(self):
        """scoped_query_builder 范围下沉 SQL 含 JOIN 与三级条件"""
        from scoped_query_builder import build_product_scope_sql
        scope = build_product_scope_sql(
            org_ids=[37], field_filters={'投资性质三级': ['债券+非标类']},
            scope_type='product_id',
        )
        self.assertIn('lh_cal_wealth_classification', scope.sql)
        self.assertIn('lh_secondary_classification2', scope.sql)


# ============================================================
# 7. 非标资产增减口径确认（产品级占比 vs 具体非标资产规模）
# ============================================================

class TestFeibiaoIncreaseConfirmation(unittest.TestCase):
    """「非标资产增减口径确认」：任务内容含"非标"且提到"增加/减少/新增"时强制确认"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def _infer(self, category, content):
        from confirmation_inference import infer_required_confirmations
        return infer_required_confirmations({'任务分类': category, '任务内容': content})

    def test_increase_triggers(self):
        """提及"非标资产增加"-> 触发非标资产增减口径确认"""
        self.assertIn('非标资产增减口径确认', self._infer('基础信息', '非标资产增加数据'))

    def test_decrease_triggers(self):
        """提及"非标资产减少"-> 触发非标资产增减口径确认"""
        self.assertIn('非标资产增减口径确认', self._infer('基础信息', '非标资产减少数据'))

    def test_new_triggers(self):
        """提及"非标资产新增"-> 触发非标资产增减口径确认"""
        self.assertIn('非标资产增减口径确认', self._infer('基础信息', '非标资产新增数据'))

    def test_no_increase_semantic_not_triggers(self):
        """含"非标"但无增加/减少/新增语义-> 不触发"""
        self.assertNotIn('非标资产增减口径确认', self._infer('基础信息', '非标资产时点查询'))

    def test_non_asset_category_still_triggers(self):
        """任务分类=非标资产，谈到增减仍触发（口径消歧独立于主题路由）"""
        self.assertIn('非标资产增减口径确认', self._infer('非标资产', '非标资产增加变动'))

    def test_confirmation_item_registered(self):
        """确认项已注册到清单（需求澄清确认项主题）"""
        import confirmation_checklist as C
        items = {i.name: i for i in C.get_all_items()}
        self.assertIn('非标资产增减口径确认', items)
        self.assertEqual(items['非标资产增减口径确认'].theme, '需求澄清确认项')


class TestFeibiaoIncreaseScenarioParse(unittest.TestCase):
    """「非标资产增减口径确认」取值解析"""

    def _parse(self, value):
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import _parse_feibiao_increase_scenario
        return _parse_feibiao_increase_scenario(value)

    def test_product_level_variants(self):
        """产品级取值变体解析"""
        for v in ['①产品级：非标资产占比增加/减少',
                  '产品级：非标资产占比增减', '占比增减', '大类占比变化']:
            with self.subTest(v=v):
                self.assertEqual(self._parse(v), 'product_level')

    def test_asset_level_variants(self):
        """具体非标资产取值变体解析"""
        for v in ['②具体：某个具体非标资产规模增加/减少',
                  '具体非标资产规模增减', '明细变动']:
            with self.subTest(v=v):
                self.assertEqual(self._parse(v), 'asset_level')

    def test_unparseable(self):
        """无法解析的取值返回 None"""
        for v in ['', '随便写的', None]:
            with self.subTest(v=v):
                self.assertIsNone(self._parse(v))


class TestFeibiaoIncreaseRoute(unittest.TestCase):
    """「非标资产增减口径确认」dispatch 分流联动"""

    def setUp(self):
        from confirmation_status import clear_all
        clear_all()

    def tearDown(self):
        from confirmation_status import clear_all
        clear_all()

    def _apply(self, task):
        sys.path.insert(0, os.path.join(_SCRIPT_DIR, 'batch'))
        from task_router import _apply_feibiao_increase_route
        return _apply_feibiao_increase_route(task)

    def _register(self, value):
        from confirmation_status import register_confirmed_with_value
        register_confirmed_with_value('非标资产增减口径确认', value)

    def test_asset_level_reroutes_category(self):
        """②具体非标资产规模增减：重路由为「非标资产」"""
        self._register('②具体：某个具体非标资产规模增加/减少')
        task = {'任务分类': '基础信息', '任务内容': '固收产品 非标资产增加数据'}
        rerouted = self._apply(task)
        self.assertTrue(rerouted)
        self.assertEqual(task['任务分类'], '非标资产')

    def test_product_level_no_reroute(self):
        """①产品级占比增减：不重路由（走底层资产大类占比分析视角）"""
        self._register('①产品级：非标资产占比增加/减少')
        task = {'任务分类': '基础信息', '任务内容': '固收产品 非标资产占比增加数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)
        self.assertEqual(task['任务分类'], '基础信息')

    def test_no_increase_semantic_no_route(self):
        """无增加/减少/新增语义时不分流"""
        self._register('②具体：某个具体非标资产规模增加/减少')
        task = {'任务分类': '基础信息', '任务内容': '非标资产时点查询'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)

    def test_unconfirmed_no_route(self):
        """未确认口径时不分流（由门禁拦截）"""
        task = {'任务分类': '基础信息', '任务内容': '固收产品 非标资产增加数据'}
        rerouted = self._apply(task)
        self.assertFalse(rerouted)
        self.assertEqual(task['任务分类'], '基础信息')


@unittest.skipUnless(_db_available(), '数据库不可连接（未开启 VPN 或凭据缺失）')
class TestLiveDB(unittest.TestCase):
    def test_point_scale_scenario(self):
        """选项一：特定时点非标资产查询（non_scale 表）"""
        result = export_non_standard_asset(
            org_ids=[5], export_type=NON_EXPORT_POINT, target_date='2025-06-30',
        )
        self.assertEqual(result['table_name'], 'lh_dc_wealth_asset_details_non_scale')
        self.assertEqual(result['export_type'], 'point')
        self.assertGreater(result['rows_total'], 0)
        df = result['dataframes'][0]
        for col in ['统计日期', '登记编码', '月末存续规模（万元）', '较上月变动规模（万元）',
                    '资产收益率（%）', '组合占比（%）', '非标资产投资状态']:
            self.assertIn(col, df.columns)

    def test_change_detail_scenario(self):
        """选项二：时间段内非标资产变动查询（non 表）"""
        result = export_non_standard_asset(
            org_ids=[37], export_type=NON_EXPORT_CHANGE,
            start_date='2026-06-01', end_date='2026-08-18',
        )
        self.assertEqual(result['table_name'], 'lh_dc_wealth_asset_details_non')
        self.assertEqual(result['export_type'], 'change')
        self.assertGreater(result['rows_total'], 0)
        df = result['dataframes'][0]
        for col in ['登记编码', '序号', '变更日期', '变更类型', '变动金额（元）',
                    '资产收益率（%）', '组合占比（%）', '非标资产投资状态']:
            self.assertIn(col, df.columns)
        # 变更类型必须是中文标签（增加/减少/存续）或空值
        non_empty = df['变更类型'].dropna()
        if len(non_empty):
            valid = set(non_empty.astype(str).str.strip()) <= {'增加', '减少', '存续'}
            self.assertTrue(valid, f'意外的变更类型值: {set(non_empty.astype(str).str.strip())}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
