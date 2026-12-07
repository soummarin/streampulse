from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import schemas as s
from ..db import get_db
from ..deps import GranDep, RangeDep
from ..services import analytics as svc

router = APIRouter(prefix="/api")
DB = Annotated[Session, Depends(get_db)]


@router.get("/overview", response_model=s.OverviewOut, summary="Headline KPIs and recent transactions")
def overview(db: DB, r: RangeDep):
    return svc.overview(db, r)


@router.get("/revenue", response_model=s.RevenueOut, summary="Revenue and orders time series")
def revenue(db: DB, r: RangeDep, granularity: GranDep):
    return svc.revenue_series(db, r, granularity)


@router.get("/orders", response_model=s.OrdersPage, summary="Paginated orders")
def orders(db: DB, r: RangeDep,
           page: Annotated[int, Query(ge=1)] = 1,
           page_size: Annotated[int, Query(ge=1, le=100)] = 20,
           status: Annotated[str | None, Query(pattern="^(created|paid|payment_failed)$")] = None,
           country: Annotated[str | None, Query(min_length=2, max_length=2)] = None):
    return svc.list_orders(db, r, page, page_size, status, country)


@router.get("/products/top", response_model=s.TopProductsOut, summary="Top products")
def top_products(db: DB, r: RangeDep,
                 limit: Annotated[int, Query(ge=1, le=100)] = 10,
                 metric: Annotated[str, Query(pattern="^(revenue|units|views)$")] = "revenue",
                 category: Annotated[str | None, Query(max_length=64)] = None):
    return svc.top_products(db, r, limit, metric, category)


@router.get("/categories", response_model=s.CategoriesOut, summary="Sales by category")
def categories(db: DB, r: RangeDep):
    return svc.categories(db, r)


@router.get("/countries", response_model=s.CountriesOut, summary="Sales by country")
def countries(db: DB, r: RangeDep):
    return svc.countries(db, r)


@router.get("/payments", response_model=s.PaymentsOut, summary="Payment outcomes and success rate")
def payments(db: DB, r: RangeDep, granularity: GranDep):
    return svc.payments(db, r, granularity)


@router.get("/customers", response_model=s.CustomersOut, summary="Customer activity, new vs returning")
def customers(db: DB, r: RangeDep, granularity: GranDep,
              top: Annotated[int, Query(ge=1, le=50)] = 10):
    return svc.customers(db, r, granularity, top)


@router.get("/events/recent", response_model=s.EventsOut, summary="Most recent processed events")
def recent_events(db: DB, limit: Annotated[int, Query(ge=1, le=200)] = 25,
                  event_type: Annotated[str | None, Query(pattern="^[a-z_]{3,32}$")] = None):
    return svc.recent_events(db, limit, event_type)


@router.get("/stream/status", response_model=s.StreamStatusOut, summary="Streaming pipeline monitor")
def stream_status(db: DB):
    return svc.stream_status(db)
