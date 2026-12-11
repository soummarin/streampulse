select
    c.customer_id, c.country,
    coalesce(co.orders, 0) as orders,
    coalesce(co.gross_revenue, 0) as gross_revenue,
    coalesce(co.paid_revenue, 0) as paid_revenue,
    co.first_order_at, co.last_order_at,
    case when coalesce(co.orders, 0) = 0 then 'prospect'
         when co.orders = 1 then 'new'
         else 'returning' end as segment
from {{ ref('stg_customers') }} c
left join {{ ref('int_customer_orders') }} co using (customer_id)
