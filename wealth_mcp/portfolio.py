"""爱玛正式持仓概况，以及缺少正式快照时的申购登记核对。"""

from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from .business import read_connection
from .clock import today
from .errors import ServiceError
from .sources import configured_databases, qualified_table

TOOL_NAME = "query_aima_portfolio"
TOOL = {
    "name": TOOL_NAME,
    "description": (
        "回答爱玛公司目前持有哪些理财、持仓本金、估值、收益、预计到期和机构集中度。"
        "自动寻找最新正式日终持仓。没有正式快照时，单独返回申购登记台账核对结果。"
        "台账余额不能当成当前持仓或估值。普通问法无需提供场景代码或日期。"
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "as_of": {"type": "string", "description": "查询不晚于该日的正式持仓，默认今天。YYYY-MM-DD。"},
            "scenario_code": {"type": "string", "description": "有多个正式场景时，传入用户确认的场景代码。"},
            "exclude_product_names": {
                "type": "array",
                "items": {"type": "string"},
                "description": "仅在用户确认后，按完整产品名称排除台账记录。不要根据异常金额自行排除。",
            },
        },
    },
}

_POSITION_TABLE = "cdm_fin_aima_position_daily"
_REGISTER_TABLE = "am_invest_apply_register"
_EXPLICIT_TEST = "COALESCE(remark, '') LIKE :test_remark"
_MISSING_METRICS = {
    "product_count": None, "principal_amount": None, "market_value": None,
    "holding_income": None, "nav_date_start": None, "nav_date_end": None,
}


class PortfolioQuery(BaseModel):
    as_of: date = Field(default_factory=today)
    scenario_code: str | None = Field(default=None, max_length=64)
    exclude_product_names: list[str] = Field(default_factory=list, max_length=50)


def query_portfolio(engine: Engine, request: PortfolioQuery, licensed: set[str] | None) -> dict:
    position = _licensed_table(engine, "cdm", _POSITION_TABLE, licensed)
    scope = "valid = 1 AND is_test = 0 AND client_id = 'AIMA' AND stat_date <= :as_of"
    params = {"as_of": request.as_of}
    if request.scenario_code is not None:
        scope += " AND COALESCE(scenario_code, '') = :scenario"
        params["scenario"] = request.scenario_code
    with read_connection(engine) as connection:
        snapshots = _rows(connection, f"""
            SELECT COALESCE(scenario_code, '') AS scenario_code, MAX(stat_date) AS stat_date
            FROM {position} WHERE {scope}
            GROUP BY COALESCE(scenario_code, '') ORDER BY scenario_code
        """, params)
        if len(snapshots) > 1:
            choices = [
                {
                    "id": str(index), "parameter": "scenario_code", "value": row["scenario_code"],
                    "label": f"{row['scenario_code'] or '未命名场景'}（最新持仓日 {row['stat_date']}）",
                }
                for index, row in enumerate(snapshots, start=1)
            ]
            question = "查到多个正式持仓场景，要看哪一个？"
            raise ServiceError("need_confirmation", question, question=question, options=choices)
        if snapshots:
            snapshot = snapshots[0]
            params.update(day=snapshot["stat_date"], selected_scenario=snapshot["scenario_code"])
            scope += " AND stat_date = :day AND COALESCE(scenario_code, '') = :selected_scenario"
            return _formal_portfolio(connection, position, scope, params, snapshot)

        register = _licensed_table(engine, "ods_funds_test", _REGISTER_TABLE, licensed, optional=True)
        ledger = _register_summary(connection, register, request) if register and request.scenario_code is None else None
        return {
            "status": "no_formal_positions",
            "summary": "当前正式日终持仓暂无。申购登记台账仅用于核对余额和到期事项。" if ledger else "未查到符合条件的正式日终持仓。",
            "as_of": request.as_of,
            "position_date": None,
            **_MISSING_METRICS,
            "register_review": ledger,
        }


def _licensed_table(engine, database, table, licensed, *, optional=False):
    if database in configured_databases(engine) and (licensed is None or table in licensed):
        return qualified_table(engine, table, database)
    if optional:
        return None
    raise ServiceError("report_unavailable", "正式日终持仓数据源未配置或未授权。", 403)


def _formal_portfolio(connection, table, scope, params, snapshot):
    metrics = _rows(connection, f"""
        SELECT COUNT(*) AS position_count,
               CASE WHEN COUNT(NULLIF(sale_product_id, '')) = COUNT(*) THEN COUNT(DISTINCT sale_product_id) END AS product_count,
               CASE WHEN COUNT(principal_amount) = COUNT(*) THEN SUM(principal_amount) END AS principal_amount,
               CASE WHEN COUNT(market_value_cny) = COUNT(*) THEN SUM(market_value_cny) END AS market_value,
               CASE WHEN COUNT(holding_income) = COUNT(*) THEN SUM(holding_income) END AS holding_income,
               MIN(applied_nav_date) AS nav_date_start, MAX(applied_nav_date) AS nav_date_end
        FROM {table} WHERE {scope}
    """, params)[0]
    institutions = _rows(connection, f"""
        SELECT NULLIF(TRIM(sale_org), '') AS institution,
               CASE WHEN COUNT(principal_amount) = COUNT(*) THEN SUM(principal_amount) END AS principal_amount
        FROM {table} WHERE {scope}
        GROUP BY NULLIF(TRIM(sale_org), '') ORDER BY principal_amount DESC, institution LIMIT 5
    """, params)
    upcoming = _rows(connection, f"""
        SELECT aima_product_name AS product_name, sale_org AS institution,
               expected_maturity_date, principal_amount
        FROM {table} WHERE {scope} AND expected_maturity_date BETWEEN :as_of AND :horizon
        ORDER BY expected_maturity_date, aima_product_name, id LIMIT 20
    """, {**params, "horizon": params["as_of"] + timedelta(days=30)})
    return {
        "status": "formal_positions",
        "summary": "按最新正式日终快照汇总。口径为销售产品，金额单位为万元人民币。",
        "source": "爱玛正式日终持仓",
        "as_of": params["as_of"],
        "position_date": snapshot["stat_date"],
        "scenario_code": snapshot["scenario_code"],
        "amount_unit": "万元人民币",
        **metrics,
        "top_institutions_by_principal": institutions,
        "upcoming_maturities_preview": upcoming,
        "redemption_window": None,
        "recent_nav_decline": None,
        "register_review": None,
    }


