"""Test v2.1.10 7 fixes"""
import importlib.util
import os
import sys
import unittest
import inspect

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


# Fix 1: 'min holding period' add '(day)' unit

class TestShortestHoldingPeriodFieldName(unittest.TestCase):
    """Fix 1: query_engine.py field name add '(day)'"""

    def test_001_default_set_has_day_unit(self):
        """DEFAULT_BASIC_FIELDS_CN should contain 'min holding period (day)'"""
        from query_engine import DEFAULT_BASIC_FIELDS_CN
        self.assertIn('\u6700\u77ed\u6301\u6709\u671f\u9650\uff08\u5929\uff09', DEFAULT_BASIC_FIELDS_CN)
        self.assertNotIn('\u6700\u77ed\u6301\u6709\u671f\u9650', DEFAULT_BASIC_FIELDS_CN)

    def test_002_default_order_has_day_unit(self):
        """DEFAULT_BASIC_FIELDS_ORDER should contain 'min holding period (day)'"""
        from query_engine import DEFAULT_BASIC_FIELDS_ORDER
        self.assertIn('\u6700\u77ed\u6301\u6709\u671f\u9650\uff08\u5929\uff09', DEFAULT_BASIC_FIELDS_ORDER)
        self.assertNotIn('\u6700\u77ed\u6301\u6709\u671f\u9650', DEFAULT_BASIC_FIELDS_ORDER)

    def test_003_product_dimension_order_has_day_unit(self):
        """PRODUCT_DIMENSION_FIELDS_ORDER should contain 'min holding period (day)'"""
        from query_engine import PRODUCT_DIMENSION_FIELDS_ORDER
        self.assertIn('\u6700\u77ed\u6301\u6709\u671f\u9650\uff08\u5929\uff09', PRODUCT_DIMENSION_FIELDS_ORDER)


# Fix 2: R015 survival mode extension

class TestSurvivalModeExtension(unittest.TestCase):
    """Fix 2: R015 supports no_date_established/no_filter"""

    def test_005_source_has_no_date_established(self):
        """compliance_rules.py should contain no_date_established mode support"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'compliance_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn("'no_date_established'", content)
        self.assertIn("'no_filter'", content)
        self.assertIn("'no_date_founded'", content)

    def test_006_source_has_no_filter_short_circuit(self):
        """no_filter mode should have short-circuit logic"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'compliance_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('is_no_filter', content)
        # Chinese: no_filter 模式
        self.assertIn('no_filter', content)


# Fix 3: R048 allow null

class TestR048NullValueHandling(unittest.TestCase):
    """Fix 3: R048 allow actual_raising_statement to be null"""

    def test_007_R048_no_null_anomaly(self):
        """R048 should not mark null as anomaly"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'shelf_and_distributor_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        idx = content.find("def check_raising_statement_not_5")
        if idx > 0:
            func_end = content.find("def ", idx + 10)
            func_body = content[idx:func_end]
            self.assertIn('if pd.isna(val):', func_body)
            # Chinese: 允许空值
            self.assertIn('continue', func_body)
            # Verify the "actual_raising_statement is null" anomaly is deleted
            self.assertNotIn("'\u5b9e\u9645\u52df\u96c6\u60c5\u51b5\u8bf4\u660e\u5b57\u6bb5\u4e3a\u7a7a'", func_body)

    def test_008_R048_recognize_raising_failed_cn(self):
        """R048 should recognize 'raising failed' (Chinese)"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'shelf_and_distributor_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        idx = content.find("def check_raising_statement_not_5")
        func_end = content.find("def ", idx + 10)
        func_body = content[idx:func_end]
        self.assertIn("'\u52df\u96c6\u5931\u8d25'", func_body)
        self.assertIn("'\u5931\u8d25'", func_body)


# Fix 4: R013 issuer type equivalence

class TestIssuerTypeEquivalence(unittest.TestCase):
    """Fix 4: R013 'state-owned bank subsidiary' equiv 'state-owned wealth mgmt'"""

    def test_009_R013_has_equivalence_mapping(self):
        """compliance_rules.py R013 should contain ISSUER_TYPE_EQUIVALENCE"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'compliance_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('ISSUER_TYPE_EQUIVALENCE', content)
        self.assertIn("'\u56fd\u6709\u884c\u7406\u8d22\u5b50'", content)
        self.assertIn("'\u56fd\u6709\u7406\u8d22\u516c\u53f8'", content)

    def test_010_equivalence_bidirectional(self):
        """'state-owned wealth mgmt' -> 'state-owned bank subsidiary'"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'compliance_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        # 定位实际字典定义（跳过前文注释中的 ISSUER_TYPE_EQUIVALENCE 字样）
        idx = content.find('ISSUER_TYPE_EQUIVALENCE = {')
        self.assertGreater(idx, 0, '必须存在 ISSUER_TYPE_EQUIVALENCE 字典定义')
        block_end = content.find('}', idx) + 1
        block = content[idx:block_end]
        self.assertIn("'\u56fd\u6709\u884c\u7406\u8d22\u5b50'", block)
        self.assertIn("'\u56fd\u6709\u7406\u8d22\u516c\u53f8'", block)


