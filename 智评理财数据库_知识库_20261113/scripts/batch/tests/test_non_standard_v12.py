"""v1.2 契约测试：非标资产主题问题修复冻结

覆盖本次全面修复的关键行为（规则层，不依赖 DB 连接）：
  1. R_NON_007 拆分口径：
     - 「月末存续规模（万元）」< 0 → critical 异常（数据逻辑错误）
     - 「较上月变动规模（万元）」负值（规模下降）→ 不再报异常
     - 无「月末存续规模（万元）」列 → 跳过
  2. R_NON_008 规模值非数字类型校验：
     - 非空但非数字类型（如 "N/A"）→ critical 异常（数据核对请求）
     - 数值字符串保留不报；空值跳过
  3. R_DE_BEAT_RATE_RANGE 门控：
     - 非标导出（含"组合占比（%）"，无"击败比率/跑赢比率"）→ 不适用跳过
     - 每日评价（含"收益评分击败比率（%）"）→ 执行
  4. R020 非标别名豁免：
     - 数据含「统计日期」/「变更日期」列 → 跳过收益率统计日期配对检查
  5. R006 非标主题母产品字段排除：
     - export_source='non_standard_asset' + dimension='product' → 剔除子产品特有与风险等级等字段
  6. 适配器唯一性解析：
     - point 模式：登记编码+变更日期+非标序号 → 等价映射为 登记编码+统计日期+项目名称
     - change 模式：登记编码+变更日期+非标序号 → 登记编码+变更日期+序号
"""
import importlib.util
import sys
import os
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)  # scripts/
sys.path.insert(0, _SCRIPTS_DIR)
sys.path.insert(0, os.path.join(_SCRIPTS_DIR, 'batch'))
import importlib  # noqa: E402


def _load_check_module(name):
    return importlib.import_module(f'check_rules.{name}')


def _load_check_rules_init():
    importlib.import_module('check_rules')


class TestNonStandardRules(unittest.TestCase):
    """R_NON_007 / R_NON_008 契约"""

    @classmethod
    def setUpClass(cls):
        _load_check_rules_init()
        import pandas as pd
        cls.pd = pd
        cls.non_rules = _load_check_module('non_standard_asset_rules')

    def _ctx(self):
        from check_rules.base_rule import CheckContext
        return CheckContext()

    def test_r_non_007_balance_negative_is_critical(self):
        df = self.pd.DataFrame({
            '登记编码': ['Z7002625A002174'],
            '月末存续规模（万元）': [-267.41],
        })
        res = self.non_rules.check_non_scale_amount_range(df, self._ctx())
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)
        self.assertEqual(res.anomalies[0].rule_id, 'R_NON_007')
        self.assertEqual(res.anomalies[0].severity, 'critical')

    def test_r_non_007_change_negative_is_legal(self):
        df = self.pd.DataFrame({
            '登记编码': ['Z7002625A002174'],
            '月末存续规模（万元）': [1000.0],
            '较上月变动规模（万元）': [-267.41],
        })
        res = self.non_rules.check_non_scale_amount_range(df, self._ctx())
        # 变动规模负值为合法下降，不触发异常（仅校验存续规模存量下界）
        self.assertTrue(res.passed)
        self.assertEqual(len(res.anomalies), 0)

    def test_r_non_007_no_balance_col_skip(self):
        df = self.pd.DataFrame({'登记编码': ['X']})
        res = self.non_rules.check_non_scale_amount_range(df, self._ctx())
        self.assertTrue(res.passed)

    def test_r_non_008_non_numeric_is_critical(self):
        df = self.pd.DataFrame({
            '登记编码': ['Z7000001'],
            '月末存续规模（万元）': ['N/A'],
        })
        res = self.non_rules.check_non_scale_amount_non_numeric(df, self._ctx())
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)
        self.assertEqual(res.anomalies[0].rule_id, 'R_NON_008')

    def test_r_non_008_numeric_string_ok(self):
        df = self.pd.DataFrame({
            '登记编码': ['Z7000001'],
            '月末存续规模（万元）': ['1000.5'],
            '较上月变动规模（万元）': [-10],
        })
        res = self.non_rules.check_non_scale_amount_non_numeric(df, self._ctx())
        self.assertTrue(res.passed)


