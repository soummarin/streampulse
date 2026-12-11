// Mirrors backend/app/schemas.py
export interface Transaction {
  order_id: string
  customer_id: string
  total_amount: number
  status: 'created' | 'paid' | 'payment_failed'
  country: string | null
  created_at: string
}
export interface Overview {
  range: { start: string; end: string }
  total_revenue: number
  paid_revenue: number
  total_orders: number
  average_order_value: number
  active_customers: number
  payment_success_rate: number | null
  recent_transactions: Transaction[]
}
export interface RevenuePoint { bucket: string; revenue: number; paid_revenue: number; orders: number }
export interface RevenueSeries { granularity: 'minute' | 'hour' | 'day'; points: RevenuePoint[] }
export interface TopProduct {
  product_id: string; category: string; units: number; revenue: number; views: number
  conversion_rate: number | null
}
export interface CategoryRow { category: string; orders: number; units: number; revenue: number; share: number }
export interface CountryRow { country: string; orders: number; revenue: number; share: number }
export interface PaymentsOut {
  summary: { total: number; success: number; failed: number; pending: number; success_rate: number | null; paid_amount: number }
  series: { bucket: string; total: number; success: number }[]
}
export interface CustomerPoint { bucket: string; buyers: number; new: number; returning: number; activities: number; views: number }
export interface CustomersOut {
  active_customers: number; new_customers: number; returning_customers: number
  series: CustomerPoint[]
  top_customers: { customer_id: string; country: string | null; orders: number; revenue: number }[]
}
export interface StreamEvent {
  event_id: string; event_type: string; event_ts: string; customer_id: string | null
  product_id: string | null; order_id: string | null; total_amount: number | null
  payment_status: string | null; category: string | null; country: string | null
}
export interface StreamStatus {
  status: 'healthy' | 'degraded' | 'down' | 'idle'
  last_event_at: string | null; lag_seconds: number | null
  processed_total: number; invalid_total: number; events_per_second: number
  series: { bucket: string; events: number; invalid: number }[]
}
