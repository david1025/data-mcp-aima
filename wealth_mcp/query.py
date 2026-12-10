"""按已发布的数据集元数据生成只读参数化查询。

智能体提交数据集和字段标识。服务端校验许可、选表和分区。
一对多关联不把明细乘进主表。汇总留到字段上登记的聚合方式，本阶段不执行。
"""

from datetime import date

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .business import dialect_name, read_connection
from .catalog import YEAR_ONE, CatalogBody, quote_ident
from .sources import qualified_table
from .clarify import (
    apply_fee_source,
    apply_share_choice,
    choice_ok,
    fee_column,
    guard_attach,
    guard_dataset,
    keep_share_row,
    stop_if_many_shares,
)
from .datasets import build_datasets, dataset_named, published_relations
from .dictionaries import with_labels
from .errors import ServiceError

EXPORT_LIMIT = 20000
EXPORT_HARD_CAP = 200000
INLINE_LIMIT = 200
CODE_LIMIT = 500
TEXT_LIMIT = 200
OPERATORS = {"eq", "ne", "gt", "gte", "lt", "lte", "in", "contains"}


class FilterSpec(BaseModel):
    field: str
    op: str
    value: object = None

    @field_validator("op")
    @classmethod
    def op_ok(cls, value: str) -> str:
        if value not in OPERATORS:
            raise ValueError("筛选运算符无效")
        return value


class SortSpec(BaseModel):
    field: str
    direction: str = "asc"

    @field_validator("direction")
    @classmethod
    def direction_ok(cls, value: str) -> str:
        if value not in {"asc", "desc"}:
            raise ValueError("排序方向无效")
        return value


class AttachSpec(BaseModel):
    dataset: str
    fields: list[str] = Field(default_factory=list)


class DatasetQuery(BaseModel):
    dataset: str
    fields: list[str] = Field(default_factory=list)
    filters: list[FilterSpec] = Field(default_factory=list)
    attach: list[AttachSpec] = Field(default_factory=list)
    sort: list[SortSpec] = Field(default_factory=list)
    start: date | None = None
    end: date | None = None
    as_of: date | None = None
    page: int = 1
    page_size: int = 50
    product_codes: list[str] = Field(default_factory=list)
    product_ids: list[str] = Field(default_factory=list)
    sub_ids: list[str] = Field(default_factory=list)
    sale_codes: list[str] = Field(default_factory=list)
    fee_source: str = ""
    date_scope: str = ""
    share_choice: str = ""
    include_test: bool = False
    aggregate: list[str] = Field(default_factory=list)
    group_by: list[str] = Field(default_factory=list)

    @field_validator("fee_source", mode="before")
    @classmethod
    def fee_source_ok(cls, value) -> str:
        if value in (None, ""):
            return ""
        text_value = str(value).strip().lower()
        if text_value in {"1", "prospectus", "说明书", "说明书费率"}:
            return "1"
        if text_value in {"2", "executed", "实际执行", "实际执行费率"}:
            return "2"
        raise ValueError("费率来源无效")

    @field_validator("date_scope", mode="before")
    @classmethod
    def date_scope_ok(cls, value) -> str:
        if value in (None, ""):
            return ""
        if str(value).strip() == "history":
            return "history"
        raise ValueError("日期范围无效")

    @field_validator("share_choice", mode="before")
    @classmethod
    def share_choice_ok(cls, value) -> str:
        if value in (None, ""):
            return ""
        return choice_ok(str(value).strip())

    @field_validator("page")
    @classmethod
    def page_ok(cls, value: int) -> int:
        if value < 1:
            raise ValueError("页码从 1 开始")
        return value


class _Binder:
    def __init__(self):
        self.params: dict = {}
        self._index = 0

    def add(self, value) -> str:
        key = f"p{self._index}"
        self._index += 1
        self.params[key] = value
        return f":{key}"


