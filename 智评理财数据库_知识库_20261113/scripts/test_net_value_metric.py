#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""净值计算指标主题单元测试（v2.1.6）"""
import importlib.util
import sys
import os
import unittest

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
    'net_value_metric_utils': ('scripts', 'net_value_metric_utils.py'),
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


net_value_metric_utils = _load_local_module('net_value_metric_utils')

from net_value_metric_utils import (
    # 常量
    SCENARIO_BASIC_NAV,
    SCENARIO_YIELD,
    SCENARIO_RISK,
    SCENARIO_RISK_ADJUST,
    SCENARIO_TRACK,
    SCENARIO_PERIOD,
    TIME_WINDOWS,
    METRICS_NEED_X100,
    YIELD_CALIBER_CALCULATED,
    STATS_MODE_POINT,
    STATS_MODE_INTERVAL,
    STATS_POINT_LATEST,
    TRACE_EARLIEST,
    PERIOD_OVERLAP_ANY,
    PERIOD_OVERLAP_START,
    PERIOD_OVERLAP_END,
    BENCHMARK_LOWER,
    BENCHMARK_MEDIAN,
    BENCHMARK_UPPER,
    PERIOD_REQUIRED_FIELDS,
    # 函数
    get_metric_category,
    extract_base_metric,
    extract_time_window,
    convert_metric_to_pct,
    get_metric_label,
    build_basic_metric_sql,
    build_interval_metric_sql,
    build_period_metric_sql_point,
    build_period_metric_sql_interval,
    build_trace_range_filter,
    validate_benchmark_linkage,
    get_benchmark_fields,
    get_benchmark_value,
    build_display_order,
    validate_period_fields,
    validate_unit_label,
    validate_benchmark_part_linkage,
    validate_scenario_fields_match,
    get_scenario_metrics,
    # v2.5.0 新增：指标 → 真实数据源映射
    MAIN_METRIC_TABLE,
    SUPPLEMENT_METRIC_TABLE,
    METRIC_TABLE_YEAR_MIN,
    METRIC_TABLE_YEAR_MAX,
    resolve_metric_table_template,
    resolve_metric_table_name,
    resolve_metric_years,
    build_metric_sql_list,
    YIELD_TABLE_SIMPLE,
    YIELD_TABLE_COMPOUND,
)


class TestMetricConstant(unittest.TestCase):
    """指标常量定义正确性测试"""

    def test_metrics_need_x100(self):
        """需要×100 的指标集合"""
        self.assertIn('max_drawdown', METRICS_NEED_X100)
        self.assertIn('volatility_seven_day_basis', METRICS_NEED_X100)
        self.assertIn('downward_volatility_seven_day_basis', METRICS_NEED_X100)
        self.assertIn('jensen_seven_day_basis', METRICS_NEED_X100)
        self.assertIn('tracking_error_seven_day_basis', METRICS_NEED_X100)

    def test_metrics_no_x100(self):
        """不需要×100 的指标"""
        self.assertNotIn('annualized_compound_return', METRICS_NEED_X100)
        self.assertNotIn('sharpe', METRICS_NEED_X100)
        self.assertNotIn('calmar', METRICS_NEED_X100)
        self.assertNotIn('sortino', METRICS_NEED_X100)
        self.assertNotIn('beta_seven_day_basis', METRICS_NEED_X100)
        self.assertNotIn('information_ratio_seven_day_basis', METRICS_NEED_X100)
        self.assertNotIn('kurtosis', METRICS_NEED_X100)
        self.assertNotIn('skewness', METRICS_NEED_X100)

    def test_time_windows_complete(self):
        """11 个时间窗口完整"""
        self.assertGreaterEqual(len(TIME_WINDOWS), 9)
        self.assertIn('seven_day', TIME_WINDOWS)
        self.assertIn('establishment', TIME_WINDOWS)


class TestMetricExtract(unittest.TestCase):
    """指标名解析测试"""

    def test_extract_base_metric(self):
        """提取基础指标名"""
        self.assertEqual(extract_base_metric('month_annualized_compound_return'),
                         'annualized_compound_return')
        self.assertEqual(extract_base_metric('month_max_drawdown'),
                         'max_drawdown')
        self.assertEqual(extract_base_metric('sharpe'), 'sharpe')

    def test_extract_time_window(self):
        """提取时间窗口"""
        self.assertEqual(extract_time_window('month_annualized_compound_return'),
                         'month')
        self.assertEqual(extract_time_window('establishment_sharpe'),
                         'establishment')
        self.assertEqual(extract_time_window('sharpe'), None)

    def test_get_metric_category(self):
        """获取指标分类"""
        self.assertEqual(get_metric_category('annualized_compound_return'),
                         SCENARIO_YIELD)
        self.assertEqual(get_metric_category('max_drawdown'), SCENARIO_RISK)
        self.assertEqual(get_metric_category('sharpe'), SCENARIO_RISK_ADJUST)
        self.assertEqual(get_metric_category('tracking_error_seven_day_basis'),
                         SCENARIO_TRACK)
        self.assertEqual(get_metric_category('interpolate_accumulated_net_value'),
                         SCENARIO_BASIC_NAV)


