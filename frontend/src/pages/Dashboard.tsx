import { useQuery } from '@tanstack/react-query'
import { portfolioApi, riskApi } from '../services/api'
import StatCard from '../components/StatCard'
import {
  AreaChart, Area, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid,
} from 'recharts'
import { AlertTriangle } from 'lucide-react'

const fmt = (n: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)

const pct = (n: number) => `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`

export default function Dashboard() {
  const { data: portfolios = [] } = useQuery({
    queryKey: ['portfolios'],
    queryFn: portfolioApi.list,
    refetchInterval: 10_000,
  })

  const primary = portfolios[0]

  const { data: snapshot } = useQuery({
    queryKey: ['risk-snapshot', primary?.id],
    queryFn: () => riskApi.getSnapshot(primary.id),
    enabled: !!primary?.id,
    refetchInterval: 15_000,
  })

  if (!primary) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-gray-500">
        <p className="text-lg">No portfolio found.</p>
        <p className="text-sm mt-1">Create a portfolio to get started.</p>
      </div>
    )
  }

  const pnl = primary.total_pnl ?? (primary.current_capital - primary.initial_capital)
  const pnlPct = primary.total_pnl_pct ?? (pnl / primary.initial_capital * 100)

  return (
    <div className="space-y-6">
      {/* Kill switch warning */}
      {snapshot?.kill_switch_active && (
        <div className="flex items-center gap-3 bg-danger/10 border border-danger/30 rounded-xl p-4">
          <AlertTriangle className="w-5 h-5 text-danger flex-shrink-0" />
          <div>
            <p className="text-danger font-semibold text-sm">KILL SWITCH ACTIVE</p>
            <p className="text-xs text-gray-400 mt-0.5">All trading is halted. Deactivate from the Risk panel.</p>
          </div>
        </div>
      )}

      {/* Top stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Portfolio Value"
          value={fmt(primary.current_capital)}
          sub={primary.name}
          trend="neutral"
        />
        <StatCard
          label="Total P&L"
          value={fmt(pnl)}
          sub={pct(pnlPct)}
          trend={pnl >= 0 ? 'up' : 'down'}
        />
        <StatCard
          label="Open Positions"
          value={snapshot?.active_positions ?? primary.open_positions ?? 0}
          sub="symbols held"
          trend="neutral"
        />
        <StatCard
          label="Deployed Capital"
          value={snapshot ? `${snapshot.deployment_pct.toFixed(1)}%` : '—'}
          sub={snapshot ? fmt(snapshot.deployed_capital) : ''}
          trend="neutral"
        />
      </div>

      {/* Position breakdown */}
      {snapshot && snapshot.position_breakdown.length > 0 && (
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-300 mb-4">Open Positions</h2>
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Symbol</th>
                <th className="table-th text-right">Qty</th>
                <th className="table-th text-right">Value</th>
                <th className="table-th text-right">Weight</th>
                <th className="table-th text-right">Unr. P&L</th>
              </tr>
            </thead>
            <tbody>
              {snapshot.position_breakdown.map((pos: Record<string, unknown>) => (
                <tr key={String(pos.symbol)} className="table-row">
                  <td className="table-td font-semibold text-gray-200">{String(pos.symbol)}</td>
                  <td className="table-td text-right text-gray-300">{String(pos.qty)}</td>
                  <td className="table-td text-right">{fmt(Number(pos.value))}</td>
                  <td className="table-td text-right text-gray-400">{Number(pos.pct).toFixed(1)}%</td>
                  <td className={`table-td text-right ${Number(pos.unrealized_pnl) >= 0 ? 'text-success' : 'text-danger'}`}>
                    {fmt(Number(pos.unrealized_pnl))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Risk warnings */}
      {snapshot && snapshot.breach_warnings.length > 0 && (
        <div className="card border-warning/30">
          <h2 className="text-sm font-semibold text-warning mb-3 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" /> Risk Warnings
          </h2>
          <ul className="space-y-1">
            {snapshot.breach_warnings.map((w: string, i: number) => (
              <li key={i} className="text-sm text-gray-300">• {w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* All portfolios summary */}
      {portfolios.length > 1 && (
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-300 mb-4">All Portfolios</h2>
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Name</th>
                <th className="table-th">Mode</th>
                <th className="table-th text-right">Capital</th>
                <th className="table-th text-right">P&L</th>
                <th className="table-th text-right">Positions</th>
              </tr>
            </thead>
            <tbody>
              {portfolios.map((p: Record<string, unknown>) => (
                <tr key={String(p.id)} className="table-row">
                  <td className="table-td font-medium text-gray-200">{String(p.name)}</td>
                  <td className="table-td">
                    <span className={`badge-${p.mode === 'live' ? 'green' : 'yellow'}`}>{String(p.mode)}</span>
                  </td>
                  <td className="table-td text-right">{fmt(Number(p.current_capital))}</td>
                  <td className={`table-td text-right ${Number(p.total_pnl) >= 0 ? 'text-success' : 'text-danger'}`}>
                    {fmt(Number(p.total_pnl))}
                  </td>
                  <td className="table-td text-right text-gray-400">{String(p.open_positions)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
