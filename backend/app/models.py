"""ORM mappings of the tables created by infrastructure/migrations (read-only use)."""
from datetime import datetime

from sqlalchemy import (BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String,
                        Text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

TS = DateTime(timezone=True)
MONEY = Numeric(14, 2)


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"
    customer_id: Mapped[str] = mapped_column(String, primary_key=True)
    country: Mapped[str | None] = mapped_column(String(2))
    first_seen_at: Mapped[datetime] = mapped_column(TS)
    last_seen_at: Mapped[datetime] = mapped_column(TS)


class Product(Base):
    __tablename__ = "products"
    product_id: Mapped[str] = mapped_column(String, primary_key=True)
    category: Mapped[str] = mapped_column(String)
    unit_price: Mapped[float] = mapped_column(MONEY)
    stock_level: Mapped[int | None] = mapped_column(Integer)
    stock_updated_at: Mapped[datetime | None] = mapped_column(TS)
    updated_at: Mapped[datetime] = mapped_column(TS)


class Order(Base):
    __tablename__ = "orders"
    order_id: Mapped[str] = mapped_column(String, primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"))
    status: Mapped[str] = mapped_column(String)
    total_amount: Mapped[float] = mapped_column(MONEY)
    country: Mapped[str | None] = mapped_column(String(2))
    created_at: Mapped[datetime] = mapped_column(TS)
    updated_at: Mapped[datetime] = mapped_column(TS)


class OrderItem(Base):
    __tablename__ = "order_items"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.order_id"), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(MONEY)
    line_total: Mapped[float] = mapped_column(MONEY)
    __table_args__ = (CheckConstraint("quantity > 0"),)


class Payment(Base):
    __tablename__ = "payments"
    payment_id: Mapped[str] = mapped_column(String, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.order_id"))
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"))
    amount: Mapped[float] = mapped_column(MONEY)
    status: Mapped[str] = mapped_column(String)
    processed_at: Mapped[datetime] = mapped_column(TS)


class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    event_id: Mapped[str] = mapped_column(String, primary_key=True)
    event_type: Mapped[str] = mapped_column(String)
    event_ts: Mapped[datetime] = mapped_column(TS)
    customer_id: Mapped[str | None] = mapped_column(String)
    product_id: Mapped[str | None] = mapped_column(String)
    order_id: Mapped[str | None] = mapped_column(String)
    quantity: Mapped[int | None] = mapped_column(Integer)
    unit_price: Mapped[float | None] = mapped_column(MONEY)
    total_amount: Mapped[float | None] = mapped_column(MONEY)
    payment_status: Mapped[str | None] = mapped_column(String)
    category: Mapped[str | None] = mapped_column(String)
    country: Mapped[str | None] = mapped_column(String(2))
    processed_at: Mapped[datetime] = mapped_column(TS)


class InvalidEvent(Base):
    __tablename__ = "invalid_events"
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    source_topic: Mapped[str | None] = mapped_column(String)
    raw_payload: Mapped[str | None] = mapped_column(Text)
    errors: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(TS)
    dlq_offset: Mapped[str | None] = mapped_column(String, unique=True)


class AggMinuteFact(Base):
    __tablename__ = "agg_minute_facts"
    window_start: Mapped[datetime] = mapped_column(TS, primary_key=True)
    product_id: Mapped[str] = mapped_column(String, primary_key=True)
    category: Mapped[str] = mapped_column(String, primary_key=True)
    country: Mapped[str] = mapped_column(String, primary_key=True)
    orders: Mapped[int] = mapped_column(Integer)
    units: Mapped[int] = mapped_column(Integer)
    revenue: Mapped[float] = mapped_column(MONEY)
    views: Mapped[int] = mapped_column(Integer)
    payments_total: Mapped[int] = mapped_column(Integer)
    payments_success: Mapped[int] = mapped_column(Integer)
    paid_revenue: Mapped[float] = mapped_column(MONEY)
    activities: Mapped[int] = mapped_column(Integer)
    events_total: Mapped[int] = mapped_column(Integer)
