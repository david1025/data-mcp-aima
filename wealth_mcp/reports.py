"""命名报表。模型只提交报表编号和参数，SQL 与公式都在服务端。"""

import json
from collections import defaultdict
from datetime import date, timedelta

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.engine import Engine

from .business import fetch_disclosed_return, fetch_nav, resolve_shares
from .catalog import (
    CatalogBody, binding_column, enabled_rules, has_field, rule_enabled, table_named,
)
from .clock import today
from .errors import ServiceError
from .formulas import (
    as_date, decimal_text, financial_decimal, max_drawdown, parse_initial, period_return,
)

PREVIEW_LIMIT = 20
INLINE_ROW_LIMIT = 100
INLINE_BYTE_LIMIT = 32 * 1024
SCOPE_LIMIT = 500
CODE_PATTERN_MAX = 64

REPORT_META = {
    "latest_nav": {
        "name": "最新净值",
        "package": "nav",
        "definition": "已披露的单位净值和累计净值，取覆盖今天的年份分表中的最新披露日。",
        "needs": ("start",),
    },
    "nav_history": {
        "name": "净值历史",
        "package": "nav",
        "definition": "区间内实际披露的单位净值和累计净值，只访问相交的年份分表，不补非披露日。",
    },
    "disclosed_return": {
        "name": "披露收益率",
        "package": "disclosed_return",
        "definition": "库内披露的近一个月单利年化及业绩基准下限，不从净值重算。",
    },
    "nav_return": {
        "name": "区间收益",
        "package": "nav",
        "definition": "用累计净值和期初单位净值计算区间收益率与年化收益率。",
    },
    "max_drawdown": {
        "name": "最大回撤",
        "package": "nav",
        "definition": "按累计净值和实际披露日计算的峰值回撤。",
    },
    "product_evaluation": {
        "name": "产品评价",
        "package": "evaluation",
        "definition": "截至评价日的最新一条有效评价，不根据收益或回撤生成等级。",
    },
}


class ReportRequest(BaseModel):
    report_id: str
    sale_codes: list[str] = Field(default_factory=list)
    product_codes: list[str] = Field(default_factory=list)
    product_ids: list[str] = Field(default_factory=list)
    sub_ids: list[str] = Field(default_factory=list)
    start: date | None = None
    end: date | None = None
    as_of: date | None = None
    unique_share: bool = False

    @field_validator("sale_codes", "product_codes", "product_ids", "sub_ids")
    @classmethod
    def identifiers(cls, values: list[str]) -> list[str]:
        cleaned = []
        for value in values:
            text = value.strip()
            if not text or len(text) > CODE_PATTERN_MAX or any(ord(char) < 32 for char in text):
                raise ValueError("产品范围中有空值或过长的编码")
            cleaned.append(text)
        return cleaned


def _nav_tables(catalog: CatalogBody):
    tables = [table for table in catalog.tables if table.role == "nav" and table.partition is not None]
    for table in tables:
        for column in ("sub_id", "net_worth_date", "is_initial", "net_worth", "accumulated_net"):
            if not has_field(table, column):
                return []
    return tables


def _return_tables(catalog: CatalogBody):
    tables = [table for table in catalog.tables if table.role == "disclosed_return" and table.partition is not None]
    for table in tables:
        for column in ("sub_id", "calculate_date", "month_annualized_simple_return"):
            if not has_field(table, column):
                return []
    return tables


def _covering(tables, day: date):
    return next((table for table in tables if table.partition.start <= day < table.partition.end), None)


def _intersecting(tables, start: date, end: date):
    selected = [table for table in tables if table.partition.start <= end and start < table.partition.end]
    return sorted(selected, key=lambda table: table.partition.start)


def _missing_years(tables, start: date, end: date) -> list[int]:
    covered = set()
    for table in _intersecting(tables, start, end):
        cursor = max(start, table.partition.start)
        stop = min(end, table.partition.end - timedelta(days=1))
        year = cursor.year
        while year <= stop.year:
            covered.add(year)
            year += 1
    missing = []
    for year in range(start.year, end.year + 1):
        if year not in covered:
            missing.append(year)
    return missing