def _register_summary(connection, table, request):
    # 这是登记台账中已核实的明确测试备注。产品同名及金额异常本身不能证明是测试。
    params = {"as_of": request.as_of.isoformat(), "test_remark": "%我真的是测试的数据%"}
    exclusions = list(dict.fromkeys(name.strip() for name in request.exclude_product_names if name.strip()))
    extra = ""
    if exclusions:
        extra = " AND (product_name IS NULL OR product_name NOT IN :excluded_names)"
        params["excluded_names"] = exclusions
    retained = f"NOT ({_EXPLICIT_TEST}){extra}"
    active = f"{retained} AND mark = 1 AND status = 5 AND sy_amount > 0"
    dated = "plan_end_time LIKE '____-__-__'"
    overdue = f"{dated} AND plan_end_time < :as_of"
    future = f"{dated} AND plan_end_time >= :as_of"
    coverage = _rows(connection, f"""
        SELECT COUNT(*) AS ledger_record_count,
               COUNT(CASE WHEN {_EXPLICIT_TEST} THEN 1 END) AS explicit_test_count,
               COUNT(CASE WHEN {retained} THEN 1 END) AS retained_record_count,
               MAX(CASE WHEN {retained} THEN update_time END) AS last_modified_at
        FROM {table}
    """, params)[0]
    modified = coverage["last_modified_at"]
    if isinstance(modified, (int, float)):
        coverage["last_modified_at"] = datetime.fromtimestamp(modified, timezone(timedelta(hours=8))).isoformat()
    currencies = _rows(connection, f"""
        SELECT currency_name AS currency, COUNT(*) AS rows_with_balance,
               COUNT(DISTINCT product_name) AS distinct_product_names,
               COUNT(DISTINCT unit_name) AS entity_count, COUNT(DISTINCT bank_name) AS institution_count,
               CASE WHEN COUNT(amount) = COUNT(*) THEN SUM(amount) END AS subscription_amount,
               SUM(sy_amount) AS remaining_amount,
               SUM(CASE WHEN {overdue} THEN 1 ELSE 0 END) AS overdue_count,
               SUM(CASE WHEN {overdue} THEN sy_amount ELSE 0 END) AS overdue_amount,
               SUM(CASE WHEN {future} THEN 1 ELSE 0 END) AS upcoming_count,
               SUM(CASE WHEN {future} THEN sy_amount ELSE 0 END) AS upcoming_amount
        FROM {table} WHERE {active} GROUP BY currency_name ORDER BY currency_name
    """, params)
    for totals in currencies:
        currency = totals["currency"]
        totals["top_institutions_by_balance"] = _rows(connection, f"""
            SELECT bank_name AS institution, SUM(sy_amount) AS remaining_amount,
                   SUM(sy_amount) * 100.0 / :total AS balance_share_pct
            FROM {table} WHERE {active}
              AND (currency_name = :currency OR currency_name IS NULL AND :currency IS NULL)
            GROUP BY bank_name ORDER BY remaining_amount DESC, institution LIMIT 5
        """, {**params, "currency": currency, "total": totals["remaining_amount"]})
    maturity_rows = f"""
        SELECT id AS record_id, unit_name AS entity, product_name, bank_name AS institution,
               currency_name AS currency, sy_amount AS remaining_amount, plan_end_time AS expected_maturity_date
        FROM {table} WHERE {active}
    """
    pending = _rows(connection, f"{maturity_rows} AND {overdue} ORDER BY plan_end_time, id LIMIT 20", params)
    upcoming = _rows(connection, f"{maturity_rows} AND {future} ORDER BY plan_end_time, id LIMIT 20", params)
    return {
        "source": "投资申购登记台账",
        "summary": "台账汇总采用已复核、正常且有余额的记录。剔除明确测试备注和用户确认的产品。过预计到期日仍有余额的记录待核对到账、续作或台账更新。",
        "date_note": "台账没有日终快照。核对日只用于判断预计到期，余额取当前登记值。",
        "amount_unit": "原币元，按币种分开统计",
        **coverage,
        "excluded_product_names": exclusions,
        "by_currency": currencies,
        "overdue_preview": pending,
        "upcoming_maturities_preview": upcoming,
        "maturity_preview_limit": 20,
    }


def _rows(connection, sql, params):
    statement = text(sql)
    if ":excluded_names" in sql:
        statement = statement.bindparams(bindparam("excluded_names", expanding=True))
    return [dict(row) for row in connection.execute(statement, params).mappings()]
