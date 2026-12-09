#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""stat_engine / stat_sort_rules / stat_table_format / stat_pipeline 统计链路单元测试"""
import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd
import numpy as np

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_SCRIPT_DIR)
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'stat_engine': ('scripts', 'stat_engine.py'),
    'stat_sort_rules': ('scripts', 'stat_sort_rules.py'),
    'stat_table_format': ('scripts', 'stat_table_format.py'),
    'stat_pipeline': ('scripts', 'stat_pipeline.py'),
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


se = _load_local_module('stat_engine')
sr = _load_local_module('stat_sort_rules')
tf = _load_local_module('stat_table_format')
sp = _load_local_module('stat_pipeline')


class TestStatEnginePrimitives(unittest.TestCase):
    """核心统计算法原语测试"""

    def test_sum(self):
        self.assertEqual(se.stat_sum([1, 2, 3, 4]), 10.0)
        self.assertEqual(se.stat_sum([1, None, 3]), 4.0)
        self.assertEqual(se.stat_sum([]), 0.0)

    def test_count(self):
        self.assertEqual(se.stat_count([1, None, 3]), 2)
        self.assertEqual(se.stat_count([1, None, 3], include_na=True), 3)

    def test_mean_median(self):
        self.assertAlmostEqual(se.stat_mean([1, 2, 3, 4]), 2.5)
        self.assertAlmostEqual(se.stat_median([1, 2, 3, 4]), 2.5)
        self.assertAlmostEqual(se.stat_median([1, 2, 3, 4, 5]), 3.0)
        self.assertIsNone(se.stat_mean([]))

    def test_mode(self):
        self.assertEqual(se.stat_mode([1, 2, 2, 3]), [2])
        self.assertEqual(se.stat_mode([1, 2, 2, 3, 3]), [2, 3])
        self.assertIsNone(se.stat_mode([]))

    def test_min_max_range(self):
        self.assertEqual(se.stat_min([3, 1, 2]), 1.0)
        self.assertEqual(se.stat_max([3, 1, 2]), 3.0)
        self.assertEqual(se.stat_range([3, 1, 2]), 2.0)

    def test_variance_std(self):
        self.assertAlmostEqual(se.stat_variance([2, 4, 4, 4, 5, 5, 7, 9], ddof=1), 4.571428571428571)
        self.assertAlmostEqual(se.stat_std([2, 4, 4, 4, 5, 5, 7, 9], ddof=1), 2.138089935299395)
        self.assertIsNone(se.stat_variance([1], ddof=1))

    def test_quantile(self):
        self.assertAlmostEqual(se.stat_quantile([1, 2, 3, 4], 0.5), 2.5)
        self.assertAlmostEqual(se.stat_quantile([1, 2, 3, 4], 0.25), 1.75)

    def test_describe(self):
        d = se.describe([1, 2, 3, 4])
        for key in ('count', 'sum', 'mean', 'median', 'min', 'max', 'q25', 'q50', 'q75', 'std'):
            self.assertIn(key, d)
        self.assertEqual(d['sum'], 10.0)

    def test_distribution(self):
        dist = se.stat_distribution(['a', 'b', 'a'])
        self.assertEqual(dist['a'], 2)
        self.assertEqual(dist['b'], 1)