# Fix 5: R049 no_filter skip

class TestR049NoFilterSkip(unittest.TestCase):
    """Fix 5: R049 skip in no_filter mode"""

    def test_011_R049_has_no_filter_short_circuit(self):
        """R049 should have no_filter short-circuit"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'check_rules', 'shelf_and_distributor_rules.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        idx = content.find("def check_establish_date_validity")
        func_end = content.find("def ", idx + 10)
        func_body = content[idx:func_end]
        self.assertIn("if survival_type == 'no_filter':", func_body)
        self.assertIn('no_filter', func_body)


# Fix 6: Task 4 use raising start date

class TestNewIssueDateField(unittest.TestCase):
    """Fix 6: Task 4 'new issue' use first_raising_start_date"""

    def test_012_mysql_query_basic_info_has_param(self):
        """mysql_query_basic_info should have new_issue_date_field parameter"""
        from query_engine import mysql_query_basic_info
        sig = inspect.signature(mysql_query_basic_info)
        self.assertIn('new_issue_date_field', sig.parameters)
        # v2.1.17 修正：默认从 'actual_start_date' 改为 'first_raising_start_date'（募集开始日期）
        self.assertEqual(sig.parameters['new_issue_date_field'].default, 'first_raising_start_date')

    def test_013_query_engine_uses_configurable_field(self):
        """query_engine new_issue branch should use new_issue_date_field"""
        with open(os.path.join(os.path.dirname(__file__), '..', '..',
                                'query_engine.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('new_issue_date_field', content)
        self.assertIn('date_field = new_issue_date_field', content)

    def test_014_task_router_uses_raising_start_date(self):
        """task_router 'new issue' branch should pass first_raising_start_date

        v2.4 架构：发行情况适配器已迁移至 scripts/batch/adapters/issue_info.py。
        """
        with open(os.path.join(os.path.dirname(__file__), '..', 'adapters', 'issue_info.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn("issue_date_field = 'first_raising_start_date'", content)
        self.assertIn("new_issue_date_field=issue_date_field", content)


# Fix 7: Task 5 auto-generate reports

class TestEstablishmentAutoReports(unittest.TestCase):
    """Fix 7: Task 5 auto-generate overview + check report + correction list"""

    def test_015_task_router_uses_unified_excel(self):
        """task_router._exec_establishment should call export_unified_excel with correct params

        v2.4 架构：成立情况适配器已迁移至 scripts/batch/adapters/establishment.py，
        业务执行逻辑在适配器模块中（task_router 仅保留路由注册）。
        """
        with open(os.path.join(os.path.dirname(__file__), '..', 'adapters', 'establishment.py'), 'r', encoding='utf-8') as f:
            content = f.read()
        idx = content.find("def _exec_establishment")
        func_end = content.find("\ndef ", idx + 10)
        func_body = content[idx:func_end]
        # 确认仍调用 export_unified_excel
        self.assertIn("from query_engine import export_unified_excel", func_body)
        self.assertIn("export_unified_excel(", func_body)
        # v2.1.x 修复：参数名与签名匹配
        self.assertIn("output_path=export_path", func_body)
        self.assertIn("overview_config=overview_config", func_body)
        self.assertIn("df_summary=", func_body)
        # v2.1.x 修复：移除错误的参数名和不存在的参数
        self.assertNotIn("data_file=export_path", func_body)
        self.assertNotIn("task_overview_config=", func_body)
        # export_unified_excel 调用中不应有 non_interactive（export_establishment_situation 中合理使用）
        unified_call_start = func_body.find("result_path = export_unified_excel(")
        unified_call_end = func_body.find(")", unified_call_start)
        unified_call = func_body[unified_call_start:unified_call_end]
        self.assertNotIn("non_interactive", unified_call)
        # v2.1.x 修复：返回值是字符串路径（非字典），不能用 .get()
        self.assertNotIn("unified.get('check_file')", func_body)
        self.assertNotIn("unified.get('correction_file')", func_body)
        # v2.1.x 修复：TaskResult 无 correction_file 参数
        self.assertNotIn("correction_file=correction_file", func_body)


if __name__ == '__main__':
    unittest.main(verbosity=2)
