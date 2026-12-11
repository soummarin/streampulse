export const money = (n: number, compact = false) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency', currency: 'USD', maximumFractionDigits: compact ? 1 : 2,
    notation: compact ? 'compact' : 'standard',
  }).format(n)
export const int = (n: number) => new Intl.NumberFormat('en-US').format(Math.round(n))
export const pct = (n: number | null | undefined, digits = 1) => (n == null ? '—' : `${(n * 100).toFixed(digits)}%`)

export function bucketLabel(iso: string, granularity: 'minute' | 'hour' | 'day' = 'hour'): string {
  const d = new Date(iso)
  if (granularity === 'day') return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
  if (granularity === 'hour' && d.getHours() === 0) return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
  return d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false })
}
export const timeLabel = (iso: string) =>
  new Date(iso).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