class TestStatEngineWeighted(unittest.TestCase):
    """加权统计与加权确认机制测试"""

    def test_weighted_mean_uniform(self):
        self.assertAlmostEqual(se.weighted_mean([1, 2, 3], [1, 1, 1]), 2.0)

    def test_weighted_mean_user(self):
        self.assertAlmostEqual(se.weighted_mean([1, 2], [3, 1]), 1.25)

    def test_stat_weighted_mean_uniform(self):
        spec = se.WeightSpec(method=se.WEIGHT_METHOD_UNIFORM, source=se.WEIGHT_SOURCE_AUTO)
        self.assertAlmostEqual(se.stat_weighted_mean([1, 2, 3], spec), 2.0)

    def test_stat_weighted_mean_user(self):
        spec = se.WeightSpec(method=se.WEIGHT_METHOD_USER, source=se.WEIGHT_SOURCE_USER,
                             user_weights={1: 3, 2: 1})
        self.assertAlmostEqual(se.stat_weighted_mean([1, 2], spec), 1.25)

    def test_stat_weighted_mean_column(self):
        df = pd.DataFrame({'v': [1, 2, 3], 'w': [1, 1, 2]})
        spec = se.WeightSpec(method=se.WEIGHT_METHOD_COLUMN, source=se.WEIGHT_SOURCE_DATA,
                             weight_column='w')
        # (1*1 + 2*1 + 3*2) / (1+1+2) = 9/4 = 2.25
        self.assertAlmostEqual(se.stat_weighted_mean(df['v'], spec, df=df), 2.25)

    def test_stat_weighted_mean_frequency(self):
        spec = se.WeightSpec(method=se.WEIGHT_METHOD_FREQUENCY, source=se.WEIGHT_SOURCE_AUTO)
        # 频次加权（按去重值聚合）：(3*1 + 1*2)/(3+1) = 5/4 = 1.25
        self.assertAlmostEqual(se.stat_weighted_mean([1, 1, 1, 2], spec), 1.25)

    def test_weight_spec_invalid_method(self):
        with self.assertRaises(se.WeightedStatConfigError):
            se.WeightSpec(method='bad', source=se.WEIGHT_SOURCE_AUTO)

    def test_stat_weighted_mean_requires_spec(self):
        with self.assertRaises(se.WeightedStatConfigError):
            se.stat_weighted_mean([1, 2, 3], None)

    def test_confirm_weighted_stat_non_interactive_uniform(self):
        with mock.patch('builtins.input', side_effect=EOFError):
            spec = se.confirm_weighted_stat(non_interactive=True, default_method=se.WEIGHT_METHOD_UNIFORM)
        self.assertEqual(spec.method, se.WEIGHT_METHOD_UNIFORM)

    def test_confirm_weighted_stat_user_without_weights_raises(self):
        spec = se.WeightSpec(method=se.WEIGHT_METHOD_USER, source=se.WEIGHT_SOURCE_USER, user_weights=None)
        with self.assertRaises(se.WeightedStatConfigError):
            se.stat_weighted_mean([1, 2, 3], spec)


class TestStatEngineVerify(unittest.TestCase):
    """统计结果验证流程测试"""

    def test_verify_pass(self):
        r = se.verify_stat_result('sum', 10.0, 10.0)
        self.assertTrue(r['passed'])
        self.assertEqual(r['diff'], 0.0)

    def test_verify_tol(self):
        r = se.verify_stat_result('mean', 2.5, 2.5000000001, tol=1e-9)
        self.assertTrue(r['passed'])

    def test_verify_fail(self):
        r = se.verify_stat_result('min', 1.0, 2.0)
        self.assertFalse(r['passed'])

    def test_verify_series(self):
        result = se.verify_stat_series([1, 2, 3, 4])
        self.assertTrue(result['passed_all'])


