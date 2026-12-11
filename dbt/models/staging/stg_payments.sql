select payment_id, order_id, customer_id, amount, status as payment_status, processed_at
from {{ source('streampulse', 'payments') }}
