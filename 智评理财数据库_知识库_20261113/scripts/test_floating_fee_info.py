#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""浮动费率信息主题单元测试（v1.1.0，2026-09-23）

v1.1 变更（用户 2026-09-23 确认）：
  - 浮动费率日期列固定为「浮动费率日期」；来源列名「浮动费率来源」
  - 费率上限（%）与比例（%）无关系（R103 只校验 ≥0）
  - 调整前后同时展示时过滤首次调整
  - 文本类字段也展示调整前/调整后
  - 唯一键/排序：登记编码、发行机构销售代码、浮动费率日期、浮动费率序号、浮动费率来源（升序）
"""

import importlib.util
import inspect
import os
import sys
import types
import unittest
from pathlib import Path


# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_ASSET_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _ASSET_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / "scripts" / "kb_path.py"
_KB_PATH_SPEC = importlib.util.spec_from_file_location("kb_path", _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f"无法加载 kb_path: {_KB_PATH_FILE}")
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault("kb_path", _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

_EXPORT_FLOATING_FEE_FILE = _ASSET_DIR / "export_floating_fee_info.py"
_EXPORT_FLOATING_FEE_SPEC = importlib.util.spec_from_file_location(
    "export_floating_fee_info",
    _EXPORT_FLOATING_FEE_FILE,
)
if _EXPORT_FLOATING_FEE_SPEC is None or _EXPORT_FLOATING_FEE_SPEC.loader is None:
    raise ImportError(f"无法加载 export_floating_fee_info: {_EXPORT_FLOATING_FEE_FILE}")
_EXPORT_FLOATING_FEE_MODULE = sys.modules.get("export_floating_fee_info")
if _EXPORT_FLOATING_FEE_MODULE is None:
    _EXPORT_FLOATING_FEE_MODULE = importlib.util.module_from_spec(_EXPORT_FLOATING_FEE_SPEC)
    sys.modules["export_floating_fee_info"] = _EXPORT_FLOATING_FEE_MODULE
    _EXPORT_FLOATING_FEE_SPEC.loader.exec_module(_EXPORT_FLOATING_FEE_MODULE)

import check_rules
import export_confirmation as ec
from check_rules.base_rule import CheckContext


class TestFloatingFeeConstants(unittest.TestCase):
    """浮动费率信息主题常量测试"""

    def test_floating_fee_table_constant(self):
        self.assertEqual(ec.FLOATING_FEE_TABLE, "lh_dc_wealth_floating_commision_charge")

    def test_optional_fields_constant(self):
        self.assertEqual(
            tuple(ec.FLOATING_FEE_OPTIONAL_DB_FIELDS),
            ("rate_max", "after_collection_yield_min", "after_collection_yield_remarks"),
        )
        self.assertEqual(
            tuple(ec.FLOATING_FEE_OPTIONAL_CN_FIELDS),
            ("费率上限（%）", "收取后收益率下限", "收取后收益率备注"),
        )

    def test_confirm_item_name(self):
        self.assertEqual(ec.CONFIRM_ITEM_FLOATING_FEE_OPTIONAL, "是否导出浮动费率可选字段")

    def test_cn_column_names(self):
        from export_floating_fee_info import FLOATING_SOURCE_CN, FLOATING_DATE_CN
        self.assertEqual(FLOATING_SOURCE_CN, "浮动费率来源")
        self.assertEqual(FLOATING_DATE_CN, "浮动费率日期")


class TestFloatingFeeConfig(unittest.TestCase):
    """浮动费率信息默认配置测试"""

    def test_get_default_config(self):
        config = ec.get_floating_fee_default_config()
        self.assertEqual(config["floating_fee_type"], "disclosure")
        self.assertEqual(config["floating_fee_time_range"], "point")
        self.assertEqual(config["floating_fee_product_dimension"], "sub")
        self.assertEqual(config["floating_fee_data_table"], "lh_dc_wealth_floating_commision_charge")
        self.assertFalse(config["floating_fee_include_optional_fields"])

    def test_get_default_config_custom(self):
        config = ec.get_floating_fee_default_config(
            fee_type="adjustment", time_range="interval", product_dimension="product",
            display_mode="two_row", target_date="2026-09-30", include_optional_fields=True,
        )
        self.assertEqual(config["floating_fee_type"], "adjustment")
        self.assertTrue(config["floating_fee_include_optional_fields"])


class TestFloatingFeeOptionalGate(unittest.TestCase):
    """可选字段导出门禁测试"""

    def test_parse_optional_export(self):
        from export_floating_fee_info import parse_floating_fee_optional_export
        self.assertTrue(parse_floating_fee_optional_export("②是（导出以上 3 个可选字段）"))
        self.assertFalse(parse_floating_fee_optional_export("①否（默认，不导出）"))
        self.assertIsNone(parse_floating_fee_optional_export(""))

    def test_require_optional_blocked_without_user_confirmation(self):
        from export_floating_fee_info import require_floating_fee_optional_export
        with self.assertRaises(RuntimeError):
            require_floating_fee_optional_export(True)

    def test_require_optional_not_requested(self):
        from export_floating_fee_info import require_floating_fee_optional_export
        self.assertFalse(require_floating_fee_optional_export(False))

    def test_is_requested_default_false(self):
        from export_floating_fee_info import is_floating_fee_optional_requested
        self.assertFalse(is_floating_fee_optional_requested())


class TestFloatingFeeFieldOrder(unittest.TestCase):
    """字段顺序测试"""

    def test_disclosure_order_default(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("disclosure", "merge_one_row", include_optional_fields=False)
        for col in ("产品ID", "浮动费率日期", "浮动费率序号", "计费基础", "计费基础备注", "计算方式",
                    "比例（%）", "浮动费率来源"):
            self.assertIn(col, order)
        # 浮动费率序号紧跟在浮动费率日期之后（用户 2026-09-24 确认）
        self.assertLess(order.index("浮动费率日期"), order.index("浮动费率序号"))
        self.assertNotIn("序号", order)
        self.assertNotIn("费率上限（%）", order)
        self.assertNotIn("收取后收益率下限", order)
        self.assertNotIn("调整日期", order)

    def test_disclosure_order_with_optional(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("disclosure", "merge_one_row", include_optional_fields=True)
        for col in ("费率上限（%）", "收取后收益率下限", "收取后收益率备注"):
            self.assertIn(col, order)

    def test_adjustment_merge_one_row_order(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("adjustment", "merge_one_row", include_optional_fields=False)
        for col in ("浮动费率日期", "浮动费率序号", "调整前比例（%）", "调整后比例（%）", "比例调整幅度",
                    "调整前计费基础", "调整后计费基础", "调整前计费基础备注", "调整后计费基础备注",
                    "调整前计算方式", "调整后计算方式", "浮动费率来源"):
            self.assertIn(col, order)
        self.assertLess(order.index("浮动费率日期"), order.index("浮动费率序号"))
        self.assertNotIn("序号", order)
        self.assertNotIn("调整前费率上限（%）", order)
        self.assertNotIn("调整前收取后收益率下限", order)
        self.assertNotIn("费率类型", order)

    def test_adjustment_merge_one_row_order_with_optional(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("adjustment", "merge_one_row", include_optional_fields=True)
        for col in ("调整前费率上限（%）", "调整后费率上限（%）", "费率上限调整幅度",
                    "调整前收取后收益率下限", "调整后收取后收益率下限",
                    "调整前收取后收益率备注", "调整后收取后收益率备注"):
            self.assertIn(col, order)

    def test_adjustment_two_row_order(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("adjustment", "two_row", include_optional_fields=False)
        self.assertIn("浮动费率日期", order)
        self.assertIn("比例（%）", order)
        self.assertNotIn("调整日期", order)


class TestDropDefaultExcludedFields(unittest.TestCase):
    """默认字段口径：可选字段默认剔除"""

    def test_drop_optional_columns(self):
        import pandas as pd
        from export_floating_fee_info import drop_default_excluded_fields
        df = pd.DataFrame({
            "比例（%）": [10],
            "费率上限（%）": [20],
            "收取后收益率下限": ["x"],
            "收取后收益率备注": ["y"],
            "调整前费率上限（%）": [20],
            "调整前收取后收益率下限": ["x"],
        })
        out = drop_default_excluded_fields(df, include_optional_fields=False)
        self.assertIn("比例（%）", out.columns)
        for col in ("费率上限（%）", "收取后收益率下限", "收取后收益率备注",
                    "调整前费率上限（%）", "调整前收取后收益率下限"):
            self.assertNotIn(col, out.columns)

    def test_keep_optional_columns_when_requested(self):
        import pandas as pd
        from export_floating_fee_info import drop_default_excluded_fields
        df = pd.DataFrame({"费率上限（%）": [20]})
        out = drop_default_excluded_fields(df, include_optional_fields=True)
        self.assertIn("费率上限（%）", out.columns)


class TestFilterFirstAdjustments(unittest.TestCase):
    """首次调整过滤测试（用户 2026-09-23 确认）"""

    def test_filter_first_adjustment_rows(self):
        import pandas as pd
        from export_floating_fee_info import _filter_first_adjustments
        df = pd.DataFrame({
            "浮动费率日期": ["2026-01-01", "2026-06-01"],
            "调整前比例（%）": [None, 10.0],
            "调整后比例（%）": [10.0, 12.0],
        })
        out = _filter_first_adjustments(df)
        self.assertEqual(len(out), 1)
        self.assertEqual(out["浮动费率日期"].iloc[0], "2026-06-01")

    def test_no_before_columns_returns_unchanged(self):
        import pandas as pd
        from export_floating_fee_info import _filter_first_adjustments
        df = pd.DataFrame({"浮动费率日期": ["2026-01-01"], "比例（%）": [10.0]})
        out = _filter_first_adjustments(df)
        self.assertEqual(len(out), 1)

    def test_keep_row_without_fee_date(self):
        import pandas as pd
        from export_floating_fee_info import _filter_first_adjustments
        df = pd.DataFrame({
            "浮动费率日期": [None],
            "调整前比例（%）": [None],
        })
        out = _filter_first_adjustments(df)
        self.assertEqual(len(out), 1)


class TestFloatingFeeRename(unittest.TestCase):
    """字段重命名测试"""

    def test_rename_floating_fields(self):
        import pandas as pd
        from export_floating_fee_info import rename_fields
        df = pd.DataFrame({
            "billing_basis": [1], "calculation_method": [2], "proportion": [10.0],
            "rate_max": [20.0], "floating_commision_source": [1],
            "floating_charge_date": ["2026-01-01"],
        })
        out = rename_fields(df)
        for col in ("计费基础", "计算方式", "比例（%）", "费率上限（%）",
                    "浮动费率来源", "浮动费率日期"):
            self.assertIn(col, out.columns)

    def test_rename_adjustment_text_columns(self):
        import pandas as pd
        from export_floating_fee_info import rename_fields
        df = pd.DataFrame({
            "before_billing_basis": [1], "after_billing_basis": [2],
            "before_calculation_method": [1], "after_calculation_method": [2],
            "before_billing_basis_remarks": ["a"], "after_billing_basis_remarks": ["b"],
        })
        out = rename_fields(df)
        for col in ("调整前计费基础", "调整后计费基础", "调整前计算方式", "调整后计算方式",
                    "调整前计费基础备注", "调整后计费基础备注"):
            self.assertIn(col, out.columns)

    def test_date_name_stable_across_modes(self):
        import pandas as pd
        from export_floating_fee_info import rename_fields
        df = pd.DataFrame({"floating_charge_date": ["2026-01-01"]})
        for ft, dm in (("disclosure", "merge_one_row"), ("adjustment", "merge_one_row"),
                       ("adjustment", "two_row")):
            out = rename_fields(df.copy(), fee_type=ft, display_mode=dm)
            self.assertIn("浮动费率日期", out.columns)


class TestFloatingFeeChineseTransform(unittest.TestCase):
    """中文化转换测试"""

    def test_bool_to_yes_no(self):
        import pandas as pd
        from export_floating_fee_info import apply_floating_fee_chinese_transform
        df = pd.DataFrame({"是否初始份额": [1, 0], "子产品主标识": [1, 0]})
        df = apply_floating_fee_chinese_transform(df, db=None)
        self.assertEqual(df["是否初始份额"].iloc[0], "是")
        self.assertEqual(df["是否初始份额"].iloc[1], "否")
        self.assertEqual(df["子产品主标识"].iloc[0], "是")

    def test_source_type_local_map(self):
        import pandas as pd
        from export_floating_fee_info import apply_floating_fee_chinese_transform
        df = pd.DataFrame({"浮动费率来源": pd.array([1, 2], dtype="Int64")})
        df = apply_floating_fee_chinese_transform(df, db=None)
        self.assertEqual(df["浮动费率来源"].iloc[0], "说明书费率")
        self.assertEqual(df["浮动费率来源"].iloc[1], "费率调整")

    def test_actual_raising_statement_local_map(self):
        import pandas as pd
        from export_floating_fee_info import apply_floating_fee_chinese_transform
        df = pd.DataFrame({"实际募集情况说明": pd.array([1, 5], dtype="Int64")})
        df = apply_floating_fee_chinese_transform(df, db=None)
        self.assertEqual(df["实际募集情况说明"].iloc[0], "未成立")
        self.assertEqual(df["实际募集情况说明"].iloc[1], "募集失败")


class TestFloatingFeeSql(unittest.TestCase):
    """SQL 构建测试"""

    def test_sql_uses_floating_source(self):
        from export_floating_fee_info import build_query_sql
        sql, _ = build_query_sql(fee_type="disclosure", time_range="point",
                                 target_date="2026-09-23")
        self.assertIn("floating_commision_source = 1", sql)
        sql_adj, _ = build_query_sql(fee_type="adjustment", time_range="point",
                                     target_date="2026-09-23")
        self.assertIn("floating_commision_source = 2", sql_adj)

    def test_sql_order_by_ascending_unique_key(self):
        from export_floating_fee_info import build_query_sql
        for kw in (
            dict(fee_type="disclosure", time_range="point", target_date="2026-09-23"),
            dict(fee_type="adjustment", time_range="point", target_date="2026-09-23"),
            dict(fee_type="adjustment", time_range="interval",
                 start_date="2026-09-01", end_date="2026-09-30"),
        ):
            sql, _ = build_query_sql(**kw)
            self.assertIn(
                "ORDER BY s.product_code ASC, s.sale_code ASC, f.floating_charge_date ASC, "
                "f.serial_number ASC, f.floating_commision_source ASC",
                sql,
            )
            self.assertNotIn("main_flag DESC", sql)

    def test_sql_text_compare_columns(self):
        from export_floating_fee_info import build_query_sql
        sql, _ = build_query_sql(fee_type="adjustment", time_range="point",
                                 target_date="2026-09-23", include_optional_fields=False)
        self.assertIn("before_billing_basis", sql)
        self.assertIn("after_calculation_method", sql)
        self.assertIn("before_proportion", sql)
        self.assertNotIn("before_rate_max", sql)
        self.assertNotIn("before_after_collection_yield_min", sql)

    def test_sql_optional_compare_columns(self):
        from export_floating_fee_info import build_query_sql
        sql, _ = build_query_sql(fee_type="adjustment", time_range="point",
                                 target_date="2026-09-23", include_optional_fields=True)
        self.assertIn("before_rate_max", sql)
        self.assertIn("before_after_collection_yield_min", sql)
        self.assertIn("after_after_collection_yield_remarks", sql)


class TestFloatingFeeExportSignature(unittest.TestCase):
    """导出函数签名测试"""

    def test_signature_params(self):
        from export_floating_fee_info import export_floating_fee_info
        params = inspect.signature(export_floating_fee_info).parameters
        for p in ("include_optional_fields", "dedup_by_main_flag",
                  "filter_first_adjustment", "include_benchmark",
                  "disclosure_fallback", "task", "overview_config"):
            self.assertIn(p, params)

    def test_include_optional_default_false(self):
        from export_floating_fee_info import export_floating_fee_info
        self.assertFalse(
            inspect.signature(export_floating_fee_info).parameters["include_optional_fields"].default
        )

    def test_filter_first_adjustment_default_false(self):
        from export_floating_fee_info import export_floating_fee_info
        self.assertFalse(
            inspect.signature(export_floating_fee_info).parameters["filter_first_adjustment"].default
        )

    def test_include_benchmark_default_false(self):
        from export_floating_fee_info import export_floating_fee_info
        self.assertFalse(
            inspect.signature(export_floating_fee_info).parameters["include_benchmark"].default
        )


class TestFloatingFeeBenchmarkSync(unittest.TestCase):
    """产品级业绩比较基准同步导出：解析 + 字段顺序（用户 2026-09-24 新增）"""

    def test_parse_choice(self):
        from export_floating_fee_info import parse_floating_fee_benchmark_export as parse
        self.assertFalse(parse('①否（默认，不追加）'))
        self.assertTrue(parse('②是（同步导出 业绩比较基准下限（%）/中枢（%）/上限（%）三列）'))
        self.assertIsNone(parse(''))
        self.assertIsNone(parse('无法识别'))

    def test_field_order_with_benchmark(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("disclosure", "merge_one_row",
                                include_optional_fields=False, include_benchmark=True)
        for col in ("业绩比较基准下限（%）", "业绩比较基准中枢（%）", "业绩比较基准上限（%）"):
            self.assertIn(col, order)
        # 三档追加在浮动费率来源之后
        self.assertLess(order.index("浮动费率来源"), order.index("业绩比较基准下限（%）"))

    def test_field_order_without_benchmark(self):
        from export_floating_fee_info import get_field_order
        order = get_field_order("disclosure", "merge_one_row",
                                include_optional_fields=False, include_benchmark=False)
        self.assertNotIn("业绩比较基准下限（%）", order)


class TestFloatingSerialContinuityR106(unittest.TestCase):
    """R106 浮动费率序号组内连续性（用户 2026-09-24 新增）"""

    @staticmethod
    def _df(rows):
        import pandas as pd
        return pd.DataFrame(rows)

    def test_continuous_from_one_passes(self):
        from check_rules.floating_fee_rules import check_floating_serial_continuity
        df = self._df([
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 1},
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 2},
            {"登记编码": "B", "发行机构销售代码": "Y", "浮动费率日期": "2026-02-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 1},
        ])
        result = check_floating_serial_continuity(df, None)
        self.assertTrue(result.passed)
        self.assertEqual(result.summary["anomaly_count"], 0)

    def test_not_from_one_fails(self):
        from check_rules.floating_fee_rules import check_floating_serial_continuity
        df = self._df([
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 2},
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 3},
        ])
        result = check_floating_serial_continuity(df, None)
        self.assertFalse(result.passed)
        self.assertGreater(result.summary["anomaly_count"], 0)

    def test_gap_fails(self):
        from check_rules.floating_fee_rules import check_floating_serial_continuity
        df = self._df([
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 1},
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 3},
        ])
        result = check_floating_serial_continuity(df, None)
        self.assertFalse(result.passed)

    def test_missing_serial_col_skips(self):
        from check_rules.floating_fee_rules import check_floating_serial_continuity
        df = self._df([
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整"},
        ])
        result = check_floating_serial_continuity(df, None)
        self.assertTrue(result.passed)


class TestFloatingFeeCheckRules(unittest.TestCase):
    """浮动费率检查规则测试"""

    def test_rules_registered(self):
        for rid, sev in (("R102", "medium"), ("R103", "medium"),
                         ("R104", "critical"), ("R105", "minor"),
                         ("R106", "medium")):
            rule = check_rules.get_rule(rid)
            self.assertIsNotNone(rule, f"{rid} 未注册")
            self.assertEqual(rule["severity"], sev)

    def test_r102_range(self):
        import pandas as pd
        rule = check_rules.get_rule("R102")
        df = pd.DataFrame({"比例（%）": [10, 150, -1]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 2)

    def test_r103_rate_max_only_non_negative(self):
        """费率上限与比例无关：仅 -1 负数异常（5 < 10 不再异常）"""
        import pandas as pd
        rule = check_rules.get_rule("R103")
        df = pd.DataFrame({"费率上限（%）": [20.0, -1.0, 5.0], "比例（%）": [10.0, 10.0, 10.0]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 1)

    def test_r103_skip_when_rate_max_absent(self):
        import pandas as pd
        rule = check_rules.get_rule("R103")
        df = pd.DataFrame({"比例（%）": [10.0]})
        result = rule["func"](df, CheckContext())
        self.assertTrue(result.passed)

    def test_r104_date_after_maturity(self):
        import pandas as pd
        rule = check_rules.get_rule("R104")
        df = pd.DataFrame({
            "浮动费率日期": ["2026-06-01", "2026-06-01"],
            "产品实际结束日期": ["2026-12-01", "2026-01-01"],
        })
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 1)

    def test_r105_source_value(self):
        import pandas as pd
        rule = check_rules.get_rule("R105")
        df = pd.DataFrame({"浮动费率来源": ["说明书费率", "费率调整", "非法值", None]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 1)


class TestFloatingFeeBootstrap(unittest.TestCase):
    """入口引导收口测试"""

    def test_export_module_uses_kb_path_bootstrap(self):
        with open(_EXPORT_FLOATING_FEE_FILE, encoding="utf-8") as file:
            source = file.read()
        self.assertIn("import kb_path", source)
        self.assertNotIn("sys.path." "insert", source)

    def test_export_module_imports_with_project_root_bootstrap(self):
        scripts_dir = os.path.join(_PROJECT_ROOT, "scripts")
        original_sys_path = list(sys.path)
        original_modules = {}
        try:
            sys.path[:] = [
                path for path in sys.path if os.path.abspath(path) != os.path.abspath(scripts_dir)
            ]
            for name in ("mydb_module", "year_table_lookback", "export_confirmation"):
                original_modules[name] = sys.modules.get(name)

            mydb_stub = types.ModuleType("mydb_module")
            mydb_stub.CMyDb = object
            sys.modules["mydb_module"] = mydb_stub

            year_table_stub = types.ModuleType("year_table_lookback")
            year_table_stub.get_month_start = lambda *_a, **_k: "2026-09-01"
            year_table_stub.get_month_end = lambda *_a, **_k: "2026-09-30"
            sys.modules["year_table_lookback"] = year_table_stub

            conf_stub = types.ModuleType("export_confirmation")
            for fn in ("confirm_floating_fee_type", "confirm_floating_fee_time_range",
                       "confirm_floating_fee_product_dimension",
                       "confirm_floating_fee_adjustment_display",
                       "confirm_floating_fee_optional_fields", "calc_adjustment_value",
                       "get_floating_fee_default_config"):
                setattr(conf_stub, fn, lambda *_a, **_k: None)
            conf_stub.FEE_TYPE_DISCLOSURE = "disclosure"
            conf_stub.FEE_TYPE_ADJUSTMENT = "adjustment"
            conf_stub.FEE_TIME_RANGE_POINT = "point"
            conf_stub.FEE_TIME_RANGE_INTERVAL = "interval"
            conf_stub.FEE_DIM_SUB = "sub"
            conf_stub.FEE_DIM_PRODUCT = "product"
            conf_stub.FEE_DISPLAY_MERGE_ONE_ROW = "merge_one_row"
            conf_stub.FEE_DISPLAY_TWO_ROW = "two_row"
            conf_stub.FEE_DISPLAY_ACTUAL_ONLY = "actual_only"
            conf_stub.FLOATING_FEE_TABLE = "lh_dc_wealth_floating_commision_charge"
            conf_stub.FLOATING_FEE_OPTIONAL_CN_FIELDS = (
                "费率上限（%）", "收取后收益率下限", "收取后收益率备注")
            conf_stub.CONFIRM_ITEM_FLOATING_FEE_OPTIONAL = "是否导出浮动费率可选字段"
            sys.modules["export_confirmation"] = conf_stub

            spec = importlib.util.spec_from_file_location(
                "test_export_floating_fee_bootstrap_target", _EXPORT_FLOATING_FEE_FILE)
            if spec is None or spec.loader is None:
                self.fail("无法构建 export_floating_fee_info 测试导入规格")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertTrue(callable(module.export_floating_fee_info))
        finally:
            sys.path[:] = original_sys_path
            for name, original in original_modules.items():
                if original is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = original


class TestFloatingSerialRenumber(unittest.TestCase):
    """浮动费率序号分组重编号：优先保留库内序号，仅修复不合规组（用户 2026-09-24 确认）"""

    @staticmethod
    def _df(rows):
        import pandas as pd
        return pd.DataFrame(rows)

    def test_only_non_conforming_group_renumbered(self):
        from export_floating_fee_info import _renumber_floating_serial
        df = self._df([
            # 合规组（1,2）→ 保持原值
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 1},
            {"登记编码": "A", "发行机构销售代码": "X", "浮动费率日期": "2026-01-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 2},
            # 不合规组（单行序号=7）→ 重编号为 1
            {"登记编码": "B", "发行机构销售代码": "Y", "浮动费率日期": "2026-02-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 7},
            # 不合规组（5,7）→ 重编号为 1,2
            {"登记编码": "C", "发行机构销售代码": "Z", "浮动费率日期": "2026-03-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 5},
            {"登记编码": "C", "发行机构销售代码": "Z", "浮动费率日期": "2026-03-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 7},
        ])
        out = _renumber_floating_serial(df, logger=None)
        got = dict(zip(out["发行机构销售代码"], out["浮动费率序号"]))
        self.assertEqual(list(out[out["发行机构销售代码"] == "X"]["浮动费率序号"]), [1, 2])
        self.assertEqual(list(out[out["发行机构销售代码"] == "Y"]["浮动费率序号"]), [1])
        self.assertEqual(list(out[out["发行机构销售代码"] == "Z"]["浮动费率序号"]), [1, 2])

    def test_renumber_makes_r106_pass(self):
        from export_floating_fee_info import _renumber_floating_serial
        from check_rules.floating_fee_rules import check_floating_serial_continuity
        df = self._df([
            {"登记编码": "B", "发行机构销售代码": "Y", "浮动费率日期": "2026-02-01",
             "浮动费率来源": "费率调整", "浮动费率序号": 7},
        ])
        out = _renumber_floating_serial(df, logger=None)
        result = check_floating_serial_continuity(out, None)
        self.assertTrue(result.passed)

    def test_missing_key_col_returns_unchanged(self):
        from export_floating_fee_info import _renumber_floating_serial
        df = self._df([{"登记编码": "A", "浮动费率序号": 7}])
        out = _renumber_floating_serial(df, logger=None)
        self.assertEqual(out["浮动费率序号"].iloc[0], 7)


class TestDisclosureFallback(unittest.TestCase):
    """说明书回填/跨来源择优（用户 2026-09-24 确认口径）"""

    TARGET = '2026-08-31'

    @staticmethod
    def _df(rows):
        import pandas as pd
        return pd.DataFrame(rows)

    def _main(self, rows):
        return self._df(rows)

    def _disc(self, rows):
        return self._df(rows)

    def test_only_disclosure_fills(self):
        from export_floating_fee_info import merge_disclosure_fallback
        main = self._main([{
            '子产品ID': 'S1', '产品实际成立日期': '2026-01-10',
            '浮动费率日期': None, '浮动费率序号': None, '浮动费率来源': None,
            '计费基础': None, '计费基础备注': None, '计算方式': None, '比例（%）': None,
        }])
        disc = self._disc([{
            '子产品ID': 'S1', '浮动费率日期': '2026-06-25', '浮动费率序号': 1,
            '浮动费率来源': '说明书费率', '计费基础': '全部资产', '计费基础备注': None,
            '计算方式': '超额收益', '比例（%）': 55.0,
        }])
        out = merge_disclosure_fallback(main, disc, self.TARGET)
        r = out.iloc[0]
        self.assertEqual(str(r['浮动费率日期'])[:10], '2026-06-25')
        self.assertEqual(r['比例（%）'], 55.0)
        self.assertEqual(r['浮动费率来源'], '说明书费率')

    def test_null_disclosure_date_uses_share_start(self):
        from export_floating_fee_info import merge_disclosure_fallback
        main = self._main([{
            '子产品ID': 'S1', '产品实际成立日期': '2026-02-08',
            '浮动费率日期': None, '浮动费率序号': None, '浮动费率来源': None,
            '计费基础': None, '计费基础备注': None, '计算方式': None, '比例（%）': None,
        }])
        disc = self._disc([{
            '子产品ID': 'S1', '浮动费率日期': None, '浮动费率序号': 1,
            '浮动费率来源': '说明书费率', '计费基础': '全部资产', '计费基础备注': None,
            '计算方式': '超额收益', '比例（%）': 30.0,
        }])
        out = merge_disclosure_fallback(main, disc, self.TARGET)
        self.assertEqual(str(out.iloc[0]['浮动费率日期'])[:10], '2026-02-08')
        self.assertEqual(out.iloc[0]['比例（%）'], 30.0)

    def test_disclosure_newer_than_adjustment_wins(self):
        from export_floating_fee_info import merge_disclosure_fallback
        main = self._main([{
            '子产品ID': 'S1', '产品实际成立日期': '2026-01-01',
            '浮动费率日期': '2026-03-01', '浮动费率序号': 1, '浮动费率来源': '费率调整',
            '计费基础': '全部资产', '计费基础备注': None, '计算方式': '超额收益', '比例（%）': 10.0,
        }])
        disc = self._disc([{
            '子产品ID': 'S1', '浮动费率日期': '2026-07-01', '浮动费率序号': 1,
            '浮动费率来源': '说明书费率', '计费基础': '全部资产', '计费基础备注': None,
            '计算方式': '超额收益', '比例（%）': 20.0,
        }])
        out = merge_disclosure_fallback(main, disc, self.TARGET)
        self.assertEqual(str(out.iloc[0]['浮动费率日期'])[:10], '2026-07-01')
        self.assertEqual(out.iloc[0]['比例（%）'], 20.0)
        self.assertEqual(out.iloc[0]['浮动费率来源'], '说明书费率')

    def test_adjustment_newer_kept(self):
        from export_floating_fee_info import merge_disclosure_fallback
        main = self._main([{
            '子产品ID': 'S1', '产品实际成立日期': '2026-01-01',
            '浮动费率日期': '2026-05-01', '浮动费率序号': 1, '浮动费率来源': '费率调整',
            '计费基础': '全部资产', '计费基础备注': None, '计算方式': '超额收益', '比例（%）': 10.0,
        }])
        disc = self._disc([{
            '子产品ID': 'S1', '浮动费率日期': '2026-03-01', '浮动费率序号': 1,
            '浮动费率来源': '说明书费率', '计费基础': '全部资产', '计费基础备注': None,
            '计算方式': '超额收益', '比例（%）': 20.0,
        }])
        out = merge_disclosure_fallback(main, disc, self.TARGET)
        self.assertEqual(str(out.iloc[0]['浮动费率日期'])[:10], '2026-05-01')
        self.assertEqual(out.iloc[0]['比例（%）'], 10.0)
        self.assertEqual(out.iloc[0]['浮动费率来源'], '费率调整')

    def test_disclosure_beyond_target_excluded(self):
        from export_floating_fee_info import merge_disclosure_fallback
        main = self._main([{
            '子产品ID': 'S1', '产品实际成立日期': '2026-01-01',
            '浮动费率日期': None, '浮动费率序号': None, '浮动费率来源': None,
            '计费基础': None, '计费基础备注': None, '计算方式': None, '比例（%）': None,
        }])
        disc = self._disc([{
            '子产品ID': 'S1', '浮动费率日期': '2026-12-01', '浮动费率序号': 1,
            '浮动费率来源': '说明书费率', '计费基础': '全部资产', '计费基础备注': None,
            '计算方式': '超额收益', '比例（%）': 20.0,
        }])
        out = merge_disclosure_fallback(main, disc, self.TARGET)
        self.assertTrue(out.iloc[0]['比例（%）'] is None or str(out.iloc[0]['比例（%）']) == 'nan')


if __name__ == "__main__":
    unittest.main()