def report_catalog(license_packages: set[str], catalog: CatalogBody) -> list[dict]:
    nav_ready = bool(_nav_tables(catalog)) and "product" in catalog.bindings and "share" in catalog.bindings
    rules_ready = rule_enabled(catalog, "main-share") and rule_enabled(catalog, "valid-row")
    disclosed_ready = bool(_return_tables(catalog))
    drawdown = catalog.formulas.get("max_drawdown")
    items = []
    for report_id, meta in REPORT_META.items():
        if meta["package"] not in license_packages:
            status, reason = "not_purchased", "未购买对应数据包"
        elif report_id in {"latest_nav", "nav_history", "nav_return"} and not (nav_ready and rules_ready):
            status, reason = "missing_fields", "净值分表、主份额口径或绑定不完整"
        elif report_id == "nav_return" and (
            "nav_return" not in catalog.formulas or catalog.formulas["nav_return"].status != "published"
        ):
            status, reason = "unpublished", "区间收益公式尚未发布"
        elif report_id == "disclosed_return" and not (disclosed_ready and rules_ready):
            status, reason = "missing_fields", "披露收益率分表或主份额口径不完整"
        elif report_id == "max_drawdown" and not (nav_ready and rules_ready):
            status, reason = "missing_fields", "净值分表或主份额口径不完整"
        elif report_id == "max_drawdown" and (drawdown is None or drawdown.status != "published"):
            status, reason = "unpublished", "最大回撤公式尚未发布"
        elif report_id == "product_evaluation" and not rules_ready:
            status, reason = "missing_fields", "主份额口径不完整"
        elif report_id == "product_evaluation" and _evaluation_table(catalog) is None:
            status, reason = "missing_fields", "评价表尚未绑定评价机构、评价日、对象和等级"
        else:
            status, reason = "ready", ""
        items.append({
            "id": report_id,
            "name": meta["name"],
            "package": meta["package"],
            "status": status,
            "reason": reason,
            "definition": meta["definition"],
        })
    return items


def _require_ready(items: list[dict], report_id: str, allowed: list[str] | None) -> dict:
    found = next(item for item in items if item["id"] == report_id)
    if allowed:
        permitted = set(allowed)
        if report_id not in permitted:
            raise ServiceError("report_not_purchased", f"当前令牌不能使用报表「{found['name']}」", 403)
    if found["status"] == "not_purchased":
        raise ServiceError("report_not_purchased", found["reason"], 403)
    if found["status"] != "ready":
        raise ServiceError("report_unavailable", found["reason"], 409)
    return found


def _scope_values(request: ReportRequest) -> None:
    total = len(request.sale_codes) + len(request.product_codes) + len(request.product_ids) + len(request.sub_ids)
    if total == 0:
        raise ServiceError("need_product_scope", "请提供销售代码、登记编码、产品 ID 或份额 ID", 422)
    if total > SCOPE_LIMIT:
        raise ServiceError("scope_too_large", "一次最多提交 500 个产品编码", 422)


def _require_range(request: ReportRequest) -> tuple[date, date]:
    if request.start is None or request.end is None:
        raise ServiceError("need_parameter", "请提供开始日期和结束日期", 422, field="start")
    if request.start > request.end:
        raise ServiceError("need_parameter", "开始日期不能晚于结束日期", 422, field="start")
    return request.start, request.end


def _shares_or_stop(engine, catalog, request: ReportRequest, share_limit: int):
    _scope_values(request)
    shares = resolve_shares(
        engine, catalog,
        sale_codes=request.sale_codes,
        product_codes=request.product_codes,
        product_ids=request.product_ids,
        sub_ids=request.sub_ids,
    )
    if len(shares) > share_limit:
        raise ServiceError("scope_too_large", f"解析后的主份额超过 {share_limit}，请分批查询", 422)
    found_sales = {share["sale_code"] for share in shares}
    found_codes = {share["product_code"] for share in shares}
    found_ids = {share["product_id"] for share in shares}
    found_subs = {share["sub_id"] for share in shares}
    missing = [{"sale_code": code, "reason": "没有有效主份额"} for code in request.sale_codes if code not in found_sales]
    missing += [{"code": code, "reason": "没有有效主份额"} for code in request.product_codes if code not in found_codes]
    missing += [{"code": code, "reason": "没有有效主份额"} for code in request.product_ids if code not in found_ids]
    missing += [{"sub_id": code, "reason": "没有有效主份额"} for code in request.sub_ids if code not in found_subs]
    if request.unique_share:
        grouped = defaultdict(list)
        for share in shares:
            grouped[share["product_id"]].append(share)
        many = [group for group in grouped.values() if len(group) > 1]
        if many:
            raise ServiceError(
                "multiple_main_shares",
                "一只产品有多个有效主份额，请指定份额或接受分行结果",
                422,
                shares=[{"product_code": share["product_code"], "sub_id": share["sub_id"], "share_name": share["share_name"]} for group in many for share in group],
            )
    return shares, missing


