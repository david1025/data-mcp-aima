#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.6 固定费率信息主题单元测试"""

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

_EXPORT_FIXED_FEE_FILE = _ASSET_DIR / "export_fixed_fee_info.py"
_EXPORT_FIXED_FEE_SPEC = importlib.util.spec_from_file_location(
    "export_fixed_fee_info",
    _EXPORT_FIXED_FEE_FILE,
)
if _EXPORT_FIXED_FEE_SPEC is None or _EXPORT_FIXED_FEE_SPEC.loader is None:
    raise ImportError(f"无法加载 export_fixed_fee_info: {_EXPORT_FIXED_FEE_FILE}")
_EXPORT_FIXED_FEE_MODULE = sys.modules.get("export_fixed_fee_info")
if _EXPORT_FIXED_FEE_MODULE is None:
    _EXPORT_FIXED_FEE_MODULE = importlib.util.module_from_spec(_EXPORT_FIXED_FEE_SPEC)
    sys.modules["export_fixed_fee_info"] = _EXPORT_FIXED_FEE_MODULE
    _EXPORT_FIXED_FEE_SPEC.loader.exec_module(_EXPORT_FIXED_FEE_MODULE)

import check_rules
import export_confirmation as ec
from check_rules.base_rule import CheckContext


class TestFixedFeeConstants(unittest.TestCase):
    """固定费率信息主题常量测试"""

    def test_constants_defined(self):
        self.assertEqual(ec.FEE_TYPE_DISCLOSURE, "disclosure")
        self.assertEqual(ec.FEE_TYPE_ADJUSTMENT, "adjustment")
        self.assertEqual(ec.FEE_TIME_RANGE_POINT, "point")
        self.assertEqual(ec.FEE_TIME_RANGE_INTERVAL, "interval")
        self.assertEqual(ec.FEE_DIM_SUB, "sub")
        self.assertEqual(ec.FEE_DIM_PRODUCT, "product")
        self.assertEqual(ec.FEE_DISPLAY_MERGE_ONE_ROW, "merge_one_row")
        self.assertEqual(ec.FEE_DISPLAY_TWO_ROW, "two_row")
        self.assertEqual(ec.FEE_TABLE_COMMISSION, "lh_dc_wealth_commision_charge")
        self.assertEqual(
            ec.FEE_TABLE_PROGRESSIVE,
            "lh_dc_wealth_progressive_commission_charge",
        )


class TestFixedFeeConfig(unittest.TestCase):
    """固定费率信息默认配置测试"""

    def test_get_default_config(self):
        config = ec.get_fixed_fee_default_config()
        self.assertEqual(config["fixed_fee_type"], "disclosure")
        self.assertEqual(config["fixed_fee_time_range"], "point")
        self.assertEqual(config["fixed_fee_product_dimension"], "sub")
        self.assertEqual(config["fixed_fee_display_mode"], "merge_one_row")
        self.assertEqual(
            config["fixed_fee_data_table"],
            "lh_dc_wealth_commision_charge",
        )

    def test_get_default_config_custom(self):
        config = ec.get_fixed_fee_default_config(
            fee_type="adjustment",
            time_range="interval",
            product_dimension="product",
            display_mode="two_row",
            data_table="lh_dc_wealth_progressive_commission_charge",
            target_date="2026-06-30",
            start_date="2026-06-01",
            end_date="2026-06-30",
        )
        self.assertEqual(config["fixed_fee_type"], "adjustment")
        self.assertEqual(config["fixed_fee_time_range"], "interval")
        self.assertEqual(config["fixed_fee_product_dimension"], "product")
        self.assertEqual(config["fixed_fee_display_mode"], "two_row")
        self.assertEqual(
            config["fixed_fee_data_table"],
            "lh_dc_wealth_progressive_commission_charge",
        )
        self.assertEqual(config["fixed_fee_target_date"], "2026-06-30")


class TestCalcAdjustmentValue(unittest.TestCase):
    """调整幅度通用化计算测试"""

    def test_calc_adjustment_number(self):
        self.assertEqual(ec.calc_adjustment_value(0.5, 0.6, "number"), 0.1)

    def test_calc_adjustment_text(self):
        self.assertEqual(ec.calc_adjustment_value("股票", "债券", "text"), "有调整")

    def test_calc_adjustment_no_change(self):
        self.assertEqual(ec.calc_adjustment_value(0.5, 0.5, "number"), "--")

    def test_calc_adjustment_none(self):
        self.assertEqual(ec.calc_adjustment_value(None, 0.6, "number"), "--")

    def test_calc_adjustment_both_none(self):
        self.assertEqual(ec.calc_adjustment_value(None, None, "number"), "--")


