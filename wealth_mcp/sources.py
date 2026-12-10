"""Doris 上的业务库。一个连接可以按库名限定表。

ods_lhzp 是原来的理财 MySQL，表名仍是 lh_*。
cdm 是周报和看板宽表。ods_apd 是业务部门补录。ods_funds_test 是资金系统。
"""

from weakref import WeakKeyDictionary

from sqlalchemy.engine import Engine, make_url

from .catalog import quote_ident

DATABASES = (
    ("cdm", "周报和看板宽表"),
    ("ods_apd", "业务部门补录"),
    ("ods_funds_test", "资金系统"),
    ("ods_lhzp", "联合智评云数据"),
)
DEFAULT_DATABASE_NAMES = tuple(name for name, _role in DATABASES)
WIDE_DATABASE = "cdm"
ZHIPING_DATABASE = "ods_lhzp"
_META: WeakKeyDictionary = WeakKeyDictionary()


def engine_meta(engine: Engine) -> dict:
    meta = _META.get(engine)
    if meta is None:
        meta = {}
        _META[engine] = meta
    return meta


def database_roles() -> list[dict]:
    return [{"name": name, "role": role} for name, role in DATABASES]


def configured_databases(engine: Engine) -> list[str]:
    if engine_meta(engine).get("business_dialect") != "doris":
        return []
    names = [name for name in engine_meta(engine).get("databases") or DEFAULT_DATABASE_NAMES if name]
    return list(dict.fromkeys(names))


def physical_database(engine: Engine, table_name: str, catalog_database: str = "") -> str | None:
    """只有 Doris 多库才加库名前缀。sqlite 和单库 MySQL 保持原表名，测试不用改。"""
    known = set(configured_databases(engine))
    if not known:
        return None
    catalog_database = (catalog_database or "").strip()
    if catalog_database in known:
        return catalog_database
    bare = table_name.split(".")[-1]
    if bare.startswith("cdm_") and WIDE_DATABASE in known:
        return WIDE_DATABASE
    if bare.startswith("lh_") and ZHIPING_DATABASE in known:
        return ZHIPING_DATABASE
    return None


def qualified_table(engine: Engine, table_name: str, catalog_database: str = "") -> str:
    dialect = engine.dialect.name
    if "." in table_name:
        schema, bare = table_name.split(".", 1)
        if schema in set(configured_databases(engine)):
            return f"{quote_ident(schema, dialect)}.{quote_ident(bare, dialect)}"
        table_name = bare
    database = physical_database(engine, table_name, catalog_database)
    quoted = quote_ident(table_name, dialect)
    if not database:
        return quoted
    return f"{quote_ident(database, dialect)}.{quoted}"


def tag_business_engine(engine: Engine, url: str, dialect_kind: str, databases: tuple[str, ...]) -> None:
    kind = dialect_kind or ("sqlite" if url.startswith("sqlite") else "mysql")
    meta = engine_meta(engine)
    meta["business_dialect"] = kind
    meta["databases"] = list(databases)
    meta["default_database"] = make_url(url).database or ""
