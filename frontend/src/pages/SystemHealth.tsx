import { useQuery } from '@tanstack/react-query'
import { systemApi } from '../services/api'
import { Activity, CheckCircle, AlertCircle, XCircle } from 'lucide-react'
import StatCard from '../components/StatCard'

const LOG_COLORS: Record<string, string> = {
  INFO: 'text-gray-400',
  DEBUG: 'text-gray-600',
  WARNING: 'text-warning',
  ERROR: 'text-danger',
  CRITICAL: 'text-danger font-bold',
}

export default function SystemHealth() {
  const { data: health } = useQuery({
    queryKey: ['system-health'],
    queryFn: systemApi.health,
    refetchInterval: 15_000,
  })

  const { data: logs = [] } = useQuery({
    queryKey: ['system-logs'],
    queryFn: () => systemApi.logs({ limit: 50 }),
    refetchInterval: 20_000,
  })

  const { data: alerts = [] } = useQuery({
    queryKey: ['alerts'],
    queryFn: systemApi.alerts,
    refetchInterval: 30_000,
  })

  const StatusIcon = ({ status }: { status: string }) => {
    if (status === 'ok') return <CheckCircle className="w-4 h-4 text-success" />
    if (status === 'error') return <XCircle className="w-4 h-4 text-danger" />
    return <AlertCircle className="w-4 h-4 text-warning" />
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Activity className="w-5 h-5 text-brand" />
        <h2 className="font-semibold">System Health</h2>
      </div>

      {health && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard label="Uptime" value={`${Math.floor(health.uptime_seconds / 3600)}h ${Math.floor((health.uptime_seconds % 3600) / 60)}m`} trend="neutral" />
            <StatCard label="Memory" value={`${health.memory_mb.toFixed(0)} MB`} trend="neutral" />
            <StatCard label="CPU" value={`${health.cpu_pct.toFixed(1)}%`} trend="neutral" />
            <StatCard label="Active Strategies" value={health.active_strategies} trend="neutral" />
          </div>

          <div className="card">
            <h3 className="text-sm font-semibold text-gray-300 mb-4">Service Status</h3>
            <div className="grid grid-cols-2 gap-3">
              {[
                { label: 'API Server', status: 'ok' },
                { label: 'Database', status: health.database },
                { label: 'Redis', status: health.redis },
                { label: 'Celery Workers', status: health.celery_workers > 0 ? 'ok' : 'warning' },
              ].map(({ label, status }) => (
                <div key={label} className="flex items-center justify-between p-3 bg-surface rounded-lg border border-surface-border">
                  <span className="text-sm text-gray-300">{label}</span>
                  <div className="flex items-center gap-1.5">
                    <StatusIcon status={status} />
                    <span className="text-xs text-gray-400">{status}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}

      {/* Recent alerts */}
      {alerts.length > 0 && (
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">Recent Alerts</h3>
          <div className="space-y-2">
            {alerts.slice(0, 10).map((a: Record<string, unknown>) => (
              <div key={String(a.id)} className="flex items-start gap-3 p-2 rounded-lg bg-surface border border-surface-border">
                <AlertCircle className={`w-4 h-4 mt-0.5 flex-shrink-0 ${a.severity === 'critical' ? 'text-danger' : a.severity === 'error' ? 'text-danger' : 'text-warning'}`} />
                <div>
                  <p className="text-sm text-gray-200">{String(a.title)}</p>
                  <p className="text-xs text-gray-400">{String(a.message)}</p>
                  <p className="text-xs text-gray-600 mt-0.5">{new Date(String(a.created_at)).toLocaleString()}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* System logs */}
      <div className="card">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">System Logs (last 50)</h3>
        <div className="font-mono text-xs space-y-0.5 max-h-80 overflow-y-auto">
          {logs.map((log: Record<string, unknown>) => (
            <div key={String(log.id)} className="flex gap-3 hover:bg-white/5 px-2 py-0.5 rounded">
              <span className="text-gray-600 flex-shrink-0">
                {new Date(String(log.created_at)).toLocaleTimeString()}
              </span>
              <span className={`flex-shrink-0 w-16 ${LOG_COLORS[String(log.level)] ?? 'text-gray-400'}`}>
                {String(log.level)}
              </span>
              <span className="text-gray-500 flex-shrink-0 w-24 truncate">{String(log.service)}</span>
              <span className="text-gray-300">{String(log.message)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
