import type { ReactNode } from 'react'

export const CHART = { brand: '#2f5be7', teal: '#0f9d8a', amber: '#d98a1b', slate: '#64748b', grid: '#e5e7eb', red: '#c2410c' }
export const AXIS = { fontSize: 11, fill: '#64748b' }

export function Card({ title, subtitle, action, children, className = '' }: {
  title?: string; subtitle?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return (
    <section className={`rounded-xl border border-surface-line bg-surface ${className}`}>
      {title && (
        <header className="flex items-start justify-between gap-3 border-b border-surface-line px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold">{title}</h2>
            {subtitle && <p className="text-xs text-ink-soft">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  )
}

export function KpiCard({ label, value, hint, loading, error }: {
  label: string; value?: string; hint?: string; loading?: boolean; error?: boolean
}) {
  return (
    <div className="rounded-xl border border-surface-line bg-surface p-4" data-testid={`kpi-${label}`}>
      <p className="text-xs font-medium uppercase tracking-wide text-ink-soft">{label}</p>
      {loading ? <div className="mt-2 h-7 w-24 animate-pulse rounded bg-surface-line" aria-label="loading" />
        : error ? <p className="mt-2 text-sm text-red-700">Unavailable</p>
        : <p className="num mt-1 text-2xl font-semibold tracking-tight">{value}</p>}
      {hint && !loading && !error && <p className="mt-1 text-xs text-ink-soft">{hint}</p>}
    </div>
  )
}

export function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="mb-5">
      <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
      <p className="text-sm text-ink-soft">{description}</p>
    </div>
  )
}

export function ChartBox({ children, height = 280 }: { children: ReactNode; height?: number }) {
  return <div style={{ height }} className="w-full min-w-0">{children}</div>
}
