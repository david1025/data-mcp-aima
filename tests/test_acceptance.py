import json
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from openpyxl import load_workbook
from sqlalchemy import create_engine, text

from wealth_mcp.analysis import run_dashboard, summarize_dataset
from wealth_mcp.catalog import CatalogBody, FieldDoc, TableDoc
from wealth_mcp.datasets import build_datasets, coverage_report, published_relations
from wealth_mcp.exporting import write_csv, write_xlsx
from wealth_mcp.jsonutil import json_value
from wealth_mcp.query import run_dataset_query
from wealth_mcp.service import DatasetExportRequest, _digest


def _field(name, **kwargs):
    return FieldDoc(name=name, queryable=True, filterable=True, **kwargs)


def test_mysql_values_survive_mcp_json_and_excel_types(tmp_path: Path):
    payload = {"net_worth": Decimal("1.02000000"), "net_worth_date": date(2026, 1, 2)}
    encoded = json.dumps(payload, ensure_ascii=False, default=json_value)
    assert json.loads(encoded) == {"net_worth": "1.02000000", "net_worth_date": "2026-01-02"}

    xlsx = tmp_path / "typed.xlsx"
    csv_path = tmp_path / "typed.csv"
    rows = [[Decimal("1.02000000"), date(2026, 1, 2), Decimal("1.5")]]
    write_xlsx(xlsx, ["净值", "日期", "整数小数"], rows, [])
    write_csv(csv_path, ["净值", "日期", "整数小数"], rows, [])
    book = load_workbook(xlsx)
    sheet = book["结果 1"]
    assert sheet["A2"].value == 1.02
    assert sheet["A2"].number_format == "0.00000000"
    assert getattr(sheet["B2"].value, "date", lambda: sheet["B2"].value)() == date(2026, 1, 2)
    assert sheet["C2"].value == 1.5
    assert "1.02000000" in csv_path.read_text(encoding="utf-8")


def test_export_snapshot_changes_when_rows_change():
    caller = {"subject": "tok", "revision": 1}
    request = DatasetExportRequest(report_id="dataset:nav", payload={"dataset": "nav"})
    first = _digest(caller, request, 3, [["1.02"]], [{"name": "关联", "rows": [["旧名称"]]}])
    second = _digest(caller, request, 3, [["1.02"]], [{"name": "关联", "rows": [["新名称"]]}])
    assert first != second


def test_cross_year_query_as_of_and_missing_year():
    catalog = CatalogBody(tables=[
        TableDoc(name="product_net_worth_history_2025", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("net_worth"),
        ]),
        TableDoc(name="product_net_worth_history_2026", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("net_worth"),
        ]),
    ])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE product_net_worth_history_2025 (sub_id TEXT, net_worth_date TEXT, net_worth TEXT)"))
        connection.execute(text("CREATE TABLE product_net_worth_history_2026 (sub_id TEXT, net_worth_date TEXT, net_worth TEXT)"))
        connection.execute(text("INSERT INTO product_net_worth_history_2025 VALUES ('S1','2025-12-20','1.00')"))
        connection.execute(text("INSERT INTO product_net_worth_history_2026 VALUES ('S1','2026-02-01','1.10'), ('S1','2026-08-01','1.20')"))
    licensed = {table.name for table in catalog.tables}
    both = run_dataset_query(engine, catalog, {
        "dataset": "series:product_net_worth_history",
        "fields": ["sub_id", "net_worth_date", "net_worth"],
        "start": "2025-01-01",
        "end": "2026-12-31",
        "sub_ids": ["S1"],
    }, licensed, 1, export=False)
    assert both["row_count"] == 3
    assert both["missing_years"] == []

    cutoff = run_dataset_query(engine, catalog, {
        "dataset": "series:product_net_worth_history",
        "fields": ["net_worth_date", "net_worth"],
        "as_of": "2026-06-01",
        "sub_ids": ["S1"],
    }, licensed, 1, export=False)
    assert [row[0] for row in cutoff["rows"]] == ["2025-12-20", "2026-02-01"]

    only_2026 = CatalogBody(tables=[catalog.tables[1]])
    gap = run_dataset_query(engine, only_2026, {
        "dataset": "series:product_net_worth_history",
        "fields": ["net_worth_date"],
        "start": "2025-01-01",
        "end": "2026-12-31",
        "sub_ids": ["S1"],
    }, {"product_net_worth_history_2026"}, 1, export=False)
    assert gap["rows"] == [["2026-02-01"], ["2026-08-01"]]
    assert gap["missing_years"] == [2025]


