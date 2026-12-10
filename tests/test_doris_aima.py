import pytest
from sqlalchemy import create_engine, text

from wealth_mcp.aima_tools import TOOL_BY_NAME, compile_aima_query, query_aima_tool, resolve_channel_abbreviation
from wealth_mcp.errors import ServiceError
from wealth_mcp.portfolio import PortfolioQuery, query_portfolio
from wealth_mcp.settings import SettingsError, _business_source
from wealth_mcp.sources import DEFAULT_DATABASE_NAMES, engine_meta, qualified_table


def _doris_engine():
    engine = create_engine("mysql+pymysql://wealth_ro:secret@doris.internal:9030/ods_lhzp")
    meta = engine_meta(engine)
    meta["business_dialect"] = "doris"
    meta["databases"] = list(DEFAULT_DATABASE_NAMES)
    return engine


def test_doris_qualifies_zhiping_and_wide_tables():
    engine = _doris_engine()
    assert qualified_table(engine, "lh_dc_wealth_org", "基础数据库") == "`ods_lhzp`.`lh_dc_wealth_org`"
    assert qualified_table(engine, "cdm_fin_aima_position_daily", "") == "`cdm`.`cdm_fin_aima_position_daily`"
    assert qualified_table(engine, "am_invest_apply_register", "ods_apd") == "`ods_apd`.`am_invest_apply_register`"
    plain = create_engine("sqlite://")
    assert qualified_table(plain, "lh_dc_wealth_org", "基础数据库") == '"lh_dc_wealth_org"'


def test_doris_settings_default_to_four_databases(monkeypatch):
    monkeypatch.setenv("BUSINESS_DIALECT", "doris")
    monkeypatch.delenv("BUSINESS_DATABASES", raising=False)
    kind, names = _business_source("mysql+pymysql://wealth_ro:secret@doris.internal:9030/ods_lhzp")
    assert kind == "doris"
    assert names == ("cdm", "ods_apd", "ods_funds_test", "ods_lhzp")
    monkeypatch.setenv("BUSINESS_DIALECT", "doris")
    with pytest.raises(SettingsError, match="sqlite"):
        _business_source("sqlite:///business.db")


def test_weekly_sql_uses_cdm_and_total_row():
    sql, params, columns, units = compile_aima_query(_doris_engine(), TOOL_BY_NAME["query_aima_weekly_report"], {
        "client_id": "aima",
        "scenario_code": "0",
        "stat_date": "2026-12-07",
    })
    assert "FROM `cdm`.`cdm_fin_aima_weekly_report`" in sql
    assert params["bank_name"] == "ALL"
    assert params["risk_level"] == "ALL"
    assert params["subject_id"] == "合计"
    assert params["is_test"] == 0
    assert "weighted_ann_ret_7d" in columns
    assert "年化" in units["weighted_ann_ret_7d"]
    assert "万元人民币" in units["principal_amount"]


def test_weekly_detail_skips_total_defaults():
    _sql, params, _columns, _units = compile_aima_query(_doris_engine(), TOOL_BY_NAME["query_aima_weekly_report"], {
        "client_id": "aima",
        "scenario_code": "0",
        "stat_date": "2026-12-07",
        "detail": True,
        "bank_name": "示例银行",
    })
    assert "subject_id" not in params
    assert params["bank_name"] == "示例银行"


def test_position_keeps_simple_annualized_unit_and_refuses_recompute_columns():
    _sql, _params, columns, units = compile_aima_query(_doris_engine(), TOOL_BY_NAME["query_aima_position"], {
        "client_id": "aima",
        "scenario_code": "0",
        "stat_date": "2026-12-07",
    })
    assert "holding_twrr_pct" in columns
    assert "单利年化" in units["holding_twrr_pct"]
    with pytest.raises(ServiceError, match="不能返回"):
        compile_aima_query(_doris_engine(), TOOL_BY_NAME["query_aima_position"], {
            "client_id": "aima", "scenario_code": "0", "stat_date": "2026-12-07", "fields": ["id"],
        })


def test_weekly_rows_come_from_the_table():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE cdm_fin_aima_weekly_report ("
            "client_id TEXT, is_test INT, scenario_code TEXT, stat_date TEXT, subject_id TEXT, "
            "period_start_date TEXT, period_end_date TEXT, is_monday INT, bank_name TEXT, risk_level TEXT, "
            "principal_amount TEXT, valuation_amount TEXT, product_count INT, weighted_ann_ret_7d TEXT, "
            "holding_income TEXT, daily_income TEXT, estimated_weekly_income TEXT, valid INT)"
        ))
        connection.execute(text(
            "INSERT INTO cdm_fin_aima_weekly_report VALUES "
            "('aima',0,'0','2026-12-07','合计','2026-12-01','2026-12-06',1,'ALL','ALL','100','101',2,'2.8','1','0.1','0.4',1),"
            "('aima',0,'0','2026-12-07','主体甲','2026-12-01','2026-12-06',1,'示例银行','PR1','60','60',1,'2','1','0.1','0.2',1)"
        ))
    found = query_aima_tool(engine, "query_aima_weekly_report", {
        "client_id": "aima", "scenario_code": "0", "stat_date": "2026-12-07",
    })
    assert found["row_count"] == 1
    assert found["rows"][0]["subject_id"] == "合计"
    assert found["rows"][0]["weighted_ann_ret_7d"] == "2.8"
    with pytest.raises(ServiceError, match="尚未接入"):
        query_aima_tool(engine, "query_aima_weekly_report", {
            "client_id": "aima", "scenario_code": "0", "stat_date": "2026-12-07",
        }, packages=set())


