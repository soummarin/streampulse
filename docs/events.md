# Event payloads
```json
{"event_id":"2f0c…","event_type":"order_created","timestamp":"2025-01-01T10:00:00.123Z","customer_id":"C00012","product_id":"P0007","order_id":"O04200000123","quantity":2,"unit_price":49.9,"total_amount":99.8,"category":"Sports","country":"US"}
{"event_id":"9a1b…","event_type":"payment_processed","timestamp":"2025-01-01T10:00:04.800Z","customer_id":"C00012","product_id":"P0007","order_id":"O04200000123","total_amount":99.8,"payment_status":"success","category":"Sports","country":"US"}
{"event_id":"…","event_type":"product_view","timestamp":"…","customer_id":"C00003","product_id":"P0001","category":"Electronics","country":"GB"}
{"event_id":"…","event_type":"customer_activity","timestamp":"…","customer_id":"C00003","country":"GB"}
{"event_id":"…","event_type":"inventory_update","timestamp":"…","product_id":"P0001","category":"Electronics","quantity":120,"unit_price":310.5}
```
Validation rules live in `data-generator/streampulse/schema.py` (Python) and are mirrored in `spark/streaming/job.py`; an integration test checks they agree.
Dead-letter record: `{"original": "<raw message>", "topic": "sp.orders", "errors": ["quantity must be > 0"], "failed_at": "…"}`.
