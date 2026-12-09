"""爱玛 2026-12-08 同步表：角色、分表区间和已核对关联。"""

from datetime import date

from sqlalchemy import create_engine, text

from wealth_mcp.aima_tables import AIMA_SYNC_TABLES
from wealth_mcp.business import fetch_evaluations
from wealth_mcp.catalog import (
    CatalogBody, FieldDoc, TableDoc, default_bindings, empty_catalog, infer_partition, merge_inspection,
    parse_catalog, partition_problems,
)
from wealth_mcp.datasets import build_datasets, published_relations
from wealth_mcp.query import _physical_tables
from wealth_mcp.reports import _evaluation_table, _return_tables


def _field(name: str) -> dict:
    return {"name": name, "data_type": "varchar", "comment": name}


def test_sync_tables_do_not_collapse_return_families():
    tables = []
    for name in AIMA_SYNC_TABLES:
        role, partition = infer_partition(name)
        tables.append(TableDoc(name=name, role=role or "other", partition=partition))
    assert partition_problems(tables) == []
    nav = [table.name for table in tables if table.role == "nav"]
    disclosed = [table.name for table in tables if table.role == "disclosed_return"]
    assert nav == [f"lh_dc_wealth_product_net_worth_history_{year}" for year in range(2019, 2028)]
    assert disclosed == [f"lh_dc_wealth_annualized_simple_return_{year}" for year in range(2019, 2028)]
    assert not any("return2" in name or "compound" in name or "accumulated" in name or "max_drawdown" in name or "interpolate" in name for name in disclosed)
    balance = next(table for table in tables if table.name == "lh_dc_wealth_product_balance_2019")
    assert balance.partition.start == date(1900, 1, 1)
    assert balance.partition.end == date(2020, 1, 1)
    assert next(table for table in tables if table.name == "lh_dc_wealth_daily_eval_score").role == "evaluation"
    assert len(AIMA_SYNC_TABLES) == 171


def test_balance_2019_is_included_for_earlier_dates():
    dataset = {
        "physical_tables": ["lh_dc_wealth_product_balance_2019", "lh_dc_wealth_product_balance_2020"],
        "available_years": [2019, 2020],
    }
    assert _physical_tables(dataset, date(2018, 6, 1), date(2018, 6, 30)) == ["lh_dc_wealth_product_balance_2019"]
    assert _physical_tables(dataset, date(2020, 1, 1), date(2020, 1, 31)) == ["lh_dc_wealth_product_balance_2020"]


def test_sync_uses_table_comment_and_publishes_aima_relations():
    draft = parse_catalog(empty_catalog())
    inspected = [
        {"name": "lh_dc_wealth_product", "comment": "理财产品基本信息", "fields": [
            _field("product_id"), _field("product_code"), _field("org_id"),
        ]},
        {"name": "lh_dc_wealth_sub_product", "comment": "理财产品子产品信息表", "fields": [
            _field("sub_id"), _field("product_id"), _field("sale_code"), _field("main_flag"),
        ]},
        {"name": "lh_dc_wealth_benchmark_summary", "comment": "业绩比较基准汇总表", "fields": [
            _field("sub_id"), _field("benchmark_start_date"), _field("benchmark_end_date"), _field("benchmark_min"),
        ]},
        {"name": "lh_dc_wealth_app_product_data", "comment": "营销产品总表", "fields": [_field("product_code"), _field("sub_id")]},
        {"name": "lh_dc_wealth_daily_eval_score", "comment": "联合智评每日评价评分结果表", "fields": [
            _field("sub_id"), _field("calculate_date"), _field("comp_tier1"), _field("valid"),
        ]},
        {"name": "lh_dc_wealth_annualized_simple_return2_2026", "comment": "理财产品年化单利收益率表2", "fields": [
            _field("sub_id"), _field("calculate_date"),
        ]},
        {"name": "lh_dc_wealth_annualized_simple_return_2026", "comment": "理财产品年化单利收益率表", "fields": [
            _field("sub_id"), _field("calculate_date"), _field("month_annualized_simple_return"),
            _field("month_annualized_simple_return_benchmark_lower"),
        ]},
        {"name": "lh_dc_wealth_product_series", "comment": "理财产品系列表", "fields": [
            _field("product_id"), _field("series_id"), _field("sub_series_id"),
        ]},
        {"name": "lh_dc_wealth_sub_series", "comment": "理财产品子系列信息", "fields": [
            _field("sub_series_id"), _field("sub_series_name"),
        ]},
    ]
    merged = merge_inspection(draft, inspected, [])
    product = next(table for table in merged.tables if table.name == "lh_dc_wealth_product")
    assert product.business_name == "理财产品基本信息"
    assert product.keys == ["product_id"]
    default_bindings(merged)
    assert merged.bindings["evaluation"].literals["agency"] == "联合智评"
    assert merged.bindings["evaluation"].columns["rating"] == "comp_tier1"
    located = _evaluation_table(merged)
    assert located is not None
    assert located[1]["agency"] == ("literal", "联合智评")
    returns = _return_tables(merged)
    assert [table.name for table in returns] == ["lh_dc_wealth_annualized_simple_return_2026"]
    datasets = build_datasets(merged, {table.name for table in merged.tables})
    relations = {item["id"]: item for item in published_relations(merged, datasets)}
    assert relations["share_to_benchmark_summary"]["date_column"] == "benchmark_start_date"
    assert relations["share_to_benchmark_summary"]["end_column"] == "benchmark_end_date"
    assert relations["share_to_benchmark_summary"]["period"] == "covering"
    assert relations["app_shelf_to_product"]["left_keys"] == ["product_code"]
    assert relations["series_to_sub_series"]["left_keys"] == ["sub_series_id"]
    assert relations["share_to_daily_eval"]["date_column"] == "calculate_date"
    assert "share_to_benchmark" not in relations


def test_evaluation_literal_is_bound_not_interpolated():
    catalog = CatalogBody(tables=[
        TableDoc(name="lh_dc_wealth_daily_eval_score", role="evaluation", fields=[
            FieldDoc(name="sub_id"), FieldDoc(name="calculate_date"), FieldDoc(name="comp_tier1"), FieldDoc(name="valid"),
        ]),
    ])
    default_bindings(catalog)
    table, columns = _evaluation_table(catalog)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_daily_eval_score (sub_id TEXT, calculate_date TEXT, comp_tier1 TEXT, valid INTEGER)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_daily_eval_score VALUES ('S1','2026-12-01','A',1), ('S1','2026-11-01','B',1)"
        ))
    found = fetch_evaluations(engine, table, columns, ["S1"], date(2026, 12, 2))
    assert found["S1"][0]["agency"] == "联合智评"
    assert {point["rating"] for point in found["S1"]} == {"A", "B"}