class TestStatSortRules(unittest.TestCase):
    """统计展示排序规则测试"""

    def test_default_orders_present(self):
        for dim in ('风险等级', '投资性质', '投资性质二级', '开放类型', '币种', '最短持有期限'):
            self.assertIn(dim, sr.DEFAULT_ORDER_RULES)
        # 风险等级秩序
        self.assertEqual(sr.RISK_LEVEL_ORDER[0], '一级（低风险）')
        self.assertEqual(sr.RISK_LEVEL_ORDER[-1], '五级（高风险）')
        # 投资性质二级秩序
        self.assertEqual(sr.INVESTMENT_NATURE_SECONDARY_ORDER[0], '现金管理类')
        self.assertEqual(sr.INVESTMENT_NATURE_SECONDARY_ORDER[-1], '商品及金融衍生品类')

    def test_normalize_risk_alias(self):
        self.assertEqual(sr.normalize_value('风险等级', '一级'), '一级（低风险）')
        self.assertEqual(sr.normalize_value('风险等级', '5级'), '五级（高风险）')
        self.assertEqual(sr.normalize_value('风险等级', '中风险'), '三级（中风险）')

    def test_apply_sort_asc_desc(self):
        df = pd.DataFrame({'val': [3, 1, 2]})
        asc = sr.apply_sort(df, 'val', direction=sr.SORT_DIR_ASC)
        self.assertEqual(asc['val'].tolist(), [1, 2, 3])
        desc = sr.apply_sort(df, 'val', direction=sr.SORT_DIR_DESC)
        self.assertEqual(desc['val'].tolist(), [3, 2, 1])

    def test_apply_sort_default_dimension(self):
        df = pd.DataFrame({'风险等级': ['三级', '一级', '五级']})
        out = sr.apply_sort(df, '风险等级', direction=sr.SORT_DIR_DEFAULT, dimension='风险等级')
        self.assertEqual(out['风险等级'].tolist(), ['一级', '三级', '五级'])

    def test_apply_sort_null_last(self):
        df = pd.DataFrame({'val': [2, None, 1, 3]})
        asc = sr.apply_sort(df, 'val', direction=sr.SORT_DIR_ASC)
        self.assertTrue(pd.isna(asc['val'].tolist()[-1]))  # 空值置尾

    def test_apply_sort_default_null_and_unknown_last(self):
        df = pd.DataFrame({'投资性质': ['权益类', '现金管理类', '未知类', None]})
        out = sr.apply_sort(df, '投资性质', direction=sr.SORT_DIR_DEFAULT, dimension='投资性质')
        # 现金管理类(0) 优先，权益类(3) 其次，未知类与空值置尾
        self.assertEqual(out['投资性质'].tolist()[0], '现金管理类')
        self.assertEqual(out['投资性质'].tolist()[-1], None)

    def test_confirm_sort_selection_non_interactive_default(self):
        with mock.patch('builtins.input', side_effect=EOFError):
            sel = sr.confirm_sort_selection(dimension='风险等级', non_interactive=True,
                                            default=sr.SORT_DIR_DEFAULT)
        self.assertEqual(sel.direction, sr.SORT_DIR_DEFAULT)
        self.assertEqual(sel.dimension, '风险等级')

    def test_confirm_sort_selection_desc_requires_col(self):
        with mock.patch('builtins.input', side_effect=EOFError):
            with self.assertRaises(ValueError):
                sr.confirm_sort_selection(non_interactive=True, default=sr.SORT_DIR_DESC)


