-- Rebuild minute aggregates from processed_events for a trailing window.
-- Reconciles late events that arrived after the Spark watermark closed their window.
-- Mirrors the aggregation in spark/streaming/job.py (aggregate_windows).
-- Params: %(hours)s
BEGIN;
DELETE FROM agg_minute_facts
 WHERE window_start >= date_trunc('minute', now()) - make_interval(hours => %(hours)s);

INSERT INTO agg_minute_facts
    (window_start, product_id, category, country, orders, units, revenue, views,
     payments_total, payments_success, paid_revenue, activities, events_total)
SELECT date_trunc('minute', event_ts),
       COALESCE(product_id, 'n/a'), COALESCE(category, 'unknown'), UPPER(COALESCE(country, 'XX')),
       COUNT(*) FILTER (WHERE event_type = 'order_created'),
       COALESCE(SUM(quantity) FILTER (WHERE event_type = 'order_created'), 0),
       COALESCE(SUM(total_amount) FILTER (WHERE event_type = 'order_created'), 0),
       COUNT(*) FILTER (WHERE event_type = 'product_view'),
       COUNT(*) FILTER (WHERE event_type = 'payment_processed'),
       COUNT(*) FILTER (WHERE event_type = 'payment_processed' AND payment_status = 'success'),
       COALESCE(SUM(total_amount) FILTER (WHERE event_type = 'payment_processed'
                                          AND payment_status = 'success'), 0),
       COUNT(*) FILTER (WHERE event_type = 'customer_activity'),
       COUNT(*)
  FROM processed_events
 WHERE event_ts >= date_trunc('minute', now()) - make_interval(hours => %(hours)s)
 GROUP BY 1, 2, 3, 4;
COMMIT;
