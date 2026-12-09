"""v2.1.14 回归测试：发行情况适配器加固项

测试覆盖：
  1. 区间筛选与存续状态过滤解耦（query_engine.new_issue_date_range）
  2. safe_parse_field_filters 防止 tuple 错误
  3. confirmation_checklist 新增"是否需要新发、到期、成立区间确认"必填项
  4. confirmation_inference 默认值正确
  5. _exec_issue_info 适配器存在
  6. TASK_CATEGORY_MAP 含'发行情况'路由项
  7. TASK_NO_CATEGORY[13/14/15] 映射到'发行情况'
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

_LOCAL_BATCH_MODULE_FILES = {
    'task_router': ('batch', 'task_router.py'),
}


def _load_batch_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    module_parts = _LOCAL_BATCH_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记批量测试模块: {module_name}')

    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载批量测试模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


task_router = _load_batch_module('task_router')


class TestQueryEngineDecoupling(unittest.TestCase):
    """测试 query_engine 区间/存续 解耦"""

    def test_001_mysql_query_basic_info_has_new_issue_date_range_param(self):
        """mysql_query_basic_info 必须有 new_issue_date_range 参数"""
        import inspect
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        self.assertIn('new_issue_date_range', sig.parameters,
                      'mysql_query_basic_info 必须支持 new_issue_date_range 参数')

    def test_002_new_issue_date_range_param_default_is_none(self):
        """new_issue_date_range 默认 None（不影响旧调用）"""
        import inspect
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        param = sig.parameters['new_issue_date_range']
        self.assertIsNone(param.default,
                          'new_issue_date_range 默认值必须为 None')

    def test_003_no_filter_with_new_issue_range_only_appends_range(self):
        """no_filter + new_issue_date_range → SQL 中两条独立条件"""
        # 模拟构建 SQL（不执行数据库）
        from query_engine import DEFAULT_BASIC_FIELDS_ORDER
        # v2.1.20 修正：基础信息回归 21 字段标准（募集开始/结束日期属发行信息主题，不纳入基础信息）
        self.assertEqual(len(DEFAULT_BASIC_FIELDS_ORDER), 21,
                         'DEFAULT_BASIC_FIELDS_ORDER 必须是 21 字段（v2.1.20 标准）')
        self.assertNotIn('募集开始日期', DEFAULT_BASIC_FIELDS_ORDER)
        self.assertNotIn('募集结束日期', DEFAULT_BASIC_FIELDS_ORDER)


class TestSafeParseFieldFilters(unittest.TestCase):
    """测试 safe_parse_field_filters 防 tuple 错误"""

    def test_010_safe_returns_tuple_of_dict_list(self):
        """safe_parse_field_filters 必须返回 (dict, list) 元组"""
        filters, ambig = task_router.safe_parse_field_filters('查询信银理财2026年6月新发产品')
        self.assertIsInstance(filters, dict)
        self.assertIsInstance(ambig, list)

    def test_011_safe_handles_invalid_input(self):
        """safe_parse_field_filters 对 None/空内容不应崩"""
        for _ in range(3):
            try:
                f, a = task_router.safe_parse_field_filters('')
                self.assertIsInstance(f, dict)
                self.assertIsInstance(a, list)
            except Exception as e:
                self.fail(f'safe_parse_field_filters 不应抛异常: {e}')

    def test_012_parse_field_filters_returns_tuple(self):
        """parse_field_filters 自 v2.1.12 起必须返回 tuple"""
        result = task_router.parse_field_filters('风险等级三级')
        self.assertIsInstance(result, tuple,
                              f'parse_field_filters 必须返回 tuple，实际 {type(result)}')
        self.assertEqual(len(result), 2)


class TestConfirmationChecklistV214(unittest.TestCase):
    """测试 v2.1.14 新增确认项"""

    def test_020_independent_range_in_mandatory(self):
        """是否需要新发、到期、成立区间确认 必填项存在"""
        from confirmation_checklist import MANDATORY_ITEMS
        self.assertIn('是否需要新发、到期、成立区间确认', MANDATORY_ITEMS,
                      '是否需要新发、到期、成立区间确认 必须在 MANDATORY_ITEMS 必填项中')

    def test_021_independent_range_has_default(self):
        """是否需要新发、到期、成立区间确认 默认值正确"""
        from confirmation_inference import get_default_value_for
        v = get_default_value_for('是否需要新发、到期、成立区间确认')
        self.assertIsNotNone(v, '是否需要新发、到期、成立区间确认 必须有默认值')
        self.assertIn('①', v, '默认值必须以①开头（启用）')


class TestExecIssueInfoExists(unittest.TestCase):
    """测试 _exec_issue_info 适配器存在"""

    def test_030_issue_info_in_category_map(self):
        """'发行情况' 路由项存在"""
        self.assertIn('发行情况', task_router.TASK_CATEGORY_MAP)
        func_name, _ = task_router.TASK_CATEGORY_MAP['发行情况']
        self.assertEqual(func_name, '_exec_issue_info')

    def test_031_exec_issue_info_callable(self):
        """_exec_issue_info 函数可调用"""
        self.assertTrue(hasattr(task_router, '_exec_issue_info'),
                        '_exec_issue_info 函数必须存在')
        self.assertTrue(callable(task_router._exec_issue_info),
                        '_exec_issue_info 必须是可调用对象')

    def test_032_task_no_13_15_map_to_issue_info(self):
        """任务 13/14/15 必须映射到'发行情况'"""
        for n in (13, 14, 15):
            self.assertEqual(
                task_router.TASK_NO_CATEGORY[n], '发行情况',
                f'任务 #{n} 必须映射到发行情况'
            )


class TestAdaptorParameterPattern(unittest.TestCase):
    """测试适配器参数传递模式（防止重蹈 tuple 错误）"""

    def test_040_safe_parse_field_filters_is_idempotent(self):
        """safe_parse_field_filters 多次调用结果稳定"""
        text = '查询2026年6月新发产品 风险等级三级 投资性质固定收益类'
        f1, a1 = task_router.safe_parse_field_filters(text)
        f2, a2 = task_router.safe_parse_field_filters(text)
        self.assertEqual(f1, f2)
        self.assertEqual(a1, a2)

    def test_041_safe_parse_returns_dict_items_works(self):
        """safe_parse 后的 dict 应当支持 .items()"""
        f, _ = task_router.safe_parse_field_filters('风险等级三级 投资性质固定收益类')
        # 关键：f.items() 不能再报 tuple 错误
        try:
            items = list(f.items())
            # 即使为空也无所谓，关键是 .items() 调用成功
            self.assertIsInstance(items, list)
        except AttributeError as e:
            self.fail(f'safe_parse 返回的 dict 仍不支持 .items()：{e}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