class TestStatTableFormat(unittest.TestCase):
    """统计表格式规范测试"""

    def test_compute_table_header_row(self):
        # 备注紧邻表头：表头行 = 起始行 + 备注行数（无空行间隔）
        self.assertEqual(tf.compute_table_header_row(0, 1), 1)
        self.assertEqual(tf.compute_table_header_row(2, 1), 3)
        self.assertEqual(tf.compute_table_header_row(2, 10), 12)
        with self.assertRaises(ValueError):
            tf.compute_table_header_row(-1)

    def test_write_separate_sheets(self):
        tables = [
            tf.StatTable(title='表A', df=pd.DataFrame({'列': ['x'], '值': [1]}), remark='备注A'),
            tf.StatTable(title='表B', df=pd.DataFrame({'列': ['y'], '值': [2]})),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'stats.xlsx')
            path = tf.write_stat_tables(tables, tf.LAYOUT_SEPARATE_SHEETS, out)
            import openpyxl
            wb = openpyxl.load_workbook(path)
            self.assertEqual(set(wb.sheetnames), {'表A', '表B'})
            # 表A 备注紧邻表头（备注 1 行 → 表头行=1+1=2）
            wsA = wb['表A']
            self.assertEqual(wsA.cell(row=2, column=1).value, '列')

    def test_write_horizontal(self):
        tables = [
            tf.StatTable(title='表A', df=pd.DataFrame({'列': ['x'], '值': [1]}), remark='备注A'),
            tf.StatTable(title='表B', df=pd.DataFrame({'列': ['y'], '值': [2]})),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'stats.xlsx')
            path = tf.write_stat_tables(tables, tf.LAYOUT_HORIZONTAL, out, sheet_name='横向')
            import openpyxl
            wb = openpyxl.load_workbook(path)
            ws = wb['横向']
            # 全局表头行 = max(1+备注行数) = 表A(备注1行)→2；表A 占第 1-2 列，间隔 3 列，表B 从第 6 列开始
            self.assertEqual(ws.cell(row=2, column=1).value, '列')
            self.assertEqual(ws.cell(row=3, column=1).value, 'x')
            self.assertEqual(ws.cell(row=2, column=6).value, '列')
            self.assertEqual(ws.cell(row=3, column=6).value, 'y')

    def test_write_vertical(self):
        tables = [
            tf.StatTable(title='表A', df=pd.DataFrame({'列': ['x'], '值': [1]})),
            tf.StatTable(title='表B', df=pd.DataFrame({'列': ['y'], '值': [2]})),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'stats.xlsx')
            path = tf.write_stat_tables(tables, tf.LAYOUT_VERTICAL, out, sheet_name='纵向')
            import openpyxl
            wb = openpyxl.load_workbook(path)
            ws = wb['纵向']
            # 表A 表头行=1，正文 1 行(=2)，间隔 3 空行 → 表B 表头行=2+3+1=6
            self.assertEqual(ws.cell(row=1, column=1).value, '列')
            self.assertEqual(ws.cell(row=2, column=1).value, 'x')
            self.assertEqual(ws.cell(row=6, column=1).value, '列')
            self.assertEqual(ws.cell(row=7, column=1).value, 'y')

    def test_confirm_table_layout(self):
        with mock.patch('builtins.input', side_effect=EOFError):
            layout = tf.confirm_table_layout(non_interactive=True)
        self.assertEqual(layout, tf.LAYOUT_SEPARATE_SHEETS)


