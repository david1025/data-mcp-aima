"""逻辑数据集、字段目录检索和覆盖统计。

字典模板、客户实表和业务主题是三层不同的东西。一个年份区间在字典里只算一条；
查询落到已授权的物理分表。字段能不能查明细、筛选、分组或聚合分开登记。
"""

from .catalog import CatalogBody, TableDoc, YEAR_ONE, inherit_templates, table_storage, year_prefix

SOURCE_LIBRARIES = (
    "基础数据库",
    "指标计算数据库",
    "评价数据库",
    "APP数据库",
    "特色数据库",
    "深度统计数据库",
    "基础文件数据库",
)

DEEP_THEMES = ("产品基本信息", "净值", "标准窗口收益", "开放及到期条款")

THEME_HINTS = (
    ("产品基本信息", ("产品名称", "登记编码", "销售代码", "份额名称", "产品代码", "sub_product", "product_code", "sale_code")),
    ("净值", ("净值", "万份收益", "net_worth", "累计净值")),
    ("现金管理", ("万份收益", "七日年化", "七天年化")),
    ("标准窗口收益", ("年化", "区间收益", "收益率", "return", "benchmark")),
    ("开放及到期条款", ("开放", "到期", "申购", "赎回", "募集", "封闭", "raising", "end_date")),
    ("产品费用", ("费率", "费用", "销售服务费", "管理费", "托管费")),
    ("产品系列", ("产品系列", "系列名称")),
    ("持仓资产", ("底层资产", "前十大", "持仓资产", "穿透")),
    ("机构", ("托管机构", "管理机构", "代销机构")),
    ("评价", ("评价", "评级", "rating")),
    ("指数", ("指数",)),
    ("货架", ("货架", "在售")),
)

ROLE_ENTITY = {
    "product": "parent_product",
    "share": "business_share",
    "nav": "sub_id",
    "disclosed_return": "sub_id",
    "evaluation": "sub_id",
}

ROLE_GRAIN = {
    "product": "一行是一只产品",
    "share": "一行是一只子产品",
    "nav": "一行是一只子产品在某一天公布的净值",
    "disclosed_return": "一行是一只子产品在某一天公布的收益",
    "evaluation": "一行是一只子产品的一条评价",
    "other": "一行是一条记录",
}

# 爱玛周报首批做深的字段。其余可查字段仍可取数，但不算已验证分析。
VERIFIED_FIELDS = {
    "product": {"product_code", "product_id", "first_raising_start_date", "actual_end_date", "actual_raising_statement"},
    "share": {"sub_id", "product_id", "sale_code", "sub_product_name", "main_flag"},
    "nav": {"sub_id", "net_worth_date", "is_initial", "net_worth", "accumulated_net", "revenue_per_10k_share", "yield_7d"},
    "disclosed_return": {
        "sub_id", "calculate_date", "month_annualized_simple_return",
        "month_annualized_simple_return_benchmark_lower",
    },
}

PHASE1_OPERATIONS = ("select", "filter", "sort", "page", "export", "summarize")
SEARCH_LIMIT = 20


def aima_weekly() -> dict:
    fields = []
    for role, names in VERIFIED_FIELDS.items():
        for name in sorted(names):
            fields.append({"role": role, "field": name, "theme": _theme_for_verified(role, name)})
    return {
        "id": "aima_weekly",
        "name": "爱玛周报",
        "customer_inputs": [
            {"name": "sale_code", "label": "销售代码"},
            {"name": "product_code", "label": "登记编码"},
        ],
        "themes": list(DEEP_THEMES),
        "fields": fields,
        "calculations": [
            {"id": "nav_return", "windows": [30, 90, 365], "label": "标准窗口收益", "source": "已发布的净值公式"},
        ],
        "output": {
            "sheets": ["清单", "说明"],
            "note": "新增已接入字段时只改字段清单。一对多明细单独放工作表，避免把金额放大。",
        },
    }


def _theme_for_verified(role: str, name: str) -> str:
    if role == "nav" or name in {"revenue_per_10k_share", "yield_7d"}:
        return "净值"
    if role == "disclosed_return" or name in {
        "month_annualized_simple_return", "benchmark_lower", "month_annualized_simple_return_benchmark_lower",
    }:
        return "标准窗口收益"
    if name in {"first_raising_start_date", "actual_end_date", "actual_raising_statement"}:
        return "开放及到期条款"
    return "产品基本信息"