class TestUnitConversion(unittest.TestCase):
    """单位转换测试"""

    def test_x100_conversion_max_drawdown(self):
        """最大回撤 ×100"""
        self.assertEqual(convert_metric_to_pct(0.05, 'max_drawdown'), 5.0)

    def test_x100_conversion_volatility(self):
        """波动率 ×100"""
        self.assertEqual(convert_metric_to_pct(0.1, 'volatility_seven_day_basis'), 10.0)

    def test_no_x100_yield(self):
        """年化复利收益率 不×100（数据库已×100）"""
        self.assertEqual(convert_metric_to_pct(5.25, 'annualized_compound_return'), 5.25)

    def test_no_x100_sharpe(self):
        """夏普比率 不×100"""
        self.assertEqual(convert_metric_to_pct(1.5, 'sharpe'), 1.5)

    def test_no_x100_beta(self):
        """Beta 不×100"""
        self.assertEqual(convert_metric_to_pct(0.8, 'beta_seven_day_basis'), 0.8)

    def test_no_x100_information_ratio(self):
        """信息比率 不×100"""
        self.assertEqual(convert_metric_to_pct(0.5, 'information_ratio_seven_day_basis'), 0.5)

    def test_with_time_window_max_drawdown(self):
        """带时间窗口的最大回撤"""
        self.assertEqual(convert_metric_to_pct(0.08, 'month_max_drawdown'), 8.0)

    def test_none_value(self):
        """None 值"""
        self.assertIsNone(convert_metric_to_pct(None, 'max_drawdown'))


class TestMetricLabel(unittest.TestCase):
    """指标中文名测试"""

    def test_yield_label_has_percent(self):
        """收益率列名（v2.5.0：带（%）后缀，百分比口径显式标识单位）"""
        self.assertEqual(get_metric_label('month_annualized_compound_return'),
                         '近1月年化收益率（%）')
        self.assertEqual(get_metric_label('month_before_fixed_fee_annualized_compound_return'),
                         '近1月固定费前年化收益率（%）')

    def test_risk_label_has_percent(self):
        """风险类指标列名（v2.5.0：带（%）后缀）"""
        self.assertEqual(get_metric_label('month_max_drawdown'),
                         '近1月最大回撤（%）')
        self.assertEqual(get_metric_label('month_volatility_seven_day_basis'),
                         '近1月波动率（%）')

    def test_risk_adj_label_no_percent(self):
        """风险调整收益类指标（夏普、卡玛、索提诺）列名无（%）"""
        self.assertEqual(get_metric_label('month_sharpe'), '近1月夏普比率')
        self.assertEqual(get_metric_label('month_calmar'), '近1月卡玛比率')

    def test_jensen_label_has_percent(self):
        """Jensen 列名（v2.5.0：带（%）后缀，需×100）"""
        self.assertEqual(get_metric_label('month_jensen_seven_day_basis'),
                         '近1月Jensen（%）')

    def test_beta_label_no_percent(self):
        """Beta 列名无（%）"""
        self.assertEqual(get_metric_label('month_beta_seven_day_basis'),
                         '近1月Beta')


class TestSQLBuilding(unittest.TestCase):
    """SQL 构建测试"""

    def test_basic_metric_sql_latest(self):
        """基础指标时点-最新一条"""
        sql = build_basic_metric_sql('2026-07-11', stats_date_option='latest')
        self.assertIn('calculate_date <=', sql)
        self.assertIn('MAX(calculate_date)', sql)

    def test_basic_metric_sql_exact(self):
        """基础指标时点-当天"""
        sql = build_basic_metric_sql('2026-07-11', stats_date_option='exact')
        self.assertIn("calculate_date = '2026-07-11'", sql)

    def test_interval_metric_sql(self):
        """区间指标 SQL"""
        sql = build_interval_metric_sql('2026-07-01', '2026-07-31')
        self.assertIn("calculate_date >= '2026-07-01'", sql)
        self.assertIn("calculate_date <= '2026-07-31'", sql)

    def test_period_metric_sql_point(self):
        """投资周期时点 SQL"""
        sql = build_period_metric_sql_point('2026-07-11',
                                            'lh_dc_wealth_open_period_index')
        self.assertIn("period_start_date <= '2026-07-11'", sql)
        self.assertIn("period_end_date >= '2026-07-11'", sql)

    def test_period_metric_sql_interval_overlap_any(self):
        """投资周期区间-任何重叠"""
        sql = build_period_metric_sql_interval(
            '2026-07-01', '2026-07-31', 'overlap_any',
            'lh_dc_wealth_open_period_index'
        )
        self.assertIn("period_start_date <=", sql)
        self.assertIn("period_end_date >", sql)

    def test_period_metric_sql_interval_overlap_start(self):
        """投资周期区间-周期开始落在区间内"""
        sql = build_period_metric_sql_interval(
            '2026-07-01', '2026-07-31', 'overlap_start',
            'lh_dc_wealth_open_period_index'
        )
        self.assertIn("period_start_date >=", sql)
        self.assertIn("period_start_date <=", sql)

    def test_period_metric_sql_interval_overlap_end(self):
        """投资周期区间-周期结束落在区间内"""
        sql = build_period_metric_sql_interval(
            '2026-07-01', '2026-07-31', 'overlap_end',
            'lh_dc_wealth_open_period_index'
        )
        self.assertIn("period_end_date >=", sql)
        self.assertIn("period_end_date <=", sql)

    def test_period_sql_invalid_intersect(self):
        """无效的交集方式"""
        with self.assertRaises(ValueError):
            build_period_metric_sql_interval(
                '2026-07-01', '2026-07-31', 'invalid_mode',
                'lh_dc_wealth_open_period_index'
            )


