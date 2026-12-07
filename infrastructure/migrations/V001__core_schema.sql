-- Core operational schema. Written by Spark Structured Streaming, read by API and dbt.
CREATE TABLE customers (
    customer_id   TEXT PRIMARY KEY,
    country       CHAR(2),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at  TIMESTAMPTZ NOT NULL,
    CONSTRAINT customers_seen_order CHECK (last_seen_at >= first_seen_at)
);

CREATE TABLE products (
    product_id  TEXT PRIMARY KEY,
    category    TEXT NOT NULL,
    unit_price  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    stock_level INTEGER CHECK (stock_level >= 0),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_products_category ON products (category);

CREATE TABLE orders (
    order_id     TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL REFERENCES customers (customer_id),
    status       TEXT NOT NULL DEFAULT 'created'
                 CHECK (status IN ('created', 'paid', 'payment_failed')),
    total_amount NUMERIC(12,2) NOT NULL CHECK (total_amount >= 0),
    country      CHAR(2),
    created_at   TIMESTAMPTZ NOT NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_orders_created_at ON orders (created_at DESC);
CREATE INDEX idx_orders_customer ON orders (customer_id, created_at);
CREATE INDEX idx_orders_status ON orders (status);

CREATE TABLE order_items (
    order_id   TEXT NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products (product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(12,2) NOT NULL CHECK (line_total >= 0),
    PRIMARY KEY (order_id, product_id)
);
CREATE INDEX idx_order_items_product ON order_items (product_id);

CREATE TABLE payments (
    payment_id   TEXT PRIMARY KEY,           -- = event_id of the payment event
    order_id     TEXT NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    customer_id  TEXT NOT NULL REFERENCES customers (customer_id),
    amount       NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    status       TEXT NOT NULL CHECK (status IN ('success', 'failed', 'pending')),
    processed_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_payments_order ON payments (order_id);
CREATE INDEX idx_payments_processed_at ON payments (processed_at DESC);

CREATE TABLE raw_events (
    event_id    TEXT PRIMARY KEY,
    topic       TEXT NOT NULL,
    payload     JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE processed_events (
    event_id       TEXT PRIMARY KEY REFERENCES raw_events (event_id),
    event_type     TEXT NOT NULL,
    event_ts       TIMESTAMPTZ NOT NULL,
    customer_id    TEXT,
    product_id     TEXT,
    order_id       TEXT,
    quantity       INTEGER,
    unit_price     NUMERIC(12,2),
    total_amount   NUMERIC(12,2),
    payment_status TEXT,
    category       TEXT,
    country        CHAR(2),
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_pe_event_ts ON processed_events (event_ts DESC);
CREATE INDEX idx_pe_type_ts ON processed_events (event_type, event_ts DESC);
CREATE INDEX idx_pe_processed_at ON processed_events (processed_at DESC);
CREATE INDEX idx_pe_customer ON processed_events (customer_id);

CREATE TABLE invalid_events (
    id          BIGSERIAL PRIMARY KEY,
    source_topic TEXT,
    raw_payload TEXT,
    errors      TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    dlq_offset  TEXT UNIQUE                   -- partition:offset of DLQ record, makes the sink idempotent
);
CREATE INDEX idx_invalid_received_at ON invalid_events (received_at DESC);
