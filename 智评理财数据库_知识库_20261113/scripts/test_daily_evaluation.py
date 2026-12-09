#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_daily_evaluation - 每日评价结果业务主题单元测试

版本: v1.0
创建日期: 2026-08-11

测试覆盖:
  1. daily_evaluation_fields 模块：
     - 业务目录与字段映射
     - get_category_field_count / get_all_fields_for_categories / get_category_summary
     - normalize_es_percent 单位归一化
     - v1.1：is_score_field / round_score_value 评分精度（问题 5）
  2. daily_evaluation_utils 模块：
     - _is_real_hit 假 hit 过滤
     - merge_categories 跨目录合并
     - normalize_field_units 应用层归一化
     - get_categories_summary 概览数据
     - v1.1：_build_main_source_whitelist / _filter_source_by_whitelist
       字段白名单落地（问题 3/5c）、apply_score_rounding 评分 round（问题 5a）
  3. export_daily_evaluation 模块：
     - parse_categories_arg 参数解析
     - v1.1：_write_main_sheet 固定样式（蓝底白字 + 评分 0.00，问题 2）、
       标准概览任务计时（问题 1）
  4. batch/adapters/daily_evaluation 模块：
     - _parse_categories_from_content 内容解析
     - _extract_kw 关键字提取
  5. task_router 注册验证：
     - TASK_CATEGORY_MAP 含 '每日评价结果'
     - _exec_daily_evaluation 可加载

运行:
    python -m pytest scripts/test_daily_evaluation.py -v
    或
    cd scripts && python -m pytest test_daily_evaluation.py -v