def test_summarize_refuses_a_truncated_sample():
    catalog = CatalogBody(tables=[
        TableDoc(name="amounts", keys=["id"], time_column="as_of", fields=[
            _field("id"), _field("as_of"), _field("principal"),
        ]),
    ])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE amounts (id TEXT, as_of TEXT, principal TEXT)"))
        rows = [{"id": str(index), "as_of": "2026-12-02", "principal": "1"} for index in range(20001)]
        connection.execute(text("INSERT INTO amounts (id, as_of, principal) VALUES (:id, :as_of, :principal)"), rows)
    summarized = summarize_dataset(engine, catalog, {
        "dataset": "table:amounts",
        "measures": [{"field": "principal", "op": "sum"}],
        "filters": [{"field": "as_of", "op": "eq", "value": "2026-12-02"}],
    }, {"amounts"}, 1)
    assert summarized["groups"][0]["principal_sum"] == "20001"
    assert summarized["detail_row_count"] == 20001


def test_attached_column_keeps_its_own_value():
    catalog = CatalogBody(tables=[
        TableDoc(name="left_side", keys=["id"], fields=[_field("id"), _field("tag", label="标签")]),
        TableDoc(name="right_side", keys=["id"], fields=[_field("id"), _field("tag", label="标签")]),
    ], relations=[{
        "id": "left_to_right", "left_dataset": "table:left_side", "right_dataset": "table:right_side",
        "left_keys": ["id"], "right_keys": ["id"], "cardinality": "many_to_one", "many_handling": "attach_column",
        "status": "published", "note": "同名标签分别保留",
    }])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE left_side (id TEXT, tag TEXT)"))
        connection.execute(text("CREATE TABLE right_side (id TEXT, tag TEXT)"))
        connection.execute(text("INSERT INTO left_side VALUES ('1','left')"))
        connection.execute(text("INSERT INTO right_side VALUES ('1','right')"))
    result = run_dataset_query(engine, catalog, {
        "dataset": "table:left_side",
        "fields": ["tag"],
        "attach": [{"dataset": "table:right_side", "fields": ["tag"]}],
    }, {"left_side", "right_side"}, 1, export=False)
    assert result["rows"] == [["left", "right"]]
    assert result["column_meta"][0]["source_field"] == "tag"
    assert result["column_meta"][1]["source_dataset"] == "table:right_side"
    assert result["column_meta"][1]["source_field"] == "tag"


def test_dictionary_relations_use_real_keys_and_coverage_splits_counts():
    catalog = CatalogBody(tables=[
        TableDoc(name="lh_dc_wealth_product", role="product", keys=["product_id"], fields=[
            _field("product_id"), _field("product_code"), _field("org_id"),
        ]),
        TableDoc(name="lh_dc_wealth_org", keys=["id"], fields=[_field("id"), _field("org_name")]),
        TableDoc(name="lh_dc_wealth_performance_benchmark", keys=["sub_id"], time_column="benchmark_date", fields=[
            _field("sub_id"), _field("benchmark_date"),
        ]),
        TableDoc(name="lh_dc_wealth_sub_product", role="share", keys=["sub_id"], fields=[_field("sub_id")]),
        TableDoc(name="lh_dc_wealth_simple_return_ranking_2026", keys=["product_code"], time_column="rank_date", fields=[
            _field("product_code"), _field("rank_date"),
        ]),
        TableDoc(name="lh_dc_wealth_app_daily_product_data", keys=["product_code"], fields=[_field("product_code")]),
        TableDoc(name="lh_dc_wealth_benchmark_index", keys=["index_id"], fields=[_field("index_id")]),
        TableDoc(name="lh_dc_wealth_index_info", keys=["id"], fields=[_field("id"), _field("index_name")]),
        TableDoc(name="licensed_partial", fields=[
            *[_field(f"present_{index}") for index in range(3)],
            *[FieldDoc(name=f"absent_{index}", queryable=False, missing=True) for index in range(9)],
        ]),
    ])
    datasets = build_datasets(catalog, {table.name for table in catalog.tables})
    relations = {item["id"]: item for item in published_relations(catalog, datasets)}
    assert relations["product_to_org"]["right_keys"] == ["id"]
    assert relations["share_to_benchmark"]["date_condition"] == "benchmark_date"
    assert relations["product_to_ranking"]["left_keys"] == ["product_code"]
    assert relations["product_to_ranking"]["date_condition"] == "rank_date"
    assert relations["shelf_to_product"]["left_keys"] == ["product_code"]
    assert relations["benchmark_to_index"]["right_keys"] == ["id"]

    report = coverage_report(catalog, {table.name for table in catalog.tables})
    partial = [row for row in report["fields"] if row["table"] == "licensed_partial"]
    assert sum(row["status"] == "可查明细" for row in partial) == 3
    assert sum(row["status"] == "字段缺失" for row in partial) == 9
    assert report["matched_fields"] < report["purchased_fields"]
    assert report["field_coverage"]["denominator"] == report["purchased_fields"]
    assert report["field_coverage"]["numerator"] == report["queryable_fields"]