class TestStatPipeline(unittest.TestCase):
    """数据统计前置流程编排测试"""

    def test_detect_from_df(self):
        ctx = {'df': pd.DataFrame({'a': [1, 2]})}
        draft = sp.detect_data_draft(ctx)
        self.assertIsNotNone(draft)
        self.assertEqual(draft.kind, 'df')

    def test_detect_from_path_string(self):
        ctx = {'data_draft': 'C:/nonexistent/draft.xlsx'}
        draft = sp.detect_data_draft(ctx)
        self.assertIsNone(draft)

    def test_detect_from_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            fp = os.path.join(tmp, 'draft.csv')
            pd.DataFrame({'a': [1, 2]}).to_csv(fp, index=False)
            ctx = {'draft_path': fp}
            draft = sp.detect_data_draft(ctx)
            self.assertIsNotNone(draft)
            loaded = sp.load_data_draft(draft)
            self.assertEqual(len(loaded.df), 2)

    def test_get_draft_reference(self):
        self.assertTrue(sp.get_draft_reference({'draft_path': 'C:/x.xlsx'}))
        self.assertTrue(sp.get_draft_reference({'df': pd.DataFrame()}))
        self.assertFalse(sp.get_draft_reference({'foo': 'bar'}))

    def _make_export_file(self, tmp, name, sheets):
        fp = os.path.join(tmp, name)
        import openpyxl
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        for s in sheets:
            wb.create_sheet(s)
        wb.save(fp)
        return fp

    def test_is_full_export_artifact(self):
        # v1.5：完整标准产物须含 数据底稿 + 导出概览 + 声明页
        with tempfile.TemporaryDirectory() as tmp:
            full = self._make_export_file(tmp, 'demo_导出_20260101120000.xlsx',
                                          ['声明页', '导出概览', '数据底稿'])
            self.assertTrue(sp.is_export_artifact(full))
            self.assertTrue(sp.is_full_export_artifact(full))
            no_overview = self._make_export_file(tmp, 'demo2_导出_20260101120001.xlsx',
                                                 ['声明页', '数据底稿'])
            self.assertTrue(sp.is_export_artifact(no_overview))
            self.assertFalse(sp.is_full_export_artifact(no_overview))
            no_disclaimer = self._make_export_file(tmp, 'demo3_导出_20260101120002.xlsx',
                                                   ['导出概览', '数据底稿'])
            self.assertFalse(sp.is_full_export_artifact(no_disclaimer))
            bad = self._make_export_file(tmp, 'random.xlsx', ['导出概览', '数据底稿'])
            self.assertFalse(sp.is_export_artifact(bad))
            self.assertFalse(sp.is_full_export_artifact(bad))

    def test_draft_source_options(self):
        keys = [o['source'] for o in sp.DRAFT_SOURCE_OPTIONS]
        self.assertEqual(len(sp.DRAFT_SOURCE_OPTIONS), 2)
        self.assertIn(sp.DRAFT_SOURCE_EXISTING, keys)
        self.assertIn(sp.DRAFT_SOURCE_NEW_EXPORT, keys)

    def test_build_export_trigger(self):
        ctx = {'业务主题': '存续规模', '统计日期': '2026-06-30'}
        trigger = sp.build_export_trigger(ctx)
        self.assertTrue(trigger.needed)
        self.assertEqual(trigger.skill_name, sp.DEFAULT_EXPORT_SKILL)
        self.assertEqual(trigger.task_context['业务主题'], '存续规模')

    def test_ensure_data_draft_with_existing(self):
        # 受控算法单测：显式 require_export_provenance=False 放行注入底稿
        ctx = {'df': pd.DataFrame({'a': [1, 2]})}
        draft = sp.ensure_data_draft(ctx, require_export_provenance=False)
        self.assertEqual(draft.kind, 'df')
        self.assertEqual(len(draft.df), 2)

    def test_ensure_data_draft_default_strict_provenance(self):
        # 护栏（v1.4）：默认 require_export_provenance=True，注入的无来源 DataFrame 不放行
        ctx = {'df': pd.DataFrame({'a': [1, 2]})}
        with self.assertRaises(sp.DraftNotReadyError) as cm:
            sp.ensure_data_draft(ctx)
        self.assertEqual(cm.exception.trigger.skill_name, sp.DEFAULT_EXPORT_SKILL)

    def test_ensure_data_draft_without_trigger_raises(self):
        with self.assertRaises(sp.DraftNotReadyError) as cm:
            sp.ensure_data_draft({'foo': 'bar'})
        self.assertEqual(cm.exception.trigger.skill_name, sp.DEFAULT_EXPORT_SKILL)

    def test_ensure_data_draft_with_export_trigger_fn(self):
        # 回调返回一个新生成的 CSV 路径（保持临时目录存活至加载）
        with tempfile.TemporaryDirectory() as tmp:
            def export_fn(trigger):
                fp = os.path.join(tmp, 'draft.csv')
                pd.DataFrame({'a': [1, 2, 3]}).to_csv(fp, index=False)
                return fp

            draft = sp.ensure_data_draft({'foo': 'bar'}, export_trigger_fn=export_fn,
                                         require_export_provenance=False)
            self.assertEqual(len(draft.df), 3)

    def test_run_statistics(self):
        ctx = {'df': pd.DataFrame({'数值': [1.0, 2.0, 3.0, None]})}
        sel = sr.SortSelection(direction=sr.SORT_DIR_DEFAULT, sort_col='列名',
                               dimension='风险等级')
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'stats.xlsx')
            result = sp.run_statistics(ctx, sort_selection=sel, layout=tf.LAYOUT_VERTICAL,
                                       output_path=out, require_export_provenance=False)
            self.assertTrue(os.path.exists(result['output_path']))
            self.assertGreaterEqual(len(result['tables']), 1)
            self.assertEqual(result['layout'], tf.LAYOUT_VERTICAL)

    def test_run_statistics_default_strict_provenance(self):
        # 护栏（v1.4）：run_statistics 默认严格来源校验，注入底稿不放行
        ctx = {'df': pd.DataFrame({'数值': [1.0, 2.0]})}
        with self.assertRaises(sp.DraftNotReadyError):
            sp.run_statistics(ctx, layout=tf.LAYOUT_VERTICAL)

    def test_run_statistics_default_builder_empty(self):
        ctx = {'df': pd.DataFrame({'文本': ['a', 'b']})}
        with self.assertRaises(se.StatError):
            sp.run_statistics(ctx, layout=tf.LAYOUT_SEPARATE_SHEETS,
                              require_export_provenance=False)