def _iso(value) -> str:
    parsed = as_date(value)
    return parsed.isoformat() if parsed else str(value)


def _number_text(value) -> str:
    if value is None or value == "":
        return ""
    try:
        return decimal_text(financial_decimal(value))
    except ValueError:
        return str(value)


def _base_row(share: dict) -> list:
    return [share["product_code"], share["product_id"], share["sub_id"], share["share_name"]]


BASE_COLUMNS = ["登记编码", "产品ID", "份额ID", "份额名称"]


def _envelope(*, report, request, revision, caller, columns, rows, missing, summary, actual, delivery, export, rules):
    preview = rows if delivery == "inline" else rows[:PREVIEW_LIMIT]
    payload = {
        "report_id": request.report_id,
        "summary": summary,
        "metric": {"id": request.report_id, "name": report["name"], "definition": report["definition"]},
        "actual_dates": actual,
        "columns": columns,
        "rows": preview,
        "row_count": len(rows),
        "preview_limit": PREVIEW_LIMIT,
        "missing": missing,
        "delivery": delivery,
        "user_instruction": "",
        "export": export,
        "catalog_revision": revision,
        "rules": rules,
        "caller": {"subject": caller["subject"], "display_name": caller["display_name"]},
    }
    if delivery != "file":
        encoded = len(json.dumps(preview, ensure_ascii=False).encode())
        if len(rows) > INLINE_ROW_LIMIT or encoded > INLINE_BYTE_LIMIT:
            payload["rows"] = rows[:PREVIEW_LIMIT]
            payload["delivery"] = "file"
    return payload


def run_report(engine: Engine, catalog: CatalogBody, revision: int, license_packages: set[str], request: ReportRequest, caller: dict, *, share_limit: int, preview: bool) -> tuple[dict, list, list[str]]:
    if request.report_id not in REPORT_META:
        raise ServiceError("report_unavailable", "没有这个报表", 404)
    meta = _require_ready(report_catalog(license_packages, catalog), request.report_id, caller.get("allowed_reports") or None)
    if not rule_enabled(catalog, "main-share"):
        raise ServiceError("report_unavailable", "主份额口径未发布", 409)
    shares, missing = _shares_or_stop(engine, catalog, request, share_limit)
    rules = enabled_rules(catalog)
    columns, rows, summary, actual, notes = _execute(engine, catalog, request, shares, missing, revision, rules)
    delivery = "file" if request.report_id == "nav_history" and not preview else "inline"
    payload = _envelope(
        report=meta, request=request, revision=revision, caller=caller, columns=columns, rows=rows,
        missing=missing, summary=summary, actual=actual, delivery=delivery, export=None, rules=rules,
    )
    if preview:
        payload["delivery"] = "inline"
        payload["rows"] = rows[:PREVIEW_LIMIT]
        payload["user_instruction"] = "这是管理员试跑，只返回预览，不签发下载链接。"
    return payload, rows, notes


def _execute(engine, catalog: CatalogBody, request: ReportRequest, shares, missing, revision, rules):
    if request.report_id == "latest_nav":
        return _latest_nav(engine, catalog, request, shares, missing, revision)
    if request.report_id == "nav_history":
        return _nav_history(engine, catalog, request, shares, missing, revision)
    if request.report_id == "disclosed_return":
        return _disclosed(engine, catalog, request, shares, missing, revision)
    if request.report_id == "nav_return":
        return _nav_return(engine, catalog, request, shares, missing, revision)
    if request.report_id == "max_drawdown":
        return _drawdown(engine, catalog, request, shares, missing, revision)
    if request.report_id == "product_evaluation":
        return _evaluation(engine, catalog, request, shares, missing, revision)
    raise ServiceError("report_unavailable", "这个报表还没有绑定数据", 409)


