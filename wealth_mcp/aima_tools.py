"""读取已经落在 cdm 宽表里的爱玛结果。这里不再次年化。"""

from datetime import date

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .aima_columns import COLUMNS, UNITS
from .business import read_connection
from .catalog import quote_ident
from .errors import ServiceError
from .sources import ZHIPING_DATABASE, qualified_table

PAGE_DEFAULT = 50
PAGE_MAX = 200
HIDDEN_COLUMNS = {"id", "update_time", "create_time"}
UNIT_NOTE = "收益率和回撤是百分点，宽表里的持仓收益率已经是单利年化，不要再年化，也不要再除以 100。人民币金额是万元。份额是万份。空值是 null。"

FILTERS = (
    "subject_id", "account_id", "sale_product_id", "sub_id", "currency",
    "bank_name", "risk_level", "channel_code", "handling_status", "channel_sale_code",
)


def _spec(
    name: str, table: str, description: str, *,
    require_client: bool = True, require_scenario: bool = True, require_test: bool = True,
    date_column: str = "stat_date", date_required: bool = True, date_bounded: bool = False,
    require_sale_product: bool = False, total_defaults: dict | None = None,
    always_defaults: dict | None = None, default_fields: tuple[str, ...] = (),
) -> dict:
    return {
        "name": name,
        "table": table,
        "database": "cdm",
        "description": description,
        "require_client": require_client,
        "require_scenario": require_scenario,
        "require_test": require_test,
        "date_column": date_column,
        "date_required": date_required,
        "date_bounded": date_bounded,
        "require_sale_product": require_sale_product,
        "total_defaults": total_defaults or {},
        "always_defaults": always_defaults or {},
        "default_fields": default_fields,
    }


_KEYS = ("client_id", "is_test", "scenario_code", "stat_date", "subject_id", "account_id", "sale_product_id", "sub_id", "currency")
_PRODUCT = ("channel_code", "channel_code_abbreviation", "aima_product_name", "product_code")

