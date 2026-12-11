-- Singular test: settled revenue can never exceed booked revenue. Returns offending rows.
select * from {{ ref('mart_revenue_daily') }} where paid_revenue > gross_revenue
