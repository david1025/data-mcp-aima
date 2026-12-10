"""第二期汇总和第三期看板。

汇总统计算已登记的聚合方式，并且能回到同一套筛选下的明细。
客户本金、流水、限额和预算只在客户数据包内使用。
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.engine import Engine

from .business import resolve_shares
from .catalog import CatalogBody
from .clarify import confirm_subproducts
from .datasets import build_datasets, dataset_named, visible_datasets
from .errors import ServiceError
from .formulas import as_date
from .query import EXPORT_LIMIT, run_dataset_query

NON_ADDITIVE = ("fee", "rate", "proportion", "yield", "balance", "scale")
CUSTOMER_DASHBOARDS = {"aima_weekly", "term_structure", "concentration", "maturity_redeemable"}
TEMPLATE_WINDOWS = ((7, "近7日年化"), (30, "近30日年化"), (90, "近90日年化"), (365, "近365日年化"))


def summarize_dataset(engine: Engine, catalog: CatalogBody, payload: dict, licensed: set[str], revision: int, packages: set[str] | None = None) -> dict:
    dataset_id = str(payload.get("dataset") or "")
    measures = payload.get("measures") or []
    group_by = list(payload.get("group_by") or [])
    if not dataset_id or not measures:
        raise ServiceError("need_parameter", "汇总需要数据集和聚合字段", 422)
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    dataset = dataset_named(datasets, dataset_id)
    if dataset is None:
        raise ServiceError("report_not_purchased", "这张数据集不在已授权目录中", 403)
    measure_fields = []
    for item in measures:
        name = item.get("field") if isinstance(item, dict) else ""
        op = item.get("op") if isinstance(item, dict) else ""
        field = next((candidate for candidate in dataset["fields"] if candidate["name"] == name), None)
        if field is None or op not in {"sum", "avg", "min", "max", "count"}:
            raise ServiceError("need_parameter", "聚合字段或方式无效", 422)
        if op not in field["aggregations"]:
            raise ServiceError("report_unavailable", _refuse_text(field["name"], op), 409)
        measure_fields.append((field, op))
    for name in group_by:
        if name not in _groupable_names(dataset):
            raise ServiceError("need_parameter", f"{name} 不能作为分组字段", 422)
    time_column = dataset.get("time_column")
    detail_fields = list(dict.fromkeys([*group_by, *[field["name"] for field, _op in measure_fields], *([time_column] if time_column else [])]))
    detail_payload = {
        "dataset": dataset_id,
        "fields": detail_fields,
        "filters": payload.get("filters") or [],
        "start": payload.get("start"),
        "end": payload.get("end"),
        "as_of": payload.get("as_of"),
        "product_codes": payload.get("product_codes") or [],
        "product_ids": payload.get("product_ids") or [],
        "sub_ids": payload.get("sub_ids") or [],
        "sale_codes": payload.get("sale_codes") or [],
        "fee_source": payload.get("fee_source") or "",
        "date_scope": payload.get("date_scope") or "",
        "share_choice": payload.get("share_choice") or "",
        "include_test": bool(payload.get("include_test") or False),
        "page_size": 200,
    }
    detail = run_dataset_query(engine, catalog, detail_payload, licensed, revision, export=True, packages=packages)
    if detail.get("truncated"):
        raise ServiceError(
            "scope_too_large",
            f"明细超过 {EXPORT_LIMIT} 行。汇总必须覆盖全部记录，请缩小筛选后再汇总，或改用导出查看完整明细。",
            422,
        )
    records = _records(detail)
    if time_column and time_column not in group_by:
        dates = {str(row.get(time_column))[:10] for row in records if row.get(time_column) not in (None, "")}
        if len(dates) > 1:
            raise ServiceError("report_unavailable", "跨期记录不能合成一个数。请按日期分组，或先指定一个日期。", 409)
    grouped: dict[tuple, list[dict]] = {}
    for row in records:
        grouped.setdefault(tuple(row.get(name) for name in group_by), []).append(row)
    rows = []
    for key, members in grouped.items():
        item = {name: value for name, value in zip(group_by, key)}
        for field, op in measure_fields:
            item[f"{field['name']}_{op}"] = _aggregate(members, field["name"], op)
        rows.append(item)
    return {
        "dataset": dataset["id"],
        "summary": f"{dataset['name']}汇总 {len(rows)} 组，明细 {detail['row_count']} 行。汇总能用同一筛选回到明细。",
        "groups": rows,
        "row_count": len(rows),
        "detail_row_count": detail["row_count"],
        "truncated": detail["truncated"],
        "detail_query": {key: detail_payload[key] for key in ("dataset", "fields", "filters", "start", "end", "as_of", "product_codes", "product_ids", "sub_ids", "sale_codes", "fee_source", "date_scope", "share_choice", "include_test")},
        "catalog_revision": revision,
    }


def run_dashboard(engine: Engine, catalog: CatalogBody, payload: dict, licensed: set[str], revision: int, packages: set[str] | None = None) -> dict:
    dashboard = str(payload.get("dashboard") or "")
    packages = packages or set()
    if dashboard in CUSTOMER_DASHBOARDS and "customer" not in packages:
        raise ServiceError("report_not_purchased", "客户持仓、流水、限额和预算尚未接入，不能计算这项看板", 403)
    if dashboard == "aima_weekly":
        return _weekly(engine, catalog, payload, licensed, revision, packages)
    if dashboard == "product_profile":
        return _profile(engine, catalog, payload, licensed, revision, packages)
    if dashboard == "candidate_compare":
        return _compare(engine, catalog, payload, licensed, revision, packages)
    if dashboard == "term_structure":
        return _term_structure(engine, catalog, payload, licensed, revision, packages)
    if dashboard == "concentration":
        return _concentration(engine, catalog, payload, licensed, revision, packages)
    if dashboard == "maturity_redeemable":
        return _maturity(engine, catalog, payload, licensed, revision, packages)
    raise ServiceError("need_parameter", "没有这个看板", 422)


def _weekly(engine, catalog, payload, licensed, revision, packages) -> dict:
    as_of = _require_day(payload.get("as_of"), "报告日")
    previous_value = payload.get("previous_as_of")
    previous = _require_day(previous_value, "上一期报告日") if previous_value else None
    if previous is not None and previous >= as_of:
        raise ServiceError("need_parameter", "上一期报告日必须早于本期报告日", 422)
    batch_id = str(payload.get("batch_id") or "")
    if not batch_id:
        raise ServiceError("need_parameter", "爱玛周报需要持仓批次", 422)
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    holding = _by_logical(datasets, "customer_holding")
    if holding is None or not _field_exists(holding, "batch_id"):
        raise ServiceError("report_unavailable", "客户持仓批次还没有同步", 409)
    if not _field_exists(holding, "holding_id"):
        raise ServiceError("report_unavailable", "持仓表缺少 holding_id，不能按销售代码把多笔持仓并成一笔", 409)
    history = _holding_rows(engine, catalog, holding, batch_id, as_of, licensed, revision, packages)
    current_by_id = _holdings_on(history, as_of)
    previous_by_id = _holdings_on(history, previous)
    latest_holdings = {}
    for row in history:
        line_id = _line_id(row)
        if line_id not in latest_holdings or as_date(row["as_of"]) > as_date(latest_holdings[line_id]["as_of"]):
            latest_holdings[line_id] = row
    balances = _share_balances(history)
    flows, flow_rows, cumulative_now, cumulative_prev, share_deltas = _arrival_amounts(
        engine, catalog, datasets, batch_id, previous, as_of, set(latest_holdings), licensed, revision, packages,
    )
    line_ids = list(dict.fromkeys([*current_by_id, *previous_by_id, *flows]))
    if not line_ids:
        raise ServiceError("need_product_scope", "这个持仓批次在两期台账和到账流水里都没有记录", 422)
    sources = {line_id: current_by_id.get(line_id) or previous_by_id.get(line_id) or latest_holdings.get(line_id)
               or flow_rows[line_id] for line_id in line_ids}
    product_codes = list(dict.fromkeys(row["product_code"] for row in sources.values() if row.get("product_code")))
    sale_codes = list(dict.fromkeys(row["sale_code"] for row in sources.values() if not row.get("product_code") and row.get("sale_code")))
    shares = resolve_shares(engine, catalog, sale_codes=sale_codes, product_codes=product_codes) if sale_codes or product_codes else []
    candidates = defaultdict(dict)
    for share in shares:
        code, sale = share["product_code"], share["sale_code"]
        for key in {(code, sale), (code, None), (None, sale)}:
            candidates[key][share["sub_id"]] = share
    matches = {}
    missing = []
    for line_id, source in sources.items():
        key = (source.get("product_code") or None, source.get("sale_code") or None)
        options = candidates.get(key, {}) if any(key) else {}
        if len(options) == 1:
            matches[line_id] = next(iter(options.values()))
        else:
            missing.append({"holding_id": line_id, "product_code": key[0], "sale_code": key[1],
                            "reason": "匹配到多个份额" if options else "未匹配到份额"})
    nav = next((item for item in datasets if item["role"] == "nav"), None)
    product = next((item for item in datasets if item["role"] == "product"), None)
    sub_ids = list(dict.fromkeys(share["sub_id"] for share in matches.values()))
    nav_by_share = defaultdict(list)
    if nav is not None and sub_ids:
        fields = [name for name in ("sub_id", "net_worth_date", "net_worth", "revenue_per_10k_share", "yield_7d") if _field_exists(nav, name)]
        nav_rows = _records(run_dataset_query(engine, catalog, {
            "dataset": nav["id"], "fields": fields, "sub_ids": sub_ids, "end": as_of.isoformat(), "page_size": 200,
        }, licensed, revision, export=True, packages=packages))
        for row in nav_rows:
            nav_by_share[row["sub_id"]].append(row)
    share_dataset = next((item for item in datasets if item["role"] == "share"), None)
    extra_names = [name for name in (payload.get("extra_fields") or []) if name not in {"product_id", "product_code", "actual_end_date", "holding_id"}]
    product_extras = [name for name in extra_names if product is not None and _field_exists(product, name)]
    share_extras = [name for name in extra_names if share_dataset is not None and _field_exists(share_dataset, name) and name not in product_extras]
    products = {}
    if product is not None:
        fields = [name for name in ("product_id", "product_code", "actual_end_date", *product_extras) if _field_exists(product, name)]
        product_ids = list(dict.fromkeys(share["product_id"] for share in matches.values()))
        if product_ids and fields:
            for row in _records(run_dataset_query(engine, catalog, {
                "dataset": product["id"], "fields": fields, "product_ids": product_ids, "page_size": 200,
            }, licensed, revision, export=True, packages=packages)):
                products[row.get("product_id")] = row
    share_extra_rows = {}
    if share_dataset is not None and share_extras and sub_ids:
        for row in _records(run_dataset_query(engine, catalog, {
            "dataset": share_dataset["id"], "fields": ["sub_id", *share_extras], "sub_ids": sub_ids, "page_size": 200,
        }, licensed, revision, export=True, packages=packages)):
            share_extra_rows[row.get("sub_id")] = row
    columns = [
        "持仓明细", "持仓批次", "销售代码", "登记编码", "持有本金", "认购日", "认购日净值", "持有份额",
        "期末净值", "期末净值日", "持有收益", "现金管理收益", "披露七日年化",
        *[label for _days, label in TEMPLATE_WINDOWS],
        "到期日", "周度本金差额", "到期到账",
        *[f"加列:{name}" for name in [*product_extras, *share_extras]],
        "合作银行", "理财种类", "风险等级",
    ]
    rows = []
    matured = []
    income_rows = []
    structure: dict[tuple[str, str], list[Decimal]] = {}
    yield_groups = {"风险等级": {}, "理财期限": {}, "计算逻辑": {}}
    held_now = Decimal(0)
    held_prev = Decimal(0)
    held_change = Decimal(0)
    unpriced_now = 0
    unpriced_prev = 0
    missing_income = []
    for line_id in line_ids:
        source = sources[line_id]
        share = matches.get(line_id, {})
        points = nav_by_share.get(share.get("sub_id"), [])
        latest = _nav_on_or_before(points, as_of)
        previous_nav = _nav_on_or_before(points, previous) if previous else None
        product_row = products.get(share.get("product_id"), {})
        principal = _money(current_by_id[line_id].get("principal")) if line_id in current_by_id else Decimal(0)
        previous_principal = _money(previous_by_id[line_id].get("principal")) if line_id in previous_by_id else Decimal(0)
        shares_held = source.get("shares") if line_id in current_by_id else "0"
        line_balances = balances.get(line_id, [])
        if line_id not in current_by_id:
            line_balances = [*line_balances, (as_of, Decimal(0))]
        line_deltas = share_deltas.get(line_id, [])
        is_cash = (
            any("现金管理" in str(source.get(field) or "") for field in ("return_type", "product_category"))
            or any(row.get("revenue_per_10k_share") not in (None, "") for row in points)
        )
        gain_now = _position_gain(
            is_cash, points, line_balances, line_deltas, shares_held, latest, principal, as_of, cumulative_now.get(line_id),
        )
        gain_prev = None
        if previous is not None:
            previous_shares = previous_by_id[line_id].get("shares") if line_id in previous_by_id else "0"
            gain_prev = _position_gain(
                is_cash, points, line_balances, line_deltas, previous_shares, previous_nav, previous_principal, previous,
                cumulative_prev.get(line_id),
            )
        if gain_now is not None:
            held_now += gain_now
        elif line_id in current_by_id:
            unpriced_now += 1
        if gain_prev is not None:
            held_prev += gain_prev
        elif line_id in previous_by_id:
            unpriced_prev += 1
        missing_now = gain_now is None and line_id in current_by_id
        missing_prev = gain_prev is None and line_id in previous_by_id
        if missing_now or missing_prev:
            missing_income.append({"holding_id": line_id, "current": missing_now, "previous": missing_prev})
        gain = "" if gain_now is None else _plain(gain_now)
        windows = [_template_window(points, as_of, days) for days, _label in TEMPLATE_WINDOWS]
        disclosed = "" if not latest else latest.get("yield_7d", "")
        if disclosed not in (None, ""):
            windows[0] = _plain(_money(disclosed))
        cash_income = ""
        if is_cash:
            period_cash = _cash_total(points, line_balances, line_deltas, previous, as_of)
            cash_income = "" if period_cash is None else _plain(period_cash)
        end = as_date(product_row.get("actual_end_date"))
        arrived = _plain(flows[line_id]) if line_id in flows else ""
        diff = _plain(principal - previous_principal) if previous else ""
        extra_values = [product_row.get(name, "") for name in product_extras]
        extra_values.extend((share_extra_rows.get(share.get("sub_id")) or {}).get(name, "") for name in share_extras)
        bank = source.get("cooperation_bank") or "未分类"
        category = source.get("product_category") or "未分类"
        rating = _risk_bucket(source.get("risk_level"))
        code = source.get("product_code") or share.get("product_code", "")
        row = [
            line_id, batch_id, source.get("sale_code") or share.get("sale_code", ""),
            code, _plain(principal),
            source.get("subscribe_date", ""), source.get("subscribe_nav", ""), shares_held or "",
            "" if not latest else latest.get("net_worth", ""),
            "" if not latest else str(latest.get("net_worth_date", ""))[:10],
            gain, cash_income, "" if disclosed in (None, "") else _plain(_money(disclosed)),
            *windows, "" if end is None else end.isoformat(), diff, arrived, *extra_values, bank, category, rating,
        ]
        rows.append(row)
        for dimension, field, fallback in (
            ("合作银行", "cooperation_bank", "未分类"), ("理财种类", "product_category", "未分类"),
            ("登记编码", "product_code", code),
        ):
            for index, (position, amount) in enumerate(((current_by_id.get(line_id), principal),
                                                        (previous_by_id.get(line_id), previous_principal))):
                if position is not None:
                    name = position.get(field) or fallback
                    structure.setdefault((dimension, name), [Decimal(0), Decimal(0)])[index] += amount
        if arrived or line_id not in current_by_id or (end is not None and previous and previous < end <= as_of):
            matured.append([line_id, source.get("sale_code", ""), code, _plain(principal), "" if end is None else end.isoformat(), diff, arrived])
        week_gain = ""
        if gain_now is not None and gain_prev is not None:
            line_change = gain_now - gain_prev
            held_change += line_change
            week_gain = _plain(line_change)
        income_rows.append([
            "明细", line_id, code, "" if gain_now is None else _plain(gain_now),
            "" if gain_prev is None else _plain(gain_prev), week_gain, arrived,
        ])
        if line_id in current_by_id and principal > 0:
            days = None if end is None else (end - as_of).days
            _add_yield_group(yield_groups["风险等级"], rating, principal, gain_now)
            _add_yield_group(yield_groups["理财期限"], source.get("term_type") or _yield_bucket(days), principal, gain_now)
            method = source.get("return_type") or ("现金管理类" if is_cash else "净值型" if points else "未分类")
            _add_yield_group(yield_groups["计算逻辑"], method, principal, gain_now)
    structure_rows = [
        [dimension, name, _plain(now), _plain(prior) if previous else "", _plain(now - prior) if previous else ""]
        for (dimension, name), (now, prior) in structure.items()
    ]
    arrived_now = sum(cumulative_now.values(), Decimal(0))
    arrived_prev = sum(cumulative_prev.values(), Decimal(0))
    income_summary = [
        ["汇总", "持有理财收益", "", _plain(held_now), _plain(held_prev) if previous else "", _plain(held_change) if previous else "", ""],
        ["汇总", "实际到账理财收益", "", _plain(arrived_now), _plain(arrived_prev) if previous else "", _plain(arrived_now - arrived_prev) if previous else "", _plain(arrived_now - arrived_prev) if previous else _plain(arrived_now)],
    ]
    income_summary.append([
        "汇总", "合计", "", _plain(held_now + arrived_now),
        _plain(held_prev + arrived_prev) if previous else "",
        _plain(held_change + arrived_now - arrived_prev) if previous else "",
        "",
    ])
    book = sum((amounts["principal"] for amounts in yield_groups["计算逻辑"].values()), Decimal(0))
    yield_rows = []
    for kind, groups in yield_groups.items():
        for name, amounts in groups.items():
            weight = amounts["principal"]
            ratio = (weight / book) if book else None
            average = (amounts["gain"] / amounts["valid_principal"]) if amounts["valid_principal"] else None
            yield_rows.append([
                kind, name, _plain(weight), "" if ratio is None else _plain(ratio), "" if average is None else _plain(average),
                _plain(amounts["valid_principal"]),
            ])
    return {
        "dashboard": "aima_weekly",
        "summary": (
            f"爱玛周报批次 {batch_id}，报告日 {as_of.isoformat()}，{len(rows)} 笔持仓。"
            f"{len(missing)} 笔没有唯一匹配到产品份额。"
            f"本期 {unpriced_now} 笔、上期 {unpriced_prev} 笔缺少收益数据，收益合计仅计入可测算项。"
            "本周持有收益变动按两期可比较的持仓逐笔汇总。"
            "净值窗口按单位净值计算，披露七日年化有值时按披露值。"
            "现金管理持有收益按逐日份额累计并扣除已结算收益。"
        ),
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "missing": missing,
        "missing_income": missing_income,
        "related_sheets": [
            {"name": "理财结构", "columns": ["分类", "项目", "本期本金", "上期本金", "差额"], "rows": structure_rows, "row_count": len(structure_rows), "note": "按合作银行、理财种类、登记编码汇总，各期使用当期台账分类。"},
            {"name": "到期统计", "columns": ["持仓明细", "销售代码", "登记编码", "本期本金", "到期日", "周度本金差额", "到期到账"], "rows": matured, "row_count": len(matured), "note": "含本期已退出、只剩上期台账或到账流水的持仓。"},
            {
                "name": "理财收益",
                "columns": ["范围", "持仓明细", "登记编码", "截至本周持有收益", "截至上周持有收益", "本周收益", "本周到账"],
                "rows": [*income_summary, *income_rows],
                "row_count": len(income_summary) + len(income_rows),
                "note": "持有收益与已到账收益分列。本周持有收益变动按两期可比较的持仓逐笔汇总。现金管理类按逐日份额累计并扣除已结算收益，净值型按份额乘净值减本金。",
            },
            {
                "name": "综合收益率",
                "columns": ["分类", "项目", "本期本金", "本金占比", "平均持有收益率", "有收益数据的本金"],
                "rows": yield_rows,
                "row_count": len(yield_rows),
                "note": "按风险等级、期限、计算逻辑分组。平均持有收益率是已知持有收益除以对应本金。",
            },
        ],
        "as_of": as_of.isoformat(),
        "previous_as_of": previous.isoformat() if previous else None,
        "catalog_revision": revision,
    }


def _profile(engine, catalog, payload, licensed, revision, packages) -> dict:
    codes = payload.get("product_codes") or []
    if len(codes) != 1:
        raise ServiceError("need_parameter", "产品画像需要一个产品", 422)
    _ask_which_subproduct(engine, catalog, payload, codes)
    return _product_sheet(engine, catalog, codes, licensed, revision, packages, payload.get("as_of"), "product_profile", bool(payload.get("include_test") or False))


def _compare(engine, catalog, payload, licensed, revision, packages) -> dict:
    codes = payload.get("product_codes") or []
    if len(codes) < 2:
        raise ServiceError("need_parameter", "候选对比至少需要两个产品", 422)
    _ask_which_subproduct(engine, catalog, payload, codes)
    return _product_sheet(engine, catalog, codes, licensed, revision, packages, payload.get("as_of"), "candidate_compare", bool(payload.get("include_test") or False))


def _ask_which_subproduct(engine, catalog, payload, codes) -> None:
    confirm_subproducts(
        engine, catalog,
        product_codes=codes,
        sale_codes=payload.get("sale_codes") or [],
        sub_ids=payload.get("sub_ids") or [],
        share_choice=str(payload.get("share_choice") or ""),
    )


def _product_sheet(engine, catalog, codes, licensed, revision, packages, as_of, dashboard, include_test: bool = False) -> dict:
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    product = next((item for item in datasets if item["role"] == "product"), None)
    if product is None:
        raise ServiceError("report_unavailable", "产品数据集不可用", 409)
    fields = [name for name in ("product_code", "product_id", "actual_end_date", "org_id") if _field_exists(product, name)]
    attach = []
    series = dataset_named(datasets, "lh_dc_wealth_product_series") or _by_logical(datasets, "lh_dc_wealth_product_series")
    if series is not None and _field_exists(series, "series_id"):
        attach.append({"dataset": series["id"], "fields": ["series_id"]})
    result = run_dataset_query(engine, catalog, {
        "dataset": product["id"], "fields": fields, "product_codes": codes, "attach": attach,
        "as_of": as_of, "include_test": include_test, "page_size": 200,
    }, licensed, revision, export=True, packages=packages)
    result["dashboard"] = dashboard
    result["summary"] = f"{'候选对比' if dashboard == 'candidate_compare' else '产品画像'} {result['row_count']} 行。系列和费率沿已发布关系补齐，前十大资产不并入本行。"
    return result


def _term_structure(engine, catalog, payload, licensed, revision, packages) -> dict:
    as_of = _require_day(payload.get("as_of"), "统计日")
    holdings, products = _holdings_with_products(engine, catalog, payload, licensed, revision, packages, as_of)
    buckets: dict[str, Decimal] = {}
    for row in holdings:
        end = as_date((products.get(row.get("product_code")) or {}).get("actual_end_date"))
        days = None if end is None else (end - as_of).days
        name = _bucket(days)
        buckets[name] = buckets.get(name, Decimal(0)) + _money(row.get("principal"))
    rows = [{"bucket": name, "principal": format(amount, "f")} for name, amount in buckets.items()]
    return {
        "dashboard": "term_structure",
        "summary": f"期限结构按持仓本金和产品到期日分档，统计日 {as_of.isoformat()}。只合计同一统计日的本金。",
        "rows": rows,
        "row_count": len(rows),
        "detail_query": {"dataset": "customer_holding", "as_of": as_of.isoformat()},
        "catalog_revision": revision,
    }


def _concentration(engine, catalog, payload, licensed, revision, packages) -> dict:
    as_of = _require_day(payload.get("as_of"), "统计日")
    holdings, _products = _holdings_with_products(engine, catalog, payload, licensed, revision, packages, as_of)
    totals: dict[str, Decimal] = {}
    for row in holdings:
        code = str(row.get("product_code") or "")
        totals[code] = totals.get(code, Decimal(0)) + _money(row.get("principal"))
    grand = sum(totals.values(), Decimal(0))
    rows = []
    for code, amount in sorted(totals.items(), key=lambda item: item[1], reverse=True):
        share = (amount / grand * Decimal(100)) if grand else None
        rows.append({"product_code": code, "principal": _plain(amount), "share_percent": _plain(share) if share is not None else ""})
    return {
        "dashboard": "concentration",
        "summary": f"集中度按持仓本金计算，合计 {format(grand, 'f')}。没有把底层资产市值乘进本金。",
        "rows": rows,
        "total_principal": format(grand, "f"),
        "row_count": len(rows),
        "catalog_revision": revision,
    }


def _maturity(engine, catalog, payload, licensed, revision, packages) -> dict:
    as_of = _require_day(payload.get("as_of"), "统计日")
    horizon = int(payload.get("horizon_days") or 30)
    holdings, products = _holdings_with_products(engine, catalog, payload, licensed, revision, packages, as_of)
    rows = []
    for row in holdings:
        end = as_date((products.get(row.get("product_code")) or {}).get("actual_end_date"))
        if end is None:
            continue
        days = (end - as_of).days
        if 0 <= days <= horizon:
            rows.append({"product_code": row.get("product_code"), "principal": row.get("principal"), "actual_end_date": end.isoformat(), "days": days})
    return {
        "dashboard": "maturity_redeemable",
        "summary": f"{horizon} 天内到期的持仓 {len(rows)} 笔。赎回规则需单独查看，不并入本金行。",
        "rows": rows,
        "row_count": len(rows),
        "catalog_revision": revision,
    }


def _holdings_with_products(engine, catalog, payload, licensed, revision, packages, as_of):
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    holding = _by_logical(datasets, "customer_holding")
    product = next((item for item in datasets if item["role"] == "product"), None)
    if holding is None or product is None:
        raise ServiceError("report_unavailable", "客户持仓或产品数据集还没有同步", 409)
    holding_rows = _records(run_dataset_query(engine, catalog, {
        "dataset": holding["id"],
        "fields": ["product_code", "principal", "as_of"],
        "filters": [{"field": "as_of", "op": "eq", "value": as_of.isoformat()}],
        "page_size": 200,
    }, licensed, revision, export=True, packages=packages))
    dates = {str(row.get("as_of"))[:10] for row in holding_rows if row.get("as_of")}
    if len(dates) > 1:
        raise ServiceError("report_unavailable", "持仓里有多个统计日，不能混在一个看板里", 409)
    codes = list(dict.fromkeys(str(row.get("product_code")) for row in holding_rows if row.get("product_code")))
    products = {}
    if codes:
        for row in _records(run_dataset_query(engine, catalog, {
            "dataset": product["id"], "fields": ["product_code", "actual_end_date"],
            "product_codes": codes, "page_size": 200,
        }, licensed, revision, export=True, packages=packages)):
            products[row.get("product_code")] = row
    return holding_rows, products


def _holding_rows(engine, catalog, holding, batch_id, day, licensed, revision, packages):
    fields = [name for name in (
        "holding_id", "batch_id", "product_code", "sale_code", "principal", "subscribe_date", "subscribe_nav",
        "shares", "as_of", "cooperation_bank", "product_category", "risk_level", "term_type", "return_type",
    ) if _field_exists(holding, name)]
    filters = [
        {"field": "as_of", "op": "lte", "value": day.isoformat()},
        {"field": "batch_id", "op": "eq", "value": batch_id},
    ]
    return _records(run_dataset_query(engine, catalog, {
        "dataset": holding["id"], "fields": fields, "filters": filters, "page_size": 200,
    }, licensed, revision, export=True, packages=packages))


def _holdings_on(rows: list[dict], day: date | None) -> dict:
    if day is None:
        return {}
    found = {}
    for row in rows:
        if as_date(row.get("as_of")) != day:
            continue
        line_id = _line_id(row)
        if line_id in found and row != found[line_id]:
            raise ServiceError("report_unavailable", f"持仓明细 {line_id} 在 {day} 有冲突的台账记录", 409)
        found[line_id] = row
    return found


def _arrival_amounts(engine, catalog, datasets, batch_id, previous, as_of, owned_ids, licensed, revision, packages):
    """没有批次字段时，用本批次截至报告日的历史台账核实持仓归属。"""
    empty = ({}, {}, {}, {}, {})
    flow = _by_logical(datasets, "customer_flow")
    if flow is None or not _field_exists(flow, "holding_id"):
        return empty
    fields = [name for name in (
        "holding_id", "batch_id", "product_code", "sale_code", "trade_date", "amount", "direction",
        "share_change", "shares", "realized_income",
    ) if _field_exists(flow, name)]
    if "trade_date" not in fields:
        return empty
    has_batch = "batch_id" in fields
    filters = [{"field": "trade_date", "op": "lte", "value": as_of.isoformat()}]
    if has_batch:
        filters.append({"field": "batch_id", "op": "eq", "value": batch_id})
    rows = _records(run_dataset_query(engine, catalog, {
        "dataset": flow["id"], "fields": fields, "filters": filters,
        "page_size": 200,
    }, licensed, revision, export=True, packages=packages))
    totals = {}
    samples = {}
    cumulative_now = {}
    cumulative_prev = {}
    deltas = {}
    for row in rows:
        key = str(row.get("holding_id") or "")
        traded = as_date(row.get("trade_date"))
        if not key or traded is None or traded > as_of:
            continue
        if has_batch:
            if str(row.get("batch_id") or "") != batch_id:
                continue
        elif key not in owned_ids:
            continue
        _collect_share_delta(deltas, key, row, traded)
        if str(row.get("direction") or "") not in {"到账", "inflow"}:
            continue
        received = row.get("realized_income") if "realized_income" in fields else row.get("amount")
        if received in (None, ""):
            continue
        amount = _money(received)
        cumulative_now[key] = cumulative_now.get(key, Decimal(0)) + amount
        if previous is not None and traded <= previous:
            cumulative_prev[key] = cumulative_prev.get(key, Decimal(0)) + amount
        if previous is not None and previous < traded <= as_of:
            totals[key] = totals.get(key, Decimal(0)) + amount
            samples.setdefault(key, row)
    return totals, samples, cumulative_now, cumulative_prev, deltas


def _line_id(row: dict) -> str:
    value = row.get("holding_id")
    if value in (None, ""):
        raise ServiceError("need_parameter", "每笔持仓都要有 holding_id，不能按销售代码合并", 422)
    return str(value)


def _share_balances(rows: list[dict]) -> dict[str, list[tuple[date, Decimal]]]:
    found: dict[str, list[tuple[date, Decimal]]] = {}
    for row in rows:
        day = as_date(row.get("as_of"))
        if day is None or row.get("shares") in (None, ""):
            continue
        found.setdefault(_line_id(row), []).append((day, _money(row.get("shares"))))
    return found


def _collect_share_delta(deltas: dict, key: str, row: dict, traded: date) -> None:
    if row.get("share_change") not in (None, ""):
        deltas.setdefault(key, []).append((traded, _money(row.get("share_change"))))
        return
    direction = str(row.get("direction") or "")
    if row.get("shares") in (None, "") or direction not in {"申购", "认购", "赎回", "subscribe", "redeem"}:
        return
    sign = Decimal(-1) if direction in {"赎回", "redeem"} else Decimal(1)
    deltas.setdefault(key, []).append((traded, sign * abs(_money(row.get("shares")))))


def _shares_on(balances: list[tuple[date, Decimal]], deltas: list[tuple[date, Decimal]], day: date) -> Decimal | None:
    base_day = None
    base = None
    for snap_day, shares in balances:
        if snap_day <= day and (base_day is None or snap_day > base_day):
            base_day = snap_day
            base = shares
    if base is not None:
        extra = sum((amount for delta_day, amount in deltas if base_day < delta_day <= day), Decimal(0))
        return base + extra
    applicable = [amount for delta_day, amount in deltas if delta_day <= day]
    if not applicable:
        return None
    return sum(applicable, Decimal(0))


def _cash_total(points: list[dict], balances, deltas, previous: date | None, as_of: date) -> Decimal | None:
    total = Decimal(0)
    seen = False
    for row in points:
        current = as_date(row.get("net_worth_date"))
        if current is None or current > as_of:
            continue
        if previous is not None and current <= previous:
            continue
        shares = _shares_on(balances, deltas, current)
        if shares is None:
            continue
        amount = row.get("revenue_per_10k_share")
        if amount in (None, ""):
            if shares > 0:
                return None
            continue
        total += shares / Decimal(10000) * _money(amount)
        seen = True
    return total if seen else None


def _position_gain(is_cash: bool, points, balances, deltas, shares_held, nav_point, principal: Decimal,
                   as_of: date, settled: Decimal | None) -> Decimal | None:
    if shares_held not in (None, "") and _money(shares_held) == 0 and principal == 0:
        return Decimal(0)
    if is_cash:
        accrued = _cash_total(points, balances, deltas, None, as_of)
        if accrued is None or settled is None:
            return accrued
        return accrued - settled
    if nav_point is None or nav_point.get("net_worth") in (None, "") or shares_held in (None, ""):
        return None
    return _money(shares_held) * _money(nav_point.get("net_worth")) - principal


def _add_yield_group(groups: dict, name: str, principal: Decimal, gain: Decimal | None) -> None:
    bucket = groups.setdefault(name, {"principal": Decimal(0), "gain": Decimal(0), "valid_principal": Decimal(0)})
    bucket["principal"] += principal
    if gain is not None:
        bucket["gain"] += gain
        bucket["valid_principal"] += principal


def _risk_bucket(value) -> str:
    level = str(value or "").strip().upper()
    if level in {"PR1", "R1", "1"}:
        return "PR1"
    if level in {"PR2及以上", *(f"{prefix}{number}" for prefix in ("PR", "R", "") for number in range(2, 6))}:
        return "PR2及以上"
    return level or "未分类"


def _yield_bucket(days: int | None) -> str:
    if days is None:
        return "到期日未知"
    if days < 0:
        return "已到期"
    if days <= 30:
        return "30天内理财"
    if days <= 90:
        return "30-90天理财"
    return "90天以上理财"


def _nav_on_or_before(points: list[dict], day: date):
    chosen = None
    chosen_day = None
    for row in points:
        current = as_date(row.get("net_worth_date"))
        if current is None or current > day:
            continue
        if chosen_day is None or current > chosen_day:
            chosen = row
            chosen_day = current
    return chosen


def _template_window(points: list[dict], as_of: date, days: int):
    latest = _nav_on_or_before(points, as_of)
    prior = _nav_on_or_before(points, as_of - timedelta(days=days))
    if (latest is None or prior is None or latest.get("net_worth") in (None, "")
            or prior.get("net_worth") in (None, "")):
        return ""
    end_nav = _money(latest.get("net_worth"))
    start_nav = _money(prior.get("net_worth"))
    if start_nav == 0:
        return ""
    value = (end_nav - start_nav) / Decimal(days) * Decimal(365) / start_nav
    return _plain(value)


def _bucket(days: int | None) -> str:
    if days is None:
        return "到期日未知"
    if days < 0:
        return "已到期"
    if days <= 30:
        return "30天内"
    if days <= 90:
        return "31至90天"
    if days <= 365:
        return "91至365天"
    return "一年以上"


def _records(result: dict) -> list[dict]:
    names = [item["name"] for item in result.get("column_meta") or []]
    if not names:
        return []
    return [dict(zip(names, row)) for row in result["rows"]]


def _groupable_names(dataset: dict) -> set[str]:
    names = {field["name"] for field in dataset["fields"] if field["groupable"]}
    names.update(dataset.get("keys") or [])
    if dataset.get("time_column"):
        names.add(dataset["time_column"])
    return names


def _aggregate(rows: list[dict], field_name: str, op: str):
    if op == "count":
        return sum(1 for row in rows if row.get(field_name) not in (None, ""))
    numbers = []
    for row in rows:
        value = row.get(field_name)
        if value in (None, ""):
            continue
        numbers.append(Decimal(str(value)))
    if not numbers:
        return None
    if op == "sum":
        return format(sum(numbers, Decimal(0)), "f")
    if op == "avg":
        return format(sum(numbers, Decimal(0)) / Decimal(len(numbers)), "f")
    if op == "min":
        return format(min(numbers), "f")
    return format(max(numbers), "f")


def _refuse_text(field_name: str, op: str) -> str:
    lowered = field_name.lower()
    if any(token in lowered for token in ("fee", "rate")):
        return f"{field_name} 可以查明细，但不能{op}。费用合计要看费用组成和生效期。"
    if "proportion" in lowered or "balance" in lowered or "scale" in lowered:
        return f"{field_name} 可以查明细。分类小计和全市场总计不能直接相加。"
    return f"{field_name} 没有登记 {op}。查明细不等于可以聚合。"


def _plain(number: Decimal) -> str:
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _money(value) -> Decimal:
    if value in (None, ""):
        return Decimal(0)
    return Decimal(str(value))


def _require_day(value, title: str) -> date:
    parsed = as_date(value)
    if parsed is None:
        raise ServiceError("need_parameter", f"请提供{title}，格式 YYYY-MM-DD", 422)
    return parsed


def _field_exists(dataset: dict, name: str) -> bool:
    return any(field["name"] == name and field["queryable"] for field in dataset["fields"])


def _by_logical(datasets: list[dict], logical_name: str) -> dict | None:
    from .relations import _matches
    return next((item for item in datasets if _matches(item, logical_name)), None)


def dashboard_templates() -> list[dict]:
    note = "按登记编码取母产品，系列和费率沿已发布关系补齐。"
    return [
        {"id": "product_profile", "name": "产品画像", "themes": ["产品基本信息", "产品系列", "产品费用"], "calculations": [], "output": {"note": note}},
        {"id": "candidate_compare", "name": "候选对比", "themes": ["产品基本信息", "净值"], "calculations": [], "output": {"note": "至少两个登记编码。" + note}},
    ]
