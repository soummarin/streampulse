from datetime import datetime, timedelta, timezone

from app.timeutil import as_utc, floor_bucket, resolve_granularity

D = datetime(2025, 3, 4, 15, 47, 33, tzinfo=timezone.utc)


def test_floor_bucket():
    assert floor_bucket(D, "minute") == D.replace(second=0)
    assert floor_bucket(D, "hour") == D.replace(minute=0, second=0)
    assert floor_bucket(D, "day") == D.replace(hour=0, minute=0, second=0)


def test_naive_treated_as_utc():
    assert as_utc(D.replace(tzinfo=None)) == D


def test_auto_granularity():
    assert resolve_granularity("auto", D, D + timedelta(hours=1)) == "minute"
    assert resolve_granularity("auto", D, D + timedelta(hours=24)) == "hour"
    assert resolve_granularity("auto", D, D + timedelta(days=30)) == "day"
    assert resolve_granularity("hour", D, D + timedelta(days=30)) == "hour"