def run_dataset_query(engine: Engine, catalog: CatalogBody, payload: dict, licensed: set[str], revision: int, *, export: bool, packages: set[str] | None = None) -> dict:
    if payload.get("aggregate") or payload.get("group_by"):
        raise ServiceError(
            "report_unavailable",
            "明细查询不附带汇总。请改用 summarize_dataset，并且只使用字段已登记的聚合方式。",
            409,
        )
    try:
        request = DatasetQuery.model_validate(payload)
    except ValueError as exc:
        raise ServiceError("need_parameter", "数据集查询参数无效", 422) from exc
    page_size = EXPORT_LIMIT if export else min(request.page_size, INLINE_LIMIT)
    if request.page_size < 1:
        raise ServiceError("need_parameter", "每页行数至少为 1", 422)
    if not export and request.page_size > INLINE_LIMIT:
        raise ServiceError("need_parameter", f"预览每页最多 {INLINE_LIMIT} 行，完整结果请导出", 422)
    from .datasets import visible_datasets
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    dataset = dataset_named(datasets, request.dataset)
    if dataset is None:
        raise ServiceError("report_not_purchased", "这张数据集不在已授权且已同步的目录中", 403)
    if not request.fields:
        raise ServiceError("need_parameter", "请指定要查询的字段", 422)
    if len(request.fields) > 40:
        raise ServiceError("need_parameter", "一次最多选择 40 个字段", 422)
    requested = [_require_field(dataset, name, "查询") for name in request.fields]
    if any(not field["queryable"] for field in requested):
        missing = [field["name"] for field in requested if not field["queryable"]]
        raise ServiceError("report_unavailable", f"这些字段当前不能查明细：{'、'.join(missing)}", 409)
    guard_dataset(engine, catalog, dataset, request)
    relations = published_relations(catalog, datasets)
    selected = _with_join_keys(datasets, relations, dataset, request, requested)
    cutoff = request.end
    if dataset["time_column"] and request.as_of is not None and (cutoff is None or request.as_of < cutoff):
        cutoff = request.as_of
    bounded = request.model_copy(update={"end": cutoff})
    tables = _physical_tables(dataset, bounded.start, bounded.end)
    if not tables:
        raise ServiceError("report_unavailable", "所选日期没有已授权的分表", 409)
    binder = _Binder()
    where = _where(dataset, bounded, binder, dialect_name(engine))
    order = _order(dataset, request, requested)
    branches = []
    for table_name in tables:
        quoted_table = qualified_table(engine, table_name, dataset.get("source_library") or "")
        columns = ", ".join(_select_column(dialect_name(engine), field["name"]) for field in selected)
        branches.append(f"SELECT {columns} FROM {quoted_table}{where}")
    statement = _union(branches)
    order_sql = ", ".join(
        f"{quote_ident(name, dialect_name(engine))} {direction}" for name, direction in order
    )
    sql = f"SELECT * FROM ({statement}) AS dataset_rows ORDER BY {order_sql} LIMIT :_limit OFFSET :_offset"
    if export:
        fetched, truncated = _read_export_pages(engine, sql, binder.params)
    else:
        params = {**binder.params, "_limit": page_size + 1, "_offset": (request.page - 1) * page_size}
        with read_connection(engine) as connection:
            fetched = [dict(row._mapping) for row in connection.execute(text(sql), params)]
        truncated = len(fetched) > page_size
        fetched = fetched[:page_size]
    attached_fields, related_sheets = _attach(engine, catalog, licensed, datasets, relations, dataset, request, fetched)
    display_fields, translated = with_labels(engine, catalog, licensed, requested + attached_fields, fetched)
    columns, column_meta, rows = _grid(display_fields, fetched)
    actual = _actual_dates(dataset, request, fetched)
    missing_years = _missing_years(dataset, bounded.start, bounded.end)
    notes = _notes(dataset, column_meta, actual, revision, missing_years, related_sheets)
    summary = _summary(dataset, request, len(rows), actual, truncated, missing_years, related_sheets, export, translated)
    return {
        "dataset": dataset["id"],
        "dataset_name": dataset["name"],
        "summary": summary,
        "grain": dataset["grain"],
        "columns": columns,
        "column_meta": column_meta,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
        "preview_limit": 20,
        "delivery": "inline",
        "actual_dates": actual,
        "missing_years": missing_years,
        "catalog_revision": revision,
        "dictionary_version": dataset["dictionary_version"],
        "sources": tables,
        "related_sheets": related_sheets,
        "operations": dataset["operations"],
        "notes": notes,
        "rules": [],
    }


