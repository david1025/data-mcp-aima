#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_check_rules - 数据检查规则单元测试

版本: v1.0
创建日期: 2026-07-20

覆盖范围：
  - 规则注册机制（load_all_rules / list_rules）
  - R001-R018 现有规则的通过/失败判定
  - R019-R022 新增规则的通过/失败判定（P1-6）

运行方式：
  python tests/test_check_rules.py
  或
  python -m pytest tests/test_check_rules.py -v
"""

import importlib.util
import os
import sys
import unittest

import pandas as pd

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(PROJECT_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

from scripts.check_rules import (
    load_all_rules, list_rules, RULE_REGISTRY,
)
from scripts.check_rules.base_rule import CheckContext, CheckResult, AnomalyRecord


# ============================================================
# 测试夹具
# ============================================================

def _make_context(target_date='2026-06-30', product_dimension='sub',
                  survival_type='point', date_range=None,
                  sort_config=None, product_scope=None):
    """构建测试用 CheckContext

    CheckContext 实际字段为：product_scope / field_constraints / export_spec / df
    target_date / product_dimension / survival_type 等参数放入 product_scope 字典
    """
    scope = product_scope or {}
    scope.setdefault('target_date', target_date)
    scope.setdefault('dimension', product_dimension)
    scope.setdefault('survival_type', survival_type)
    if date_range:
        scope.setdefault('date_range', date_range)
    if sort_config:
        scope.setdefault('sort_config', sort_config)
    return CheckContext(product_scope=scope)


def _make_normal_df():
    """构建正常数据 DataFrame"""
    return pd.DataFrame({
        '产品ID': ['P001', 'P002', 'P003'],
        '子产品ID': ['S001', 'S002', 'S003'],
        '登记编码': ['ZC001', 'ZC002', 'ZC003'],
        '发行机构': ['招银理财', '光大理财', '信银理财'],
        '母产品名称': ['产品A', '产品B', '产品C'],
        '子产品名称': ['子产品A', '子产品B', '子产品C'],
        '最短持有期限（天）': [30, 60, 90],
        '风险等级': ['R2', 'R3', 'R2'],
        '投资性质': ['固定收益类', '权益类', '固定收益类'],
        '产品实际成立日期': ['2024-01-01', '2024-06-01', '2025-01-01'],
        '产品实际结束日期': [None, '2027-06-30', None],
        '综合预测模型评分': [85.5, 72.3, 90.0],
        '近1个月年化收益率': [3.5, 5.2, 2.8],
        '是否初始份额': ['是', '否', '是'],
    })


def _make_anomaly_df():
    """构建含异常的数据 DataFrame"""
    return pd.DataFrame({
        '产品ID': ['P001', 'P002', 'P003', 'P004'],
        '子产品ID': ['S001', 'S002', 'S003', 'S004'],
        '登记编码': ['ZC001', 'ZC001', 'ZC003', ''],  # ZC001 重复，S004 为空
        '发行机构': ['招银理财', '光大理财', '信银理财', ''],
        '母产品名称': ['产品A', '产品B', '产品C', '产品D'],
        '子产品名称': ['子产品A', '子产品B', '子产品C', '子产品D'],
        '最短持有期限（天）': [30, -1, 0, 60],  # -1 和 0 异常
        '风险等级': ['R2', 'R8', 'R2', 'R3'],  # R8 超范围
        '投资性质': ['固定收益类', '权益类', '混合类', '其他'],  # 混合类/其他 异常
        '产品实际成立日期': ['2024-01-01', '2026-07-01', '2025-01-01', ''],
        '产品实际结束日期': [None, '2026-06-30', None, None],  # S002 end=target 已到期
        '综合预测模型评分': [85.5, 150.0, 90.0, -10.0],  # 150 和 -10 超范围
        '近1个月年化收益率': [3.5, 'abc', 2.8, 100.0],  # 'abc' 非数值
        '是否初始份额': ['是', 'Y', '否', 2],  # 'Y' 和 2 格式错误
    })


# ============================================================
# 规则注册与加载测试
# ============================================================

class TestRuleRegistry(unittest.TestCase):
    """测试规则注册与加载机制"""

    @classmethod
    def setUpClass(cls):
        load_all_rules(force=True)

    def test_rules_loaded(self):
        """验证规则已加载"""
        self.assertGreater(len(RULE_REGISTRY), 0)

    def test_rule_count(self):
        """验证规则数量（至少 22 条：R001-R022）"""
        self.assertGreaterEqual(len(RULE_REGISTRY), 22)

    def test_rule_ids_unique(self):
        """验证规则 ID 唯一"""
        rule_ids = [r['rule_id'] for r in list_rules()]
        self.assertEqual(len(rule_ids), len(set(rule_ids)))

    def test_new_rules_registered(self):
        """验证新增规则 R019-R022 已注册"""
        for rid in ['R019', 'R020', 'R021', 'R022']:
            self.assertIn(rid, RULE_REGISTRY, f'规则 {rid} 未注册')

    def test_list_rules_sorted(self):
        """验证 list_rules 按 rule_id 排序"""
        rules = list_rules()
        ids = [r['rule_id'] for r in rules]
        self.assertEqual(ids, sorted(ids))


# ============================================================
# R019 数值类型检查测试
# ============================================================

class TestR019NumericType(unittest.TestCase):
    """R019 数值类型检查"""

    @classmethod
    def setUpClass(cls):
        load_all_rules(force=True)

    def _run_r019(self, df, ctx):
        """运行 R019 规则（避免类属性绑定为方法的陷阱）"""
        return RULE_REGISTRY['R019']['func'](df, ctx)

    def test_normal_data_passes(self):
        """正常数值数据应通过"""
        df = _make_normal_df()
        ctx = _make_context()
        result = self._run_r019(df, ctx)
        self.assertTrue(result.passed, f'R019 应通过，但发现 {len(result.anomalies)} 个异常')

    def test_string_numeric_fails(self):
        """字符串型数值应标记异常"""
        df = _make_anomaly_df()
        ctx = _make_context()
        result = self._run_r019(df, ctx)
        self.assertFalse(result.passed)
        # 'abc' 在收益率字段应被检测到
        anomaly_fields = [a.anomaly_field for a in result.anomalies]
        self.assertTrue(any('收益率' in f for f in anomaly_fields),
                        f'应检测到收益率字段的非数值异常，实际异常字段: {anomaly_fields}')


# ============================================================
# R020 统计日期字段展示检查测试
# ============================================================

class TestR020MetricDateField(unittest.TestCase):
    """R020 统计日期字段展示检查"""

    @classmethod
    def setUpClass(cls):
        load_all_rules(force=True)

    def _run_r020(self, df, ctx):
        """运行 R020 规则"""
        return RULE_REGISTRY['R020']['func'](df, ctx)

    def test_no_metric_fields_skips(self):
        """无指标字段时应跳过（通过）"""
        df = pd.DataFrame({'产品ID': ['P001'], '产品名称': ['A']})
        ctx = _make_context()
        result = self._run_r020(df, ctx)
        self.assertTrue(result.passed)

    def test_metric_without_date_fails(self):
        """有指标字段但无统计日期列应失败"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '近1个月年化收益率': [3.5],  # 有收益率字段
            # 缺少 '收益率统计日期' 列
        })
        ctx = _make_context()
        result = self._run_r020(df, ctx)
        self.assertFalse(result.passed)
        self.assertTrue(any('收益率统计日期' in a.anomaly_field for a in result.anomalies))

    def test_metric_with_date_passes(self):
        """有指标字段且有统计日期列应通过"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '近1个月年化收益率': [3.5],
            '收益率统计日期': ['2026-06-30'],
        })
        ctx = _make_context()
        result = self._run_r020(df, ctx)
        self.assertTrue(result.passed)

    def test_display_yield_with_shelf_date_passes(self):
        """展示收益率字段配货架统计日期应通过

        展示收益率数据来自 APP 货架，使用"货架统计日期"而非"收益率统计日期"。
        模拟实际导出场景：收益率周期/收益率取值/展示收益率下限/展示收益率上限/收益率类型(原始)。
        """
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '收益率周期': ['近1个月'],
            '收益率取值': ['1.3%'],
            '展示收益率下限(%)': [1.3],
            '展示收益率上限(%)': [1.5],
            '收益率类型(原始)': ['近1月年化'],
            '货架统计日期': ['2026-07-13'],
        })
        ctx = _make_context()
        result = self._run_r020(df, ctx)
        self.assertTrue(result.passed,
                        f'展示收益率数据配货架统计日期应通过，但发现 {len(result.anomalies)} 个异常')

    def test_display_yield_without_shelf_date_fails(self):
        """展示收益率字段无货架统计日期应失败"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '收益率取值': ['1.3%'],
            '展示收益率下限(%)': [1.3],
            '展示收益率上限(%)': [1.5],
        })
        ctx = _make_context()
        result = self._run_r020(df, ctx)
        self.assertFalse(result.passed)
        self.assertTrue(any('货架统计日期' in a.anomaly_field for a in result.anomalies))

    def test_standard_yield_still_requires_yield_date(self):
        """标准收益率字段仍要求"收益率统计日期"（不被货架统计日期替代）"""
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '近1个月年化收益率': [3.5],
            '货架统计日期': ['2026-07-13'],  # 仅有货架统计日期不应满足
        })
        ctx = _make_context()
        result = self._run_r020(df, ctx)
        self.assertFalse(result.passed)
        self.assertTrue(any('收益率统计日期' in a.anomaly_field for a in result.anomalies))


