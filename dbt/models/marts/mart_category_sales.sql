select
    o.order_date, p.category,
    count(distinct i.order_id) as orders,
    sum(i.quantity) as units,
    sum(i.line_total) as revenue
from {{ ref('stg_order_items') }} i
join {{ ref('stg_orders') }} o using (order_id)
join {{ ref('stg_products') }} p using (product_id)
group by o.order_date, p.category
