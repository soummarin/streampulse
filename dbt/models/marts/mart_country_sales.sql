select
    country,
    count(*) as orders,
    sum(total_amount) as gross_revenue,
    sum(case when is_paid then total_amount else 0 end) as paid_revenue,
    count(distinct customer_id) as customers
from {{ ref('int_orders_enriched') }}
where country is not null
group by country
