"""字典、绑定、口径和公式的草稿与发布。"""

import csv
import io
import re
from datetime import date
from zipfile import BadZipFile, ZipFile

from openpyxl.utils.exceptions import InvalidFileException
from pydantic import BaseModel, Field, field_validator, model_validator

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TABLE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:_\d{4}[~-]\d{4})?$")
ROLES = {"product", "share", "nav", "disclosed_return", "evaluation", "other"}

LABELS = {
    "product_id": "产品ID",
    "product_code": "登记编码",
    "sub_id": "份额ID",
    "sub_product_name": "份额名称",
    "main_flag": "主份额标志",
    "sale_code": "销售代码",
    "net_worth_date": "净值日期",
    "net_worth": "单位净值",
    "accumulated_net": "累计净值",
    "is_initial": "是否初始净值",
    "calculate_date": "计算日",
    "month_annualized_simple_return": "近一个月单利年化",
    "benchmark_lower": "业绩基准下限",
    "month_annualized_simple_return_benchmark_lower": "近一个月业绩基准下限",
    "yield_7d": "七日年化",
    "revenue_per_10k_share": "万份收益",
    "comp_tier1": "综合一级分档",
    "valid": "有效标志",
    "agency": "评价机构",
    "evaluated_on": "评价日",
    "subject_id": "评价对象",
    "rating": "评价等级",
}

NAV_RETURN_TEXT = (
    "区间收益率 = (期末累计净值 - 期初累计净值) / 期初单位净值。"
    "年化收益率 = 区间收益率 / 天数 × 365 × 100。"
    "天数 = 期末披露日减期初披露日，再加上期初那条净值的原始 is_initial。"
    "is_initial 只使用库内原始值。当天没有披露时采用区间内第一笔和最后一笔实际披露，并写明实际日期。"
)
DRAWDOWN_TEXT = (
    "最大回撤使用累计净值，按实际披露日排序后的峰值回撤，不补非披露日，不使用单位净值。"
    "结果是比例，下跌为负数，并给出峰值日和谷值日。同一天出现无法归并的多条净值时，该份额为无法计算。"
)


class Partition(BaseModel):
    series: str
    start: date
    end: date

    @field_validator("series")
    @classmethod
    def series_ok(cls, value: str) -> str:
        if not IDENTIFIER.match(value):
            raise ValueError("分表系列名称无效")
        return value

    @field_validator("end")
    @classmethod
    def end_after_start(cls, value: date, info):
        start = info.data.get("start")
        if start is not None and value <= start:
            raise ValueError("分表结束日必须晚于开始日")
        return value


AGGREGATIONS = {"sum", "avg", "min", "max", "count"}
STORAGE_KINDS = {"plain", "year_template", "year_partition", "latest", "history", "supplement"}
ENTITIES = {"", "parent_product", "business_share", "sub_id", "institution", "index", "shelf", "holding_batch"}
YEAR_SPAN = re.compile(r"^(?P<prefix>.+)_(?P<start>\d{4})(?P<sep>[~-])(?P<end>\d{4})$")
YEAR_ONE = re.compile(r"^(?P<prefix>.+)_(?P<year>\d{4})$")
TIME_CANDIDATES = (
    "net_worth_date", "calculate_date", "rank_date", "capture_date", "statistics_date",
    "stat_date", "data_date", "trade_date", "nav_date", "report_date", "fee_date",
    "asset_date", "benchmark_date", "benchmark_start_date", "execute_date", "risk_start_date",
    "initial_net_worth_date", "revenue_end_date", "revenue_start_date", "subscription_start_date",
    "floating_charge_date", "consignment_start_date", "as_of",
)


