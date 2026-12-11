# Database schema
```mermaid
erDiagram
  customers ||--o{ orders : places
  orders ||--|{ order_items : contains
  products ||--o{ order_items : "sold as"
  orders ||--o{ payments : "paid by"
  raw_events ||--|| processed_events : "validated as"
```
Tables: `customers`, `products`, `orders`, `order_items`, `payments`, `raw_events`, `processed_events`, `invalid_events`, `agg_minute_facts` (PK window_start+product+category+country), `pipeline_health_checks`, `schema_migrations`. Constraints: PK/FK everywhere, CHECKs on status/amount/quantity; indexes on time columns, customer, product, category. Migrations: `infrastructure/migrations/V001__core_schema.sql`, `V002__aggregates.sql`, `V003__product_stock_timestamp.sql`.
dbt output schemas: `staging` (views), `analytics` (marts: revenue_daily, product_performance, category_sales, customer_analytics, country_sales).