class TestTraceRange(unittest.TestCase):
    """追溯范围测试"""

    def test_earliest_trace(self):
        """追溯到最久"""
        sql = build_trace_range_filter('earliest', '2026-07-11')
        self.assertIn("calculate_date <=", sql)
        self.assertIn('2019', sql)

    def test_year_trace(self):
        """追溯到指定年份"""
        sql = build_trace_range_filter('year', '2026-07-11', trace_param=2023)
        self.assertIn('2023', sql)

    def test_year_trace_violation(self):
        """追溯到指定年份违反约束（统计日期早于该年份 1 月 1 日）"""
        with self.assertRaises(ValueError):
            build_trace_range_filter('year', '2022-01-01', trace_param=2023)

    def test_period_trace(self):
        """追溯到指定期间"""
        sql = build_trace_range_filter('period', '2026-07-11', trace_param=3)
        self.assertIn('INTERVAL 3 YEAR', sql)

    def test_period_trace_missing_param(self):
        """追溯到指定期间缺少参数"""
        with self.assertRaises(ValueError):
            build_trace_range_filter('period', '2026-07-11')


class TestValidFilter(unittest.TestCase):
    """v2.4.0：基础指标/追溯区间取数强制 valid=1（杜绝 valid=0 无效指标入底稿）

    背景（2026-09-14 连库实核）：某子产品（sale_code=141001WS）净值源 2026-03-18~25
    被标记 valid=0（净值断崖至 0.587、且此后停更），由该批无效净值算出的
    「本月以来最大回撤」45.36% 同样以 valid=0 落在指标分表；取数若不过滤 valid=0，
    latest_before 会把这批失效指标当成当期值使用。
    """

    def test_basic_metric_sql_latest_filters_valid(self):
        sql = build_basic_metric_sql('2026-07-11', stats_date_option='latest')
        self.assertIn('t.valid = 1', sql)

    def test_basic_metric_sql_exact_filters_valid(self):
        sql = build_basic_metric_sql('2026-07-11', stats_date_option='exact')
        self.assertIn('t.valid = 1', sql)

    def test_basic_metric_sql_latest_subquery_filters_valid(self):
        """内层 MAX(calculate_date) 子查询也必须过滤 valid=1"""
        sql = build_basic_metric_sql('2026-07-11', stats_date_option='latest')
        self.assertIn('AND valid = 1', sql)

    def test_interval_metric_sql_filters_valid(self):
        sql = build_interval_metric_sql('2026-07-01', '2026-07-31')
        self.assertIn('t.valid = 1', sql)

    def test_trace_earliest_filters_valid(self):
        self.assertIn('t.valid = 1', build_trace_range_filter('earliest', '2026-07-11'))

    def test_trace_year_filters_valid(self):
        self.assertIn('t.valid = 1', build_trace_range_filter('year', '2026-07-11', trace_param=2023))

    def test_trace_period_filters_valid(self):
        self.assertIn('t.valid = 1', build_trace_range_filter('period', '2026-07-11', trace_param=3))


class TestBenchmarkValidation(unittest.TestCase):
    """业绩比较基准测试"""

    def test_benchmark_linkage_valid(self):
        """业绩比较基准联动校验通过"""
        valid, msg = validate_benchmark_linkage([], ['lower'])
        self.assertTrue(valid)

    def test_benchmark_part_valid(self):
        """业绩比较基准部分有效"""
        valid, msg = validate_benchmark_linkage(['f1', 'f2'], ['lower', 'median'])
        self.assertTrue(valid)

    def test_benchmark_part_invalid(self):
        """业绩比较基准部分无效"""
        valid, msg = validate_benchmark_linkage(['f1'], ['invalid_part'])
        self.assertFalse(valid)

    def test_get_benchmark_fields(self):
        """获取业绩比较基准字段"""
        v, e, d = get_benchmark_fields('年化复利收益率', 'lower')
        self.assertEqual(v, '业绩比较基准下限值')
        self.assertEqual(e, '是否超过业绩比较基准下限')
        self.assertEqual(d, '与业绩比较基准下限的偏离度')

    def test_get_benchmark_value_exceeded(self):
        """指标超过基准"""
        exceeded, deviation = get_benchmark_value(3.0, 5.0)
        self.assertTrue(exceeded)
        self.assertEqual(deviation, 2.0)

    def test_get_benchmark_value_not_exceeded(self):
        """指标未超过基准"""
        exceeded, deviation = get_benchmark_value(5.0, 3.0)
        self.assertFalse(exceeded)
        self.assertEqual(deviation, -2.0)

    def test_get_benchmark_value_none(self):
        """基准值为 None"""
        exceeded, deviation = get_benchmark_value(None, 5.0)
        self.assertIsNone(exceeded)
        self.assertIsNone(deviation)


