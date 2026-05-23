import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, Wallet, TrendingUp, FlaskConical,
  ShieldAlert, History, BarChart3, Activity, Database,
} from 'lucide-react'
import clsx from 'clsx'

const NAV_ITEMS = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/portfolio', icon: Wallet, label: 'Portfolio' },
  { to: '/strategies', icon: TrendingUp, label: 'Strategies' },
  { to: '/backtests', icon: FlaskConical, label: 'Backtests' },
  { to: '/risk', icon: ShieldAlert, label: 'Risk' },
  { to: '/trades', icon: History, label: 'Trades' },
  { to: '/market-data', icon: Database, label: 'Market Data' },
  { to: '/system', icon: Activity, label: 'System' },
]

export default function Sidebar() {
  return (
    <aside className="w-56 flex-shrink-0 bg-surface-card border-r border-surface-border flex flex-col">
      {/* Logo */}
      <div className="p-4 border-b border-surface-border">
        <div className="flex items-center gap-2">
          <BarChart3 className="text-brand w-6 h-6" />
          <span className="font-semibold text-sm text-white tracking-wide">
            Trading Terminal
          </span>
        </div>
        <p className="text-xs text-gray-500 mt-0.5">Retail Quant Platform</p>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
        {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              clsx(
                'flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors',
                isActive
                  ? 'bg-brand/20 text-brand font-medium'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-white/5',
              )
            }
          >
            <Icon className="w-4 h-4 flex-shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="p-3 border-t border-surface-border">
        <p className="text-xs text-gray-600 text-center">v0.1.0 · NSE Equities</p>
      </div>
    </aside>
  )
}
