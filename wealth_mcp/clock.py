from datetime import date, datetime, timezone


def today() -> date:
    return date.today()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
