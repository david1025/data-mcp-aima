#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.6 成立情况主题单元测试"""
import importlib.util
import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

_ESTABLISHMENT_FILE = _SCRIPT_DIR / 'export_establishment_situation.py'
_ESTABLISHMENT_SPEC = importlib.util.spec_from_file_location(
    'export_establishment_situation',
    _ESTABLISHMENT_FILE,
)
if _ESTABLISHMENT_SPEC is None or _ESTABLISHMENT_SPEC.loader is None:
    raise ImportError(f'无法加载 export_establishment_situation: {_ESTABLISHMENT_FILE}')
_ESTABLISHMENT_MODULE = sys.modules.get('export_establishment_situation')
if _ESTABLISHMENT_MODULE is None:
    _ESTABLISHMENT_MODULE = importlib.util.module_from_spec(_ESTABLISHMENT_SPEC)
    sys.modules['export_establishment_situation'] = _ESTABLISHMENT_MODULE
    _ESTABLISHMENT_SPEC.loader.exec_module(_ESTABLISHMENT_MODULE)

import export_confirmation as ec
import check_rules
from check_rules.base_rule import CheckContext


class TestEstablishSituationConstants(unittest.TestCase):
    """成立情况主题常量测试"""

    def test_constants_defined(self):
        """成立类型和产品维度常量已定义"""
        self.assertEqual(ec.ESTABLISH_SITUATION_TYPE_POINT, 'point')
        self.assertEqual(ec.ESTABLISH_SITUATION_TYPE_RANGE, 'range')
        self.assertEqual(ec.ESTABLISH_SITUATION_DIM_PRODUCT, 'product')
        self.assertEqual(ec.ESTABLISH_SITUATION_DIM_SUB, 'sub')
        self.assertEqual(ec.ESTABLISH_SITUATION_DIM_BOTH, 'both')
        self.assertEqual(ec.EXCLUDED_RAISING_STATEMENT, 5)


class TestDedupeMotherProduct(unittest.TestCase):
    """母产品维度代表性子产品去重测试（规范 47：main_flag DESC, is_initial DESC 取首条）"""

    def _df(self, rows):
        import pandas as pd
        return pd.DataFrame(rows)

    def test_prefers_initial_share_within_same_product(self):
        """同一母产品下，取 is_initial=1（初始份额）的子产品为代表"""
        import pandas as pd
        df = self._df([
            {'产品ID': 'P1', '发行机构销售代码': 'A', '是否初始份额': '否', '子产品主标识': '是', '风险等级': 3, '最短持有期限（天）': 90},
            {'产品ID': 'P1', '发行机构销售代码': 'B', '是否初始份额': '是', '子产品主标识': '是', '风险等级': 2, '最短持有期限（天）': 148},
        ])
        out = _ESTABLISHMENT_MODULE.dedupe_mother_product(df)
        self.assertEqual(len(out), 1)
        self.assertEqual(out.iloc[0]['是否初始份额'], '是')
        self.assertEqual(out.iloc[0]['最短持有期限（天）'], 148)

    def test_prefers_main_flag_when_is_initial_tie(self):
        """is_initial 相同（均非初始）时，取 main_flag=1（主份额）为代表"""
        df = self._df([
            {'产品ID': 'P1', '是否初始份额': '否', '子产品主标识': '否'},
            {'产品ID': 'P1', '是否初始份额': '否', '子产品主标识': '是'},
        ])
        out = _ESTABLISHMENT_MODULE.dedupe_mother_product(df)
        self.assertEqual(len(out), 1)
        self.assertEqual(out.iloc[0]['子产品主标识'], '是')

    def test_one_row_per_product(self):
        """多母产品各自保留一条代表性子产品"""
        df = self._df([
            {'产品ID': 'P1', '是否初始份额': '是', '子产品主标识': '是'},
            {'产品ID': 'P1', '是否初始份额': '否', '子产品主标识': '否'},
            {'产品ID': 'P2', '是否初始份额': '是', '子产品主标识': '是'},
        ])
        out = _ESTABLISHMENT_MODULE.dedupe_mother_product(df)
        self.assertEqual(len(out), 2)
        self.assertEqual(set(out['产品ID']), {'P1', 'P2'})

    def test_empty_and_no_product_id(self):
        """空 DataFrame 与无产品ID 列的容错"""
        import pandas as pd
        self.assertTrue(_ESTABLISHMENT_MODULE.dedupe_mother_product(pd.DataFrame()).empty)
        df = pd.DataFrame([{'A': 1}, {'A': 2}])
        out = _ESTABLISHMENT_MODULE.dedupe_mother_product(df)
        self.assertEqual(len(out), 2)