def test_aima_weekly_reconciles_two_periods_with_template_windows():
    catalog = CatalogBody(tables=[
        TableDoc(name="lh_dc_wealth_product", role="product", keys=["product_id"], fields=[
            _field("product_id"), _field("product_code"), _field("actual_end_date"), _field("org_id"),
        ]),
        TableDoc(name="lh_dc_wealth_sub_product", role="share", keys=["sub_id"], fields=[
            _field("sub_id"), _field("product_id"), _field("sale_code"), _field("main_flag"), _field("valid"),
        ]),
        TableDoc(name="nav_2025", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("net_worth"),
        ]),
        TableDoc(name="nav_2026", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("net_worth"),
        ]),
        TableDoc(name="customer_holding", keys=["holding_id"], time_column="as_of", entity="holding_batch", fields=[
            _field("holding_id"), _field("batch_id"), _field("product_code"), _field("sale_code"), _field("principal"),
            _field("subscribe_date"), _field("subscribe_nav"), _field("shares"), _field("as_of"),
        ]),
        TableDoc(name="customer_flow", keys=["holding_id"], time_column="trade_date", entity="holding_batch", fields=[
            _field("holding_id"), _field("batch_id"), _field("sale_code"), _field("trade_date"), _field("amount"), _field("direction"),
        ]),
    ])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE lh_dc_wealth_product (product_id TEXT, product_code TEXT, actual_end_date TEXT, org_id TEXT, valid INTEGER)"))
        connection.execute(text("CREATE TABLE lh_dc_wealth_sub_product (sub_id TEXT, product_id TEXT, sale_code TEXT, main_flag INTEGER, valid INTEGER)"))
        connection.execute(text("CREATE TABLE nav_2025 (sub_id TEXT, net_worth_date TEXT, net_worth TEXT)"))
        connection.execute(text("CREATE TABLE nav_2026 (sub_id TEXT, net_worth_date TEXT, net_worth TEXT)"))
        connection.execute(text("CREATE TABLE customer_holding (holding_id TEXT, batch_id TEXT, product_code TEXT, sale_code TEXT, principal TEXT, subscribe_date TEXT, subscribe_nav TEXT, shares TEXT, as_of TEXT)"))
        connection.execute(text("CREATE TABLE customer_flow (holding_id TEXT, batch_id TEXT, sale_code TEXT, trade_date TEXT, amount TEXT, direction TEXT)"))
        connection.execute(text("INSERT INTO lh_dc_wealth_product VALUES ('P1','C1','2026-11-30','ORG',1)"))
        connection.execute(text("INSERT INTO lh_dc_wealth_sub_product VALUES ('S1','P1','SALE1',1,1)"))
        connection.execute(text("INSERT INTO nav_2025 VALUES ('S1','2025-12-02','1.00')"))
        connection.execute(text("INSERT INTO nav_2026 VALUES ('S1','2026-12-02','1.03')"))
        connection.execute(text(
            "INSERT INTO customer_holding VALUES "
            "('H1','B1','C1','SALE1','80','2026-01-02','1.00','10','2026-11-25'),"
            "('H1','B1','C1','SALE1','100','2026-01-02','1.00','10','2026-12-02'),"
            "('H2','B1','C1','SALE1','50','2026-01-02','1.00','5','2026-11-25'),"
            "('H2','B1','C1','SALE1','60','2026-01-02','1.00','5','2026-12-02'),"
            "('H3','B1','C1','SALE1','30','2026-01-02','1.00','3','2026-11-25')"
        ))
        connection.execute(text("INSERT INTO customer_flow VALUES ('H3','B1','SALE1','2026-12-01','15','到账')"))
    from wealth_mcp.catalog import Binding, RuleDoc
    catalog.bindings = {
        "product": Binding(table="lh_dc_wealth_product"),
        "share": Binding(table="lh_dc_wealth_sub_product"),
    }
    catalog.rules = [
        RuleDoc(id="main-share", name="主份额", kind="fixed", summary="main_flag = 1"),
        RuleDoc(id="valid-row", name="有效记录", kind="fixed", summary="valid = 1"),
    ]
    result = run_dashboard(engine, catalog, {
        "dashboard": "aima_weekly",
        "batch_id": "B1",
        "as_of": "2026-12-02",
        "previous_as_of": "2026-11-25",
        "extra_fields": ["org_id"],
    }, {table.name for table in catalog.tables}, 1, {"product", "share", "nav", "customer"})
    by_id = {dict(zip(result["columns"], row))["持仓明细"]: dict(zip(result["columns"], row)) for row in result["rows"]}
    assert set(by_id) == {"H1", "H2", "H3"}
    row = by_id["H1"]
    assert row["持仓批次"] == "B1"
    assert row["持有本金"] == "100"
    assert row["认购日"] == "2026-01-02"
    assert row["持有份额"] == "10"
    assert row["期末净值"] == "1.03"
    assert row["期末净值日"] == "2026-12-02"
    assert row["周度本金差额"] == "20"
    assert row["到期到账"] == ""
    assert by_id["H2"]["周度本金差额"] == "10"
    assert by_id["H2"]["到期到账"] == ""
    assert by_id["H3"]["持有本金"] == "0"
    assert by_id["H3"]["周度本金差额"] == "-30"
    assert by_id["H3"]["到期到账"] == "15"
    assert row["加列:org_id"] == "ORG"
    assert [item["name"] for item in result["related_sheets"]] == ["理财结构", "到期统计", "理财收益", "综合收益率"]
    assert any(item[0] == "H3" for item in result["related_sheets"][1]["rows"])
    income = {item[1]: item for item in result["related_sheets"][2]["rows"]}
    assert income["H3"][6] == "15"
    expected = (Decimal("1.03") - Decimal("1.00")) / Decimal(365) * Decimal(365) / Decimal("1.00")
    assert row["近365日年化"] == format(expected, "f").rstrip("0").rstrip(".")


