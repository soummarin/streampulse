select
    o.order_date,
    count(*) as orders,
    sum(o.total_amount) as gross_revenue,
    sum(case when o.is_paid then o.total_amount else 0 end) as paid_revenue,
    round(avg(o.total_amount), 2) as avg_order_value,
    count(*) filter (where o.payment_status = 'success') as successful_payments,
    count(*) filter (where o.payment_status <> 'none') as payments_attempted,
    round(count(*) filter (where o.payment_status = 'success')::numeric
          / nullif(count(*) filter (where o.payment_status <> 'none'), 0), 4) as payment_success_rate
from {{ ref('int_orders_enriched') }} o
group by o.order_date
