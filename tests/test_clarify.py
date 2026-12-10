from sqlalchemy import create_engine, text

from wealth_mcp.catalog import Binding, CatalogBody, FieldDoc, TableDoc
from wealth_mcp.errors import ServiceError
from wealth_mcp.query import run_dataset_query


def _field(name, **kwargs):
    return FieldDoc(name=name, queryable=True, filterable=True, **kwargs)


def _raise(engine, catalog, payload, licensed):
    try:
        run_dataset_query(engine, catalog, payload, licensed, 1, export=False)
    except ServiceError as exc:
        return exc
    raise AssertionError("应当停下并要求确认")


def test_point_in_time_and_fee_source_stop_until_the_caller_chooses():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_commision_charge (sub_id TEXT, fee_date TEXT, sales_fee TEXT, source_type INTEGER)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_commision_charge VALUES "
            "('S1','2026-01-01','0.10',1), ('S1','2026-06-01','0.20',1), ('S1','2026-06-01','0.25',2)"
        ))
    catalog = CatalogBody(tables=[
        TableDoc(name="lh_dc_wealth_commision_charge", keys=["sub_id"], time_column="fee_date", fields=[
            _field("sub_id"), _field("fee_date"), _field("sales_fee"), _field("source_type"),
        ]),
    ])
    licensed = {"lh_dc_wealth_commision_charge"}
    payload = {"dataset": "table:lh_dc_wealth_commision_charge", "fields": ["sub_id", "sales_fee", "source_type"], "sub_ids": ["S1"]}
    missing_date = _raise(engine, catalog, payload, licensed)
    assert missing_date.code == "need_confirmation"
    assert missing_date.extra["parameter"] == "as_of"
    missing_source = _raise(engine, catalog, {**payload, "as_of": "2026-08-01"}, licensed)
    assert missing_source.extra["parameter"] == "fee_source"
    chosen = run_dataset_query(engine, catalog, {**payload, "as_of": "2026-08-01", "fee_source": "2"}, licensed, 1, export=False)
    assert chosen["rows"] == [["S1", "0.25", 2, "现在实际在收的费率"]]
    assert "原来的代码还留着" in chosen["summary"]


def test_multiple_main_shares_are_listed_instead_of_merged():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE lh_dc_wealth_product (product_id TEXT, product_code TEXT, valid INTEGER)"))
        connection.execute(text("CREATE TABLE lh_dc_wealth_sub_product (sub_id TEXT, product_id TEXT, sale_code TEXT, main_flag INTEGER, sub_product_name TEXT, valid INTEGER)"))
        connection.execute(text("INSERT INTO lh_dc_wealth_product VALUES ('P1','C1',1), ('P2','C2',1)"))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_sub_product VALUES "
            "('S1','P1','SALE1',1,'唯一主份额',1), ('S2','P2','SALE2',1,'甲',1), ('S3','P2','SALE3',1,'乙',1)"
        ))
    catalog = CatalogBody(
        tables=[
            TableDoc(name="lh_dc_wealth_product", role="product", keys=["product_id"], fields=[
                _field("product_id"), _field("product_code"), _field("valid"),
            ]),
            TableDoc(name="lh_dc_wealth_sub_product", role="share", keys=["sub_id"], fields=[
                _field("sub_id"), _field("product_id"), _field("sale_code"), _field("main_flag"),
                _field("sub_product_name"), _field("valid"),
            ]),
        ],
        bindings={"product": Binding(table="lh_dc_wealth_product"), "share": Binding(table="lh_dc_wealth_sub_product")},
    )
    licensed = {"lh_dc_wealth_product", "lh_dc_wealth_sub_product"}
    one = run_dataset_query(engine, catalog, {
        "dataset": "table:lh_dc_wealth_sub_product",
        "fields": ["sub_id"],
        "product_ids": ["P1"],
    }, licensed, 1, export=False)
    assert one["rows"] == [["S1"]]
    many = _raise(engine, catalog, {
        "dataset": "table:lh_dc_wealth_sub_product",
        "fields": ["sub_id", "sale_code"],
        "product_ids": ["P2"],
    }, licensed)
    assert many.extra["parameter"] == "sub_ids"
    assert {item["value"][0] for item in many.extra["options"] if item["parameter"] == "sub_ids"} == {"S2", "S3"}
    listed = run_dataset_query(engine, catalog, {
        "dataset": "table:lh_dc_wealth_sub_product",
        "fields": ["sub_id"],
        "product_ids": ["P2"],
        "share_choice": "all",
    }, licensed, 1, export=False)
    assert listed["rows"] == [["S2"], ["S3"]]
    assert "分开列出" in listed["summary"]


def test_test_products_stay_out_until_requested_and_dictionary_codes_keep_the_original():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE lh_dc_wealth_product (product_id TEXT, product_code TEXT, raising_currency INTEGER, is_test INTEGER)"))
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_constant_dict (dict_type TEXT, dict_value TEXT, dict_label TEXT, valid INTEGER)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_product VALUES ('P1','C1',1,0), ('P2','C2',2,1), ('P3','C3',1,NULL)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_constant_dict VALUES ('currency','1','人民币',1), ('currency','2','美元',1), ('currency','9','停用币',0)"
        ))
    catalog = CatalogBody(tables=[
        TableDoc(name="lh_dc_wealth_product", role="product", keys=["product_id"], fields=[
            _field("product_id"), _field("product_code"),
            _field("raising_currency", label="募集币种"), _field("is_test"),
        ]),
        TableDoc(name="lh_dc_wealth_constant_dict", fields=[
            _field("dict_type"), _field("dict_value"), _field("dict_label"), _field("valid"),
        ]),
    ])
    licensed = {"lh_dc_wealth_product", "lh_dc_wealth_constant_dict"}
    payload = {"dataset": "table:lh_dc_wealth_product", "fields": ["product_code", "raising_currency"]}
    visible = run_dataset_query(engine, catalog, payload, licensed, 1, export=False)
    assert visible["rows"] == [["C1", 1, "人民币"], ["C3", 1, "人民币"]]
    assert visible["columns"][2] == "募集币种中文"
    everything = run_dataset_query(engine, catalog, {**payload, "include_test": True}, licensed, 1, export=False)
    assert [row[0] for row in everything["rows"]] == ["C1", "C2", "C3"]
    assert everything["rows"][1][2] == "美元"
