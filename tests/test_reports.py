import json

from wealth_mcp.formulas import max_drawdown, period_return


def test_search_products_then_query_nav_by_share_id(admin):
    client = admin["client"]
    headers = _bearer(client)
    found = _tool(client.post("/mcp", headers=headers, json=_call("search_products", {"sale_codes": ["SALE1", "SALE6"]})))
    assert {item["sale_code"] for item in found["products"]} == {"SALE1", "SALE6"}
    sub_id = next(item["sub_id"] for item in found["products"] if item["sale_code"] == "SALE1")
    nav = _tool(client.post("/mcp", headers=headers, json=_call("query_latest_nav", {"sub_ids": [sub_id]})))
    assert nav["rows"][0][0] == "C12345"
    rejected = _tool(client.post("/mcp", headers=headers, json=_call("query_latest_nav", {"sale_codes": ["SALE1"]})))
    assert rejected["code"] == "need_parameter"


def test_sale_codes_resolve_in_one_batch(admin):
    body = _tool(admin["client"].post("/mcp", headers=_bearer(admin["client"]), json=_call("run_report", {
        "report_id": "latest_nav", "sale_codes": ["SALE1", "SALE6", "NO-SUCH"],
    })))
    assert {row[0] for row in body["rows"]} == {"C12345", "C4"}
    assert any(item.get("sale_code") == "NO-SUCH" for item in body["missing"])


def test_latest_nav_uses_disclosure_date_and_skips_auxiliary_share(admin):
    client = admin["client"]
    response = client.post("/mcp", headers=_bearer(client), json=_call("run_report", {
        "report_id": "latest_nav", "product_codes": ["C12345", "C3", "CDEAD"],
    }))
    body = _tool(response)
    assert {row[4] for row in body["rows"]} == {"2026-11-28"}
    single = _tool(client.post("/mcp", headers=_bearer(client), json=_call("run_report", {
        "report_id": "latest_nav", "product_codes": ["C12345"],
    })))
    assert "2026-11-28" in single["summary"]
    assert "今天" not in single["summary"]
    codes = {row[0] for row in body["rows"]}
    assert codes == {"C12345", "C3"}
    values = {row[5] for row in body["rows"]}
    assert "9.99" not in values
    assert any(item["code"] == "CDEAD" for item in body["missing"])


def test_multiple_main_shares_stay_on_separate_rows(admin):
    body = _tool(admin["client"].post("/mcp", headers=_bearer(admin["client"]), json=_call("run_report", {
        "report_id": "latest_nav", "product_codes": ["C2"], "unique_share": True,
    })))
    assert body["code"] == "multiple_main_shares"


def test_nav_history_is_a_file_and_covers_both_years(admin):
    client = admin["client"]
    body = _tool(client.post("/mcp", headers=_bearer(client), json=_call("run_report", {
        "report_id": "nav_history", "product_codes": ["C12345"], "start": "2025-12-29", "end": "2026-01-05",
    })))
    assert body["delivery"] == "file"
    assert body["row_count"] == 3
    assert len(body["rows"]) == 3
    csv_link = next(item for item in body["export"]["formats"] if item["format"] == "csv")
    downloaded = client.get(csv_link["download_url"].removeprefix("http://testserver"))
    assert downloaded.status_code == 200
    text = downloaded.content.decode("utf-8-sig")
    assert "单位净值" in text
    assert "1.00" in text
    assert "1.05" in text


def test_disclosed_return_distinguishes_empty_and_absent(admin):
    body = _tool(admin["client"].post("/mcp", headers=_bearer(admin["client"]), json=_call("run_report", {
        "report_id": "disclosed_return", "product_codes": ["C12345", "C4", "C5"], "as_of": "2026-11-28",
    })))
    states = {row[0]: row[7] for row in body["rows"]}
    assert states["C12345"] == "已披露"
    assert body["rows"][0][5] == "3.25" or any(row[5] == "3.25" for row in body["rows"])
    assert states["C4"] == "已披露但为空"
    assert states["C5"] == "无披露记录"