def _latest_nav(engine, catalog, request, shares, missing, revision):
    tables = _nav_tables(catalog)
    day = request.as_of or request.end or today()
    selected = [table for table in tables if table.partition.start <= day]
    columns = [*BASE_COLUMNS, "净值日期", "单位净值", "累计净值", "是否初始净值", "字典版本"]
    if not selected:
        raise ServiceError("report_unavailable", f"没有不晚于 {day.isoformat()} 的净值年份分表", 409)
    if _covering(tables, day) is None:
        missing.append({"code": str(day.year), "reason": f"{day.year} 年净值分表未接入，结果只含更早的披露"})
    by_share = {share["sub_id"]: share for share in shares}
    raw = fetch_nav(engine, catalog, list(by_share), selected, date(1990, 1, 1), day)
    grouped = defaultdict(list)
    for row in raw:
        grouped[row["sub_id"]].append(row)
    rows = []
    disclosed = []
    for share in shares:
        points = grouped.get(share["sub_id"], [])
        if not points:
            missing.append({"sub_id": share["sub_id"], "reason": "无披露记录"})
            continue
        latest = max(_iso(point["net_worth_date"]) for point in points)
        disclosed.append(latest)
        chosen = [point for point in points if _iso(point["net_worth_date"]) == latest]
        for point in chosen:
            initial = parse_initial(point["is_initial"])
            rows.append([*_base_row(share), latest, _number_text(point["net_worth"]), _number_text(point["accumulated_net"]), "" if initial is None else initial, str(revision)])
    actual_end = max(disclosed) if disclosed else None
    if len(shares) == 1 and rows:
        summary = f"主份额 {rows[0][2]} 的最新单位净值 {rows[0][5]}、累计净值 {rows[0][6]}，实际披露日 {rows[0][4]}。字典版本 {revision}。"
    else:
        summary = f"共 {len(rows)} 个主份额有最新披露净值，{len(missing)} 项缺失。实际披露日以各行为准，不把披露日说成今天。字典版本 {revision}。"
    notes = [("报表", "最新净值"), ("说明", summary), ("口径", "主份额；有效记录")]
    return columns, rows, summary, {"requested_start": None, "requested_end": day.isoformat(), "start": min(disclosed) if disclosed else None, "end": actual_end}, notes


def _nav_history(engine, catalog, request, shares, missing, revision):
    start, end = _require_range(request)
    tables = _nav_tables(catalog)
    selected = _intersecting(tables, start, end)
    years = _missing_years(tables, start, end)
    if years:
        missing.append({"code": ",".join(str(year) for year in years), "reason": "缺少年份分表，范围不完整"})
    raw = fetch_nav(engine, catalog, [share["sub_id"] for share in shares], selected, start, end)
    by_id = {share["sub_id"]: share for share in shares}
    columns = [*BASE_COLUMNS, "净值日期", "单位净值", "累计净值", "是否初始净值", "字典版本"]
    rows = []
    for point in sorted(raw, key=lambda item: (_iso(item["net_worth_date"]), item["sub_id"])):
        share = by_id.get(point["sub_id"])
        if share is None:
            continue
        initial = parse_initial(point["is_initial"])
        rows.append([*_base_row(share), _iso(point["net_worth_date"]), _number_text(point["net_worth"]), _number_text(point["accumulated_net"]), "" if initial is None else initial, str(revision)])
    year_text = "、".join(str(year) for year in years) if years else "无"
    summary = f"净值历史 {start.isoformat()} 至 {end.isoformat()}，共 {len(rows)} 行，缺失 {len([item for item in missing if 'sub_id' in item or item.get('reason') == '没有有效主份额'])} 项。缺少年份：{year_text}。完整序列在下载文件中。字典版本 {revision}。"
    notes = [("报表", "净值历史"), ("请求区间", f"{start.isoformat()} 至 {end.isoformat()}"), ("缺少年份", year_text), ("说明", summary)]
    return columns, rows, summary, {"requested_start": start.isoformat(), "requested_end": end.isoformat(), "start": start.isoformat(), "end": end.isoformat()}, notes


