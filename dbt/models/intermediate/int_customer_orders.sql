select
    customer_id,
    count(*) as orders,
    sum(total_amount) as gross_revenue,
    sum(case when is_paid then total_amount else 0 end) as paid_revenue,
    min(created_at) as first_order_at,
    max(created_at) as last_order_at
from {{ ref('int_orders_enriched') }}
group by customer_id
