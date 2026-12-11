select
    event_id, event_type, event_ts, customer_id, product_id, order_id,
    total_amount, payment_status, category, country,
    cast(event_ts at time zone 'UTC' as date) as event_date
from {{ source('streampulse', 'processed_events') }}
