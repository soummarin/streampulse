select order_id, product_id, quantity, unit_price, line_total
from {{ source('streampulse', 'order_items') }}
