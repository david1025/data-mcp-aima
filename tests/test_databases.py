from dataclasses import replace
from datetime import date

import pytest
from sqlalchemy import text

from wealth_mcp.business import business_engine
from wealth_mcp.databases import assert_separate
from wealth_mcp.errors import ServiceError
from wealth_mcp.service import AppState, licensed_packages, licensed_tables
from wealth_mcp.settings import SettingsError


def test_mysql_urls_must_be_two_databases_and_two_accounts():
    platform = "mysql+pymysql://wealth_mcp:secret@db.internal:3306/wealth_mcp"
    business = "mysql+pymysql://wealth_ro:secret@db.internal:3306/wealth"
    assert_separate(platform, business)
    with pytest.raises(SettingsError, match="两个库"):
        assert_separate(platform, "mysql+pymysql://wealth_ro:secret@db.internal:3306/wealth_mcp")
    with pytest.raises(SettingsError, match="不同账号"):
        assert_separate(platform, "mysql+pymysql://wealth_mcp:secret@db.internal:3306/wealth")


def test_sqlite_demo_files_must_differ():
    assert_separate("sqlite:////tmp/platform.db", "sqlite:////tmp/business.db")
    with pytest.raises(SettingsError, match="两个文件"):
        assert_separate("sqlite:////tmp/same.db", "sqlite:////tmp/same.db")


def test_doris_business_engine_blocks_non_select_statements():
    engine = business_engine("sqlite://", dialect_kind="doris")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT 1")) == 1
        with pytest.raises(RuntimeError, match="仅允许 SELECT"):
            connection.execute(text("CREATE TABLE unexpected (id int)"))


def test_customer_deployment_requires_an_active_license(world, tmp_path):
    settings = replace(world["state"].settings, require_license=True)
    with pytest.raises(SettingsError, match="有效的客户许可"):
        AppState(replace(settings, license_file=tmp_path / "missing-license.json"))
    state = AppState(settings)
    assert "nav" in licensed_packages(state)
    assert "lh_dc_wealth_product" in licensed_tables(state)
    state.license = state.license.model_copy(update={"expires_on": date(2026, 12, 1)})
    with pytest.raises(ServiceError, match="许可不可用或已过期"):
        licensed_tables(state)
    with pytest.raises(ServiceError, match="许可不可用或已过期"):
        licensed_packages(state)