def test_export_keeps_every_row_and_every_related_key():
    catalog = CatalogBody(tables=[
        TableDoc(name="amounts", keys=["id"], fields=[_field("id"), _field("principal")]),
        TableDoc(name="left_side", keys=["id"], fields=[_field("id"), _field("tag", label="标签")]),
        TableDoc(name="right_side", keys=["id"], fields=[_field("id"), _field("tag", label="标签")]),
    ], relations=[{
        "id": "left_to_right", "left_dataset": "table:left_side", "right_dataset": "table:right_side",
        "left_keys": ["id"], "right_keys": ["id"], "cardinality": "many_to_one",
        "many_handling": "attach_column", "status": "published", "note": "逐键补列",
    }])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE amounts (id TEXT, principal TEXT)"))
        connection.execute(text("CREATE TABLE left_side (id TEXT, tag TEXT)"))
        connection.execute(text("CREATE TABLE right_side (id TEXT, tag TEXT)"))
        connection.execute(
            text("INSERT INTO amounts (id, principal) VALUES (:id, '1')"),
            [{"id": str(index)} for index in range(20001)],
        )
        connection.execute(
            text("INSERT INTO left_side (id, tag) VALUES (:id, 'left')"),
            [{"id": str(index)} for index in range(501)],
        )
        connection.execute(
            text("INSERT INTO right_side (id, tag) VALUES (:id, :tag)"),
            [{"id": str(index), "tag": f"right-{index}"} for index in range(501)],
        )
    exported = run_dataset_query(engine, catalog, {
        "dataset": "table:amounts", "fields": ["id", "principal"],
    }, {"amounts", "left_side", "right_side"}, 1, export=True)
    assert exported["truncated"] is False
    assert exported["row_count"] == 20001
    assert sum(Decimal(row[1]) for row in exported["rows"]) == Decimal(20001)
    attached = run_dataset_query(engine, catalog, {
        "dataset": "table:left_side", "fields": ["id"],
        "attach": [{"dataset": "table:right_side", "fields": ["tag"]}],
    }, {"amounts", "left_side", "right_side"}, 1, export=True)
    assert attached["truncated"] is False
    assert attached["row_count"] == 501
    assert {row[0]: row[1] for row in attached["rows"]}["500"] == "right-500"