class TestFixedFeeFieldOrder(unittest.TestCase):
    """字段顺序测试"""

    def test_disclosure_field_order(self):
        from export_fixed_fee_info import get_field_order

        order = get_field_order("disclosure", "merge_one_row")
        self.assertIn("产品ID", order)
        self.assertIn("子产品ID", order)
        self.assertIn("费率日期", order)
        self.assertIn("销售费（%）", order)
        self.assertIn("托管费（%）", order)
        self.assertIn("固定管理费（%）", order)
        self.assertIn("认购费（%）", order)
        self.assertIn("申购费（%）", order)
        self.assertIn("赎回费（%）", order)
        self.assertIn("购买金额（元）", order)
        self.assertIn("持有期限（天）", order)

    def test_adjustment_merge_one_row_order(self):
        from export_fixed_fee_info import get_field_order

        order = get_field_order("adjustment", "merge_one_row")
        self.assertIn("调整日期", order)
        self.assertIn("调整前销售费（%）", order)
        self.assertIn("调整后销售费（%）", order)
        self.assertIn("销售费调整幅度", order)
        self.assertIn("托管费调整幅度", order)

    def test_adjustment_two_row_order(self):
        from export_fixed_fee_info import get_field_order

        order = get_field_order("adjustment", "two_row")
        self.assertIn("统计日期", order)
        self.assertIn("销售费（%）", order)
        self.assertIn("托管费（%）", order)


