import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { backtestsApi } from '../services/api'
import {
  AreaChart, Area, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid, ReferenceLine,
} from 'recharts'
import { FlaskConical, ChevronDown, ChevronUp } from 'lucide-react'

const pct = (n: number | null | undefined) =>
  n == null ? '—' : `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`

const STATUS_COLORS: Record<string, string> = {
  complete: 'badge-green',
  running: 'badge-yellow',
  failed: 'badge-red',
  pending: 'badge-yellow',
}

export default function Backtests() {
  const qc = useQueryClient()
  const [selected, setSelected] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    strategy_name: 'BuyAndHold',
    symbols: 'RELIANCE,INFY,TCS',
    start_date: '2020-01-01',
    end_date: '2024-01-01',
    initial_capital: '1000000',
    timeframe: '1d',
  })

  const { data: backtests = [], isLoading } = useQuery({
    queryKey: ['backtests'],
    queryFn: backtestsApi.list,
    refetchInterval: 5_000,
  })

  const { data: equityCurve } = useQuery({
    queryKey: ['backtest-equity', selected],
    queryFn: () => backtestsApi.getEquityCurve(selected!),
    enabled: !!selected,
  })

  const create = useMutation({
    mutationFn: backtestsApi.create,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['backtests'] }),
  })

  const handleSubmit = () => {
    create.mutate({
      strategy_name: form.strategy_name,
      symbols: form.symbols.split(',').map((s) => s.trim()),
      start_date: new Date(form.start_date).toISOString(),
      end_date: new Date(form.end_date).toISOString(),
      initial_capital: Number(form.initial_capital),
      timeframe: form.timeframe,
    })
    setShowForm(false)
  }

  const selectedBt = backtests.find((b: Record<string, unknown>) => b.id === selected)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FlaskConical className="w-5 h-5 text-brand" />
          <h2 className="font-semibold">Backtests</h2>
          <span className="badge-yellow">{backtests.length}</span>
        </div>
        <button className="btn-primary" onClick={() => setShowForm(!showForm)}>
          + New Backtest
        </button>
      </div>

      {/* New backtest form */}
      {showForm && (
        <div className="card space-y-4">
          <h3 className="text-sm font-semibold text-gray-300">New Backtest Run</h3>
          <div className="grid grid-cols-2 gap-4">
            {[
              { label: 'Strategy Name', key: 'strategy_name' },
              { label: 'Symbols (comma-separated)', key: 'symbols' },
              { label: 'Start Date', key: 'start_date', type: 'date' },
              { label: 'End Date', key: 'end_date', type: 'date' },
              { label: 'Initial Capital (₹)', key: 'initial_capital' },
              { label: 'Timeframe', key: 'timeframe' },
            ].map(({ label, key, type = 'text' }) => (
              <div key={key}>
                <label className="stat-label block mb-1">{label}</label>
                <input
                  type={type}
                  value={form[key as keyof typeof form]}
                  onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
                  className="w-full bg-surface border border-surface-border rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-brand"
                />
              </div>
            ))}
          </div>
          <div className="flex gap-2">
            <button className="btn-primary" onClick={handleSubmit} disabled={create.isPending}>
              {create.isPending ? 'Queuing…' : 'Run Backtest'}
            </button>
            <button className="btn-ghost" onClick={() => setShowForm(false)}>Cancel</button>
          </div>
        </div>
      )}

      {/* Results table */}
      {isLoading ? (
        <p className="text-gray-500 text-sm">Loading…</p>
      ) : (
        <div className="card">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Strategy</th>
                <th className="table-th">Status</th>
                <th className="table-th text-right">CAGR</th>
                <th className="table-th text-right">Sharpe</th>
                <th className="table-th text-right">Max DD</th>
                <th className="table-th text-right">Win Rate</th>
                <th className="table-th text-right">Trades</th>
              </tr>
            </thead>
            <tbody>
              {backtests.map((bt: Record<string, unknown>) => (
                <tr
                  key={String(bt.id)}
                  className={`table-row cursor-pointer ${selected === bt.id ? 'bg-brand/10' : ''}`}
                  onClick={() => setSelected(selected === bt.id ? null : String(bt.id))}
                >
                  <td className="table-td font-medium text-gray-200">{String(bt.strategy_name)}</td>
                  <td className="table-td">
                    <span className={STATUS_COLORS[String(bt.status)] ?? 'badge-yellow'}>
                      {String(bt.status)}
                    </span>
                  </td>
                  <td className={`table-td text-right ${Number(bt.cagr) >= 0 ? 'text-success' : 'text-danger'}`}>
                    {pct(bt.cagr as number)}
                  </td>
                  <td className="table-td text-right">{bt.sharpe_ratio != null ? Number(bt.sharpe_ratio).toFixed(2) : '—'}</td>
                  <td className="table-td text-right text-danger">{pct(bt.max_drawdown_pct as number)}</td>
                  <td className="table-td text-right">{bt.win_rate != null ? `${Number(bt.win_rate).toFixed(1)}%` : '—'}</td>
                  <td className="table-td text-right text-gray-400">{String(bt.total_trades ?? '—')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Equity curve */}
      {selected && equityCurve && equityCurve.equity_curve?.length > 0 && (
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">
            Equity Curve — {(selectedBt as Record<string, unknown>)?.strategy_name as string}
          </h3>
          <ResponsiveContainer width="100%" height={280}>
            <AreaChart data={equityCurve.equity_curve}>
              <defs>
                <linearGradient id="eq" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#2a2d3a" />
              <XAxis
                dataKey="ts"
                tickFormatter={(v) => v?.split('T')[0] ?? ''}
                tick={{ fill: '#6b7280', fontSize: 10 }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                tick={{ fill: '#6b7280', fontSize: 10 }}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v) => `₹${(v / 100000).toFixed(0)}L`}
              />
              <Tooltip
                contentStyle={{ background: '#1a1d27', border: '1px solid #2a2d3a', borderRadius: 8 }}
                formatter={(v: number) => [`₹${v.toLocaleString('en-IN')}`, 'Equity']}
                labelFormatter={(l) => l?.split('T')[0]}
              />
              <Area type="monotone" dataKey="equity" stroke="#6366f1" fill="url(#eq)" strokeWidth={2} dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