def _text_of(table: TableDoc) -> str:
    parts = [table.business_name, table.description, table.comment, table.database_name, *table.themes, *table.aliases]
    for field in table.fields:
        parts.extend((field.name, field.label, field.description, field.remark, field.entity_key))
    return "\n".join(part for part in parts if part).lower()


def themes_for(table: TableDoc) -> list[str]:
    found = list(table.themes)
    blob = _text_of(table)
    for theme, hints in THEME_HINTS:
        if theme in found:
            continue
        if any(hint.lower() in blob for hint in hints):
            found.append(theme)
    if table.role in {"product", "share"} and "产品基本信息" not in found:
        found.append("产品基本信息")
    if table.role == "nav" and "净值" not in found:
        found.append("净值")
    if table.role == "disclosed_return" and "标准窗口收益" not in found:
        found.append("标准窗口收益")
    return found


def _field_view(table: TableDoc, field, *, template: TableDoc | None) -> dict:
    verified = field.name in VERIFIED_FIELDS.get(table.role, set()) and field.queryable and not field.missing
    return {
        "name": field.name,
        "label": field.label or field.description or field.name,
        "description": field.description,
        "remark": field.remark,
        "data_type": field.data_type,
        "unit": field.unit,
        "key_flag": field.key_flag,
        "entity_key": field.entity_key,
        "queryable": field.queryable and not field.missing,
        "filterable": field.filterable and field.queryable and not field.missing,
        "groupable": field.groupable and field.queryable and not field.missing,
        "aggregations": list(field.aggregations) or (["sum"] if field.name in SUM_WITHIN_ONE_DATE else []),
        "missing": field.missing,
        "status": _operational_status(table, field, verified),
        "dictionary_version": table.dictionary_version or (template.dictionary_version if template else ""),
    }


def _operational_status(table: TableDoc, field, verified: bool) -> str:
    if field.missing:
        return "字段缺失"
    if not field.queryable:
        return "未同步"
    if verified:
        return "已验证分析"
    return "可查明细"


def build_datasets(catalog: CatalogBody, licensed: set[str] | None) -> list[dict]:
    inherit_templates(catalog)
    grouped: dict[str, list[TableDoc]] = {}
    for table in catalog.tables:
        if table.storage_kind == "year_template":
            continue
        if licensed is not None and table.name not in licensed:
            continue
        if table_storage(table.name) == "year_partition":
            key = f"series:{year_prefix(table.name)}"
        else:
            key = f"table:{table.name}"
        grouped.setdefault(key, []).append(table)
    datasets = []
    for key, tables in grouped.items():
        tables = sorted(tables, key=lambda item: item.name)
        primary = tables[0]
        template = next((item for item in catalog.tables if item.name == primary.template_name), None)
        datasets.append(_dataset(catalog, key, tables, template))
    return sorted(datasets, key=lambda item: (item["source_library"], item["name"], item["id"]))


def _dataset(catalog: CatalogBody, dataset_id: str, tables: list[TableDoc], template: TableDoc | None) -> dict:
    primary = tables[0]
    source = template or primary
    field_map: dict[str, dict] = {}
    for table in tables:
        for field in table.fields:
            view = _field_view(table, field, template=template)
            current = field_map.get(field.name)
            if current is None:
                field_map[field.name] = view
                continue
            current["queryable"] = current["queryable"] and view["queryable"]
            current["filterable"] = current["filterable"] and view["filterable"]
            current["groupable"] = current["groupable"] and view["groupable"]
            if not current["queryable"]:
                current["status"] = "字段缺失" if "字段缺失" in {current["status"], view["status"]} else "未同步"
    years = []
    for table in tables:
        match = YEAR_ONE.match(table.name)
        if match:
            years.append(int(match.group("year")))
    themes = []
    for table in tables:
        for theme in themes_for(table):
            if theme not in themes:
                themes.append(theme)
    entity = primary.entity or _entity_for(primary, template) or ROLE_ENTITY.get(primary.role, "")
    grain = primary.grain or ROLE_GRAIN.get(primary.role, ROLE_GRAIN["other"])
    if primary.storage_kind == "latest":
        grain = "这是最新的一条。" + grain
    elif primary.storage_kind == "history":
        grain = "这是历史记录里的一条。" + grain
    elif primary.storage_kind == "supplement":
        grain = "这是补充记录里的一条。" + grain
    keys = list(source.keys or primary.keys)
    return {
        "id": dataset_id,
        "name": source.business_name or primary.business_name or primary.name,
        "role": primary.role,
        "source_library": source.database_name or primary.database_name or "未分类",
        "storage_kind": primary.storage_kind if len(tables) == 1 else "year_partition",
        "template_name": primary.template_name,
        "physical_tables": [table.name for table in tables],
        "themes": themes,
        "aliases": list(dict.fromkeys([*primary.aliases, *(template.aliases if template else [])])),
        "grain": grain,
        "keys": keys,
        "time_column": primary.time_column,
        "entity": entity,
        "available_years": sorted(set(years)),
        "dictionary_version": catalog.dictionary_version or primary.dictionary_version,
        "fields": sorted(field_map.values(), key=lambda item: item["name"]),
        "operations": list(PHASE1_OPERATIONS),
        "reserved_operations": [],
    }