def _disclosed(engine, catalog, request, shares, missing, revision):
    if request.as_of is None:
        raise ServiceError("need_parameter", "请提供计算日", 422, field="as_of")
    tables = _return_tables(catalog)
    table = _covering(tables, request.as_of)
    if table is None:
        raise ServiceError("report_unavailable", "没有覆盖该计算日的收益率年份分表", 409)
    found = fetch_disclosed_return(engine, table, [share["sub_id"] for share in shares], request.as_of)
    columns = [*BASE_COLUMNS, "计算日", "近一个月单利年化", "业绩基准下限", "状态", "字典版本"]
    rows = []
    for share in shares:
        record = found.get(share["sub_id"])
        if record is None:
            state = "无披露记录"
            value = ""
            benchmark = ""
        elif record["return_value"] is None or record["return_value"] == "":
            state = "已披露但为空"
            value = ""
            benchmark = _number_text(record["benchmark_lower"])
        else:
            state = "已披露"
            value = _number_text(record["return_value"])
            benchmark = _number_text(record["benchmark_lower"])
        rows.append([*_base_row(share), request.as_of.isoformat(), value, benchmark, state, str(revision)])
    summary = f"计算日 {request.as_of.isoformat()} 的近一个月单利年化为库内披露值，共 {len(rows)} 个主份额。空值、无记录已在状态列分开。字典版本 {revision}。"
    notes = [("报表", "披露收益率"), ("计算日", request.as_of.isoformat()), ("说明", summary)]
    return columns, rows, summary, {"requested_start": None, "requested_end": request.as_of.isoformat(), "start": None, "end": request.as_of.isoformat()}, notes


def _series(raw) -> dict[str, list[dict]]:
    grouped = defaultdict(list)
    for row in raw:
        grouped[row["sub_id"]].append({
            "date": _iso(row["net_worth_date"]),
            "unit": row["net_worth"],
            "accumulated": row["accumulated_net"],
            "is_initial": row["is_initial"],
        })
    return grouped


def _boundary(points: list[dict], side: str):
    if not points:
        return None
    target = min(points, key=lambda item: item["date"])["date"] if side == "start" else max(points, key=lambda item: item["date"])["date"]
    chosen = [point for point in points if point["date"] == target]
    accumulated = {str(point["accumulated"]) for point in chosen}
    units = {str(point["unit"]) for point in chosen}
    initials = {parse_initial(point["is_initial"]) for point in chosen}
    if len(accumulated) != 1 or len(units) != 1 or len(initials) != 1 or None in initials:
        raise ServiceError("report_unavailable", "边界日期存在无法归并的净值", 409)
    return chosen[0]


def _nav_return(engine, catalog, request, shares, missing, revision):
    start, end = _require_range(request)
    tables = _intersecting(_nav_tables(catalog), start, end)
    years = _missing_years(_nav_tables(catalog), start, end)
    raw = fetch_nav(engine, catalog, [share["sub_id"] for share in shares], tables, start, end)
    grouped = _series(raw)
    columns = [*BASE_COLUMNS, "实际期初", "实际期末", "区间收益率", "年化收益率", "状态", "字典版本"]
    rows = []
    definition = catalog.formulas["nav_return"].definition
    for share in shares:
        points = grouped.get(share["sub_id"], [])
        if not points:
            missing.append({"sub_id": share["sub_id"], "reason": "区间内无披露净值"})
            rows.append([*_base_row(share), "", "", "", "", "缺失", str(revision)])
            continue
        try:
            first = _boundary(points, "start")
            last = _boundary(points, "end")
        except ServiceError:
            rows.append([*_base_row(share), "", "", "", "", "无法计算", str(revision)])
            continue
        result = period_return(first["accumulated"], last["accumulated"], first["unit"], first["date"], last["date"], is_initial=first["is_initial"])
        if result is None:
            rows.append([*_base_row(share), first["date"], last["date"], "", "", "缺失", str(revision)])
            continue
        rows.append([*_base_row(share), result["start"].isoformat(), result["end"].isoformat(), decimal_text(result["period_return"]), decimal_text(result["annualized_percent"]), "已计算", str(revision)])
    year_text = "、".join(str(year) for year in years) if years else "无"
    summary = f"区间收益按已发布公式计算，请求 {start.isoformat()} 至 {end.isoformat()}。实际期初和期末以各行为准。缺少年份：{year_text}。字典版本 {revision}。"
    notes = [("报表", "区间收益"), ("公式", definition), ("缺少年份", year_text), ("说明", summary)]
    return columns, rows, summary, {"requested_start": start.isoformat(), "requested_end": end.isoformat(), "start": start.isoformat(), "end": end.isoformat()}, notes