def _with_join_keys(datasets, relations, dataset, request: DatasetQuery, selected: list[dict]) -> list[dict]:
    names = {field["name"] for field in selected}
    extra = []
    for spec in request.attach:
        target = dataset_named(datasets, spec.dataset)
        if target is None:
            raise ServiceError("report_not_purchased", "要补齐的数据集不在已授权目录中", 403)
        relation = next((
            item for item in relations
            if item["left_dataset"] == dataset["id"] and item["right_dataset"] == target["id"] and item["status"] == "published"
        ), None)
        if relation is None:
            raise ServiceError("report_unavailable", "这两张数据集还没有已发布的关联，不能自动拼表。可以分别查询。", 409)
        for key in relation["left_keys"]:
            if key in names:
                continue
            field = _require_field(dataset, key, "查询")
            if not field["queryable"]:
                raise ServiceError("report_unavailable", f"关联键 {key} 当前不能查询", 409)
            extra.append(field)
            names.add(key)
    return selected + extra


def _require_field(dataset: dict, name: str, action: str) -> dict:
    field = next((item for item in dataset["fields"] if item["name"] == name), None)
    if field is None:
        raise ServiceError("need_parameter", f"{dataset['name']}没有字段 {name}", 422)
    if action == "筛选" and not field["filterable"]:
        raise ServiceError("need_parameter", f"{field['label']}不能作为筛选条件", 422)
    if action == "排序" and not field["queryable"]:
        raise ServiceError("need_parameter", f"{field['label']}不能排序", 422)
    return field


def _physical_tables(dataset: dict, start: date | None, end: date | None) -> list[str]:
    names = list(dataset["physical_tables"])
    if not dataset["available_years"]:
        return names
    if start is None and end is None:
        if len(names) > 12:
            raise ServiceError("need_parameter", "涉及的年份分表超过 12 张，请指定日期", 422)
        return names
    chosen = []
    for name in names:
        match = YEAR_ONE.match(name)
        if match is None:
            chosen.append(name)
            continue
        year = int(match.group("year"))
        opens = date(1900, 1, 1) if year == 2019 and "balance" in name else date(year, 1, 1)
        range_start = start or opens
        range_end = end or date(year, 12, 31)
        if opens <= range_end and date(year + 1, 1, 1) > range_start:
            chosen.append(name)
    return chosen


def _where(dataset: dict, request: DatasetQuery, binder: _Binder, dialect: str) -> str:
    clauses = []
    for spec in request.filters:
        field = _require_field(dataset, spec.field, "筛选")
        clauses.append(_comparison(dialect, quote_ident(field["name"], dialect), spec.op, spec.value, binder))
    if request.start or request.end:
        if not dataset["time_column"]:
            raise ServiceError("need_parameter", "这张数据集没有日期字段，不能按日期筛选", 422)
        time_sql = quote_ident(dataset["time_column"], dialect)
        if request.start:
            clauses.append(f"{time_sql} >= {binder.add(request.start.isoformat())}")
        if request.end:
            clauses.append(f"{time_sql} <= {binder.add(request.end.isoformat())}")
    source_column = fee_column(dataset)
    if request.fee_source and source_column and any(field["name"] == source_column for field in dataset["fields"]):
        clauses.append(f"{quote_ident(source_column, dialect)} = {binder.add(request.fee_source)}")
    if (
        any(field["name"] == "is_test" for field in dataset["fields"])
        and not request.include_test
        and not any(spec.field == "is_test" for spec in request.filters)
    ):
        test_sql = quote_ident("is_test", dialect)
        clauses.append(f"({test_sql} = 0 OR {test_sql} IS NULL)")
    scopes = (
        ("product_code", request.product_codes, "登记编码"),
        ("product_id", request.product_ids, "产品 ID"),
        ("sub_id", request.sub_ids, "份额 ID"),
        ("sale_code", request.sale_codes, "销售代码"),
    )
    for name, values, title in scopes:
        if not values:
            continue
        if len(values) > CODE_LIMIT:
            raise ServiceError("scope_too_large", f"{title}一次最多 {CODE_LIMIT} 个", 422)
        field = _require_field(dataset, name, "筛选")
        holders = ", ".join(binder.add(value) for value in values)
        clauses.append(f"{quote_ident(field['name'], dialect)} IN ({holders})")
    if not clauses:
        return ""
    return " WHERE " + " AND ".join(clauses)


