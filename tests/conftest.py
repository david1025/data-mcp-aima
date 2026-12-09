import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from wealth_mcp.db import make_engine
from wealth_mcp.fixture import load_sample
from wealth_mcp.license import generate_keypair, sign_document
from wealth_mcp.models import AdminAccount
from wealth_mcp.security import hash_password
from wealth_mcp.server import create_app
from wealth_mcp.service import publish_draft, sync_draft
from wealth_mcp.settings import Settings
from wealth_mcp import db

PASSWORD = "test-admin-password"


@pytest.fixture
def clock(monkeypatch):
    day = date(2026, 12, 2)
    monkeypatch.setattr("wealth_mcp.clock.today", lambda: day)
    monkeypatch.setattr("wealth_mcp.reports.today", lambda: day)
    monkeypatch.setattr("wealth_mcp.service.today", lambda: day)
    return day


@pytest.fixture
def world(tmp_path, clock):
    data = tmp_path / "var"
    data.mkdir()
    private, public = generate_keypair()
    public_path = data / "public.pem"
    public_path.write_bytes(public)
    license_path = data / "license.json"
    document = sign_document({
        "customer": "测试上市公司",
        "issued_at": "2026-01-01",
        "expires_on": "2027-12-31",
        "tables": [
            "lh_dc_wealth_product",
            "lh_dc_wealth_sub_product",
            "product_net_worth_history_2025",
            "product_net_worth_history_2026",
            "annualized_simple_return_2026",
        ],
        "packages": ["product", "share", "nav", "disclosed_return"],
    }, private)
    license_path.write_text(json.dumps(document), encoding="utf-8")
    settings = Settings(
        platform_url=f"sqlite:///{data / 'platform.db'}",
        business_url=f"sqlite:///{data / 'business.db'}",
        license_file=license_path,
        license_public_key=public_path,
        download_secret=b"0123456789abcdef0123456789abcdef",
        export_dir=data / "exports",
        download_ttl_seconds=1800,
        public_base_url="http://testserver",
        data_dir=data,
    )
    settings.export_dir.mkdir()
    load_sample(make_engine(settings.business_url))
    app = create_app(settings)
    state = app.state.wealth
    with db.platform_session(state.sessions) as session:
        session.add(AdminAccount(
            username="admin", display_name="管理员", role="administrator", enabled=True,
            password_hash=hash_password(PASSWORD), must_change_password=False, failed_logins=0, revision=1,
        ))
        session.add(AdminAccount(
            username="audit", display_name="审计员", role="auditor", enabled=True,
            password_hash=hash_password(PASSWORD), must_change_password=False, failed_logins=0, revision=1,
        ))
        sync_draft(state, session)
        publish_draft(state, session)
    client = TestClient(app)
    login = client.post("/api/v1/session", json={"username": "admin", "password": PASSWORD})
    assert login.status_code == 200, login.text
    return {"client": client, "csrf": login.json()["csrf_token"], "state": state, "app": app}


@pytest.fixture
def admin(world):
    world["client"].headers["x-csrf-token"] = world["csrf"]
    return world