TOOLS = (
    _spec(
        "query_aima_position", "cdm_fin_aima_position_daily",
        "读取爱玛日终持仓。金额是万元人民币，份额是万份，holding_twrr_pct 是单利年化百分点。",
        default_fields=_KEYS + _PRODUCT + (
            "principal_amount", "shares", "holding_income", "daily_income", "holding_twrr_pct",
            "holding_return_on_remaining_principal_pct", "holding_max_drawdown_pct", "holding_sharpe_ratio",
        ),
    ),
    _spec(
        "query_aima_product", "cdm_fin_aima_product_daily",
        "读取爱玛销售产品日截面。这张表没有客户列，必须传 sale_product_id。收益率是已算好的百分点。",
        require_client=False, require_sale_product=True,
        default_fields=(
            "is_test", "scenario_code", "stat_date", "sale_product_id", "sub_id", *_PRODUCT,
            "ann_ret_7d", "ann_ret_1m", "net_worth", "is_matched", "aima_period_type", "aima_period_type_label",
            "aima_risk_type", "aima_risk_type_label",
        ),
    ),
    _spec(
        "query_aima_weekly_report", "cdm_fin_aima_weekly_report",
        "读取爱玛周报合计。不传 detail 时只取 bank_name=ALL、risk_level=ALL、subject_id=合计，避免和分档行重复加总。周一为完整周，其他出表日为当前周。收益率是百分点。",
        total_defaults={"bank_name": "ALL", "risk_level": "ALL", "subject_id": "合计"},
        default_fields=_KEYS + (
            "period_start_date", "period_end_date", "is_monday", "bank_name", "risk_level",
            "principal_amount", "valuation_amount", "product_count", "weighted_ann_ret_7d",
            "holding_income", "daily_income", "estimated_weekly_income",
        ),
    ),
    _spec(
        "query_aima_monthly_report", "cdm_fin_aima_monthly_report",
        "读取爱玛月报。stat_date 用自然月月末。不传 detail 时只取合计行。断档的年初至今或滚动十二个月留空，不要补 0。",
        total_defaults={"bank_name": "ALL", "risk_level": "ALL", "subject_id": "合计"},
        always_defaults={"currency": "CNY"},
        default_fields=_KEYS + (
            "bank_name", "risk_level", "principal_amount", "valuation_amount",
            "recent_4w_avg_ann_ret_7d", "ytd_weighted_ann_ret_7d", "rolling_12m_weighted_ann_ret_7d",
        ),
    ),
    _spec(
        "query_aima_transaction", "cdm_fin_aima_transaction",
        "读取爱玛交易、申购赎回和分红批次。份额是万份。请给出 stat_date，或用 start 和 end 限定 transaction_date。",
        date_column="transaction_date", date_required=False, date_bounded=True,
        default_fields=(
            "client_id", "is_test", "scenario_code", "transaction_date", "subject_id", "account_id",
            "sale_product_id", "sub_id", "event_type", "event_type_label", "confirmed_shares",
            "actual_amount", "currency", "application_code", "redemption_code", "is_matched",
        ),
    ),
    _spec(
        "query_aima_redemption", "cdm_fin_aima_redemption_daily",
        "读取预计可赎回批次。lock_end_date 是持有期结束日，next_open_date 是下一开放日，两者不要混用。",
        default_fields=_KEYS + (
            "bank_name", "risk_level", "channel_code", "channel_code_abbreviation", "aima_product_name",
            "transaction_id", "application_code", "purchase_date", "lock_end_date", "next_open_date",
            "remaining_principal", "aima_risk_type", "aima_period_type",
        ),
    ),
    _spec(
        "query_aima_recommendation", "cdm_fin_aima_product_recommendation_daily",
        "读取合作机构在可用货架和评价都具备时生成的推荐。",
        default_fields=(
            "client_id", "is_test", "scenario_code", "stat_date", "channel_code", "currency",
            "sub_id", "product_name", "recommendation_rank", "comp_score", "ret_score", "risk_score",
        ),
    ),
    _spec(
        "query_aima_data_alert", "cdm_fin_aima_data_alert",
        "读取持仓和交易的数据告警。未确认的处理状态是 PENDING。",
        date_required=False,
        default_fields=(
            "alert_id", "client_id", "is_test", "scenario_code", "stat_date", "sale_product_id",
            "source_table", "source_field", "rule_code", "alert_message", "handling_status",
            "handling_status_label", "observed_value",
        ),
    ),
    _spec(
        "query_aima_benchmark", "cdm_fin_aima_product_benchmark_daily",
        "读取爱玛产品业绩比较基准。上下限优先用披露值，缺失的一边才用逐日基准。单位是百分点。",
        default_fields=_KEYS + (
            "benchmark_min", "benchmark_max", "benchmark_min_7d", "benchmark_max_7d",
            "benchmark_min_1m", "benchmark_max_1m",
        ),
    ),
    _spec(
        "query_aima_evaluation", "cdm_fin_aima_product_evaluation_daily",
        "读取爱玛产品评价日截面。分数保持原值。",
        default_fields=_KEYS + ("comp_score", "ret_score", "risk_score", "comp_tier1_label"),
    ),
    _spec(
        "query_aima_mapping", "cdm_fin_aima_product_mapping",
        "读取销售产品与智评份额的匹配结果。多个候选或未确认时不要当成已匹配。",
        date_column="", date_required=False,
        default_fields=(
            "client_id", "is_test", "scenario_code", "sale_product_id", "sub_id", "channel_code",
            "channel_code_abbreviation", "is_matched", "is_matched_label",
        ),
    ),
    _spec(
        "query_aima_pooling", "cdm_fin_aima_pooling_holder",
        "读取客户主体能否纳入统筹。is_non_poolable 为 0 表示可统筹，1 表示不可统筹。",
        require_test=False, date_column="", date_required=False,
        default_fields=("client_id", "scenario_code", "subject_id", "is_non_poolable"),
    ),
)

