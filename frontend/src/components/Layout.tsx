import { NavLink, Outlet } from 'react-router-dom'
import { DateRangeFilter } from './DateRangeFilter'

const NAV = [
  { to: '/', label: 'Overview' },
  { to: '/sales', label: 'Sales' },
  { to: '/products', label: 'Products' },
  { to: '/customers', label: 'Customers' },
  { to: '/stream', label: 'Streaming monitor' },
]

export function Layout() {
  return (
    <div className="min-h-screen lg:flex">
      <aside className="border-b border-surface-line bg-surface lg:min-h-screen lg:w-60 lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-2 px-5 py-4">
          <svg width="22" height="22" viewBox="0 0 100 100" aria-hidden><rect width="100" height="100" rx="22" fill="#2f5be7" /><path d="M12 54h22l10-26 14 44 10-18h20" stroke="white" strokeWidth="9" fill="none" strokeLinecap="round" strokeLinejoin="round" /></svg>
          <span className="text-sm font-semibold tracking-tight">StreamPulse</span>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:pb-0" aria-label="Primary">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'}
              className={({ isActive }) => `whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium ${isActive ? 'bg-brand-soft text-brand' : 'text-ink-soft hover:bg-surface-muted'}`}>
              {n.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="sticky top-0 z-10 border-b border-surface-line bg-surface/90 px-4 py-3 backdrop-blur lg:px-8">
          <DateRangeFilter />
        </div>
        <main className="mx-auto max-w-[1200px] px-4 py-6 lg:px-8"><Outlet /></main>
      </div>
    </div>
  )
}
