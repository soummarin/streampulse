import type { ReactNode } from 'react'

export interface Column<T> { header: string; cell: (row: T) => ReactNode; align?: 'right' }

export function DataTable<T>({ columns, rows, rowKey }: { columns: Column<T>[]; rows: T[]; rowKey: (r: T) => string }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-surface-line text-xs uppercase tracking-wide text-ink-soft">
            {columns.map((c) => <th key={c.header} className={`px-3 py-2 font-medium ${c.align === 'right' ? 'text-right' : ''}`}>{c.header}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={rowKey(r)} className="border-b border-surface-line/60 last:border-0 hover:bg-surface-muted/60">
              {columns.map((c) => <td key={c.header} className={`num px-3 py-2 ${c.align === 'right' ? 'text-right' : ''}`}>{c.cell(r)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const TONES: Record<string, string> = {
  paid: 'bg-emerald-50 text-emerald-700', success: 'bg-emerald-50 text-emerald-700', healthy: 'bg-emerald-50 text-emerald-700',
  created: 'bg-slate-100 text-slate-700', pending: 'bg-amber-50 text-amber-700', degraded: 'bg-amber-50 text-amber-700',
  payment_failed: 'bg-red-50 text-red-700', failed: 'bg-red-50 text-red-700', down: 'bg-red-50 text-red-700',
  idle: 'bg-slate-100 text-slate-700',
}
export function Badge({ value }: { value: string }) {
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${TONES[value] ?? 'bg-slate-100 text-slate-700'}`}>{value.replace('_', ' ')}</span>
}