def _entity_for(primary: TableDoc, template: TableDoc | None) -> str:
    names = [primary.name]
    if template is not None:
        names.append(template.name)
    for name in names:
        base = year_prefix(name)
        if base.startswith("customer_"):
            return "holding_batch"
        if base == "lh_dc_wealth_org" or base.startswith("lh_dc_wealth_org_"):
            return "institution"
        if "index" in base:
            return "index"
        if base.startswith("lh_dc_wealth_app_"):
            return "shelf"
    return ""


SUM_WITHIN_ONE_DATE = {"asset_value", "asset_cost", "principal", "market_value"}


def dataset_named(datasets: list[dict], name: str) -> dict | None:
    return next((item for item in datasets if item["id"] == name or name in item["physical_tables"] or item["template_name"] == name), None)


def published_relations(catalog: CatalogBody, datasets: list[dict]) -> list[dict]:
    by_role: dict[str, dict] = {}
    for dataset in datasets:
        by_role.setdefault(dataset["role"], dataset)
    relations = []
    for item in catalog.relations:
        if item.status != "published":
            continue
        relations.append(item.model_dump(mode="json"))
    from .relations import phase2_relations
    relations.extend(phase2_relations(datasets))
    product = by_role.get("product")
    share = by_role.get("share")
    if product and share and _has_field(product, "product_id") and _has_field(share, "product_id"):
        relations.append({
            "id": "share_to_product",
            "left_dataset": share["id"],
            "right_dataset": product["id"],
            "left_keys": ["product_id"],
            "right_keys": ["product_id"],
            "grain": "业务份额对应一只母产品",
            "date_condition": "",
            "cardinality": "many_to_one",
            "many_handling": "attach_column",
            "status": "published",
            "note": "沿产品主键补母产品字段。",
        })
        relations.append({
            "id": "product_to_shares",
            "left_dataset": product["id"],
            "right_dataset": share["id"],
            "left_keys": ["product_id"],
            "right_keys": ["product_id"],
            "grain": "一只母产品对应多只份额",
            "date_condition": "",
            "cardinality": "one_to_many",
            "many_handling": "separate_sheet",
            "status": "published",
            "note": "份额明细单独成表，不并入母产品行。",
        })
    return relations


def candidate_relations(datasets: list[dict], published: list[dict]) -> list[dict]:
    buckets: dict[str, list[tuple[dict, dict]]] = {}
    for dataset in datasets:
        for field in dataset["fields"]:
            if field["entity_key"]:
                buckets.setdefault(field["entity_key"], []).append((dataset, field))
    published_pairs = {(item["left_dataset"], item["right_dataset"]) for item in published}
    found = []
    for key, items in buckets.items():
        seen = []
        for dataset, field in items:
            if any(dataset["id"] == current["id"] for current in seen):
                continue
            seen.append(dataset)
        if len(seen) < 2:
            continue
        left, right = seen[0], seen[1]
        if (left["id"], right["id"]) in published_pairs:
            continue
        found.append({
            "id": f"candidate:{key}:{left['id']}:{right['id']}",
            "left_dataset": left["id"],
            "right_dataset": right["id"],
            "left_keys": [key] if _has_field(left, key) else [],
            "right_keys": [key] if _has_field(right, key) else [],
            "cardinality": "one_to_many",
            "many_handling": "separate_sheet",
            "status": "candidate",
            "note": "由字段关联键生成，尚未核对，不会自动拼表。",
        })
        if len(found) >= 30:
            break
    return found


def _has_field(dataset: dict, name: str) -> bool:
    return any(field["name"] == name for field in dataset["fields"])


def visible_datasets(datasets: list[dict], packages: set[str] | None) -> list[dict]:
    """客户持仓、流水、限额和预算只对购买了客户数据包的调用方可见。"""
    allowed = packages or set()
    if "customer" in allowed:
        return datasets
    return [item for item in datasets if item.get("entity") != "holding_batch"]