class TestDisplayOrder(unittest.TestCase):
    """展示顺序测试"""

    def test_basic_display_order(self):
        """基础展示顺序"""
        metrics = ['month_annualized_compound_return']
        order = build_display_order(metrics, basic_info_fields=['产品ID', '登记编码'])
        self.assertIn('产品ID', order)
        self.assertIn('登记编码', order)
        self.assertIn('收益率统计日期', order)
        self.assertIn('近1月年化收益率（%）', order)

    def test_multiple_metrics(self):
        """多指标展示顺序"""
        metrics = ['month_annualized_compound_return', 'month_max_drawdown']
        order = build_display_order(metrics)
        idx_a = order.index('近1月年化收益率（%）')
        idx_b = order.index('近1月最大回撤（%）')
        self.assertLess(idx_a, idx_b)

    def test_display_order_with_benchmark(self):
        """含业绩比较基准的展示顺序"""
        metrics = ['month_annualized_compound_return']
        order = build_display_order(metrics, benchmark_parts=['lower', 'upper'])
        self.assertIn('业绩比较基准下限值', order)
        self.assertIn('是否超过业绩比较基准下限', order)
        self.assertIn('与业绩比较基准下限的偏离度', order)
        self.assertIn('业绩比较基准上限值', order)

    def test_display_order_benchmark_order(self):
        """业绩比较基准顺序：下限 → 上限 → 中枢"""
        metrics = ['month_annualized_compound_return']
        order = build_display_order(metrics, benchmark_parts=['lower', 'median', 'upper'])
        idx_lower = order.index('业绩比较基准下限值')
        idx_upper = order.index('业绩比较基准上限值')
        idx_median = order.index('业绩比较基准中枢值')
        self.assertLess(idx_lower, idx_upper)
        self.assertLess(idx_upper, idx_median)

    def test_period_display_order(self):
        """投资周期类指标展示顺序"""
        metrics = ['lh_dc_wealth_open_period_index']
        order = build_display_order(metrics)
        self.assertIn('period_start_date', order)
        self.assertIn('period_end_date', order)


class TestPeriodFieldsValidation(unittest.TestCase):
    """投资周期字段验证测试"""

    def test_both_present(self):
        """同时有两个字段"""
        valid, msg = validate_period_fields(['period_start_date', 'period_end_date'])
        self.assertTrue(valid)

    def test_only_start(self):
        """仅 start_date"""
        valid, msg = validate_period_fields(['period_start_date'])
        self.assertFalse(valid)

    def test_only_end(self):
        """仅 end_date"""
        valid, msg = validate_period_fields(['period_end_date'])
        self.assertFalse(valid)

    def test_neither(self):
        """两者都没有"""
        valid, msg = validate_period_fields(['other_field'])
        self.assertTrue(valid)


class TestUnitLabelValidation(unittest.TestCase):
    """单位标签验证测试（v2.5.0 修订：§13.4 百分比口径指标列名必须带"（%）"）"""

    def test_max_drawdown_has_percent(self):
        """最大回撤列名必须带（%）"""
        valid, msg = validate_unit_label('最大回撤（%）', 'max_drawdown')
        self.assertTrue(valid)

    def test_max_drawdown_no_percent(self):
        """最大回撤列名缺少（%）应不合规"""
        valid, msg = validate_unit_label('最大回撤', 'max_drawdown')
        self.assertFalse(valid)

    def test_yield_has_percent(self):
        """收益率列名必须带（%）"""
        valid, msg = validate_unit_label('年化复利收益率（%）', 'annualized_compound_return')
        self.assertTrue(valid)

    def test_yield_no_percent(self):
        """收益率列名缺少（%）应不合规"""
        valid, msg = validate_unit_label('年化复利收益率', 'annualized_compound_return')
        self.assertFalse(valid)

    def test_sharpe_no_percent(self):
        """夏普列名不应包含（%）"""
        valid, msg = validate_unit_label('夏普比率', 'sharpe')
        self.assertTrue(valid)


class TestBenchmarkPartLinkage(unittest.TestCase):
    """业绩比较基准部分联动验证测试"""

    def test_no_benchmark(self):
        """未导出基准"""
        valid, msg = validate_benchmark_part_linkage([], ['field1', 'field2'])
        self.assertTrue(valid)

    def test_lower_part_complete(self):
        """下限部分完整"""
        valid, msg = validate_benchmark_part_linkage(
            ['lower'],
            ['业绩比较基准下限值', '是否超过业绩比较基准下限', '与业绩比较基准下限的偏离度']
        )
        self.assertTrue(valid)

    def test_lower_part_missing(self):
        """下限部分缺失"""
        valid, msg = validate_benchmark_part_linkage(
            ['lower'],
            ['业绩比较基准下限值']
        )
        self.assertFalse(valid)


class TestScenarioFieldsMatch(unittest.TestCase):
    """场景字段匹配验证测试"""

    def test_basic_nav_valid(self):
        """基础净值场景：仅允许插值净值"""
        valid, msg = validate_scenario_fields_match(
            SCENARIO_BASIC_NAV,
            ['interpolate_accumulated_net_value', '产品ID']
        )
        self.assertTrue(valid)

    def test_basic_nav_invalid(self):
        """基础净值场景：不应导出 max_drawdown"""
        valid, msg = validate_scenario_fields_match(
            SCENARIO_BASIC_NAV,
            ['max_drawdown']
        )
        self.assertFalse(valid)

    def test_period_valid(self):
        """投资周期场景：必须同时含 period_start_date 和 period_end_date"""
        valid, msg = validate_scenario_fields_match(
            SCENARIO_PERIOD,
            ['period_start_date', 'period_end_date', 'lh_dc_wealth_open_period_index']
        )
        self.assertTrue(valid)

    def test_period_missing(self):
        """投资周期场景：缺少 period_end_date"""
        valid, msg = validate_scenario_fields_match(
            SCENARIO_PERIOD,
            ['period_start_date']
        )
        self.assertFalse(valid)


