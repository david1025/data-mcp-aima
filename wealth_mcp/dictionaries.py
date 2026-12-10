"""把常量表和固定枚举译成中文，原码保留在旁边。"""

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .business import read_connection
from .clarify import code_text
from .sources import qualified_table

CONSTANT_DICT = "lh_dc_wealth_constant_dict"

DICT_TYPE_BY_FIELD = {
    "raising_type": "raising_type",
    "open_type": "open_type",
    "raising_currency": "currency",
    "product_raising_currency": "currency",
    "investment_type": "investment_type",
    "actual_raising_statement": "actual_raising_statement",
    "operation_mode": "operation_mode",
    "operate_mode": "operation_mode",
    "risk_level": "risk_level",
    "internal_rating": "internal_rating",
    "term_type": "term_type",
    "customer_type": "customer_type",
    "benchmark_form": "benchmark_form",
    "official_benchmark_form": "benchmark_form",
    "currency": "currency",
    "product_status": "product_status",
    "raising_mode": "raising_type",
}

LOCAL_LABELS = {
    "source_type": {"1": "产品说明书上写的费率", "2": "现在实际在收的费率"},
    "floating_commision_source": {"1": "产品说明书上写的费率", "2": "现在实际在收的费率"},
    "is_net_worth_type": {"1": "是", "0": "否"},
    "is_test": {"1": "是", "0": "否"},
    "is_multi_share": {"1": "是", "0": "否"},
}


def with_labels(engine, catalog, licensed: set[str] | None, fields: list[dict], records: list[dict]) -> tuple[list[dict], bool]:
    """在命中的码值后面插入中文列。没有字典来源的字段保持原样。"""
    cache: dict[str, dict[str, str] | None] = {}
    expanded = []
    translated = False
    for field in fields:
        expanded.append(field)
        source_name = field.get("source_field") or field["name"]
        if source_name.endswith("_label"):
            continue
        labels = _labels_for(engine, catalog, licensed, source_name, cache)
        if not labels:
            continue
        record_key = field.get("column_id") or field["name"]
        label_key = f"{record_key}__label"
        for record in records:
            raw = record.get(record_key, "")
            record[label_key] = "" if raw in (None, "") else labels.get(code_text(raw), "")
        title = field.get("label") or source_name
        expanded.append({
            **field,
            "name": f"{source_name}_label",
            "column_id": label_key,
            "source_field": f"{source_name}_label",
            "label": f"{title}中文",
            "data_type": "varchar",
            "unit": "",
            "status": "字典中文",
        })
        translated = True
    return expanded, translated


def _labels_for(engine, catalog, licensed: set[str] | None, field_name: str, cache: dict) -> dict[str, str] | None:
    if field_name in LOCAL_LABELS:
        return LOCAL_LABELS[field_name]
    dict_type = DICT_TYPE_BY_FIELD.get(field_name)
    if not dict_type:
        return None
    if dict_type not in cache:
        cache[dict_type] = _load(engine, catalog, licensed, dict_type)
    return cache[dict_type]


def _load(engine, catalog, licensed: set[str] | None, dict_type: str) -> dict[str, str] | None:
    table = next((item for item in catalog.tables if item.name == CONSTANT_DICT), None)
    if table is None or (licensed is not None and CONSTANT_DICT not in licensed):
        return None
    names = {field.name for field in table.fields}
    if names and not {"dict_type", "dict_value", "dict_label"} <= names:
        return None
    where = "dict_type = :dtype"
    if not names or "valid" in names:
        where += " AND (valid = 1 OR valid IS NULL)"
    statement = text(
        f"SELECT dict_value, dict_label FROM {qualified_table(engine, CONSTANT_DICT, table.database_name)} WHERE {where}"
    )
    try:
        with read_connection(engine) as connection:
            rows = connection.execute(statement, {"dtype": dict_type})
            found = {}
            for row in rows:
                label = "" if row.dict_label is None else str(row.dict_label).strip()
                if label:
                    found[code_text(row.dict_value)] = label
            return found
    except SQLAlchemyError:
        return None
