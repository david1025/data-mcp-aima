from datetime import date

from sqlalchemy import create_engine, text

from wealth_mcp.analysis import run_dashboard, summarize_dataset
from wealth_mcp.catalog import Binding, CatalogBody, FieldDoc, RuleDoc, TableDoc
from wealth_mcp.errors import ServiceError
from wealth_mcp.query import run_dataset_query


def _field(name, **kwargs):
    return FieldDoc(name=name, queryable=True, filterable=True, **kwargs)


def _catalog():
    return CatalogBody(
        tables=[
            TableDoc(name="lh_dc_wealth_product", role="product", keys=["product_id"], fields=[
                _field("product_id"), _field("product_code"), _field("actual_end_date"), _field("org_id"),
            ]),
            TableDoc(name="lh_dc_wealth_sub_product", role="share", keys=["sub_id"], fields=[
                _field("sub_id"), _field("product_id"), _field("sale_code"), _field("main_flag"), _field("valid"),
            ]),
            TableDoc(name="lh_dc_wealth_product_series", keys=["product_id"], fields=[
                _field("product_id"), _field("series_id"),
            ]),
            TableDoc(name="lh_dc_wealth_commision_charge", keys=["sub_id"], time_column="fee_date", fields=[
                _field("sub_id"), _field("fee_date"), _field("sales_fee"), _field("source_type"),
            ]),
            TableDoc(name="lh_dc_wealth_asset_details", keys=["product_id"], time_column="asset_date", fields=[
                _field("product_id"), _field("asset_date"), _field("asset_name"), _field("asset_value"),
            ]),
            TableDoc(name="nav_history_2026", role="nav", keys=["sub_id"], time_column="net_worth_date", partition=None, fields=[
                _field("sub_id"), _field("net_worth_date"), _field("net_worth"), _field("accumulated_net"),
                _field("is_initial"), _field("revenue_per_10k_share"), _field("yield_7d"),
            ]),
            TableDoc(name="customer_holding", keys=["holding_id"], time_column="as_of", entity="holding_batch", fields=[
                _field("holding_id"), _field("batch_id"), _field("product_code"), _field("sale_code"), _field("principal"),
                _field("subscribe_date"), _field("subscribe_nav"), _field("shares"), _field("as_of"),
            ]),
        ],
        bindings={
            "product": Binding(table="lh_dc_wealth_product"),
            "share": Binding(table="lh_dc_wealth_sub_product"),
        },
        rules=[
            RuleDoc(id="main-share", name="主份额", kind="fixed", summary="main_flag = 1"),
            RuleDoc(id="valid-row", name="有效记录", kind="fixed", summary="valid = 1"),
        ],
    )


def _engine():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_product (product_id TEXT, product_code TEXT, actual_end_date TEXT, org_id TEXT, valid INTEGER)"
        ))
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_sub_product (sub_id TEXT, product_id TEXT, sale_code TEXT, main_flag INTEGER, valid INTEGER)"
        ))
        connection.execute(text("CREATE TABLE lh_dc_wealth_product_series (product_id TEXT, series_id TEXT)"))
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_commision_charge (sub_id TEXT, fee_date TEXT, sales_fee TEXT, source_type INTEGER)"
        ))
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_asset_details (product_id TEXT, asset_date TEXT, asset_name TEXT, asset_value TEXT)"
        ))
        connection.execute(text(
            "CREATE TABLE nav_history_2026 (sub_id TEXT, net_worth_date TEXT, net_worth TEXT, accumulated_net TEXT, is_initial INTEGER, revenue_per_10k_share TEXT, yield_7d TEXT)"
        ))
        connection.execute(text(
            "CREATE TABLE customer_holding (holding_id TEXT, batch_id TEXT, product_code TEXT, sale_code TEXT, principal TEXT, subscribe_date TEXT, subscribe_nav TEXT, shares TEXT, as_of TEXT)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_product VALUES ('P1','C1','2026-12-20','ORG','1'), ('P2','C2','2027-06-01','ORG','1')"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_sub_product VALUES ('S1','P1','SALE1',1,1)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_product_series VALUES ('P1','SERIES-A'), ('P1','SERIES-B')"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_commision_charge VALUES "
            "('S1','2026-01-01','0.10',1), ('S1','2026-06-01','0.20',1), ('S1','2026-06-01','0.25',2), ('S1','2026-12-01','0.90',1)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_asset_details VALUES "
            "('P1','2026-03-31','旧资产','5'), ('P1','2026-06-30','甲','10'), ('P1','2026-06-30','乙','20'), ('P1','2026-09-30','新资产','99')"
        ))
        connection.execute(text(
            "INSERT INTO nav_history_2026 VALUES "
            "('S1','2025-12-02','1.00','1.00',1,'1.2','1.5'),"
            "('S1','2026-11-02','1.02','1.10',0,'1.3','1.6'),"
            "('S1','2026-12-02','1.03','1.12',0,'1.4','1.7')"
        ))
        connection.execute(text(
            "INSERT INTO customer_holding VALUES "
            "('H1','B1','C1','SALE1','60','2026-01-02','1.00','10','2026-12-02'),"
            "('H2','B2','C2','','40','2026-01-02','1.00','10','2026-12-02')"
        ))
    return engine