TOOL_BY_NAME = {spec["name"]: spec for spec in TOOLS}
AIMA_TOOL_NAMES = frozenset(TOOL_BY_NAME)


def tool_schemas() -> list[dict]:
    schemas = [_schema(spec) for spec in TOOLS]
    schemas.append({
        "name": "resolve_channel_abbreviation",
        "description": "用联合智评机构维表把销售机构全称或简称匹配成标准简称。全称优先，同名冲突或未命中时简称为空，不要猜测。",
        "inputSchema": {
            "type": "object",
            "properties": {"channel_code": {"type": "string", "description": "客户填写的销售机构全称或简称。"}},
            "required": ["channel_code"],
        },
    })
    return schemas


def _schema(spec: dict) -> dict:
    properties = {}
    required = []
    if spec["require_client"]:
        properties["client_id"] = {"type": "string", "description": "客户标识。"}
        required.append("client_id")
    if spec["require_test"]:
        properties["is_test"] = {"type": "integer", "description": "0 正式，1 测试。默认 0。"}
    if spec["require_scenario"]:
        properties["scenario_code"] = {"type": "string", "description": "场景代码，与宽表装载时一致。"}
        required.append("scenario_code")
    if spec["date_column"]:
        properties["stat_date"] = {"type": "string", "description": "YYYY-MM-DD。周报是出表日，月报是月末。"}
        if spec["date_required"]:
            required.append("stat_date")
        if spec["date_bounded"]:
            properties["start"] = {"type": "string", "description": "开始日 YYYY-MM-DD。"}
            properties["end"] = {"type": "string", "description": "结束日 YYYY-MM-DD。"}
    if spec["total_defaults"]:
        properties["detail"] = {"type": "boolean", "description": "为 true 时不自动收成合计行。要看某一家银行或某一个主体时使用。"}
    if spec["require_sale_product"]:
        required.append("sale_product_id")
    for name in FILTERS:
        if name in COLUMNS[spec["table"]]:
            properties.setdefault(name, {"type": "string"})
    properties["fields"] = {"type": "array", "items": {"type": "string"}, "description": "要返回的列。不传则用默认列。"}
    properties["page"] = {"type": "integer"}
    properties["page_size"] = {"type": "integer", "description": "默认 50，最多 200。"}
    return {
        "name": spec["name"],
        "description": spec["description"],
        "inputSchema": {"type": "object", "properties": properties, "required": required},
    }


def query_aima_tool(engine: Engine, name: str, arguments: dict, packages: set[str] | None = None) -> dict:
    if packages is not None and "customer" not in packages:
        raise ServiceError("report_not_purchased", "爱玛宽表尚未接入", 403)
    spec = TOOL_BY_NAME.get(name)
    if spec is None:
        raise ServiceError("need_parameter", "没有这个爱玛工具", 422)
    sql, params, columns, units = compile_aima_query(engine, spec, arguments)
    limit = params.pop("_page_size")
    with read_connection(engine) as connection:
        fetched = [dict(row._mapping) for row in connection.execute(text(sql), params)]
    truncated = len(fetched) > limit
    rows = fetched[:limit]
    return {
        "tool": name,
        "database": spec["database"],
        "table": spec["table"],
        "summary": _summary(spec, rows, truncated),
        "unit_note": UNIT_NOTE,
        "units": units,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
    }


