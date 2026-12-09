from io import BytesIO

from openpyxl import Workbook

from wealth_mcp.catalog import CatalogBody, prepare_dictionary, merge_inspection


def test_preview_does_not_write_and_confirm_replaces_description(admin):
    client = admin["client"]
    before = _description(client, "lh_dc_wealth_product", "product_code")
    payload = "表名,字段名,字段说明,字段展示名\nlh_dc_wealth_product,product_code,登记编码的业务说明,登记编码\n".encode()
    preview = client.post("/api/v1/catalog/import/preview", files={"file": ("dictionary.csv", payload, "text/csv")})
    assert preview.status_code == 200, preview.text
    assert preview.json()["changes"][0]["after"] == "登记编码的业务说明"
    assert _description(client, "lh_dc_wealth_product", "product_code") == before
    applied = client.post("/api/v1/catalog/import", files={"file": ("dictionary.csv", payload, "text/csv")})
    assert applied.status_code == 200, applied.text
    assert _description(client, "lh_dc_wealth_product", "product_code") == "登记编码的业务说明"


def test_unlicensed_table_stays_in_the_dictionary_and_out_of_queries(admin):
    from wealth_mcp import db
    payload = "表名,字段名,字段说明\nsecret_unlicensed,id,不能进入查询\n".encode()
    response = admin["client"].post("/api/v1/catalog/import", files={"file": ("dictionary.csv", payload, "text/csv")})
    assert response.status_code == 200, response.text
    assert response.json()["outside_license"] == ["secret_unlicensed"]
    published = admin["client"].post("/api/v1/catalog/publish")
    assert published.status_code == 200, published.text
    with db.platform_session(admin["state"].sessions) as session:
        head = db.catalog_head(session)
        published_names = [item["name"] for item in head.published_body["tables"]]
        draft_names = [item["name"] for item in head.draft_body["tables"]]
    assert "secret_unlicensed" in draft_names
    assert "secret_unlicensed" not in published_names
    assert "lh_dc_wealth_product" in published_names


def test_xlsx_sets_entity_key(admin):
    book = Workbook()
    sheet = book.active
    sheet.append(["表名", "字段名", "字段说明", "关联键"])
    sheet.append(["lh_dc_wealth_product", "product_id", "产品主键", "product_id"])
    payload = BytesIO()
    book.save(payload)
    response = admin["client"].post(
        "/api/v1/catalog/import",
        files={"file": ("dictionary.xlsx", payload.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == 200, response.text
    field = _field(admin["client"], "lh_dc_wealth_product", "product_id")
    assert field["description"] == "产品主键"
    assert field["entity_key"] == "product_id"


def test_outbound_workbook_reads_summary_sheet_and_keeps_year_ranges():
    book = Workbook()
    catalog = book.active
    catalog.title = "目录"
    catalog.append(["表名", "这不是字段表"])
    sheet = book.create_sheet("汇总表")
    sheet.append(["序号", "数据库名", "表名", "中文表名", "业务主键", "备注", "字段序号", "字段名", "字段类型", "中文注释", "主键设置", "字段备注"])
    sheet.append([1, "基础数据库", "lh_dc_wealth_sub_product", "子产品表", "product_id，sub_id", "份额说明", 1, "sub_id", "varchar(32)", "份额ID", "PRI", ""])
    sheet.append([2, "指标计算数据库", "lh_dc_wealth_product_net_worth_history_2019~2027", "净值历史", "sub_id,net_worth_date", "按年存放", 1, "accumulated_net", "decimal(20,8)", "", "", "累计净值"])
    payload = BytesIO()
    book.save(payload)
    diff, updated = prepare_dictionary(CatalogBody(), payload.getvalue(), "外发字典.xlsx", {"lh_dc_wealth_sub_product"})
    share = next(table for table in updated.tables if table.name == "lh_dc_wealth_sub_product")
    assert share.database_name == "基础数据库"
    assert share.business_name == "子产品表"
    assert share.description == "份额说明"
    assert share.keys == ["product_id", "sub_id"]
    assert share.fields[0].key_flag == "PRI"
    assert share.fields[0].description == "份额ID"
    history = next(table for table in updated.tables if table.name.endswith("2019~2027"))
    assert history.fields[0].remark == "累计净值"
    assert history.fields[0].description == ""
    assert history.fields[0].queryable is False
    assert history.name in diff["outside_license"]
    merged = merge_inspection(updated, [{
        "name": "lh_dc_wealth_sub_product",
        "fields": [{"name": "sub_id", "data_type": "varchar(32)", "comment": ""}],
    }], [])
    assert any(table.name.endswith("2019~2027") for table in merged.tables)
    kept = next(table for table in merged.tables if table.name == "lh_dc_wealth_sub_product")
    assert kept.fields[0].queryable is True
    assert kept.fields[0].description == "份额ID"
    assert kept.keys == ["product_id", "sub_id"]


def test_import_registers_a_licensed_table_before_sync_and_sync_keeps_the_text():
    payload = "表名,字段名,字段说明,业务数据集\nwealth_rating,rating,评价等级,产品评价\n".encode()
    diff, updated = prepare_dictionary(CatalogBody(), payload, "dictionary.csv", {"wealth_rating"})
    assert diff["added_tables"] == ["wealth_rating"]
    assert updated.tables[0].business_name == "产品评价"
    assert updated.tables[0].fields[0].queryable is False
    merged = merge_inspection(updated, [{
        "name": "wealth_rating",
        "fields": [{"name": "rating", "data_type": "varchar", "comment": ""}],
    }], [])
    field = merged.tables[0].fields[0]
    assert field.description == "评价等级"
    assert field.queryable is True


def _description(client, table_name, column):
    return _field(client, table_name, column)["description"]


def _field(client, table_name, column):
    draft = client.get("/api/v1/catalog").json()["draft"]
    table = next(item for item in draft["tables"] if item["name"] == table_name)
    return next(field for field in table["fields"] if field["name"] == column)
