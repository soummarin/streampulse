import { Area, AreaChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Overview as OverviewData, RevenueSeries, Transaction } from '../api/types'
import { AXIS, CHART, Card, ChartBox, KpiCard, PageHeader } from '../components/Card'
import { Badge, DataTable } from '../components/DataTable'
import { bucketLabel, int, money, pct, timeLabel } from '../components/format'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'

export default function Overview() {
  const ov = useApi<OverviewData>('/api/overview')
  const rev = useApi<RevenueSeries>('/api/revenue')
  const d = ov.data
  const kpi = { loading: ov.isPending, error: ov.isError }
  return (
    <>
      <PageHeader title="Overview" description="Real-time commerce performance across all channels." />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <KpiCard label="Total revenue" value={d && money(d.total_revenue, true)} hint={d && `${money(d.paid_revenue, true)} settled`} {...kpi} />
        <KpiCard label="Total orders" value={d && int(d.total_orders)} {...kpi} />
        <KpiCard label="Avg. order value" value={d && money(d.average_order_value)} {...kpi} />
        <KpiCard label="Active customers" value={d && int(d.active_customers)} {...kpi} />
        <KpiCard label="Payment success" value={d && pct(d.payment_success_rate)} {...kpi} />
      </div>
      <div className="mt-4 grid gap-4">
        <Card title="Revenue trend" subtitle="Booked vs. settled revenue">
          <Async q={rev} isEmpty={(r) => r.points.length === 0}>
            {(r) => (
              <ChartBox>
                <ResponsiveContainer>
                  <AreaChart data={r.points}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="bucket" tickFormatter={(v: string) => bucketLabel(v, r.granularity)} tick={AXIS} minTickGap={32} />
                    <YAxis tick={AXIS} tickFormatter={(v: number) => money(v, true)} width={56} />
                    <Tooltip labelFormatter={(v) => bucketLabel(String(v), r.granularity)} formatter={(v) => money(Number(v))} />
                    <Legend />
                    <Area type="monotone" dataKey="revenue" name="Booked" stroke={CHART.brand} fill={CHART.brand} fillOpacity={0.12} />
                    <Area type="monotone" dataKey="paid_revenue" name="Settled" stroke={CHART.teal} fill={CHART.teal} fillOpacity={0.1} />
                  </AreaChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Recent transactions">
          <Async q={ov} isEmpty={(o) => o.recent_transactions.length === 0}>
            {(o) => (
              <DataTable<Transaction> rows={o.recent_transactions} rowKey={(r) => r.order_id} columns={[
                { header: 'Order', cell: (r) => <span className="font-mono text-xs">{r.order_id}</span> },
                { header: 'Customer', cell: (r) => r.customer_id },
                { header: 'Country', cell: (r) => r.country ?? '—' },
                { header: 'Status', cell: (r) => <Badge value={r.status} /> },
                { header: 'Time', cell: (r) => timeLabel(r.created_at) },
                { header: 'Amount', align: 'right', cell: (r) => money(r.total_amount) },
              ]} />
            )}
          </Async>
        </Card>
      </div>
    </>
  )
}