def _comparison(dialect: str, column_sql: str, op: str, value, binder: _Binder) -> str:
    if op == "in":
        if not isinstance(value, list) or not value:
            raise ServiceError("need_parameter", "in 筛选需要非空列表", 422)
        if len(value) > CODE_LIMIT:
            raise ServiceError("scope_too_large", f"筛选列表最多 {CODE_LIMIT} 个", 422)
        holders = ", ".join(binder.add(_scalar(item)) for item in value)
        return f"{column_sql} IN ({holders})"
    if op == "contains":
        text_value = _scalar(value)
        if not isinstance(text_value, str):
            raise ServiceError("need_parameter", "包含筛选需要文本", 422)
        holder = binder.add(text_value)
        if dialect == "mysql":
            return f"LOCATE({holder}, {column_sql}) > 0"
        return f"INSTR({column_sql}, {holder}) > 0"
    symbol = {"eq": "=", "ne": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}[op]
    return f"{column_sql} {symbol} {binder.add(_scalar(value))}"


def _scalar(value):
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return value
    if isinstance(value, str) and len(value) <= TEXT_LIMIT:
        return value
    raise ServiceError("need_parameter", "筛选值必须是较短的文本或数字", 422)


def _order(dataset: dict, request: DatasetQuery, selected: list[dict]) -> list[tuple[str, str]]:
    if request.sort:
        ordered = []
        for spec in request.sort[:3]:
            field = _require_field(dataset, spec.field, "排序")
            if field["name"] not in {item["name"] for item in selected}:
                raise ServiceError("need_parameter", "排序字段需要包含在查询字段里", 422)
            ordered.append((field["name"], spec.direction.upper()))
        return ordered
    names = [field["name"] for field in selected]
    if dataset["time_column"] in names:
        return [(dataset["time_column"], "ASC")]
    for key in dataset["keys"]:
        if key in names:
            return [(key, "ASC")]
    return [(selected[0]["name"], "ASC")]


def _select_column(dialect: str, name: str) -> str:
    quoted = quote_ident(name, dialect)
    return f"{quoted} AS {quoted}"