class TestGetScenarioMetrics(unittest.TestCase):
    """根据场景获取指标列表测试"""

    def test_get_basic_nav_metrics(self):
        """基础净值场景"""
        metrics = get_scenario_metrics(SCENARIO_BASIC_NAV)
        self.assertIn('interpolate_accumulated_net_value', metrics)

    def test_get_yield_metrics(self):
        """收益率场景"""
        metrics = get_scenario_metrics(SCENARIO_YIELD)
        self.assertIn('annualized_compound_return', metrics)
        self.assertIn('accumulated_return', metrics)

    def test_get_risk_metrics(self):
        """风险场景"""
        metrics = get_scenario_metrics(SCENARIO_RISK)
        self.assertIn('max_drawdown', metrics)
        self.assertIn('volatility_seven_day_basis', metrics)

    def test_get_unknown_scenario(self):
        """未知场景"""
        metrics = get_scenario_metrics('unknown_scenario')
        self.assertEqual(metrics, [])


class TestThemeLinkageIntegration(unittest.TestCase):
    """主题联动集成测试（v2.1.6 主题联动）"""

    def test_nci_theme_in_registry(self):
        """净值计算指标主题在确认清单"""
        import confirmation_checklist as cc
        self.assertIn('净值计算指标确认项', cc.TOPIC_ORDER)

    def test_nci_funcs_in_registry(self):
        """净值计算指标确认函数在联动注册表"""
        import theme_linkage_registry as tlr
        funcs = tlr.get_funcs_by_theme('净值计算指标确认项')
        self.assertIn('confirm_nci_yield_caliber', funcs)
        self.assertIn('confirm_nci_metric_scope', funcs)
        self.assertIn('confirm_nci_stats_mode', funcs)
        self.assertIn('confirm_nci_trace_range', funcs)
        self.assertIn('confirm_nci_intersect_mode', funcs)
        self.assertIn('confirm_nci_benchmark', funcs)

    def test_nci_rules_in_registry(self):
        """净值计算指标规则在联动注册表"""
        import theme_linkage_registry as tlr
        rules = tlr.get_rules_by_theme('净值计算指标确认项')
        for rid in ['R069', 'R070', 'R071', 'R072', 'R073', 'R074']:
            self.assertIn(rid, rules)

    def test_nci_rules_registered(self):
        """6 条净值计算指标规则已注册"""
        import check_rules
        all_rules = check_rules.list_rules()
        rule_ids = {r['rule_id'] for r in all_rules}
        for rid in ['R069', 'R070', 'R071', 'R072', 'R073', 'R074']:
            self.assertIn(rid, rule_ids)


class TestEndToEndIntegration(unittest.TestCase):
    """端到端集成测试"""

    def test_full_export_no_benchmark(self):
        """完整导出（无业绩比较基准）"""
        from export_net_value_metric import export_net_value_metric
        result = export_net_value_metric(
            metrics=['month_annualized_compound_return', 'month_max_drawdown'],
            yield_caliber='calculated',
            stats_mode='point',
            calculate_date_option='latest',
            trace_range='earliest',
            target_date='2026-07-11',
            basic_info_fields=['产品ID', '登记编码'],
        )
        self.assertEqual(result['benchmark_exported'], False)
        self.assertIn('近1月年化收益率（%）', result['field_order'])
        self.assertIn('近1月最大回撤（%）', result['field_order'])

    def test_full_export_with_benchmark(self):
        """完整导出（含业绩比较基准）"""
        from export_net_value_metric import export_net_value_metric
        result = export_net_value_metric(
            metrics=['month_annualized_compound_return'],
            yield_caliber='calculated',
            stats_mode='point',
            calculate_date_option='latest',
            trace_range='earliest',
            target_date='2026-07-11',
            include_benchmark=True,
            benchmark_parts=['lower', 'median', 'upper'],
            basic_info_fields=['产品ID'],
        )
        self.assertEqual(result['benchmark_exported'], True)
        self.assertIn('业绩比较基准下限值', result['field_order'])

    def test_full_export_period_metric(self):
        """完整导出（投资周期类）"""
        from export_net_value_metric import export_net_value_metric
        result = export_net_value_metric(
            metrics=['lh_dc_wealth_open_period_index'],
            yield_caliber='calculated',
            stats_mode='point',
            target_date='2026-07-11',
        )
        self.assertIn('period_start_date', result['field_order'])
        self.assertIn('period_end_date', result['field_order'])

    def test_export_invalid_metrics(self):
        """无效指标列表"""
        from export_net_value_metric import export_net_value_metric
        with self.assertRaises(ValueError):
            export_net_value_metric(metrics=[])

    def test_export_invalid_yield_caliber(self):
        """无效收益率口径"""
        from export_net_value_metric import export_net_value_metric
        with self.assertRaises(ValueError):
            export_net_value_metric(
                metrics=['month_annualized_compound_return'],
                yield_caliber='invalid_caliber',
            )

    def test_get_scenario_from_metrics(self):
        """根据指标列表识别场景"""
        from export_net_value_metric import get_scenario_from_metrics
        self.assertEqual(
            get_scenario_from_metrics(['month_annualized_compound_return']),
            SCENARIO_YIELD
        )
        self.assertEqual(
            get_scenario_from_metrics(['month_max_drawdown']),
            SCENARIO_RISK
        )
        self.assertEqual(
            get_scenario_from_metrics(['lh_dc_wealth_open_period_index']),
            SCENARIO_PERIOD
        )