def test_named_dates_become_dataset_time_columns_and_latest_nav_stops_at_as_of():
    from wealth_mcp.catalog import inherit_templates
    from wealth_mcp.reports import ReportRequest, _latest_nav
    for column in ("rank_date", "capture_date", "statistics_date"):
        catalog = CatalogBody(tables=[TableDoc(name=f"t_{column}", fields=[FieldDoc(name=column, data_type="date", queryable=True, filterable=True)])])
        dataset = build_datasets(catalog, {f"t_{column}"})[0]
        assert dataset["time_column"] == column
    catalog = CatalogBody(tables=[
        TableDoc(name="nav_2025", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("is_initial"), _field("net_worth"), _field("accumulated_net"),
        ]),
        TableDoc(name="nav_2026", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("is_initial"), _field("net_worth"), _field("accumulated_net"),
        ]),
    ])
    inherit_templates(catalog)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE nav_2025 (sub_id TEXT, net_worth_date TEXT, is_initial INTEGER, net_worth TEXT, accumulated_net TEXT)"))
        connection.execute(text("CREATE TABLE nav_2026 (sub_id TEXT, net_worth_date TEXT, is_initial INTEGER, net_worth TEXT, accumulated_net TEXT)"))
        connection.execute(text("INSERT INTO nav_2025 VALUES ('S1','2025-12-20',0,'1.00','1.00'), ('S2','2025-12-31',0,'1.20','1.20')"))
        connection.execute(text("INSERT INTO nav_2026 VALUES ('S1','2026-01-03',0,'1.10','1.10')"))
    shares = [
        {"product_code": "C1", "product_id": "P1", "sub_id": "S1", "share_name": "A"},
        {"product_code": "C2", "product_id": "P2", "sub_id": "S2", "share_name": "B"},
    ]
    _columns, rows, _summary, actual, _notes = _latest_nav(
        engine, catalog, ReportRequest(report_id="latest_nav", as_of=date(2025, 12, 31)), shares, [], 1,
    )
    assert {row[4] for row in rows} == {"2025-12-20", "2025-12-31"}
    assert actual["end"] == "2025-12-31"
    assert "2026-01-03" not in {row[4] for row in rows}


def test_export_stops_when_the_result_exceeds_the_hard_cap(monkeypatch):
    import wealth_mcp.query as query_module
    monkeypatch.setattr(query_module, "EXPORT_LIMIT", 10)
    monkeypatch.setattr(query_module, "EXPORT_HARD_CAP", 25)
    catalog = CatalogBody(tables=[
        TableDoc(name="amounts", keys=["id"], fields=[_field("id"), _field("principal")]),
    ])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE amounts (id TEXT, principal TEXT)"))
        connection.execute(
            text("INSERT INTO amounts (id, principal) VALUES (:id, '1')"),
            [{"id": str(index)} for index in range(30)],
        )
    try:
        run_dataset_query(engine, catalog, {"dataset": "table:amounts", "fields": ["id"]}, {"amounts"}, 1, export=True)
    except Exception as exc:
        assert exc.code == "scope_too_large"
        assert "已停止" in exc.message
    else:
        raise AssertionError("超过硬上限时应当停止，而不是返回截断文件")