class FieldDoc(BaseModel):
    name: str
    data_type: str = "varchar"
    comment: str = ""
    label: str = ""
    description: str = ""
    entity_key: str = ""
    key_flag: str = ""
    remark: str = ""
    unit: str = ""
    queryable: bool = True
    filterable: bool = False
    groupable: bool = False
    aggregations: list[str] = Field(default_factory=list)
    missing: bool = False

    @model_validator(mode="before")
    @classmethod
    def fill_filterable(cls, value):
        if isinstance(value, dict) and "filterable" not in value:
            value = dict(value)
            value["filterable"] = bool(value.get("queryable", True)) and not bool(value.get("missing", False))
        return value

    @field_validator("name")
    @classmethod
    def name_ok(cls, value: str) -> str:
        if not IDENTIFIER.match(value):
            raise ValueError(f"字段名无效：{value}")
        return value

    @field_validator("key_flag")
    @classmethod
    def key_flag_ok(cls, value: str) -> str:
        if value not in {"", "PRI", "MUL", "UNI"}:
            raise ValueError(f"主键设置无效：{value}")
        return value

    @field_validator("aggregations")
    @classmethod
    def aggregations_ok(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            if item not in AGGREGATIONS:
                raise ValueError(f"聚合方式无效：{item}")
            if item not in cleaned:
                cleaned.append(item)
        return cleaned


class TableDoc(BaseModel):
    name: str
    role: str = "other"
    comment: str = ""
    business_name: str = ""
    database_name: str = ""
    description: str = ""
    grain: str = ""
    keys: list[str] = Field(default_factory=list)
    time_column: str | None = None
    partition: Partition | None = None
    storage_kind: str = "plain"
    template_name: str = ""
    themes: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    entity: str = ""
    dictionary_version: str = ""
    fields: list[FieldDoc] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def table_ok(cls, value: str) -> str:
        if not TABLE_NAME.match(value):
            raise ValueError(f"表名无效：{value}")
        return value

    @field_validator("role")
    @classmethod
    def role_ok(cls, value: str) -> str:
        if value not in ROLES:
            raise ValueError(f"未知表角色：{value}")
        return value

    @field_validator("storage_kind")
    @classmethod
    def storage_ok(cls, value: str) -> str:
        if value not in STORAGE_KINDS:
            raise ValueError(f"表形态无效：{value}")
        return value

    @field_validator("entity")
    @classmethod
    def entity_ok(cls, value: str) -> str:
        if value not in ENTITIES:
            raise ValueError(f"实体类型无效：{value}")
        return value


class RuleDoc(BaseModel):
    id: str
    name: str
    kind: str
    version: int = 1
    enabled: bool = True
    summary: str

    @field_validator("kind")
    @classmethod
    def kind_ok(cls, value: str) -> str:
        if value not in {"fixed", "named"}:
            raise ValueError("口径类型无效")
        return value


class Binding(BaseModel):
    table: str
    columns: dict[str, str] = Field(default_factory=dict)
    literals: dict[str, str] = Field(default_factory=dict)

    @field_validator("literals")
    @classmethod
    def literals_ok(cls, value: dict[str, str]) -> dict[str, str]:
        cleaned = {}
        for key, text in value.items():
            if not IDENTIFIER.match(key):
                raise ValueError(f"固定值字段无效：{key}")
            if not text or len(text) > 40 or any(ord(char) < 32 for char in text):
                raise ValueError(f"固定值无效：{key}")
            cleaned[key] = text
        return cleaned


class FormulaDoc(BaseModel):
    status: str = "draft"
    version: int = 1
    definition: str

    @field_validator("status")
    @classmethod
    def status_ok(cls, value: str) -> str:
        if value not in {"draft", "published"}:
            raise ValueError("公式状态无效")
        return value


class RelationDoc(BaseModel):
    id: str
    left_dataset: str
    right_dataset: str
    left_keys: list[str] = Field(default_factory=list)
    right_keys: list[str] = Field(default_factory=list)
    grain: str = ""
    date_condition: str = ""
    cardinality: str = "one_to_many"
    many_handling: str = "separate_sheet"
    status: str = "candidate"
    note: str = ""

    @field_validator("cardinality")
    @classmethod
    def cardinality_ok(cls, value: str) -> str:
        if value not in {"one_to_one", "many_to_one", "one_to_many"}:
            raise ValueError("关联基数无效")
        return value

    @field_validator("many_handling")
    @classmethod
    def handling_ok(cls, value: str) -> str:
        if value not in {"attach_column", "list_matches", "separate_sheet"}:
            raise ValueError("一对多处理方式无效")
        return value

    @field_validator("status")
    @classmethod
    def relation_status_ok(cls, value: str) -> str:
        if value not in {"candidate", "published"}:
            raise ValueError("关联状态无效")
        return value


class CatalogBody(BaseModel):
    tables: list[TableDoc] = Field(default_factory=list)
    rules: list[RuleDoc] = Field(default_factory=list)
    bindings: dict[str, Binding] = Field(default_factory=dict)
    formulas: dict[str, FormulaDoc] = Field(default_factory=dict)
    relations: list[RelationDoc] = Field(default_factory=list)
    unauthorized_tables: list[str] = Field(default_factory=list)
    dictionary_version: str = ""


def empty_catalog() -> dict:
    return CatalogBody(
        formulas={
            "nav_return": FormulaDoc(status="published", version=1, definition=NAV_RETURN_TEXT),
            "max_drawdown": FormulaDoc(status="draft", version=1, definition=DRAWDOWN_TEXT),
        },
        rules=[
            RuleDoc(id="main-share", name="主份额", kind="fixed", version=1, enabled=True, summary="main_flag = 1"),
            RuleDoc(id="valid-row", name="有效记录", kind="fixed", version=1, enabled=True, summary="valid = 1"),
        ],
    ).model_dump(mode="json")


def parse_catalog(body: dict) -> CatalogBody:
    return CatalogBody.model_validate(body)


def quote_ident(name: str, dialect: str) -> str:
    if not IDENTIFIER.match(name):
        raise ValueError(f"标识符无效：{name}")
    if dialect == "mysql":
        return f"`{name}`"
    return f'"{name}"'


def _year_suffix(name: str, prefix: str) -> int | None:
    if not name.startswith(prefix):
        return None
    suffix = name[len(prefix):]
    if len(suffix) == 4 and suffix.isdigit():
        return int(suffix)
    return None


def infer_partition(name: str):
    for prefix in ("lh_dc_wealth_product_net_worth_history_", "product_net_worth_history_"):
        year = _year_suffix(name, prefix)
        if year is not None:
            return "nav", Partition(series="nav", start=date(year, 1, 1), end=date(year + 1, 1, 1))
    # return2 是另一张表，不能并进披露收益率，否则缺 month_annualized_simple_return 时整组报表失效。
    for prefix in ("lh_dc_wealth_annualized_simple_return_", "annualized_simple_return_"):
        year = _year_suffix(name, prefix)
        if year is not None:
            return "disclosed_return", Partition(series="disclosed_return", start=date(year, 1, 1), end=date(year + 1, 1, 1))
    for prefix in ("lh_dc_wealth_product_sub_balance_", "lh_dc_wealth_product_balance_"):
        year = _year_suffix(name, prefix)
        if year is not None:
            start = date(1900, 1, 1) if year == 2019 else date(year, 1, 1)
            return "other", Partition(series=prefix[:-1], start=start, end=date(year + 1, 1, 1))
    if name == "lh_dc_wealth_product":
        return "product", None
    if name == "lh_dc_wealth_sub_product":
        return "share", None
    if name == "lh_dc_wealth_daily_eval_score":
        return "evaluation", None
    return None, None


def merge_inspection(draft: CatalogBody, inspected: list[dict], unauthorized: list[str]) -> CatalogBody:
    """把库里同步到的列并进草稿，保留已填写的业务说明。"""
    existing = {table.name: table for table in draft.tables}
    merged: list[TableDoc] = []
    for item in inspected:
        previous = existing.get(item["name"])
        old_fields = {field.name: field for field in previous.fields} if previous else {}
        fields = []
        for column in item["fields"]:
            old = old_fields.get(column["name"])
            label = old.label if old and old.label else LABELS.get(column["name"], "")
            description = old.description if old and old.description else (column.get("comment") or label)
            fields.append(FieldDoc(
                name=column["name"],
                data_type=column.get("data_type") or "varchar",
                comment=column.get("comment") or "",
                label=label,
                description=description,
                entity_key=old.entity_key if old else "",
                key_flag=old.key_flag if old else "",
                remark=old.remark if old else "",
                unit=old.unit if old else "",
                queryable=True,
                filterable=not (old and old.queryable and not old.filterable),
                groupable=old.groupable if old else False,
                aggregations=list(old.aggregations) if old else [],
                missing=False,
            ))
        seen = {field.name for field in fields}
        if previous:
            for field in previous.fields:
                if field.name not in seen:
                    fields.append(field.model_copy(update={"missing": True, "queryable": False}))
        role, partition = (previous.role, previous.partition) if previous and previous.role != "other" else infer_partition(item["name"])
        if role is None:
            role = previous.role if previous else "other"
        names = {column["name"] for column in item["fields"]}
        merged.append(TableDoc(
            name=item["name"],
            role=role or "other",
            comment=item.get("comment") or (previous.comment if previous else ""),
            business_name=_business_name(previous, item),
            database_name=previous.database_name if previous and previous.database_name else (item.get("database_name") or ""),
            description=previous.description if previous and previous.description else (item.get("comment") or ""),
            grain=previous.grain if previous else "",
            keys=list(previous.keys) if previous else _infer_keys(names),
            time_column=previous.time_column if previous else None,
            partition=partition,
            storage_kind=previous.storage_kind if previous else "plain",
            template_name=previous.template_name if previous else "",
            themes=list(previous.themes) if previous else [],
            aliases=list(previous.aliases) if previous else [],
            entity=previous.entity if previous else "",
            dictionary_version=previous.dictionary_version if previous else "",
            fields=fields,
        ))
    seen = {table.name for table in merged}
    for table in existing.values():
        if table.name not in seen:
            merged.append(table)
    draft.tables = merged
    draft.unauthorized_tables = sorted(set(unauthorized))
    if "nav_return" not in draft.formulas:
        draft.formulas["nav_return"] = FormulaDoc(status="published", version=1, definition=NAV_RETURN_TEXT)
    if "max_drawdown" not in draft.formulas:
        draft.formulas["max_drawdown"] = FormulaDoc(status="draft", version=1, definition=DRAWDOWN_TEXT)
    if not any(rule.id == "main-share" for rule in draft.rules):
        draft.rules.append(RuleDoc(id="main-share", name="主份额", kind="fixed", version=1, enabled=True, summary="main_flag = 1"))
    if not any(rule.id == "valid-row" for rule in draft.rules):
        draft.rules.append(RuleDoc(id="valid-row", name="有效记录", kind="fixed", version=1, enabled=True, summary="valid = 1"))
    inherit_templates(draft)
    return draft


def _business_name(previous: TableDoc | None, item: dict) -> str:
    comment = (item.get("comment") or "").strip()
    if previous and previous.business_name and previous.business_name != previous.name:
        return previous.business_name
    return comment or item["name"]


def _infer_keys(names: set[str]) -> list[str]:
    if "sub_id" in names and "net_worth_date" in names:
        return ["sub_id", "net_worth_date"]
    if "sub_id" in names and "calculate_date" in names:
        return ["sub_id", "calculate_date"]
    if "sub_id" in names and "asset_date" in names:
        return ["sub_id", "asset_date"]
    if "product_code" in names and "asset_date" in names:
        return ["product_code", "asset_date"]
    if "sub_id" in names and ("sale_code" in names or "main_flag" in names):
        return ["sub_id"]
    if "sub_id" in names and "product_id" in names:
        return ["product_id", "sub_id"]
    if "sub_id" in names:
        return ["sub_id"]
    if "product_id" in names and "series_id" in names:
        return ["product_id", "series_id"]
    if "product_id" in names:
        return ["product_id"]
    if "series_id" in names:
        return ["series_id"]
    if "product_code" in names:
        return ["product_code"]
    return []


def default_bindings(draft: CatalogBody) -> None:
    by_role: dict[str, list[TableDoc]] = {}
    for table in draft.tables:
        by_role.setdefault(table.role, []).append(table)
    for role in ("product", "share"):
        choices = [table for table in by_role.get(role, []) if table.partition is None]
        if role not in draft.bindings and len(choices) == 1:
            draft.bindings[role] = Binding(table=choices[0].name, columns={})
    if "evaluation" not in draft.bindings:
        score = next((table for table in draft.tables if table.name == "lh_dc_wealth_daily_eval_score"), None)
        needed = ("sub_id", "calculate_date", "comp_tier1", "valid")
        if score is not None and all(has_field(score, name) for name in needed):
            draft.bindings["evaluation"] = Binding(
                table=score.name,
                columns={
                    "subject_id": "sub_id",
                    "evaluated_on": "calculate_date",
                    "rating": "comp_tier1",
                    "valid": "valid",
                },
                literals={"agency": "联合智评"},
            )


def partition_problems(tables: list[TableDoc]) -> list[str]:
    grouped: dict[str, list[tuple[date, date, str]]] = {}
    for table in tables:
        if table.partition is None:
            continue
        grouped.setdefault(table.partition.series, []).append((table.partition.start, table.partition.end, table.name))
    problems = []
    for series, intervals in grouped.items():
        ordered = sorted(intervals)
        for previous, current in zip(ordered, ordered[1:]):
            if previous[1] > current[0]:
                problems.append(f"分表系列 {series} 的 {previous[2]} 与 {current[2]} 日期重叠")
    return problems


def binding_column(binding: Binding, logical: str) -> str:
    physical = binding.columns.get(logical, logical)
    if not IDENTIFIER.match(physical):
        raise ValueError(f"绑定列名无效：{logical}")
    return physical


def table_storage(name: str) -> str:
    if YEAR_SPAN.match(name):
        return "year_template"
    if name.endswith("_latest"):
        return "latest"
    if name.endswith(("_supplement", "_extra", "_ext")):
        return "supplement"
    if YEAR_ONE.match(name):
        return "year_partition"
    if name.endswith("_history") or "_history_" in name:
        return "history"
    return "plain"


def year_prefix(name: str) -> str:
    span = YEAR_SPAN.match(name)
    if span:
        return span.group("prefix")
    one = YEAR_ONE.match(name)
    return one.group("prefix") if one else name


def prefix_aliases(prefix: str) -> set[str]:
    aliases = {prefix}
    marker = "lh_dc_wealth_"
    if prefix.startswith(marker):
        aliases.add(prefix[len(marker):])
    return aliases


def inherit_templates(catalog: CatalogBody) -> None:
    """年份模板的字段说明继承到实存分表。模板本身仍是一条字典条目。"""
    templates = []
    for table in catalog.tables:
        table.storage_kind = table_storage(table.name)
        span = YEAR_SPAN.match(table.name)
        if span is None:
            continue
        start_year = int(span.group("start"))
        end_year = int(span.group("end"))
        if end_year < start_year:
            continue
        templates.append((table, span.group("prefix"), start_year, end_year))
        if table.role == "other":
            role, _partition = infer_partition(f"{span.group('prefix')}_{start_year}")
            if role:
                table.role = role
    by_prefix: dict[str, list[tuple[TableDoc, int, int]]] = {}
    for table, prefix, start_year, end_year in templates:
        for alias in prefix_aliases(prefix):
            by_prefix.setdefault(alias, []).append((table, start_year, end_year))
    for table in catalog.tables:
        _fill_time_column(table)
        if table.storage_kind != "year_partition":
            continue
        match = YEAR_ONE.match(table.name)
        if match is None:
            continue
        year = int(match.group("year"))
        chosen = next((item for item in by_prefix.get(match.group("prefix"), []) if item[1] <= year <= item[2]), None)
        if table.partition is None:
            table.partition = Partition(
                series=match.group("prefix"),
                start=date(year, 1, 1),
                end=date(year + 1, 1, 1),
            )
        if chosen is None:
            continue
        template = chosen[0]
        table.template_name = template.name
        if not table.business_name or table.business_name == table.name:
            table.business_name = template.business_name or table.business_name
        if not table.database_name:
            table.database_name = template.database_name
        if not table.description:
            table.description = template.description
        if not table.keys:
            table.keys = list(template.keys)
        if not table.grain:
            table.grain = template.grain
        if not table.time_column:
            table.time_column = template.time_column
        if not table.themes:
            table.themes = list(template.themes)
        if not table.aliases:
            table.aliases = list(template.aliases)
        if not table.entity:
            table.entity = template.entity
        if not table.dictionary_version:
            table.dictionary_version = template.dictionary_version or catalog.dictionary_version
        if table.role == "other" and template.role != "other":
            table.role = template.role
        physical = {field.name: field for field in table.fields}
        for source in template.fields:
            target = physical.get(source.name)
            if target is None:
                table.fields.append(source.model_copy(update={"queryable": False, "filterable": False, "missing": True}))
                continue
            if not target.description:
                target.description = source.description
            if not target.label:
                target.label = source.label or source.description
            if not target.remark:
                target.remark = source.remark
            if not target.entity_key:
                target.entity_key = source.entity_key
            if not target.key_flag:
                target.key_flag = source.key_flag
            if not target.unit:
                target.unit = source.unit
        _fill_time_column(table)


def _fill_time_column(table: TableDoc) -> None:
    if table.time_column:
        return
    names = {field.name for field in table.fields}
    for candidate in TIME_CANDIDATES:
        if candidate in names:
            table.time_column = candidate
            return


def include_in_published(table: TableDoc, licensed: set[str]) -> bool:
    """年份模板留在已发布目录里供检索和继承。未授权的物理表不发布。"""
    return table.name in licensed or table.storage_kind == "year_template"


def table_named(catalog: CatalogBody, name: str) -> TableDoc | None:
    return next((table for table in catalog.tables if table.name == name), None)


def has_field(table: TableDoc, name: str) -> bool:
    return any(field.name == name and field.queryable and not field.missing for field in table.fields)


def publish_errors(catalog: CatalogBody) -> list[str]:
    errors = partition_problems(catalog.tables)
    for role in ("product", "share"):
        binding = catalog.bindings.get(role)
        if binding is None:
            errors.append(f"缺少{role}表绑定")
            continue
        table = table_named(catalog, binding.table)
        if table is None:
            errors.append(f"绑定的表 {binding.table} 不在字典中")
            continue
        required = {
            "product": ("product_id", "product_code"),
            "share": ("sub_id", "product_id", "main_flag"),
        }[role]
        for logical in required:
            physical = binding_column(binding, logical)
            if not has_field(table, physical):
                errors.append(f"{role} 绑定缺少字段 {logical}")
    return errors


DICTIONARY_HEADERS = {
    "table": {"table_name", "表名"},
    "column": {"column_name", "字段名", "列名"},
    "description": {"description", "字段说明", "字段描述", "字段释义"},
}
DICTIONARY_OPTIONAL = {
    "label": {"label", "字段展示名"},
    "dataset_name": {"dataset_name", "业务数据集"},
    "dataset_description": {"dataset_description", "数据集说明"},
    "entity_key": {"entity_key", "关联键"},
}
OUTBOUND_HEADERS = {
    "database_name": "数据库名",
    "table": "表名",
    "business_name": "中文表名",
    "keys": "业务主键",
    "table_description": "备注",
    "column": "字段名",
    "data_type": "字段类型",
    "description": "中文注释",
    "key_flag": "主键设置",
    "remark": "字段备注",
}
ENTITY_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
KEY_FLAGS = {"", "PRI", "MUL", "UNI"}
DICTIONARY_ROW_LIMIT = 20000
DICTIONARY_FILE_LIMIT = 8 * 1024 * 1024


def prepare_dictionary(catalog: CatalogBody, payload: bytes, filename: str, licensed: set[str] | None) -> tuple[dict, CatalogBody]:
    """解析字典文件并生成差异。返回的目录副本只在确认导入时写回草稿。"""
    if len(payload) > DICTIONARY_FILE_LIMIT:
        raise ValueError("字典文件最多 8 MB")
    entries = _read_dictionary(payload, filename)
    updated = catalog.model_copy(deep=True)
    if filename:
        updated.dictionary_version = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    diff = _apply_dictionary_entries(updated, entries, licensed)
    return diff, updated


def _read_dictionary(payload: bytes, filename: str) -> list[dict]:
    name = filename.lower()
    if name.endswith(".csv") or name.endswith(".txt"):
        rows = _csv_rows(payload)
    elif name.endswith(".xlsx") or payload.startswith(b"PK"):
        rows = _xlsx_rows(payload)
    elif not name:
        rows = _csv_rows(payload)
    else:
        raise ValueError("请上传 UTF-8 CSV 或未加密的 .xlsx 文件")
    return _parse_dictionary_rows(rows)


def _csv_rows(payload: bytes) -> list[tuple]:
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("请上传 UTF-8 编码的 CSV 文件") from exc
    try:
        return [tuple(row) for row in csv.reader(io.StringIO(text, newline=""), strict=True)]
    except csv.Error as exc:
        raise ValueError("CSV 文件无法读取") from exc


def _xlsx_rows(payload: bytes) -> list[tuple]:
    from openpyxl import load_workbook
    stream = io.BytesIO(payload)
    try:
        with ZipFile(stream) as archive:
            files = archive.infolist()
            if len(files) > 4096 or sum(item.file_size for item in files) > 32 * 1024 * 1024:
                raise ValueError("Excel 文件解压后的内容过大")
            if any(item.flag_bits & 1 for item in files):
                raise ValueError("请上传未加密的 .xlsx 文件")
    except BadZipFile as exc:
        raise ValueError("请上传有效的 .xlsx 文件") from exc
    stream.seek(0)
    try:
        book = load_workbook(stream, read_only=True, data_only=True, keep_links=False)
    except (InvalidFileException, OSError, ValueError) as exc:
        raise ValueError("请上传有效的 .xlsx 文件") from exc
    try:
        sheet = book["汇总表"] if "汇总表" in book.sheetnames else book.worksheets[0]
        if sheet.max_column is not None and sheet.max_column > 64:
            raise ValueError("数据字典工作表最多支持 64 列")
        return [tuple(row) for row in sheet.iter_rows(values_only=True, max_col=64)]
    finally:
        book.close()


def _parse_dictionary_rows(rows: list[tuple]) -> list[dict]:
    if not rows:
        raise ValueError("字典文件没有表头")
    header = rows[0]
    names = [cell.strip() if isinstance(cell, str) else "" for cell in header]
    if set(OUTBOUND_HEADERS.values()).issubset(set(names)):
        return _parse_outbound_rows(rows, names)
    positions: dict[str, int] = {}
    for key, names in {**DICTIONARY_HEADERS, **DICTIONARY_OPTIONAL}.items():
        matches = [index for index, name in enumerate(header) if isinstance(name, str) and name.strip() in names]
        if len(matches) > 1 or (key in DICTIONARY_HEADERS and not matches):
            raise ValueError("表头需要各包含一列：表名、字段名、字段说明")
        if matches:
            positions[key] = matches[0]
    entries = []
    seen = set()
    for number, values in enumerate(rows[1:], 2):
        if number > DICTIONARY_ROW_LIMIT + 1:
            raise ValueError(f"字典文件最多 {DICTIONARY_ROW_LIMIT} 行")
        if not any(value is not None and str(value).strip() for value in values):
            continue
        data = {key: _cell(values, index) for key, index in positions.items()}
        if not data["description"]:
            raise ValueError(f"第 {number} 行缺少字段说明")
        if len(data["description"]) > 500 or len(data.get("label", "")) > 96 or len(data.get("dataset_name", "")) > 96:
            raise ValueError(f"第 {number} 行的说明或名称过长")
        if not IDENTIFIER.match(data["table"]) or not IDENTIFIER.match(data["column"]):
            raise ValueError(f"第 {number} 行的表名或字段名无效")
        entity_key = data.get("entity_key", "")
        if entity_key and not ENTITY_KEY.match(entity_key):
            raise ValueError(f"第 {number} 行的关联键无效")
        key = (data["table"], data["column"])
        if key in seen:
            raise ValueError(f"第 {number} 行的表和字段重复")
        seen.add(key)
        entries.append(data)
    if not entries:
        raise ValueError("字典文件只有表头，没有字段")
    return entries


def _parse_outbound_rows(rows: list[tuple], names: list[str]) -> list[dict]:
    positions = {key: names.index(title) for key, title in OUTBOUND_HEADERS.items()}
    entries = []
    seen = set()
    for number, values in enumerate(rows[1:], 2):
        if number > DICTIONARY_ROW_LIMIT + 1:
            raise ValueError(f"字典文件最多 {DICTIONARY_ROW_LIMIT} 行")
        if not any(value is not None and str(value).strip() for value in values):
            continue
        data = {key: _cell(values, index) for key, index in positions.items()}
        data["keys"] = _normalize_keys(data["keys"], number)
        data["key_flag"] = data["key_flag"].upper()
        if data["key_flag"] not in KEY_FLAGS:
            raise ValueError(f"第 {number} 行的主键设置无效")
        limits = {
            "description": 500, "remark": 500, "table_description": 500,
            "business_name": 96, "database_name": 32, "data_type": 64,
        }
        if any(len(data[key]) > limit for key, limit in limits.items()):
            raise ValueError(f"第 {number} 行的说明或名称过长")
        if not TABLE_NAME.match(data["table"]) or not IDENTIFIER.match(data["column"]):
            raise ValueError(f"第 {number} 行的表名或字段名无效")
        data["label"] = data["description"]
        key = (data["table"], data["column"])
        if key in seen:
            raise ValueError(f"第 {number} 行的表和字段重复")
        seen.add(key)
        entries.append(data)
    if not entries:
        raise ValueError("字典文件只有表头，没有字段")
    return entries


def _normalize_keys(text: str, number: int) -> str:
    parts = [part.strip() for part in text.replace("，", ",").split(",") if part.strip()]
    if any(not IDENTIFIER.match(part) for part in parts):
        raise ValueError(f"第 {number} 行的业务主键无效")
    return ",".join(parts)


def _cell(values: tuple, index: int) -> str:
    if index >= len(values) or values[index] is None:
        return ""
    return str(values[index]).strip()


def _apply_dictionary_entries(catalog: CatalogBody, entries: list[dict], licensed: set[str] | None) -> dict:
    outside = [] if licensed is None else sorted({entry["table"] for entry in entries if entry["table"] not in licensed})
    by_table: dict[str, list[dict]] = {}
    for entry in entries:
        by_table.setdefault(entry["table"], []).append(entry)
    tables = {table.name: table for table in catalog.tables}
    changes = []
    unknown = []
    added_tables = []
    for table_name, rows in by_table.items():
        business_name = _same_value(rows, "business_name", table_name, "中文表名") or _same_value(rows, "dataset_name", table_name, "业务数据集")
        description = _first_value(rows, "table_description") or _first_value(rows, "dataset_description")
        database_name = _same_value(rows, "database_name", table_name, "数据库名")
        keys_text = _same_value(rows, "keys", table_name, "业务主键")
        table = tables.get(table_name)
        if table is None:
            role, partition = infer_partition(table_name)
            table = TableDoc(
                name=table_name,
                role=role or "other",
                business_name=business_name or table_name,
                database_name=database_name,
                description=description,
                keys=[part for part in keys_text.split(",") if part],
                partition=partition,
                fields=[],
            )
            catalog.tables.append(table)
            tables[table_name] = table
            added_tables.append(table_name)
        else:
            if business_name and table.business_name != business_name:
                changes.append({"table": table_name, "column": "", "before": table.business_name, "after": business_name, "kind": "business_name"})
                table.business_name = business_name
            if description and table.description != description:
                table.description = description
            if database_name:
                table.database_name = database_name
            if keys_text:
                table.keys = [part for part in keys_text.split(",") if part]
        for entry in rows:
            field = next((item for item in table.fields if item.name == entry["column"]), None)
            if field is None:
                field = FieldDoc(
                    name=entry["column"],
                    data_type=entry.get("data_type") or "未同步",
                    label=entry.get("label") or "",
                    description=entry.get("description") or "",
                    entity_key=entry.get("entity_key") or "",
                    key_flag=entry.get("key_flag") or "",
                    remark=entry.get("remark") or "",
                    queryable=False,
                )
                table.fields.append(field)
                if table_name not in added_tables:
                    unknown.append({"table": table_name, "column": entry["column"], "reason": "已按字典登记，库结构里还没有这个字段"})
                changes.append({
                    "table": table_name, "column": entry["column"], "before": "", "after": field.description, "kind": "description",
                })
                continue
            before = (field.description, field.label, field.entity_key, field.data_type, field.remark, field.key_flag)
            field.description = entry.get("description") or ""
            if entry.get("label"):
                field.label = entry["label"]
            if entry.get("entity_key"):
                field.entity_key = entry["entity_key"]
            if entry.get("data_type"):
                field.data_type = entry["data_type"]
            if "remark" in entry:
                field.remark = entry["remark"]
            if "key_flag" in entry:
                field.key_flag = entry["key_flag"]
            after = (field.description, field.label, field.entity_key, field.data_type, field.remark, field.key_flag)
            if before != after:
                changes.append({
                    "table": table_name, "column": entry["column"], "before": before[0], "after": field.description, "kind": "description",
                })
    inherit_templates(catalog)
    return {
        "changes": changes,
        "unknown": unknown,
        "added_tables": added_tables,
        "outside_license": outside,
        "rows": len(entries),
    }


def _first_value(rows: list[dict], key: str) -> str:
    return next((row.get(key, "") for row in rows if row.get(key, "")), "")


def _same_value(rows: list[dict], key: str, table_name: str, title: str) -> str:
    values = {row.get(key, "") for row in rows if row.get(key, "")}
    if len(values) > 1:
        raise ValueError(f"表 {table_name} 的{title}不一致")
    return next(iter(values), "")


def rule_enabled(catalog: CatalogBody, rule_id: str) -> bool:
    rule = next((item for item in catalog.rules if item.id == rule_id), None)
    return bool(rule and rule.enabled)


def enabled_rules(catalog: CatalogBody) -> list[dict]:
    return [
        {"id": rule.id, "name": rule.name, "version": rule.version}
        for rule in catalog.rules if rule.enabled
    ]
