import { useQuery } from '@tanstack/react-query'
import { apiGet, type Params } from '../api/client'
import { resolveRange, useRange } from './useRange'

interface Options { ranged?: boolean; refetchMs?: number }

/** Fetches `path` with the global date range; auto-refreshes while the range is "live". */
export function useApi<T>(path: string, params: Params = {}, { ranged = true, refetchMs = 10_000 }: Options = {}) {
  const { range, live } = useRange()
  return useQuery<T>({
    queryKey: [path, params, ranged ? range : null],
    queryFn: ({ signal }) => apiGet<T>(path, { ...(ranged ? resolveRange(range) : {}), ...params }, signal),
    refetchInterval: (ranged ? live : true) ? refetchMs : false,
  })
}
