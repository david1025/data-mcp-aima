"""把数据库里的日期和精确小数变成可传输的值，同时保留有效数字。"""

from datetime import date, datetime
from decimal import Decimal


def json_value(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    raise TypeError(f"无法序列化 {type(value).__name__}")