def _attach(engine, catalog, licensed, datasets, relations, dataset, request: DatasetQuery, rows: list[dict]):
    attached: list[dict] = []
    sheets = []
    if not request.attach or not rows:
        return attached, sheets
    for spec in request.attach:
        target = dataset_named(datasets, spec.dataset)
        if target is None:
            raise ServiceError("report_not_purchased", "要补齐的数据集不在已授权目录中", 403)
        relation = next((
            item for item in relations
            if item["left_dataset"] == dataset["id"] and item["right_dataset"] == target["id"] and item["status"] == "published"
        ), None)
        if relation is None:
            raise ServiceError("report_unavailable", "这两张数据集还没有已发布的关联，不能自动拼表。可以分别查询。", 409)
        if not spec.fields:
            raise ServiceError("need_parameter", "补列时请指定字段", 422)
        wanted = [_require_field(target, name, "查询") for name in spec.fields]
        for extra_name in (relation.get("date_column") or "", relation.get("end_column") or ""):
            if extra_name and extra_name not in {field["name"] for field in wanted} and any(field["name"] == extra_name for field in target["fields"]):
                wanted.append(_require_field(target, extra_name, "查询"))
        if any(not field["queryable"] for field in wanted):
            raise ServiceError("report_unavailable", "要补的字段当前不能查询", 409)
        guard_attach(target, relation, request)
        fetch_fields = list(wanted)
        if relation.get("id") == "product_to_shares":
            for extra_name in ("sub_id", "sale_code", "sub_product_name", "main_flag", "valid"):
                if any(field["name"] == extra_name for field in target["fields"]) and extra_name not in {field["name"] for field in fetch_fields}:
                    fetch_fields.append(_require_field(target, extra_name, "查询"))
        source_column = fee_column(target)
        if source_column and source_column not in {field["name"] for field in fetch_fields} and any(field["name"] == source_column for field in target["fields"]):
            fetch_fields.append(_require_field(target, source_column, "查询"))
        left_keys = list(relation.get("left_keys") or [])
        right_keys = list(relation.get("right_keys") or [])
        if not left_keys or len(left_keys) != len(right_keys):
            raise ServiceError("report_unavailable", "这条关联的左右键列数不一致，不能按第一列拼表。", 409)
        keys = []
        seen_keys = set()
        for row in rows:
            join_key = _join_value(row, left_keys)
            if join_key is None or join_key[0] in seen_keys:
                continue
            seen_keys.add(join_key[0])
            keys.append(join_key[1])
        if not keys:
            continue
        related_rows = _fetch_related(engine, target, fetch_fields, right_keys, keys)
        if relation.get("id") == "product_to_shares":
            related_rows = [row for row in related_rows if keep_share_row(row)]
        grouped = _narrow_related(related_rows, right_keys, relation, request.as_of)
        grouped = apply_fee_source(grouped, source_column, request.fee_source)
        if relation.get("id") == "product_to_shares":
            grouped = apply_share_choice(grouped, request)
            stop_if_many_shares(grouped, request)
        handling = relation["many_handling"]
        unique = all(len(group) <= 1 for group in grouped.values())
        if handling in {"attach_column", "effective_on"} and unique:
            placed = []
            for field in wanted:
                column_id = f"{target['id']}::{field['name']}"
                item = {
                    **field,
                    "column_id": column_id,
                    "source_dataset": target["id"],
                    "source_field": field["name"],
                }
                if field["name"] in rows[0] or any(current["name"] == field["name"] for current in attached):
                    item["label"] = f"{field['label']}（{target['name']}）"
                placed.append(item)
                attached.append(item)
            for row in rows:
                join_key = _join_value(row, left_keys)
                group = grouped.get(None if join_key is None else join_key[0], [])
                source = group[0] if group else {}
                for field in placed:
                    row[field["column_id"]] = source.get(field["source_field"], "")
            continue
        sheet_fields = []
        for key in right_keys:
            key_field = _require_field(target, key, "查询")
            if key_field["name"] not in {field["name"] for field in sheet_fields}:
                sheet_fields.append(key_field)
        for field in wanted:
            if field["name"] not in {item["name"] for item in sheet_fields}:
                sheet_fields.append(field)
        sheet_rows = [item for group in grouped.values() for item in group]
        sheet_fields, _sheet_translated = with_labels(engine, catalog, licensed, sheet_fields, sheet_rows)
        _columns, _meta, grid = _grid(sheet_fields, sheet_rows)
        sheets.append({
            "name": target["name"][:31] or "关联明细",
            "dataset": target["id"],
            "columns": _columns,
            "rows": grid,
            "row_count": len(grid),
            "note": relation["note"] or "一对多或未能唯一确定的记录单独列出，没有乘进主表。",
        })
    return attached, sheets


def _date_text(value) -> str:
    if value in (None, ""):
        return ""
    return str(value)[:10]


def _join_value(row: dict, keys: list[str]):
    parts = []
    for key in keys:
        value = row.get(key)
        if value in (None, ""):
            return None
        parts.append(value)
    return tuple(str(part) for part in parts), tuple(parts)


