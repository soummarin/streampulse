import { describe, expect, it } from 'vitest'
import { resolveRange } from './useRange'

describe('resolveRange', () => {
  const now = Date.parse('2025-01-02T12:00:00Z')
  it('resolves presets relative to now', () => {
    const r = resolveRange({ preset: '1h', customStart: '', customEnd: '' }, now)
    expect(Date.parse(r.end) - Date.parse(r.start)).toBe(3600e3 + 60e3)
  })
  it('uses custom bounds when provided', () => {
    const r = resolveRange({ preset: 'custom', customStart: '2025-01-01T00:00', customEnd: '2025-01-02T00:00' }, now)
    expect(new Date(r.start).getTime()).toBeLessThan(new Date(r.end).getTime())
  })
  it('falls back to 24h for incomplete custom range', () => {
    const r = resolveRange({ preset: 'custom', customStart: '', customEnd: '' }, now)
    expect(Date.parse(r.end) - Date.parse(r.start)).toBe(24 * 3600e3 + 60e3)
  })
})
