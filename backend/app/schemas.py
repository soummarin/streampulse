"""Pydantic response models. The TypeScript types in frontend/src/api/types.ts mirror these."""
from datetime import datetime

from pydantic import BaseModel


class TimeRange(BaseModel):
    start: datetime
    end: datetime


class TransactionOut(BaseModel):
    order_id: str
    customer_id: str
    total_amount: float
    status: str
    country: str | None
    created_at: datetime


class OverviewOut(BaseModel):
    range: TimeRange
    total_revenue: float
    paid_revenue: float
    total_orders: int
    average_order_value: float
    active_customers: int
    payment_success_rate: float | None
    recent_transactions: list[TransactionOut]


class RevenuePoint(BaseModel):
    bucket: datetime
    revenue: float
    paid_revenue: float
    orders: int


class RevenueOut(BaseModel):
    granularity: str
    points: list[RevenuePoint]


class OrdersPage(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int


class TopProduct(BaseModel):
    product_id: str
    category: str
    units: int
    revenue: float
    views: int
    conversion_rate: float | None


class TopProductsOut(BaseModel):
    items: list[TopProduct]


class CategoryRow(BaseModel):
    category: str
    orders: int
    units: int
    revenue: float
    share: float


class CategoriesOut(BaseModel):
    items: list[CategoryRow]


class CountryRow(BaseModel):
    country: str
    orders: int
    revenue: float
    share: float


class CountriesOut(BaseModel):
    items: list[CountryRow]


class PaymentSummary(BaseModel):
    total: int
    success: int
    failed: int
    pending: int
    success_rate: float | None
    paid_amount: float


class PaymentPoint(BaseModel):
    bucket: datetime
    total: int
    success: int


class PaymentsOut(BaseModel):
    summary: PaymentSummary
    series: list[PaymentPoint]


class CustomerPoint(BaseModel):
    bucket: datetime
    buyers: int
    new: int
    returning: int
    activities: int
    views: int


class TopCustomer(BaseModel):
    customer_id: str
    country: str | None
    orders: int
    revenue: float


class CustomersOut(BaseModel):
    active_customers: int
    new_customers: int
    returning_customers: int
    series: list[CustomerPoint]
    top_customers: list[TopCustomer]


class EventOut(BaseModel):
    event_id: str
    event_type: str
    event_ts: datetime
    customer_id: str | None
    product_id: str | None
    order_id: str | None
    total_amount: float | None
    payment_status: str | None
    category: str | None
    country: str | None


class EventsOut(BaseModel):
    items: list[EventOut]


class StreamPoint(BaseModel):
    bucket: datetime
    events: int
    invalid: int


class StreamStatusOut(BaseModel):
    status: str  # healthy | degraded | down | idle
    last_event_at: datetime | None
    lag_seconds: float | None
    processed_total: int
    invalid_total: int
    events_per_second: float
    series: list[StreamPoint]


class HealthOut(BaseModel):
    status: str
    database: str
