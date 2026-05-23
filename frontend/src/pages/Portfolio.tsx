import { useQuery } from '@tanstack/react-query'
import { portfolioApi } from '../services/api'
import StatCard from '../components/StatCard'

const fmt = (n: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)

export default function Portfolio() {
  const { data: portfolios = [], isLoading } = useQuery({
    queryKey: ['portfolios'],
    queryFn: portfolioApi.list,
    refetchInterval: 15_000,
  })

  const primary = portfolios[0]

  const { data: positions = [] } = useQuery({
    queryKey: ['positions', primary?.id],
    queryFn: () => portfolioApi.getPositions(primary.id),
    enabled: !!primary?.id,
    refetchInterval: 10_000,
  })

  const { data: transactions = [] } = useQuery({
    queryKey: ['transactions', primary?.id],
    queryFn: () => portfolioApi.getTransactions(primary.id),
    enabled: !!primary?.id,
  })

  if (isLoading) return <p className="text-gray-500">Loading…</p>
  if (!primary) return <p className="text-gray-500">No portfolios found.</p>

  const pnl = primary.current_capital - primary.initial_capital

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Portfolio" value={primary.name} sub={primary.mode} trend="neutral" />
        <StatCard label="Capital" value={fmt(primary.current_capital)} trend="neutral" />
        <StatCard label="Total P&L" value={fmt(pnl)} sub={`${pnl >= 0 ? '+' : ''}${(pnl / primary.initial_capital * 100).toFixed(2)}%`} trend={pnl >= 0 ? 'up' : 'down'} />
        <StatCard label="Open Positions" value={positions.filter((p: Record<string, unknown>) => p.is_open).length} trend="neutral" />
      </div>

      {/* Open positions */}
      <div className="card">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">Open Positions</h2>
        {positions.filter((p: Record<string, unknown>) => p.is_open).length === 0 ? (
          <p className="text-gray-500 text-sm">No open positions.</p>
        ) : (
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Symbol</th>
                <th className="table-th text-right">Qty</th>
                <th className="table-th text-right">Avg Price</th>
                <th className="table-th text-right">LTP</th>
                <th className="table-th text-right">Market Value</th>
                <th className="table-th text-right">Unr. P&L</th>
                <th className="table-th text-right">P&L %</th>
              </tr>
            </thead>
            <tbody>
              {positions.filter((p: Record<string, unknown>) => p.is_open).map((pos: Record<string, unknown>) => (
                <tr key={String(pos.id)} className="table-row">
                  <td className="table-td font-semibold text-gray-200">{String(pos.symbol)}</td>
                  <td className="table-td text-right">{String(pos.quantity)}</td>
                  <td className="table-td text-right">{fmt(Number(pos.avg_buy_price))}</td>
                  <td className="table-td text-right">{fmt(Number(pos.current_price))}</td>
                  <td className="table-td text-right">{fmt(Number(pos.market_value))}</td>
                  <td className={`table-td text-right ${Number(pos.unrealized_pnl) >= 0 ? 'text-success' : 'text-danger'}`}>
                    {fmt(Number(pos.unrealized_pnl))}
                  </td>
                  <td className={`table-td text-right ${Number(pos.unrealized_pnl_pct) >= 0 ? 'text-success' : 'text-danger'}`}>
                    {Number(pos.unrealized_pnl_pct).toFixed(2)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Recent transactions */}
      <div className="card">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">Recent Transactions</h2>
        <table className="w-full">
          <thead>
            <tr>
              <th className="table-th">Date</th>
              <th className="table-th">Type</th>
              <th className="table-th text-right">Amount</th>
              <th className="table-th">Description</th>
            </tr>
          </thead>
          <tbody>
            {transactions.slice(0, 20).map((t: Record<string, unknown>) => (
              <tr key={String(t.id)} className="table-row">
                <td className="table-td text-gray-500 text-xs">{new Date(String(t.created_at)).toLocaleDateString()}</td>
                <td className="table-td text-xs">{String(t.transaction_type)}</td>
                <td className={`table-td text-right ${Number(t.amount) >= 0 ? 'text-success' : 'text-danger'}`}>
                  {fmt(Number(t.amount))}
                </td>
                <td className="table-td text-xs text-gray-400">{String(t.description ?? '—')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
