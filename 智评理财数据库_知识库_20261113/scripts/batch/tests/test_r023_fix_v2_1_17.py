"""v2.1.17 回归测试：R023 投资性质联动验证修复

修复内容：
  原 bug：_check_cash_management(row) 子函数内 _resolve_min_holding_field(df)
        报 NameError（df 在子函数作用域内不存在），导致：
        - data_check_analyzer.py 捕获异常生成 error_result（passed=False, anomalies=[]）
        - 检查报告显示"R023 ❌ 未通过 但 0 条异常"
        - 现金管理类的所有联动检查失效

  修复方案：
  - check_investment_type_logic 主函数循环前预解析 holding_field
  - _check_cash_management 改为接收 (row, holding_field) 两个参数
"""
import importlib.util
import sys
import os
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_KB_ROOT = os.path.dirname(_BATCH_DIR)  # scripts/ 目录（统一代码根）
_SCRIPTS_DIR = _KB_ROOT
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import pandas as pd

from check_rules.business_logic_rules import check_investment_type_logic
from check_rules.base_rule import CheckContext


class TestR023Fix(unittest.TestCase):
    """R023 修复后的回归测试"""

    def setUp(self):
        self.ctx = CheckContext()

    def _make_df(self, rows):
        """构造测试 DataFrame（含必备字段）"""
        base = {
            '产品ID': '', '子产品ID': '', '登记编码': '',
            '发行机构': '', '母产品名称': '', '子产品名称': '',
        }
        return pd.DataFrame([{**base, **r} for r in rows])

    def test_001_cash_mgmt_correct_data_passes(self):
        """case 1：现金管理类全部字段正确 → 通过"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '现金管理类',
            '开放类型': '活期型',
            '风险等级': '一级（低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 1,
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertTrue(r.passed, f'现金管理类全部正确应通过，实际 passed={r.passed}')
        self.assertEqual(len(r.anomalies), 0)

    def test_002_cash_mgmt_wrong_holding_triggers_anomaly(self):
        """case 2：现金管理类但最短持有期限=5 → 触发异常"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '现金管理类',
            '开放类型': '活期型',
            '风险等级': '一级（低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 5,  # 错：必须 =1
            '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C1', '发行机构': 'A',
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertFalse(r.passed, '最短持有期限=5 必须触发异常')
        # 关键：必须有 1 条异常
        self.assertGreaterEqual(len(r.anomalies), 1,
                                f'v2.1.17 修复后 R023 必须能产生异常；实际 anomalies={len(r.anomalies)}')
        # 检查异常字段是"最短持有期限（天）"
        holding_anomalies = [a for a in r.anomalies if a.anomaly_field == '最短持有期限（天）']
        self.assertGreaterEqual(len(holding_anomalies), 1,
                                '应包含"最短持有期限（天）"字段异常')

    def test_003_cash_mgmt_wrong_open_type_triggers(self):
        """case 3：现金管理类但开放类型=封闭式 → 触发异常"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '现金管理类',
            '开放类型': '封闭式',  # 错：必须=活期型
            '风险等级': '一级（低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 1,
            '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C1', '发行机构': 'A',
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertFalse(r.passed)
        self.assertGreaterEqual(len(r.anomalies), 1)
        open_anomalies = [a for a in r.anomalies if a.anomaly_field == '开放类型']
        self.assertGreaterEqual(len(open_anomalies), 1)

    def test_004_cash_mgmt_wrong_l2_triggers(self):
        """case 4：现金管理类但投资性质二级=纯固收类 → 触发异常"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '纯固收类',  # 错：必须=现金管理类
            '开放类型': '活期型',
            '风险等级': '一级（低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 1,
            '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C1', '发行机构': 'A',
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertFalse(r.passed)
        l2_anomalies = [a for a in r.anomalies if a.anomaly_field == '投资性质二级']
        self.assertGreaterEqual(len(l2_anomalies), 1)

    def test_005_cash_mgmt_wrong_risk_triggers(self):
        """case 5：现金管理类但风险等级=三级 → 触发严重异常"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '现金管理类',
            '开放类型': '活期型',
            '风险等级': '三级（中风险）',  # 错
            '募集方式': '公募',
            '最短持有期限（天）': 1,
            '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C1', '发行机构': 'A',
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertFalse(r.passed)
        risk_anomalies = [a for a in r.anomalies if a.anomaly_field == '风险等级']
        self.assertGreaterEqual(len(risk_anomalies), 1)
        self.assertEqual(risk_anomalies[0].severity, 'critical')

    def test_006_fixed_income_correct_l2_passes(self):
        """case 6：固定收益类 + 正确 L2（纯固收类）→ 通过"""
        df = self._make_df([{
            '投资性质': '固定收益类',
            '投资性质二级': '纯固收类',
            '开放类型': '封闭式',
            '风险等级': '二级（中低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 180,
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertTrue(r.passed)
        self.assertEqual(len(r.anomalies), 0)

    def test_007_fixed_income_wrong_l2_triggers(self):
        """case 7：固定收益类 + 错误 L2（现金管理类）→ 触发异常"""
        df = self._make_df([{
            '投资性质': '固定收益类',
            '投资性质二级': '现金管理类',  # 错
            '开放类型': '封闭式',
            '风险等级': '二级（中低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 180,
            '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C1', '发行机构': 'A',
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertFalse(r.passed)
        l2_anomalies = [a for a in r.anomalies if a.anomaly_field == '投资性质二级']
        self.assertGreaterEqual(len(l2_anomalies), 1)

    def test_008_old_field_name_fallback(self):
        """case 8：v2.1.4 兼容 - 使用旧字段名"最短持有期限"（无"天"）"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '现金管理类',
            '开放类型': '活期型',
            '风险等级': '一级（低风险）',
            '募集方式': '公募',
            '最短持有期限': 1,  # 旧字段名
        }])
        r = check_investment_type_logic(df, self.ctx)
        self.assertTrue(r.passed, '旧字段名也应该能跑通（v2.1.4 兼容）')

    def test_009_no_nameerror_on_cash_mgmt(self):
        """case 9：核心回归测试 - 不应抛 NameError"""
        df = self._make_df([{
            '投资性质': '现金管理类',
            '投资性质二级': '现金管理类',
            '开放类型': '活期型',
            '风险等级': '一级（低风险）',
            '募集方式': '公募',
            '最短持有期限（天）': 1,
            '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C1', '发行机构': 'A',
        }])
        try:
            r = check_investment_type_logic(df, self.ctx)
            # passed 应该是 True（数据正确），且不应走到 except 路径
            self.assertTrue(r.passed)
            # 关键断言：anomalies 应该能正常被填充
            # （不是 error_result 模式）
            self.assertIsNotNone(r.anomalies)
            self.assertIsInstance(r.anomalies, list)
        except NameError as e:
            self.fail(f'v2.1.17 修复后 R023 不应再抛 NameError：{e}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
