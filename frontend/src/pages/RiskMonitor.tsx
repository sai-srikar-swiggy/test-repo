import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { riskApi, portfolioApi } from '../services/api'
import { ShieldAlert, AlertTriangle, ShieldOff, ShieldCheck } from 'lucide-react'
import StatCard from '../components/StatCard'

const fmt = (n: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)

const SEVERITY_COLORS: Record<string, string> = {
  critical: 'text-danger',
  warning: 'text-warning',
  info: 'text-gray-400',
}

export default function RiskMonitor() {
  const qc = useQueryClient()
  const [ksReason, setKsReason] = useState('')

  const { data: portfolios = [] } = useQuery({ queryKey: ['portfolios'], queryFn: portfolioApi.list })
  const primary = portfolios[0]

  const { data: snapshot } = useQuery({
    queryKey: ['risk-snapshot', primary?.id],
    queryFn: () => riskApi.getSnapshot(primary.id),
    enabled: !!primary?.id,
    refetchInterval: 10_000,
  })

  const { data: config } = useQuery({
    queryKey: ['risk-config', primary?.id],
    queryFn: () => riskApi.getConfig(primary.id),
    enabled: !!primary?.id,
  })

  const { data: events = [] } = useQuery({
    queryKey: ['risk-events', primary?.id],
    queryFn: () => riskApi.getEvents(primary.id),
    enabled: !!primary?.id,
    refetchInterval: 15_000,
  })

  const toggleKs = useMutation({
    mutationFn: ({ activate }: { activate: boolean }) =>
      riskApi.toggleKillSwitch(primary.id, { activate, reason: ksReason || undefined }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['risk-snapshot'] })
      qc.invalidateQueries({ queryKey: ['risk-config'] })
    },
  })

  const ksActive = config?.kill_switch_active ?? snapshot?.kill_switch_active

  return (
    <div className="space-y-6">
      {/* Kill switch panel */}
      <div className={`card ${ksActive ? 'border-danger/50 bg-danger/5' : 'border-success/30'}`}>
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            {ksActive ? (
              <ShieldOff className="w-6 h-6 text-danger" />
            ) : (
              <ShieldCheck className="w-6 h-6 text-success" />
            )}
            <div>
              <h2 className="font-semibold text-sm">
                Kill Switch — <span className={ksActive ? 'text-danger' : 'text-success'}>
                  {ksActive ? 'ACTIVE' : 'INACTIVE'}
                </span>
              </h2>
              {ksActive && config?.kill_switch_reason && (
                <p className="text-xs text-gray-400 mt-0.5">Reason: {config.kill_switch_reason}</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {!ksActive && (
              <input
                placeholder="Reason (optional)"
                value={ksReason}
                onChange={(e) => setKsReason(e.target.value)}
                className="bg-surface border border-surface-border rounded px-2 py-1 text-xs text-gray-300 w-40 focus:outline-none focus:border-danger"
              />
            )}
            <button
              className={ksActive ? 'btn-primary' : 'btn-danger'}
              onClick={() => toggleKs.mutate({ activate: !ksActive })}
              disabled={toggleKs.isPending}
            >
              {ksActive ? 'Deactivate' : 'Activate Kill Switch'}
            </button>
          </div>
        </div>
      </div>

      {/* Risk snapshot stats */}
      {snapshot && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <StatCard label="Current Capital" value={fmt(snapshot.current_capital)} trend="neutral" />
          <StatCard
            label="Daily P&L"
            value={fmt(snapshot.daily_pnl)}
            sub={`${snapshot.daily_pnl >= 0 ? '+' : ''}${snapshot.daily_pnl_pct.toFixed(2)}%`}
            trend={snapshot.daily_pnl >= 0 ? 'up' : 'down'}
          />
          <StatCard label="Deployed" value={`${snapshot.deployment_pct.toFixed(1)}%`} sub={fmt(snapshot.deployed_capital)} trend="neutral" />
          <StatCard label="Max Drawdown" value={`${snapshot.max_drawdown_pct.toFixed(2)}%`} trend="down" />
        </div>
      )}

      {/* Risk config overview */}
      {config && (
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-300 mb-4 flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-brand" /> Risk Limits
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-x-8 gap-y-3">
            {[
              ['Max Position Size', `${config.max_position_size_pct}%`],
              ['Max Single Trade', `${config.max_single_trade_pct}%`],
              ['Max Daily Drawdown', `${config.max_daily_drawdown_pct}%`],
              ['Max Total Drawdown', `${config.max_total_drawdown_pct}%`],
              ['Max Portfolio Exposure', `${config.max_portfolio_exposure_pct}%`],
              ['Max Orders / Day', String(config.max_orders_per_day)],
            ].map(([label, value]) => (
              <div key={label} className="flex justify-between items-center border-b border-surface-border py-2">
                <span className="text-xs text-gray-400">{label}</span>
                <span className="text-sm font-mono text-gray-200">{value}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Risk events */}
      <div className="card">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">Recent Risk Events</h2>
        {events.length === 0 ? (
          <p className="text-gray-500 text-sm">No risk events.</p>
        ) : (
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Time</th>
                <th className="table-th">Type</th>
                <th className="table-th">Severity</th>
                <th className="table-th">Message</th>
              </tr>
            </thead>
            <tbody>
              {events.slice(0, 20).map((e: Record<string, unknown>) => (
                <tr key={String(e.id)} className="table-row">
                  <td className="table-td text-gray-500 text-xs">
                    {new Date(String(e.created_at)).toLocaleTimeString()}
                  </td>
                  <td className="table-td text-xs text-gray-300">{String(e.event_type)}</td>
                  <td className={`table-td text-xs ${SEVERITY_COLORS[String(e.severity)] ?? ''}`}>
                    {String(e.severity)}
                  </td>
                  <td className="table-td text-xs text-gray-400 max-w-xs truncate">{String(e.message)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
