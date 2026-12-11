import { describe, expect, it } from 'vitest'
import { int, money, pct } from './format'

describe('format', () => {
  it('formats money', () => {
    expect(money(1234.5)).toBe('$1,234.50')
    expect(money(1_250_000, true)).toBe('$1.3M')
  })
  it('formats ints and percentages', () => {
    expect(int(12345.6)).toBe('12,346')
    expect(pct(0.9123)).toBe('91.2%')
    expect(pct(null)).toBe('—')
  })
})