def _narrow_related(rows: list[dict], keys: list[str], relation: dict, as_of: date | None) -> dict:
    grouped: dict = {}
    for item in rows:
        join_key = _join_value(item, keys)
        if join_key is None:
            continue
        grouped.setdefault(join_key[0], []).append(item)
    column = relation.get("date_column") or ""
    period = relation.get("period") or ""
    if not column or not period or as_of is None:
        return grouped
    as_of_text = as_of.isoformat()
    end_column = relation.get("end_column") or ""
    narrowed = {}
    for join_key, group in grouped.items():
        if period == "latest_on_or_before":
            eligible = [item for item in group if _date_text(item.get(column)) and _date_text(item.get(column)) <= as_of_text]
            if not eligible:
                narrowed[join_key] = []
                continue
            latest = max(_date_text(item.get(column)) for item in eligible)
            narrowed[join_key] = [item for item in eligible if _date_text(item.get(column)) == latest]
        elif period == "covering":
            narrowed[join_key] = [
                item for item in group
                if _date_text(item.get(column)) and _date_text(item.get(column)) <= as_of_text
                and (not _date_text(item.get(end_column)) or _date_text(item.get(end_column)) >= as_of_text)
            ]
        else:
            narrowed[join_key] = group
    return narrowed


def _read_export_pages(engine: Engine, sql: str, params: dict) -> tuple[list[dict], bool]:
    """按页取到没有剩余行为止。超过硬上限时明确停止，不把截断样本当成完整结果。"""
    collected = []
    offset = 0
    while True:
        page_params = {**params, "_limit": EXPORT_LIMIT + 1, "_offset": offset}
        with read_connection(engine) as connection:
            chunk = [dict(row._mapping) for row in connection.execute(text(sql), page_params)]
        overflow = len(chunk) > EXPORT_LIMIT
        incoming = EXPORT_LIMIT if overflow else len(chunk)
        if len(collected) + incoming > EXPORT_HARD_CAP:
            raise ServiceError(
                "scope_too_large",
                f"结果超过 {EXPORT_HARD_CAP} 行，已停止，没有把不完整文件当作全量。请缩小日期或筛选。",
                422,
            )
        if not overflow:
            collected.extend(chunk)
            return collected, False
        collected.extend(chunk[:EXPORT_LIMIT])
        offset += EXPORT_LIMIT


def _fetch_related(engine: Engine, dataset: dict, fields: list[dict], keys: list[str], values: list) -> list[dict]:
    found = []
    for start in range(0, len(values), CODE_LIMIT):
        found.extend(_fetch_related_chunk(engine, dataset, fields, keys, values[start:start + CODE_LIMIT]))
    return found


def _fetch_related_chunk(engine: Engine, dataset: dict, fields: list[dict], keys: list[str], values: list) -> list[dict]:
    dialect = dialect_name(engine)
    key_fields = [_require_field(dataset, key, "筛选") for key in keys]
    selected = []
    for field in [*key_fields, *fields]:
        if field["name"] not in {item["name"] for item in selected}:
            selected.append(field)
    binder = _Binder()
    columns = ", ".join(_select_column(dialect, field["name"]) for field in selected)
    if len(keys) == 1:
        holders = ", ".join(binder.add(item[0]) for item in values)
        where = f"{quote_ident(keys[0], dialect)} IN ({holders})"
    else:
        groups = []
        for item in values:
            groups.append("(" + ", ".join(binder.add(part) for part in item) + ")")
        quoted = ", ".join(quote_ident(key, dialect) for key in keys)
        where = f"({quoted}) IN ({', '.join(groups)})"
    tables = dataset["physical_tables"]
    if len(tables) > 12:
        raise ServiceError("need_parameter", "关联涉及的年份分表超过 12 张，请先指定日期", 422)
    branches = []
    for table_name in tables:
        branches.append(
            f"SELECT {columns} FROM {qualified_table(engine, table_name, dataset.get('source_library') or '')} "
            f"WHERE {where}"
        )
    sql = _union(branches)
    with read_connection(engine) as connection:
        return [dict(row._mapping) for row in connection.execute(text(sql), binder.params)]


def _union(branches: list[str]) -> str:
    if len(branches) == 1:
        return branches[0]
    return " UNION ALL ".join(branches)


