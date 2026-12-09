"""测试 task_router 的机构类型解析（v2.1.7 规范）

规范：
  - 含"理财"的机构类型 → 专指理财子（不含母行本体）
  - 含"银行/行"的机构类型 → 专指银行本体（不含理财子）
  - "理财公司"（泛指）= 5 类理财子（bc=1-5）
  - "全市场"= valid=1 全部

数据来源：lh_dc_wealth_org.bank_classification（数字 1-18）
标签字典：lh_dc_wealth_constant_dict (dict_type='bank_classification')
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


class TestOrgTypeKeywords(unittest.TestCase):
    """测试 ORG_TYPE_KEYWORDS 字典映射（v2.1.7 规范）"""

    def test_001_含理财的关键词专指理财子(self):
        """含"理财"的所有关键词必须专指理财子（不含母行本体）"""
        含理财_专指理财子 = {
            '国有理财公司': ['国有行理财子'],
            '国有理财': ['国有行理财子'],
            '股份理财公司': ['股份行理财子'],
            '股份理财': ['股份行理财子'],
            '城商理财公司': ['城商行理财子'],
            '城商理财': ['城商行理财子'],
            '农商理财公司': ['农商行理财子'],
            '农商理财': ['农商行理财子'],
            '合资理财公司': ['合资行理财子'],
            '合资理财': ['合资行理财子'],
        }
        for keyword, expected_labels in 含理财_专指理财子.items():
            with self.subTest(keyword=keyword):
                actual = task_router.ORG_TYPE_KEYWORDS.get(keyword)
                self.assertIsNotNone(actual, f'{keyword} 必须在 ORG_TYPE_KEYWORDS 中')
                # 必须专指理财子，不含母行本体
                self.assertNotIn('国有银行', actual, f'{keyword} 不应包含国有银行（专指理财子）')
                self.assertNotIn('股份制银行', actual, f'{keyword} 不应包含股份制银行')
                self.assertNotIn('城商行', actual, f'{keyword} 不应包含城商行')
                self.assertNotIn('农商行', actual, f'{keyword} 不应包含农商行')
                # 标签必须与预期一致
                self.assertEqual(sorted(actual), sorted(expected_labels),
                                 f'{keyword} 应映射到 {expected_labels}')

    def test_002_含银行行的关键词专指银行本体(self):
        """含"银行/行"的关键词必须专指银行本体（不含理财子）"""
        含银行本体 = {
            '国有银行': ['国有银行'],
            '股份制银行': ['股份制银行'],
            '城商行': ['城商行'],
            '农商行': ['农商行'],
        }
        for keyword, expected_labels in 含银行本体.items():
            with self.subTest(keyword=keyword):
                actual = task_router.ORG_TYPE_KEYWORDS.get(keyword)
                self.assertIsNotNone(actual, f'{keyword} 必须在 ORG_TYPE_KEYWORDS 中')
                # 必须专指银行本体，不含理财子
                self.assertNotIn('国有行理财子', actual, f'{keyword} 不应包含国有行理财子')
                self.assertNotIn('股份行理财子', actual, f'{keyword} 不应包含股份行理财子')
                self.assertNotIn('城商行理财子', actual, f'{keyword} 不应包含城商行理财子')
                self.assertNotIn('农商行理财子', actual, f'{keyword} 不应包含农商行理财子')
                self.assertEqual(sorted(actual), sorted(expected_labels))

    def test_003_理财公司泛指是None(self):
        """'理财公司'（泛指）必须是 None（由 resolve_org_ids 展开为 5 类）"""
        self.assertIsNone(
            task_router.ORG_TYPE_KEYWORDS['理财公司'],
            "理财公司（泛指）必须是 None，触发 None 分支展开 5 类理财子"
        )

    def test_004_5个精确单值key(self):
        """5 个精确单值 key 必须存在且映射到自己"""
        单值keys = ['国有行理财子', '股份行理财子', '城商行理财子', '农商行理财子', '合资行理财子']
        for k in 单值keys:
            with self.subTest(key=k):
                actual = task_router.ORG_TYPE_KEYWORDS.get(k)
                self.assertEqual(actual, [k], f'{k} 必须映射到自己')


class TestBankClassificationDict(unittest.TestCase):
    """测试 BANK_CLASSIFICATION_DICT 完整性"""

    def test_005_完整18条字典(self):
        """必须有 18 条（bc=1-18）"""
        self.assertEqual(len(task_router.BANK_CLASSIFICATION_DICT), 18)

    def test_006_关键映射正确(self):
        """关键映射必须正确"""
        self.assertEqual(task_router.BANK_CLASSIFICATION_DICT[1], '国有行理财子')
        self.assertEqual(task_router.BANK_CLASSIFICATION_DICT[5], '合资行理财子')
        self.assertEqual(task_router.BANK_CLASSIFICATION_DICT[6], '国有银行')
        self.assertEqual(task_router.BANK_CLASSIFICATION_DICT[7], '股份制银行')
        self.assertEqual(task_router.BANK_CLASSIFICATION_DICT[8], '城商行')
        self.assertEqual(task_router.BANK_CLASSIFICATION_DICT[9], '农商行')

    def test_007_反向映射(self):
        """BANK_CLASSIFICATION_LABEL_TO_VALUE 必须存在且互逆"""
        reverse = task_router.BANK_CLASSIFICATION_LABEL_TO_VALUE
        self.assertEqual(reverse['国有行理财子'], 1)
        self.assertEqual(reverse['国有银行'], 6)
        self.assertEqual(reverse['股份制银行'], 7)
        # 互逆校验
        for v, label in task_router.BANK_CLASSIFICATION_DICT.items():
            self.assertEqual(reverse[label], v, f'反向映射不一致: {v} -> {label} -> {reverse[label]}')


class TestOrgTypeSQLGeneration(unittest.TestCase):
    """测试 SQL 生成的数字 IN（不是字符串 IN）"""

    def test_008_生成数字IN(self):
        """resolve_org_ids 必须生成 bank_classification IN (数字) 而不是 '字符串'"""
        import inspect
        import mydb_module as mm
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        db.connect_db()

        # 拦截 read_data，看 SQL 内容
        original_read_data = db.read_data
        captured_sqls = []

        def mock_read_data(sql, *args, **kwargs):
            captured_sqls.append(sql)
            return original_read_data(sql, *args, **kwargs)

        db.read_data = mock_read_data

        try:
            task_router.resolve_org_ids(None, '国有行理财子', db=db)
        finally:
            pass

        # 找到 lh_dc_wealth_org 的查询
        org_sql = [s for s in captured_sqls if 'lh_dc_wealth_org' in s]
        self.assertEqual(len(org_sql), 1, '应该只有 1 次 org 表查询')
        sql = org_sql[0]
        print('  [DEBUG] 生成的 SQL:', sql)
        # 关键：必须包含 bank_classification IN (1)，不能是 IN ('国有行理财子')
        self.assertIn('bank_classification IN (1)', sql,
                      f'SQL 必须包含数字 IN: {sql}')
        self.assertNotIn("'国有行理财子'", sql,
                        f'SQL 不应包含字符串 label: {sql}')

    def test_009_国有银行生数字6(self):
        """'国有银行' 关键词应生成 IN (6)"""
        import mydb_module as mm
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        db.connect_db()
        original = db.read_data
        captured = []
        db.read_data = lambda s, *a, **k: (captured.append(s), original(s, *a, **k))[1]
        task_router.resolve_org_ids(None, '国有银行', db=db)
        org_sql = [s for s in captured if 'lh_dc_wealth_org' in s][0]
        print('  [DEBUG] 国有银行 SQL:', org_sql)
        self.assertIn('bank_classification IN (6)', org_sql)
        self.assertNotIn("'国有银行'", org_sql)


if __name__ == '__main__':
    unittest.main(verbosity=2)
