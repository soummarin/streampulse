-- Streaming aggregates: one row per 1-minute event-time window and (product, category, country).
-- Dashboards roll this table up to any coarser grain.
CREATE TABLE agg_minute_facts (
    window_start     TIMESTAMPTZ NOT NULL,
    product_id       TEXT NOT NULL,
    category         TEXT NOT NULL,
    country          TEXT NOT NULL,
    orders           INTEGER NOT NULL DEFAULT 0,
    units            INTEGER NOT NULL DEFAULT 0,
    revenue          NUMERIC(14,2) NOT NULL DEFAULT 0,      -- gross order value booked
    views            INTEGER NOT NULL DEFAULT 0,
    payments_total   INTEGER NOT NULL DEFAULT 0,
    payments_success INTEGER NOT NULL DEFAULT 0,
    paid_revenue     NUMERIC(14,2) NOT NULL DEFAULT 0,      -- settled (successful) payments
    activities       INTEGER NOT NULL DEFAULT 0,
    events_total     INTEGER NOT NULL DEFAULT 0,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (window_start, product_id, category, country)
);
CREATE INDEX idx_agg_window ON agg_minute_facts (window_start DESC);
CREATE INDEX idx_agg_category ON agg_minute_facts (category, window_start);
CREATE INDEX idx_agg_product ON agg_minute_facts (product_id, window_start);

CREATE TABLE pipeline_health_checks (
    id         BIGSERIAL PRIMARY KEY,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    check_name TEXT NOT NULL,
    status     TEXT NOT NULL CHECK (status IN ('ok', 'warn', 'fail')),
    detail     TEXT
);
CREATE INDEX idx_health_checked ON pipeline_health_checks (checked_at DESC);