def compile_aima_query(engine: Engine, spec: dict, arguments: dict) -> tuple[str, dict, list[str], dict]:
    allowed = COLUMNS[spec["table"]]
    allowed_set = set(allowed)
    columns = _columns(spec, arguments.get("fields"), allowed_set)
    params: dict = {}
    where = []
    if spec["require_client"]:
        params["client_id"] = _text(arguments.get("client_id"), "client_id", 64)
        where.append(f"{_col(engine, 'client_id')} = :client_id")
    if spec["require_scenario"]:
        params["scenario_code"] = _text(arguments.get("scenario_code"), "scenario_code", 64)
        where.append(f"{_col(engine, 'scenario_code')} = :scenario_code")
    if spec["require_test"]:
        params["is_test"] = _flag(0 if arguments.get("is_test") is None else arguments.get("is_test"))
        where.append(f"{_col(engine, 'is_test')} = :is_test")
    if "valid" in allowed_set:
        where.append(f"{_col(engine, 'valid')} = 1")
    filters = _filters(spec, arguments, allowed_set)
    for key, value in filters.items():
        params[key] = value
        where.append(f"{_col(engine, key)} = :{key}")
    _dates(engine, spec, arguments, params, where)
    page = _count(arguments.get("page"), 1, "页码", 10000)
    page_size = _count(arguments.get("page_size"), PAGE_DEFAULT, "每页行数", PAGE_MAX)
    params["_page_size"] = page_size
    selected = ", ".join(_col(engine, name) for name in columns)
    table_sql = qualified_table(engine, spec["table"], spec["database"])
    order_names = [name for name in (spec["date_column"], "sale_product_id", "subject_id", "alert_id") if name and name in allowed_set]
    order_sql = ", ".join(_col(engine, name) for name in order_names) or _col(engine, columns[0])
    sql = (
        f"SELECT {selected} FROM {table_sql} WHERE {' AND '.join(where)} "
        f"ORDER BY {order_sql} LIMIT {page_size + 1} OFFSET {(page - 1) * page_size}"
    )
    units = {name: UNITS.get(spec["table"], {}).get(name) for name in columns}
    units = {name: unit for name, unit in units.items() if unit}
    return sql, params, columns, units


def resolve_channel_abbreviation(engine: Engine, arguments: dict) -> dict:
    channel_code = arguments.get("channel_code")
    if not isinstance(channel_code, str) or not channel_code.strip():
        raise ServiceError("need_parameter", "请提供销售机构名称", 422)
    table_sql = qualified_table(engine, "lh_dc_wealth_org", ZHIPING_DATABASE)
    statement = f"""
        WITH org_candidates AS (
            SELECT DISTINCT id, org_abbreviation,
                   CASE WHEN org_name = TRIM(:channel_code) THEN 1 ELSE 2 END AS priority
            FROM {table_sql}
            WHERE valid = 1
              AND NULLIF(TRIM(:channel_code), '') IS NOT NULL
              AND (org_name = TRIM(:channel_code) OR org_abbreviation = TRIM(:channel_code))
        ),
        preferred AS (
            SELECT id, org_abbreviation
            FROM org_candidates
            WHERE priority = (SELECT MIN(priority) FROM org_candidates)
        )
        SELECT CASE WHEN COUNT(*) = 1 THEN MAX(id) END AS sale_org_id,
               CASE WHEN COUNT(*) = 1 THEN NULLIF(TRIM(MAX(org_abbreviation)), '') END AS channel_code_abbreviation
        FROM preferred
    """
    with read_connection(engine) as connection:
        row = connection.execute(text(statement), {"channel_code": channel_code}).one()
    abbreviation = row.channel_code_abbreviation or None
    if isinstance(abbreviation, str):
        abbreviation = abbreviation.strip() or None
    if abbreviation:
        summary = "匹配到唯一机构简称。"
    elif row.sale_org_id is not None:
        summary = "机构已唯一命中，但标准简称为空。"
    else:
        summary = "没有唯一匹配，机构简称留空，不要猜测。"
    return {
        "channel_code": channel_code,
        "sale_org_id": row.sale_org_id,
        "channel_code_abbreviation": abbreviation,
        "database": ZHIPING_DATABASE,
        "table": "lh_dc_wealth_org",
        "summary": summary,
    }


