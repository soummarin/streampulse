from datetime import datetime, timedelta, timezone

GRANULARITIES = ("auto", "minute", "hour", "day")


def as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def resolve_granularity(requested: str, start: datetime, end: datetime) -> str:
    if requested != "auto":
        return requested
    span = end - start
    if span <= timedelta(hours=3):
        return "minute"
    return "hour" if span <= timedelta(days=3) else "day"


def floor_bucket(dt: datetime, granularity: str) -> datetime:
    dt = as_utc(dt)
    if granularity == "minute":
        return dt.replace(second=0, microsecond=0)
    if granularity == "hour":
        return dt.replace(minute=0, second=0, microsecond=0)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)
