import pytest

from wealth_mcp.databases import assert_separate, grants_are_readonly
from wealth_mcp.settings import SettingsError


def test_mysql_urls_must_be_two_databases_and_two_accounts():
    platform = "mysql+pymysql://wealth_mcp:secret@db.internal:3306/wealth_mcp"
    business = "mysql+pymysql://wealth_ro:secret@db.internal:3306/wealth"
    assert_separate(platform, business)
    with pytest.raises(SettingsError, match="两个库"):
        assert_separate(platform, "mysql+pymysql://wealth_ro:secret@db.internal:3306/wealth_mcp")
    with pytest.raises(SettingsError, match="只读账号"):
        assert_separate(platform, "mysql+pymysql://wealth_mcp:secret@db.internal:3306/wealth")


def test_sqlite_demo_files_must_differ():
    assert_separate("sqlite:////tmp/platform.db", "sqlite:////tmp/business.db")
    with pytest.raises(SettingsError, match="两个文件"):
        assert_separate("sqlite:////tmp/same.db", "sqlite:////tmp/same.db")


def test_business_grants_allow_select_only():
    assert grants_are_readonly([
        "GRANT USAGE ON *.* TO `wealth_ro`@`%`",
        "GRANT SELECT ON `wealth`.* TO `wealth_ro`@`%`",
    ])
    assert grants_are_readonly([
        "GRANT PROCESS, REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO `shichang`@`%`",
        "GRANT SELECT, LOCK TABLES, SHOW VIEW ON `lh_dc_wealth_investment`.* TO `shichang`@`%`",
    ])
    assert not grants_are_readonly(["GRANT SELECT, INSERT ON `wealth`.* TO `wealth_ro`@`%`"])
    assert not grants_are_readonly(["GRANT ALL PRIVILEGES ON `wealth`.* TO `wealth_ro`@`%`"])
    assert grants_are_readonly([
        "GRANT 'read_only' TO 'wealth_ro'@'%'",
        "GRANT SELECT_PRIV ON ods_lhzp.* TO 'wealth_ro'@'%'",
        "GRANT SELECT_PRIV ON cdm.* TO 'wealth_ro'@'%'",
    ])
    assert not grants_are_readonly(["GRANT SELECT_PRIV, LOAD_PRIV ON cdm.* TO 'wealth_ro'@'%'"])
    assert not grants_are_readonly([])
