"""MCP 控制面库和理财业务库必须分开，账号权限也不能混用。"""

import re
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

from .settings import SettingsError

WRITE_PRIVILEGES = {
    "ALL", "ALL PRIVILEGES", "INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER", "INDEX",
    "REFERENCES", "CREATE VIEW", "CREATE ROUTINE", "ALTER ROUTINE", "EXECUTE", "TRIGGER", "EVENT",
    "CREATE USER", "CREATE TABLESPACE", "GRANT OPTION", "RELOAD", "SHUTDOWN", "FILE", "SUPER",
    "LOAD", "LOAD_PRIV", "ADMIN_PRIV", "NODE_PRIV", "GRANT_PRIV",
    "INSERT_PRIV", "UPDATE_PRIV", "DELETE_PRIV", "CREATE_PRIV", "DROP_PRIV", "ALTER_PRIV",
}
SELECT_PRIVILEGES = {"SELECT", "SELECT_PRIV"}
ROLE_GRANT = re.compile(r"GRANT\s+'[^']+'\s+TO\s+", re.IGNORECASE)
GRANT_PATTERN = re.compile(r"GRANT\s+(.+?)\s+ON\s+", re.IGNORECASE)


@dataclass(frozen=True)
class DatabaseIdentity:
    engine: str
    host: str
    port: int
    database: str
    username: str


def database_identity(url: str) -> DatabaseIdentity:
    parsed = make_url(url)
    driver = parsed.drivername.split("+", 1)[0]
    if driver == "sqlite":
        return DatabaseIdentity("sqlite", "", 0, parsed.database or "", "")
    return DatabaseIdentity(
        "mysql",
        (parsed.host or "").lower(),
        parsed.port or 3306,
        (parsed.database or "").lower(),
        (parsed.username or "").lower(),
    )


def assert_separate(platform_url: str, business_url: str) -> None:
    platform = database_identity(platform_url)
    business = database_identity(business_url)
    if platform.engine == "sqlite" and business.engine == "sqlite":
        if platform.database == business.database:
            raise SettingsError("MCP 数据库和理财数据库必须是两个文件")
        return
    if platform.engine != "mysql" or business.engine != "mysql":
        return
    if not platform.database or not business.database:
        raise SettingsError("MySQL 连接必须写明数据库名")
    if (platform.host, platform.port, platform.database) == (business.host, business.port, business.database):
        raise SettingsError("MCP 数据库和理财数据库必须是两个库，不能共用同一个 schema")
    if platform.username and platform.username == business.username:
        raise SettingsError("MCP 数据库使用读写账号，理财数据库使用另一个只读账号")


def privilege_names(clause: str) -> set[str]:
    cleaned = re.sub(r"\([^)]*\)", "", clause).strip()
    upper = cleaned.upper()
    if upper in {"ALL", "ALL PRIVILEGES"} or "ALL PRIVILEGES" in upper:
        return {"ALL PRIVILEGES"}
    return {part.strip().upper() for part in cleaned.split(",") if part.strip()}


def grants_are_readonly(statements: list[str]) -> bool:
    if not statements:
        return False
    saw_select = False
    for statement in statements:
        if ROLE_GRANT.match(statement.strip()):
            continue
        matched = GRANT_PATTERN.search(statement)
        if matched is None:
            return False
        privileges = privilege_names(matched.group(1))
        if not privileges or privileges & WRITE_PRIVILEGES:
            return False
        if privileges & SELECT_PRIVILEGES:
            saw_select = True
    return saw_select


def verify_business_readonly(engine: Engine) -> None:
    """理财库账号不能改数据或改表。MySQL 上用当前账号的授权判断，不创建探测表。"""
    if engine.dialect.name != "mysql":
        return
    with engine.connect() as connection:
        try:
            rows = connection.execute(text("SHOW GRANTS FOR CURRENT_USER()")).all()
        except SQLAlchemyError:
            from .sources import engine_meta
            if engine_meta(engine).get("business_dialect") != "doris":
                raise
            rows = connection.execute(text("SHOW GRANTS")).all()
    statements = [row[0].decode() if isinstance(row[0], bytes) else str(row[0]) for row in rows]
    if not grants_are_readonly(statements):
        raise SettingsError("理财数据库账号不能有插入、更新、删除或建表权限")
