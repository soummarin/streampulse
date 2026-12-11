select
    order_id, customer_id, status, total_amount, country, created_at,
    cast(created_at at time zone 'UTC' as date) as order_date
from {{ source('streampulse', 'orders') }}
