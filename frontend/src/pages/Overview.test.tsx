import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RangeProvider } from '../hooks/useRange'
import Overview from './Overview'

const overview = {
  range: { start: '2025-01-01T00:00:00Z', end: '2025-01-02T00:00:00Z' },
  total_revenue: 12500, paid_revenue: 11000, total_orders: 100, average_order_value: 125,
  active_customers: 42, payment_success_rate: 0.9,
  recent_transactions: [{ order_id: 'O1', customer_id: 'C1', total_amount: 99.5, status: 'paid', country: 'US', created_at: '2025-01-01T10:00:00Z' }],
}

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}><MemoryRouter><RangeProvider><Overview /></RangeProvider></MemoryRouter></QueryClientProvider>)
}
afterEach(() => vi.restoreAllMocks())

describe('Overview page', () => {
  it('renders KPIs and transactions from the API (no hardcoded data)', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const u = String(url)
      const body = u.startsWith('/api/overview') ? overview : { granularity: 'hour', points: [] }
      return new Response(JSON.stringify(body), { status: 200 })
    })
    renderPage()
    expect(screen.getAllByLabelText('loading').length).toBeGreaterThan(0)
    await waitFor(() => expect(screen.getByTestId('kpi-Total orders')).toHaveTextContent('100'))
    expect(screen.getByTestId('kpi-Payment success')).toHaveTextContent('90.0%')
    expect(screen.getByText('O1')).toBeInTheDocument()
    expect(screen.getByText('Nothing to show')).toBeInTheDocument() // empty revenue series -> empty state
  })

  it('shows error states when the API fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ error: { message: 'DB down' } }), { status: 503 }))
    renderPage()
    await waitFor(() => expect(screen.getAllByRole('alert').length).toBeGreaterThan(0))
    expect(screen.getAllByText('DB down').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0)
  })
})