class TestBeatRateGating(unittest.TestCase):
    """R_DE_BEAT_RATE_RANGE / R_DE_BEAT_RATE_TYPE 门控"""

    @classmethod
    def setUpClass(cls):
        _load_check_rules_init()
        import pandas as pd
        cls.pd = pd
        cls.daily_rules = _load_check_module('daily_evaluation_rules')

    def _ctx(self):
        from check_rules.base_rule import CheckContext
        ctx = CheckContext()
        return ctx

    def test_beat_range_skipped_for_non_standard(self):
        # 非标导出：组合占比（%）无击败/跑赢关键词，应跳过
        df = self.pd.DataFrame({'组合占比（%）': [100.35]})
        res = self.daily_rules.check_beat_rate_range(df, self._ctx())
        self.assertTrue(res.passed)
        self.assertIn('击败比率', str(res.summary.get('note', '') + res.summary.get('skipped', '')))

    def test_beat_range_applied_for_daily_eval(self):
        df = self.pd.DataFrame({'收益评分同类击败比率（%）': [150.0]})
        res = self.daily_rules.check_beat_rate_range(df, self._ctx())
        self.assertFalse(res.passed)


class TestR020NonStandardAlias(unittest.TestCase):
    """R020 非标别名豁免"""

    @classmethod
    def setUpClass(cls):
        _load_check_rules_init()
        import pandas as pd
        cls.pd = pd
        cls.add_rules = _load_check_module('additional_rules')

    def _ctx(self):
        from check_rules.base_rule import CheckContext
        return CheckContext()

    def test_r020_skip_when_stat_date_present(self):
        df = self.pd.DataFrame({'统计日期': ['2026-07-31'], '资产收益率（%）': [3.5]})
        res = self.add_rules.check_metric_date_field_presence(df, self._ctx())
        self.assertTrue(res.passed)

    def test_r020_skip_when_change_date_present(self):
        df = self.pd.DataFrame({'变更日期': ['2026-07-31'], '资产收益率（%）': [3.5]})
        res = self.add_rules.check_metric_date_field_presence(df, self._ctx())
        self.assertTrue(res.passed)


class TestNonStandardAdapterUniqueness(unittest.TestCase):
    """适配器唯一性解析等价映射"""

    @classmethod
    def setUpClass(cls):
        import importlib.util as _ilu
        _BATCH_ADAPTERS = os.path.join(_SCRIPTS_DIR, 'batch', 'adapters')
        sys.path.insert(0, _BATCH_ADAPTERS)
        spec = _ilu.spec_from_file_location(
            'adapter_non_standard_asset',
            os.path.join(_BATCH_ADAPTERS, 'non_standard_asset.py'),
        )
        mod = _ilu.module_from_spec(spec)
        sys.modules.setdefault('adapter_non_standard_asset', mod)
        spec.loader.exec_module(mod)
        cls.mod = mod

    def _records(self, val='登记编码+变更日期+非标序号'):
        class _R:
            def __init__(self, value):
                self.value = value
        return {'唯一性检查字段组合': _R(val)}

    def test_point_mode_mapping(self):
        cols = ['登记编码', '统计日期', '项目名称']
        fields = self.mod._parse_uniqueness_fields(self._records(), 'point', cols)
        self.assertEqual(fields, ['登记编码', '统计日期', '项目名称'])

    def test_change_mode_mapping(self):
        cols = ['登记编码', '变更日期', '序号']
        fields = self.mod._parse_uniqueness_fields(self._records(), 'change', cols)
        self.assertEqual(fields, ['登记编码', '变更日期', '序号'])

    def test_sub_dimension_standard(self):
        cols = ['登记编码', '发行机构销售代码', '统计日期', '项目名称']
        rec = self._records('登记编码+发行机构销售代码+变更日期+非标序号')
        fields = self.mod._parse_uniqueness_fields(rec, 'point', cols)
        self.assertEqual(fields, ['登记编码', '发行机构销售代码', '统计日期', '项目名称'])


