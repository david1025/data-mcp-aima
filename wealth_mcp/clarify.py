"""取数口径还不明确时停下，把可选项交回调用方。

净值快捷报表仍按主份额分行。这里管的是数据集查询：多个主份额、
时点表没有统计日、费率没有区分说明书和实际执行。
"""

import re
from collections import defaultdict

from .business import resolve_shares
from .errors import ServiceError

SHARE_CHOICE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")

POINT_MARKERS = (
    "commision_charge",
    "benchmark_summary",
    "product_balance",
    "sub_balance",
    "daily_eval",
    "product_risk",
    "investment_scope",
    "payment_summary",
)
DATED_PERIODS = {"latest_on_or_before", "covering"}


def code_text(value) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    text = str(value).strip()
    if text.endswith(".0"):
        return text[:-2]
    return text


def guard_dataset(engine, catalog, dataset: dict, request) -> None:
    if _is_point_dataset(dataset) and not _has_time_bound(dataset, request):
        _need_date()
    column = fee_column(dataset)
    if column and not request.fee_source and not _filtered(request, column):
        _need_fee_source()
    if dataset.get("role") == "share" and request.share_choice != "all":
        _need_share_choice(engine, catalog, request)


def guard_attach(target: dict, relation: dict, request) -> None:
    period = relation.get("period") or ""
    if period in DATED_PERIODS and request.as_of is None and request.date_scope != "history":
        _need_date()
    column = fee_column(target)
    if column and not request.fee_source:
        _need_fee_source()


def fee_column(dataset: dict) -> str:
    names = {field["name"] for field in dataset.get("fields") or []}
    identity = f"{dataset.get('id', '')} {dataset.get('name', '')}"
    if "floating" in identity and "floating_commision_source" in names:
        return "floating_commision_source"
    if "source_type" in names and _is_fee_dataset(dataset):
        return "source_type"
    if "floating_commision_source" in names and _is_fee_dataset(dataset):
        return "floating_commision_source"
    return ""


def keep_share_row(row: dict) -> bool:
    if "main_flag" in row and code_text(row.get("main_flag")) != "1":
        return False
    if "valid" in row and row.get("valid") not in (None, "") and code_text(row.get("valid")) != "1":
        return False
    return True


def apply_share_choice(grouped: dict, request) -> dict:
    choice = request.share_choice
    if not choice or choice == "all":
        return grouped
    narrowed = {}
    for key, group in grouped.items():
        narrowed[key] = [item for item in group if code_text(item.get("sub_id")) == choice]
    return narrowed


def apply_fee_source(grouped: dict, column: str, fee_source: str) -> dict:
    if not column or not fee_source:
        return grouped
    narrowed = {}
    for key, group in grouped.items():
        narrowed[key] = [item for item in group if code_text(item.get(column)) == fee_source]
    return narrowed


def stop_if_many_shares(grouped: dict, request) -> None:
    if request.share_choice == "all":
        return
    many = []
    seen = set()
    for group in grouped.values():
        if len(group) <= 1:
            continue
        for item in group:
            sub_id = code_text(item.get("sub_id"))
            if not sub_id or sub_id in seen:
                continue
            seen.add(sub_id)
            many.append(item)
    if not many:
        return
    options = [
        {
            "id": code_text(item.get("sub_id")),
            "label": _share_label(item),
            "parameter": "share_choice",
            "value": code_text(item.get("sub_id")),
        }
        for item in many
    ]
    options.append({
        "id": "all",
        "label": "这几只都看，每只单独列出",
        "parameter": "share_choice",
        "value": "all",
    })
    raise ServiceError(
        "need_confirmation",
        "这个产品有好几只子产品。请选一只，或者说这几只都要。",
        422,
        question="这个产品有好几只，要看哪一只？",
        parameter="share_choice",
        options=options,
    )


