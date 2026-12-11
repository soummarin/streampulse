import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { CategoryRow, CountryRow, RevenueSeries } from '../api/types'
import { AXIS, CHART, Card, ChartBox, PageHeader } from '../components/Card'
import { bucketLabel, int, money, pct } from '../components/format'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'

export default function Sales() {
  const rev = useApi<RevenueSeries>('/api/revenue')
  const cats = useApi<{ items: CategoryRow[] }>('/api/categories')
  const geo = useApi<{ items: CountryRow[] }>('/api/countries')
  return (
    <>
      <PageHeader title="Sales analytics" description="Revenue, order volume and where sales come from." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Revenue over time">
          <Async q={rev} isEmpty={(r) => r.points.length === 0}>
            {(r) => (
              <ChartBox>
                <ResponsiveContainer>
                  <LineChart data={r.points}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="bucket" tickFormatter={(v: string) => bucketLabel(v, r.granularity)} tick={AXIS} minTickGap={32} />
                    <YAxis tick={AXIS} tickFormatter={(v: number) => money(v, true)} width={56} />
                    <Tooltip labelFormatter={(v) => bucketLabel(String(v), r.granularity)} formatter={(v) => money(Number(v))} />
                    <Line type="monotone" dataKey="revenue" name="Revenue" stroke={CHART.brand} dot={false} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Orders over time">
          <Async q={rev} isEmpty={(r) => r.points.length === 0}>
            {(r) => (
              <ChartBox>
                <ResponsiveContainer>
                  <BarChart data={r.points}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="bucket" tickFormatter={(v: string) => bucketLabel(v, r.granularity)} tick={AXIS} minTickGap={32} />
                    <YAxis tick={AXIS} allowDecimals={false} width={40} />
                    <Tooltip labelFormatter={(v) => bucketLabel(String(v), r.granularity)} />
                    <Bar dataKey="orders" name="Orders" fill={CHART.teal} radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Sales by category">
          <Async q={cats} isEmpty={(c) => c.items.length === 0}>
            {(c) => (
              <ChartBox>
                <ResponsiveContainer>
                  <BarChart data={c.items} layout="vertical" margin={{ left: 24 }}>
                    <CartesianGrid stroke={CHART.grid} horizontal={false} />
                    <XAxis type="number" tick={AXIS} tickFormatter={(v: number) => money(v, true)} />
                    <YAxis type="category" dataKey="category" tick={AXIS} width={100} />
                    <Tooltip formatter={(v) => money(Number(v))} />
                    <Bar dataKey="revenue" name="Revenue" fill={CHART.brand} radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
        <Card title="Geographic distribution" subtitle="Revenue by customer country">
          <Async q={geo} isEmpty={(g) => g.items.length === 0}>
            {(g) => (
              <ul className="space-y-2" aria-label="Revenue by country">
                {g.items.map((c) => (
                  <li key={c.country} className="text-sm">
                    <div className="mb-1 flex justify-between">
                      <span className="font-medium">{c.country}</span>
                      <span className="num text-ink-soft">{money(c.revenue, true)} · {int(c.orders)} orders · {pct(c.share, 0)}</span>
                    </div>
                    <div className="h-1.5 rounded bg-surface-line">
                      <div className="h-1.5 rounded bg-brand" style={{ width: `${Math.max(2, c.share * 100)}%` }} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Async>
        </Card>
      </div>
    </>
  )
}
