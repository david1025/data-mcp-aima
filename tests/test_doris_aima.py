import pytest
from sqlalchemy import create_engine, text

from wealth_mcp.aima_tools import TOOL_BY_NAME, compile_aima_query, query_aima_tool, resolve_channel_abbreviation
from wealth_mcp.errors import ServiceError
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