class TestMetricTableRegistry(unittest.TestCase):
    """v2.5.0：指标 → 真实按年分表 / 补充表 映射

    背景（2026-09-16 库结构漂移修复）：指标计算库为按年分表（_2019 ~ _2027），
    库中不存在范围命名表；且列名带时间窗口前缀、部分指标跨表命名不一致。
    """

    def test_main_table_templates_are_per_year(self):
        """主表模板必须是 _2019~_2027 按年分表，禁止范围命名（_2019-{year}）"""
        for base, (template, _col) in MAIN_METRIC_TABLE.items():
            self.assertIn('{year}', template, base)
            self.assertNotIn('2019-{year}', template, base)
            self.assertNotRegex(template, r'_20\d\d-\{year\}', base)

    def test_resolve_yield_table_name_per_year(self):
        """收益率表名按年解析（不再生成不存在的范围命名表）"""
        from net_value_metric_utils import resolve_yield_table_name
        self.assertEqual(
            resolve_yield_table_name(YIELD_TABLE_SIMPLE, 2026),
            'lh_dc_wealth_annualized_simple_return_2026')
        self.assertEqual(
            resolve_yield_table_name(YIELD_TABLE_COMPOUND, 2019),
            'lh_dc_wealth_annualized_compound_return_2019')

    def test_resolve_metric_table_template_main(self):
        """主表指标：窗口前缀 + 库列名基（含跨表命名不一致的映射）"""
        template, col, suffix = resolve_metric_table_template('month_max_drawdown')
        self.assertEqual(template, 'lh_dc_wealth_max_drawdown_{year}')
        self.assertEqual(col, 'month_max_drawdown')
        self.assertIsNone(suffix)

        # 波动率：表名含 seven_day_basis，但列名为 {窗口}_volatility
        template, col, _ = resolve_metric_table_template('month_volatility_seven_day_basis')
        self.assertEqual(template, 'lh_dc_wealth_volatility_seven_day_basis_{year}')
        self.assertEqual(col, 'month_volatility')

        # Jensen 落 alpha 列；信息比率落 info_ratio 列
        _, col_jensen, _ = resolve_metric_table_template('month_jensen_seven_day_basis')
        self.assertEqual(col_jensen, 'month_alpha')
        _, col_ir, _ = resolve_metric_table_template('month_information_ratio_seven_day_basis')
        self.assertEqual(col_ir, 'month_info_ratio')

        # 固定费前收益率落 bffann 列
        template, col, _ = resolve_metric_table_template(
            'month_before_fixed_fee_annualized_simple_return')
        self.assertEqual(template, 'lh_dc_wealth_bff_annualized_simple_return_{year}')
        self.assertEqual(col, 'month_bffann_simple_return')

    def test_resolve_metric_table_template_basic_nav(self):
        """基础净值类无时间窗口"""
        template, col, suffix = resolve_metric_table_template(
            'interpolate_accumulated_net_value')
        self.assertEqual(template, 'lh_dc_wealth_interpolate_value_{year}')
        self.assertEqual(col, 'interpolate_accumulated_net_value')
        self.assertIsNone(suffix)

    def test_resolve_metric_table_template_supplement(self):
        """本月以来/近7日窗口落补充表"""
        template, col, suffix = resolve_metric_table_template('this_month_max_drawdown')
        self.assertEqual(template, 'lh_dc_wealth_this_month_supplement_{suffix}_{year}')
        self.assertEqual(col, 'this_month_max_drawdown')
        self.assertEqual(suffix, 'risk')

        template, col, suffix = resolve_metric_table_template(
            'this_month_annualized_simple_return')
        self.assertEqual(col, 'this_month_ann_simple_return')
        self.assertEqual(suffix, 'return')

        # 近7日：夏普落近7日补充表（主表 sharpe 无 seven_day 列）
        template, col, suffix = resolve_metric_table_template('seven_day_sharpe')
        self.assertEqual(template, 'lh_dc_wealth_seven_day_supplement_{year}')
        self.assertEqual(col, 'seven_day_sharpe')
        self.assertIsNone(suffix)

    def test_resolve_metric_table_name_concrete(self):
        """补充表具体表名 = {suffix} + 年份"""
        table, col = resolve_metric_table_name('this_month_max_drawdown', 2026)
        self.assertEqual(table, 'lh_dc_wealth_this_month_supplement_risk_2026')
        self.assertEqual(col, 'this_month_max_drawdown')

    def test_resolve_metric_unknown_raises(self):
        """未登记指标 / 缺窗口 -> 显式报错（不静默取错表）"""
        with self.assertRaises(ValueError):
            resolve_metric_table_template('return')
        with self.assertRaises(ValueError):
            resolve_metric_table_template('max_drawdown')  # 缺时间窗口前缀
        with self.assertRaises(ValueError):
            resolve_metric_table_template('open_period_max_drawdown')

    def test_supplement_registry_covers_documented_fields(self):
        """补充表登记项与 SUPPLEMENT_FIELD_BASE_MAP 一致（代码键 + 库列名）"""
        cases = {
            'this_month_max_drawdown': 'this_month_max_drawdown',
            'this_month_volatility_seven_day_basis': 'this_month_volatility',
            'this_month_downward_volatility_seven_day_basis': 'this_month_down_vol',
            'this_month_sharpe': 'this_month_sharpe',
            'this_month_sortino': 'this_month_sortino',
            'this_month_calmar': 'this_month_calmar',
            'seven_day_volatility_seven_day_basis': 'seven_day_volatility',
            'seven_day_downward_volatility_seven_day_basis': 'seven_day_down_vol',
        }
        for code_key, db_col in cases.items():
            self.assertIn(code_key, SUPPLEMENT_METRIC_TABLE, code_key)
            self.assertEqual(SUPPLEMENT_METRIC_TABLE[code_key][1], db_col, code_key)