class TestStatDistributionTable(unittest.TestCase):
    """分布统计表构建（汇总行 + 分类列头 + 占比 + 不合并币种）测试"""

    def test_distribution_basic_with_summary(self):
        df = pd.DataFrame({'投资性质': ['固定收益类', '固定收益类', '现金管理类'],
                           '规模': [100.0, 200.0, 300.0]})
        out = se.stat_distribution_table(df, '投资性质', '规模',
                                         dim_label='投资性质', proportion_label='占比(%)')
        # 首列列名 = 分类列名（需求 5）
        self.assertEqual(list(out.columns)[0], '投资性质')
        self.assertIn('数量', out.columns)
        self.assertIn('规模', out.columns)
        self.assertIn('占比(%)', out.columns)
        last = out.iloc[-1]
        self.assertEqual(last['投资性质'], se.SUMMARY_LABEL)   # 汇总行标识（需求 2）
        self.assertEqual(last['数量'], 3)
        self.assertEqual(last['规模'], 600.0)
        self.assertEqual(last['占比(%)'], 100.0)

    def test_distribution_no_merge_currency(self):
        df = pd.DataFrame({'募集币种': ['人民币', '美元', '人民币', '欧元', '英镑'],
                           '规模': [1, 2, 3, 4, 5]})
        out = se.stat_distribution_table(df, '募集币种', '规模',
                                         dim_label='募集币种', proportion_label='占比(%)')
        labels = out['募集币种'].tolist()
        # 各币种独立展示，不合并为其他币种（需求 8）
        for curr in ('人民币', '美元', '欧元', '英镑'):
            self.assertIn(curr, labels)
        self.assertEqual(out[out['募集币种'] == '人民币']['数量'].iloc[0], 2)
        self.assertEqual(len(out), 5)  # 4 种币种（人民币/美元/欧元/英镑各自独立）+ 汇总行

    def test_distribution_canonical_bin(self):
        df = pd.DataFrame({'持有期限': [1, 7, 30, 365, 2000], '规模': [1, 2, 3, 4, 5]})
        def bn(d):
            if d <= 1:
                return '1天'
            if d <= 7:
                return '2-7天'
            if d <= 31:
                return '8-31天'
            if d <= 366:
                return '185-366天'
            return '1097天及以上'
        out = se.stat_distribution_table(df, '持有期限', '规模', canonical_fn=bn, dim_label='持有期限')
        self.assertEqual(out[out['持有期限'] == '1天']['数量'].iloc[0], 1)
        self.assertEqual(out[out['持有期限'] == '1097天及以上']['数量'].iloc[0], 1)

    def test_build_caliber_remark(self):
        r = se.build_caliber_remark('募集币种', ['数量', '规模之和（万元）', '规模占比(%)'],
                                    '求和', extra='币种不合并')
        self.assertIn('【口径描述】募集币种', r)
        self.assertIn('- 分类指标列：募集币种', r)
        self.assertIn('- 统计结果列：数量、规模之和（万元）、规模占比(%)', r)
        self.assertIn('- 统计方法：求和', r)
        self.assertIn('- 补充说明：币种不合并', r)


class TestStatSortCurrency(unittest.TestCase):
    """币种排序秩序（需求 8：仅固定人民币/美元，其余不合并不强制顺序）"""

    def test_currency_order_fixed_first_two(self):
        self.assertEqual(sr.CURRENCY_ORDER[0], '人民币')
        self.assertEqual(sr.CURRENCY_ORDER[1], '美元')
        df = pd.DataFrame({'募集币种': ['欧元', '美元', '人民币', '英镑']})
        out = sr.apply_sort(df, '募集币种', direction=sr.SORT_DIR_DEFAULT, dimension='币种')
        self.assertEqual(out['募集币种'].tolist()[0], '人民币')
        self.assertEqual(out['募集币种'].tolist()[1], '美元')


