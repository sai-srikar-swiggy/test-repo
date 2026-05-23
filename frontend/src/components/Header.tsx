import { useQuery } from '@tanstack/react-query'
import { useLocation } from 'react-router-dom'
import { Activity, AlertCircle, CheckCircle } from 'lucide-react'
import { systemApi } from '../services/api'

const PAGE_TITLES: Record<string, string> = {
  '/dashboard': 'Dashboard',
  '/portfolio': 'Portfolio',
  '/strategies': 'Strategies',
  '/backtests': 'Backtests',
  '/risk': 'Risk Monitor',
  '/trades': 'Trade History',
  '/market-data': 'Market Data',
  '/system': 'System Health',
}

export default function Header() {
  const { pathname } = useLocation()
  const title = PAGE_TITLES[pathname] ?? 'Trading Terminal'

  const { data: health } = useQuery({
    queryKey: ['system-health'],
    queryFn: systemApi.health,
    refetchInterval: 30_000,
  })

  const isHealthy = health?.status === 'ok'

  return (
    <header className="h-14 flex items-center justify-between px-6 border-b border-surface-border bg-surface-card flex-shrink-0">
      <h1 className="font-semibold text-gray-100">{title}</h1>
      <div className="flex items-center gap-4">
        {/* System status indicator */}
        <div className="flex items-center gap-1.5 text-xs">
          {health ? (
            isHealthy ? (
              <>
                <CheckCircle className="w-3.5 h-3.5 text-success" />
                <span className="text-gray-400">All systems OK</span>
              </>
            ) : (
              <>
                <AlertCircle className="w-3.5 h-3.5 text-warning" />
                <span className="text-warning">Degraded</span>
              </>
            )
          ) : (
            <>
              <Activity className="w-3.5 h-3.5 text-gray-500 animate-pulse" />
              <span className="text-gray-500">Connecting…</span>
            </>
          )}
        </div>
        {health && (
          <div className="text-xs text-gray-500 font-mono">
            DB: <span className={health.database === 'ok' ? 'text-success' : 'text-danger'}>{health.database}</span>
            {' · '}
            Redis: <span className={health.redis === 'ok' ? 'text-success' : 'text-danger'}>{health.redis}</span>
          </div>
        )}
      </div>
    </header>
  )
}