class TestEstablishSituationConfirm(unittest.TestCase):
    """成立情况确认函数测试"""

    def test_get_default_config(self):
        """默认配置正确性"""
        config = ec.get_establish_situation_default_config()
        self.assertEqual(config['establish_situation_type'], 'range')
        self.assertEqual(config['establish_situation_dim'], 'sub')
        self.assertEqual(config['establish_situation_start_date'], '2026-07-01')
        self.assertEqual(config['establish_situation_end_date'], '2026-07-31')

    def test_get_default_config_custom(self):
        """自定义配置正确性"""
        config = ec.get_establish_situation_default_config(
            establish_type='point',
            product_dimension='both',
            start_date='2026-06-01',
            end_date='2026-06-30',
            org_ids=[490, 510],
        )
        self.assertEqual(config['establish_situation_type'], 'point')
        self.assertEqual(config['establish_situation_dim'], 'both')
        self.assertEqual(config['establish_situation_start_date'], '2026-06-01')
        self.assertEqual(config['establish_situation_end_date'], '2026-06-30')
        self.assertEqual(config['establish_situation_org_ids'], [490, 510])


class TestValidateRaisingStatement(unittest.TestCase):
    """实际募集情况说明校验测试"""

    def test_validate_empty_dataframe(self):
        """空 DataFrame 应通过"""
        import pandas as pd
        df = pd.DataFrame()
        result = ec.validate_raising_statement_not_5(df)
        self.assertTrue(result['passed'])

    def test_validate_no_5(self):
        """全部 ≠ 5 应通过"""
        import pandas as pd
        df = pd.DataFrame({'实际募集情况说明': [1, 2, 3, 4]})
        result = ec.validate_raising_statement_not_5(df, raise_field='实际募集情况说明')
        self.assertTrue(result['passed'])
        self.assertEqual(result['included_count'], 4)
        self.assertEqual(result['excluded_count'], 0)

    def test_validate_with_5(self):
        """包含 5 应被排除"""
        import pandas as pd
        df = pd.DataFrame({'实际募集情况说明': [1, 5, 3, 5]})
        result = ec.validate_raising_statement_not_5(df, raise_field='实际募集情况说明')
        self.assertTrue(result['passed'])
        self.assertEqual(result['included_count'], 2)
        self.assertEqual(result['excluded_count'], 2)

    def test_validate_with_null(self):
        """NULL 应被排除"""
        import pandas as pd
        df = pd.DataFrame({'实际募集情况说明': [1, None, 3, None]})
        result = ec.validate_raising_statement_not_5(df, raise_field='实际募集情况说明')
        self.assertTrue(result['passed'])
        self.assertEqual(result['included_count'], 2)
        self.assertEqual(result['excluded_count'], 2)

    def test_validate_english_field(self):
        """英文字段名兼容"""
        import pandas as pd
        df = pd.DataFrame({'actual_raising_statement': [1, 5, 3]})
        result = ec.validate_raising_statement_not_5(df, raise_field='actual_raising_statement')
        self.assertTrue(result['passed'])
        self.assertEqual(result['included_count'], 2)
        self.assertEqual(result['excluded_count'], 1)