def test_weekly_keeps_other_batches_out_and_prices_cash_by_daily_shares():
    catalog = CatalogBody(tables=[
        TableDoc(name="lh_dc_wealth_product", role="product", keys=["product_id"], fields=[
            _field("product_id"), _field("product_code"), _field("actual_end_date"),
        ]),
        TableDoc(name="lh_dc_wealth_sub_product", role="share", keys=["sub_id"], fields=[
            _field("sub_id"), _field("product_id"), _field("sale_code"), _field("main_flag"), _field("valid"),
        ]),
        TableDoc(name="nav_2026", role="nav", keys=["sub_id"], time_column="net_worth_date", fields=[
            _field("sub_id"), _field("net_worth_date"), _field("net_worth"), _field("revenue_per_10k_share"), _field("yield_7d"),
        ]),
        TableDoc(name="customer_holding", keys=["holding_id"], time_column="as_of", entity="holding_batch", fields=[
            _field("holding_id"), _field("batch_id"), _field("product_code"), _field("sale_code"), _field("principal"),
            _field("shares"), _field("as_of"),
        ]),
        TableDoc(name="customer_flow", keys=["holding_id"], time_column="trade_date", entity="holding_batch", fields=[
            _field("holding_id"), _field("trade_date"), _field("amount"), _field("direction"), _field("share_change"),
        ]),
    ])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE lh_dc_wealth_product (product_id TEXT, product_code TEXT, actual_end_date TEXT)"))
        connection.execute(text("CREATE TABLE lh_dc_wealth_sub_product (sub_id TEXT, product_id TEXT, sale_code TEXT, main_flag INTEGER, valid INTEGER)"))
        connection.execute(text("CREATE TABLE nav_2026 (sub_id TEXT, net_worth_date TEXT, net_worth TEXT, revenue_per_10k_share TEXT, yield_7d TEXT)"))
        connection.execute(text("CREATE TABLE customer_holding (holding_id TEXT, batch_id TEXT, product_code TEXT, sale_code TEXT, principal TEXT, shares TEXT, as_of TEXT)"))
        connection.execute(text("CREATE TABLE customer_flow (holding_id TEXT, trade_date TEXT, amount TEXT, direction TEXT, share_change TEXT)"))
        connection.execute(text("INSERT INTO lh_dc_wealth_product VALUES ('P1','C1','2027-01-01')"))
        connection.execute(text("INSERT INTO lh_dc_wealth_sub_product VALUES ('S1','P1','SALE1',1,1), ('S2','P1','SALE2',1,1)"))
        connection.execute(text("INSERT INTO lh_dc_wealth_product VALUES ('P9','C9','2027-10-01')"))
        connection.execute(text("INSERT INTO lh_dc_wealth_sub_product VALUES ('S9','P9','SALE1',1,1)"))
        connection.execute(text(
            "INSERT INTO nav_2026 VALUES "
            "('S1','2026-11-29','1.00','1','0.021'), ('S1','2026-11-30','1.00','1','0.021'),"
            "('S1','2026-12-01','1.00','1','0.021'), ('S1','2026-12-02','1.10','1','0.021'),"
            "('S2','2026-12-01','1.00','1','0.021'), ('S2','2026-12-02','1.10','1','0.021'),"
            "('S9','2026-12-02','7.77',NULL,NULL)"
        ))
        connection.execute(text(
            "INSERT INTO customer_holding VALUES "
            "('H1','B1','C1','SALE1','10','10000','2026-11-29'),"
            "('H1','B1','C1','SALE1','10','10000','2026-11-30'),"
            "('H1','B1','C1','SALE1','10','10000','2026-12-01'),"
            "('H1','B1','C1','SALE1','20','20000','2026-12-02'),"
            "('H2','B1','C1','SALE2','20','20000','2026-12-02'),"
            "('H3','B1','C1','SALE1','30','3','2026-11-30'),"
            "('H9','B2','C1','SALE9','60','1','2026-12-02')"
        ))
        connection.execute(text(
            "INSERT INTO customer_flow VALUES "
            "('H2','2026-12-01','0','申购','10000'),"
            "('H2','2026-12-02','0','申购','10000'),"
            "('H3','2026-12-01','15','到账',NULL),"
            "('H9','2026-12-01','60','到账',NULL)"
        ))
    from wealth_mcp.catalog import Binding, RuleDoc
    catalog.bindings = {
        "product": Binding(table="lh_dc_wealth_product"),
        "share": Binding(table="lh_dc_wealth_sub_product"),
    }
    catalog.rules = [
        RuleDoc(id="main-share", name="主份额", kind="fixed", summary="main_flag = 1"),
        RuleDoc(id="valid-row", name="有效记录", kind="fixed", summary="valid = 1"),
    ]
    result = run_dashboard(engine, catalog, {
        "dashboard": "aima_weekly", "batch_id": "B1", "as_of": "2026-12-02", "previous_as_of": "2026-11-30",
    }, {table.name for table in catalog.tables}, 1, {"product", "share", "nav", "customer"})
    by_id = {dict(zip(result["columns"], row))["持仓明细"]: dict(zip(result["columns"], row)) for row in result["rows"]}
    assert set(by_id) == {"H1", "H2", "H3"}
    assert by_id["H1"]["现金管理收益"] == "3"
    assert by_id["H1"]["持有收益"] == "5"
    assert by_id["H1"]["期末净值"] == "1.10"
    assert by_id["H2"]["现金管理收益"] == "3"
    assert by_id["H1"]["近7日年化"] == "0.021"
    assert by_id["H1"]["披露七日年化"] == "0.021"
    assert by_id["H3"]["到期到账"] == "15"
    assert by_id["H3"]["持仓批次"] == "B1"
    assert "60" not in {row["到期到账"] for row in by_id.values()}
    earlier = run_dashboard(engine, catalog, {
        "dashboard": "aima_weekly", "batch_id": "B1", "as_of": "2026-12-02", "previous_as_of": "2026-11-29",
    }, {table.name for table in catalog.tables}, 1, {"product", "share", "nav", "customer"})
    earlier_by_id = {row[0]: dict(zip(earlier["columns"], row)) for row in earlier["rows"]}
    assert earlier_by_id["H1"]["持有收益"] == "5"
    assert earlier_by_id["H1"]["现金管理收益"] == "4"

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM customer_holding WHERE holding_id='H1' AND as_of='2026-12-02'"))
        connection.execute(text("INSERT INTO customer_flow VALUES ('H1','2026-12-02','3','到账','-10000')"))
        connection.execute(text("INSERT INTO customer_holding VALUES ('H4','B1',NULL,'SALE1','50','50','2026-12-02')"))
    redeemed = run_dashboard(engine, catalog, {
        "dashboard": "aima_weekly", "batch_id": "B1", "as_of": "2026-12-02", "previous_as_of": "2026-11-30",
    }, {table.name for table in catalog.tables}, 1, {"product", "share", "nav", "customer"})
    redeemed_by_id = {row[0]: dict(zip(redeemed["columns"], row)) for row in redeemed["rows"]}
    assert redeemed_by_id["H1"]["持有收益"] == "0"
    assert redeemed_by_id["H1"]["到期到账"] == "3"
    assert redeemed_by_id["H4"]["期末净值"] == ""
    assert redeemed["missing"] == [
        {"holding_id": "H4", "product_code": None, "sale_code": "SALE1", "reason": "匹配到多个份额"}
    ]