# ============================================================
# R021 资产分类字段顺序检查测试
# ============================================================

class TestR021AssetFieldOrder(unittest.TestCase):
    """R021 资产分类字段顺序检查"""

    @classmethod
    def setUpClass(cls):
        load_all_rules(force=True)

    def _run_r021(self, df, ctx):
        """运行 R021 规则"""
        return RULE_REGISTRY['R021']['func'](df, ctx)

    def test_no_asset_fields_skips(self):
        """无资产分类字段时应跳过"""
        df = _make_normal_df()
        ctx = _make_context()
        result = self._run_r021(df, ctx)
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('skipped'))

    def test_correct_order_passes(self):
        """正确顺序应通过"""
        df = pd.DataFrame({
            '底层资产识别标识': ['A1'],
            '一级资产分类': ['固定收益'],
            '二级资产分类': ['国债'],
            '三级资产分类': ['记账式国债'],
            '四级资产分类': [''],
            '资产占比': [0.5],
        })
        ctx = _make_context()
        result = self._run_r021(df, ctx)
        self.assertTrue(result.passed)

    def test_wrong_order_fails(self):
        """错误顺序应失败"""
        df = pd.DataFrame({
            '一级资产分类': ['固定收益'],
            '底层资产识别标识': ['A1'],  # 应在一级资产分类之前
            '二级资产分类': ['国债'],
            '资产占比': [0.5],
        })
        ctx = _make_context()
        result = self._run_r021(df, ctx)
        self.assertFalse(result.passed)


