"""测试 targeted_reexport 定向重导机制（精细化管理优化 v4.0）

覆盖三个核心机制：
  1. 共性列数据问题处理机制（common_column）：仅定向补导受影响字段，其余复用
  2. 特定产品数据问题处理机制（specific_product）：按产品精确重导
  3. 产品范围问题处理机制（scope_rebuild）：重叠产品直接复用已有导出结果

并覆盖：
  - 问题定位（localize_problems_from_appendix）
  - 影响范围分析（analyze_impact / classify_issue_type）
  - 定向重导计划（build_reexport_plan）
  - 定向覆盖合并（merge_patch）
"""
import importlib.util
import os
import sys
import tempfile
import unittest

import pandas as pd

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)      # scripts/batch/
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)   # scripts/（统一代码根）
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_MODULE_PATH = os.path.join(_SCRIPTS_DIR, 'targeted_reexport.py')
_SPEC = importlib.util.spec_from_file_location('targeted_reexport', _MODULE_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault('targeted_reexport', _MODULE)
_SPEC.loader.exec_module(_MODULE)

import targeted_reexport as tr  # noqa: E402


APPENDIX_COLUMNS = [
    '序号', '产品ID', '子产品ID', '登记编码', '发行机构销售代码', '发行机构',
    '母产品名称', '子产品名称', '异常字段', '原始值', '预期值',
    '异常原因', '异常规则', '严重等级',
]


def _make_appendix(rows_by_sheet: dict, tmpdir: str) -> str:
    """构造测试检查附表 Excel"""
    path = os.path.join(tmpdir, '检查附表.xlsx')
    with pd.ExcelWriter(path, engine='openpyxl') as writer:
        for sheet_name, rows in rows_by_sheet.items():
            df = pd.DataFrame(rows, columns=APPENDIX_COLUMNS)
            df.to_excel(writer, sheet_name=sheet_name, index=False)
    return path


class TestProblemLocalization(unittest.TestCase):
    """问题定位机制测试"""

    def test_parse_sheet_rule_id(self):
        self.assertEqual(tr._parse_rule_from_sheet('异常_R011_收益率合理范围检查'), ('R011', '收益率合理范围检查'))
        self.assertEqual(tr._parse_rule_from_sheet('合规性_统计日期异常'), ('', '统计日期异常'))

    def test_localize_basic(self):
        with tempfile.TemporaryDirectory() as tmp:
            appendix = _make_appendix({
                '异常_R011_收益率合理范围检查': [
                    ['1', 'P1', 'S1', 'Z001', 'SC1', '机构A', '母1', '子1',
                     '近7日年化收益率（%）', '0.01', '0.02', '收益率超范围', 'R011', '中等'],
                    ['2', 'P1', 'S2', 'Z001', 'SC2', '机构A', '母1', '子2',
                     '近7日年化收益率（%）', '0.01', '0.02', '收益率超范围', 'R011', '中等'],
                ],
                '异常_R057_asset_amount_so': [
                    ['1', 'P2', 'S3', 'Z002', 'SC3', '机构B', '母2', '子3',
                     '存续规模来源', '测算', '公告披露', '规模来源异常', 'R057', '严重'],
                ],
                '豁免_R026_登记编码与募集方式冲突': [
                    ['1', 'P3', 'S4', 'Z003', 'SC4', '机构C', '母3', '子4',
                     '募集方式', '公募', '私募', '豁免', 'R026', '严重'],
                ],
            }, tmp)
            scopes = tr.localize_problems_from_appendix(appendix)

        self.assertEqual(len(scopes), 2)  # 豁免 sheet 不参与定位
        rule_map = {s.rule_id: s for s in scopes}
        self.assertIn('R011', rule_map)
        self.assertIn('R057', rule_map)

        r011 = rule_map['R011']
        self.assertEqual(r011.anomaly_count, 2)
        self.assertEqual(r011.affected_sub_ids, {'S1', 'S2'})
        self.assertEqual(r011.affected_fields, {'近7日年化收益率（%）'})
        self.assertEqual(r011.category, 'anomaly')
        self.assertEqual(r011.severity, 'medium')
        self.assertEqual(r011.field_record_counts, {'近7日年化收益率（%）': 2})

        r057 = rule_map['R057']
        self.assertEqual(r057.severity, 'critical')
        self.assertEqual(r057.affected_product_ids, {'P2'})

    def test_localize_compliance_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            appendix = _make_appendix({
                '合规性_统计日期异常': [
                    ['1', 'P1', 'S1', 'Z001', 'SC1', '机构A', '母1', '子1',
                     '收益率统计日期', '2026-06-11', '2026-06-30', '统计日期违规', 'R017', '中等'],
                ],
            }, tmp)
            scopes = tr.localize_problems_from_appendix(appendix)

        self.assertEqual(len(scopes), 1)
        s = scopes[0]
        self.assertEqual(s.rule_id, 'R017')          # 从"异常规则"列取
        self.assertEqual(s.category, 'compliance')   # 合规性 sheet
        self.assertTrue(s.is_compliance)

    def test_localize_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            tr.localize_problems_from_appendix('/nonexistent/检查附表.xlsx')


class TestImpactAnalysis(unittest.TestCase):
    """影响范围分析机制测试"""

    def _scope(self, rule_id='R011', category='anomaly', fields=None,
               sub_ids=None, counts=None):
        return tr.ProblemScope(
            rule_id=rule_id,
            rule_name=rule_id,
            category=category,
            affected_sub_ids=set(sub_ids or []),
            affected_fields=set(fields or []),
            field_record_counts=counts or {f: 1 for f in (fields or [])},
            anomaly_count=sum((counts or {}).values()),
        )

    def test_common_column_high_coverage(self):
        # 单字段 + 高覆盖率 → 共性列问题
        scope = self._scope(
            fields=['近7日年化收益率（%）'],
            sub_ids=[f'S{i}' for i in range(80)],
            counts={'近7日年化收益率（%）': 80},
        )
        a = tr.classify_issue_type(scope, total_product_count=100,
                                   common_column_threshold=0.5)
        self.assertEqual(a.issue_type, tr.ISSUE_COMMON_COLUMN)
        self.assertEqual(a.reexport_fields, {'近7日年化收益率（%）'})
        self.assertGreaterEqual(a.coverage_ratio, 0.5)

    def test_common_column_dominant_field(self):
        # 多字段但单字段主导 + 高覆盖率 → 共性列
        scope = self._scope(
            fields=['近7日年化收益率（%）', '近1年年化收益率（%）'],
            sub_ids=[f'S{i}' for i in range(80)],
            counts={'近7日年化收益率（%）': 70, '近1年年化收益率（%）': 10},
        )
        a = tr.classify_issue_type(scope, total_product_count=100,
                                   single_field_min_ratio=0.6)
        self.assertEqual(a.issue_type, tr.ISSUE_COMMON_COLUMN)
        self.assertEqual(a.reexport_fields, {'近7日年化收益率（%）'})

    def test_specific_product_low_coverage(self):
        # 低覆盖率 → 特定产品问题
        scope = self._scope(
            fields=['近7日年化收益率（%）'],
            sub_ids=[f'S{i}' for i in range(5)],
            counts={'近7日年化收益率（%）': 5},
        )
        a = tr.classify_issue_type(scope, total_product_count=1000)
        self.assertEqual(a.issue_type, tr.ISSUE_SPECIFIC_PRODUCT)

    def test_scope_compliance(self):
        # 合规性规则 → 范围问题
        scope = self._scope(rule_id='R017', category='compliance',
                            fields=['收益率统计日期'], sub_ids=['S1', 'S2'],
                            counts={'收益率统计日期': 2})
        a = tr.classify_issue_type(scope, total_product_count=1000)
        self.assertEqual(a.issue_type, tr.ISSUE_SCOPE)

    def test_analyze_impact_batch(self):
        scopes = [
            self._scope(fields=['A'], sub_ids=[f'S{i}' for i in range(80)],
                        counts={'A': 80}),
            self._scope(fields=['B'], sub_ids=['S1', 'S2'], counts={'B': 2}),
        ]
        analyses = tr.analyze_impact(scopes, total_product_count=100)
        self.assertEqual(len(analyses), 2)
        types = {a.issue_type for a in analyses}
        self.assertIn(tr.ISSUE_COMMON_COLUMN, types)
        self.assertIn(tr.ISSUE_SPECIFIC_PRODUCT, types)


class TestReexportPlan(unittest.TestCase):
    """定向重导计划机制测试"""

    def _analysis(self, issue_type, rule_id='R011', sub_ids=None, fields=None):
        scope = tr.ProblemScope(
            rule_id=rule_id, rule_name=rule_id,
            affected_sub_ids=set(sub_ids or []),
            affected_fields=set(fields or []),
            field_record_counts={f: len(sub_ids or []) for f in (fields or [])},
            anomaly_count=len(sub_ids or []),
        )
        return tr.IssueAnalysis(
            scope=scope, issue_type=issue_type,
            reexport_sub_ids=set(sub_ids or []),
            reexport_fields=set(fields or []),
        )

    def test_product_patch_plan(self):
        analyses = [
            self._analysis(tr.ISSUE_SPECIFIC_PRODUCT, 'R011',
                           sub_ids=['S1', 'S2'], fields=['收益率']),
        ]
        plan = tr.build_reexport_plan(analyses, original_sub_ids=['S1', 'S2', 'S3', 'S4'])
        self.assertEqual(plan.plan_type, tr.PLAN_PRODUCT_PATCH)
        self.assertEqual(set(plan.target_sub_ids), {'S1', 'S2'})
        self.assertEqual(set(plan.reuse_sub_ids), {'S3', 'S4'})

    def test_column_patch_plan(self):
        analyses = [
            self._analysis(tr.ISSUE_COMMON_COLUMN, 'R011',
                           sub_ids=[f'S{i}' for i in range(8)],
                           fields=['近7日年化收益率（%）']),
        ]
        plan = tr.build_reexport_plan(analyses, original_sub_ids=[f'S{i}' for i in range(10)])
        self.assertEqual(plan.plan_type, tr.PLAN_COLUMN_PATCH)
        self.assertEqual(plan.target_fields, ['近7日年化收益率（%）'])

    def test_scope_rebuild_plan_overlap_reuse(self):
        # 范围问题：重叠产品直接复用
        analyses = [
            self._analysis(tr.ISSUE_SCOPE, 'R017',
                           sub_ids=['S1'], fields=['统计日期']),
        ]
        original = ['S1', 'S2', 'S3', 'S4']
        corrected = ['S1', 'S2', 'S3', 'S5', 'S6']   # 修正后：移除 S4，新增 S5/S6
        plan = tr.build_reexport_plan(analyses, original_sub_ids=original,
                                      corrected_sub_ids=corrected)
        self.assertEqual(plan.plan_type, tr.PLAN_SCOPE_REBUILD)
        # 重叠 S1/S2/S3 中，S2/S3 直接复用（S1 受影响需重导）
        self.assertEqual(set(plan.reuse_sub_ids), {'S2', 'S3'})
        # 新增 S5/S6 补差重导
        self.assertEqual(set(plan.new_sub_ids), {'S5', 'S6'})
        # 移除 S4
        self.assertEqual(set(plan.removed_sub_ids), {'S4'})

    def test_user_override_target_sub_ids(self):
        # 特定产品机制：用户精确定位问题产品
        analyses = [
            self._analysis(tr.ISSUE_SPECIFIC_PRODUCT, 'R011',
                           sub_ids=['S1', 'S2', 'S3'], fields=['收益率']),
        ]
        plan = tr.build_reexport_plan(
            analyses, original_sub_ids=['S1', 'S2', 'S3', 'S4'],
            target_sub_ids_override=['S2'],  # 用户只认 S2 有问题
        )
        self.assertEqual(set(plan.target_sub_ids), {'S2'})
        self.assertEqual(set(plan.reuse_sub_ids), {'S1', 'S3', 'S4'})

    def test_user_override_target_fields(self):
        # 共性列机制：用户指定目标列
        analyses = [
            self._analysis(tr.ISSUE_COMMON_COLUMN, 'R011',
                           sub_ids=[f'S{i}' for i in range(8)],
                           fields=['近7日年化收益率（%）']),
        ]
        plan = tr.build_reexport_plan(
            analyses, original_sub_ids=[f'S{i}' for i in range(10)],
            target_fields_override=['近1年年化收益率（%）'],
        )
        self.assertEqual(plan.target_fields, ['近1年年化收益率（%）'])

    def test_empty_analyses(self):
        plan = tr.build_reexport_plan([])
        self.assertEqual(plan.plan_type, tr.PLAN_PRODUCT_PATCH)
        self.assertEqual(plan.target_count, 0)


class TestMergePatch(unittest.TestCase):
    """定向覆盖合并机制测试"""

    def _base(self):
        return pd.DataFrame({
            '子产品ID': ['S1', 'S2', 'S3'],
            '名称': ['n1', 'n2', 'n3'],
            '收益率': [0.01, 0.02, 0.03],
            '存续规模': [100, 200, 300],
        })

    def test_full_row_overwrite(self):
        base = self._base()
        patch = pd.DataFrame({
            '子产品ID': ['S2'],
            '名称': ['n2_new'],
            '收益率': [0.99],
            '存续规模': [999],
        })
        merged, warns = tr.merge_patch(base, patch)
        row = merged[merged['子产品ID'] == 'S2'].iloc[0]
        self.assertEqual(row['名称'], 'n2_new')
        self.assertEqual(row['收益率'], 0.99)
        self.assertEqual(row['存续规模'], 999)
        # 未涉及产品原样保留
        self.assertEqual(merged[merged['子产品ID'] == 'S1'].iloc[0]['收益率'], 0.01)
        self.assertEqual(merged[merged['子产品ID'] == 'S3'].iloc[0]['收益率'], 0.03)
        self.assertEqual(len(merged), 3)

    def test_merge_patch_into_str_dtype_base(self):
        """pandas ≥3.0 兼容：基底为字符串 dtype（原导出以 dtype=str 读入）时，
        数值补丁应可正常覆盖，不得抛 TypeError（v1.0.1 修复冻结）。

        背景：`_load_original_export()` 以 `dtype=str` 读原导出底稿；pandas ≥3.0 下
        该列为严格 `str`（Arrow 字符串）dtype，写入 int/float 会抛
        `TypeError: Invalid value ... for dtype 'str'`（pandas 2.x 为 object 可混合承载）。
        """
        base = pd.DataFrame({
            '子产品ID': ['S1', 'S2'],
            '名称': ['n1', 'n2'],
            '收益率': ['0.01', '0.02'],
            '存续规模': ['100', '200'],
        }, dtype=str)
        patch = pd.DataFrame({
            '子产品ID': ['S2'],
            '名称': ['n2_new'],
            '收益率': [0.99],
            '存续规模': [999],
        })
        merged, warns = tr.merge_patch(base, patch)
        row = merged[merged['子产品ID'] == 'S2'].iloc[0]
        self.assertEqual(row['名称'], 'n2_new')
        self.assertEqual(float(row['收益率']), 0.99)
        self.assertEqual(int(row['存续规模']), 999)
        # 未涉及产品原样保留（字符串基底形态不变）
        self.assertEqual(merged[merged['子产品ID'] == 'S1'].iloc[0]['收益率'], '0.01')
        self.assertEqual(len(merged), 2)

    def test_merge_patch_into_str_dtype_base_with_append(self):
        """同上前提下追加新键（keep_unmatched_patch_rows）亦不得抛 TypeError。"""
        base = pd.DataFrame({
            '子产品ID': ['S1'],
            '收益率': ['0.01'],
        }, dtype=str)
        patch = pd.DataFrame({
            '子产品ID': ['S1', 'S9'],
            '收益率': [0.99, 0.05],
        })
        merged, warns = tr.merge_patch(base, patch, keep_unmatched_patch_rows=True)
        self.assertEqual(len(merged), 2)
        self.assertEqual(float(merged[merged['子产品ID'] == 'S1'].iloc[0]['收益率']), 0.99)
        self.assertEqual(float(merged[merged['子产品ID'] == 'S9'].iloc[0]['收益率']), 0.05)

    def test_field_only_overwrite(self):
        base = self._base()
        patch = pd.DataFrame({
            '子产品ID': ['S2'],
            '收益率': [0.99],   # 仅该列
        })
        merged, warns = tr.merge_patch(base, patch, patch_fields=['收益率'])
        row = merged[merged['子产品ID'] == 'S2'].iloc[0]
        self.assertEqual(row['收益率'], 0.99)
        # 未覆盖列保留原值
        self.assertEqual(row['名称'], 'n2')
        self.assertEqual(row['存续规模'], 200)

    def test_append_new_products(self):
        base = self._base()
        patch = pd.DataFrame({
            '子产品ID': ['S4', 'S5'],
            '名称': ['n4', 'n5'],
            '收益率': [0.04, 0.05],
        })
        merged, warns = tr.merge_patch(base, patch)
        self.assertEqual(len(merged), 5)
        self.assertIn('S4', set(merged['子产品ID']))
        self.assertIn('S5', set(merged['子产品ID']))
        self.assertTrue(any('新增产品' in w for w in warns))

    def test_remove_keys(self):
        base = self._base()
        merged, warns = tr.merge_patch(base, pd.DataFrame(), remove_keys=['S3'])
        self.assertEqual(len(merged), 2)
        self.assertNotIn('S3', set(merged['子产品ID']))

    def test_empty_patch_returns_base(self):
        base = self._base()
        merged, warns = tr.merge_patch(base, pd.DataFrame())
        self.assertEqual(len(merged), 3)
        self.assertEqual(list(merged['子产品ID']), ['S1', 'S2', 'S3'])

    def test_missing_key_col(self):
        base = pd.DataFrame({'A': [1, 2]})
        patch = pd.DataFrame({'A': [1]})
        with self.assertRaises(ValueError):
            tr.merge_patch(base, patch, key_col='子产品ID')

    def test_missing_field_warning(self):
        base = self._base()
        # patch 不含"收益率"列，但要求覆盖该字段 → 告警且不覆盖
        patch = pd.DataFrame({'子产品ID': ['S2'], '其他字段': [1]})
        merged, warns = tr.merge_patch(base, patch, patch_fields=['收益率'])
        self.assertTrue(any('缺少字段' in w for w in warns))
        # 未覆盖任何列，原值保留
        self.assertEqual(merged[merged['子产品ID'] == 'S2'].iloc[0]['收益率'], 0.02)


class TestRunTargetedReexport(unittest.TestCase):
    """定向重导闭环主入口测试（Step 10 联动）"""

    def _make_appendix(self, tmpdir: str, rows, sheet='异常_R011_收益率合理范围检查') -> str:
        path = os.path.join(tmpdir, '检查附表.xlsx')
        df = pd.DataFrame(rows, columns=APPENDIX_COLUMNS)
        with pd.ExcelWriter(path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name=sheet, index=False)
        return path

    def _make_original(self, tmpdir: str) -> str:
        path = os.path.join(tmpdir, '任务1_导出_20260817.xlsx')
        df = pd.DataFrame({
            '子产品ID': ['S1', 'S2', 'S3', 'S4'],
            '产品ID': ['P1', 'P1', 'P2', 'P3'],
            '登记编码': ['Z1', 'Z1', 'Z2', 'Z3'],
            '发行机构销售代码': ['SC1', 'SC2', 'SC3', 'SC4'],
            '发行机构': ['机构A'] * 4,
            '母产品名称': ['母1', '母1', '母2', '母3'],
            '子产品名称': ['子1', '子2', '子3', '子4'],
            '名称': ['n1', 'n2', 'n3', 'n4'],
            '收益率': [0.01, 0.02, 0.03, 0.04],
            '存续规模': [100, 200, 300, 400],
        })
        df.to_excel(path, sheet_name='主汇总表', index=False)
        return path

    def test_closed_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            appendix = self._make_appendix(tmp, [
                ['1', 'P1', 'S2', 'Z1', 'SC2', '机构A', '母1', '子2',
                 '收益率', 0.02, 0.03, '收益率超范围', 'R011', '中等'],
            ])
            original = self._make_original(tmp)

            def mock_query(plan, query_params, logger=None):
                return pd.DataFrame({
                    '子产品ID': ['S2'],
                    '产品ID': ['P1'],
                    '登记编码': ['Z1'],
                    '发行机构销售代码': ['SC2'],
                    '发行机构': ['机构A'],
                    '母产品名称': ['母1'],
                    '子产品名称': ['子2'],
                    '名称': ['n2_fixed'],
                    '收益率': [0.99],
                    '存续规模': [200],
                })

            result = tr.run_targeted_reexport(
                appendix_path=appendix,
                original_export_path=original,
                output_dir=tmp,
                query_fn=mock_query,
                total_product_count=4,
                original_sub_ids=['S1', 'S2', 'S3', 'S4'],
            )

            self.assertEqual(len(result['scopes']), 1)
            self.assertEqual(result['plan']['plan_type'], tr.PLAN_PRODUCT_PATCH)
            self.assertEqual(result['plan']['target_sub_count'], 1)
            self.assertTrue(result['merged_saved'])
            self.assertEqual(len(result['warnings']), 0)

            merged = pd.read_excel(result['merged_path'])
            # 受影响产品 S2 被覆盖
            s2 = merged[merged['子产品ID'] == 'S2'].iloc[0]
            self.assertEqual(s2['收益率'], 0.99)
            self.assertEqual(s2['名称'], 'n2_fixed')
            # 未涉及产品原样保留
            self.assertEqual(merged[merged['子产品ID'] == 'S1'].iloc[0]['收益率'], 0.01)
            self.assertEqual(len(merged), 4)

    def test_no_anomaly_returns_early(self):
        with tempfile.TemporaryDirectory() as tmp:
            appendix = self._make_appendix(tmp, [])
            original = self._make_original(tmp)
            result = tr.run_targeted_reexport(
                appendix_path=appendix,
                original_export_path=original,
                output_dir=tmp,
                total_product_count=4,
            )
            self.assertEqual(len(result['scopes']), 0)
            self.assertEqual(result['plan']['target_sub_count'], 0)

    def test_plan_report_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            appendix = self._make_appendix(tmp, [
                ['1', 'P1', 'S2', 'Z1', 'SC2', '机构A', '母1', '子2',
                 '收益率', 0.02, 0.03, '收益率超范围', 'R011', '中等'],
            ])
            original = self._make_original(tmp)

            def mock_query(plan, query_params, logger=None):
                return pd.DataFrame({
                    '子产品ID': ['S2'],
                    '产品ID': ['P1'],
                    '登记编码': ['Z1'],
                    '发行机构销售代码': ['SC2'],
                    '发行机构': ['机构A'],
                    '母产品名称': ['母1'],
                    '子产品名称': ['子2'],
                    '名称': ['n2_fixed'],
                    '收益率': [0.99],
                    '存续规模': [200],
                })

            result = tr.run_targeted_reexport(
                appendix_path=appendix,
                original_export_path=original,
                output_dir=tmp,
                query_fn=mock_query,
                total_product_count=4,
            )
            self.assertTrue(result['plan_report_path'])
            self.assertTrue(os.path.exists(result['plan_report_path']))
            self.assertTrue(os.path.exists(result['merged_path']))


if __name__ == '__main__':
    unittest.main()