def test_dashboard_weekly_download_uses_same_rows_and_business_groups(admin):
    from wealth_mcp import db
    from wealth_mcp.db import make_engine
    from wealth_mcp.service import publish_draft, sync_draft

    state, client = admin["state"], admin["client"]
    state.license = state.license.model_copy(update={
        "tables": [*state.license.tables, "customer_holding"], "packages": [*state.license.packages, "customer"],
    })
    engine = make_engine(state.settings.business_url)
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE customer_holding (holding_id TEXT, batch_id TEXT, product_code TEXT, sale_code TEXT, "
            "principal INTEGER, shares INTEGER, as_of DATE, cooperation_bank TEXT, product_category TEXT, risk_level TEXT)"
        ))
        connection.execute(text(
            "INSERT INTO customer_holding VALUES "
            "('H1','B1','C12345','SALE1',80,80,'2026-01-02','合作行甲','银行PR1风险理财','R1'),"
            "('H1','B1','C12345','SALE1',100,100,'2026-12-02','合作行乙','银行PR1风险理财','PR1')"
        ))
    engine.dispose()
    with db.platform_session(state.sessions) as session:
        sync_draft(state, session)
        publish_draft(state, session)
    token = client.post("/api/v1/tokens", json={"display_name": "周报测试"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "run_dashboard", "arguments": {
            "dashboard": "aima_weekly", "batch_id": "B1", "as_of": "2026-12-02",
            "previous_as_of": "2026-01-02", "export": True,
        },
    }}
    for _ in range(2):
        response = client.post("/mcp", headers=headers, json=message)
        result = response.json()["result"]
        assert result["isError"] is False
        payload = json.loads(result["content"][0]["text"])
        url = urlsplit(next(item["download_url"] for item in payload["export"]["formats"] if item["format"] == "xlsx"))
        downloaded = client.get(f"{url.path}?{url.query}")
        assert downloaded.status_code == 200
    book = load_workbook(BytesIO(downloaded.content), read_only=True)
    assert set(book.sheetnames) == {"说明", "持仓理财明细", "理财结构", "到期理财统计", "理财收益", "综合收益率"}
    details = list(book["持仓理财明细"].values)
    row = dict(zip(*details))
    assert row["持有本金"] == 100 and row["合作银行"] == "合作行乙"
    assert ("合作银行", "合作行甲", 0, 80, -80) in list(book["理财结构"].values)
    assert ("合作银行", "合作行乙", 100, 0, 100) in list(book["理财结构"].values)
    assert any(row[:3] == ("风险等级", "PR1", 100) for row in book["综合收益率"].values)


