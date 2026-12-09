"""只读访问客户理财库。表名和列名来自已发布字典，值只用绑定参数。"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection, Engine

from .catalog import CatalogBody, binding_column, has_field, quote_ident, table_named
from .errors import ServiceError


def business_engine(url: str) -> Engine:
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)

    @event.listens_for(engine, "connect")
    def readonly(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        if engine.dialect.name == "mysql":
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
        elif engine.dialect.name == "sqlite":
            cursor.execute("PRAGMA query_only = ON")
        cursor.close()

    return engine


@contextmanager
def read_connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as connection:
        yield connection


def dialect_name(engine: Engine) -> str:
    return engine.dialect.name


def inspect_schema(engine: Engine, allowed: set[str]) -> tuple[list[dict], list[str]]:
    allowed_present = []
    unauthorized = []
    with engine.connect() as connection:
        names = _table_names(connection)
        for name in names:
            if name not in allowed:
                unauthorized.append(name)
                continue
            allowed_present.append({
                "name": name,
                "comment": _table_comment(connection, name),
                "fields": _columns(connection, name),
            })
    return allowed_present, unauthorized


def _table_names(connection: Connection) -> list[str]:
    if connection.dialect.name == "mysql":
        rows = connection.execute(text(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name"
        ))
        return [row[0] for row in rows]
    rows = connection.execute(text(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ))
    return [row[0] for row in rows]


def _table_comment(connection: Connection, name: str) -> str:
    if connection.dialect.name != "mysql":
        return ""
    row = connection.execute(text(
        "SELECT table_comment FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = :name"
    ), {"name": name}).first()
    return (row[0] or "") if row else ""


def _columns(connection: Connection, name: str) -> list[dict]:
    if connection.dialect.name == "mysql":
        rows = connection.execute(text(
            "SELECT column_name, data_type, column_comment FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = :name ORDER BY ordinal_position"
        ), {"name": name})
        return [{"name": row[0], "data_type": row[1], "comment": row[2] or ""} for row in rows]
    quoted = quote_ident(name, connection.dialect.name)
    rows = connection.execute(text(f"PRAGMA table_info({quoted})"))
    return [{"name": row[1], "data_type": row[2] or "varchar", "comment": ""} for row in rows]


def probe(engine: Engine) -> None:
    with read_connection(engine) as connection:
        connection.execute(text("SELECT 1"))


def _in_params(values: list, prefix: str) -> tuple[str, dict]:
    params = {}
    holders = []
    for index, value in enumerate(values):
        key = f"{prefix}_{index}"
        holders.append(f":{key}")
        params[key] = value
    return ", ".join(holders), params


def resolve_shares(
    engine: Engine, catalog: CatalogBody, *,
    product_codes: list[str] | None = None, product_ids: list[str] | None = None,
    sub_ids: list[str] | None = None, sale_codes: list[str] | None = None,
) -> list[dict]:
    product_binding = catalog.bindings["product"]
    share_binding = catalog.bindings["share"]
    product = table_named(catalog, product_binding.table)
    share = table_named(catalog, share_binding.table)
    if product is None or share is None:
        raise ServiceError("report_unavailable", "产品或份额绑定不在已发布字典中", 409)
    dialect = dialect_name(engine)
    product_sql = quote_ident(product.name, dialect)
    share_sql = quote_ident(share.name, dialect)
    code = quote_ident(binding_column(product_binding, "product_code"), dialect)
    product_id = quote_ident(binding_column(product_binding, "product_id"), dialect)
    share_product = quote_ident(binding_column(share_binding, "product_id"), dialect)
    sub_id = quote_ident(binding_column(share_binding, "sub_id"), dialect)
    main_flag = quote_ident(binding_column(share_binding, "main_flag"), dialect)
    name_column = binding_column(share_binding, "sub_product_name")
    name_sql = quote_ident(name_column, dialect) if has_field(share, name_column) else "''"
    sale_sql = f"s.{quote_ident(binding_column(share_binding, 'sale_code'), dialect)}" if has_field(share, "sale_code") else "''"
    filters = [f"s.{main_flag} = :main_flag"]
    params: dict = {"main_flag": 1}
    if has_field(share, "valid"):
        filters.append(f"s.{quote_ident('valid', dialect)} = 1")
    if has_field(product, "valid"):
        filters.append(f"p.{quote_ident('valid', dialect)} = 1")
    scopes = []
    if sale_codes:
        if not has_field(share, "sale_code"):
            raise ServiceError("report_unavailable", "份额表没有销售代码，不能按销售代码批量查询", 409)
        holders, extra = _in_params(sale_codes, "sale")
        scopes.append(f"{sale_sql} IN ({holders})")
        params.update(extra)
    if product_codes:
        holders, extra = _in_params(product_codes, "code")
        scopes.append(f"p.{code} IN ({holders})")
        params.update(extra)
    if product_ids:
        holders, extra = _in_params(product_ids, "pid")
        scopes.append(f"p.{product_id} IN ({holders})")
        params.update(extra)
    if sub_ids:
        holders, extra = _in_params(sub_ids, "sid")
        scopes.append(f"s.{sub_id} IN ({holders})")
        params.update(extra)
    if not scopes:
        raise ServiceError("need_product_scope", "请提供销售代码、登记编码、产品 ID 或份额 ID", 422)
    filters.append("(" + " OR ".join(scopes) + ")")
    statement = (
        f"SELECT p.{code} AS product_code, p.{product_id} AS product_id, "
        f"s.{sub_id} AS sub_id, {name_sql} AS share_name, {sale_sql} AS sale_code "
        f"FROM {product_sql} p JOIN {share_sql} s ON s.{share_product} = p.{product_id} "
        f"WHERE {' AND '.join(filters)} ORDER BY p.{code}, s.{sub_id}"
    )
    with read_connection(engine) as connection:
        rows = connection.execute(text(statement), params)
        return [
            {"product_code": row.product_code, "product_id": row.product_id, "sub_id": row.sub_id, "share_name": row.share_name or "", "sale_code": row.sale_code or ""}
            for row in rows
        ]


SEARCH_LIMIT = 200


def _contains(dialect: str, column_sql: str) -> str:
    if dialect == "mysql":
        return f"LOCATE(:product_name, {column_sql}) > 0"
    return f"INSTR({column_sql}, :product_name) > 0"


def search_products(
    engine: Engine, catalog: CatalogBody, *,
    sale_codes: list[str] | None = None, product_name: str = "",
    internal_rating: int | None = None, is_net_worth_type: int | None = None,
) -> dict:
    """按销售代码和少量固定条件找主份额。净值、收益率不在这里计算。"""
    sale_codes = sale_codes or []
    product_name = product_name.strip()
    if not sale_codes and not product_name and internal_rating is None and is_net_worth_type is None:
        raise ServiceError("need_product_scope", "请提供销售代码，或再加上产品名称、风险等级、是否净值型", 422)
    if len(sale_codes) > 500:
        raise ServiceError("scope_too_large", "一次最多提交 500 个销售代码", 422)
    product_binding = catalog.bindings["product"]
    share_binding = catalog.bindings["share"]
    product = table_named(catalog, product_binding.table)
    share = table_named(catalog, share_binding.table)
    if product is None or share is None:
        raise ServiceError("report_unavailable", "产品或份额绑定不在已发布字典中", 409)
    dialect = dialect_name(engine)
    product_sql = quote_ident(product.name, dialect)
    share_sql = quote_ident(share.name, dialect)
    code = quote_ident(binding_column(product_binding, "product_code"), dialect)
    product_id = quote_ident(binding_column(product_binding, "product_id"), dialect)
    share_product = quote_ident(binding_column(share_binding, "product_id"), dialect)
    sub_id = quote_ident(binding_column(share_binding, "sub_id"), dialect)
    main_flag = quote_ident(binding_column(share_binding, "main_flag"), dialect)
    name_column = binding_column(share_binding, "sub_product_name")
    name_sql = f"s.{quote_ident(name_column, dialect)}" if has_field(share, name_column) else "''"
    if not has_field(share, "sale_code"):
        raise ServiceError("report_unavailable", "份额表没有销售代码", 409)
    sale_sql = f"s.{quote_ident(binding_column(share_binding, 'sale_code'), dialect)}"
    filters = [f"s.{main_flag} = :main_flag"]
    params: dict = {"main_flag": 1, "limit": SEARCH_LIMIT + 1}
    if has_field(share, "valid"):
        filters.append(f"s.{quote_ident('valid', dialect)} = 1")
    if has_field(product, "valid"):
        filters.append(f"p.{quote_ident('valid', dialect)} = 1")
    if sale_codes:
        holders, extra = _in_params(sale_codes, "sale")
        filters.append(f"{sale_sql} IN ({holders})")
        params.update(extra)
    selected = [
        f"p.{code} AS product_code", f"p.{product_id} AS product_id",
        f"s.{sub_id} AS sub_id", f"{name_sql} AS share_name", f"{sale_sql} AS sale_code",
    ]
    if product_name:
        name_match = []
        if has_field(product, "product_name"):
            name_match.append(_contains(dialect, f"p.{quote_ident('product_name', dialect)}"))
        if has_field(share, "sub_product_name"):
            name_match.append(_contains(dialect, f"s.{quote_ident('sub_product_name', dialect)}"))
        if not name_match:
            raise ServiceError("report_unavailable", "已发布字典里没有产品名称，不能按名称筛选", 409)
        filters.append("(" + " OR ".join(name_match) + ")")
        params["product_name"] = product_name
    if internal_rating is not None:
        if not has_field(share, "internal_rating"):
            raise ServiceError("report_unavailable", "已发布字典里没有内部评级，不能按风险等级筛选", 409)
        filters.append(f"s.{quote_ident('internal_rating', dialect)} = :internal_rating")
        params["internal_rating"] = internal_rating
        selected.append(f"s.{quote_ident('internal_rating', dialect)} AS internal_rating")
    if is_net_worth_type is not None:
        if not has_field(product, "is_net_worth_type"):
            raise ServiceError("report_unavailable", "已发布字典里没有是否净值型，不能按这个条件筛选", 409)
        filters.append(f"p.{quote_ident('is_net_worth_type', dialect)} = :is_net_worth_type")
        params["is_net_worth_type"] = is_net_worth_type
        selected.append(f"p.{quote_ident('is_net_worth_type', dialect)} AS is_net_worth_type")
    statement = (
        f"SELECT {', '.join(selected)} FROM {product_sql} p "
        f"JOIN {share_sql} s ON s.{share_product} = p.{product_id} "
        f"WHERE {' AND '.join(filters)} ORDER BY {sale_sql}, s.{sub_id} LIMIT :limit"
    )
    with read_connection(engine) as connection:
        rows = connection.execute(text(statement), params).all()
    truncated = len(rows) > SEARCH_LIMIT
    products = []
    for row in rows[:SEARCH_LIMIT]:
        item = {
            "sale_code": row.sale_code or "",
            "product_code": row.product_code,
            "product_id": row.product_id,
            "sub_id": row.sub_id,
            "share_name": row.share_name or "",
        }
        if internal_rating is not None:
            item["internal_rating"] = row.internal_rating
        if is_net_worth_type is not None:
            item["is_net_worth_type"] = row.is_net_worth_type
        products.append(item)
    return {"products": products, "truncated": truncated, "limit": SEARCH_LIMIT}


def fetch_nav(engine: Engine, catalog: CatalogBody, sub_ids: list[str], partitions: list, start: date | None, end: date | None) -> list[dict]:
    if not sub_ids or not partitions:
        return []
    dialect = dialect_name(engine)
    holders, params = _in_params(sub_ids, "sid")
    parts = []
    for table in partitions:
        quoted = quote_ident(table.name, dialect)
        where = [f"{quote_ident('sub_id', dialect)} IN ({holders})"]
        if has_field(table, "valid"):
            where.append(f"{quote_ident('valid', dialect)} = 1")
        if start is not None and end is not None:
            where.append(f"{quote_ident('net_worth_date', dialect)} >= :start")
            where.append(f"{quote_ident('net_worth_date', dialect)} <= :end")
            params["start"] = start.isoformat()
            params["end"] = end.isoformat()
        parts.append(
            "SELECT "
            f"{quote_ident('sub_id', dialect)} AS sub_id, "
            f"{quote_ident('net_worth_date', dialect)} AS net_worth_date, "
            f"{quote_ident('is_initial', dialect)} AS is_initial, "
            f"{quote_ident('net_worth', dialect)} AS net_worth, "
            f"{quote_ident('accumulated_net', dialect)} AS accumulated_net "
            f"FROM {quoted} WHERE {' AND '.join(where)}"
        )
    statement = " UNION ALL ".join(parts)
    with read_connection(engine) as connection:
        rows = connection.execute(text(statement), params)
        return [dict(row._mapping) for row in rows]


def fetch_disclosed_return(engine: Engine, table, sub_ids: list[str], day: date) -> dict[str, dict]:
    if not sub_ids:
        return {}
    dialect = dialect_name(engine)
    holders, params = _in_params(sub_ids, "sid")
    params["day"] = day.isoformat()
    where = [
        f"{quote_ident('sub_id', dialect)} IN ({holders})",
        f"{quote_ident('calculate_date', dialect)} = :day",
    ]
    if has_field(table, "valid"):
        where.append(f"{quote_ident('valid', dialect)} = 1")
    if has_field(table, "benchmark_lower"):
        benchmark = quote_ident("benchmark_lower", dialect)
    elif has_field(table, "month_annualized_simple_return_benchmark_lower"):
        benchmark = quote_ident("month_annualized_simple_return_benchmark_lower", dialect)
    else:
        benchmark = "NULL"
    statement = (
        "SELECT "
        f"{quote_ident('sub_id', dialect)} AS sub_id, "
        f"{quote_ident('month_annualized_simple_return', dialect)} AS return_value, "
        f"{benchmark} AS benchmark_lower "
        f"FROM {quote_ident(table.name, dialect)} WHERE {' AND '.join(where)}"
    )
    with read_connection(engine) as connection:
        rows = connection.execute(text(statement), params)
        return {row.sub_id: {"return_value": row.return_value, "benchmark_lower": row.benchmark_lower} for row in rows}


def _bound_sql(spec: str | tuple, dialect: str, params: dict, logical: str) -> str:
    if isinstance(spec, tuple):
        key = f"lit_{logical}"
        params[key] = spec[1]
        return f":{key}"
    return quote_ident(spec, dialect)


def fetch_evaluations(engine: Engine, table, columns: dict, sub_ids: list[str], day: date) -> dict[str, list[dict]]:
    if not sub_ids:
        return {}
    dialect = dialect_name(engine)
    holders, params = _in_params(sub_ids, "sid")
    params["day"] = day.isoformat()
    subject = _bound_sql(columns["subject_id"], dialect, params, "subject_id")
    evaluated = _bound_sql(columns["evaluated_on"], dialect, params, "evaluated_on")
    rating = _bound_sql(columns["rating"], dialect, params, "rating")
    agency = _bound_sql(columns["agency"], dialect, params, "agency")
    where = [f"{subject} IN ({holders})", f"{evaluated} <= :day"]
    if "valid" in columns:
        where.append(f"{quote_ident(columns['valid'], dialect)} = 1")
    statement = (
        f"SELECT {subject} AS subject_id, {evaluated} AS evaluated_on, {agency} AS agency, {rating} AS rating "
        f"FROM {quote_ident(table.name, dialect)} WHERE {' AND '.join(where)}"
    )
    grouped: dict[str, list[dict]] = {}
    with read_connection(engine) as connection:
        for row in connection.execute(text(statement), params):
            grouped.setdefault(row.subject_id, []).append({
                "evaluated_on": str(row.evaluated_on)[:10],
                "agency": "" if row.agency is None else str(row.agency),
                "rating": "" if row.rating is None else str(row.rating),
            })
    return grouped
