import json
from datetime import date, timedelta
from urllib.parse import urlparse

from sqlalchemy import create_engine, select, text

from wealth_mcp.catalog import Binding, CatalogBody, FieldDoc, RuleDoc, TableDoc
from wealth_mcp.clock import utcnow
from wealth_mcp.db import platform_session
from wealth_mcp.models import ExportJob
from wealth_mcp.reports import ReportRequest, _evaluation, report_catalog


def test_evaluation_keeps_the_latest_valid_rating_and_reports_conflicts():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE wealth_rating (subject_id TEXT, evaluated_on TEXT, agency TEXT, rating TEXT, valid INTEGER)"
        ))
        connection.execute(text(
            "INSERT INTO wealth_rating VALUES "
            "('S1','2026-01-01','机构A','A',1),"
            "('S1','2026-06-01','机构B','B',1),"
            "('S1','2026-07-01','机构C','C',0),"
            "('S2','2026-06-01','机构B','B',1),"
            "('S2','2026-06-01','机构D','D',1)"
        ))
    catalog = CatalogBody(
        tables=[TableDoc(name="wealth_rating", role="evaluation", fields=[
            FieldDoc(name=name) for name in ("subject_id", "evaluated_on", "agency", "rating", "valid")
        ])],
        bindings={"evaluation": Binding(table="wealth_rating")},
        rules=[
            RuleDoc(id="main-share", name="主份额", kind="fixed", summary="main_flag = 1"),
            RuleDoc(id="valid-row", name="有效记录", kind="fixed", summary="valid = 1"),
        ],
    )
    request = ReportRequest(report_id="product_evaluation", sub_ids=["S1", "S2"], as_of=date(2026, 12, 2))
    shares = [
        {"product_code": "C1", "product_id": "P1", "sub_id": "S1", "share_name": "主份额"},
        {"product_code": "C2", "product_id": "P2", "sub_id": "S2", "share_name": "主份额"},
    ]
    _columns, rows, summary, _actual, _notes = _evaluation(engine, catalog, request, shares, [], 4)
    by_code = {row[0]: row for row in rows}
    assert by_code["C1"][4:8] == ["2026-06-01", "机构B", "B", "已评价"]
    assert by_code["C2"][7] == "无法计算"
    assert "无评价" in summary
    ready = report_catalog({"evaluation"}, catalog)
    assert next(item for item in ready if item["id"] == "product_evaluation")["status"] == "ready"


def test_prompt_returns_the_skill_without_formulas(admin):
    client = admin["client"]
    headers = _bearer(client)
    listed = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 2, "method": "prompts/list"})
    assert listed.json()["result"]["prompts"][0]["name"] == "wealth-report"
    got = client.post("/mcp", headers=headers, json={
        "jsonrpc": "2.0", "id": 3, "method": "prompts/get", "params": {"name": "wealth-report"},
    })
    text = got.json()["result"]["messages"][0]["content"]["text"]
    assert "list_catalog" in text
    assert "product_profile" in text
    assert "need_confirmation" in text
    assert "子产品" in text
    assert "现在实际在收的" in text
    assert "batch_id" not in text
    assert "区间收益率" not in text


def test_exports_older_than_retention_are_removed(admin):
    client = admin["client"]
    body = _tool(client.post("/mcp", headers=_bearer(client), json=_call("run_report", {
        "report_id": "nav_history", "product_codes": ["C12345"], "start": "2025-12-29", "end": "2026-01-05",
    })))
    csv_link = next(item for item in body["export"]["formats"] if item["format"] == "csv")
    with platform_session(admin["state"].sessions) as session:
        for job in session.scalars(select(ExportJob)):
            job.created_at = utcnow() - timedelta(days=30)
    assert client.get("/api/v1/overview").status_code == 200
    parsed = urlparse(csv_link["download_url"])
    assert client.get(f"{parsed.path}?{parsed.query}").status_code == 404


def _bearer(client):
    created = client.post("/api/v1/tokens", json={"display_name": "测试", "department": "资金部"}).json()
    return {"authorization": f"Bearer {created['token']}"}


def _call(name, arguments):
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}


def _tool(response):
    assert response.status_code == 200, response.text
    return json.loads(response.json()["result"]["content"][0]["text"])
