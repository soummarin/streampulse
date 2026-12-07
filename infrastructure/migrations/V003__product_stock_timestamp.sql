-- Stock freshness needs its own timestamp: products.updated_at tracks any product touch,
-- so using it to order inventory events dropped stock updates that preceded a later view event.
ALTER TABLE products ADD COLUMN stock_updated_at TIMESTAMPTZ;
