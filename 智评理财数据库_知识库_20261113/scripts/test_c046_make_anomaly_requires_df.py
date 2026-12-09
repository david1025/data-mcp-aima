#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_c046_make_anomaly_requires_df.py

v2.1.42 契约测试：
  1. AnomalyRecord 必须包含 sales_code 字段（to_dict 输出「发行机构销售代码」）
  2. shelf_and_distributor_rules._make_anomaly 必须强制传 df=
  3. 传入 df 后，异常记录的 product_id/子产品ID/登记编码/发行机构销售代码/发行机构
     /母产品名称/子产品名称 都从行中正确提取
  4. R057 asset_amount_source 完整性规则：异常明细产品上下文齐全

依据：AI 导出任务执行流程指南 §2 Step 10「代码缺陷 → 修正对应主题导出代码或共享代码」
      + 「补契约测试：新增/更新 tests/test_cXXX_*.py 冻结修正行为」

执行：python scripts/test_c046_make_anomaly_requires_df.py
       或 pytest scripts/test_c046_make_anomaly_requires_df.py
"""
import os
import sys
import ast
import unittest
import importlib.util

import pandas as pd

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

from check_rules.base_rule import AnomalyRecord
from check_rules import shelf_and_distributor_rules as sdr


class TestAnomalyRecordSalesCode(unittest.TestCase):
    """AnomalyRecord 必须包含 sales_code 字段（to_dict 输出「发行机构销售代码」）"""

    def test_sales_code_default_empty(self):
        rec = AnomalyRecord()
        self.assertTrue(hasattr(rec, 'sales_code'))
        self.assertEqual(rec.sales_code, '')

    def test_to_dict_contains_sales_code(self):
        rec = AnomalyRecord(
            product_id='pid', sub_product_id='spid', register_code='Z700',
            sales_code='JD001', issuer='青银理财',
            product_name='母', sub_product_name='子',
        )
        d = rec.to_dict()
        self.assertIn('发行机构销售代码', d)
        self.assertEqual(d['发行机构销售代码'], 'JD001')


class TestMakeAnomalyRequiresDf(unittest.TestCase):
    """_make_anomaly 必须强制传 df=，从行中提取产品上下文"""

    def setUp(self):
        # 真实场景：3 行数据，每行带完整产品上下文
        self.df = pd.DataFrame([
            {
                '产品ID': 'pid-001', '子产品ID': 'spid-001',
                '登记编码': 'Z70001', '发行机构销售代码': 'JD001',
                '发行机构': '青银理财', '母产品名称': '母产品A',
                '子产品名称': '子产品A1',
            },
            {
                '产品ID': 'pid-002', '子产品ID': 'spid-002',
                '登记编码': 'Z70002', '发行机构销售代码': 'JD002',
                '发行机构': '宁银理财', '母产品名称': '母产品B',
                '子产品名称': '子产品B1',
            },
            {
                '产品ID': 'pid-003', '子产品ID': 'spid-003',
                '登记编码': 'Z70003', '发行机构销售代码': 'JD003',
                '发行机构': '杭银理财', '母产品名称': '母产品C',
                '子产品名称': '子产品C1',
            },
        ])
        self.df.index = [100, 200, 300]  # 自定义索引

    def test_make_anomaly_carries_real_product_context(self):
        """传入 df 时，product_id/sub_product_id/register_code/sales_code/issuer
        /product_name/sub_product_name 均来自对应行，而非行索引"""
        for idx, expected in zip(
            self.df.index,
            [
                ('pid-001', 'spid-001', 'Z70001', 'JD001', '青银理财', '母产品A', '子产品A1'),
                ('pid-002', 'spid-002', 'Z70002', 'JD002', '宁银理财', '母产品B', '子产品B1'),
                ('pid-003', 'spid-003', 'Z70003', 'JD003', '杭银理财', '母产品C', '子产品C1'),
            ],
        ):
            a = sdr._make_anomaly(
                idx=idx, field='存续规模来源', val=None, expected='非空',
                reason='test', rule_id='R057', severity='critical',
                df=self.df,
            )
            self.assertEqual(a.product_id, expected[0])
            self.assertEqual(a.sub_product_id, expected[1])
            self.assertEqual(a.register_code, expected[2])
            self.assertEqual(a.sales_code, expected[3])
            self.assertEqual(a.issuer, expected[4])
            self.assertEqual(a.product_name, expected[5])
            self.assertEqual(a.sub_product_name, expected[6])

    def test_make_anomaly_signature_requires_df(self):
        """_make_anomaly 签名 df 不再可选；缺失必抛 TypeError"""
        with self.assertRaises(TypeError):
            sdr._make_anomaly(
                idx=0, field='x', val=None, expected='非空',
                reason='r', rule_id='R057', severity='critical',
                # 故意不传 df=
            )


class TestR057CarriesProductContext(unittest.TestCase):
    """R057（asset_amount_source 完整性）异常记录必须带产品上下文"""

    def setUp(self):
        self.df = pd.DataFrame([
            {
                '产品ID': 'pid-A', '子产品ID': 'spid-A',
                '登记编码': 'Z700-A', '发行机构销售代码': 'JD-A',
                '发行机构': '杭银理财',
                '存续规模来源': None,  # 触发 R057
                '存续规模（万元）': 100.0,
            },
            {
                '产品ID': 'pid-B', '子产品ID': 'spid-B',
                '登记编码': 'Z700-B', '发行机构销售代码': 'JD-B',
                '发行机构': '苏银理财',
                '存续规模来源': '季度报告',  # 不触发
                '存续规模（万元）': 200.0,
            },
        ])
        self.ctx = type('Ctx', (), {'product_scope': {}})()

    def test_r057_anomaly_has_real_product_id(self):
        from check_rules.base_rule import CheckContext
        ctx = CheckContext()
        result = sdr.check_balance_source_completeness(self.df, ctx)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.anomalies), 1)
        a = result.anomalies[0]
        # 关键断言：异常记录必须带真实产品上下文，不是数字行号
        self.assertEqual(a.product_id, 'pid-A')
        self.assertEqual(a.sub_product_id, 'spid-A')
        self.assertEqual(a.register_code, 'Z700-A')
        self.assertEqual(a.sales_code, 'JD-A')
        self.assertEqual(a.issuer, '杭银理财')
        self.assertNotRegex(a.product_id, r'^\d+$')  # 不能是纯数字行号


class TestStaticAnalysisAllMakeAnomalyCallsCarryDf(unittest.TestCase):
    """静态扫描：shelf_and_distributor_rules.py 中所有 _make_anomaly 调用
    必须传 df= 关键词参数。回归防护。"""

    def test_all_calls_carry_df_kwarg(self):
        path = os.path.join(_SCRIPT_DIR, 'check_rules',
                            'shelf_and_distributor_rules.py')
        with open(path, 'r', encoding='utf-8') as f:
            src = f.read()
        tree = ast.parse(src)
        violations = []
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == '_make_anomaly'):
                kw_names = {kw.arg for kw in node.keywords}
                if 'df' not in kw_names:
                    violations.append(node.lineno)
        self.assertEqual(violations, [],
                         f'_make_anomaly 调用漏传 df= 的行号：{violations}')


if __name__ == '__main__':
    unittest.main(verbosity=2)