def search_catalog(catalog: CatalogBody, query: str, licensed: set[str] | None, *, limit: int = SEARCH_LIMIT, packages: set[str] | None = None) -> dict:
    text = query.strip()
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    if not text:
        return {
            "query": "",
            "matches": [],
            "themes": _theme_counts(datasets),
            "libraries": _library_counts(datasets),
            "hint": "请给出中文业务词、别名、字段名或主题。",
        }
    needle = text.lower()
    scored = []
    for dataset in datasets:
        for field in dataset["fields"]:
            if field["status"] == "未授权":
                continue
            score = _score(dataset, field, needle)
            if score is None:
                continue
            scored.append((score, dataset, field))
    scored.sort(key=lambda item: (item[0], item[1]["name"], item[2]["name"]))
    matches = [_match(dataset, field, text) for _score_value, dataset, field in scored[:limit]]
    return {
        "query": text,
        "matches": matches,
        "truncated": len(scored) > limit,
        "match_count": len(scored),
        "difference": _difference(matches),
    }


def _score(dataset: dict, field: dict, needle: str) -> int | None:
    name = field["name"].lower()
    label = (field["label"] or "").lower()
    description = (field["description"] or "").lower()
    remark = (field["remark"] or "").lower()
    themes = [theme.lower() for theme in dataset["themes"]]
    aliases = [alias.lower() for alias in dataset["aliases"]]
    library = dataset["source_library"].lower()
    dataset_name = dataset["name"].lower()
    if needle == name or needle == label:
        return 0
    if needle in themes or needle in aliases:
        return 1
    if needle in description or needle in dataset_name:
        return 2
    if needle in remark or needle in library or needle in name or needle in label:
        return 3
    if any(needle in theme or theme in needle for theme in themes):
        return 4
    return None


def _match(dataset: dict, field: dict, query: str) -> dict:
    return {
        "dataset_id": dataset["id"],
        "dataset_name": dataset["name"],
        "source_library": dataset["source_library"],
        "themes": dataset["themes"],
        "table": dataset["physical_tables"][0] if len(dataset["physical_tables"]) == 1 else dataset["template_name"] or dataset["id"],
        "physical_tables": dataset["physical_tables"],
        "field": field["name"],
        "label": field["label"],
        "description": field["description"],
        "remark": field["remark"],
        "unit": field["unit"],
        "status": field["status"],
        "capabilities": {
            "queryable": field["queryable"],
            "filterable": field["filterable"],
            "groupable": field["groupable"],
            "aggregations": field["aggregations"],
        },
        "note": _match_note(dataset, field, query),
    }


def _match_note(dataset: dict, field: dict, query: str) -> str:
    place = f"{dataset['source_library']} / {dataset['name']}"
    if field["status"] == "未同步":
        return f"{place}。字段已登记，实表尚未同步，当前不能取数。"
    if field["status"] == "字段缺失":
        return f"{place}。字典有这个字段，实表中已缺失。"
    if field["aggregations"]:
        return f"{place}。可以查明细。已登记聚合：{'、'.join(field['aggregations'])}。跨期合计和一对多放大不会在汇总里自动发生。"
    return f"{place}。可以查明细。与「{query}」相关，不代表可以求和或直接拼到另一张明细上。"


def _difference(matches: list[dict]) -> str:
    if len(matches) < 2:
        return ""
    pieces = [f"{item['label'] or item['field']}（{item['dataset_name']}）" for item in matches[:6]]
    return "这些字段都接近检索词，含义和所属数据集不同：" + "、".join(pieces)