def test_nav_return_matches_formula(admin):
    body = _tool(admin["client"].post("/mcp", headers=_bearer(admin["client"]), json=_call("run_report", {
        "report_id": "nav_return", "product_codes": ["C12345"], "start": "2025-12-29", "end": "2026-01-05",
    })))
    expected = period_return("1.00", "1.05", "1.00", "2025-12-29", "2026-01-05", is_initial=1)
    row = body["rows"][0]
    assert row[4] == "2025-12-29"
    assert row[5] == "2026-01-05"
    assert row[6] == format(expected["period_return"], "f")
    assert row[7] == format(expected["annualized_percent"], "f")


def test_drawdown_stays_closed_until_formula_is_published(admin):
    client = admin["client"]
    closed = _tool(client.post("/mcp", headers=_bearer(client), json=_call("run_report", {
        "report_id": "max_drawdown", "product_codes": ["C12345"], "start": "2025-12-29", "end": "2026-01-05",
    })))
    assert closed["code"] == "report_unavailable"
    draft = client.get("/api/v1/catalog").json()["draft"]
    draft["formulas"]["max_drawdown"]["status"] = "published"
    assert client.put("/api/v1/catalog/draft", json=draft).status_code == 200
    assert client.post("/api/v1/catalog/publish").status_code == 200
    opened = _tool(client.post("/mcp", headers=_bearer(client), json=_call("run_report", {
        "report_id": "max_drawdown", "product_codes": ["C12345", "C6"], "start": "2025-12-29", "end": "2026-06-01",
    })))
    by_code = {row[0]: row for row in opened["rows"]}
    expected = max_drawdown([
        {"date": "2025-12-29", "accumulated": "1.00"},
        {"date": "2026-01-02", "accumulated": "1.10"},
        {"date": "2026-01-05", "accumulated": "1.05"},
    ])
    assert by_code["C12345"][4] == format(expected["drawdown"], "f")
    assert by_code["C6"][7] == "无法计算"


def test_catalog_hides_unpurchased_evaluation(admin):
    catalog = _tool(admin["client"].post("/mcp", headers=_bearer(admin["client"]), json=_call("list_catalog", {})))
    assert "product_evaluation" not in {item["id"] for item in catalog["reports"]}
    assert "secret_unlicensed" not in {item["name"] for item in catalog["tables"]}


def test_need_product_scope(admin):
    body = _tool(admin["client"].post("/mcp", headers=_bearer(admin["client"]), json=_call("run_report", {"report_id": "latest_nav"})))
    assert body["code"] == "need_product_scope"


def test_auditor_cannot_issue_tokens(world):
    client = world["client"]
    login = client.post("/api/v1/session", json={"username": "audit", "password": "test-admin-password"})
    assert login.status_code == 200
    denied = client.get("/api/v1/tokens", headers={"x-csrf-token": login.json()["csrf_token"]})
    assert denied.status_code == 403


def test_disabled_token_cannot_call_or_download(admin):
    client = admin["client"]
    created = client.post("/api/v1/tokens", json={"display_name": "资金部", "department": "资金部", "allowed_reports": ["latest_nav"]}).json()
    headers = {"authorization": f"Bearer {created['token']}"}
    allowed = _tool(client.post("/mcp", headers=headers, json=_call("run_report", {"report_id": "latest_nav", "product_codes": ["C12345"]})))
    assert allowed["row_count"] == 1
    blocked = _tool(client.post("/mcp", headers=headers, json=_call("run_report", {
        "report_id": "nav_history", "product_codes": ["C12345"], "start": "2026-01-01", "end": "2026-01-05",
    })))
    assert blocked["code"] == "report_not_purchased"
    client.post(f"/api/v1/tokens/{created['caller']['subject']}/disable")
    denied = client.post("/mcp", headers=headers, json=_call("run_report", {"report_id": "latest_nav", "product_codes": ["C12345"]}))
    assert denied.status_code == 401


def _bearer(client):
    created = client.post("/api/v1/tokens", json={"display_name": "测试", "department": "资金部"}).json()
    return {"authorization": f"Bearer {created['token']}"}


def _call(name, arguments):
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}


def _tool(response):
    assert response.status_code == 200, response.text
    content = response.json()["result"]["content"][0]["text"]
    return json.loads(content)