class TestConvertRaisingAmount(unittest.TestCase):
    """募集规模单位转换测试"""

    def test_convert_amount_to_wan(self):
        """元 → 万元转换"""
        import pandas as pd
        df = pd.DataFrame({'actual_raising_amount': [10000, 100000, 1234567]})
        df = ec.convert_raising_amount_to_wan(df, 'actual_raising_amount', '实际募集规模（万元）')
        self.assertEqual(df['实际募集规模（万元）'].iloc[0], 1.0)
        self.assertEqual(df['实际募集规模（万元）'].iloc[1], 10.0)
        self.assertEqual(df['实际募集规模（万元）'].iloc[2], 123.4567)

    def test_convert_missing_field(self):
        """字段缺失时不报错"""
        import pandas as pd
        df = pd.DataFrame({'other_field': [1, 2, 3]})
        result = ec.convert_raising_amount_to_wan(df, 'nonexistent_field', '实际募集规模（万元）')
        self.assertNotIn('实际募集规模（万元）', result.columns)


class TestMixedDimensionFields(unittest.TestCase):
    """混合维度字段命名规范测试"""

    def test_mixed_dim_field_names(self):
        """混合维度使用 4 字段命名（v2.1.16：募集规模字段带"（万元）"单位）"""
        from export_establishment_situation import get_field_order, MIXED_DIM_FIELDS

        order = get_field_order('both')
        # 4 字段必须存在
        self.assertIn('母产品实际募集规模（万元）', order)
        self.assertIn('母产品实际募集情况说明', order)
        self.assertIn('子产品实际募集规模（万元）', order)
        self.assertIn('子产品实际募集情况说明', order)

    def test_no_duplicate_field_names(self):
        """混合维度字段名不重复"""
        from export_establishment_situation import MIXED_DIM_FIELDS
        self.assertEqual(len(MIXED_DIM_FIELDS), len(set(MIXED_DIM_FIELDS)),
                         '混合维度字段名有重复')


class TestDimensionFieldsCompliance(unittest.TestCase):
    """维度字段数量合规性测试（v2.1.6 依据数据提取规范）"""

    def test_mother_product_field_count(self):
        """母产品维度字段数量 = 18（不含 实际募集规模）"""
        from export_establishment_situation import MOTHER_PRODUCT_FIELDS
        # 18 个基础字段 + 1 个"实际募集规模（万元）" = 19 个
        # 其中基础字段 18 个不含"发行机构销售代码"（应忽略）
        basic_fields = [f for f in MOTHER_PRODUCT_FIELDS if f != '实际募集规模（万元）']
        self.assertEqual(len(basic_fields), 18,
                         f'母产品维度基础字段应为 18 个，实际 {len(basic_fields)} 个')
        # 关键检查：不含"发行机构销售代码"（数据提取规范 § 0 规范 2 应忽略）
        self.assertNotIn('发行机构销售代码', basic_fields)
        # 关键检查：含"子产品主标识"（数据提取规范 § 0 规范 2 保留）
        self.assertIn('子产品主标识', basic_fields)

    def test_sub_product_field_count(self):
        """子产品维度字段数量 = 21（20 默认 + 1 实际募集情况说明）"""
        from export_establishment_situation import SUB_PRODUCT_FIELDS
        # 21 个基础字段 + 1 个"实际募集规模（万元）" = 22 个
        basic_fields = [f for f in SUB_PRODUCT_FIELDS if f != '实际募集规模（万元）']
        self.assertEqual(len(basic_fields), 21,
                         f'子产品维度基础字段应为 21 个，实际 {len(basic_fields)} 个')
        # 关键检查：含"实际募集情况说明"（v4.5 扩展）
        self.assertIn('实际募集情况说明', basic_fields)

    def test_mixed_dim_field_count(self):
        """混合维度字段数量 = 21 个基础 + 3 个扩展 = 24 个（v2.1.16 去重修复）"""
        from export_establishment_situation import MIXED_DIM_FIELDS
        # 21 个基础（子产品维度）+ 3 个扩展（母产品 2 + 子产品 2 - 去重"实际募集情况说明"后净增 3） = 24 个
        self.assertEqual(len(MIXED_DIM_FIELDS), 24,
                         f'混合维度字段应为 24 个，实际 {len(MIXED_DIM_FIELDS)} 个')

    def test_mother_product_excludes_sub_only_fields(self):
        """母产品维度排除子产品特有字段（依据 DIMENSION_FIELD_RULES）"""
        from export_establishment_situation import MOTHER_PRODUCT_FIELDS
        sub_only_fields = ['子产品ID', '发行机构销售代码', '子产品名称']
        for f in sub_only_fields:
            self.assertNotIn(f, MOTHER_PRODUCT_FIELDS,
                             f'母产品维度应排除 {f}（数据提取规范 § 0 规范 2）')


