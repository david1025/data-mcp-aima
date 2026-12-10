"""MCP 控制面库和理财业务库必须分开，账号权限也不能混用。"""

from dataclasses import dataclass

from sqlalchemy.engine import make_url

from .settings import SettingsError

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
        raise SettingsError("MCP 数据库和理财数据库必须使用不同账号")