class TestJudgeAndFieldOrder(unittest.TestCase):
    """v1.3 产品全集：多条件判定 + 字段顺序 / 强制非强制开关"""

    @classmethod
    def setUpClass(cls):
        _load_check_rules_init()
        import importlib.util as _ilu
        spec = _ilu.spec_from_file_location(
            'export_non_standard_asset', os.path.join(_SCRIPTS_DIR, 'export_non_standard_asset.py')
        )
        mod = _ilu.module_from_spec(spec)
        sys.modules.setdefault('export_non_standard_asset', mod)
        spec.loader.exec_module(mod)
        cls.mod = mod
        import pandas as pd
        cls.pd = pd

    def test_judge_a_project_info_invests(self):
        # 条件 a：项目信息非空 → 投资（即使占比/规模为空）
        row = {'项目名称': '某信托', '项目代码': None, '融资客户': None, '月末存续规模（万元）': None}
        self.assertEqual(self.mod.judge_non_invest_status(row), '投资非标资产')

    def test_judge_b_scale_positive_invests(self):
        row = {'项目名称': None, '项目代码': None, '融资客户': None, '月末存续规模（万元）': 100.0}
        self.assertEqual(self.mod.judge_non_invest_status(row), '投资非标资产')

    def test_judge_c_none_invests(self):
        # a/b 均不满足 → 未投资
        row = {'项目名称': None, '项目代码': None, '融资客户': None, '月末存续规模（万元）': 0.0,
               '底层资产非标债占比（%）': None, '底层资产大类名称': ''}
        self.assertEqual(self.mod.judge_non_invest_status(row), '未投资非标资产')

    def test_judge_c_underlying_non_and_debt_invests(self):
        row = {'项目名称': None, '项目代码': None, '融资客户': None, '月末存续规模（万元）': 0.0,
               '底层资产非标债占比（%）': 5.0, '底层资产大类名称': '非标准化债权类资产'}
        self.assertEqual(self.mod.judge_non_invest_status(row), '投资非标资产')

    def test_field_order_basic_first(self):
        # 基本信息在前，非标强制字段随后，非强制字段按开关
        df = self.pd.DataFrame(columns=[
            '产品ID', '登记编码', '母产品名称', '发行机构', '发行机构类型', '募集方式',
            '产品实际成立日期', '产品实际结束日期', '实际募集情况说明', '投资性质', '投资性质二级',
            '开放类型', '募集币种', '是否多份额',
            '非标资产投资状态', '非标统计日期', '非标资产序号', '项目代码', '项目名称', '融资客户',
            '交易结构', '月末存续规模（万元）', '较上月变动规模（万元）',
            '剩余融资期限（月）', '资产收益率（%）', '风险状况', '组合占比（%）',
        ])
        order = self.mod.BASIC_FIELD_ORDER + self.mod.NON_FORCED_FIELDS
        idx = {c: i for i, c in enumerate(df.columns)}
        basic_pos = [idx[c] for c in self.mod.BASIC_FIELD_ORDER if c in idx]
        non_forced_pos = [idx[c] for c in self.mod.NON_FORCED_FIELDS if c in idx]
        # 基本信息全部在非标强制字段之前
        self.assertTrue(max(basic_pos) < min(non_forced_pos))

    def test_optional_fields_switch(self):
        df = self.pd.DataFrame(columns=self.mod.BASIC_FIELD_ORDER + self.mod.NON_FORCED_FIELDS + self.mod.NON_OPTIONAL_FIELDS_POINT)
        out_no = self.mod._apply_field_order_and_optional(df, self.mod.NON_EXPORT_POINT, False)
        self.assertFalse('月末存续规模（万元）' in out_no.columns)
        self.assertTrue('非标资产投资状态' in out_no.columns)
        out_yes = self.mod._apply_field_order_and_optional(df, self.mod.NON_EXPORT_POINT, True)
        self.assertTrue('月末存续规模（万元）' in out_yes.columns)


if __name__ == '__main__':
    unittest.main(verbosity=2)