def test_series_fee_and_assets_follow_published_relations():
    engine = _engine()
    catalog = _catalog()
    licensed = {table.name for table in catalog.tables}
    series = run_dataset_query(engine, catalog, {
        "dataset": "table:lh_dc_wealth_product",
        "fields": ["product_code"],
        "filters": [{"field": "product_code", "op": "eq", "value": "C1"}],
        "attach": [{"dataset": "table:lh_dc_wealth_product_series", "fields": ["series_id"]}],
    }, licensed, 1, export=False)
    assert series["row_count"] == 1
    assert series["rows"] == [["C1"]]
    assert series["related_sheets"][0]["row_count"] == 2

    fee_payload = {
        "dataset": "table:lh_dc_wealth_sub_product",
        "fields": ["sub_id"],
        "sub_ids": ["S1"],
        "as_of": "2026-08-01",
        "attach": [{"dataset": "table:lh_dc_wealth_commision_charge", "fields": ["sales_fee", "source_type"]}],
    }
    try:
        run_dataset_query(engine, catalog, fee_payload, licensed, 1, export=False)
    except ServiceError as exc:
        assert exc.code == "need_confirmation"
        assert exc.extra["parameter"] == "fee_source"
    else:
        raise AssertionError("未区分费率来源时应当停下")
    fee = run_dataset_query(engine, catalog, {**fee_payload, "fee_source": "2"}, licensed, 1, export=False)
    assert fee["row_count"] == 1
    assert "0.25" in str(fee["rows"])
    assert "0.90" not in str(fee)
    assert "0.20" not in str(fee)
    assert "现在实际在收的" in fee["summary"]

    assets = run_dataset_query(engine, catalog, {
        "dataset": "table:lh_dc_wealth_product",
        "fields": ["product_code"],
        "product_codes": ["C1"],
        "as_of": "2026-08-01",
        "attach": [{"dataset": "table:lh_dc_wealth_asset_details", "fields": ["asset_name", "asset_value"]}],
    }, licensed, 1, export=False)
    assert assets["row_count"] == 1
    assert assets["rows"] == [["C1"]]
    assert assets["related_sheets"][0]["row_count"] == 2
    assert "新资产" not in str(assets["related_sheets"])
    assert "旧资产" not in str(assets["related_sheets"])


def test_summarize_rejects_cross_period_and_fee_sums_and_keeps_detail():
    engine = _engine()
    catalog = _catalog()
    licensed = {table.name for table in catalog.tables}
    try:
        summarize_dataset(engine, catalog, {
            "dataset": "table:lh_dc_wealth_asset_details",
            "measures": [{"field": "asset_value", "op": "sum"}],
            "product_ids": ["P1"],
        }, licensed, 1)
    except Exception as exc:
        assert exc.code == "report_unavailable"
        assert "跨期" in exc.message
    else:
        raise AssertionError("跨期合计应当被拒绝")
    one_day = summarize_dataset(engine, catalog, {
        "dataset": "table:lh_dc_wealth_asset_details",
        "measures": [{"field": "asset_value", "op": "sum"}],
        "filters": [{"field": "asset_date", "op": "eq", "value": "2026-06-30"}],
        "product_ids": ["P1"],
    }, licensed, 1)
    assert one_day["groups"][0]["asset_value_sum"] == "30"
    assert one_day["detail_query"]["filters"][0]["value"] == "2026-06-30"
    try:
        summarize_dataset(engine, catalog, {
            "dataset": "table:lh_dc_wealth_commision_charge",
            "measures": [{"field": "sales_fee", "op": "sum"}],
            "sub_ids": ["S1"],
        }, licensed, 1)
    except Exception as exc:
        assert "费用合计" in exc.message
    else:
        raise AssertionError("费率合计应当被拒绝")


def test_weekly_and_customer_dashboards_keep_their_boundaries():
    engine = _engine()
    catalog = _catalog()
    licensed = {table.name for table in catalog.tables}
    weekly = run_dashboard(engine, catalog, {
        "dashboard": "aima_weekly", "batch_id": "B1", "as_of": "2026-12-02",
    }, licensed, 1, {"product", "share", "nav", "customer"})
    assert weekly["row_count"] == 1
    weekly_row = dict(zip(weekly["columns"], weekly["rows"][0]))
    assert weekly_row["持仓明细"] == "H1"
    assert weekly_row["持仓批次"] == "B1"
    assert weekly_row["持有本金"] == "60"
    assert weekly_row["期末净值"] == "1.03"
    assert "近7日年化" in weekly["columns"]
    try:
        run_dashboard(engine, catalog, {"dashboard": "concentration", "as_of": "2026-12-02"}, licensed, 1, {"product"})
    except Exception as exc:
        assert exc.code == "report_not_purchased"
    else:
        raise AssertionError("未购买客户数据时不能计算集中度")
    concentration = run_dashboard(engine, catalog, {
        "dashboard": "concentration", "as_of": "2026-12-02",
    }, licensed, 1, {"product", "customer"})
    assert concentration["total_principal"] == "100"
    assert concentration["rows"][0]["share_percent"] == "60"
    term = run_dashboard(engine, catalog, {
        "dashboard": "term_structure", "as_of": "2026-12-02",
    }, licensed, 1, {"product", "customer"})
    assert {row["bucket"]: row["principal"] for row in term["rows"]}["30天内"] == "60"