class TestFixedFeeCheckRules(unittest.TestCase):
    """固定费率信息检查规则测试"""

    def test_R052_registered(self):
        rule = check_rules.get_rule("R052")
        self.assertIsNotNone(rule)
        self.assertEqual(rule["severity"], "medium")

    def test_R052_negative_caught(self):
        import pandas as pd

        rule = check_rules.get_rule("R052")
        df = pd.DataFrame({"销售费（%）": [0.5, -0.1, 0.3]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 1)

    def test_R053_registered(self):
        rule = check_rules.get_rule("R053")
        self.assertIsNotNone(rule)
        self.assertEqual(rule["severity"], "minor")

    def test_R053_all_have_suffix(self):
        import pandas as pd

        rule = check_rules.get_rule("R053")
        df = pd.DataFrame({"销售费（%）": [0.5], "托管费（%）": [0.1]})
        result = rule["func"](df, CheckContext())
        self.assertTrue(result.passed)

    def test_R054_registered(self):
        rule = check_rules.get_rule("R054")
        self.assertIsNotNone(rule)
        self.assertEqual(rule["severity"], "medium")

    def test_R054_sort_correct(self):
        import pandas as pd

        rule = check_rules.get_rule("R054")
        df = pd.DataFrame(
            {
                "product_id": ["P1", "P1", "P2", "P2"],
                "is_initial": [1, 0, 1, 0],
                "main_flag": [1, 0, 1, 0],
            }
        )
        result = rule["func"](df, CheckContext())
        self.assertTrue(result.passed)

    def test_R055_registered(self):
        rule = check_rules.get_rule("R055")
        self.assertIsNotNone(rule)
        self.assertEqual(rule["severity"], "medium")

    def test_R055_negative_caught(self):
        import pandas as pd

        rule = check_rules.get_rule("R055")
        df = pd.DataFrame({"购买金额": [10000, -5000, 20000]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 1)

    def test_R056_registered(self):
        rule = check_rules.get_rule("R056")
        self.assertIsNotNone(rule)
        self.assertEqual(rule["severity"], "medium")

    def test_R056_valid_values(self):
        import pandas as pd

        rule = check_rules.get_rule("R056")
        df = pd.DataFrame({"销售费调整幅度": [0.1, "--", "有调整", 0.2]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 0)

    def test_R056_invalid_caught(self):
        import pandas as pd

        rule = check_rules.get_rule("R056")
        df = pd.DataFrame({"销售费调整幅度": [0.1, "invalid_str", None]})
        result = rule["func"](df, CheckContext())
        self.assertEqual(len(result.anomalies), 1)


class TestFixedFeeIntegration(unittest.TestCase):
    """轻量集成测试"""

    def test_workflow_disclosure(self):
        from export_fixed_fee_info import get_field_order

        config = ec.get_fixed_fee_default_config()
        self.assertEqual(config["fixed_fee_type"], "disclosure")
        self.assertEqual(config["fixed_fee_time_range"], "point")
        self.assertEqual(ec.calc_adjustment_value(0.5, 0.6, "number"), 0.1)
        order = get_field_order("disclosure", "merge_one_row")
        self.assertIn("销售费（%）", order)


class TestFeeTotalComputation(unittest.TestCase):
    """费用总计实时计算测试"""

    def test_compute_fee_total_basic(self):
        import pandas as pd
        from export_fixed_fee_info import compute_fee_total

        df = pd.DataFrame(
            {
                "销售费（%）": [0.4, 0.5],
                "托管费（%）": [0.1, 0.1],
                "固定管理费（%）": [0.3, 0.3],
                "申购费（%）": [0.0, 0.5],
                "赎回费（%）": [0.0, 0.0],
                "其他费用（%）": [0.0, 0.1],
            }
        )
        df = compute_fee_total(df)
        self.assertAlmostEqual(df["费用总计（%）"].iloc[0], 0.8)
        self.assertAlmostEqual(df["费用总计（%）"].iloc[1], 1.5)

    def test_compute_fee_total_with_nan(self):
        import numpy as np
        import pandas as pd
        from export_fixed_fee_info import compute_fee_total

        df = pd.DataFrame(
            {
                "销售费（%）": [0.4, np.nan, 0.5],
                "托管费（%）": [0.1, 0.1, np.nan],
                "固定管理费（%）": [0.3, 0.3, 0.3],
                "申购费（%）": [0.0, 0.0, 0.5],
                "赎回费（%）": [0.0, 0.0, 0.0],
                "其他费用（%）": [0.0, 0.1, 0.1],
            }
        )
        df = compute_fee_total(df)
        self.assertAlmostEqual(df["费用总计（%）"].iloc[0], 0.8)
        self.assertAlmostEqual(df["费用总计（%）"].iloc[1], 0.5)
        self.assertAlmostEqual(df["费用总计（%）"].iloc[2], 1.4)

    def test_compute_fee_total_no_fee_columns(self):
        import pandas as pd
        from export_fixed_fee_info import compute_fee_total

        df = pd.DataFrame({"其他字段": [1, 2, 3]})
        df = compute_fee_total(df)
        self.assertIn("费用总计（%）", df.columns)
        self.assertEqual(df["费用总计（%）"].isna().sum(), 3)

    def test_fee_total_not_from_database(self):
        import pandas as pd
        from export_fixed_fee_info import compute_fee_total

        df = pd.DataFrame(
            {
                "销售费（%）": [0.4],
                "托管费（%）": [0.1],
                "固定管理费（%）": [0.3],
                "申购费（%）": [0.0],
                "赎回费（%）": [0.0],
                "其他费用（%）": [0.0],
                "total_fixed_fee_db": [999.0],
            }
        )
        df = compute_fee_total(df)
        self.assertAlmostEqual(df["费用总计（%）"].iloc[0], 0.8)
        self.assertNotEqual(df["费用总计（%）"].iloc[0], 999.0)


class TestFeeFieldNameUnits(unittest.TestCase):
    """字段中文名与单位测试"""

    def test_purchase_amount_unit(self):
        import pandas as pd
        from export_fixed_fee_info import rename_fields

        df = pd.DataFrame({"purchase_amount": [10000, 50000]})
        df = rename_fields(df, ec.FEE_TABLE_COMMISSION)
        self.assertIn("购买金额（元）", df.columns)

    def test_holding_period_unit(self):
        import pandas as pd
        from export_fixed_fee_info import rename_fields

        df = pd.DataFrame({"holding_period": [7, 30]})
        df = rename_fields(df, ec.FEE_TABLE_COMMISSION)
        self.assertIn("持有期限（天）", df.columns)

    def test_min_holding_period_with_unit(self):
        import pandas as pd
        from export_fixed_fee_info import rename_fields

        df = pd.DataFrame({"min_holding_period": [180, 365]})
        df = rename_fields(df, ec.FEE_TABLE_COMMISSION)
        self.assertNotIn("最短持有期", df.columns)
        self.assertIn("最短持有期限（天）", df.columns)

    def test_condition_fields_in_disclosure_order(self):
        from export_fixed_fee_info import get_field_order

        order = get_field_order("disclosure", "merge_one_row")
        self.assertIn("购买金额（元）", order)
        self.assertIn("持有期限（天）", order)


class TestMainFlagDeduplication(unittest.TestCase):
    """主份额去重局部逻辑测试"""

    def test_dedup_keeps_main_flag_1(self):
        import pandas as pd

        df = pd.DataFrame(
            {
                "登记编码": ["Z001", "Z001", "Z002"],
                "发行机构销售代码": ["S001", "S001", "S002"],
                "子产品主标识": [1.0, 0.0, 1.0],
                "子产品名称": ["主份额", "非主份额", "主份额B"],
            }
        )
        df = df.sort_values(
            by=["登记编码", "发行机构销售代码", "子产品主标识"],
            ascending=[True, True, False],
        )
        df = df.drop_duplicates(subset=["登记编码", "发行机构销售代码"], keep="first")
        z001_records = df[df["登记编码"] == "Z001"]
        self.assertEqual(len(z001_records), 1)
        self.assertEqual(z001_records.iloc[0]["子产品主标识"], 1.0)
        self.assertEqual(z001_records.iloc[0]["子产品名称"], "主份额")

    def test_dedup_preserves_unique_products(self):
        import pandas as pd

        df = pd.DataFrame(
            {
                "登记编码": ["Z001", "Z002", "Z003"],
                "发行机构销售代码": ["S001", "S002", "S003"],
                "子产品主标识": [1.0, 1.0, 0.0],
            }
        )
        before_count = len(df)
        df = df.sort_values(
            by=["登记编码", "发行机构销售代码", "子产品主标识"],
            ascending=[True, True, False],
        )
        df = df.drop_duplicates(subset=["登记编码", "发行机构销售代码"], keep="first")
        self.assertEqual(before_count, len(df))

    def test_dedup_with_none_main_flag(self):
        import pandas as pd

        df = pd.DataFrame(
            {
                "登记编码": ["Z001", "Z001", "Z002"],
                "发行机构销售代码": ["S001", "S001", "S002"],
                "子产品主标识": [None, 1.0, 0.0],
            }
        )
        df = df.sort_values(
            by=["登记编码", "发行机构销售代码", "子产品主标识"],
            ascending=[True, True, False],
        )
        df = df.drop_duplicates(subset=["登记编码", "发行机构销售代码"], keep="first")
        z001 = df[df["登记编码"] == "Z001"]
        self.assertEqual(len(z001), 1)
        self.assertEqual(z001.iloc[0]["子产品主标识"], 1.0)

    def test_dedup_handles_null_and_empty_sale_code(self):
        import pandas as pd

        df = pd.DataFrame(
            {
                "登记编码": ["C1118119000129", "C1118119000129"],
                "发行机构销售代码": [None, ""],
                "子产品主标识": ["否", "是"],
            }
        )
        df["__sale_code_normalized__"] = (
            df["发行机构销售代码"].fillna("").astype(str).str.strip()
        )
        df["__sale_code_normalized__"] = df["__sale_code_normalized__"].replace(
            "",
            "__NO_SALE_CODE__",
        )
        df["__main_flag_int__"] = df["子产品主标识"].map({"是": 1, "否": 0}).fillna(0).astype(int)
        df = df.sort_values(
            by=["登记编码", "__sale_code_normalized__", "__main_flag_int__"],
            ascending=[True, True, False],
        )
        df = df.drop_duplicates(
            subset=["登记编码", "__sale_code_normalized__"],
            keep="first",
        )
        self.assertEqual(len(df), 1)
        self.assertEqual(df["子产品主标识"].iloc[0], "是")


class TestFeeTypeAndSql(unittest.TestCase):
    """SQL 与导出函数签名测试"""

    def test_default_fee_type_is_adjustment_for_adjustment_sql(self):
        from export_fixed_fee_info import build_query_sql

        sql, _ = build_query_sql(
            fee_type=ec.FEE_TYPE_ADJUSTMENT,
            time_range="point",
            target_date="2026-07-10",
        )
        self.assertIn("source_type = 2", sql)

    def test_disclosure_keyword_branch_example(self):
        content = "查询说明书费率"
        if "说明书费率" in content or "说明书列示" in content:
            fee_type = "disclosure"
        else:
            fee_type = "adjustment"
        self.assertEqual(fee_type, "disclosure")

    def test_adjustment_fee_type_when_no_keyword(self):
        content = "查询指定日期存续产品的固定费率"
        if "说明书费率" in content or "说明书列示" in content:
            fee_type = "disclosure"
        else:
            fee_type = "adjustment"
        self.assertEqual(fee_type, "adjustment")

    def test_sql_order_by_includes_main_flag(self):
        from export_fixed_fee_info import build_query_sql

        sql_point_disclosure, _ = build_query_sql(
            fee_type="disclosure",
            time_range="point",
            target_date="2026-07-10",
        )
        sql_point_adjustment, _ = build_query_sql(
            fee_type="adjustment",
            time_range="point",
            target_date="2026-07-10",
        )
        sql_interval_adjustment, _ = build_query_sql(
            fee_type="adjustment",
            time_range="interval",
            start_date="2026-07-01",
            end_date="2026-07-31",
        )
        self.assertIn("main_flag DESC", sql_point_disclosure)
        self.assertIn("main_flag DESC", sql_point_adjustment)
        self.assertIn("main_flag DESC", sql_interval_adjustment)

    def test_export_function_accepts_new_params(self):
        from export_fixed_fee_info import export_fixed_fee_info

        sig = inspect.signature(export_fixed_fee_info)
        params = sig.parameters
        self.assertIn("dedup_by_main_flag", params)
        self.assertIn("task", params)
        self.assertIn("overview_config", params)

    def test_dedup_param_default_is_false(self):
        from export_fixed_fee_info import export_fixed_fee_info

        sig = inspect.signature(export_fixed_fee_info)
        self.assertEqual(sig.parameters["dedup_by_main_flag"].default, False)


class TestFixedFeeChineseTransform(unittest.TestCase):
    """字段中文化转换测试"""

    def _import_fn(self):
        from export_fixed_fee_info import (
            FIXED_FEE_DICT_FIELDS,
            apply_fixed_fee_chinese_transform,
            rename_fields,
        )

        return rename_fields, apply_fixed_fee_chinese_transform, FIXED_FEE_DICT_FIELDS

    def test_rename_fields_source_type(self):
        import pandas as pd

        rename_fields, _, _ = self._import_fn()
        df = pd.DataFrame({"source_type": [1, 2, 1]})
        df = rename_fields(df, data_table="lh_dc_wealth_commision_charge")
        self.assertIn("费率类型", df.columns)
        self.assertNotIn("source_type", df.columns)

    def test_org_id_should_not_exist_in_export(self):
        from export_fixed_fee_info import build_query_sql

        sql_disclosure, _ = build_query_sql(
            fee_type="disclosure",
            time_range="point",
            target_date="2026-07-10",
        )
        sql_adjustment_point, _ = build_query_sql(
            fee_type="adjustment",
            time_range="point",
            target_date="2026-07-10",
        )
        sql_adjustment_range, _ = build_query_sql(
            fee_type="adjustment",
            time_range="interval",
            start_date="2026-07-01",
            end_date="2026-07-31",
        )
        for sql in [sql_disclosure, sql_adjustment_point, sql_adjustment_range]:
            select_part = sql.split("FROM")[0]
            self.assertNotIn(",s.org_id", select_part)
            self.assertNotIn("s.org_id,", select_part)

    def test_bool_to_yes_no_conversion(self):
        import pandas as pd

        _, apply_fixed_fee_chinese_transform, _ = self._import_fn()
        df = pd.DataFrame(
            {
                "是否初始份额": [1, 0, 1.0, 0.0, None],
                "是否多份额": [1, 0, 1, 0, 1],
                "子产品主标识": [1, 0, 1, 0, 1],
            }
        )
        df = apply_fixed_fee_chinese_transform(df, db=None)
        self.assertEqual(df["是否初始份额"].iloc[0], "是")
        self.assertEqual(df["是否初始份额"].iloc[1], "否")
        self.assertEqual(df["是否初始份额"].iloc[2], "是")
        self.assertEqual(df["是否初始份额"].iloc[3], "否")
        self.assertTrue(pd.isna(df["是否初始份额"].iloc[4]))
        self.assertEqual(df["是否多份额"].iloc[0], "是")
        self.assertEqual(df["是否多份额"].iloc[1], "否")
        self.assertEqual(df["子产品主标识"].iloc[0], "是")
        self.assertEqual(df["子产品主标识"].iloc[1], "否")

    def test_source_type_local_map(self):
        _, _, fixed_fee_dict_fields = self._import_fn()
        src_types = [field[0] for field in fixed_fee_dict_fields]
        self.assertIn("source_type", src_types)

    def test_dict_fields_definition(self):
        _, _, fixed_fee_dict_fields = self._import_fn()
        required = {
            "raising_type",
            "internal_rating",
            "investment_type",
            "open_type",
            "raising_currency",
            "bank_classification",
            "source_type",
            "actual_raising_statement",
        }
        defined = {field[0] for field in fixed_fee_dict_fields}
        self.assertEqual(required, defined)

    def test_actual_raising_statement_local_map(self):
        import pandas as pd

        _, apply_fixed_fee_chinese_transform, _ = self._import_fn()
        df = pd.DataFrame(
            {
                "实际募集情况说明": pd.array([1, 2, 3, 4, 5], dtype="Int64"),
            }
        )
        df = apply_fixed_fee_chinese_transform(df, db=None)
        self.assertEqual(df["实际募集情况说明"].iloc[0], "未成立")
        self.assertEqual(df["实际募集情况说明"].iloc[1], "有公告有数据")
        self.assertEqual(df["实际募集情况说明"].iloc[2], "有公告无数据")
        self.assertEqual(df["实际募集情况说明"].iloc[3], "未找到成立公告")
        self.assertEqual(df["实际募集情况说明"].iloc[4], "募集失败")

    def test_build_full_int_map_helper(self):
        from export_fixed_fee_info import _build_full_int_map

        full_map = _build_full_int_map({1: "A", 2: "B"})
        self.assertEqual(full_map[1], "A")
        self.assertEqual(full_map["1"], "A")
        self.assertEqual(full_map[1.0], "A")
        self.assertEqual(full_map[2.0], "B")

    def test_full_int_map_with_float_series(self):
        import pandas as pd
        from export_fixed_fee_info import _build_full_int_map

        full_map = _build_full_int_map({1: "未成立", 5: "募集失败"})
        mapped = pd.Series([1.0, 5.0, 1.0]).map(full_map)
        self.assertEqual(mapped.iloc[0], "未成立")
        self.assertEqual(mapped.iloc[1], "募集失败")

    def test_actual_raising_statement_in_basic_info(self):
        from export_fixed_fee_info import BASIC_INFO_FIELDS

        self.assertIn("实际募集情况说明", BASIC_INFO_FIELDS)

    def test_actual_raising_statement_in_rename_map(self):
        import pandas as pd
        from export_fixed_fee_info import rename_fields

        df = pd.DataFrame(
            {
                "actual_raising_statement": [1, 2, 5],
                "sub_id": ["a", "b", "c"],
            }
        )
        df = rename_fields(df, data_table="lh_dc_wealth_commision_charge")
        self.assertIn("实际募集情况说明", df.columns)
        self.assertNotIn("actual_raising_statement", df.columns)

    def test_fee_date_kept_in_export(self):
        import pandas as pd
        from export_fixed_fee_info import rename_fields

        df = pd.DataFrame({"fee_date": ["2026-01-01", "2026-01-15"], "sub_id": ["a", "b"]})
        df = rename_fields(df, data_table="lh_dc_wealth_commision_charge")
        self.assertIn("费率日期", df.columns)


class TestFilteringAndAdjustmentFeatures(unittest.TestCase):
    """v2.1.25-v2.1.30 特性测试"""

    def test_filter_actual_raising_failed_only_excludes_5(self):
        import pandas as pd

        df = pd.DataFrame(
            {
                "sub_id": ["a", "b", "c", "d", "e"],
                "actual_raising_statement": [1, 2, 3, 4, 5],
            }
        )
        excluded_values = {5}
        df_filtered = df[~df["actual_raising_statement"].isin(excluded_values)]
        self.assertEqual(len(df_filtered), 4)
        self.assertIn(1, df_filtered["actual_raising_statement"].values)
        self.assertNotIn(5, df_filtered["actual_raising_statement"].values)

    def test_adjustment_merge_one_row_fields(self):
        from export_fixed_fee_info import (
            ADJUSTMENT_FIELDS,
            FEE_DISPLAY_MERGE_ONE_ROW,
            FEE_TYPE_ADJUSTMENT,
            get_field_order,
        )

        self.assertEqual(len(ADJUSTMENT_FIELDS), 18)
        for fee_name in ["销售费", "托管费", "固定管理费", "认购费", "申购费", "赎回费"]:
            self.assertIn(f"调整前{fee_name}（%）", ADJUSTMENT_FIELDS)
            self.assertIn(f"调整后{fee_name}（%）", ADJUSTMENT_FIELDS)
            self.assertIn(f"{fee_name}调整幅度", ADJUSTMENT_FIELDS)

        fields = get_field_order(FEE_TYPE_ADJUSTMENT, FEE_DISPLAY_MERGE_ONE_ROW)
        self.assertEqual(len(fields), 42)
        self.assertEqual(fields[21], "调整日期")
        # 用户 2026-09-23 确认：文本类字段（其他费率描述）也展示调整前/调整后
        self.assertIn("调整前其他费率描述", fields)
        self.assertIn("调整后其他费率描述", fields)

    def test_rename_fields_adjustment_date(self):
        import pandas as pd
        from export_fixed_fee_info import (
            FEE_DISPLAY_MERGE_ONE_ROW,
            FEE_DISPLAY_TWO_ROW,
            FEE_TYPE_ADJUSTMENT,
            FEE_TYPE_DISCLOSURE,
            rename_fields,
        )

        df = pd.DataFrame({"fee_date": ["2026-01-01"]})
        df_adjusted = rename_fields(
            df.copy(),
            data_table="lh_dc_wealth_commision_charge",
            fee_type=FEE_TYPE_ADJUSTMENT,
            display_mode=FEE_DISPLAY_MERGE_ONE_ROW,
        )
        self.assertIn("调整日期", df_adjusted.columns)
        self.assertNotIn("费率日期", df_adjusted.columns)

        df_two_row = rename_fields(
            df.copy(),
            data_table="lh_dc_wealth_commision_charge",
            fee_type=FEE_TYPE_ADJUSTMENT,
            display_mode=FEE_DISPLAY_TWO_ROW,
        )
        self.assertIn("统计日期", df_two_row.columns)

        df_disclosure = rename_fields(
            df.copy(),
            data_table="lh_dc_wealth_commision_charge",
            fee_type=FEE_TYPE_DISCLOSURE,
            display_mode=FEE_DISPLAY_MERGE_ONE_ROW,
        )
        self.assertIn("费率日期", df_disclosure.columns)

    def test_filter_first_adjustments(self):
        import pandas as pd
        from export_fixed_fee_info import _filter_first_adjustments

        df = pd.DataFrame(
            {
                "sub_id": ["s1", "s2", "s3"],
                "调整前销售费（%）": [None, 0.15, 0.40],
                "调整前托管费（%）": [None, 0.02, 0.02],
                "调整前固定管理费（%）": [None, 0.05, 0.05],
                "调整前认购费（%）": [None, 0.0, 0.0],
                "调整前申购费（%）": [None, 0.0, 0.0],
                "调整前赎回费（%）": [None, 0.0, 0.0],
                "调整后销售费（%）": [0.40, 0.20, 0.40],
                "调整后托管费（%）": [0.02, 0.02, 0.03],
            }
        )
        df_filtered = _filter_first_adjustments(df)
        self.assertEqual(len(df_filtered), 2)
        self.assertNotIn("s1", df_filtered["sub_id"].values)
        self.assertIn("s2", df_filtered["sub_id"].values)
        self.assertIn("s3", df_filtered["sub_id"].values)

    def test_filter_first_adjustment_no_columns(self):
        import pandas as pd
        from export_fixed_fee_info import _filter_first_adjustments

        df = pd.DataFrame({"sub_id": ["s1", "s2"], "销售费（%）": [0.40, 0.20]})
        df_filtered = _filter_first_adjustments(df)
        self.assertEqual(len(df_filtered), 2)
        self.assertEqual(df_filtered["sub_id"].tolist(), ["s1", "s2"])

    def test_filter_first_adjustment_partial_none(self):
        import pandas as pd
        from export_fixed_fee_info import _filter_first_adjustments

        df = pd.DataFrame(
            {
                "sub_id": ["s1", "s2"],
                "调整前销售费（%）": [None, None],
                "调整前托管费（%）": [None, None],
                "调整前固定管理费（%）": [None, None],
                "调整前认购费（%）": [0.05, None],
                "调整前申购费（%）": [None, None],
                "调整前赎回费（%）": [None, None],
            }
        )
        df_filtered = _filter_first_adjustments(df)
        self.assertEqual(len(df_filtered), 1)
        self.assertIn("s1", df_filtered["sub_id"].values)
        self.assertNotIn("s2", df_filtered["sub_id"].values)

    def test_build_query_sql_secondary_classification(self):
        from export_fixed_fee_info import build_query_sql

        sql, _ = build_query_sql(
            fee_type="adjustment",
            time_range="interval",
            start_date="2026-01-01",
            end_date="2026-07-29",
            secondary_classifications=["固收增强类"],
        )
        self.assertIn("lh_secondary_classification1 IN ('固收增强类')", sql)

    def test_build_query_sql_no_secondary_filter(self):
        from export_fixed_fee_info import build_query_sql

        sql, _ = build_query_sql(
            fee_type="adjustment",
            time_range="interval",
            start_date="2026-01-01",
            end_date="2026-07-29",
            secondary_classifications=None,
        )
        self.assertNotIn("lh_secondary_classification1 IN", sql)

    def test_build_query_sql_multiple_secondary(self):
        from export_fixed_fee_info import build_query_sql

        sql, _ = build_query_sql(
            fee_type="adjustment",
            time_range="interval",
            start_date="2026-01-01",
            end_date="2026-07-29",
            secondary_classifications=["固收增强类", "纯固收类"],
        )
        self.assertIn("'固收增强类'", sql)
        self.assertIn("'纯固收类'", sql)


class TestC001BootstrapCleanup(unittest.TestCase):
    """入口引导收口测试"""

    def test_export_module_no_longer_embeds_scripts_dir_bootstrap(self):
        with open(_EXPORT_FIXED_FEE_FILE, encoding="utf-8") as file:
            source = file.read()
        self.assertNotIn("_SCRIPTS_DIR", source)
        self.assertNotIn("sys.path." "insert", source)
        self.assertIn("import kb_path", source)

    def test_export_module_imports_with_project_root_bootstrap(self):
        scripts_dir = os.path.join(_PROJECT_ROOT, "scripts")
        original_sys_path = list(sys.path)
        original_modules = {}
        try:
            sys.path[:] = [
                path for path in sys.path if os.path.abspath(path) != os.path.abspath(scripts_dir)
            ]

            stub_names = (
                "mydb_module",
                "year_table_lookback",
                "export_confirmation",
            )
            for name in stub_names:
                original_modules[name] = sys.modules.get(name)

            mydb_stub = types.ModuleType("mydb_module")
            mydb_stub.CMyDb = object
            sys.modules["mydb_module"] = mydb_stub

            year_table_stub = types.ModuleType("year_table_lookback")
            year_table_stub.get_month_start = lambda *_args, **_kwargs: "2026-07-01"
            year_table_stub.get_month_end = lambda *_args, **_kwargs: "2026-07-31"
            sys.modules["year_table_lookback"] = year_table_stub

            export_confirmation_stub = types.ModuleType("export_confirmation")
            export_confirmation_stub.confirm_fee_type = lambda *args, **kwargs: None
            export_confirmation_stub.confirm_fee_time_range = lambda *args, **kwargs: None
            export_confirmation_stub.confirm_fee_product_dimension = lambda *args, **kwargs: None
            export_confirmation_stub.confirm_fee_adjustment_display = lambda *args, **kwargs: None
            export_confirmation_stub.confirm_fee_data_table = lambda *args, **kwargs: None
            export_confirmation_stub.calc_adjustment_value = lambda *args, **kwargs: None
            export_confirmation_stub.get_fixed_fee_default_config = lambda *args, **kwargs: {}
            export_confirmation_stub.FEE_TYPE_DISCLOSURE = "disclosure"
            export_confirmation_stub.FEE_TYPE_ADJUSTMENT = "adjustment"
            export_confirmation_stub.FEE_TIME_RANGE_POINT = "point"
            export_confirmation_stub.FEE_TIME_RANGE_INTERVAL = "interval"
            export_confirmation_stub.FEE_DIM_SUB = "sub"
            export_confirmation_stub.FEE_DIM_PRODUCT = "product"
            export_confirmation_stub.FEE_DISPLAY_MERGE_ONE_ROW = "merge_one_row"
            export_confirmation_stub.FEE_DISPLAY_TWO_ROW = "two_row"
            export_confirmation_stub.FEE_DISPLAY_ACTUAL_ONLY = "actual_only"
            export_confirmation_stub.FEE_TABLE_COMMISSION = "lh_dc_wealth_commision_charge"
            export_confirmation_stub.FEE_TABLE_PROGRESSIVE = (
                "lh_dc_wealth_progressive_commission_charge"
            )
            sys.modules["export_confirmation"] = export_confirmation_stub

            spec = importlib.util.spec_from_file_location(
                "test_export_fixed_fee_bootstrap_target",
                _EXPORT_FIXED_FEE_FILE,
            )
            if spec is None or spec.loader is None:
                self.fail("无法构建 export_fixed_fee_info 测试导入规格")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertTrue(callable(module.export_fixed_fee_info))
        finally:
            sys.path[:] = original_sys_path
            for name, original in original_modules.items():
                if original is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = original


if __name__ == "__main__":
    unittest.main()

