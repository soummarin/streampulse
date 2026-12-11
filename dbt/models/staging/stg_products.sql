select product_id, category, unit_price, stock_level
from {{ source('streampulse', 'products') }}
