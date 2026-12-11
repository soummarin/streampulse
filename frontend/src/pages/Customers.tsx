import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { CustomersOut } from '../api/types'
import { AXIS, CHART, Card, ChartBox, KpiCard, PageHeader } from '../components/Card'
import { DataTable } from '../components/DataTable'
import { bucketLabel, int, money } from '../components/format'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'

export default function Customers() {
  const q = useApi<CustomersOut>('/api/customers', { top: 10 })
  const d = q.data
  const kpi = { loading: q.isPending, error: q.isError }
  return (
    <>
      <PageHeader title="Customer analytics" description="Who is active, who is new, and who keeps coming back." />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <KpiCard label="Active customers" value={d && int(d.active_customers)} hint="Any event in range" {...kpi} />
        <KpiCard label="New buyers" value={d && int(d.new_customers)} hint="First order in range" {...kpi} />
        <KpiCard label="Returning buyers" value={d && int(d.returning_customers)} hint="Ordered before range" {...kpi} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="New vs returning buyers">
          <Async q={q} isEmpty={(c) => c.series.length === 0}>
            {(c) => (
              <ChartBox>
                <ResponsiveContainer>
                  <BarChart data={c.series}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="bucket" tickFormatter={(v: string) => bucketLabel(v, 'hour')} tick={AXIS} minTickGap={32} />
                    <YAxis tick={AXIS} allowDecimals={false} width={36} />
                    <Tooltip labelFormatter={(v) => bucketLabel(String(v), 'hour')} />
                    <Legend />
                    <Bar dataKey="new" name="New" stackId="a" fill={CHART.brand} />
                    <Bar dataKey="returning" name="Returning" stackId="a" fill={CHART.teal} radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Customer activity" subtitle="Sessions and product views">
          <Async q={q} isEmpty={(c) => c.series.length === 0}>
            {(c) => (
              <ChartBox>
                <ResponsiveContainer>
                  <LineChart data={c.series}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="bucket" tickFormatter={(v: string) => bucketLabel(v, 'hour')} tick={AXIS} minTickGap={32} />
                    <YAxis tick={AXIS} width={40} />
                    <Tooltip labelFormatter={(v) => bucketLabel(String(v), 'hour')} />
                    <Legend />
                    <Line type="monotone" dataKey="activities" name="Sessions" stroke={CHART.amber} dot={false} strokeWidth={2} />
                    <Line type="monotone" dataKey="views" name="Product views" stroke={CHART.slate} dot={false} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Top customers by revenue" className="lg:col-span-2">
          <Async q={q} isEmpty={(c) => c.top_customers.length === 0}>
            {(c) => (
              <DataTable rows={c.top_customers} rowKey={(r) => r.customer_id} columns={[
                { header: 'Customer', cell: (r) => <span className="font-mono text-xs">{r.customer_id}</span> },
                { header: 'Country', cell: (r) => r.country ?? '—' },
                { header: 'Orders', align: 'right', cell: (r) => int(r.orders) },
                { header: 'Revenue', align: 'right', cell: (r) => money(r.revenue) },
              ]} />
            )}
          </Async>
        </Card>
      </div>
    </>
  )
}
