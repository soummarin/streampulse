import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiGet } from './client'

afterEach(() => vi.restoreAllMocks())

describe('apiGet', () => {
  it('builds the query string and skips empty params', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{"ok":true}', { status: 200 }))
    await apiGet('/api/x', { a: 1, b: undefined, c: '', d: 'z' })
    expect(f.mock.calls[0][0]).toBe('/api/x?a=1&d=z')
  })
  it('surfaces the structured backend error message', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ error: { code: 'validation_error', message: 'Invalid request' } }), { status: 422 }))
    await expect(apiGet('/api/x')).rejects.toMatchObject({ status: 422, message: 'Invalid request' })
  })
  it('wraps network failures', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('fail'))
    await expect(apiGet('/api/x')).rejects.toBeInstanceOf(ApiError)
  })
})