def test_portfolio_separates_formal_snapshots_and_register_review():
    engine = create_engine("sqlite://")
    engine_meta(engine).update(business_dialect="doris", databases=["cdm", "ods_funds_test"])
    with engine.begin() as connection:
        connection.execute(text("ATTACH DATABASE ':memory:' AS cdm"))
        connection.execute(text("ATTACH DATABASE ':memory:' AS ods_funds_test"))
        connection.execute(text("""
            CREATE TABLE cdm.cdm_fin_aima_position_daily (
                id INT, valid INT, is_test INT, client_id TEXT, stat_date TEXT, scenario_code TEXT,
                sale_product_id TEXT, principal_amount NUMERIC, market_value_cny NUMERIC, holding_income NUMERIC,
                applied_nav_date TEXT, sale_org TEXT, aima_product_name TEXT, expected_maturity_date TEXT)
        """))
        connection.execute(text("""
            INSERT INTO cdm.cdm_fin_aima_position_daily VALUES
            (1, 1, 1, 'AIMA', '2026-12-09', 'test', 'P1', 900, 900, 0, NULL, '银行', '测试产品', NULL)
        """))
        connection.execute(text("""
            CREATE TABLE ods_funds_test.am_invest_apply_register (
                id INT, status INT, mark INT, currency_name TEXT, unit_name TEXT, product_name TEXT,
                bank_name TEXT, amount NUMERIC, sy_amount NUMERIC, plan_end_time TEXT, remark TEXT, update_time INT)
        """))
        connection.execute(text("""
            INSERT INTO ods_funds_test.am_invest_apply_register VALUES
            (1, 5, 1, '人民币', '主体', '同名产品', '银行', 100, 100, '2026-12-01', '我真的是测试的数据', NULL),
            (2, 5, 1, '人民币', '主体', '同名产品', '银行', 200, 200, '2026-12-01', NULL, NULL),
            (3, 5, 1, '美元', '主体', '其他产品', '银行', 300, 300, '2026-12-20', NULL, NULL),
            (4, 1, 1, '人民币', '主体', '未复核产品', '银行', 900, 900, '2026-12-01', NULL, NULL)
        """))

    request = PortfolioQuery(as_of="2026-12-10")
    missing = query_portfolio(engine, request, None)
    assert missing["status"] == "no_formal_positions"
    assert missing["market_value"] is None
    review = missing["register_review"]
    assert review["explicit_test_count"] == 1
    amounts = {row["currency"]: row for row in review["by_currency"]}
    assert amounts["人民币"]["remaining_amount"] == amounts["人民币"]["overdue_amount"] == 200
    assert amounts["美元"]["upcoming_amount"] == 300
    assert [row["record_id"] for row in review["overdue_preview"]] == [2]
    confirmed = PortfolioQuery(as_of="2026-12-10", exclude_product_names=["同名产品"])
    assert [r["currency"] for r in query_portfolio(engine, confirmed, None)["register_review"]["by_currency"]] == ["美元"]

    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO cdm.cdm_fin_aima_position_daily VALUES
            (2, 1, 0, 'AIMA', '2026-12-07', 'formal', 'P1', 200, 201, 1, '2026-12-06', '银行', '正式产品', '2026-12-20'),
            (3, 1, 0, 'AIMA', '2026-12-07', 'formal', 'P1', 150, NULL, NULL, NULL, '银行', '正式产品', NULL)
        """))
    formal = query_portfolio(engine, request, None)
    assert formal["position_date"] == "2026-12-07"
    assert formal["product_count"] == 1
    assert formal["principal_amount"] == 350
    assert formal["market_value"] is None
    assert formal["holding_income"] is None
    assert formal["register_review"] is None


def test_channel_abbreviation_follows_unique_name_then_unique_short_name():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE lh_dc_wealth_org (id INT, org_name TEXT, org_abbreviation TEXT, valid INT)"
        ))
        connection.execute(text(
            "INSERT INTO lh_dc_wealth_org (id, org_name, org_abbreviation, valid) VALUES "
            "(1,'示例银行股份有限公司','示例银行',1),"
            "(2,'示例证券股份有限公司','示例证券',1),"
            "(3,'示例证券资产管理有限公司','示例证券资管',1),"
            "(4,'其他金融机构甲','重复简称',1),"
            "(5,'其他金融机构乙','重复简称',1),"
            "(6,'示例证券资管','另一有效机构',0),"
            "(7,'优先按全称','机构甲',1),"
            "(8,'机构乙全称','优先按全称',1),"
            "(9,'未维护简称资管机构',NULL,1)"
        ))
    expected = {
        "示例银行股份有限公司": "示例银行",
        "示例证券股份有限公司": "示例证券",
        " 示例证券资产管理有限公司 ": "示例证券资管",
        "示例证券资管": "示例证券资管",
        "优先按全称": "机构甲",
        "重复简称": None,
        "未收录机构": None,
        "未维护简称资管机构": None,
    }
    for channel_code, abbreviation in expected.items():
        found = resolve_channel_abbreviation(engine, {"channel_code": channel_code})
        assert found["channel_code_abbreviation"] == abbreviation
    assert resolve_channel_abbreviation(engine, {"channel_code": "优先按全称"})["sale_org_id"] == 7
