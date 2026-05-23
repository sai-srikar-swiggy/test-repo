import { useQuery } from '@tanstack/react-query'
import { ordersApi } from '../services/api'
import { History } from 'lucide-react'

const fmt = (n: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)

const STATUS_COLORS: Record<string, string> = {
  COMPLETE: 'badge-green',
  PARTIAL: 'badge-yellow',
  CANCELLED: 'text-gray-500 text-xs',
  REJECTED: 'badge-red',
  PENDING: 'badge-yellow',
  OPEN: 'badge-yellow',
}

export default function TradeHistory() {
  const { data: orders = [], isLoading } = useQuery({
    queryKey: ['orders'],
    queryFn: () => ordersApi.list({ limit: 200 }),
    refetchInterval: 10_000,
  })

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <History className="w-5 h-5 text-brand" />
        <h2 className="font-semibold">Trade History</h2>
        <span className="badge-yellow">{orders.length}</span>
      </div>

      {isLoading ? (
        <p className="text-gray-500 text-sm">Loading…</p>
      ) : (
        <div className="card">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Time</th>
                <th className="table-th">Symbol</th>
                <th className="table-th">Side</th>
                <th className="table-th">Type</th>
                <th className="table-th text-right">Qty</th>
                <th className="table-th text-right">Price</th>
                <th className="table-th text-right">Fill Price</th>
                <th className="table-th">Status</th>
                <th className="table-th">Tag</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((o: Record<string, unknown>) => (
                <tr key={String(o.id)} className="table-row">
                  <td className="table-td text-gray-500 text-xs">
                    {o.placed_at ? new Date(String(o.placed_at)).toLocaleString() : '—'}
                  </td>
                  <td className="table-td font-semibold text-gray-200">{String(o.symbol)}</td>
                  <td className={`table-td font-medium ${String(o.side) === 'BUY' ? 'text-success' : 'text-danger'}`}>
                    {String(o.side)}
                  </td>
                  <td className="table-td text-gray-400 text-xs">{String(o.order_type)}</td>
                  <td className="table-td text-right">{String(o.quantity)}</td>
                  <td className="table-td text-right">{o.price ? fmt(Number(o.price)) : 'MKT'}</td>
                  <td className="table-td text-right">
                    {o.average_price ? fmt(Number(o.average_price)) : '—'}
                  </td>
                  <td className="table-td">
                    <span className={STATUS_COLORS[String(o.status)] ?? ''}>
                      {String(o.status)}
                    </span>
                  </td>
                  <td className="table-td text-xs text-gray-500">{String(o.tag ?? '—')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
