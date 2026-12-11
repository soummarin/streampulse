import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="animate-pulse space-y-3 p-4">
      <span className="sr-only">{label}</span>
      <div className="h-4 w-1/3 rounded bg-surface-line" />
      <div className="h-32 rounded bg-surface-line/70" />
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof Error ? error.message : 'Something went wrong'
  return (
    <div role="alert" className="flex flex-col items-start gap-2 p-4 text-sm">
      <p className="font-medium text-red-700">Couldn’t load this data</p>
      <p className="text-ink-soft">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="rounded-md border border-surface-line bg-white px-3 py-1.5 text-xs font-medium hover:bg-surface-muted">
          Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ message = 'No data for this period yet.' }: { message?: string }) {
  return (
    <div className="p-6 text-center text-sm text-ink-soft">
      <p className="font-medium text-ink">Nothing to show</p>
      <p>{message}</p>
    </div>
  )
}

/** Renders loading / error / empty / content for a react-query result. */
export function Async<T>({ q, isEmpty, emptyMessage, children }: {
  q: UseQueryResult<T>
  isEmpty?: (data: T) => boolean
  emptyMessage?: string
  children: (data: T) => ReactNode
}) {
  if (q.isPending) return <Loading />
  if (q.isError) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (isEmpty?.(q.data)) return <EmptyState message={emptyMessage} />
  return <>{children(q.data)}</>
}