class TestEstablishSituationCheckRules(unittest.TestCase):
    """成立情况检查规则测试"""

    def test_R048_registered(self):
        """R048 实际募集情况说明 ≠ 5 已注册"""
        rule = check_rules.get_rule('R048')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'critical')

    def test_R048_5_caught(self):
        """R048 拦截 = 5"""
        import pandas as pd
        rule = check_rules.get_rule('R048')
        df = pd.DataFrame({'实际募集情况说明': [1, 5, 3, 5]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 2)  # 2 条 = 5

    def test_R048_english_field(self):
        """R048 兼容英文字段"""
        import pandas as pd
        rule = check_rules.get_rule('R048')
        df = pd.DataFrame({'actual_raising_statement': [1, 5, 3]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R049_registered(self):
        """R049 成立日期合理性已注册"""
        rule = check_rules.get_rule('R049')
        self.assertIsNotNone(rule)
        self.assertEqual(rule['severity'], 'medium')

    def test_R049_future_date_caught(self):
        """R049 拦截未来日期"""
        import pandas as pd
        rule = check_rules.get_rule('R049')
        future = (datetime.now() + timedelta(days=10)).strftime('%Y-%m-%d')
        df = pd.DataFrame({'产品实际成立日期': [future, '2026-01-01']})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R050_registered(self):
        """R050 募集规模合理性已注册"""
        rule = check_rules.get_rule('R050')
        self.assertIsNotNone(rule)

    def test_R050_negative_caught(self):
        """R050 拦截负数"""
        import pandas as pd
        rule = check_rules.get_rule('R050')
        df = pd.DataFrame({'实际募集规模（万元）': [100.0, -50.0, 200.0]})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 1)

    def test_R051_registered(self):
        """R051 单位转换正确性已注册"""
        rule = check_rules.get_rule('R051')
        self.assertIsNotNone(rule)

    def test_R051_correct_conversion_passes(self):
        """R051 通过正确转换"""
        import pandas as pd
        rule = check_rules.get_rule('R051')
        df = pd.DataFrame({
            'actual_raising_amount_wan': [1.0, 10.0, 100.0],
            'actual_raising_amount': [10000.0, 100000.0, 1000000.0],
        })
        # 由于字段名映射：实际募集规模（万元）vs actual_raising_amount_wan
        df = df.rename(columns={'actual_raising_amount_wan': '实际募集规模（万元）'})
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 0)

    def test_R051_incorrect_conversion_caught(self):
        """R051 拦截错误转换"""
        import pandas as pd
        rule = check_rules.get_rule('R051')
        df = pd.DataFrame({
            '实际募集规模（万元）': [10.0, 20.0],  # 错误：10000 元 ≠ 10 万元
            'actual_raising_amount': [10000.0, 10000.0],
        })
        ctx = CheckContext()
        result = rule['func'](df, ctx)
        self.assertEqual(len(result.anomalies), 2)


class TestEstablishSituationIntegration(unittest.TestCase):
    """集成测试"""

    def test_workflow(self):
        """完整流程：确认 → 校验 → 转换"""
        import pandas as pd
        df = pd.DataFrame({
            'actual_raising_statement': [1, 5, 3, None],
            'actual_raising_amount': [10000, 50000, 100000, 0],
        })

        # 1. 校验 ≠ 5
        result = ec.validate_raising_statement_not_5(df, raise_field='actual_raising_statement')
        self.assertEqual(result['included_count'], 2)

        # 2. 转换元 → 万元
        df = ec.convert_raising_amount_to_wan(df, 'actual_raising_amount', '实际募集规模（万元）')
        self.assertIn('实际募集规模（万元）', df.columns)

        # 3. 字段顺序
        from export_establishment_situation import get_field_order
        order = get_field_order('sub')
        self.assertIn('实际募集规模（万元）', order)


if __name__ == '__main__':
    unittest.main()