def test_attach_matches_the_full_composite_key():
    catalog = CatalogBody(tables=[
        TableDoc(name="shares", keys=["product_code", "sale_code"], fields=[
            _field("product_code"), _field("sale_code"),
        ]),
        TableDoc(name="fees", keys=["product_code", "sale_code"], fields=[
            _field("product_code"), _field("sale_code"), _field("fee", label="费率"),
        ]),
    ], relations=[{
        "id": "share_to_fee", "left_dataset": "table:shares", "right_dataset": "table:fees",
        "left_keys": ["product_code", "sale_code"], "right_keys": ["product_code", "sale_code"],
        "cardinality": "many_to_one", "many_handling": "attach_column", "status": "published", "note": "登记编码加销售代码",
    }])
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE shares (product_code TEXT, sale_code TEXT)"))
        connection.execute(text("CREATE TABLE fees (product_code TEXT, sale_code TEXT, fee TEXT)"))
        connection.execute(text("INSERT INTO shares VALUES ('C1','SALE1'), ('C1','SALE2')"))
        connection.execute(text("INSERT INTO fees VALUES ('C1','SALE1','0.10'), ('C1','SALE2','0.20')"))
    result = run_dataset_query(engine, catalog, {
        "dataset": "table:shares", "fields": ["product_code", "sale_code"],
        "attach": [{"dataset": "table:fees", "fields": ["fee"]}],
    }, {"shares", "fees"}, 1, export=True)
    found = {(row[0], row[1]): row[2] for row in result["rows"]}
    assert found[("C1", "SALE1")] == "0.10"
    assert found[("C1", "SALE2")] == "0.20"


def test_excel_keeps_exact_text_when_float_cannot(tmp_path: Path):
    path = tmp_path / "wide.xlsx"
    write_xlsx(path, ["净值", "高精度"], [[Decimal("1.88000000"), Decimal("1234567890.12345678")]], [("来源", "测试")])
    book = load_workbook(path)
    sheet = book["结果 1"]
    assert sheet["A2"].value == 1.88
    assert sheet["A2"].number_format == "0.00000000"
    assert sheet["B2"].value == "1234567890.12345678"
    assert sheet["B2"].data_type == "s"
    notes = {row[0].value: row[1].value for row in book["说明"].iter_rows(min_row=2)}
    assert "高精度" in notes["数值表示"]
    assert "原值" in notes["数值表示"]


def test_dashboard_schema_is_product_scope():
    from wealth_mcp.server import _tools
    tools = {item["name"]: item for item in _tools()}
    dashboard = tools["run_dashboard"]
    assert dashboard["inputSchema"]["properties"]["dashboard"]["description"] == "product_profile 或 candidate_compare。"
    assert "batch_id" not in dashboard["inputSchema"]["properties"]
    assert "product_codes" in dashboard["inputSchema"]["properties"]
    assert "as_of" in tools["query_dataset"]["inputSchema"]["properties"]
    assert "as_of" in tools["query_latest_nav"]["inputSchema"]["properties"]