def _theme_counts(datasets: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for dataset in datasets:
        for theme in dataset["themes"]:
            counts[theme] = counts.get(theme, 0) + 1
    return [{"theme": theme, "datasets": count} for theme, count in sorted(counts.items())]


def _library_counts(datasets: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for dataset in datasets:
        counts[dataset["source_library"]] = counts.get(dataset["source_library"], 0) + 1
    ordered = [name for name in SOURCE_LIBRARIES if name in counts]
    ordered.extend(name for name in counts if name not in ordered)
    return [{"library": name, "datasets": counts[name]} for name in ordered]


def describe_dataset(catalog: CatalogBody, dataset_id: str, licensed: set[str] | None, packages: set[str] | None = None) -> dict:
    datasets = visible_datasets(build_datasets(catalog, licensed), packages)
    dataset = dataset_named(datasets, dataset_id)
    if dataset is None:
        return {}
    relations = published_relations(catalog, datasets)
    related = [item for item in relations if item["left_dataset"] == dataset["id"]]
    return {
        **dataset,
        "related": related,
        "candidates": [item for item in candidate_relations(datasets, relations) if item["left_dataset"] == dataset["id"]],
        "analysis_note": "可以选列、筛选、排序、分页、导出，并对已登记聚合方式做汇总。跨期和一对多不会自动相加。",
    }


def coverage_report(catalog: CatalogBody, licensed: set[str]) -> dict:
    inherit_templates(catalog)
    partitions: dict[str, list[TableDoc]] = {}
    for table in catalog.tables:
        if table.storage_kind == "year_partition" and table.template_name:
            partitions.setdefault(table.template_name, []).append(table)
    definitions = []
    visible = []
    by_library: dict[str, dict[str, int]] = {}

    def add(table: TableDoc, field, status: str, *, count: bool) -> None:
        library = table.database_name or "未分类"
        record = {
            "table": table.name,
            "field": field.name,
            "label": field.label or field.description or field.name,
            "library": library,
            "status": status,
            "filterable": field.filterable and status in {"可查明细", "已验证分析"},
            "groupable": field.groupable and status in {"可查明细", "已验证分析"},
            "aggregations": list(field.aggregations),
        }
        visible.append(record)
        if not count:
            return
        bucket = by_library.setdefault(library, {"dictionary_fields": 0, "queryable_fields": 0})
        bucket["dictionary_fields"] += 1
        if status in {"可查明细", "已验证分析"}:
            bucket["queryable_fields"] += 1
        definitions.append(record)

    for table in catalog.tables:
        if table.storage_kind == "year_partition" and table.template_name:
            for field in table.fields:
                add(table, field, _field_coverage_status(table, field, table.name in licensed), count=False)
            continue
        if table.storage_kind == "year_template":
            children = [item for item in partitions.get(table.name, []) if item.name in licensed]
            for field in table.fields:
                if not children:
                    add(table, field, "未授权", count=True)
                    continue
                states = []
                for child in children:
                    match = next((item for item in child.fields if item.name == field.name), None)
                    states.append(match)
                if all(item is not None and item.queryable and not item.missing for item in states):
                    verified = field.name in VERIFIED_FIELDS.get(table.role, set())
                    add(table, field, "已验证分析" if verified else "可查明细", count=True)
                elif any(item is None or item.missing for item in states):
                    add(table, field, "字段缺失", count=True)
                else:
                    add(table, field, "未同步", count=True)
            continue
        for field in table.fields:
            add(table, field, _field_coverage_status(table, field, table.name in licensed), count=True)

    counts: dict[str, int] = {}
    rows = definitions
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    queryable = counts.get("可查明细", 0) + counts.get("已验证分析", 0)
    matched = queryable + counts.get("未同步", 0)
    purchased = matched + counts.get("字段缺失", 0)
    verified = counts.get("已验证分析", 0)
    analysis_denominator = sum(1 for row in rows if row["status"] != "未授权" and _row_is_weekly_target(catalog, row))
    libraries = []
    for name in list(SOURCE_LIBRARIES) + [name for name in by_library if name not in SOURCE_LIBRARIES]:
        if name in by_library:
            libraries.append({"library": name, **by_library[name]})
    return {
        "dictionary_tables": len(catalog.tables),
        "dictionary_fields": len(rows),
        "dictionary_version": catalog.dictionary_version,
        "purchased_fields": purchased,
        "matched_fields": matched,
        "queryable_fields": queryable,
        "verified_fields": verified,
        "field_coverage": {"numerator": queryable, "denominator": purchased},
        "analysis_coverage": {"numerator": verified, "denominator": analysis_denominator},
        "gaps": {
            "unauthorized": counts.get("未授权", 0),
            "unsynced": counts.get("未同步", 0),
            "missing": counts.get("字段缺失", 0),
        },
        "by_library": libraries,
        "deep_themes": list(DEEP_THEMES),
        "fields": visible,
    }


def _field_coverage_status(table: TableDoc, field, licensed_table: bool) -> str:
    if not licensed_table:
        return "未授权"
    if field.missing:
        return "字段缺失"
    if not field.queryable:
        return "未同步"
    if field.name in VERIFIED_FIELDS.get(table.role, set()):
        return "已验证分析"
    return "可查明细"


def _row_is_weekly_target(catalog: CatalogBody, row: dict) -> bool:
    table = next((item for item in catalog.tables if item.name == row["table"]), None)
    if table is None:
        return False
    return row["field"] in VERIFIED_FIELDS.get(table.role, set())