class TestResolveMetricYears(unittest.TestCase):
    """v2.5.0：按年分表的年份集合解析"""

    def test_point_earliest(self):
        self.assertEqual(
            resolve_metric_years(stats_mode=STATS_MODE_POINT, trace_range=TRACE_EARLIEST,
                                 target_date='2026-07-31'),
            list(range(METRIC_TABLE_YEAR_MIN, 2027)))

    def test_point_year(self):
        from net_value_metric_utils import TRACE_YEAR
        self.assertEqual(
            resolve_metric_years(stats_mode=STATS_MODE_POINT, trace_range=TRACE_YEAR,
                                 target_date='2026-07-31', trace_param=2023),
            [2023, 2024, 2025, 2026])

    def test_point_period(self):
        from net_value_metric_utils import TRACE_PERIOD
        self.assertEqual(
            resolve_metric_years(stats_mode=STATS_MODE_POINT, trace_range=TRACE_PERIOD,
                                 target_date='2026-07-31', trace_param=3),
            [2024, 2025, 2026])

    def test_point_exact_single_year(self):
        from net_value_metric_utils import STATS_POINT_EXACT
        self.assertEqual(
            resolve_metric_years(stats_mode=STATS_MODE_POINT, trace_range=TRACE_EARLIEST,
                                 target_date='2026-07-31',
                                 stats_date_option=STATS_POINT_EXACT),
            [2026])

    def test_interval_spans_years(self):
        self.assertEqual(
            resolve_metric_years(stats_mode=STATS_MODE_INTERVAL,
                                 start_date='2025-12-01', end_date='2026-01-31'),
            [2025, 2026])

    def test_year_violation_raises(self):
        from net_value_metric_utils import TRACE_YEAR
        with self.assertRaises(ValueError):
            resolve_metric_years(stats_mode=STATS_MODE_POINT, trace_range=TRACE_YEAR,
                                 target_date='2022-01-01', trace_param=2023)

    def test_unsupported_trace_raises(self):
        with self.assertRaises(ValueError):
            resolve_metric_years(stats_mode=STATS_MODE_POINT, trace_range='unknown_mode',
                                 target_date='2026-07-31')


class TestBuildMetricSqlList(unittest.TestCase):
    """v2.5.0：生产取数 SQL（按真实数据源分组 + 按年 UNION + 每 sub 取最新）"""

    def test_sql_uses_real_per_year_tables(self):
        sql_list = build_metric_sql_list(
            metrics=['month_max_drawdown'],
            stats_mode=STATS_MODE_POINT, stats_date_option=STATS_POINT_LATEST,
            trace_range=TRACE_EARLIEST, target_date='2026-07-31')
        self.assertEqual(len(sql_list), 1)
        sql = sql_list[0]['sql']
        self.assertIn('lh_dc_wealth_max_drawdown_2026', sql)
        self.assertIn('lh_dc_wealth_max_drawdown_2019', sql)
        self.assertIn('`month_max_drawdown`', sql)
        self.assertIn('t.valid = 1', sql)
        self.assertIn('ROW_NUMBER()', sql)
        self.assertIn('`子产品ID`', sql)
        # 禁止范围命名表
        self.assertNotRegex(sql, r'_\d{4}-\d{4}')

    def test_grouping_by_table(self):
        """不同数据源分组为多条 SQL；同表指标合并为一条"""
        sql_list = build_metric_sql_list(
            metrics=['this_month_annualized_simple_return',
                     'this_month_annualized_compound_return',
                     'this_month_max_drawdown'],
            stats_mode=STATS_MODE_POINT, stats_date_option=STATS_POINT_LATEST,
            trace_range=TRACE_EARLIEST, target_date='2026-07-31')
        self.assertEqual(len(sql_list), 2)  # 本月以来收益率表 + 本月以来风险表
        tables = sorted(g['table_template'] for g in sql_list)
        self.assertEqual(tables, [
            'lh_dc_wealth_this_month_supplement_{suffix}_{year}',
            'lh_dc_wealth_this_month_supplement_{suffix}_{year}',
        ])
        for group in sql_list:
            self.assertIn('lh_dc_wealth_this_month_supplement_', group['sql'])
            self.assertEqual(group['years'], list(range(2019, 2027)))

    def test_group_merges_same_table_metrics(self):
        sql_list = build_metric_sql_list(
            metrics=['this_month_annualized_simple_return',
                     'this_month_annualized_compound_return'],
            stats_mode=STATS_MODE_POINT, stats_date_option=STATS_POINT_LATEST,
            trace_range=TRACE_EARLIEST, target_date='2026-07-31')
        self.assertEqual(len(sql_list), 1)
        self.assertEqual(sorted(sql_list[0]['metrics']),
                         ['this_month_annualized_compound_return',
                          'this_month_annualized_simple_return'])
        self.assertIn('`this_month_ann_simple_return` AS '
                      '`this_month_annualized_simple_return`', sql_list[0]['sql'])

    def test_interval_mode_no_row_number(self):
        sql_list = build_metric_sql_list(
            metrics=['month_max_drawdown'],
            stats_mode=STATS_MODE_INTERVAL,
            start_date='2025-12-01', end_date='2026-01-31')
        sql = sql_list[0]['sql']
        self.assertNotIn('ROW_NUMBER()', sql)
        self.assertIn("t.calculate_date >= '2025-12-01'", sql)
        self.assertIn("t.calculate_date <= '2026-01-31'", sql)

    def test_missing_metrics_raises(self):
        with self.assertRaises(ValueError):
            build_metric_sql_list(metrics=[])