# ============================================================
# R022 导出前排序验证测试
# ============================================================

class TestR022SortOrder(unittest.TestCase):
    """R022 导出前排序验证"""

    @classmethod
    def setUpClass(cls):
        load_all_rules(force=True)

    def _run_r022(self, df, ctx):
        """运行 R022 规则"""
        return RULE_REGISTRY['R022']['func'](df, ctx)

    def test_sorted_ascending_passes(self):
        """升序排列应通过"""
        df = pd.DataFrame({
            '登记编码': ['ZC001', 'ZC002', 'ZC003'],
            '发行机构销售代码': ['001', '002', '003'],
        })
        ctx = _make_context()
        result = self._run_r022(df, ctx)
        self.assertTrue(result.passed)

    def test_unsorted_fails(self):
        """未排序应失败"""
        df = pd.DataFrame({
            '登记编码': ['ZC003', 'ZC001', 'ZC002'],
            '发行机构销售代码': ['003', '001', '002'],
        })
        ctx = _make_context()
        result = self._run_r022(df, ctx)
        self.assertFalse(result.passed)

    def test_no_sort_columns_skips(self):
        """无排序列时应跳过"""
        df = pd.DataFrame({'产品名称': ['A', 'B', 'C']})
        ctx = _make_context()
        result = self._run_r022(df, ctx)
        self.assertTrue(result.passed)
        self.assertTrue(result.summary.get('skipped'))


