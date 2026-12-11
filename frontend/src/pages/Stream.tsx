import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { StreamEvent, StreamStatus } from '../api/types'
import { AXIS, CHART, Card, ChartBox, KpiCard, PageHeader } from '../components/Card'
import { Badge, DataTable } from '../components/DataTable'
import { bucketLabel, int, money, timeLabel } from '../components/format'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'

export default function Stream() {
  const st = useApi<StreamStatus>('/api/stream/status', {}, { ranged: false, refetchMs: 3000 })
  const ev = useApi<{ items: StreamEvent[] }>('/api/events/recent', { limit: 15 }, { ranged: false, refetchMs: 3000 })
  const d = st.data
  const kpi = { loading: st.isPending, error: st.isError }
  return (
    <>
      <PageHeader title="Streaming monitor" description="Health of the Kafka → Spark → PostgreSQL pipeline (last 60 minutes, refreshes every 3s)." />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <div className="rounded-xl border border-surface-line bg-surface p-4" data-testid="pipeline-status">
          <p className="text-xs font-medium uppercase tracking-wide text-ink-soft">Pipeline status</p>
          <div className="mt-2">{d ? <Badge value={d.status} /> : st.isError ? <span className="text-sm text-red-700">Unavailable</span> : <span className="text-sm text-ink-soft">…</span>}</div>
          {d?.lag_seconds != null && <p className="mt-1 text-xs text-ink-soft">last event {Math.round(d.lag_seconds)}s ago</p>}
        </div>
        <KpiCard label="Incoming rate" value={d && `${d.events_per_second.toFixed(1)} ev/s`} {...kpi} />
        <KpiCard label="Processed events" value={d && int(d.processed_total)} {...kpi} />
        <KpiCard label="Invalid events" value={d && int(d.invalid_total)} hint="Routed to dead-letter topic" {...kpi} />
        <KpiCard label="Last event" value={d?.last_event_at ? timeLabel(d.last_event_at) : '—'} {...kpi} />
      </div>
      <div className="mt-4 grid gap-4">
        <Card title="Events per minute" subtitle="Processed vs. invalid">
          <Async q={st} isEmpty={(s) => s.series.length === 0} emptyMessage="No events have been processed in the last hour.">
            {(s) => (
              <ChartBox height={240}>
                <ResponsiveContainer>
                  <BarChart data={s.series}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="bucket" tickFormatter={(v: string) => bucketLabel(v, 'minute')} tick={AXIS} minTickGap={24} />
                    <YAxis tick={AXIS} allowDecimals={false} width={40} />
                    <Tooltip labelFormatter={(v) => bucketLabel(String(v), 'minute')} />
                    <Legend />
                    <Bar dataKey="events" name="Processed" fill={CHART.brand} stackId="e" />
                    <Bar dataKey="invalid" name="Invalid" fill={CHART.red} stackId="e" />
                  </BarChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Recent events">
          <Async q={ev} isEmpty={(e) => e.items.length === 0}>
            {(e) => (
              <DataTable<StreamEvent> rows={e.items} rowKey={(r) => r.event_id} columns={[
                { header: 'Time', cell: (r) => timeLabel(r.event_ts) },
                { header: 'Type', cell: (r) => <span className="font-mono text-xs">{r.event_type}</span> },
                { header: 'Customer', cell: (r) => r.customer_id ?? '—' },
                { header: 'Product', cell: (r) => r.product_id ?? '—' },
                { header: 'Payment', cell: (r) => (r.payment_status ? <Badge value={r.payment_status} /> : '—') },
                { header: 'Amount', align: 'right', cell: (r) => (r.total_amount == null ? '—' : money(r.total_amount)) },
              ]} />
            )}
          </Async>
        </Card>
      </div>
    </>
  )
}
