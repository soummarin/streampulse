import type { UseQueryResult } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { Async, EmptyState, ErrorState, Loading } from './States'
import { KpiCard } from './Card'


describe('states', () => {
  it('shows loading', () => {
    render(<Loading />)
    expect(screen.getByRole('status')).toBeInTheDocument()
  })
  it('shows an error with retry', () => {
    const retry = vi.fn()
    render(<ErrorState error={new Error('boom')} onRetry={retry} />)
    expect(screen.getByRole('alert')).toHaveTextContent('boom')
    screen.getByText('Retry').click()
    expect(retry).toHaveBeenCalled()
  })
  it('shows empty state', () => {
    render(<EmptyState message="No orders" />)
    expect(screen.getByText('No orders')).toBeInTheDocument()
  })
  it('Async renders each phase', () => {
    const base = { refetch: vi.fn() }
    const mk = <T,>(o: object) => ({ ...base, ...o }) as unknown as UseQueryResult<T>
    const { rerender } = render(<Async q={mk<number[]>({ isPending: true })}>{() => <p>data</p>}</Async>)
    expect(screen.getByRole('status')).toBeInTheDocument()
    rerender(<Async q={mk<number[]>({ isPending: false, isError: true, error: new Error('x') })}>{() => <p>data</p>}</Async>)
    expect(screen.getByRole('alert')).toBeInTheDocument()
    rerender(<Async q={mk<number[]>({ isPending: false, isError: false, data: [] })} isEmpty={(d: number[]) => d.length === 0}>{() => <p>data</p>}</Async>)
    expect(screen.getByText('Nothing to show')).toBeInTheDocument()
    rerender(<Async q={mk<number[]>({ isPending: false, isError: false, data: [1] })}>{() => <p>data</p>}</Async>)
    expect(screen.getByText('data')).toBeInTheDocument()
  })
  it('KpiCard renders value, loading and error', () => {
    const { rerender } = render(<KpiCard label="Orders" value="42" />)
    expect(screen.getByText('42')).toBeInTheDocument()
    rerender(<KpiCard label="Orders" loading />)
    expect(screen.getByLabelText('loading')).toBeInTheDocument()
    rerender(<KpiCard label="Orders" error />)
    expect(screen.getByText('Unavailable')).toBeInTheDocument()
  })
})
