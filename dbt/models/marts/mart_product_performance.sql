with sales as (
    select i.product_id, sum(i.quantity) as units_sold, sum(i.line_total) as revenue,
           count(distinct i.order_id) as orders
    from {{ ref('stg_order_items') }} i
    group by i.product_id
),
views as (
    select product_id, count(*) as views
    from {{ ref('stg_events') }}
    where event_type = 'product_view'
    group by product_id
)
select
    p.product_id, p.category, p.unit_price, p.stock_level,
    coalesce(s.units_sold, 0) as units_sold,
    coalesce(s.revenue, 0) as revenue,
    coalesce(s.orders, 0) as orders,
    coalesce(v.views, 0) as views,
    round(coalesce(s.orders, 0)::numeric / nullif(v.views, 0), 4) as view_to_order_rate,
    rank() over (order by coalesce(s.revenue, 0) desc) as revenue_rank
from {{ ref('stg_products') }} p
left join sales s using (product_id)
left join views v using (product_id)
