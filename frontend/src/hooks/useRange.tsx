import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'

export type Preset = '1h' | '6h' | '24h' | '7d' | '30d' | 'custom'
export const PRESETS: { id: Exclude<Preset, 'custom'>; label: string; ms: number }[] = [
  { id: '1h', label: '1 hour', ms: 3600e3 },
  { id: '6h', label: '6 hours', ms: 6 * 3600e3 },
  { id: '24h', label: '24 hours', ms: 24 * 3600e3 },
  { id: '7d', label: '7 days', ms: 7 * 86400e3 },
  { id: '30d', label: '30 days', ms: 30 * 86400e3 },
]

export interface RangeState { preset: Preset; customStart: string; customEnd: string }

/** Resolve at request time so "last 24h" always means "up to now" on each refresh. */
export function resolveRange(r: RangeState, now = Date.now()): { start: string; end: string } {
  if (r.preset === 'custom' && r.customStart && r.customEnd) {
    return { start: new Date(r.customStart).toISOString(), end: new Date(r.customEnd).toISOString() }
  }
  const ms = PRESETS.find((p) => p.id === r.preset)?.ms ?? 24 * 3600e3
  return { start: new Date(now - ms).toISOString(), end: new Date(now + 60e3).toISOString() }
}

interface Ctx { range: RangeState; setRange: (r: RangeState) => void; live: boolean }
const RangeContext = createContext<Ctx | null>(null)

export function RangeProvider({ children, initial }: { children: ReactNode; initial?: RangeState }) {
  const [range, setRange] = useState<RangeState>(initial ?? { preset: '24h', customStart: '', customEnd: '' })
  const value = useMemo(() => ({ range, setRange, live: range.preset !== 'custom' }), [range])
  return <RangeContext.Provider value={value}>{children}</RangeContext.Provider>
}

export function useRange(): Ctx {
  const ctx = useContext(RangeContext)
  if (!ctx) throw new Error('useRange must be used inside <RangeProvider>')
  return ctx
}