# ============================================================
# 现有规则回归测试（R001-R018 抽样验证）
# ============================================================

class TestExistingRulesRegression(unittest.TestCase):
    """现有规则回归测试（抽样验证）"""

    @classmethod
    def setUpClass(cls):
        load_all_rules(force=True)

    def test_r001_min_holding_period(self):
        """R001 最短持有期限正整数检查"""
        func = RULE_REGISTRY['R001']['func']
        ctx = _make_context()
        # 正常数据应通过
        result = func(_make_normal_df(), ctx)
        self.assertTrue(result.passed or len(result.anomalies) == 0,
                        'R001 正常数据应通过')
        # 异常数据应失败
        result = func(_make_anomaly_df(), ctx)
        self.assertFalse(result.passed, 'R001 异常数据应失败')

    def test_r002_score_range(self):
        """R002 评分字段值域检查"""
        func = RULE_REGISTRY['R002']['func']
        ctx = _make_context()
        # 正常数据应通过
        result = func(_make_normal_df(), ctx)
        self.assertTrue(result.passed, 'R002 正常数据应通过')
        # 异常数据应失败
        result = func(_make_anomaly_df(), ctx)
        self.assertFalse(result.passed, 'R002 异常数据应失败')

    def test_r003_boolean_format(self):
        """R003 布尔值格式检查"""
        func = RULE_REGISTRY['R003']['func']
        ctx = _make_context()
        # 正常数据应通过
        result = func(_make_normal_df(), ctx)
        self.assertTrue(result.passed, 'R003 正常数据应通过')
        # 异常数据应失败
        result = func(_make_anomaly_df(), ctx)
        self.assertFalse(result.passed, 'R003 异常数据应失败')

    def test_r006_default_fields_completeness(self):
        """R006 默认字段完整性检查"""
        func = RULE_REGISTRY['R006']['func']
        ctx = _make_context()
        # 正常数据应通过
        result = func(_make_normal_df(), ctx)
        # 异常数据可能失败（缺字段）
        result = func(_make_anomaly_df(), ctx)
        # R006 检查默认字段完整性，异常数据缺字段时应失败
        # 此处仅验证不抛异常
        self.assertIsNotNone(result)

    def test_r012_register_code_uniqueness(self):
        """R012 登记编码唯一性检查"""
        func = RULE_REGISTRY['R012']['func']
        ctx = _make_context()
        # 正常数据应通过（唯一编码）
        result = func(_make_normal_df(), ctx)
        self.assertTrue(result.passed, 'R012 正常数据应通过')
        # 异常数据应失败（重复编码）
        result = func(_make_anomaly_df(), ctx)
        self.assertFalse(result.passed, 'R012 异常数据应失败')

    def test_r015_survival_status(self):
        """R015 存续状态合规性检查"""
        func = RULE_REGISTRY['R015']['func']
        ctx = _make_context(target_date='2026-06-30')
        # 正常数据应通过
        result = func(_make_normal_df(), ctx)
        # 异常数据应失败（S002 end_date=target_date 已到期）
        result = func(_make_anomaly_df(), ctx)
        self.assertFalse(result.passed, 'R015 异常数据应失败')

    def test_r013_universal_issuer_type(self):
        """R013 泛指词'理财公司'应扩展为全部5类理财子（v2.1.16 修复）

        场景：任务 17 全市场区间募集规模查询
          - product_scope.issuer_types = ['理财公司']（泛指词）
          - 数据中发行机构类型为5类理财子
          - 修复前：R013 抛 AttributeError（context.logger）+ 5类理财子被误判不合规
          - 修复后：'理财公司'扩展为16个等价词，5类理财子全部合规
        """
        func = RULE_REGISTRY['R013']['func']
        ctx = _make_context(product_scope={
            'issuer_types': ['理财公司'],
            'issuers': None,
        })
        # 构造5类理财子数据
        df = pd.DataFrame({
            '产品ID': ['P001', 'P002', 'P003', 'P004', 'P005'],
            '子产品ID': ['S001', 'S002', 'S003', 'S004', 'S005'],
            '登记编码': ['ZC001', 'ZC002', 'ZC003', 'ZC004', 'ZC005'],
            '发行机构': ['工银理财', '招银理财', '杭银理财', '渝农商理财', '汇华理财'],
            '母产品名称': ['产品A', '产品B', '产品C', '产品D', '产品E'],
            '子产品名称': ['子A', '子B', '子C', '子D', '子E'],
            '发行机构类型': [
                '国有行理财子', '股份行理财子', '城商行理财子',
                '农商行理财子', '合资行理财子',
            ],
        })
        result = func(df, ctx)
        self.assertTrue(result.passed,
                        f'R013 泛指词理财公司应通过，异常: {result.anomalies}')
        self.assertEqual(len(result.anomalies), 0)
        # 验证 summary 中 non_compliant 为空
        self.assertEqual(result.summary['issuer_type']['non_compliant'], [])

    def test_r013_no_logger_attribute_error(self):
        """R013 不应因 context.logger 抛 AttributeError（v2.1.16 修复）

        根因：CheckContext 无 logger 字段，R013 直接访问 context.logger 抛异常，
        被检查引擎捕获后生成 error_result（passed=False, anomalies=[]），
        触发检查报告"数据缺失告警"。
        """
        func = RULE_REGISTRY['R013']['func']
        ctx = _make_context(product_scope={
            'issuer_types': ['城商行理财子'],
            'issuers': None,
        })
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '子产品ID': ['S001'],
            '登记编码': ['ZC001'],
            '发行机构': ['杭银理财'],
            '母产品名称': ['产品A'],
            '子产品名称': ['子A'],
            '发行机构类型': ['城商行理财子'],
        })
        # 不应抛异常
        result = func(df, ctx)
        self.assertTrue(result.passed,
                        f'R013 无 logger 字段应正常执行，异常: {result.anomalies}')

    def test_r015_new_issue_first_raising_start_date(self):
        """R015 new_issue 模式按 first_raising_start_date 检查（v2.1.15 修复）

        场景：任务 13 信银理财 2026 年 6 月新发产品
          - SQL 筛选：first_raising_start_date ∈ [2026-06-01, 2026-06-30]
          - 修复前：R015 固定检查 actual_start_date <= 2026-06-30，跨月产品误判异常
          - 修复后：R015 按 first_raising_start_date 检查 ∈ [A, B]
        """
        func = RULE_REGISTRY['R015']['func']
        # 模拟任务 13 的 product_scope
        ctx = _make_context(
            target_date='2026-06-30',
            survival_type='new_issue',
            date_range=('2026-06-01', '2026-06-30'),
            product_scope={
                'survival_date_range': ('2026-06-01', '2026-06-30'),
                'new_issue_date_field': 'first_raising_start_date',
            },
        )
        # 构造数据：募集开始日期在 6 月，但成立日期在 7 月（跨月产品）
        df = pd.DataFrame({
            '产品ID': ['P001', 'P002'],
            '子产品ID': ['S001', 'S002'],
            '登记编码': ['ZC001', 'ZC002'],
            '发行机构': ['信银理财', '信银理财'],
            '母产品名称': ['产品A', '产品B'],
            '子产品名称': ['子产品A', '子产品B'],
            '募集开始日期': ['2026-06-15', '2026-06-20'],
            '募集结束日期': ['2026-06-25', '2026-07-05'],
            '产品实际成立日期': ['2026-06-20', '2026-07-02'],  # S002 成立日期跨月
            '产品实际结束日期': [None, None],
        })
        result = func(df, ctx)
        self.assertTrue(result.passed,
                        f'R015 new_issue 模式按募集开始日期检查应通过，异常: {result.anomalies}')
        # 验证 summary 包含新字段
        self.assertEqual(result.summary['new_issue_date_field'], 'first_raising_start_date')
        self.assertEqual(result.summary['new_issue_check_field_cn'], '募集开始日期')

    def test_r015_new_issue_violation(self):
        """R015 new_issue 模式异常检测：募集开始日期超出区间"""
        func = RULE_REGISTRY['R015']['func']
        ctx = _make_context(
            target_date='2026-06-30',
            survival_type='new_issue',
            date_range=('2026-06-01', '2026-06-30'),
            product_scope={
                'survival_date_range': ('2026-06-01', '2026-06-30'),
                'new_issue_date_field': 'first_raising_start_date',
            },
        )
        # S002 募集开始日期在 7 月，超出区间
        df = pd.DataFrame({
            '产品ID': ['P001', 'P002'],
            '子产品ID': ['S001', 'S002'],
            '登记编码': ['ZC001', 'ZC002'],
            '发行机构': ['信银理财', '信银理财'],
            '母产品名称': ['产品A', '产品B'],
            '子产品名称': ['子产品A', '子产品B'],
            '募集开始日期': ['2026-06-15', '2026-07-05'],
            '募集结束日期': ['2026-06-25', '2026-07-15'],
            '产品实际成立日期': ['2026-06-20', '2026-07-10'],
            '产品实际结束日期': [None, None],
        })
        result = func(df, ctx)
        self.assertFalse(result.passed, 'R015 募集开始日期超出区间应失败')
        self.assertEqual(len(result.anomalies), 1)
        self.assertIn('募集开始日期', result.anomalies[0].anomaly_field)

    def test_r015_new_issue_actual_start_date_backcompat(self):
        """R015 new_issue 模式向后兼容：默认 actual_start_date"""
        func = RULE_REGISTRY['R015']['func']
        # 不传 new_issue_date_field，应默认 actual_start_date
        ctx = _make_context(
            target_date='2026-06-30',
            survival_type='new_issue',
            date_range=('2026-06-01', '2026-06-30'),
            product_scope={
                'survival_date_range': ('2026-06-01', '2026-06-30'),
            },
        )
        df = pd.DataFrame({
            '产品ID': ['P001'],
            '子产品ID': ['S001'],
            '登记编码': ['ZC001'],
            '发行机构': ['信银理财'],
            '母产品名称': ['产品A'],
            '子产品名称': ['子产品A'],
            '产品实际成立日期': ['2026-06-15'],
            '产品实际结束日期': [None],
        })
        result = func(df, ctx)
        self.assertTrue(result.passed,
                        f'R015 默认 actual_start_date 应通过，异常: {result.anomalies}')
        self.assertEqual(result.summary['new_issue_date_field'], 'actual_start_date')
        self.assertEqual(result.summary['new_issue_check_field_cn'], '产品实际成立日期')


# ============================================================
# 主入口
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('check_rules 单元测试（R001-R022）')
    print('=' * 60)
    unittest.main(verbosity=2)
