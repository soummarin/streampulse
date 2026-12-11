-- One row per order with its latest payment outcome and primary product.
with latest_payment as (
    select distinct on (order_id) order_id, payment_status, processed_at as paid_at
    from {{ ref('stg_payments') }}
    order by order_id, processed_at desc
),
items as (
    select order_id, sum(quantity) as units, min(product_id) as product_id
    from {{ ref('stg_order_items') }}
    group by order_id
)
select
    o.order_id, o.customer_id, o.order_date, o.created_at, o.country, o.total_amount,
    o.status as order_status,
    coalesce(p.payment_status, 'none') as payment_status,
    (o.status = 'paid') as is_paid,
    coalesce(i.units, 0) as units,
    i.product_id
from {{ ref('stg_orders') }} o
left join latest_payment p using (order_id)
left join items i using (order_id)