"""

import os
import sys

import unittest

# 统一路径引导
try:
    import kb_path  # noqa: F401
except ImportError:
    _KB_PATH = os.path.join(os.path.dirname(__file__), 'kb_path.py')
    if os.path.exists(_KB_PATH):
        import importlib.util
        _spec = importlib.util.spec_from_file_location('kb_path', _KB_PATH)
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules.setdefault('kb_path', _mod)
            _spec.loader.exec_module(_mod)

# 确保 batch 目录在 sys.path（适配器需要 from task_router import ...）
_BATCH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'batch')
if _BATCH_DIR not in sys.path:
    sys.path.insert(0, _BATCH_DIR)


# ============================================================
# 测试 1: daily_evaluation_fields
# ============================================================

class TestDailyEvaluationFields(unittest.TestCase):
    """字段定义模块测试"""

    def test_all_categories_complete(self):
        """ALL_CATEGORIES 包含所有 10 个业务目录（不含 field_mapping）"""
        from daily_evaluation_fields import ALL_CATEGORIES, CATEGORY_CN_NAME
        self.assertEqual(len(ALL_CATEGORIES), 10)
        self.assertNotIn('field_mapping', ALL_CATEGORIES)
        for cat in ALL_CATEGORIES:
            self.assertIn(cat, CATEGORY_CN_NAME)

    def test_default_categories_subset(self):
        """DEFAULT_CATEGORIES 是 ALL_CATEGORIES 的子集"""
        from daily_evaluation_fields import ALL_CATEGORIES, DEFAULT_CATEGORIES
        self.assertTrue(set(DEFAULT_CATEGORIES).issubset(set(ALL_CATEGORIES)))
        self.assertIn('main', DEFAULT_CATEGORIES)

    def test_main_fields_have_product_keys(self):
        """MAIN_FIELDS 包含主键 productId / subId"""
        from daily_evaluation_fields import MAIN_FIELDS
        self.assertIn('productId', MAIN_FIELDS)
        self.assertIn('subId', MAIN_FIELDS)

    def test_get_category_field_count(self):
        """目录字段数计算"""
        from daily_evaluation_fields import get_category_field_count
        # 静态字段目录（v1.2：main = 主键 + 同类产品类型锚点，基础信息由 MySQL 提供）
        self.assertEqual(get_category_field_count('main'), 4)
        # 动态字段目录
        self.assertGreater(get_category_field_count('performance'), 20)
        self.assertEqual(get_category_field_count('prediction'), 9 * 4)

    def test_get_all_fields_for_categories_main_only(self):
        """仅 main 时返回主索引字段 + 主键（v1.2：主键+同类类型锚点）"""
        from daily_evaluation_fields import get_all_fields_for_categories
        fields = get_all_fields_for_categories(['main'])
        self.assertIn('productId', fields)
        self.assertIn('subId', fields)
        # v1.2：基础信息来自 MySQL，ES 主索引仅含同类产品类型锚点
        self.assertIn('peerProductType', fields)
        self.assertIn('peerSameTermProductType', fields)
        self.assertNotIn('productName', fields)

    def test_get_all_fields_for_categories_multi(self):
        """多目录字段集合（去重 + 主键在前）"""
        from daily_evaluation_fields import get_all_fields_for_categories
        fields = get_all_fields_for_categories(['main', 'score', 'performance'])
        # 主键必须最前
        self.assertEqual(fields[0], 'productId')
        self.assertEqual(fields[1], 'subId')
        # 至少包含各目录的关键字段
        self.assertIn('peerProductType', fields)
        self.assertIn('strategyComprehensiveEvaluationScore', fields)
        self.assertIn('1m_annualizedReturn', fields)
        # 无重复
        self.assertEqual(len(fields), len(set(fields)))

    def test_get_all_fields_empty_input(self):
        """空输入使用默认值"""
        from daily_evaluation_fields import get_all_fields_for_categories
        fields = get_all_fields_for_categories([])
        self.assertGreater(len(fields), 0)
        self.assertIn('productId', fields)

    def test_normalize_es_percent_percentage(self):
        """百分比字段 / 100 归一化"""
        from daily_evaluation_fields import normalize_es_percent
        self.assertAlmostEqual(normalize_es_percent('1.2921', 'annualizedReturn'), 0.012921)
        self.assertAlmostEqual(normalize_es_percent(1.2921, 'maxDrawdown'), 0.012921)
        # 非百分比字段不动
        self.assertEqual(normalize_es_percent('1.5', 'sharpeRatio'), '1.5')
        # 异常值不动
        self.assertEqual(normalize_es_percent('--', 'annualizedReturn'), '--')
        self.assertEqual(normalize_es_percent('', 'annualizedReturn'), '')
        self.assertIsNone(normalize_es_percent(None, 'annualizedReturn'))

    def test_primary_keys(self):
        """PRIMARY_KEYS 包含 productId/subId"""
        from daily_evaluation_fields import PRIMARY_KEYS
        self.assertEqual(PRIMARY_KEYS, ['productId', 'subId'])

    def test_category_summary(self):
        """目录摘要生成"""
        from daily_evaluation_fields import get_category_summary
        summary = get_category_summary(['main', 'score'])
        self.assertEqual(len(summary), 2)
        # 元素是 (short, cn, count) 三元组
        for item in summary:
            self.assertEqual(len(item), 3)
            self.assertIsInstance(item[1], str)  # 中文名
            self.assertIsInstance(item[2], int)  # 字段数


# ============================================================
# 测试 2: daily_evaluation_utils
# ============================================================

class TestDailyEvaluationUtils(unittest.TestCase):
    """数据访问层工具测试"""

    def test_is_real_hit(self):
        """_is_real_hit 假 hit 过滤"""
        from daily_evaluation_utils import _is_real_hit
        # 字段数 < 3 视为假 hit
        self.assertFalse(_is_real_hit({'_source': {'subId': 'a', 'productId': 'b'}}))
        # 字段数 >= 3 视为真 hit
        self.assertTrue(_is_real_hit({'_source': {'subId': 'a', 'productId': 'b', 'name': 'c'}}))
        # 无 _source
        self.assertFalse(_is_real_hit({}))

    def test_merge_categories_basic(self):
        """merge_categories 跨目录合并"""
        from daily_evaluation_utils import merge_categories
        results = {
            'main': [
                {'_source': {'productId': 'p1', 'subId': 's1', 'productName': 'A'}},
                {'_source': {'productId': 'p2', 'subId': 's2', 'productName': 'B'}},
            ],
            'score': [
                {'_source': {'subId': 's1', 'strategyComprehensiveEvaluationScore': 85}},
            ],
        }
        merged = merge_categories(results)
        self.assertEqual(len(merged), 2)
        s1 = next(r for r in merged if r['subId'] == 's1')
        self.assertEqual(s1['productName'], 'A')
        self.assertEqual(s1['strategyComprehensiveEvaluationScore'], 85)
        s2 = next(r for r in merged if r['subId'] == 's2')
        self.assertNotIn('strategyComprehensiveEvaluationScore', s2)

    def test_merge_categories_empty_main(self):
        """主目录为空时返回空"""
        from daily_evaluation_utils import merge_categories
        self.assertEqual(merge_categories({'main': []}), [])
        self.assertEqual(merge_categories({}), [])

    def test_merge_categories_orphan_subids_ignored(self):
        """孤立的 subId（不在 main 中）被忽略"""
        from daily_evaluation_utils import merge_categories
        results = {
            'main': [
                {'_source': {'productId': 'p1', 'subId': 's1'}},
            ],
            'score': [
                {'_source': {'subId': 's1', 'score': 80}},
                {'_source': {'subId': 'orphan', 'score': 99}},
            ],
        }
        merged = merge_categories(results)
        self.assertEqual(len(merged), 1)
        self.assertNotIn('orphan', [r['subId'] for r in merged])

    def test_merge_categories_join_mode_default_sub_id(self):
        """未标记 __join_mode 的记录默认视为 sub_id 关联"""
        from daily_evaluation_utils import merge_categories
        results = {
            'main': [
                {'_source': {'productId': 'p1', 'subId': 's1', 'productName': 'A'}},
            ],
            'score': [
                {'_source': {'subId': 's1', 'strategyComprehensiveEvaluationScore': 85}},
            ],
        }
        merged = merge_categories(results)
        self.assertEqual(merged[0]['__join_mode'], 'sub_id')

    def test_merge_categories_join_mode_priority(self):
        """关联优先级：sub_id > product_id > none"""
        from daily_evaluation_utils import merge_categories
        results = {
            'main': [
                {'_source': {'productId': 'p1', 'subId': 's1'}},
            ],
            'score': [
                # 同一 subId 两条记录，分别标记 product_id 和 sub_id
                {'_source': {'subId': 's1', '__join_mode': 'product_id', 'score': 70}},
                {'_source': {'subId': 's1', '__join_mode': 'sub_id', 'score': 90}},
            ],
        }
        merged = merge_categories(results)
        # 取最高优先级（sub_id），最终 join_mode 应为 sub_id
        self.assertEqual(merged[0]['__join_mode'], 'sub_id')
        # 取 sub_id 的 score 值（90）覆盖
        self.assertEqual(merged[0]['score'], 90)


class TestProductFallbackQuery(unittest.TestCase):
    """product_id 回退关联测试"""

    def test_query_by_product_ids_returns_hits(self):
        """query_by_product_ids 基本行为"""
        # 这里只验证参数解析逻辑，不实际查询 ES
        # 因为真实查询需要 ES 可达
        from daily_evaluation_utils import query_by_product_ids
        # 空输入返回空
        self.assertEqual(query_by_product_ids([], category='score'), [])
        self.assertEqual(query_by_product_ids(None, category='score'), [])

    def test_fallback_query_with_mixed_results(self):
        """两阶段查询的合并结果验证（使用 mock）"""
        from daily_evaluation_utils import _is_real_hit
        import unittest.mock as mock

        # 模拟 ES 返回：阶段1 sub_id 命中 s1, s2；阶段2 product_id 命中 s3
        def mock_raw_search(index, body, timeout=120):
            query = body.get('query', {})
            if 'terms' in query and 'subId' in query['terms']:
                return {
                    'hits': {
                        'hits': [
                            {'_source': {'subId': 's1', 'score': 80, 'productId': 'p1'}},
                            {'_source': {'subId': 's2', 'score': 75, 'productId': 'p2'}},
                        ],
                    },
                }
            elif 'terms' in query and 'productId' in query['terms']:
                return {
                    'hits': {
                        'hits': [
                            {'_source': {'subId': 's3', 'score': 60, 'productId': 'p3'}},
                        ],
                    },
                }
            return {'hits': {'hits': []}}

        with mock.patch('daily_evaluation_utils._raw_search', side_effect=mock_raw_search):
            from daily_evaluation_utils import query_by_sub_ids_with_product_fallback
            result = query_by_sub_ids_with_product_fallback(
                sub_ids=['s1', 's2', 's3'],
                product_ids=['p1', 'p2', 'p3'],
                category='score',
            )

        # 验证所有 sub_id 都被覆盖（含回退命中）
        self.assertEqual(set(result.keys()), {'s1', 's2', 's3'})

        # 验证关联模式
        self.assertEqual(result['s1']['_source']['__join_mode'], 'sub_id')
        self.assertEqual(result['s2']['_source']['__join_mode'], 'sub_id')
        self.assertEqual(result['s3']['_source']['__join_mode'], 'product_id')

    def test_fallback_query_orphan_handling(self):
        """两阶段都未命中时标记为 none"""
        import unittest.mock as mock

        def mock_raw_search(index, body, timeout=120):
            return {'hits': {'hits': []}}  # 两阶段都返回空

        with mock.patch('daily_evaluation_utils._raw_search', side_effect=mock_raw_search):
            from daily_evaluation_utils import query_by_sub_ids_with_product_fallback
            result = query_by_sub_ids_with_product_fallback(
                sub_ids=['s_orphan'],
                product_ids=['p_orphan'],
                category='score',
            )

        self.assertEqual(result['s_orphan']['_source']['__join_mode'], 'none')

    def test_fallback_query_empty_input(self):
        """空输入处理"""
        from daily_evaluation_utils import query_by_sub_ids_with_product_fallback
        self.assertEqual(query_by_sub_ids_with_product_fallback([], [], 'score'), {})
        self.assertEqual(query_by_sub_ids_with_product_fallback(None, None, 'score'), {})

    def test_sub_id_priority_over_product_id(self):
        """sub_id 命中优先于 product_id 回退命中（不覆盖已有结果）"""
        import unittest.mock as mock

        def mock_raw_search(index, body, timeout=120):
            query = body.get('query', {})
            if 'terms' in query and 'subId' in query['terms']:
                # 阶段1 命中 s1，分数 90
                return {
                    'hits': {
                        'hits': [
                            {'_source': {'subId': 's1', 'score': 90, '__join_mode': 'sub_id'}},
                        ],
                    },
                }
            elif 'terms' in query and 'productId' in query['terms']:
                # 阶段2 也命中 s1，但分数较低（应被忽略）
                return {
                    'hits': {
                        'hits': [
                            {'_source': {'subId': 's1', 'score': 50, '__join_mode': 'product_id'}},
                        ],
                    },
                }
            return {'hits': {'hits': []}}

        with mock.patch('daily_evaluation_utils._raw_search', side_effect=mock_raw_search):
            from daily_evaluation_utils import query_by_sub_ids_with_product_fallback
            result = query_by_sub_ids_with_product_fallback(
                sub_ids=['s1'],
                product_ids=['p1'],
                category='score',
            )

        # s1 已通过 sub_id 命中，不应被 product_id 覆盖
        self.assertEqual(result['s1']['_source']['__join_mode'], 'sub_id')
        self.assertEqual(result['s1']['_source']['score'], 90)

    def test_normalize_field_units(self):
        """应用层单位归一化"""
        from daily_evaluation_utils import normalize_field_units
        records = [
            {'subId': 's1', 'annualizedReturn': '1.2921', 'sharpeRatio': '1.5'},
        ]
        normalize_field_units(records)
        self.assertAlmostEqual(records[0]['annualizedReturn'], 0.012921)
        self.assertEqual(records[0]['sharpeRatio'], '1.5')

    def test_normalize_field_units_empty(self):
        """空列表处理"""
        from daily_evaluation_utils import normalize_field_units
        self.assertEqual(normalize_field_units([]), [])

    def test_get_categories_summary(self):
        """目录摘要"""
        from daily_evaluation_utils import get_categories_summary
        result = get_categories_summary(['main', 'score'])
        self.assertIn('categories', result)
        self.assertIn('total_fields', result)
        self.assertEqual(len(result['categories']), 2)
        self.assertGreater(result['total_fields'], 0)

    def test_get_categories_summary_default(self):
        """默认目录摘要"""
        from daily_evaluation_utils import get_categories_summary
        result = get_categories_summary()
        self.assertGreater(result['total_fields'], 0)

    def test_exception_classes(self):
        """自定义异常可实例化"""
        from daily_evaluation_utils import (
            DailyEvaluationError, ESQueryError, EmptyResultError,
        )
        with self.assertRaises(DailyEvaluationError):
            raise DailyEvaluationError('test')
        with self.assertRaises(ESQueryError):
            raise ESQueryError('test')
        with self.assertRaises(DailyEvaluationError):
            raise EmptyResultError('test')


# ============================================================
# 测试 3: export_daily_evaluation
# ============================================================

class TestExportDailyEvaluation(unittest.TestCase):
    """导出入口测试"""

    def test_parse_categories_arg_default(self):
        """默认目录"""
        from export_daily_evaluation import parse_categories_arg
        cats = parse_categories_arg(None)
        from daily_evaluation_fields import DEFAULT_CATEGORIES
        self.assertEqual(set(cats), set(DEFAULT_CATEGORIES))
        self.assertIn('main', cats)

    def test_parse_categories_arg_csv(self):
        """CSV 解析"""
        from export_daily_evaluation import parse_categories_arg
        cats = parse_categories_arg('main,score,performance')
        self.assertEqual(set(cats), {'main', 'score', 'performance'})

    def test_parse_categories_arg_invalid_filtered(self):
        """无效目录被过滤"""
        from export_daily_evaluation import parse_categories_arg
        cats = parse_categories_arg('main,invalid_xxx,score')
        self.assertNotIn('invalid_xxx', cats)
        self.assertIn('main', cats)
        self.assertIn('score', cats)

    def test_parse_categories_arg_empty_string(self):
        """空字符串回退默认"""
        from export_daily_evaluation import parse_categories_arg
        cats = parse_categories_arg('')
        self.assertGreater(len(cats), 0)

    def test_build_overview_sheet(self):
        """主数据 Sheet 写入（固定样式表头 + 评分列 0.00 格式）"""
        from export_daily_evaluation import _write_main_sheet
        import pandas as pd
        df = pd.DataFrame({
            '产品ID': ['p1', 'p2'],
            '子产品ID': ['s1', 's2'],
            '产品名称': ['A', 'B'],
            '最高开放周期收益率评分': [85.42321477419364, 64.4232068371565],
            '宏观经济表现评分': [88, 90.5],
        })
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            tmp_path = tmp.name
        try:
            wb = _write_main_sheet(df, tmp_path)
            self.assertIsNotNone(wb)
            ws = wb['数据底稿']
            # 表头行蓝底白字
            from openpyxl.styles import PatternFill
            header_cell = ws.cell(row=1, column=1)
            self.assertEqual(header_cell.value, '产品ID')
            self.assertTrue(header_cell.font.bold)
            self.assertEqual(header_cell.font.color.rgb, '00FFFFFF')
            fill_color = header_cell.fill.fgColor.rgb if header_cell.fill.fill_type == 'solid' else None
            self.assertEqual(fill_color, '004472C4')
            # 评分列 0.00 格式（第 4 列）
            score_cell = ws.cell(row=2, column=4)
            self.assertEqual(score_cell.number_format, '0.00')
            # 非评分列保持默认格式
            self.assertEqual(ws.cell(row=2, column=1).number_format, 'General')
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    def test_build_overview_config_includes_timing(self):
        """概览配置包含标准模块（用户需求/确认记录/任务计时由 export_overview 注入）"""
        from export_overview import generate_overview
        import pandas as pd
        overview = generate_overview(
            config={
                'org_scope': '全市场（最新ES快照）',
                'target_date': '2026-08-10',
                'product_dimension': 'sub',
                'date_method': 'exact_date',
                'survival_type': 'point',
            },
            df_summary=pd.DataFrame({'产品ID': ['p1'], '评分': [85.42]}),
            output_path='/tmp/xxx.xlsx',
        )
        # 标准概览必须包含任务计时三字段（规范 16）
        self.assertIn('任务开始时间', overview)
        self.assertIn('任务结束时间', overview)
        self.assertIn('任务用时', overview)
        # 核心模块
        self.assertIn('机构范围', overview)
        self.assertIn('统计日期', overview)
        self.assertIn('存续定义', overview)

    def test_default_logger(self):
        """默认 logger 可获取"""
        from export_daily_evaluation import _default_logger
        logger = _default_logger()
        self.assertIsNotNone(logger)


# ============================================================
# 测试 4: batch 适配器
# ============================================================

class TestDailyEvaluationAdapter(unittest.TestCase):
    """batch 适配器测试"""

    def test_parse_categories_explicit_param(self):
        """显式 --categories 参数解析"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')
        cats = adapter._parse_categories_from_content(
            '导出每日评价结果 --categories main,score,performance'
        )
        self.assertEqual(set(cats), {'main', 'score', 'performance'})

    def test_parse_categories_keyword(self):
        """关键词命中"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')
        cats = adapter._parse_categories_from_content(
            '导出每日评价结果，包括基础信息、评价评分'
        )
        self.assertIn('main', cats)
        self.assertIn('score', cats)

    def test_parse_categories_default(self):
        """无参数回退默认"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')
        cats = adapter._parse_categories_from_content('随便导出一下')
        from daily_evaluation_fields import DEFAULT_CATEGORIES
        self.assertEqual(set(cats), set(DEFAULT_CATEGORIES))

    def test_extract_kw(self):
        """关键字提取"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')
        self.assertEqual(
            adapter._extract_kw('产品状态=存续', '产品状态', default='X'),
            '存续',
        )
        self.assertEqual(
            adapter._extract_kw('产品状态：存续', '产品状态', default='X'),
            '存续',
        )
        self.assertEqual(
            adapter._extract_kw('产品状态: 存续', '产品状态', default='X'),
            '存续',
        )
        # 无匹配返回 default
        self.assertEqual(
            adapter._extract_kw('nothing', '产品状态', default='X'),
            'X',
        )
        # 空内容
        self.assertIsNone(adapter._extract_kw('', '产品状态', default=None))


# ============================================================
# 测试 4.5: v1.1 修复回归测试（错误分析报告问题 3/5/6）
# ============================================================

class TestDailyEvaluationV11Fixes(unittest.TestCase):
    """v1.1 修复回归测试（字段白名单 / 评分精度 / peer 字段）"""

    def test_main_fields_contains_peer_fields(self):
        """MAIN_FIELDS 含 peerProductType / peerSameTermProductType（问题 6）"""
        from daily_evaluation_fields import MAIN_FIELDS
        self.assertIn('peerProductType', MAIN_FIELDS)
        self.assertIn('peerSameTermProductType', MAIN_FIELDS)

    def test_main_source_whitelist_matches_main_fields(self):
        """主索引 _source 白名单 = MAIN_FIELDS 全集（v1.2：主键+锚点，问题 3/6）"""
        from daily_evaluation_utils import _build_main_source_whitelist
        from daily_evaluation_fields import MAIN_FIELDS, MAIN_ES_FIELDS
        whitelist = _build_main_source_whitelist()
        self.assertEqual(set(whitelist), set(MAIN_FIELDS))
        # v1.2：主索引仅查主键 + 同类产品类型锚点（基础信息由 MySQL 提供）
        self.assertEqual(len(whitelist), 4)
        self.assertEqual(whitelist[:2], ['productId', 'subId'])
        self.assertEqual(set(whitelist[2:]), set(MAIN_ES_FIELDS))
        self.assertEqual(len(whitelist), len(set(whitelist)))  # 无重复

    def test_filter_source_by_whitelist(self):
        """应用层白名单裁剪（问题 3/5c）"""
        from daily_evaluation_utils import _filter_source_by_whitelist
        source = {'productId': 'p1', 'subId': 's1', 'productName': 'A',
                  'score': 85.42, 'extra': 'x'}
        filtered = _filter_source_by_whitelist(source, ['productName', 'score'])
        self.assertIn('productName', filtered)
        self.assertIn('score', filtered)
        # 主键始终保留（跨目录 join 用）
        self.assertIn('subId', filtered)
        self.assertIn('productId', filtered)
        # 白名单外字段被裁剪
        self.assertNotIn('extra', filtered)
        # None 白名单不裁剪
        self.assertEqual(_filter_source_by_whitelist(source, None), source)

    def test_is_score_field(self):
        """评分字段识别（问题 5）"""
        from daily_evaluation_fields import is_score_field
        self.assertTrue(is_score_field('最高开放周期收益率评分'))
        self.assertTrue(is_score_field('strategyComprehensiveEvaluationScore'))
        self.assertTrue(is_score_field('产品风险评分'))
        self.assertFalse(is_score_field('产品名称'))
        self.assertFalse(is_score_field('productName'))
        self.assertFalse(is_score_field(''))

    def test_round_score_value(self):
        """评分值 round 到两位小数（问题 5a）"""
        from daily_evaluation_fields import round_score_value
        self.assertEqual(round_score_value('85.42321477419364'), 85.42)
        self.assertEqual(round_score_value(85.42321477419364), 85.42)
        self.assertEqual(round_score_value(88), 88.0)
        # 非数值原样保留
        self.assertEqual(round_score_value('--'), '--')
        self.assertIsNone(round_score_value(None))
        self.assertEqual(round_score_value('abc'), 'abc')

    def test_apply_score_rounding(self):
        """应用层评分 round（问题 5a）"""
        from daily_evaluation_utils import apply_score_rounding
        records = [
            {'subId': 's1',
             'strategyComprehensiveEvaluationScore': '85.42321477419364',
             'productName': 'A'},
        ]
        apply_score_rounding(records)
        self.assertEqual(records[0]['strategyComprehensiveEvaluationScore'], 85.42)
        self.assertEqual(records[0]['productName'], 'A')


# ============================================================
# 测试 4.6: v1.3 业务分类回归测试（§4.6 强制选择 + 字段过滤 + 校验）
# ============================================================

class TestDailyEvaluationV13Business(unittest.TestCase):
    """v1.3 业务大类/业务主题回归测试（每日评价结果导出底层逻辑.md §4.6）"""

    # --- 4.6.1 强制选择机制 ---

    def test_require_business_selection_raises_when_empty(self):
        """未选择任何业务分类时抛出 BusinessSelectionError（阻止导出）"""
        from daily_evaluation_fields import require_business_selection, BusinessSelectionError
        with self.assertRaises(BusinessSelectionError):
            require_business_selection(None, None)
        with self.assertRaises(BusinessSelectionError):
            require_business_selection([], [])

    def test_require_business_selection_category_only(self):
        """仅选择业务大类通过"""
        from daily_evaluation_fields import require_business_selection
        cats, topics = require_business_selection(
            ['理财产品收益评价结果表', '理财产品风险评价结果表'], None
        )
        self.assertEqual(len(cats), 2)
        self.assertEqual(topics, [])

    def test_require_business_selection_topic_only(self):
        """仅选择业务主题通过（v1.4：旧"评价评分"主题解析为 15 个评分类业务小类）"""
        from daily_evaluation_fields import require_business_selection
        cats, topics = require_business_selection(None, ['评价评分'])
        self.assertEqual(cats, [])
        self.assertGreaterEqual(len(topics), 15)
        self.assertIn('收益评分', topics)
        self.assertIn('综合评分击败', topics)

    def test_require_business_selection_invalid_filtered(self):
        """未知业务分类被过滤（不抛异常但剔除）；旧"评价评分"主题解析为业务小类"""
        from daily_evaluation_fields import require_business_selection
        cats, topics = require_business_selection(
            ['不存在的业务大类'], ['评价评分']
        )
        self.assertEqual(cats, [])
        self.assertIn('收益评分', topics)
        self.assertIn('综合评分击败', topics)

    # --- 4.6.2 字段过滤规则 ---

    def test_mandatory_export_fields_always_kept(self):
        """强制导出项（主键+同类类型锚点）无条件保留"""
        from daily_evaluation_fields import should_keep_field_by_business
        biz_cats = {'理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'}
        for f in ('productId', 'subId', 'peerProductType', 'peerSameTermProductType'):
            self.assertTrue(
                should_keep_field_by_business(f, biz_cats, {'评价评分'}),
                f'强制导出项 {f} 应保留',
            )

    def test_unlinked_basic_fields_dropped(self):
        """未关联业务大类的基础信息字段被剔除（§4.6.2）"""
        from daily_evaluation_fields import should_keep_field_by_business
        biz_cats = {'理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'}
        for f in ('登记编码', '母产品名称', '风险等级', '投资性质'):
            self.assertFalse(
                should_keep_field_by_business(f, biz_cats, {'评价评分'}),
                f'未关联字段 {f} 应剔除',
            )

    def test_score_fields_kept_by_category_topic(self):
        """评分字段经业务大类/业务小类匹配保留（v1.4：业务主题→业务小类）"""
        from daily_evaluation_fields import (
            should_keep_field_by_business,
            SCORE_CATEGORY_MAP,
            FIELD_BUSINESS_CATEGORY, FIELD_BUSINESS_SUB_CATEGORY,
            LEGACY_TOPIC_TO_SUB_CATEGORIES,
        )
        biz_cats = {'理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'}
        biz_topics = {'评价评分'}  # 旧业务主题名（v1.4 经 LEGACY_TOPIC_TO_SUB_CATEGORIES 解析）
        score_subs = set(LEGACY_TOPIC_TO_SUB_CATEGORIES['评价评分'])
        for cat_fields in SCORE_CATEGORY_MAP.values():
            for f in cat_fields:
                self.assertIn(FIELD_BUSINESS_CATEGORY[f], biz_cats)
                self.assertIn(FIELD_BUSINESS_SUB_CATEGORY[f], score_subs)
                self.assertTrue(should_keep_field_by_business(f, biz_cats, biz_topics))

    def test_filter_records_by_business(self):
        """记录字段过滤：保留强制项+匹配评分，剔除未关联基础列"""
        from daily_evaluation_fields import filter_records_by_business
        records = [
            {'子产品ID': 1, '登记编码': 'C001', '母产品名称': 'A',
             'peerProductType': '固收', 'returnQuantitativeIndicatorScore': 85.2,
             'drawdownPerformanceScore': 90.1},
        ]
        filtered, dropped = filter_records_by_business(
            records,
            ['理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'],
            ['评价评分'],
        )
        self.assertIn('子产品ID', filtered[0])
        self.assertIn('peerProductType', filtered[0])
        self.assertIn('returnQuantitativeIndicatorScore', filtered[0])
        self.assertIn('drawdownPerformanceScore', filtered[0])
        self.assertNotIn('登记编码', filtered[0])
        self.assertNotIn('母产品名称', filtered[0])
        self.assertIn('登记编码', dropped)
        self.assertIn('母产品名称', dropped)

    def test_filter_records_by_business_union_keys(self):
        """修复回归：首条记录 ES 未命中（仅基础列）时，其他记录命中的 ES 字段不能丢

        原实现用 records[0].keys() 判定保留字段，若首条记录恰好 ES 全部未命中，
        performance/prediction/peer 等索引字段会被整组丢弃（v1.3 修复 v2）。
        """
        from daily_evaluation_fields import filter_records_by_business
        biz_cats = ['理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表']
        biz_topics = ['评价评分']
        records = [
            # 首条记录：ES 全部未命中（仅 MySQL 基础列 + 主键）
            {'产品ID': 'p1', '子产品ID': 's1', '登记编码': 'C001', '母产品名称': 'A'},
            # 第二条记录：命中各索引字段
            {'产品ID': 'p2', '子产品ID': 's2', '登记编码': 'C002', '母产品名称': 'B',
             'peerProductType': '固收增强类', 'returnPredictionModelScore': 80.1,
             '1y_annualizedReturn_score': 72.5, 'comprehensivePredictionModelScore_rank': 3,
             'peerSharpeRatioComparisonScore': 66.7, 'drawdownPerformanceScore': 90.1},
        ]
        filtered, dropped = filter_records_by_business(records, biz_cats, biz_topics)
        # 首条记录也应保留 ES 字段键（值为 None，列结构统一）
        self.assertIn('returnPredictionModelScore', filtered[0])
        self.assertIn('1y_annualizedReturn_score', filtered[0])
        self.assertIn('comprehensivePredictionModelScore_rank', filtered[0])
        self.assertIn('peerSharpeRatioComparisonScore', filtered[0])
        self.assertIn('drawdownPerformanceScore', filtered[0])
        # 未关联基础列仍被剔除（豁免未启用时）
        self.assertIn('登记编码', dropped)
        self.assertNotIn('登记编码', filtered[0])
        self.assertNotIn('母产品名称', filtered[0])

    # --- 4.6.3 字段验证 ---

    def test_validate_export_fields_warnings_and_fallback(self):
        """validate_export_fields：未匹配剔除 WARN + 强制导出项自动兜底"""
        from daily_evaluation_fields import validate_export_fields
        fields = ['productId', 'subId', 'returnQuantitativeIndicatorScore', '登记编码']
        valid, warnings = validate_export_fields(
            fields,
            ['理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'],
            ['评价评分'],
        )
        self.assertIn('returnQuantitativeIndicatorScore', valid)
        self.assertNotIn('登记编码', valid)
        # 强制导出项兜底（peerProductType / peerSameTermProductType 自动补充）
        self.assertTrue(any('强制导出项' in w for w in warnings))

    # --- 适配器解析 ---

    def test_adapter_parse_business_from_content(self):
        """适配器从任务内容解析业务分类（显式参数 / 关键词 / 未命中；v1.4 业务小类）"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')
        from daily_evaluation_fields import BUSINESS_CATEGORIES, BUSINESS_SUB_CATEGORIES

        cats = adapter._parse_business_from_content(
            '--business-category 理财产品收益评价结果表,理财产品风险评价结果表',
            BUSINESS_CATEGORIES, '业务大类',
        )
        self.assertEqual(
            set(cats), {'理财产品收益评价结果表', '理财产品风险评价结果表'}
        )
        subs = adapter._parse_business_from_content(
            '业务小类=同类同期限收益击败', BUSINESS_SUB_CATEGORIES, '业务小类',
        )
        self.assertEqual(subs, ['同类同期限收益击败'])
        self.assertEqual(
            adapter._parse_business_from_content('无关键词', BUSINESS_CATEGORIES, '业务大类'),
            [],
        )

    def test_adapter_parse_score_pairs_from_content(self):
        """适配器从任务内容解析评分组合（v1.4 §4.7.1：显式参数 / 关键词 / 组合识别）"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')

        # 显式参数
        self.assertEqual(
            adapter._parse_score_pairs_from_content(
                '--score-pair 收益评分+收益评分击败,综合评分+综合评分击败'
            ),
            ['收益评分+收益评分击败', '综合评分+综合评分击败'],
        )
        # 关键词精确匹配
        self.assertEqual(
            adapter._parse_score_pairs_from_content('导出收益评分+收益评分击败数据'),
            ['收益评分+收益评分击败'],
        )
        # 关键词组合识别（收益评分 + 评分击败 分开展示）
        self.assertEqual(
            adapter._parse_score_pairs_from_content('需要收益评分和收益评分击败字段'),
            ['收益评分+收益评分击败'],
        )
        # 未命中
        self.assertEqual(adapter._parse_score_pairs_from_content('无关键词'), [])

    def test_adapter_parse_sub_categories_from_content(self):
        """适配器从任务内容解析辅助业务小类（v1.4 §4.8：显式 / 精确 / 关键词模糊匹配）"""
        import importlib
        adapter = importlib.import_module('batch.adapters.daily_evaluation')

        # 显式参数
        self.assertEqual(
            adapter._parse_sub_categories_from_content('--sub-category 同类同期限收益击败,同类风险击败'),
            ['同类同期限收益击败', '同类风险击败'],
        )
        # 关键词精确匹配
        self.assertEqual(
            adapter._parse_sub_categories_from_content('导出同类同期限收益击败数据'),
            ['同类同期限收益击败'],
        )
        # 关键词模糊匹配（字段名部分匹配，§4.8.2）
        fuzzy = adapter._parse_sub_categories_from_content('近1年年化收益率同类同期限击败比率')
        self.assertIn('同类同期限收益击败', fuzzy)
        # 未命中
        self.assertEqual(adapter._parse_sub_categories_from_content('无关键词'), [])

    # --- v1.3 修复：正向字段提取 / 基础信息豁免 / 列序分组 ---

    def test_get_fields_by_business_covers_prediction_and_performance(self):
        """正向提取：评价评分主题包含预测/业绩/主索引预测字段（v1.3 修复）"""
        from daily_evaluation_fields import get_fields_by_business
        fields = get_fields_by_business(
            ['理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'],
            ['评价评分'],
        )
        for k in ('returnPredictionModelScore', 'returnPredictionTier1', 'returnPredictionTier2',
                  '1y_annualizedReturn_score', 'assetLiquidityRiskScore',
                  'comprehensivePredictionModelScore_rank'):
            self.assertIn(k, fields, f'正向提取应包含 {k}')

    def test_group_fields_by_index(self):
        """按索引分组：main/score/prediction/performance（主键锚点不参与）"""
        from daily_evaluation_fields import group_fields_by_index
        groups = group_fields_by_index([
            'returnPredictionModelScore', 'assetLiquidityRiskScore',
            '1y_annualizedReturn_score', 'comprehensivePredictionModelScore_rank',
            'productId', 'subId', 'peerProductType',
        ])
        self.assertEqual(groups.get('main'), ['returnPredictionModelScore'])
        self.assertIn('assetLiquidityRiskScore', groups.get('score', []))
        self.assertIn('1y_annualizedReturn_score', groups.get('performance', []))
        self.assertIn('comprehensivePredictionModelScore_rank', groups.get('prediction', []))
        for mf in ('productId', 'subId', 'peerProductType'):
            self.assertNotIn(mf, [f for fs in groups.values() for f in fs])

    def test_basic_info_exempt_from_business_filter(self):
        """基础信息豁免（v1.3 修复）：字段范围含基础信息时 MySQL 基础列不被剔除"""
        from daily_evaluation_fields import (
            should_keep_field_by_business, BASIC_INFO_CN_FIELDS,
        )
        cats = {'理财产品收益评价结果表', '理财产品风险评价结果表', '理财产品综合评价结果表'}
        self.assertTrue(
            should_keep_field_by_business(
                '登记编码', cats, {'评价评分'}, exempt_cn=set(BASIC_INFO_CN_FIELDS)
            )
        )
        self.assertFalse(should_keep_field_by_business('登记编码', cats, {'评价评分'}))

    def test_business_sorted_es_fields_groups_by_category(self):
        """列序按业务大类分组（收益→风险→综合），v1.3 修复"""
        from daily_evaluation_fields import (
            get_business_sorted_es_fields, FIELD_BUSINESS_CATEGORY,
        )
        fields = ['returnQuantitativeIndicatorScore', 'drawdownPerformanceScore',
                  'strategyComprehensiveEvaluationScore']
        sorted_fields = get_business_sorted_es_fields(fields)
        self.assertEqual(
            FIELD_BUSINESS_CATEGORY[sorted_fields[0]], '理财产品收益评价结果表'
        )
        self.assertEqual(
            FIELD_BUSINESS_CATEGORY[sorted_fields[1]], '理财产品风险评价结果表'
        )
        self.assertEqual(
            FIELD_BUSINESS_CATEGORY[sorted_fields[2]], '理财产品综合评价结果表'
        )


# ============================================================
# 测试 4.5: v1.4 业务小类 / 评分组合 / 关键词匹配（新增）
# ============================================================

class TestDailyEvaluationV14BusinessSub(unittest.TestCase):
    """v1.4 业务小类（原业务主题更名）+ 评分组合强制选择 + 关键词模糊匹配"""

    # --- §4.7 评分组合强制选择 ---

    def test_score_pair_options_structure(self):
        """三个评分组合各 6 字段，固定顺序（模型评分→同类跑赢比率→一级分档→…→二级分档同类跑赢比率）"""
        from daily_evaluation_fields import SCORE_PAIR_OPTIONS, SCORE_PAIR_ORDER
        self.assertEqual(len(SCORE_PAIR_ORDER), 3)
        for pair in SCORE_PAIR_ORDER:
            self.assertEqual(len(SCORE_PAIR_OPTIONS[pair]), 6, pair)
            fields = SCORE_PAIR_OPTIONS[pair]
            # 固定顺序：评分/同类跑赢比率/一级分档/一级分档同类跑赢比率/二级分档/二级分档同类跑赢比率
            self.assertTrue(fields[0].endswith('ModelScore'))
            self.assertTrue(fields[1].endswith('ModelScore_peerBeatRate'))
            self.assertTrue(fields[2].endswith('Tier1'))
            self.assertTrue(fields[3].endswith('Tier1_peerBeatRate'))
            self.assertTrue(fields[4].endswith('Tier2'))
            self.assertTrue(fields[5].endswith('Tier2_peerBeatRate'))

    def test_score_pair_field_order_multi_select(self):
        """收益+综合两组合：12 字段按 收益→综合 顺序，中文名与需求示例完全一致"""
        from daily_evaluation_fields import (
            get_score_pair_fields, FIELD_CN,
        )
        fields = get_score_pair_fields(['收益评分+收益评分击败', '综合评分+综合评分击败'])
        self.assertEqual(len(fields), 12)
        cn_order = [FIELD_CN[f] for f in fields]
        self.assertEqual(cn_order, [
            '收益预测模型评分', '收益预测模型评分同类跑赢比率',
            '收益预测一级分档', '收益预测一级分档同类跑赢比率',
            '收益预测二级分档', '收益预测二级分档同类跑赢比率',
            '综合预测模型评分', '综合预测模型评分同类跑赢比率',
            '综合预测一级分档', '综合预测一级分档同类跑赢比率',
            '综合预测二级分档', '综合预测二级分档同类跑赢比率',
        ])

    def test_require_score_pair_selection(self):
        """评分组合强制选择：至少选一，未选择阻止导出"""
        from daily_evaluation_fields import require_score_pair_selection, ScorePairSelectionError
        self.assertEqual(
            require_score_pair_selection(['收益评分+收益评分击败']),
            ['收益评分+收益评分击败'],
        )
        self.assertEqual(
            require_score_pair_selection(['综合评分+综合评分击败', '收益评分+收益评分击败']),
            ['收益评分+收益评分击败', '综合评分+综合评分击败'],
        )
        with self.assertRaises(ScorePairSelectionError):
            require_score_pair_selection([])
        with self.assertRaises(ScorePairSelectionError):
            require_score_pair_selection(None)

    def test_get_fields_by_sub_selection(self):
        """评分组合 + 辅助业务小类正向提取（指定字段选项）"""
        from daily_evaluation_fields import (
            get_fields_by_sub_selection, MANDATORY_EXPORT_FIELDS,
        )
        fields = get_fields_by_sub_selection(
            ['收益评分+收益评分击败'],
            sub_categories=['同类同期限收益击败'],
            sub_category_fields={'同类同期限收益击败': ['1y_annualizedReturn_peerSameTerm_beatRate']},
        )
        # 评分组合 6 字段在前（固定顺序）
        self.assertEqual(fields[:6], [
            'returnPredictionModelScore', 'returnPredictionModelScore_peerBeatRate',
            'returnPredictionTier1', 'returnPredictionTier1_peerBeatRate',
            'returnPredictionTier2', 'returnPredictionTier2_peerBeatRate',
        ])
        self.assertIn('1y_annualizedReturn_peerSameTerm_beatRate', fields)
        for mf in MANDATORY_EXPORT_FIELDS:
            self.assertIn(mf, fields)

    def test_get_fields_by_sub_selection_all_fields(self):
        """未提供指定字段时导出业务小类全部字段（选项一）"""
        from daily_evaluation_fields import get_fields_by_sub_selection
        fields = get_fields_by_sub_selection(
            ['风险评分+风险评分击败'], sub_categories=['同类同期限收益击败'],
        )
        # 人工字段清单新增同类同期限字段后，全部小类字段仍必须包含。
        from daily_evaluation_fields import get_fields_by_sub_category
        expected = get_fields_by_sub_category('同类同期限收益击败')
        self.assertTrue(expected)
        self.assertTrue(set(expected).issubset(fields))

    # --- §4.8 业务小类分批与关键词匹配 ---

    def test_sub_category_batches(self):
        """辅助小类分批完整且不重复，新增小类不能在尾批遗漏。"""
        from daily_evaluation_fields import (
            get_sub_category_batches, AUXILIARY_SUB_CATEGORIES, SUB_CATEGORY_BATCH_SIZE,
        )
        batches = get_sub_category_batches()
        self.assertEqual([sub for batch in batches for sub in batch], AUXILIARY_SUB_CATEGORIES)
        self.assertTrue(all(0 < len(batch) <= SUB_CATEGORY_BATCH_SIZE for batch in batches))
        self.assertTrue(all(len(batch) == SUB_CATEGORY_BATCH_SIZE for batch in batches[:-1]))
        # 评分类小类不在辅助清单中
        for b in batches:
            for s in b:
                self.assertNotIn('评分+', s)
        self.assertIn('同类同期限对比', AUXILIARY_SUB_CATEGORIES)

    def test_keyword_match_field_name(self):
        """关键词模糊匹配：字段中文名部分匹配 → 命中业务小类 + 指定字段（选项二）"""
        from daily_evaluation_fields import match_sub_categories_by_keywords
        m = match_sub_categories_by_keywords('近1年年化收益率同类同期限击败比率')
        self.assertIn('同类同期限收益击败', m)
        self.assertEqual(
            m['同类同期限收益击败']['matched_fields'],
            ['1y_annualizedReturn_peerSameTerm_beatRate'],
        )
        self.assertEqual(
            m['同类同期限收益击败']['matched_field_cn'],
            ['近1年年化收益率同类同期限击败比率'],
        )

    def test_keyword_match_semantic(self):
        """关键词模糊匹配：业务小类名语义关联（部分关键词，无完整字段名）"""
        from daily_evaluation_fields import match_sub_categories_by_keywords
        m = match_sub_categories_by_keywords('近1年 收益 同类同期限 击败')
        self.assertIn('同类同期限收益击败', m)

    def test_keyword_match_short_field_suppressed(self):
        """去噪：短字段名是长字段名前缀时不误命中（如 近1年年化收益率 ⊆ 近1年年化收益率同类同期限击败比率）"""
        from daily_evaluation_fields import match_sub_categories_by_keywords
        m = match_sub_categories_by_keywords('近1年年化收益率同类同期限击败比率')
        self.assertNotIn('业绩表现', m)  # 业绩表现仅命中短字段前缀，被剔除

    def test_keyword_match_no_prompt(self):
        """空提示词不匹配"""
        from daily_evaluation_fields import match_sub_categories_by_keywords
        self.assertEqual(match_sub_categories_by_keywords(''), {})

    def test_legacy_topic_resolution(self):
        """旧业务主题名 → 业务小类解析（评价评分 → 各评分/击败/效果小类）"""
        from daily_evaluation_fields import resolve_sub_categories
        resolved = resolve_sub_categories(['评价评分'])
        for s in ('收益评分', '风险评分', '综合评分', '收益评分击败', '综合评分效果'):
            self.assertIn(s, resolved)

    def test_filter_by_sub_categories(self):
        """字段过滤：业务小类匹配保留（v1.4 新增维度）"""
        from daily_evaluation_fields import should_keep_field_by_business
        subs = {'同类同期限收益击败'}
        self.assertTrue(
            should_keep_field_by_business(
                '1y_annualizedReturn_peerSameTerm_beatRate', set(), set(), sub_categories=subs
            )
        )
        # 未匹配业务小类的字段剔除
        self.assertFalse(
            should_keep_field_by_business(
                'returnPredictionModelScore', set(), set(), sub_categories=subs
            )
        )


# ============================================================
# 测试 5: task_router 注册
# ============================================================

class TestTaskRouterRegistration(unittest.TestCase):
    """task_router 注册验证"""

    def test_task_category_map_contains_daily_evaluation(self):
        """TASK_CATEGORY_MAP 含 '每日评价结果'"""
        try:
            from task_router import TASK_CATEGORY_MAP
        except ImportError:
            self.skipTest('task_router 不可用')

        self.assertIn('每日评价结果', TASK_CATEGORY_MAP)
        func_name, desc = TASK_CATEGORY_MAP['每日评价结果']
        self.assertEqual(func_name, '_exec_daily_evaluation')
        self.assertIn('评价', desc)

    def test_adapter_exec_daily_evaluation_callable(self):
        """_exec_daily_evaluation 可调用"""
        try:
            from task_router import _exec_daily_evaluation
        except ImportError:
            self.skipTest('task_router 不可用')

        self.assertTrue(callable(_exec_daily_evaluation))

    def test_adapter_module_map_has_daily_evaluation(self):
        """_ADAPTER_MODULE_MAP 含 daily_evaluation"""
        try:
            from task_router import _ADAPTER_MODULE_MAP
        except ImportError:
            self.skipTest('task_router 不可用')

        self.assertEqual(
            _ADAPTER_MODULE_MAP.get('_exec_daily_evaluation'),
            'daily_evaluation',
        )


# ============================================================
# 测试 6: 端到端冒烟测试（不需要真实 ES）
# ============================================================

class TestE2ESmoke(unittest.TestCase):
    """端到端冒烟测试（mock ES 调用）"""

    def test_e2e_main_only(self):
        """仅 main 目录的端到端"""
        import tempfile
        import pandas as pd

        from daily_evaluation_utils import (
            merge_categories, normalize_field_units, rename_fields_to_cn,
        )

        # Mock 数据
        results = {
            'main': [
                {'_source': {
                    'productId': 'p1', 'subId': 's1',
                    'productName': '产品A', 'productCode': 'PC001',
                    'productStatus': '存续',
                    'latestScale': '100000000',
                    'annualizedReturn': '5.5',
                }},
                {'_source': {
                    'productId': 'p2', 'subId': 's2',
                    'productName': '产品B', 'productCode': 'PC002',
                    'productStatus': '存续',
                }},
            ],
        }
        merged = merge_categories(results)
        self.assertEqual(len(merged), 2)

        normalize_field_units(merged, categories=['main'])
        # 注意：main 目录不在 PERCENT_FIELDS_ES 中，不会被除以100
        # （只有业绩指标的 annualizedReturn 才会归一化）

        renamed = rename_fields_to_cn(merged)
        df = pd.DataFrame(renamed)
        self.assertIn('产品名称', df.columns)  # productName 已重命名
        # 主键固定中文化：productId→产品ID、subId→子产品ID（修正 MANUAL_MAP 的 product_id/sub_id 占位标签）
        self.assertIn('产品ID', df.columns)
        self.assertIn('子产品ID', df.columns)
        self.assertNotIn('sub_id', df.columns)
        self.assertNotIn('product_id', df.columns)
        # 同时验证合并后的记录数
        self.assertEqual(len(df), 2)

    def test_e2e_with_categories_summary(self):
        """目录选择 → 摘要生成"""
        from daily_evaluation_utils import get_categories_summary
        from daily_evaluation_fields import ALL_CATEGORIES

        # 选取所有目录
        summary = get_categories_summary(ALL_CATEGORIES)
        self.assertEqual(len(summary['categories']), 10)
        # 总字段数应该合理（不会过分大）
        self.assertGreater(summary['total_fields'], 100)

    def test_e2e_export_pipeline_mocked(self):
        """完整导出管线（mock MySQL 主链路）：固定列序 + 日期格式 + 评分 round + 标准概览

        v1.2 修复验证（每日评价结果导出_二次问题分析报告 问题 1/2/3/4/5/6）：
          - MySQL 主链路：以 df_basic 为基准，ES 未命中保留（问题 2/3）
          - 固定列序：主键→基础信息→同类产品类型→同类同期限产品类型→评分（问题 1）
          - 日期字段为 datetime + yyyy-mm-dd 格式（问题 4）
          - 无关字段（产品状态/规模/净值/回撤/胜率）不再导出（问题 5）
          - 评分值 round(2)（问题 5a）
          - 表头蓝底白字 + 标准概览（问题 1/2）
        """
        import tempfile
        import unittest.mock as mock
        import pandas as pd
        from datetime import datetime as _dt

        from export_daily_evaluation import export_daily_evaluation

        fake_primary = {
            'df_basic': pd.DataFrame([{
                '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'PC001',
                '发行机构销售代码': 'XS001', '母产品名称': '产品A', '子产品名称': '产品A-子',
                '发行机构类型': '城商行', '发行机构': '天津银行', '募集方式': '公募',
                '产品实际成立日期': '2025-09-29', '产品实际结束日期': '2026-10-08',
                '实际募集情况说明': '有公告有数据', '风险等级': '二级（中低风险）',
                '投资性质': '固定收益类', '投资性质二级': '固收增强类',
                '开放类型': '封闭式', '募集币种': '人民币',
                '最短持有期限（天）': 374, '是否初始份额': '否',
                '是否多份额': '是', '子产品主标识': '是',
            }]),
            'main_anchors': {
                's1': {'peerProductType': '固收增强类', 'peerSameTermProductType': '固收增强5'},
            },
            'score_hits': {
                's1': {'strategyComprehensiveEvaluationScore': '85.42321477419364'},
            },
            'sub_ids': ['s1'],
        }
        with mock.patch(
            'export_daily_evaluation.query_daily_evaluation_primary',
            return_value=fake_primary,
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                path = export_daily_evaluation(
                    categories=['main', 'score'],
                    output_dir=tmpdir,
                    output_prefix='冒烟',
                    target_date='2026-08-10',
                    auto_check=False,  # 检查管线已在真实导出中验证
                    business_categories=[
                        '理财产品收益评价结果表',
                        '理财产品风险评价结果表',
                        '理财产品综合评价结果表',
                    ],
                    business_topics=['评价评分'],
                )

                self.assertIsNotNone(path)
                self.assertTrue(os.path.exists(path))

                from openpyxl import load_workbook
                wb = load_workbook(path)
                try:
                    # Sheet 结构遵循统一导出入口：概览/确认/数据底稿
                    self.assertIn('数据底稿', wb.sheetnames)
                    self.assertIn('导出概览', wb.sheetnames)

                    ws = wb['数据底稿']
                    # 表头蓝底白字（问题 2）
                    header_cell = ws.cell(row=1, column=1)
                    self.assertTrue(header_cell.font.bold)
                    self.assertEqual(header_cell.fill.fgColor.rgb, '004472C4')

                    headers = [ws.cell(row=1, column=j).value for j in range(1, ws.max_column + 1)]
                    # v1.3 修复后列序：主键 → 基础信息 → 同类锚点 → 评分
                    self.assertEqual(headers[0], '产品ID')
                    self.assertEqual(headers[1], '子产品ID')
                    # 基础信息保留（v1.3 修复：字段范围含"基础信息"时豁免业务分类过滤）
                    for basic in ['登记编码', '母产品名称', '子产品名称', '产品实际成立日期',
                                  '产品实际结束日期', '实际募集情况说明', '风险等级', '发行机构']:
                        self.assertIn(basic, headers, f'基础信息字段 {basic} 应保留')
                    # 基础信息在同类锚点之前
                    self.assertLess(headers.index('登记编码'), headers.index('同类产品类型'))
                    self.assertIn('同类产品类型', headers)
                    self.assertIn('同类同期限产品类型', headers)
                    self.assertIn('策略综合评价评分', headers)
                    # 无关字段仍不导出（问题 5）
                    for bad in ['产品状态', '未插值最新净值日期', '回撤修复天数', '破净率',
                                '胜率', '规模日期', '最新规模']:
                        self.assertNotIn(bad, headers, f'无关字段 {bad} 不应导出')

                    # 评分值已 round(2)（问题 5a）
                    score_col = headers.index('策略综合评价评分') + 1
                    self.assertEqual(ws.cell(row=2, column=score_col).value, 85.42)
                    self.assertEqual(ws.cell(row=2, column=score_col).number_format, '0.00')

                    # 概览 sheet 包含用户需求/确认记录/任务计时（问题 1）
                    overview_ws = wb['导出概览']
                    overview_text = ' '.join(
                        str(c.value) for row in overview_ws.iter_rows() for c in row if c.value
                    )
                    self.assertIn('任务开始时间', overview_text)
                    self.assertIn('任务结束时间', overview_text)
                    self.assertIn('任务用时', overview_text)
                    self.assertIn('用户原始需求', overview_text)
                    self.assertIn('评分结果范围', overview_text)
                    self.assertIn('评分组合（强制选择）', overview_text)
                    self.assertIn('辅助业务小类', overview_text)
                    self.assertIn('业务大类', overview_text)
                finally:
                    wb.close()

    def test_score_scope_filters_categories(self):
        """评分结果范围裁剪（问题 6）：risk 范围仅导出风险评分列"""
        from daily_evaluation_fields import SCORE_CATEGORY_MAP
        from export_daily_evaluation import _reorder_columns
        import pandas as pd

        # 构造含三类评分的 DataFrame（中文化列名）
        from es_client import en_to_cn
        cols = ['产品ID', '子产品ID', '同类产品类型', '同类同期限产品类型']
        for cat_fields in SCORE_CATEGORY_MAP.values():
            for f in cat_fields:
                cols.append(en_to_cn(f, default=f))
        df = pd.DataFrame({c: [1] for c in cols})

        reordered = _reorder_columns(df, score_scope='risk')
        score_headers = [c for c in reordered.columns if '评分' in str(c)]
        # 仅风险评价的 12 个评分列
        risk_cn = {en_to_cn(f, default=f) for f in SCORE_CATEGORY_MAP['risk']}
        self.assertEqual(set(score_headers), risk_cn)
        # 收益/综合评分列不在
        return_cn = {en_to_cn(f, default=f) for f in SCORE_CATEGORY_MAP['return']}
        self.assertFalse(return_cn & set(score_headers))

    def test_merge_with_mysql_primary_keeps_unmatched(self):
        """ES 未命中保留（问题 2）：无评分/无锚点的产品仍保留"""
        from daily_evaluation_utils import merge_with_mysql_primary
        import pandas as pd

        result = {
            'df_basic': pd.DataFrame([{
                '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'PC001',
                '母产品名称': '产品A', '子产品名称': '产品A-子',
                '产品实际成立日期': '2025-09-29',
            }, {
                '产品ID': 'p2', '子产品ID': 's2', '登记编码': 'PC002',
                '母产品名称': '产品B', '子产品名称': '产品B-子',
                '产品实际成立日期': '2025-01-01',
            }]),
            'main_anchors': {'s1': {'peerProductType': '固收增强类'}},
            'score_hits': {'s1': {'strategyComprehensiveEvaluationScore': 85.42}},
            'sub_ids': ['s1', 's2'],
        }
        records = merge_with_mysql_primary(result)
        self.assertEqual(len(records), 2)  # s2 未命中 ES 但保留
        rec2 = [r for r in records if r['子产品ID'] == 's2'][0]
        self.assertIsNone(rec2.get('peerProductType'))
        self.assertIsNone(rec2.get('strategyComprehensiveEvaluationScore'))
        self.assertEqual(rec2['母产品名称'], '产品B')


# ============================================================
# 测试 7: v1.6 击败比率 / 文件命名 / 专项检查规则回归
# ============================================================

class TestDailyEvaluationV16BeatRate(unittest.TestCase):
    """v1.6 回归：击败比率转换/列名后缀 / 文件命名规范 / R_DE_* 专项检查规则"""

    # ---------- 字段识别 ----------
    def test_is_beat_rate_field(self):
        """击败比率英文字段识别（含 beatRate，排除 beatRateScore）"""
        from daily_evaluation_fields import is_beat_rate_field
        self.assertTrue(is_beat_rate_field('returnPredictionModelScore_peerBeatRate'))
        self.assertTrue(is_beat_rate_field('returnPredictionModelScore_beatRate'))
        self.assertTrue(is_beat_rate_field('1y_annualizedReturn_peerSameTerm_beatRate'))
        # beatRateScore 是 0-100 评分，不是 0-1 比率
        self.assertFalse(is_beat_rate_field('1y_annualizedReturn_peer_beatRateScore'))
        self.assertFalse(is_beat_rate_field('returnPredictionModelScore'))
        self.assertFalse(is_beat_rate_field(''))

    def test_is_beat_rate_cn_column(self):
        """击败比率中文字段识别（含击败/跑赢比率，排除评分列）"""
        from daily_evaluation_fields import is_beat_rate_cn_column
        self.assertTrue(is_beat_rate_cn_column('收益预测模型评分同类跑赢比率'))
        self.assertTrue(is_beat_rate_cn_column('收益预测模型评分同类跑赢比率（%）'))
        self.assertTrue(is_beat_rate_cn_column('近1年年化收益率同类击败比率'))
        # "XX同类击败比率评分" 是 0-100 评分列，不按击败比率处理
        self.assertFalse(is_beat_rate_cn_column('近1年年化收益率同类击败比率评分'))
        self.assertFalse(is_beat_rate_cn_column('收益预测模型评分'))

    # ---------- 数值转换 ----------
    def test_normalize_beat_rates_no_scale(self):
        """击败比率不做 ×100（ES 端已是 0-100 百分数），仅 round(2)；非比率字段不受影响"""
        from daily_evaluation_utils import normalize_beat_rates
        recs = [{
            'subId': 's1',
            'returnPredictionModelScore_peerBeatRate': 65.10989010989012,
            'returnPredictionModelScore': 85.4232,
            '1y_annualizedReturn_peer_beatRateScore': 88.0,  # 评分列不变
        }]
        normalize_beat_rates(recs)
        self.assertEqual(recs[0]['returnPredictionModelScore_peerBeatRate'], 65.11)
        self.assertEqual(recs[0]['returnPredictionModelScore'], 85.4232)
        self.assertEqual(recs[0]['1y_annualizedReturn_peer_beatRateScore'], 88.0)

    def test_normalize_beat_rates_range(self):
        """0/100 边界允许；>100 越界按原值导出（由 R_DE_BEAT_RATE_RANGE 检查捕获）"""
        from daily_evaluation_utils import normalize_beat_rates
        recs = [{
            'subId': 's1',
            'returnPredictionModelScore_peerBeatRate': 0.0,
            'riskPredictionModelScore_peerBeatRate': 100.0,
        }, {
            'subId': 's2',
            'returnPredictionModelScore_peerBeatRate': 150.0,  # 越界：按原值保留
        }]
        normalize_beat_rates(recs)
        self.assertEqual(recs[0]['returnPredictionModelScore_peerBeatRate'], 0.0)
        self.assertEqual(recs[0]['riskPredictionModelScore_peerBeatRate'], 100.0)
        self.assertEqual(recs[1]['returnPredictionModelScore_peerBeatRate'], 150.0)

    def test_append_beat_rate_suffix(self):
        """击败比率中文列名追加（%）后缀；评分列/评分型击败列不追加"""
        from daily_evaluation_utils import append_beat_rate_suffix
        recs = [{
            '收益预测模型评分同类跑赢比率': 85.0,
            '收益预测模型评分': 85.3,
            '近1年年化收益率同类击败比率评分': 88.0,
            '登记编码': 'C001',
        }]
        out = append_beat_rate_suffix(recs)[0]
        self.assertIn('收益预测模型评分同类跑赢比率（%）', out)
        self.assertNotIn('收益预测模型评分同类跑赢比率', out)
        self.assertEqual(out['收益预测模型评分'], 85.3)
        self.assertIn('近1年年化收益率同类击败比率评分', out)
        self.assertIn('登记编码', out)
        self.assertEqual(out['收益预测模型评分同类跑赢比率（%）'], 85.0)

    # ---------- 文件命名规范 ----------
    def test_export_filename_convention(self):
        """导出文件名 = {项目名称}_导出_{14位时间戳}.xlsx"""
        import tempfile
        import unittest.mock as mock
        import pandas as pd
        import re

        from export_daily_evaluation import export_daily_evaluation

        fake_primary = {
            'df_basic': pd.DataFrame([{
                '产品ID': 'p1', '子产品ID': 's1', '登记编码': 'PC001',
                '发行机构销售代码': 'XS001', '母产品名称': '产品A', '子产品名称': '产品A-子',
                '产品实际成立日期': '2025-09-29',
            }]),
            'main_anchors': {'s1': {'peerProductType': '固收增强类'}},
            'score_hits': {'s1': {'returnPredictionModelScore': 85.4}},
            'sub_ids': ['s1'],
        }
        with mock.patch(
            'export_daily_evaluation.query_daily_evaluation_primary',
            return_value=fake_primary,
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                path = export_daily_evaluation(
                    categories=['main', 'score'],
                    output_dir=tmpdir,
                    output_prefix='测试项目',
                    target_date='2026-08-21',
                    auto_check=False,
                    score_pairs=['收益评分+收益评分击败'],
                )
                self.assertIsNotNone(path)
                base = os.path.basename(path)
                # {项目名称}_导出_{YYYYMMDDHHMMSS}.xlsx（无中间后缀）
                m = re.match(r'^测试项目_导出_\d{14}\.xlsx$', base)
                self.assertIsNotNone(m, f'文件名不符合规范: {base}')

    # ---------- R_DE_* 专项检查规则 ----------
    def test_de_rules_registered(self):
        """R_DE_BEAT_RATE_RANGE / R_DE_BEAT_RATE_TYPE / R_DE_COLUMN_ORDER 已注册"""
        from check_rules import load_all_rules, get_rule
        load_all_rules(force=True)
        for rid in ('R_DE_BEAT_RATE_RANGE', 'R_DE_BEAT_RATE_TYPE', 'R_DE_COLUMN_ORDER'):
            self.assertIsNotNone(get_rule(rid), f'{rid} 未注册')

    def test_de_beat_rate_range_check(self):
        """R_DE_BEAT_RATE_RANGE：0-100 含边界通过；越界失败"""
        import pandas as pd
        from check_rules.daily_evaluation_rules import check_beat_rate_range
        from check_rules.base_rule import CheckContext

        ok_df = pd.DataFrame({
            '产品ID': ['p1'],
            '收益预测模型评分同类跑赢比率（%）': [0.0],
            '风险预测模型评分同类跑赢比率（%）': [100.0],
        })
        r1 = check_beat_rate_range(ok_df, CheckContext())
        self.assertTrue(r1.passed)

        bad_df = pd.DataFrame({
            '产品ID': ['p1'],
            '收益预测模型评分同类跑赢比率（%）': [101.5],
        })
        r2 = check_beat_rate_range(bad_df, CheckContext())
        self.assertFalse(r2.passed)
        self.assertGreater(len(r2.anomalies), 0)

    def test_de_beat_rate_type_check(self):
        """R_DE_BEAT_RATE_TYPE：非空必须可转数值，允许空值"""
        import pandas as pd
        from check_rules.daily_evaluation_rules import check_beat_rate_numeric_type
        from check_rules.base_rule import CheckContext

        ok_df = pd.DataFrame({
            '产品ID': ['p1', 'p2'],
            '收益预测模型评分同类跑赢比率（%）': [85.0, None],  # 允许空值
        })
        r1 = check_beat_rate_numeric_type(ok_df, CheckContext())
        self.assertTrue(r1.passed)

        bad_df = pd.DataFrame({
            '产品ID': ['p1'],
            '收益预测模型评分同类跑赢比率（%）': ['abc'],  # 无法转数值
        })
        r2 = check_beat_rate_numeric_type(bad_df, CheckContext())
        self.assertFalse(r2.passed)

    def test_de_column_order_check(self):
        """R_DE_COLUMN_ORDER：§4.2/§4.7.2 列序通过；评分击败错位失败"""
        import pandas as pd
        from daily_evaluation_fields import (
            SCORE_PAIR_ORDER, SCORE_PAIR_OPTIONS, FIELD_CN,
            OUTPUT_BASIC_ORDER, OUTPUT_ES_ANCHOR_ORDER,
        )
        from check_rules.daily_evaluation_rules import check_column_order
        from check_rules.base_rule import CheckContext

        cols = list(OUTPUT_BASIC_ORDER) + ['同类产品类型', '同类同期限产品类型']
        for p in SCORE_PAIR_ORDER:
            for f in SCORE_PAIR_OPTIONS[p]:
                cn = FIELD_CN.get(f, f)
                if f.lower().endswith('beatrate'):
                    cn += '（%）'
                cols.append(cn)
        ok_df = pd.DataFrame({c: [1] for c in cols})
        r1 = check_column_order(ok_df, CheckContext())
        self.assertTrue(r1.passed)

        # 把"收益预测模型评分"与其"同类跑赢比率（%）"对调 → 应失败
        bad_cols = list(cols)
        si = bad_cols.index('收益预测模型评分')
        bi = bad_cols.index('收益预测模型评分同类跑赢比率（%）')
        bad_cols[si], bad_cols[bi] = bad_cols[bi], bad_cols[si]
        r2 = check_column_order(pd.DataFrame({c: [1] for c in bad_cols}), CheckContext())
        self.assertFalse(r2.passed)

    # ---------- 写入样式 ----------
    def test_write_main_sheet_beat_rate_format(self):
        """击败比率列 number_format='00.00'；评分列 0.00"""
        import tempfile
        import pandas as pd
        from export_daily_evaluation import _write_main_sheet

        df = pd.DataFrame({
            '收益预测模型评分': [85.42],
            '收益预测模型评分同类跑赢比率（%）': [85.0],
        })
        with tempfile.TemporaryDirectory() as tmpdir:
            out = os.path.join(tmpdir, 't.xlsx')
            wb = _write_main_sheet(df, out)
            self.assertIsNotNone(wb)
            ws = wb['数据底稿']
            headers = [ws.cell(row=1, column=j).value for j in range(1, ws.max_column + 1)]
            score_col = headers.index('收益预测模型评分') + 1
            beat_col = headers.index('收益预测模型评分同类跑赢比率（%）') + 1
            self.assertEqual(ws.cell(row=2, column=score_col).number_format, '0.00')
            self.assertEqual(ws.cell(row=2, column=beat_col).number_format, '00.00')


# ============================================================
# pytest 入口
# ============================================================

class TestManualWorkbookProtection(unittest.TestCase):
    """历史工具只能补空分类，并应保持人工工作簿的内容和文件。"""

    def _run_fill(self, values):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from openpyxl import Workbook, load_workbook
        import fill_business_category as filler
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / 'manual.xlsx'
            wb = Workbook()
            ws = wb.active
            ws.title = '全字段清单'
            ws.append(['总序号', '索引', '索引内序号', '英文字段', '中文字段',
                       '类型', '业务含义', '业务大类', '业务小类', '备注'])
            for i, (major, minor) in enumerate(values, 1):
                ws.append([i, 'evaluates', i, 'field' + str(i), '字段', 'text', '', major, minor, '人工备注'])
            wb.save(target)
            wb.close()
            working = load_workbook(target)
            with patch.object(filler, 'ES_FILE', target), \
                    patch.object(filler, 'load_param_table_mapping', return_value=({}, {})), \
                    patch.object(filler, 'match_field', return_value='自动建议大类'), \
                    patch.object(filler, 'load_workbook', return_value=working), \
                    patch.object(working, 'save', wraps=working.save) as saved:
                filler.main()
                save_count = saved.call_count
            result = load_workbook(target, read_only=True)
            rows = list(result['全字段清单'].values)[1:]
            result.close()
            return rows, save_count

    def test_fill_keeps_manual_categories_and_only_fills_empty_major(self):
        rows, saves = self._run_fill([('人工大类', '人工小类'), (None, '已有小类')])
        self.assertEqual(rows[0][7:9], ('人工大类', '人工小类'))
        self.assertEqual(rows[1][7:9], ('自动建议大类', '已有小类'))
        self.assertEqual(saves, 1)

    def test_complete_manual_classification_does_not_save(self):
        rows, saves = self._run_fill([('人工大类', '人工小类')])
        self.assertEqual(saves, 0)
        self.assertEqual(rows[0][7:9], ('人工大类', '人工小类'))

    def test_chinese_rank_score_suffix_has_meaning(self):
        from export_es_field_dict import derive_dynamic_cn_and_meaning
        for suffix, expected in [('peer_排名评分', '同类排名评分'),
                                 ('peerSameTerm_排名评分', '同类同期限排名评分')]:
            field = 'sinceInception_calmarRatio_' + suffix
            cn, meaning = derive_dynamic_cn_and_meaning(
                field, 'peer', {'calmarRatio': '卡玛比率'}, {'sinceInception': '成立以来'})
            self.assertEqual(cn, '成立以来卡玛比率' + expected)
            self.assertEqual(meaning, cn)

    def test_direct_export_writer_preserves_existing_file_bytes(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import export_es_field_dict as exporter
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / 'manual.xlsx'
            original = b'Existing manual classifications must survive'
            target.write_bytes(original)
            with patch.object(exporter, 'OUTPUT_FILE', target):
                with self.assertRaisesRegex(FileExistsError, '另存'):
                    exporter.write_excel([], [], {})
            self.assertEqual(target.read_bytes(), original)

    def test_derived_dictionary_separates_live_and_retained_counts(self):
        from export_data_dictionary import gen_es_xlsx
        fields = [['1', 'evaluates_peer（同类对比）', '1', 'oldField', '旧字段',
                   'text', '', '人工大类', '人工小类', '']]
        summary = [['evaluates_peer', '同类对比', '同类产品对比', '88000', '1']]
        snapshot = {'mappings': {'evaluates_peer': {'newField': {'type': 'text'},
                                                     'subId': {'type': 'keyword'}}},
                    'counts': {'evaluates_peer': 1905}}
        wb = gen_es_xlsx(fields, summary, [['人工小类', '1', '100.0%']],
                         es_snapshot=snapshot)
        self.assertIn('业务小类汇总', wb.sheetnames)
        self.assertEqual(wb['业务小类汇总'].cell(1, 1).value, '业务小类')
        headers = list(next(wb['索引汇总'].values))
        self.assertEqual(headers[-3:], ['当前文档数', '保留字段记录数', '当前mapping字段数'])
        self.assertEqual(list(wb['索引汇总'].values)[1][-3:], (1905, 1, 2))
        wb.close()

    def test_dictionary_snapshot_stops_when_es_unavailable(self):
        from unittest.mock import patch
        from export_data_dictionary import read_es_snapshot
        with patch('export_es_field_dict._es_get', side_effect=OSError('unavailable')):
            with self.assertRaisesRegex(RuntimeError, '停止生成'):
                read_es_snapshot([['evaluates_peer', '同类对比', '', '', '1']])

    def test_dictionary_snapshot_only_collects_mapping_and_count(self):
        from unittest.mock import patch
        from export_data_dictionary import read_es_snapshot
        mapping = {'evaluates_peer': {'mappings': {'properties': {'subId': {'type': 'keyword'}}}}}
        with patch('export_es_field_dict._es_get', side_effect=[mapping, {'count': 1905}]) as get:
            snapshot = read_es_snapshot([['evaluates_peer', '同类对比', '', '88000', '2']])
        self.assertEqual(snapshot['counts']['evaluates_peer'], 1905)
        self.assertEqual(list(snapshot['mappings']['evaluates_peer']), ['subId'])
        self.assertTrue(get.call_args_list[0].args[0].endswith('/evaluates_peer/_mapping'))
        self.assertTrue(get.call_args_list[1].args[0].endswith('/evaluates_peer/_count'))


class TestLatestManualBusinessClassification(unittest.TestCase):
    """人工字段清单是业务分类来源，新增分类必须能实际选择、过滤和中文化。"""

    def test_runtime_mapping_matches_workbook(self):
        import openpyxl
        import es_field_business_map as mapping
        from pathlib import Path
        source = Path(__file__).resolve().parents[1] / '1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx'
        wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
        try:
            for row in wb['全字段清单'].iter_rows(min_row=2, values_only=True):
                if not row[3]:
                    continue
                en = str(row[3]).strip()
                self.assertEqual(mapping.FIELD_BUSINESS_CATEGORY.get(en), str(row[7]).strip(), en)
                self.assertEqual(mapping.FIELD_BUSINESS_SUB_CATEGORY.get(en), str(row[8]).strip(), en)
                self.assertEqual(mapping.FIELD_CN.get(en), str(row[4]).strip(), en)
        finally:
            wb.close()

    def test_new_category_is_selectable_and_grouped(self):
        from daily_evaluation_fields import (
            BUSINESS_CATEGORIES, BUSINESS_CATEGORY_OUTPUT_ORDER,
            require_business_selection, get_fields_by_business, group_fields_by_index,
        )
        category = '理财产品费率信息表'
        self.assertIn(category, BUSINESS_CATEGORIES)
        self.assertIn(category, BUSINESS_CATEGORY_OUTPUT_ORDER)
        cats, _ = require_business_selection([category], [])
        self.assertIn(category, cats)
        fields = get_fields_by_business([category], [])
        self.assertIn('fixedManagementFee', fields)
        self.assertIn('fixedManagementFee', group_fields_by_index(fields)['fee'])

    def test_mixed_language_rank_score_survives_selection(self):
        from unittest import mock
        from daily_evaluation_fields import get_fields_by_sub_category, group_fields_by_index, should_keep_field_by_business
        en = 'sinceInception_calmarRatio_peerSameTerm_排名评分'
        self.assertIn(en, get_fields_by_sub_category('同类同期限对比'))
        self.assertEqual(group_fields_by_index([en]), {'peer': [en]})
        self.assertTrue(should_keep_field_by_business(en, [], [], sub_categories=['同类同期限对比']))
        import daily_evaluation_utils as utils
        with mock.patch.object(utils, 'load_field_mapping_from_index', return_value={}):
            result = utils.rename_fields_to_cn([{en: '67.8'}])
        self.assertEqual(result, [{'成立以来卡玛比率同类同期限排名评分': '67.8'}])

    def test_legacy_export_cannot_overwrite_manual_workbook(self):
        from unittest import mock
        import tempfile
        from pathlib import Path
        import export_es_field_dict as exporter
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'manual.xlsx'
            source.write_bytes(b'manual classifications')
            with mock.patch.object(exporter, 'OUTPUT_FILE', source), \
                    mock.patch.object(exporter, 'load_hardcoded_maps', return_value=({}, {})), \
                    mock.patch.object(exporter, 'fetch_field_mapping_index', return_value={}), \
                    mock.patch.object(exporter, 'parse_md_business_meanings', return_value={}), \
                    mock.patch.object(exporter, 'INDEXES', []):
                with self.assertRaises(FileExistsError):
                    exporter.main()
            self.assertEqual(source.read_bytes(), b'manual classifications')


if __name__ == '__main__':
    unittest.main(verbosity=2)
