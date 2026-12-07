from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Query

from .config import get_settings
from .timeutil import GRANULARITIES, as_utc, resolve_granularity


@dataclass(frozen=True)
class DateRange:
    start: datetime
    end: datetime


def date_range(
    start: Annotated[datetime | None, Query(description="Inclusive start (ISO-8601). Default: end - 24h")] = None,
    end: Annotated[datetime | None, Query(description="Exclusive end (ISO-8601). Default: now")] = None,
) -> DateRange:
    end_utc = as_utc(end) if end else datetime.now(timezone.utc)
    start_utc = as_utc(start) if start else end_utc - timedelta(hours=24)
    if start_utc >= end_utc:
        raise HTTPException(status_code=422, detail="start must be before end")
    if end_utc - start_utc > timedelta(days=get_settings().max_range_days):
        raise HTTPException(status_code=422,
                            detail=f"range may not exceed {get_settings().max_range_days} days")
    return DateRange(start_utc, end_utc)


def granularity_param(
    granularity: Annotated[str, Query(description="auto | minute | hour | day")] = "auto",
) -> str:
    if granularity not in GRANULARITIES:
        raise HTTPException(status_code=422, detail=f"granularity must be one of {GRANULARITIES}")
    return granularity


RangeDep = Annotated[DateRange, Depends(date_range)]
GranDep = Annotated[str, Depends(granularity_param)]
__all__ = ["DateRange", "RangeDep", "GranDep", "resolve_granularity"]
