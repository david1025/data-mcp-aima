# -*- coding: utf-8 -*-
"""R080 源侧检查 SQL 采集与透传接线测试（2026-09-10 新增）

覆盖：
  1. mydb_module 执行 SQL 采集 API（start/stop/clear/get + 记录规则）；
  2. requirement_spec 顶层 source_sqls 透传至 CheckContext；
  3. run_data_check 在未显式传 source_sqls 时，兜底注入本线程已采集 SQL，
     使 R080「导出源表有效数据限制检查」真实执行（而非按不适用跳过）。
"""

import os
import sys
import tempfile
import unittest

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, 'scripts')
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import mydb_module  # noqa: E402
import data_check_analyzer  # noqa: E402
from data_check_analyzer import run_data_check  # noqa: E402


class TestSqlCapture(unittest.TestCase):
    """mydb_module 执行 SQL 采集 API"""

    def setUp(self):
        mydb_module.clear_sql_capture()
        mydb_module.start_sql_capture()

    def tearDown(self):
        mydb_module.clear_sql_capture()
        mydb_module.start_sql_capture()

    def test_capture_and_clear(self):
        mydb_module._capture_sql("SELECT * FROM lh_dc_wealth_sub_product WHERE valid = 1")
        self.assertEqual(len(mydb_module.get_captured_sqls()), 1)
        mydb_module.clear_sql_capture()
        self.assertEqual(mydb_module.get_captured_sqls(), [])

    def test_capture_ignores_non_str_and_blank(self):
        mydb_module._capture_sql(None)
        mydb_module._capture_sql("   ")
        mydb_module._capture_sql(123)
        self.assertEqual(mydb_module.get_captured_sqls(), [])

    def test_stop_capture_blocks_recording(self):
        mydb_module.stop_sql_capture()
        mydb_module._capture_sql("SELECT 1")
        self.assertEqual(mydb_module.get_captured_sqls(), [])

    def test_capture_bounded(self):
        for i in range(mydb_module._CAPTURED_SQL_MAXLEN + 20):
            mydb_module._capture_sql(f"SELECT {i} FROM lh_dc_wealth_x")
        self.assertEqual(len(mydb_module.get_captured_sqls()),
                         mydb_module._CAPTURED_SQL_MAXLEN)


class TestSourceSqlsPassThrough(unittest.TestCase):
    """requirement_spec 顶层 source_sqls → CheckContext"""

    def test_spec_dict_top_level_source_sqls(self):
        df = pd.DataFrame({'产品ID': ['P1']})
        sqls = ['SELECT * FROM lh_dc_wealth_sub_product WHERE valid = 1']
        context, _src = data_check_analyzer._parse_requirement_spec(
            {'source_sqls': sqls}, df)
        self.assertEqual(context.source_sqls, sqls)
        self.assertEqual(context.product_scope.get('source_sqls'), sqls)

    def test_spec_without_source_sqls_defaults_empty(self):
        df = pd.DataFrame({'产品ID': ['P1']})
        context, _src = data_check_analyzer._parse_requirement_spec({}, df)
        self.assertEqual(list(context.source_sqls), [])


class TestRunDataCheckInjectsCapturedSqls(unittest.TestCase):
    """run_data_check 兜底注入 + R080 真实执行"""

    def setUp(self):
        mydb_module.clear_sql_capture()
        mydb_module.start_sql_capture()

    def tearDown(self):
        mydb_module.clear_sql_capture()
        mydb_module.start_sql_capture()

    @staticmethod
    def _write_df(path):
        # 用 CSV 承载数据底稿：避开 Excel「数据底稿 sheet 固定 header 行」的元数据逻辑，
        # 聚焦验证 source_sqls 采集/注入链路本身
        pd.DataFrame({
            '产品ID': ['P1'],
            '子产品ID': ['S1'],
            '登记编码': ['C1'],
            '发行机构销售代码': ['X1'],
            '发行机构': ['测试机构'],
            '统计日期': ['2026-06-30'],
            '存续规模': [1.0],
        }).to_csv(path, index=False, encoding='utf-8-sig')

    def _run(self, td, data_path):
        return run_data_check(
            data_file_path=data_path,
            requirement_spec=None,
            output_dir=td,
            mode='standalone',
        )

    def test_r080_executes_when_sql_captured(self):
        # 缺 valid 的 SQL：R080 应真实执行并判未通过
        mydb_module._capture_sql("SELECT * FROM lh_dc_wealth_sub_product WHERE 1=1")
        with tempfile.TemporaryDirectory() as td:
            data_path = os.path.join(td, '数据底稿.csv')
            self._write_df(data_path)
            report = self._run(td, data_path)
        results = {r.rule_id: r for r in (report.compliance_results + report.anomaly_results)}
        r080 = results.get('R080')
        self.assertIsNotNone(r080, 'R080 未出现在检查结果中')
        self.assertFalse(r080.is_skipped, 'R080 不应按不适用跳过（应已注入采集到的 SQL）')
        self.assertFalse(r080.passed, 'R080 应对缺 valid 的 SQL 判未通过')
        self.assertIn('lh_dc_wealth_sub_product', r080.summary.get('missing_valid_tables', []))

    def test_r080_passes_when_sql_has_valid(self):
        mydb_module._capture_sql("SELECT * FROM lh_dc_wealth_sub_product WHERE valid = 1")
        with tempfile.TemporaryDirectory() as td:
            data_path = os.path.join(td, '数据底稿.csv')
            self._write_df(data_path)
            report = self._run(td, data_path)
        results = {r.rule_id: r for r in (report.compliance_results + report.anomaly_results)}
        r080 = results.get('R080')
        self.assertIsNotNone(r080)
        self.assertTrue(r080.passed, 'R080 应对带 valid=1 的 SQL 判通过')

    def test_r080_skipped_without_any_sql(self):
        with tempfile.TemporaryDirectory() as td:
            data_path = os.path.join(td, '数据底稿.csv')
            self._write_df(data_path)
            report = self._run(td, data_path)
        results = {r.rule_id: r for r in (report.compliance_results + report.anomaly_results)}
        r080 = results.get('R080')
        self.assertIsNotNone(r080)
        self.assertTrue(r080.is_skipped, '无 SQL 上下文时 R080 应标记不适用')


if __name__ == '__main__':
    unittest.main()