def _column_key(field: dict) -> str:
    return field.get("column_id") or field["name"]


def _grid(fields: list[dict], records: list[dict]) -> tuple[list[str], list[dict], list[list]]:
    meta = []
    headers = []
    used = set()
    for field in fields:
        label = field["label"] or field["name"]
        header = label if label not in used else f"{label}（{field['name']}）"
        used.add(header)
        headers.append(header)
        meta.append({
            "name": _column_key(field),
            "source_field": field.get("source_field") or field["name"],
            "source_dataset": field.get("source_dataset") or "",
            "label": header,
            "data_type": field["data_type"],
            "unit": field["unit"],
            "status": field["status"],
        })
    rows = [[record.get(_column_key(field), "") for field in fields] for record in records]
    return headers, meta, rows


def _actual_dates(dataset: dict, request: DatasetQuery, records: list[dict]) -> dict:
    values = []
    column = dataset["time_column"]
    if column:
        values = [str(row[column]) for row in records if row.get(column)]
    return {
        "requested_start": request.start.isoformat() if request.start else None,
        "requested_end": request.end.isoformat() if request.end else None,
        "start": min(values) if values else None,
        "end": max(values) if values else None,
    }


def _missing_years(dataset: dict, start: date | None, end: date | None) -> list[int]:
    if not dataset["available_years"] or start is None or end is None:
        return []
    present = set(dataset["available_years"])
    return [year for year in range(start.year, end.year + 1) if year not in present]


def _summary(dataset, request: DatasetQuery, count, actual, truncated, missing_years, sheets, export, translated: bool) -> str:
    parts = [f"{dataset['name']}返回 {count} 行。", f"{dataset['grain']}。"]
    if request.fee_source == "2":
        parts.append("费率用的是现在实际在收的。")
    elif request.fee_source == "1":
        parts.append("费率用的是产品说明书上写的。")
    if request.share_choice == "all":
        parts.append("这几只子产品分开列出，没有合成一条。")
    elif request.share_choice:
        parts.append("已按您选的那只子产品返回。")
    if request.date_scope == "history":
        parts.append("这是全部历史记录。")
    if translated:
        parts.append("代码旁边有中文，原来的代码还留着。")
    if actual["start"] or actual["end"]:
        parts.append(f"结果中的日期是 {actual['start'] or '—'} 至 {actual['end'] or '—'}。")
    if actual["requested_start"] and actual["start"] and actual["requested_start"] != actual["start"]:
        parts.append("起始日使用的是实际有数据的日期。")
    if missing_years:
        parts.append(f"缺少年份：{'、'.join(str(year) for year in missing_years)}。")
    if sheets:
        parts.append(f"另外还有 {len(sheets)} 张明细，没有折进上面这一行。")
    if truncated and export:
        parts.append(f"结果超过 {EXPORT_HARD_CAP} 行，文件不是全量。")
    elif truncated:
        parts.append("这是其中一页，完整结果请导出。")
    parts.append("这里是一条一条的记录，没有做合计或平均。")
    return "".join(parts)


def _notes(dataset, column_meta, actual, revision, missing_years, sheets) -> list[tuple[str, str]]:
    notes = [
        ("数据集", dataset["name"]),
        ("来源库", dataset["source_library"]),
        ("粒度", dataset["grain"]),
        ("字典版本", dataset["dictionary_version"] or str(revision)),
        ("目录修订", str(revision)),
        ("实际开始", actual["start"] or ""),
        ("实际结束", actual["end"] or ""),
        ("物理表", "、".join(dataset["physical_tables"])),
    ]
    if missing_years:
        notes.append(("缺少年份", "、".join(str(year) for year in missing_years)))
    for column in column_meta:
        notes.append((f"列.{column['label']}.类型", column["data_type"] or ""))
        notes.append((f"列.{column['label']}.单位", column["unit"] or ""))
        notes.append((f"列.{column['label']}.状态", column["status"] or ""))
    for sheet in sheets:
        notes.append((f"关联表.{sheet['name']}", sheet["note"]))
    return notes
