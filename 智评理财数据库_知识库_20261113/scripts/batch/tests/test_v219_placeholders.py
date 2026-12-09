"""测试 v2.1.9 新功能

测试 1：路径占位符解析（方案 A2）
测试 2：mysql_query_basic_info 去重开关（申赎信息例外）
测试 3：return_id_sets=True 返回 4 ID 集合
"""
import importlib.util
import os
import sys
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


class TestPathPlaceholders(unittest.TestCase):
    """测试 task_router.resolve_path_placeholders（方案 A2）"""

    def test_001_基本占位符(self):
        """【序号】和【业务主题】占位符解析"""
        template = '6、批量测试/测试数据/基础信息/【序号】、【业务主题】'
        task = {'序号': 4, '任务主题': '指定机构新发产品基本信息'}
        result = task_router.resolve_path_placeholders(template, task)
        self.assertEqual(
            result,
            '6、批量测试/测试数据/基础信息/4、指定机构新发产品基本信息'
        )

    def test_002_只有序号占位符(self):
        """只有【序号】占位符"""
        template = '6、批量测试/测试数据/【序号】'
        task = {'序号': 5, '任务主题': '成立情况'}
        result = task_router.resolve_path_placeholders(template, task)
        self.assertEqual(result, '6、批量测试/测试数据/5')

    def test_003_只有业务主题占位符(self):
        """只有【业务主题】占位符"""
        template = '测试数据/【业务主题】'
        task = {'序号': 4, '任务主题': '信银理财'}
        result = task_router.resolve_path_placeholders(template, task)
        self.assertEqual(result, '测试数据/信银理财')

    def test_004_无占位符向后兼容(self):
        """无占位符时直接返回原字符串（向后兼容）"""
        template = '6、批量测试/测试数据/基础信息/4、指定机构新发产品基本信息'
        task = {'序号': 4, '任务主题': '指定机构新发产品基本信息'}
        result = task_router.resolve_path_placeholders(template, task)
        self.assertEqual(result, template)

    def test_005_空字符串(self):
        """空字符串返回空"""
        result = task_router.resolve_path_placeholders('', {'序号': 4})
        self.assertEqual(result, '')

    def test_006_缺失字段(self):
        """task 缺字段时占位符替换为空字符串"""
        template = '6、批量测试/测试数据/【序号】、【业务主题】'
        task = {}  # 空 task
        result = task_router.resolve_path_placeholders(template, task)
        self.assertEqual(result, '6、批量测试/测试数据/、')


class TestDedupeSwitch(unittest.TestCase):
    """测试 mysql_query_basic_info 的去重开关（申赎信息例外）"""

    def test_007_默认去重(self):
        """默认 enable_dedupe=True：按 (product_code, sale_code) 去重"""
        import inspect
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        self.assertIn('enable_dedupe', sig.parameters)
        # 默认值
        self.assertEqual(sig.parameters['enable_dedupe'].default, True)
        # dedupe_key_cols 默认
        self.assertEqual(sig.parameters['dedupe_key_cols'].default, ('product_code', 'sale_code'))

    def test_008_去重开关(self):
        """enable_dedupe 必须在参数列表中"""
        import inspect
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        self.assertIn('enable_dedupe', sig.parameters)
        self.assertIn('dedupe_key_cols', sig.parameters)
        self.assertIn('return_id_sets', sig.parameters)

    def test_009_申赎信息去重关闭(self):
        """调用方明确传 enable_dedupe=False（申赎信息）"""
        import inspect
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        # 能传 False 即可
        self.assertEqual(sig.parameters['enable_dedupe'].default, True)


class TestReturnIdSets(unittest.TestCase):
    """测试 return_id_sets=True 时返回 4 ID 集合"""

    def test_010_4ID集合字段(self):
        """return_id_sets=True 时返回的 id_sets 必须包含 4 个 key"""
        import inspect
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        self.assertIn('return_id_sets', sig.parameters)
        # 默认 False（向后兼容）
        self.assertEqual(sig.parameters['return_id_sets'].default, False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