def _columns(spec: dict, requested, allowed: set[str]) -> list[str]:
    if requested is None:
        names = [name for name in spec["default_fields"] if name in allowed]
    else:
        if not isinstance(requested, list) or not requested:
            raise ServiceError("need_parameter", "fields 需要至少一列", 422)
        names = []
        for name in requested:
            if not isinstance(name, str) or name not in allowed or name in HIDDEN_COLUMNS:
                raise ServiceError("need_parameter", f"不能返回列 {name}", 422)
            if name not in names:
                names.append(name)
    if not names:
        raise ServiceError("report_unavailable", "这张宽表没有可返回的默认列", 409)
    return names


def _filters(spec: dict, arguments: dict, allowed: set[str]) -> dict:
    detail = arguments.get("detail", False)
    if spec["total_defaults"] and type(detail) is not bool:
        raise ServiceError("need_parameter", "detail 只能是 true 或 false", 422)
    found = {}
    defaults = dict(spec["always_defaults"])
    if spec["total_defaults"] and not detail:
        defaults.update(spec["total_defaults"])
    for key, value in defaults.items():
        if key in allowed and arguments.get(key) in (None, ""):
            found[key] = value
    for key in FILTERS:
        if key not in allowed or arguments.get(key) in (None, ""):
            continue
        value = arguments.get(key)
        if not isinstance(value, str):
            raise ServiceError("need_parameter", f"{key} 需要字符串", 422)
        found[key] = value.strip()
    if spec["require_sale_product"] and not found.get("sale_product_id"):
        raise ServiceError("need_parameter", "请提供 sale_product_id", 422)
    return found


def _dates(engine: Engine, spec: dict, arguments: dict, params: dict, where: list[str]) -> None:
    column = spec["date_column"]
    if not column:
        return
    day = _day(arguments.get("stat_date"), "stat_date")
    start = _day(arguments.get("start"), "start")
    end = _day(arguments.get("end"), "end")
    if spec["date_required"] and day is None:
        raise ServiceError("need_parameter", "请提供 stat_date，格式 YYYY-MM-DD", 422)
    if spec["date_bounded"] and day is None and start is None and end is None:
        raise ServiceError("need_parameter", "请提供 stat_date，或提供 start 和 end", 422)
    quoted = _col(engine, column)
    if day is not None:
        params["stat_date"] = day.isoformat()
        where.append(f"{quoted} = :stat_date")
        return
    if start is not None:
        params["start"] = start.isoformat()
        where.append(f"{quoted} >= :start")
    if end is not None:
        params["end"] = end.isoformat()
        where.append(f"{quoted} <= :end")


def _summary(spec: dict, rows: list[dict], truncated: bool) -> str:
    text_value = f"{spec['description'].split('。')[0]}，返回 {len(rows)} 行。"
    if truncated:
        text_value += "还有更多行，请缩小筛选或翻页。"
    if not rows:
        text_value += "没有命中有效记录。"
    return text_value


def _text(value, label: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ServiceError("need_parameter", f"请提供 {label}", 422)
    cleaned = value.strip()
    if len(cleaned) > limit:
        raise ServiceError("need_parameter", f"{label} 过长", 422)
    return cleaned


def _flag(value) -> int:
    if value in (0, 1) and type(value) is int:
        return value
    if value in ("0", "1"):
        return int(value)
    raise ServiceError("need_parameter", "is_test 只能是 0 或 1", 422)


def _count(value, default: int, label: str, upper: int) -> int:
    if value is None:
        return default
    if type(value) is not int or value < 1 or value > upper:
        raise ServiceError("need_parameter", f"{label}无效", 422)
    return value


def _day(value, label: str) -> date | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ServiceError("need_parameter", f"{label} 要用 YYYY-MM-DD", 422)
    try:
        return date.fromisoformat(value[:10])
    except ValueError as exc:
        raise ServiceError("need_parameter", f"{label} 要用 YYYY-MM-DD", 422) from exc


def _col(engine: Engine, name: str) -> str:
    return quote_ident(name, engine.dialect.name)