def _drawdown(engine, catalog, request, shares, missing, revision):
    start, end = _require_range(request)
    tables = _intersecting(_nav_tables(catalog), start, end)
    raw = fetch_nav(engine, catalog, [share["sub_id"] for share in shares], tables, start, end)
    grouped = _series(raw)
    columns = [*BASE_COLUMNS, "最大回撤", "峰值日", "谷值日", "状态", "字典版本"]
    rows = []
    for share in shares:
        points = [{"date": point["date"], "accumulated": point["accumulated"]} for point in grouped.get(share["sub_id"], [])]
        result = max_drawdown(points)
        if result["status"] == "missing":
            missing.append({"sub_id": share["sub_id"], "reason": "累计净值不足以计算回撤"})
            rows.append([*_base_row(share), "", "", "", "缺失", str(revision)])
        elif result["status"] == "conflict":
            rows.append([*_base_row(share), "", "", "", "无法计算", str(revision)])
        else:
            rows.append([*_base_row(share), decimal_text(result["drawdown"]), result["peak_date"].isoformat(), result["trough_date"].isoformat(), "已计算", str(revision)])
    summary = f"最大回撤按累计净值和实际披露日计算，未补齐非披露日。请求 {start.isoformat()} 至 {end.isoformat()}。字典版本 {revision}。"
    notes = [("报表", "最大回撤"), ("公式", catalog.formulas["max_drawdown"].definition), ("说明", summary)]
    return columns, rows, summary, {"requested_start": start.isoformat(), "requested_end": end.isoformat(), "start": start.isoformat(), "end": end.isoformat()}, notes


EVAL_FIELDS = ("subject_id", "evaluated_on", "rating", "agency")


def _evaluation_table(catalog: CatalogBody):
    binding = catalog.bindings.get("evaluation")
    if binding is None:
        return None
    table = table_named(catalog, binding.table)
    if table is None:
        return None
    columns = {}
    for logical in EVAL_FIELDS:
        literal = binding.literals.get(logical)
        if literal:
            columns[logical] = ("literal", literal)
            continue
        physical = binding_column(binding, logical)
        if not has_field(table, physical):
            return None
        columns[logical] = physical
    valid_name = binding_column(binding, "valid")
    if has_field(table, valid_name):
        columns["valid"] = valid_name
    return table, columns


def _evaluation(engine, catalog, request, shares, missing, revision):
    if request.as_of is None:
        raise ServiceError("need_parameter", "请提供评价日", 422, field="as_of")
    located = _evaluation_table(catalog)
    if located is None:
        raise ServiceError("report_unavailable", "评价表尚未绑定", 409)
    table, columns = located
    from .business import fetch_evaluations
    found = fetch_evaluations(engine, table, columns, [share["sub_id"] for share in shares], request.as_of)
    columns_out = [*BASE_COLUMNS, "评价日", "评价机构", "评价等级", "状态", "字典版本"]
    rows = []
    for share in shares:
        chosen = _latest_rating(found.get(share["sub_id"], []))
        if chosen is None:
            missing.append({"sub_id": share["sub_id"], "reason": "无评价"})
            rows.append([*_base_row(share), "", "", "", "无评价", str(revision)])
        elif chosen == "conflict":
            rows.append([*_base_row(share), "", "", "", "无法计算", str(revision)])
        else:
            rows.append([*_base_row(share), chosen["evaluated_on"], chosen["agency"], chosen["rating"], "已评价", str(revision)])
    summary = f"评价日 {request.as_of.isoformat()} 取每个主份额截至该日的最新有效评价。没有记录记为无评价，不根据收益或回撤生成等级。字典版本 {revision}。"
    notes = [("报表", "产品评价"), ("评价日", request.as_of.isoformat()), ("说明", summary)]
    return columns_out, rows, summary, {"requested_start": None, "requested_end": request.as_of.isoformat(), "start": None, "end": request.as_of.isoformat()}, notes


def _latest_rating(points: list[dict]):
    if not points:
        return None
    latest = max(point["evaluated_on"] for point in points)
    chosen = [point for point in points if point["evaluated_on"] == latest]
    ratings = {point["rating"] for point in chosen}
    agencies = {point["agency"] for point in chosen}
    if len(ratings) != 1 or len(agencies) != 1:
        return "conflict"
    return chosen[0]
