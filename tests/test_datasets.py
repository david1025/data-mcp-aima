import json
from io import BytesIO

from openpyxl import Workbook

from wealth_mcp.catalog import CatalogBody, FieldDoc, TableDoc, prepare_dictionary, table_storage
from wealth_mcp.datasets import aima_weekly, search_catalog


def test_year_templates_inherit_and_storage_kinds_stay_separate():
    assert table_storage("fee_rate_latest") == "latest"
    assert table_storage("fee_rate_history") == "history"
    assert table_storage("fee_rate_supplement") == "supplement"
    book = Workbook()
    sheet = book.active
    sheet.title = "汇总表"
    sheet.append(["数据库名", "表名", "中文表名", "业务主键", "备注", "字段名", "字段类型", "中文注释", "主键设置", "字段备注"])
    sheet.append(["基础数据库", "fee_rate_2019~2027", "产品费率", "sub_id", "按年", "sale_service_rate", "decimal(8,4)", "销售服务费率", "", "按渠道生效"])
    sheet.append(["基础数据库", "fixed_fee_2019-2027", "固定费率模板", "sub_id", "", "fixed_rate", "decimal(8,4)", "固定费率", "", ""])
    payload = BytesIO()
    book.save(payload)
    _diff, updated = prepare_dictionary(CatalogBody(), payload.getvalue(), "字典.xlsx", set())
    updated.tables.append(TableDoc(
        name="fee_rate_2024",
        fields=[FieldDoc(name="sale_service_rate", queryable=True, filterable=True, description="")],
    ))
    updated.tables.append(TableDoc(
        name="fixed_fee_2020",
        fields=[FieldDoc(name="fixed_rate", queryable=True, filterable=True, description="")],
    ))
    from wealth_mcp.catalog import inherit_templates
    inherit_templates(updated)
    tilde = next(table for table in updated.tables if table.name == "fee_rate_2019~2027")
    hyphen = next(table for table in updated.tables if table.name == "fixed_fee_2019-2027")
    assert tilde.storage_kind == "year_template"
    assert hyphen.storage_kind == "year_template"
    physical = next(table for table in updated.tables if table.name == "fee_rate_2024")
    assert physical.template_name == "fee_rate_2019~2027"
    assert physical.fields[0].description == "销售服务费率"
    assert physical.fields[0].remark == "按渠道生效"
    assert physical.storage_kind == "year_partition"
    other = next(table for table in updated.tables if table.name == "fixed_fee_2020")
    assert other.template_name == "fixed_fee_2019-2027"
    assert other.fields[0].description == "固定费率"


def test_search_returns_fee_candidates_without_the_whole_dictionary():
    fields = [
        FieldDoc(name="fixed_rate", description="固定管理费率", queryable=True, filterable=True),
        FieldDoc(name="float_fee", description="浮动管理费", queryable=True, filterable=True),
        FieldDoc(name="sale_service_rate", description="销售服务费率", queryable=True, filterable=True),
    ]
    noise = [FieldDoc(name=f"column_{index}", description=f"无关字段{index}", queryable=True, filterable=True) for index in range(30)]
    catalog = CatalogBody(tables=[
        TableDoc(name="fee_table", database_name="基础数据库", business_name="产品费率", role="other", fields=fields),
        TableDoc(name="noise_table", database_name="基础数据库", business_name="其他", role="other", fields=noise),
    ])
    found = search_catalog(catalog, "产品费用", {"fee_table", "noise_table"})
    names = {item["field"] for item in found["matches"]}
    assert {"fixed_rate", "float_fee", "sale_service_rate"} <= names
    assert found["match_count"] < 33
    assert "column_0" not in names
    assert "固定管理费率" in found["difference"] and "销售服务费率" in found["difference"]
    hidden = search_catalog(catalog, "销售服务费率", {"noise_table"})
    assert hidden["matches"] == []


def test_coverage_separates_queryable_fields_from_verified_analysis(admin):
    covered = admin["client"].get("/api/v1/catalog/coverage")
    assert covered.status_code == 200, covered.text
    body = covered.json()
    assert body["dictionary_fields"] > body["verified_fields"] > 0
    assert body["queryable_fields"] <= body["matched_fields"] <= body["purchased_fields"]
    assert body["field_coverage"]["numerator"] == body["queryable_fields"]
    assert body["field_coverage"]["denominator"] == body["purchased_fields"]
    statuses = {(item["table"], item["field"]): item["status"] for item in body["fields"]}
    assert statuses[("lh_dc_wealth_product", "valid")] == "可查明细"
    assert statuses[("product_net_worth_history_2026", "net_worth")] == "已验证分析"
    weekly = aima_weekly()
    assert weekly["themes"] == ["产品基本信息", "净值", "标准窗口收益", "开放及到期条款"]
    assert "valid" not in {item["field"] for item in weekly["fields"]}


