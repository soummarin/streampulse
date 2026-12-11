select customer_id, country, first_seen_at, last_seen_at
from {{ source('streampulse', 'customers') }}
