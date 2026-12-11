# API
Base: `http://localhost:8000` (also proxied at `:3000/api`). Interactive docs: `/docs`.

| Endpoint | Params |
|---|---|
| GET /health | – |
| GET /api/overview | start, end |
| GET /api/revenue | start, end, granularity=auto\|minute\|hour\|day |
| GET /api/orders | start, end, page, page_size≤100, status, country |
| GET /api/products/top | start, end, limit, metric=revenue\|units\|views, category |
| GET /api/categories, /api/countries | start, end |
| GET /api/payments | start, end, granularity |
| GET /api/customers | start, end, granularity, top |
| GET /api/events/recent | limit≤200, event_type |
| GET /api/stream/status | – |

Error shape: `{"error":{"code":"validation_error","message":"Invalid request","details":[{"field":"page","message":"..."}]}}`.
