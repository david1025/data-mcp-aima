#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_merge_engine - 多业务主题任务结果合并引擎单元测试

版本: v1.0.0
创建日期: 2026-08-03

测试范围（不依赖真实数据库连接）：
  1. 产品行集：并集去重 → 总产品数量
  2. 行键：product / product_date / auto 三种模式
  3. 行对齐：全外连接、缺失留空、不丢行不丢产品
  4. 列合并：同名同内容忽略 / 同名异内容主主题优先 + 告警 / 新列追加
  5. 差异解释检查项：MA/MB/MC/MG 生成规则
  6. 无丢失校验（MG-2）

运行方式：
  cd scripts/batch
  python -m pytest tests/test_merge_engine.py -v
"""

__version__ = '1.0.0'

import os
import sys
import importlib.util
import unittest

import pandas as pd

# 统一引导：通过 kb_path 收敛 scripts/ 依赖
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

_LOCAL_MODULE_FILES = {
    'merge_engine': ('batch', 'merge_engine.py'),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')
    module_path = os.path.join(_SCRIPTS_DIR, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


merge_engine = _load_local_module('merge_engine')
merge_by_product_id = merge_engine.merge_by_product_id
MergeResult = merge_engine.MergeResult


def _theme(name, df, primary=False):
    return {'name': name, 'df': df, 'primary': primary}


# ============================================================
# 点数据场景（无日期列）：product 模式
# ============================================================

class TestProductMode(unittest.TestCase):
    """点数据场景：仅按子产品ID合并（任务A/B 各自点数据）"""

    def setUp(self):
        # 任务A：100 产品 / 100 行（点数据，主主题）
        self.df_a = pd.DataFrame({
            '子产品ID': [f'P{i:03d}' for i in range(100)],
            '产品名称': [f'产品A{i}' for i in range(100)],
            '万份收益': [round(0.5 + i * 0.001, 4) for i in range(100)],
        })
        # 任务B：90 产品 / 90 行（点数据，产品 = P000-P089，与前 90 个重叠）
        self.df_b = pd.DataFrame({
            '子产品ID': [f'P{i:03d}' for i in range(90)],
            '产品名称': [f'产品B{i}' for i in range(90)],
            '存续规模（万元）': [1000 + i * 10 for i in range(90)],
        })

    def test_union_product_count(self):
        """规则1：总产品数量 = 并集去重（100 ∪ 90 = 100）"""
        result = merge_by_product_id([
            _theme('任务A', self.df_a, primary=True),
            _theme('任务B', self.df_b),
        ])
        self.assertEqual(result.product_count, 100)
        self.assertEqual(result.row_count, 100)

    def test_new_column_appended(self):
        """规则4：新列追加末尾"""
        result = merge_by_product_id([
            _theme('任务A', self.df_a, primary=True),
            _theme('任务B', self.df_b),
        ])
        cols = list(result.merged_df.columns)
        self.assertIn('万份收益', cols)
        self.assertIn('存续规模（万元）', cols)
        self.assertEqual(cols[-1], '存续规模（万元）')  # 新列在末尾
        # 前 90 个产品规模已填充，P090-P099 规模留空
        self.assertTrue(result.merged_df['存续规模（万元）'].notna().sum() >= 90)

    def test_identical_column_dedup(self):
        """规则4：同名同内容 → 忽略（保留一份，无告警）"""
        df_b_same = pd.DataFrame({
            '子产品ID': [f'P{i:03d}' for i in range(90)],
            '产品名称': [f'产品A{i}' for i in range(90)],  # 与 A 相同内容
        })
        result = merge_by_product_id([
            _theme('任务A', self.df_a, primary=True),
            _theme('任务B', df_b_same),
        ])
        self.assertEqual(result.warnings, [])
        # 产品名称列只有一份
        name_cols = [c for c in result.merged_df.columns if c == '产品名称']
        self.assertEqual(len(name_cols), 1)

    def test_conflict_column_primary_wins(self):
        """规则4：同名异内容 → 主主题优先 + 告警"""
        df_b_conflict = pd.DataFrame({
            '子产品ID': [f'P{i:03d}' for i in range(90)],
            '产品名称': [f'产品B{i}' for i in range(90)],  # 与 A 不同内容
        })
        result = merge_by_product_id([
            _theme('任务A', self.df_a, primary=True),
            _theme('任务B', df_b_conflict),
        ])
        self.assertTrue(len(result.warnings) >= 1)
        # 主主题（A）值被保留
        self.assertEqual(result.merged_df.loc[0, '产品名称'], '产品A0')

    def test_primary_index_override(self):
        """主主题索引可指定：primary_index=1 时 B 为主"""
        df_b_conflict = pd.DataFrame({
            '子产品ID': [f'P{i:03d}' for i in range(90)],
            '产品名称': [f'产品B{i}' for i in range(90)],
        })
        result = merge_by_product_id(
            [
                _theme('任务A', self.df_a),
                _theme('任务B', df_b_conflict),
            ],
            primary_index=1,
        )
        self.assertEqual(result.merged_df.loc[0, '产品名称'], '产品B0')


# ============================================================
# 三主题组合场景（用户确认示例）：A 点数据 + B/C 日期条件展开
# ============================================================

class TestThreeThemeScenario(unittest.TestCase):
    """用户确认示例：
      任务A 100 产品 / 100 行（点数据，主主题）
      任务B 90 产品 / 200 行（日期条件 M 展开）
      任务C 100 产品 / 300 行（日期条件 N 展开）
      合并后总产品数量 = 130（并集去重）
    """

    def setUp(self):
        # 任务A：P000-P099，100 产品 / 100 行（点数据，无日期列）
        self.df_a = pd.DataFrame({
            '子产品ID': [f'P{i:03d}' for i in range(100)],
            '产品名称': [f'产品A{i}' for i in range(100)],
            '万份收益': [round(0.5 + i * 0.001, 4) for i in range(100)],
        })

        # 任务B：P040-P129，90 产品 / 200 行
        #   i<20（P040-P059）：3 个日期；i>=20（P060-P129）：2 个日期
        #   → 20*3 + 70*2 = 200 行
        rows_b = []
        for i in range(90):
            pid = f'P{i + 40:03d}'
            rows_b.append((pid, '2026-06-28'))
            rows_b.append((pid, '2026-06-29'))
            if i < 20:
                rows_b.append((pid, '2026-06-30'))
        self.df_b = pd.DataFrame(rows_b, columns=['子产品ID', '统计日期'])
        self.df_b['存续规模（万元）'] = [1000 + i * 10 for i in range(len(rows_b))]

        # 任务C：P020-P119，100 产品 / 300 行
        #   i<50（P020-P069）：4 个日期；i>=50（P070-P119）：2 个日期
        #   → 50*4 + 50*2 = 300 行
        rows_c = []
        for i in range(100):
            pid = f'P{i + 20:03d}'
            rows_c.append((pid, '2026-06-28'))
            rows_c.append((pid, '2026-06-29'))
            if i < 50:
                rows_c.append((pid, '2026-06-30'))
                rows_c.append((pid, '2026-07-01'))
        self.df_c = pd.DataFrame(rows_c, columns=['子产品ID', '统计日期'])
        self.df_c['近7日年化收益率（%）'] = [round(1.8 + i * 0.01, 2)
                                             for i in range(len(rows_c))]

    def _merge(self):
        return merge_by_product_id([
            _theme('任务A', self.df_a, primary=True),
            _theme('任务B', self.df_b),
            _theme('任务C', self.df_c),
        ])

    def test_union_product_count_130(self):
        """合并后总产品数量 = 130（P000-P129 并集去重）"""
        result = self._merge()
        self.assertEqual(result.product_count, 130)

    def test_key_cols_include_date(self):
        """auto 模式：B/C 含日期列 → 复合键 (子产品ID, 统计日期)"""
        result = self._merge()
        self.assertEqual(result.key_cols, ['子产品ID', '统计日期'])

    def test_theme_stats(self):
        """各主题统计：产品数 / 行数 / 日期展开行数"""
        result = self._merge()
        stat_a = result.theme_stats[0]   # 任务A：100 产品 / 100 行
        stat_b = result.theme_stats[1]   # 任务B：90 产品 / 200 行
        stat_c = result.theme_stats[2]   # 任务C：100 产品 / 300 行
        self.assertEqual((stat_a.unique_products, stat_a.row_count), (100, 100))
        self.assertFalse(stat_a.date_expansion)
        self.assertEqual((stat_b.unique_products, stat_b.row_count), (90, 200))
        self.assertEqual(stat_b.expanded_rows, 110)
        self.assertEqual(stat_b.multi_date_products, 90)
        self.assertEqual((stat_c.unique_products, stat_c.row_count), (100, 300))
        self.assertEqual(stat_c.expanded_rows, 200)
        self.assertEqual(stat_c.multi_date_products, 100)

    def test_check_items_codes(self):
        """检查项编号：MA-1 / MB-1 / MB-2 / MC-1 / MC-2 / MG-1 / MG-2"""
        result = self._merge()
        codes = [i.code for i in result.check_items]
        self.assertEqual(codes, ['MA-1', 'MB-1', 'MB-2', 'MC-1', 'MC-2', 'MG-1', 'MG-2'])

    def test_check_item_ma1_content(self):
        """MA-1：130 > 100 差异 30，且差异来自 B/C 独有产品"""
        result = self._merge()
        item = next(i for i in result.check_items if i.code == 'MA-1')
        self.assertIn('130', item.question)
        self.assertIn('100', item.question)
        self.assertIn('30', item.answer)
        self.assertTrue(item.passed)

    def test_check_item_mb2_content(self):
        """MB-2：90 产品对应 200 行，日期条件 M 展开 110 行"""
        result = self._merge()
        item = next(i for i in result.check_items if i.code == 'MB-2')
        self.assertIn('200', item.question)
        self.assertIn('110', item.answer)
        self.assertIn('90', item.detail)  # 多日期产品 90 个
        self.assertTrue(item.passed)

    def test_check_item_mg1_mg2_passed(self):
        """MG-1 并集去重数校验 + MG-2 无丢失校验均通过"""
        result = self._merge()
        mg1 = next(i for i in result.check_items if i.code == 'MG-1')
        mg2 = next(i for i in result.check_items if i.code == 'MG-2')
        self.assertTrue(mg1.passed)
        self.assertTrue(mg2.passed)

    def test_no_warnings_identical_columns(self):
        """三主题无同名异内容列（A 产品名称 / B 规模 / C 收益率均唯一）→ 无告警"""
        result = self._merge()
        self.assertEqual(result.warnings, [])


# ============================================================
# 主题间字段顺序（theme_column_order，v1.1.0 新增）
# ============================================================

class TestThemeColumnOrder(unittest.TestCase):
    """主题间字段顺序：按用户确认的主题区块顺序重排列合并结果列

    仅重排主题区块之间的顺序；主题内部字段顺序保持该主题默认输出。
    """

    def setUp(self):
        # 主题A（主主题）：子产品ID + 产品名称 + 万份收益
        self.df_a = pd.DataFrame({
            '子产品ID': ['P001', 'P002'],
            '产品名称': ['产品A1', '产品A2'],
            '万份收益': [0.5123, 0.5241],
        })
        # 主题B：子产品ID + 存续规模（万元）
        self.df_b = pd.DataFrame({
            '子产品ID': ['P001', 'P002'],
            '存续规模（万元）': [523000, 487000],
        })
        # 主题C：子产品ID + 近7日年化收益率（%）
        self.df_c = pd.DataFrame({
            '子产品ID': ['P001', 'P002'],
            '近7日年化收益率（%）': [1.82, 1.85],
        })
        self.themes = [
            _theme('净值数据', self.df_a, primary=True),
            _theme('规模数据', self.df_b),
            _theme('指标计算', self.df_c),
        ]

    def test_default_order_preserved(self):
        """不传 theme_column_order：保持默认（主主题列 + 后续主题新列追加）"""
        result = merge_by_product_id(self.themes)
        cols = list(result.merged_df.columns)
        self.assertEqual(cols, ['子产品ID', '产品名称', '万份收益', '存续规模（万元）',
                                '近7日年化收益率（%）'])

    def test_reorder_blocks_by_theme_order(self):
        """按 theme_column_order 重排主题区块：指标计算 -> 净值数据 -> 规模数据
        行键列（子产品ID）始终置前，其后按用户确认的主题区块顺序排列"""
        result = merge_by_product_id(
            self.themes,
            theme_column_order=['指标计算', '净值数据', '规模数据'],
        )
        cols = list(result.merged_df.columns)
        self.assertEqual(cols, ['子产品ID', '近7日年化收益率（%）',
                                '产品名称', '万份收益', '存续规模（万元）'])

    def test_theme_internal_order_kept(self):
        """主题内部字段顺序保持不变：净值数据内部仍为 产品名称/万份收益"""
        result = merge_by_product_id(
            self.themes,
            theme_column_order=['净值数据', '指标计算', '规模数据'],
        )
        cols = list(result.merged_df.columns)
        self.assertEqual(cols, ['子产品ID', '产品名称', '万份收益',
                                '近7日年化收益率（%）', '存续规模（万元）'])

    def test_unknown_theme_ignored(self):
        """theme_column_order 含未知主题名：忽略，其余主题按有效顺序排列"""
        result = merge_by_product_id(
            self.themes,
            theme_column_order=['未知主题', '规模数据', '净值数据', '指标计算'],
        )
        cols = list(result.merged_df.columns)
        self.assertEqual(cols, ['子产品ID', '存续规模（万元）',
                                '产品名称', '万份收益', '近7日年化收益率（%）'])

    def test_data_unchanged_after_reorder(self):
        """重排仅影响列顺序，行数据不变"""
        result_default = merge_by_product_id(self.themes)
        result_reordered = merge_by_product_id(
            self.themes,
            theme_column_order=['指标计算', '规模数据', '净值数据'],
        )
        self.assertEqual(result_default.product_count, result_reordered.product_count)
        self.assertEqual(result_default.row_count, result_reordered.row_count)
        # 按行键排序后逐列数值一致
        d = result_default.merged_df.sort_values('子产品ID').reset_index(drop=True)
        r = result_reordered.merged_df.sort_values('子产品ID').reset_index(drop=True)
        for col in ['子产品ID', '产品名称', '万份收益', '存续规模（万元）',
                    '近7日年化收益率（%）']:
            self.assertEqual(d[col].tolist(), r[col].tolist())


# ============================================================
# 校验与容错
# ============================================================

class TestValidation(unittest.TestCase):
    """输入校验与容错"""

    def test_empty_results_raises(self):
        with self.assertRaises(ValueError):
            merge_by_product_id([])

    def test_missing_df_raises(self):
        with self.assertRaises(ValueError):
            merge_by_product_id([{'name': '任务A'}])

    def test_missing_product_id_col_raises(self):
        df = pd.DataFrame({'产品ID': ['1', '2']})
        with self.assertRaises(ValueError):
            merge_by_product_id([_theme('任务A', df)])

    def test_single_theme_passthrough(self):
        """单主题：透传 + 检查项仅有 MG-1/MG-2"""
        df = pd.DataFrame({'子产品ID': ['1', '2']})
        result = merge_by_product_id([_theme('任务A', df)])
        self.assertEqual(result.product_count, 2)
        codes = [i.code for i in result.check_items]
        self.assertEqual(codes, ['MG-1', 'MG-2'])


if __name__ == '__main__':
    unittest.main()
