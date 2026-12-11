-- Successful payments must match their order total (allowing 1 cent).
select p.payment_id
from {{ ref('stg_payments') }} p
join {{ ref('stg_orders') }} o using (order_id)
where p.payment_status = 'success' and abs(p.amount - o.total_amount) > 0.01
