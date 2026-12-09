#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_benchmark_utils - 业绩比较基准主题单元测试（v1.0）

版本: v1.0
创建日期: 2026-08-13

覆盖范围：
  1. 统计时间类型日期筛选（时点 / 区间 / 参数缺失异常）
  2. weight_value 空值默认 100
  3. 指数构成分组与序号有序拼接
  4. 指数型业绩比较基准公式构建
  5. 权重求和（index_id × weight_value）
  6. 浮动调整值还原（存储值已×100）与格式化
  7. 上下限浮动调整相加
  8. 导出强制字段校验

运行方式：
    python -m pytest scripts/test_benchmark_utils.py -v
"""

import os
import sys
import unittest

import pandas as pd
import pytest

# 引导 scripts 目录（本测试与 benchmark_utils 同目录）
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import benchmark_utils as bu


# ============================================================
# 1. 统计时间类型日期筛选
# ============================================================

class TestBuildDateFilter:
    def test_point_type(self):
        """时点类型：start ≤ 统计日期 AND（end IS NULL OR end ≥ 统计日期）"""
        where = bu.build_benchmark_date_filter(bu.STATS_TYPE_POINT, stat_date='2026-06-30')
        assert "benchmark_start_date <= '2026-06-30'" in where
        assert "(benchmark_end_date IS NULL OR benchmark_end_date >= '2026-06-30')" in where
        assert where.startswith('AND ')

    def test_interval_type(self):
        """区间类型：start ≤ 周期结束 AND（end IS NULL OR end ≥ 周期开始）"""
        where = bu.build_benchmark_date_filter(
            bu.STATS_TYPE_INTERVAL, period_start='2026-06-01', period_end='2026-06-30')
        assert "benchmark_start_date <= '2026-06-30'" in where
        assert "(benchmark_end_date IS NULL OR benchmark_end_date >= '2026-06-01')" in where

    def test_point_missing_stat_date(self):
        """时点类型缺失统计日期应报错"""
        with pytest.raises(ValueError, match='stat_date'):
            bu.build_benchmark_date_filter(bu.STATS_TYPE_POINT)

    def test_interval_missing_period(self):
        """区间类型缺失周期起止日期应报错"""
        with pytest.raises(ValueError, match='period_start'):
            bu.build_benchmark_date_filter(bu.STATS_TYPE_INTERVAL, period_start='2026-06-01')

    def test_invalid_stat_type(self):
        """不支持的统计时间类型应报错"""
        with pytest.raises(ValueError, match='统计时间类型'):
            bu.build_benchmark_date_filter('unknown', stat_date='2026-06-30')


# ============================================================
# 2. weight_value 空值默认 100
# ============================================================

class TestDefaultWeight:
    def test_none(self):
        assert bu.default_weight(None) == 100.0

    def test_na(self):
        assert bu.default_weight(float('nan')) == 100.0

    def test_normal(self):
        assert bu.default_weight(50) == 50.0

    def test_non_numeric(self):
        assert bu.default_weight('abc') == 100.0


# ============================================================
# 3. 指数构成分组与序号有序拼接
# ============================================================

def _make_index_rows():
    """构造指数构成测试数据：下限 2 条、上限 3 条（乱序 serial_number）"""
    return [
        {'sub_id': 'S1', 'serial_number': 2, 'index_id': 102, 'weight_value': 20, 'is_range': 1},
        {'sub_id': 'S1', 'serial_number': 1, 'index_id': 101, 'weight_value': 80, 'is_range': 1},
        {'sub_id': 'S1', 'serial_number': 3, 'index_id': 203, 'weight_value': 10, 'is_range': 2},
        {'sub_id': 'S1', 'serial_number': 2, 'index_id': 202, 'weight_value': 30, 'is_range': 2},
        {'sub_id': 'S1', 'serial_number': 1, 'index_id': 201, 'weight_value': 60, 'is_range': 2},
    ]


class TestGroupIndexRows:
    def test_group_and_order(self):
        """应按 is_range 分组，组内按 serial_number 升序"""
        groups = bu.group_index_rows(_make_index_rows())
        assert set(groups.keys()) == {bu.IS_RANGE_LOWER, bu.IS_RANGE_UPPER}
        lower_ids = [r['index_id'] for r in groups[bu.IS_RANGE_LOWER]]
        upper_ids = [r['index_id'] for r in groups[bu.IS_RANGE_UPPER]]
        assert lower_ids == [101, 102]
        assert upper_ids == [201, 202, 203]

    def test_missing_is_range(self):
        """is_range 缺失时按 0 分组，不报错"""
        rows = [{'serial_number': 1, 'index_id': 101, 'weight_value': 100}]
        groups = bu.group_index_rows(rows)
        assert groups[0][0]['index_id'] == 101


# ============================================================
# 4. 指数型业绩比较基准公式构建
# ============================================================

class TestBuildIndexFormula:
    def test_formula_with_name_map(self):
        """按序号有序拼接：指数名称×权重% + ...（按 is_range 分组）"""
        name_map = {101: '沪深300指数', 102: '中债综合指数',
                    201: '上证50指数', 202: '中证500指数', 203: '中证1000指数'}
        formulas = bu.build_index_formula(_make_index_rows(), name_map)
        assert formulas[bu.IS_RANGE_LOWER] == '沪深300指数×80% + 中债综合指数×20%'
        assert formulas[bu.IS_RANGE_UPPER] == '上证50指数×60% + 中证500指数×30% + 中证1000指数×10%'

    def test_formula_default_name(self):
        """无名称映射时使用占位名 指数{index_id}"""
        formulas = bu.build_index_formula([{'serial_number': 1, 'index_id': 101,
                                            'weight_value': 80, 'is_range': 1}])
        assert formulas[bu.IS_RANGE_LOWER] == '指数101×80%'

    def test_formula_weight_default_100(self):
        """weight_value 为空时默认 100"""
        rows = [{'serial_number': 1, 'index_id': 101, 'weight_value': None, 'is_range': 1}]
        formulas = bu.build_index_formula(rows)
        assert formulas[bu.IS_RANGE_LOWER] == '指数101×100%'

    def test_empty_rows(self):
        """空输入返回空字典"""
        assert bu.build_index_formula([]) == {}


# ============================================================
# 5. 权重求和（index_id × weight_value）
# ============================================================

class TestSumIndexWeights:
    def test_lower_sum(self):
        assert bu.sum_index_weights(_make_index_rows(), bu.IS_RANGE_LOWER) == 100.0

    def test_upper_sum(self):
        assert bu.sum_index_weights(_make_index_rows(), bu.IS_RANGE_UPPER) == 100.0

    def test_sum_with_default(self):
        """空 weight_value 按 100 计入求和"""
        rows = [
            {'serial_number': 1, 'index_id': 101, 'weight_value': None, 'is_range': 1},
            {'serial_number': 2, 'index_id': 102, 'weight_value': 20, 'is_range': 1},
        ]
        assert bu.sum_index_weights(rows, bu.IS_RANGE_LOWER) == 120.0

    def test_empty_group(self):
        """无该分组数据时求和为 0"""
        assert bu.sum_index_weights([], bu.IS_RANGE_LOWER) == 0.0


# ============================================================
# 6. 浮动调整值还原（存储值已×100）与格式化
# ============================================================

class TestFloatingValue:
    def test_restore(self):
        """存储值 2.0（已×100）还原为小数 0.02"""
        assert bu.restore_floating_value(2.0) == pytest.approx(0.02)

    def test_restore_none(self):
        assert bu.restore_floating_value(None) is None

    def test_restore_na(self):
        assert bu.restore_floating_value(float('nan')) is None

    def test_format_percent(self):
        assert bu.format_floating_percent(2.0) == '2%'
        assert bu.format_floating_percent(0.5) == '0.5%'
        assert bu.format_floating_percent(1.25) == '1.25%'

    def test_format_empty(self):
        assert bu.format_floating_percent(None) == ''


# ============================================================
# 7. 上下限浮动调整相加
# ============================================================

class TestApplyFloatingToBound:
    def test_add(self):
        """浮动调整值与上下限同为百分比口径，直接相加"""
        assert bu.apply_floating_to_bound(3.5, 2.0) == 5.5

    def test_bound_empty(self):
        """上下限为空时返回浮动值"""
        assert bu.apply_floating_to_bound(None, 2.0) == 2.0

    def test_floating_empty(self):
        """浮动值为空时返回原上下限"""
        assert bu.apply_floating_to_bound(3.5, None) == 3.5

    def test_both_empty(self):
        assert bu.apply_floating_to_bound(None, None) is None


# ============================================================
# 8. 导出强制字段校验
# ============================================================

class TestMandatoryFields:
    def test_pass(self):
        df = pd.DataFrame({'benchmark_form': [1], 'official_benchmark_form': [2]})
        assert bu.ensure_mandatory_export_fields(df) is True

    def test_missing(self):
        df = pd.DataFrame({'benchmark_form': [1]})
        with pytest.raises(ValueError, match='official_benchmark_form'):
            bu.ensure_mandatory_export_fields(df)

    def test_constant(self):
        """强制字段清单须同时包含两个字段"""
        assert set(bu.MANDATORY_EXPORT_FIELDS) == {'benchmark_form', 'official_benchmark_form'}


# ============================================================
# 9. 每产品"生效"基准唯一化（K4，v1.6 新增）
# ============================================================

def _bench_df():
    """构造含多版本基准的汇总表样本（A 多条 / B 含已结束+仍生效）"""
    return pd.DataFrame({
        'sub_id': ['A', 'A', 'A', 'B', 'B'],
        'benchmark_start_date': ['2026-01-01', '2026-05-01', '2026-09-01',
                                 '2025-01-01', '2026-02-01'],
        'benchmark_end_date': [None, None, None, '2025-06-01', None],
        'id': [1, 2, 3, 10, 11],
    })


class TestBenchmarkIsEffectiveAt:
    def test_effective_when_within_range(self):
        assert bu.benchmark_is_effective_at('2026-01-01', '2026-12-31', '2026-08-31') is True

    def test_effective_when_end_null(self):
        """结束日期为空=仍在生效，视为覆盖统计日期"""
        assert bu.benchmark_is_effective_at('2026-01-01', None, '2026-08-31') is True

    def test_not_effective_when_start_after(self):
        """生效日期晚于统计日期（未来基准）→ 未生效"""
        assert bu.benchmark_is_effective_at('2026-09-01', None, '2026-08-31') is False

    def test_not_effective_when_ended(self):
        """结束日期早于统计日期 → 已失效"""
        assert bu.benchmark_is_effective_at('2025-01-01', '2025-06-01', '2026-08-31') is False

    def test_unparsable_returns_false(self):
        assert bu.benchmark_is_effective_at(None, None, '2026-08-31') is False
        assert bu.benchmark_is_effective_at('2026-01-01', None, None) is False


class TestSelectEffectiveBenchmarkPerProduct:
    def test_latest_effective_picks_max_start(self):
        """空 as_of_date = 最新生效：每产品取生效日期最大的一条"""
        out = bu.select_effective_benchmark_per_product(_bench_df())
        assert sorted(out['sub_id']) == ['A', 'B']
        picked = dict(zip(out['sub_id'], out['id']))
        assert picked['A'] == 3    # 2026-09-01（最新）
        assert picked['B'] == 11   # 2026-02-01

    def test_as_of_filters_future_and_ended(self):
        """给 as_of_date = 统计时点生效：排除未来基准与已结束基准"""
        out = bu.select_effective_benchmark_per_product(_bench_df(), as_of_date='2026-08-31')
        picked = dict(zip(out['sub_id'], out['id']))
        assert picked['A'] == 2    # 2026-05-01（2026-09-01 未来被排除）
        assert picked['B'] == 11   # 2025 已结束被排除，保留仍生效的 2026-02-01

    def test_tie_break_by_id_desc(self):
        """同一生效日期多条 → 按 id 倒序取首条（文档口径）"""
        df = pd.DataFrame({
            'sub_id': ['C', 'C'],
            'benchmark_start_date': ['2026-03-01', '2026-03-01'],
            'benchmark_end_date': [None, None],
            'id': [5, 7],
        })
        out = bu.select_effective_benchmark_per_product(df)
        assert list(out['id']) == [7]

    def test_null_end_still_effective(self):
        """结束日期为空视为长期生效，不因 as_of 过滤被丢弃"""
        df = pd.DataFrame({
            'sub_id': ['D'],
            'benchmark_start_date': ['2020-01-01'],
            'benchmark_end_date': [None],
            'id': [1],
        })
        out = bu.select_effective_benchmark_per_product(df, as_of_date='2026-08-31')
        assert len(out) == 1

    def test_ended_only_product_dropped(self):
        """产品全部基准均已结束 → as_of 口径下不产出该产品"""
        df = pd.DataFrame({
            'sub_id': ['E'],
            'benchmark_start_date': ['2024-01-01'],
            'benchmark_end_date': ['2024-06-01'],
            'id': [1],
        })
        out = bu.select_effective_benchmark_per_product(df, as_of_date='2026-08-31')
        assert out.empty

    def test_chinese_columns(self):
        """中文交付列：由调用方传列名覆盖"""
        df = pd.DataFrame({
            '子产品ID': ['F', 'F'],
            '业绩比较基准生效日期': ['2026-01-01', '2026-06-01'],
            '业绩比较基准结束日期': [None, None],
            'id': [1, 2],
        })
        out = bu.select_effective_benchmark_per_product(
            df, as_of_date='2026-08-31',
            sub_id_col='子产品ID',
            start_col='业绩比较基准生效日期',
            end_col='业绩比较基准结束日期',
        )
        assert list(out['子产品ID']) == ['F']
        assert list(out['id']) == [2]

    def test_missing_sub_id_raises(self):
        df = pd.DataFrame({'benchmark_start_date': ['2026-01-01']})
        with pytest.raises(ValueError, match='sub_id'):
            bu.select_effective_benchmark_per_product(df)

    def test_empty_df_returns_empty(self):
        out = bu.select_effective_benchmark_per_product(pd.DataFrame())
        assert out.empty

    def test_temp_columns_not_leaked(self):
        """内部排序临时列不得残留在结果中"""
        out = bu.select_effective_benchmark_per_product(_bench_df())
        assert not any(str(c).startswith('__eff') for c in out.columns)


# ============================================================
# 10. R085 业绩比较基准每产品唯一生效检查（K4，v1.6 新增）
# ============================================================

class TestR085EffectiveUnique:
    def _run(self, df):
        from check_rules.base_rule import CheckContext
        from check_rules.benchmark_rules import check_benchmark_effective_unique
        return check_benchmark_effective_unique(df, CheckContext(df=df))

    def test_duplicate_open_ended_fails(self):
        """同一子产品出现多条'仍生效'（结束日期为空）基准 → 异常"""
        df = pd.DataFrame({
            '子产品ID': ['A', 'A'],
            '业绩比较基准生效日期': ['2026-08-13', '2026-08-13'],
            '业绩比较基准结束日期': [None, None],
        })
        result = self._run(df)
        assert result.passed is False
        assert result.anomalies[0].rule_id == 'R085'

    def test_single_open_ended_passes(self):
        df = pd.DataFrame({
            '子产品ID': ['A'],
            '业绩比较基准生效日期': ['2026-08-13'],
            '业绩比较基准结束日期': [None],
        })
        result = self._run(df)
        assert result.passed is True

    def test_multiple_ended_periods_passes(self):
        """多条历史区间（均已结束）属正常历史，不判异常"""
        df = pd.DataFrame({
            '子产品ID': ['A', 'A'],
            '业绩比较基准生效日期': ['2025-01-01', '2025-06-01'],
            '业绩比较基准结束日期': ['2025-06-01', '2025-12-31'],
        })
        result = self._run(df)
        assert result.passed is True

    def test_missing_columns_skipped(self):
        df = pd.DataFrame({'foo': [1]})
        result = self._run(df)
        assert result.passed is True
        assert result.summary.get('message')



# ============================================================
# 8.1 业绩比较基准类型-监管本地码值映射兜底（v1.3）
# ============================================================

class TestOfficialFormLocalMap:
    def test_constant_values(self):
        """监管码值映射须与用户提供一致（1数值型~6未披露）"""
        assert bu.YJBJJZXS_JIANGUAN == {
            1: '数值型', 2: '利率型', 3: '指数型',
            4: '条件型', 5: '不设置', 6: '未披露',
        }

    def test_fill_missing_with_local_map(self):
        """字典未命中时按本地映射转中文；已有标签保留；空值保持缺失"""
        df = pd.DataFrame({
            'official_benchmark_form': [1, 2, 3, 4, 5, 6, None],
            'official_benchmark_form_label': [None, None, '既有标签', None, None, None, None],
        })
        out = bu._fill_missing_form_labels(
            df, 'official_benchmark_form', 'official_benchmark_form_label',
            local_map=bu.YJBJJZXS_JIANGUAN)
        labels = out['official_benchmark_form_label'].tolist()
        assert labels[:6] == ['数值型', '利率型', '既有标签', '条件型', '不设置', '未披露']
        assert pd.isna(labels[6])  # 原始值为空时保持缺失

    def test_fallback_raw_without_map(self):
        """无本地映射时回退保留原始值（字符串形式）"""
        df = pd.DataFrame({
            'official_benchmark_form': [7],
            'official_benchmark_form_label': [None],
        })
        out = bu._fill_missing_form_labels(
            df, 'official_benchmark_form', 'official_benchmark_form_label')
        assert out['official_benchmark_form_label'].tolist() == ['7']


# ============================================================
# 9. 汇总表必备字段校验（生效起止日期 + 下限/中枢/上限/公式）
# ============================================================

class TestSummaryMandatoryFields:
    def _full_df(self, **overrides):
        """构造包含全部必备字段的 DataFrame"""
        data = {
            'benchmark_start_date': ['2026-01-01'],
            'benchmark_end_date': ['2026-12-31'],
            'benchmark_min': [1.0], 'benchmark_middle': [2.0],
            'benchmark_max': [3.0], 'conclusion': ['公式'],
        }
        data.update(overrides)
        return pd.DataFrame(data)

    def test_pass(self):
        assert bu.ensure_summary_mandatory_fields(self._full_df()) is True

    def test_missing_start_date(self):
        with pytest.raises(ValueError, match='benchmark_start_date'):
            bu.ensure_summary_mandatory_fields(
                self._full_df(benchmark_start_date=None).drop(columns=['benchmark_start_date']))

    def test_missing_end_date(self):
        with pytest.raises(ValueError, match='benchmark_end_date'):
            bu.ensure_summary_mandatory_fields(
                self._full_df(benchmark_end_date=None).drop(columns=['benchmark_end_date']))

    def test_missing_min(self):
        with pytest.raises(ValueError, match='benchmark_min'):
            bu.ensure_summary_mandatory_fields(
                self._full_df(benchmark_min=None).drop(columns=['benchmark_min']))

    def test_missing_conclusion(self):
        with pytest.raises(ValueError, match='conclusion'):
            bu.ensure_summary_mandatory_fields(
                self._full_df(conclusion=None).drop(columns=['conclusion']))

    def test_constant(self):
        """汇总表必备字段清单须包含生效起止日期与下限/中枢/上限/公式"""
        assert set(bu.SUMMARY_MANDATORY_FIELDS) == {
            'benchmark_start_date', 'benchmark_end_date',
            'benchmark_min', 'benchmark_middle', 'benchmark_max', 'conclusion'}


# ============================================================
# 10. 汇总表字段按表结构顺序重排
# ============================================================

class TestReorderSummaryColumns:
    def test_reorder(self):
        """应按表结构顺序重排（SUMMARY_TABLE_COLUMN_ORDER）"""
        df = pd.DataFrame({'conclusion': ['x'], 'benchmark_max': [3],
                           'sub_id': ['S1'], 'benchmark_form': [1]})
        out = bu.reorder_summary_columns(df)
        assert list(out.columns)[:4] == ['sub_id', 'benchmark_form', 'benchmark_max', 'conclusion']

    def test_extra_columns_appended(self):
        """表结构未包含的列（如字典转义标签列）追加在末尾"""
        df = pd.DataFrame({'sub_id': ['S1'], 'benchmark_form': [1],
                           'benchmark_form_label': ['类型']})
        out = bu.reorder_summary_columns(df)
        assert list(out.columns) == ['sub_id', 'benchmark_form', 'benchmark_form_label']

    def test_order_constant(self):
        """表结构顺序常量首尾字段"""
        assert bu.SUMMARY_TABLE_COLUMN_ORDER[0] == 'id'
        assert bu.SUMMARY_TABLE_COLUMN_ORDER[-1] == 'update_time'
        # 下限/中枢/上限/公式在顺序中相邻且为强制字段位置
        idx_min = bu.SUMMARY_TABLE_COLUMN_ORDER.index('benchmark_min')
        idx_mid = bu.SUMMARY_TABLE_COLUMN_ORDER.index('benchmark_middle')
        idx_max = bu.SUMMARY_TABLE_COLUMN_ORDER.index('benchmark_max')
        idx_con = bu.SUMMARY_TABLE_COLUMN_ORDER.index('conclusion')
        assert idx_min < idx_mid < idx_max < idx_con


# ============================================================
# 9. 需求主题归属判定（v1.4 新增）
# ============================================================

class TestBenchmarkRequirementScope:
    def test_only_benchmark_defaults_to_benchmark_topic(self):
        """仅提到业绩比较基准（未涉及净值指标计算）→ 默认产品层面数据，进入业绩比较基准业务主题"""
        info = bu.infer_benchmark_requirement_scope('导出2026年6月底全市场存续产品的业绩比较基准')
        assert info['mentions_benchmark'] is True
        assert info['mentions_net_value_metric'] is False
        assert info['scope'] == bu.SCOPE_BENCHMARK_TOPIC
        assert info['default_product_level'] is True
        assert info['confirmations_needed'] == []

    def test_both_benchmark_and_metric_need_two_confirmations(self):
        """同时提到业绩比较基准与净值指标计算内容 → 双主题，需确认两个内容"""
        info = bu.infer_benchmark_requirement_scope(
            '导出建信理财产品相关指标（年化收益率、最大回撤）与业绩比较基准下限的差异')
        assert info['mentions_benchmark'] is True
        assert info['mentions_net_value_metric'] is True
        assert info['scope'] == bu.SCOPE_BOTH
        assert info['default_product_level'] is False
        assert len(info['confirmations_needed']) == 2
        assert '产品级业绩比较基准内容' in info['confirmations_needed'][0]
        assert '业绩比较基准的表现' in info['confirmations_needed'][1]

    def test_no_benchmark_keyword_scope_none(self):
        """未提到业绩比较基准 → 判定不适用"""
        info = bu.infer_benchmark_requirement_scope('导出招银理财产品的基本信息')
        assert info['mentions_benchmark'] is False
        assert info['scope'] == bu.SCOPE_NONE
        assert info['default_product_level'] is False
        assert info['confirmations_needed'] == []

    def test_metric_keyword_triggers_both(self):
        """净值指标计算关键词（如偏离度/净值计算指标）命中即视为双主题"""
        info = bu.infer_benchmark_requirement_scope('导出净值计算指标的业绩比较基准偏离度')
        assert info['mentions_net_value_metric'] is True
        assert info['scope'] == bu.SCOPE_BOTH


# ============================================================
# 11. 中枢兜底（K9′，benchmark_utils v1.7 新增）
# ============================================================

class TestBenchmarkMiddle(unittest.TestCase):

    def test_compute_normal(self):
        self.assertEqual(bu.compute_benchmark_middle(1.30, 1.90), 1.60)
        self.assertEqual(bu.compute_benchmark_middle('1.0', '2.0'), 1.5)

    def test_compute_missing_side(self):
        self.assertIsNone(bu.compute_benchmark_middle(None, 1.90))
        self.assertIsNone(bu.compute_benchmark_middle(1.30, None))
        self.assertIsNone(bu.compute_benchmark_middle('', '2.0'))
        self.assertIsNone(bu.compute_benchmark_middle('abc', '2.0'))

    def test_fill_benchmark_middle(self):
        df = pd.DataFrame({
            '业绩比较基准下限（%）': [1.30, None, 2.0],
            '业绩比较基准上限（%）': [1.90, None, 3.0],
            '业绩比较基准中枢（%）': [None, None, 2.5],
        })
        out, info = bu.fill_benchmark_middle(df)
        self.assertEqual(out.iloc[0]['业绩比较基准中枢（%）'], 1.60)   # 空 → 均值
        self.assertTrue(pd.isna(out.iloc[1]['业绩比较基准中枢（%）']))  # 两限皆空 → 不动
        self.assertEqual(out.iloc[2]['业绩比较基准中枢（%）'], 2.5)    # 已正确 → 不动
        self.assertEqual(info['filled'], 1)
        self.assertEqual(info['skipped_no_bounds'], 1)

    def test_fill_no_columns(self):
        out, info = bu.fill_benchmark_middle(pd.DataFrame({'x': [1]}))
        self.assertTrue(info['no_columns'])


class TestR089MiddleFilled(unittest.TestCase):

    def _run(self, df):
        from check_rules.base_rule import CheckContext
        from check_rules.benchmark_rules import check_benchmark_middle_filled
        return check_benchmark_middle_filled(df, CheckContext(product_scope={}))

    def test_middle_empty_fails(self):
        df = pd.DataFrame({
            '业绩比较基准下限（%）': [1.30, None],
            '业绩比较基准上限（%）': [1.90, None],
            '业绩比较基准中枢（%）': [None, None],
        })
        result = self._run(df)
        self.assertFalse(result.passed)               # 第 1 行有上下限但中枢为空
        self.assertEqual(result.anomalies[0].rule_id, 'R089')
        self.assertEqual(result.summary['skipped_no_bounds'], 1)   # 第 2 行无上下限 → 跳过

    def test_middle_mismatch_fails(self):
        df = pd.DataFrame({
            '业绩比较基准下限（%）': [1.30],
            '业绩比较基准上限（%）': [1.90],
            '业绩比较基准中枢（%）': [1.50],          # 应为 1.60
        })
        result = self._run(df)
        self.assertFalse(result.passed)

    def test_middle_correct_passes(self):
        df = pd.DataFrame({
            '业绩比较基准下限（%）': [1.30, None],
            '业绩比较基准上限（%）': [1.90, None],
            '业绩比较基准中枢（%）': [1.60, None],
        })
        result = self._run(df)
        self.assertTrue(result.passed)

    def test_missing_columns_not_applicable(self):
        result = self._run(pd.DataFrame({'foo': [1]}))
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('not_applicable'))


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))