def _need_date() -> None:
    raise ServiceError(
        "need_confirmation",
        "要先确定看哪一天。",
        422,
        question="要看哪一天？请给一个日期，比如 2026-03-31。从过去到现在都要的话，选看全部历史。",
        parameter="as_of",
        options=[{
            "id": "history",
            "label": "看全部历史",
            "parameter": "date_scope",
            "value": "history",
        }],
    )


def _need_fee_source() -> None:
    raise ServiceError(
        "need_confirmation",
        "费率有两种，需要先确定看哪一种。",
        422,
        question="费率要看产品说明书上写的，还是现在实际在收的？",
        parameter="fee_source",
        options=[
            {"id": "2", "label": "现在实际在收的费率", "parameter": "fee_source", "value": "2"},
            {"id": "1", "label": "产品说明书上写的费率", "parameter": "fee_source", "value": "1"},
        ],
    )


def _need_share_choice(engine, catalog, request) -> None:
    if request.sub_ids or request.sale_codes:
        return
    if not request.product_codes and not request.product_ids:
        return
    if "product" not in catalog.bindings or "share" not in catalog.bindings:
        return
    shares = resolve_shares(
        engine, catalog,
        product_codes=request.product_codes or None,
        product_ids=request.product_ids or None,
    )
    grouped = defaultdict(list)
    for share in shares:
        grouped[share["product_id"]].append(share)
    many = [share for group in grouped.values() if len(group) > 1 for share in group]
    if not many:
        return
    options = [
        {
            "id": share["sub_id"],
            "label": _share_label(share),
            "parameter": "sub_ids",
            "value": [share["sub_id"]],
        }
        for share in many
    ]
    options.append({
        "id": "all",
        "label": "这几只都看，每只单独列出",
        "parameter": "share_choice",
        "value": "all",
    })
    raise ServiceError(
        "need_confirmation",
        "这个产品有好几只子产品。请选一只，或者说这几只都要。",
        422,
        question="这个产品有好几只，要看哪一只？",
        parameter="sub_ids",
        options=options,
    )


def confirm_subproducts(engine, catalog, *, product_codes=None, product_ids=None, sale_codes=None, sub_ids=None, share_choice="") -> None:
    """产品底下有多只子产品、又没指定是哪一只时，停下来让用户选。"""
    class _Scope:
        pass
    scope = _Scope()
    scope.product_codes = list(product_codes or [])
    scope.product_ids = list(product_ids or [])
    scope.sale_codes = list(sale_codes or [])
    scope.sub_ids = list(sub_ids or [])
    scope.share_choice = share_choice or ""
    _need_share_choice(engine, catalog, scope)


def _share_label(item: dict) -> str:
    sale = str(item.get("sale_code") or "").strip()
    name = str(item.get("sub_product_name") or item.get("share_name") or "").strip()
    if sale and name:
        return f"{name}，销售代码 {sale}"
    if name:
        return name
    if sale:
        return f"销售代码 {sale}"
    return code_text(item.get("sub_id"))


def _is_point_dataset(dataset: dict) -> bool:
    if dataset.get("role") in {"nav", "disclosed_return"}:
        return False
    blob = _blob(dataset)
    return any(marker in blob for marker in POINT_MARKERS)


def _is_fee_dataset(dataset: dict) -> bool:
    return "commision_charge" in _blob(dataset)


def _blob(dataset: dict) -> str:
    names = [dataset.get("id") or "", dataset.get("template_name") or "", *(dataset.get("physical_tables") or [])]
    return " ".join(names)


def _has_time_bound(dataset: dict, request) -> bool:
    if request.as_of is not None or request.start is not None or request.end is not None:
        return True
    if request.date_scope == "history":
        return True
    column = dataset.get("time_column") or ""
    return bool(column) and _filtered(request, column)


def _filtered(request, field_name: str) -> bool:
    return any(spec.field == field_name for spec in request.filters)


def choice_ok(value: str) -> str:
    if value in {"", "all"}:
        return value
    if SHARE_CHOICE.match(value):
        return value
    raise ValueError("份额选择无效")