def test_generic_tools_add_a_column_export_and_keep_related_rows_separate(admin):
    client = admin["client"]
    headers = _bearer(client)
    listed = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 7, "method": "tools/list"})
    names = {item["name"] for item in listed.json()["result"]["tools"]}
    assert {"search_catalog", "describe_dataset", "resolve_products", "query_dataset", "export_result"} <= names
    assert "query_latest_nav" in names
    assert "summarize_dataset" in names
    assert "run_dashboard" in names

    described = _tool(client.post("/mcp", headers=headers, json=_call("describe_dataset", {"dataset": "series:product_net_worth_history"})))
    assert described["time_column"] == "net_worth_date"
    assert "summarize" in described["operations"]
    assert "select" in described["operations"]

    queried = _tool(client.post("/mcp", headers=headers, json=_call("query_dataset", {
        "dataset": "series:product_net_worth_history",
        "fields": ["sub_id", "net_worth_date", "net_worth", "valid"],
        "sub_ids": ["S1"],
        "start": "2026-01-01",
        "end": "2026-01-31",
    })))
    assert queried["row_count"] == 2
    assert "有效标志" in queried["columns"]
    assert ["S1", "2026-01-02", "1.02", 1] in queried["rows"]
    assert "没有做合计" in queried["summary"]

    exported = _tool(client.post("/mcp", headers=headers, json=_call("export_result", {
        "dataset": "series:product_net_worth_history",
        "fields": ["sub_id", "net_worth_date", "net_worth", "valid"],
        "sub_ids": ["S1"],
        "start": "2026-01-01",
        "end": "2026-01-31",
    })))
    csv_link = next(item for item in exported["export"]["formats"] if item["format"] == "csv")
    from urllib.parse import urlparse
    parsed = urlparse(csv_link["download_url"])
    downloaded = client.get(f"{parsed.path}?{parsed.query}")
    assert downloaded.status_code == 200
    assert "有效标志" in downloaded.text
    assert "1.02" in downloaded.text

    attached = _tool(client.post("/mcp", headers=headers, json=_call("query_dataset", {
        "dataset": "table:lh_dc_wealth_sub_product",
        "fields": ["sub_id", "product_id"],
        "filters": [{"field": "sale_code", "op": "eq", "value": "SALE1"}],
        "attach": [{"dataset": "table:lh_dc_wealth_product", "fields": ["product_code"]}],
    })))
    assert attached["row_count"] == 1
    assert attached["rows"][0][-1] == "C12345"
    assert attached["related_sheets"] == []

    share_query = {
        "dataset": "table:lh_dc_wealth_product",
        "fields": ["product_code"],
        "filters": [{"field": "product_code", "op": "eq", "value": "C2"}],
        "attach": [{"dataset": "table:lh_dc_wealth_sub_product", "fields": ["sub_id", "sub_product_name"]}],
    }
    stopped = _tool(client.post("/mcp", headers=headers, json=_call("query_dataset", share_query)))
    assert stopped["code"] == "need_confirmation"
    assert stopped["parameter"] == "share_choice"
    spread = _tool(client.post("/mcp", headers=headers, json=_call("query_dataset", {**share_query, "share_choice": "all"})))
    assert spread["row_count"] == 1
    assert spread["rows"] == [["C2"]]
    assert spread["related_sheets"][0]["row_count"] == 2

    rejected = _tool(client.post("/mcp", headers=headers, json=_call("query_dataset", {
        "dataset": "table:lh_dc_wealth_product",
        "fields": ["product_code"],
        "aggregate": ["sum"],
    })))
    assert rejected["code"] == "report_unavailable"

    resolved = _tool(client.post("/mcp", headers=headers, json=_call("resolve_products", {"product_codes": ["C2", "C12345"]})))
    ambiguous = [item for item in resolved["matches"] if item["input"] == "C2"]
    unique = [item for item in resolved["matches"] if item["input"] == "C12345"]
    assert len(ambiguous) == 2 and all(item["ambiguous"] for item in ambiguous)
    assert unique[0]["ambiguous"] is False
    assert unique[0]["input"] == "C12345"
    assert unique[0]["matched_as"] == "business_share"

    narrowed = client.post("/api/v1/tokens", json={"display_name": "只要净值", "allowed_reports": ["latest_nav"]}).json()
    narrow_headers = {"authorization": f"Bearer {narrowed['token']}"}
    visible = client.post("/mcp", headers=narrow_headers, json={"jsonrpc": "2.0", "id": 8, "method": "tools/list"}).json()
    visible_names = {item["name"] for item in visible["result"]["tools"]}
    assert "query_latest_nav" in visible_names
    assert "query_dataset" not in visible_names
    assert "run_dashboard" not in visible_names
    denied = _tool(client.post("/mcp", headers=narrow_headers, json=_call("query_dataset", {
        "dataset": "table:lh_dc_wealth_product", "fields": ["product_code"],
    })))
    assert denied["code"] == "report_not_purchased"
    denied_dashboard = _tool(client.post("/mcp", headers=narrow_headers, json=_call("run_dashboard", {
        "dashboard": "candidate_compare", "product_codes": ["C12345", "C2"], "as_of": "2026-12-02",
    })))
    assert denied_dashboard["code"] == "report_not_purchased"
    denied_summary = _tool(client.post("/mcp", headers=narrow_headers, json=_call("summarize_dataset", {
        "dataset": "table:lh_dc_wealth_product", "measures": [{"field": "product_code", "op": "count"}],
    })))
    assert denied_summary["code"] == "report_not_purchased"


def test_mcp_resolve_validates_input_and_preserves_original_code(admin):
    client = admin["client"]
    headers = _bearer(client)
    failed = client.post("/mcp", headers=headers, json=_call("resolve_products", {"sale_codes": "SALE1"}))
    assert _tool(failed)["code"] == "need_parameter"
    assert failed.json()["result"]["isError"] is True

    fixed = client.post("/mcp", headers=headers, json=_call("resolve_products", {"sale_codes": [" SALE1 "]}))
    assert fixed.json()["result"]["isError"] is False
    match, = _tool(fixed)["matches"]
    assert match["input"] == " SALE1 "
    assert match["sub_id"] == "S1"


def _bearer(client):
    created = client.post("/api/v1/tokens", json={"display_name": "测试", "department": "资金部"}).json()
    return {"authorization": f"Bearer {created['token']}"}


def _call(name, arguments):
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}


def _tool(response):
    assert response.status_code == 200, response.text
    return json.loads(response.json()["result"]["content"][0]["text"])
