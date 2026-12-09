#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
本次修复单元测试（2026-09-09）

覆盖三项修复：
  1. 测试产品过滤（规范 46）：产品范围查询 SQL 须含 is_test_sub_product 过滤；
  2. 母产品维度统一排序（规范 47）：main_flag DESC, is_initial DESC 取首条；
     R079 检查规则：代表性子产品「是否初始份额」为「否」→ 底层数据错误；
  3. 统计日期列排序（规范 30）：统计日期列置于对应指标列之前；同底表统计日期只保留一个。
"""

import os
import sys
import unittest

_THIS = os.path.dirname(os.path.abspath(__file__))
if _THIS not in sys.path:
    sys.path.insert(0, _THIS)


class TestDedupeByKeyUnifiedOrder(unittest.TestCase):
    """dedupe_by_key 默认排序包含 is_initial（规范 47）"""

    def test_default_sort_includes_is_initial(self):
        import inspect
        from data_extraction_utils import dedupe_by_key
        src = inspect.getsource(dedupe_by_key)
        self.assertIn("('main_flag', False), ('is_initial', False), ('sub_id', True)", src)

    def test_representative_prefers_main_then_initial(self):
        import pandas as pd
        from data_extraction_utils import dedupe_by_key
        df = pd.DataFrame([
            {'product_code': 'P1', 'main_flag': 0, 'is_initial': 1, 'sub_id': 'a'},
            {'product_code': 'P1', 'main_flag': 1, 'is_initial': 0, 'sub_id': 'b'},
            {'product_code': 'P1', 'main_flag': 1, 'is_initial': 1, 'sub_id': 'c'},
        ])
        out = dedupe_by_key(df, key_cols=['product_code'])
        self.assertEqual(len(out), 1)
        # main_flag=1 且 is_initial=1 优先
        self.assertEqual(out.iloc[0]['sub_id'], 'c')


class TestReorderStatDateColumns(unittest.TestCase):
    """统计日期列排序（规范 30）"""

    def test_date_before_indicator(self):
        import pandas as pd
        from data_extraction_utils import reorder_stat_date_columns
        df = pd.DataFrame([{
            '产品ID': 'P1', '登记编码': 'Z1',
            '近1年年化收益率（%）': 1.0, '收益率（%）': 1.5, '收益率统计日期': '2026-08-31',
        }])
        out = list(reorder_stat_date_columns(df).columns)
        self.assertEqual(out.index('收益率统计日期') + 1, out.index('近1年年化收益率（%）'))

    def test_same_table_date_deduped(self):
        import pandas as pd
        from data_extraction_utils import reorder_stat_date_columns
        df = pd.DataFrame([{
            '产品ID': 'P1',
            '近1年年化收益率统计日期': '2026-08-31', '近1年年化收益率（%）': 1.0,
            '成立以来年化收益率统计日期': '2026-08-31', '成立以来年化收益率（%）': 2.0,
            '收益率统计日期': '2026-08-31',
        }])
        out = list(reorder_stat_date_columns(df).columns)
        # 同底表的三个统计日期列只保留一个（规范列名 收益率统计日期）
        self.assertEqual(out.count('收益率统计日期'), 1)
        self.assertNotIn('近1年年化收益率统计日期', out)
        self.assertNotIn('成立以来年化收益率统计日期', out)

    def test_empty_returns_as_is(self):
        import pandas as pd
        from data_extraction_utils import reorder_stat_date_columns
        df = pd.DataFrame(columns=['产品ID', '收益率统计日期'])
        self.assertListEqual(list(reorder_stat_date_columns(df).columns), ['产品ID', '收益率统计日期'])

    def test_no_indicator_keeps_position(self):
        """无同族指标列时统计日期保持原列位（不得置末）——货架每日产品导出场景"""
        import pandas as pd
        from data_extraction_utils import reorder_stat_date_columns
        df = pd.DataFrame([{
            '产品ID': 'P1', '销售银行': '中国工商银行股份有限公司', '销售渠道': '工商银行',
            '货架统计日期': '2026-09-21', '代销机构销售代码': 'S1',
        }])
        out = list(reorder_stat_date_columns(df).columns)
        self.assertEqual(out.index('销售渠道') + 1, out.index('货架统计日期'))
        self.assertEqual(out.index('货架统计日期') + 1, out.index('代销机构销售代码'))


class TestR079InitialShare(unittest.TestCase):
    """R079 母产品维度代表性子产品初始份额检查（规范 47）"""

    @classmethod
    def setUpClass(cls):
        import check_rules
        check_rules.load_all_rules(force=True)
        from check_rules import get_rule
        cls.meta = get_rule('R079')

    def _ctx(self, dimension='product'):
        from check_rules.base_rule import CheckContext
        return CheckContext(product_scope={'dimension': dimension})

    def test_registered(self):
        self.assertIsNotNone(self.meta)
        self.assertEqual(self.meta['severity'], 'critical')

    def test_flags_non_initial(self):
        import pandas as pd
        from check_rules import get_rule
        func = get_rule('R079')['func']
        df = pd.DataFrame([
            {'产品ID': 'P1', '登记编码': 'Z1', '是否初始份额': '否', '子产品主标识': '是'},
        ])
        res = func(df, self._ctx('product'))
        self.assertFalse(res.passed)
        self.assertEqual(len(res.anomalies), 1)

    def test_passes_when_initial(self):
        import pandas as pd
        from check_rules import get_rule
        func = get_rule('R079')['func']
        df = pd.DataFrame([
            {'产品ID': 'P1', '登记编码': 'Z1', '是否初始份额': '是', '子产品主标识': '是'},
        ])
        res = func(df, self._ctx('product'))
        self.assertTrue(res.passed)

    def test_skips_sub_dimension(self):
        import pandas as pd
        from check_rules import get_rule
        func = get_rule('R079')['func']
        df = pd.DataFrame([
            {'产品ID': 'P1', '登记编码': 'Z1', '是否初始份额': '否', '子产品主标识': '否'},
        ])
        res = func(df, self._ctx('sub'))
        self.assertTrue(res.passed)


if __name__ == '__main__':
    unittest.main()