class TestStatTableFormatSummary(unittest.TestCase):
    """汇总行样式测试（需求 2：汇总行与常规行视觉区分）"""

    def test_write_vertical_with_summary_styled(self):
        df = pd.DataFrame({'类别': ['a', se.SUMMARY_LABEL], '数量': [1, 2]})
        tables = [tf.StatTable(title='表A', df=df)]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'stats.xlsx')
            path = tf.write_stat_tables(tables, tf.LAYOUT_VERTICAL, out, sheet_name='纵向')
            import openpyxl
            wb = openpyxl.load_workbook(path)
            ws = wb['纵向']
            # 表A 表头行=1，数据 2 行（a、合计）→ 表头=a 的行2、汇总行在行3
            self.assertEqual(ws.cell(row=1, column=1).value, '类别')
            self.assertEqual(ws.cell(row=3, column=1).value, se.SUMMARY_LABEL)  # 汇总行位于表头下第 2 数据行
            self.assertTrue(ws.cell(row=3, column=2).font.bold)                 # 汇总行加粗（视觉区分）
            self.assertFalse(ws.cell(row=2, column=2).font.bold)               # 常规行不加粗


class TestStatPipelineOutputMethod(unittest.TestCase):
    """输出方式与统一前置确认（需求 1/4）测试"""

    def test_confirm_output_method_non_interactive(self):
        with mock.patch('builtins.input', side_effect=EOFError):
            m = sp.confirm_output_method(non_interactive=True)
        self.assertEqual(m, sp.OUTPUT_METHOD_MERGED)

    def test_collect_stats_config_non_interactive(self):
        cfg = sp.collect_stats_config(non_interactive=True)
        self.assertIn('sort_selection', cfg)
        self.assertIn('layout', cfg)
        self.assertIn('output_method', cfg)
        self.assertEqual(cfg['output_method'], sp.OUTPUT_METHOD_MERGED)

    def test_confirm_output_method_interactive_requires_confirmation(self):
        # v1.6：交互式（non_interactive=False）且未注册「统计输出方式」时必须抛错，
        #   不得静默采用默认值（修复"没有确认环节就直接执行"）。
        from confirmation_status import clear_records
        clear_records()
        with self.assertRaises(sp.StatsConfirmationRequiredError):
            sp.confirm_output_method(non_interactive=False)

    def test_confirm_output_method_reads_registered_value(self):
        # 已注册（source=user/batch）时按其值返回
        from confirmation_status import clear_records, register_batch_confirmed
        clear_records()
        register_batch_confirmed('统计输出方式', '②统计结果单独生成 Excel')
        self.assertEqual(sp.confirm_output_method(non_interactive=False),
                         sp.OUTPUT_METHOD_SEPARATE)
        clear_records()

    def test_merge_stat_tables_into_draft(self):
        # 需求 3/4：统计结果合并进已有工作簿，保留原 [声明页, 导出概览, 数据底稿]
        with tempfile.TemporaryDirectory() as tmp:
            draft = os.path.join(tmp, 'draft.xlsx')
            import openpyxl
            wb = openpyxl.Workbook()
            for sn in ('声明页', '导出概览', '数据底稿'):
                wb.create_sheet(sn)
            wb.save(draft)
            tables = [tf.StatTable(title='按投资性质分布',
                                   df=pd.DataFrame({'投资性质': ['固定收益类'], '数量': [1]}))]
            path = tf.merge_stat_tables_into(draft, tables, tf.LAYOUT_VERTICAL, sheet_name='统计分布')
            wb2 = openpyxl.load_workbook(path)
            self.assertIn('声明页', wb2.sheetnames)
            self.assertIn('导出概览', wb2.sheetnames)
            self.assertIn('数据底稿', wb2.sheetnames)
            self.assertIn('统计分布', wb2.sheetnames)


if __name__ == '__main__':
    unittest.main()