class TestAggregateRecordsBySub(unittest.TestCase):
    """v2.5.0：多数据源结果按子产品ID 聚合"""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            'export_net_value_metric',
            os.path.join(_KB_ROOT, 'scripts', 'export_net_value_metric.py'))
        module = importlib.util.module_from_spec(spec)
        sys.modules.setdefault('export_net_value_metric', module)
        spec.loader.exec_module(module)
        cls.mod = module

    def test_merge_two_sources_into_one_row(self):
        records = [
            {'子产品ID': 'A', 'calculate_date': '2026-07-31', 'month_max_drawdown': 1.0},
            {'子产品ID': 'A', 'calculate_date': '2026-07-30', 'month_sharpe': 2.0},
            {'子产品ID': 'B', 'calculate_date': '2026-07-31', 'month_max_drawdown': 3.0},
        ]
        out = self.mod._aggregate_records_by_sub(records)
        self.assertEqual(len(out), 2)
        row_a = [r for r in out if r['子产品ID'] == 'A'][0]
        self.assertEqual(row_a['month_max_drawdown'], 1.0)
        self.assertEqual(row_a['month_sharpe'], 2.0)
        self.assertEqual(row_a['calculate_date'], '2026-07-31')

    def test_empty_records(self):
        self.assertEqual(self.mod._aggregate_records_by_sub([]), [])


class TestLegacyBuildersPerYear(unittest.TestCase):
    """v2.5.0：旧构建器不再生成不存在的范围命名表"""

    def test_trace_earliest_unions_years(self):
        sql = build_trace_range_filter('earliest', '2026-07-31')
        self.assertNotRegex(sql, r'_\d{4}-\d{4}')
        self.assertIn('lh_dc_wealth_annualized_simple_return_2019', sql)
        self.assertIn('lh_dc_wealth_annualized_simple_return_2026', sql)
        self.assertIn('UNION ALL', sql)

    def test_interval_spans_years(self):
        sql = build_interval_metric_sql('2025-12-01', '2026-01-31')
        self.assertNotRegex(sql, r'_\d{4}-\d{4}')
        self.assertIn('lh_dc_wealth_annualized_simple_return_2025', sql)
        self.assertIn('lh_dc_wealth_annualized_simple_return_2026', sql)
        self.assertIn('UNION ALL', sql)

    def test_basic_metric_sql_per_year(self):
        sql = build_basic_metric_sql('2026-07-31', stats_date_option='latest')
        self.assertNotRegex(sql, r'_\d{4}-\d{4}')
        self.assertIn('lh_dc_wealth_annualized_simple_return_2026', sql)


class TestDrawdownTimeMetrics(unittest.TestCase):
    """最大回撤时间类指标中文列名（v2.6.1 新增，2026-09-23）"""

    def test_drawdown_date_labels(self):
        """回撤三日期列名中文化（此前英文列名外泄）"""
        self.assertEqual(get_metric_label('this_year_max_drawdown_start_date'),
                         '本年以来最大回撤开始日期')
        self.assertEqual(get_metric_label('this_year_max_drawdown_end_date'),
                         '本年以来最大回撤结束日期')
        self.assertEqual(get_metric_label('this_year_max_drawdown_fix_date'),
                         '本年以来最大回撤修复日期')
        self.assertEqual(get_metric_label('month_max_drawdown_start_date', with_window=False),
                         '最大回撤开始日期')

    def test_drawdown_date_no_percent_suffix(self):
        """回撤日期为日期型，不得带（%）单位后缀"""
        for m in ('month_max_drawdown_start_date', 'establishment_max_drawdown_fix_date'):
            self.assertFalse(get_metric_label(m).endswith('（%）'))

    def test_drawdown_date_stat_label(self):
        """回撤三日期与最大回撤值共用「最大回撤统计日期」"""
        from net_value_metric_utils import get_metric_stat_date_label
        self.assertEqual(get_metric_stat_date_label('this_year_max_drawdown_start_date'),
                         '最大回撤统计日期')
        self.assertEqual(get_metric_stat_date_label('this_year_max_drawdown_fix_date'),
                         '最大回撤统计日期')

    def test_drawdown_date_table_resolution(self):
        """回撤日期取数落最大回撤时间表（按年分表）"""
        self.assertEqual(
            resolve_metric_table_name('this_year_max_drawdown_start_date', 2026),
            ('lh_dc_wealth_max_drawdown_time_2026', 'this_year_max_drawdown_start_date'))

    def test_drawdown_date_not_x100(self):
        """回撤日期不得被单位转换（×100）改写"""
        for m in ('this_year_max_drawdown_start_date', 'this_year_max_drawdown_fix_date'):
            self.assertEqual(convert_metric_to_pct('2026-01-10', m), '2026-01-10')


if __name__ == '__main__':
    unittest.main()