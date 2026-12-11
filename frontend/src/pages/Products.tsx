import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { CategoryRow, TopProduct } from '../api/types'
import { AXIS, CHART, Card, ChartBox, PageHeader } from '../components/Card'
import { DataTable } from '../components/DataTable'
import { int, money, pct } from '../components/format'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'

type Metric = 'revenue' | 'units' | 'views'

export default function Products() {
  const [metric, setMetric] = useState<Metric>('revenue')
  const top = useApi<{ items: TopProduct[] }>('/api/products/top', { limit: 10, metric })
  const cats = useApi<{ items: CategoryRow[] }>('/api/categories')
  return (
    <>
      <PageHeader title="Product analytics" description="What sells, what gets viewed, and how well views convert." />
      <div className="grid gap-4">
        <Card title="Top-selling products" action={
          <select aria-label="Rank by" value={metric} onChange={(e) => setMetric(e.target.value as Metric)}
            className="rounded-md border border-surface-line bg-white px-2 py-1 text-xs">
            <option value="revenue">Revenue</option><option value="units">Units</option><option value="views">Views</option>
          </select>}>
          <Async q={top} isEmpty={(t) => t.items.length === 0}>
            {(t) => (
              <DataTable<TopProduct> rows={t.items} rowKey={(r) => r.product_id} columns={[
                { header: 'Product', cell: (r) => <span className="font-mono text-xs">{r.product_id}</span> },
                { header: 'Category', cell: (r) => r.category },
                { header: 'Units', align: 'right', cell: (r) => int(r.units) },
                { header: 'Views', align: 'right', cell: (r) => int(r.views) },
                { header: 'Order / view', align: 'right', cell: (r) => pct(r.conversion_rate) },
                { header: 'Revenue', align: 'right', cell: (r) => money(r.revenue) },
              ]} />
            )}
          </Async>
        </Card>
        <Card title="Category comparison" subtitle="Revenue and units sold">
          <Async q={cats} isEmpty={(c) => c.items.length === 0}>
            {(c) => (
              <ChartBox>
                <ResponsiveContainer>
                  <BarChart data={c.items}>
                    <CartesianGrid stroke={CHART.grid} vertical={false} />
                    <XAxis dataKey="category" tick={AXIS} />
                    <YAxis yAxisId="r" tick={AXIS} tickFormatter={(v: number) => money(v, true)} width={56} />
                    <YAxis yAxisId="u" orientation="right" tick={AXIS} width={40} />
                    <Tooltip />
                    <Legend />
                    <Bar yAxisId="r" dataKey="revenue" name="Revenue" fill={CHART.brand} radius={[3, 3, 0, 0]} />
                    <Bar yAxisId="u" dataKey="units" name="Units" fill={CHART.amber} radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </ChartBox>
            )}
          </Async>
        </Card>
      </div>
    </>
  )
}
