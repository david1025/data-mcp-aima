"""净值区间收益与最大回撤。

区间年化与 data-agent 的 annualized_nav_return 使用同一空值规则：
is_initial 必须是来源上的 0 或 1，天数用期末减期初再加这个标志。
同一天且 is_initial 为 0 时天数为 0，结果为缺失，不出 0。
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation, localcontext


class FormulaGap(Exception):
    """输入不足以算出一个数。"""


class FormulaConflict(Exception):
    """同一天有多条无法归并的净值。"""


def financial_decimal(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("净值必须是精确十进制，不能是浮点或布尔值")
    try:
        number = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("净值不是有效的十进制数字") from exc
    if not number.is_finite():
        raise ValueError("净值不是有限数字")
    return number


def as_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value)
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def parse_initial(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value in (0, 1):
        return value
    if isinstance(value, str) and value in {"0", "1"}:
        return int(value)
    if isinstance(value, Decimal) and value in (Decimal(0), Decimal(1)):
        return int(value)
    return None


def _precision(*numbers: Decimal) -> int:
    exponents = [number.as_tuple().exponent for number in numbers]
    adjusted = [number.adjusted() for number in numbers]
    return max(80, max(adjusted) - min(exponents) + 40)


def annualized_nav_return(start_accumulated, end_accumulated, start_unit, start_date, end_date, *, is_initial, year_days=365):
    """返回年化百分比。缺失输入时返回 None，不把缺失写成 0。"""
    pair = period_return(
        start_accumulated, end_accumulated, start_unit, start_date, end_date,
        is_initial=is_initial, year_days=year_days,
    )
    if pair is None:
        return None
    return pair["annualized_percent"]


def period_return(start_accumulated, end_accumulated, start_unit, start_date, end_date, *, is_initial, year_days=365):
    initial = parse_initial(is_initial)
    try:
        start_acc = financial_decimal(start_accumulated)
        end_acc = financial_decimal(end_accumulated)
        unit = financial_decimal(start_unit)
    except ValueError:
        return None
    if any(value is None for value in (start_acc, end_acc, unit, initial)) or unit == 0:
        return None
    if type(year_days) is not int or isinstance(year_days, bool) or year_days <= 0:
        raise ValueError("年化天数必须为正整数")
    start, end = as_date(start_date), as_date(end_date)
    if start is None or end is None:
        return None
    days = (end - start).days + int(initial)
    if days <= 0:
        return None
    with localcontext() as context:
        context.prec = _precision(start_acc, end_acc, unit)
        period = (end_acc - start_acc) / unit
        annualized = period / Decimal(days) * Decimal(year_days) * Decimal(100)
    return {
        "period_return": period,
        "annualized_percent": annualized,
        "days": days,
        "start": start,
        "end": end,
    }


def decimal_text(value: Decimal) -> str:
    return format(value, "f")


def max_drawdown(points: list[dict]):
    """按实际披露日的累计净值计算峰值回撤。

    返回 status=ok 时 drawdown 为比例，下跌为负数。
    序列中出现空累计净值则为 missing。同一天无法归并则为 conflict。
    """
    if not points:
        return {"status": "missing"}
    grouped: dict[date, Decimal] = {}
    for point in points:
        day = as_date(point.get("date"))
        if day is None:
            return {"status": "missing"}
        try:
            accumulated = financial_decimal(point.get("accumulated"))
        except ValueError:
            return {"status": "conflict"}
        if accumulated is None:
            return {"status": "missing"}
        previous = grouped.get(day)
        if previous is None:
            grouped[day] = accumulated
        elif previous != accumulated:
            return {"status": "conflict"}
    ordered = sorted(grouped.items())
    peak = None
    peak_day = None
    worst = Decimal(0)
    trough_day = ordered[0][0]
    worst_peak_day = ordered[0][0]
    for day, value in ordered:
        if value <= 0 and peak is None:
            return {"status": "missing"}
        if peak is None or value > peak:
            peak = value
            peak_day = day
        if peak <= 0:
            return {"status": "missing"}
        with localcontext() as context:
            context.prec = _precision(value, peak)
            drawdown = (value - peak) / peak
        if drawdown < worst:
            worst = drawdown
            trough_day = day
            worst_peak_day = peak_day
    return {
        "status": "ok",
        "drawdown": worst,
        "peak_date": worst_peak_day,
        "trough_date": trough_day,
    }
