import { PRESETS, useRange, type Preset } from '../hooks/useRange'

const OPTIONS: { id: Preset; label: string }[] = [...PRESETS, { id: 'custom', label: 'Custom' }]

export function DateRangeFilter() {
  const { range, setRange, live } = useRange()
  return (
    <div className="flex flex-wrap items-center gap-2" aria-label="Date range">
      <div role="group" className="inline-flex overflow-hidden rounded-lg border border-surface-line bg-white text-xs">
        {OPTIONS.map((p) => (
          <button key={p.id} onClick={() => setRange({ ...range, preset: p.id })} aria-pressed={range.preset === p.id}
            className={`px-3 py-1.5 font-medium transition-colors ${range.preset === p.id ? 'bg-brand text-white' : 'text-ink-soft hover:bg-surface-muted'}`}>
            {p.label}
          </button>
        ))}
      </div>
      {range.preset === 'custom' && (
        <div className="flex items-center gap-1 text-xs">
          <input type="datetime-local" aria-label="Start" value={range.customStart}
            onChange={(e) => setRange({ ...range, customStart: e.target.value })}
            className="rounded-md border border-surface-line bg-white px-2 py-1" />
          <span className="text-ink-faint">→</span>
          <input type="datetime-local" aria-label="End" value={range.customEnd}
            onChange={(e) => setRange({ ...range, customEnd: e.target.value })}
            className="rounded-md border border-surface-line bg-white px-2 py-1" />
        </div>
      )}
      <span className={`inline-flex items-center gap-1.5 text-xs ${live ? 'text-emerald-700' : 'text-ink-soft'}`}>
        <span className={`h-1.5 w-1.5 rounded-full ${live ? 'animate-pulse bg-emerald-500' : 'bg-ink-faint'}`} />
        {live ? 'Live · refreshes every 10s' : 'Static range'}
      </span>
    </div>
  )
}
