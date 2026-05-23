import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { marketDataApi } from '../services/api'
import { Database, RefreshCw } from 'lucide-react'
import {
  ComposedChart, Bar, Line, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid,
} from 'recharts'

export default function MarketData() {
  const [symbol, setSymbol] = useState('RELIANCE')
  const [exchange, setExchange] = useState('NSE')
  const [timeframe, setTimeframe] = useState('1d')
  const [ingestSymbol, setIngestSymbol] = useState('RELIANCE')
  const [daysBack, setDaysBack] = useState('365')

  const { data: candles, refetch, isLoading } = useQuery({
    queryKey: ['candles', symbol, exchange, timeframe],
    queryFn: () => {
      const to = new Date().toISOString()
      const from = new Date(Date.now() - 365 * 86400_000).toISOString()
      return marketDataApi.candles({ symbol, exchange, timeframe, from_date: from, to_date: to, limit: 200 })
    },
    enabled: !!symbol,
  })

  const { data: stats } = useQuery({
    queryKey: ['market-stats', symbol, exchange],
    queryFn: () => marketDataApi.stats(symbol, exchange),
    enabled: !!symbol,
  })

  const ingest = useMutation({
    mutationFn: () =>
      marketDataApi.ingest({
        symbol: ingestSymbol,
        exchange,
        timeframe,
        from_date: new Date(Date.now() - Number(daysBack) * 86400_000).toISOString(),
      }),
  })

  const chartData = candles?.slice(-100).map((c: Record<string, unknown>) => ({
    date: String(c.timestamp).split('T')[0],
    close: Number(c.close),
    volume: Number(c.volume),
    open: Number(c.open),
    high: Number(c.high),
    low: Number(c.low),
  }))

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Database className="w-5 h-5 text-brand" />
        <h2 className="font-semibold">Market Data</h2>
      </div>

      {/* Query controls */}
      <div className="card">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">Explore</h3>
        <div className="flex gap-3 items-end flex-wrap">
          {[
            { label: 'Symbol', value: symbol, set: setSymbol },
            { label: 'Exchange', value: exchange, set: setExchange },
            { label: 'Timeframe', value: timeframe, set: setTimeframe },
          ].map(({ label, value, set }) => (
            <div key={label}>
              <label className="stat-label block mb-1">{label}</label>
              <input
                value={value}
                onChange={(e) => set(e.target.value)}
                className="bg-surface border border-surface-border rounded px-3 py-1.5 text-sm text-gray-200 w-28 focus:outline-none focus:border-brand"
              />
            </div>
          ))}
          <button className="btn-primary flex items-center gap-1.5" onClick={() => refetch()}>
            <RefreshCw className="w-3.5 h-3.5" /> Load
          </button>
        </div>

        {stats && (
          <div className="mt-4 flex gap-6 text-xs text-gray-400">
            <span>Total candles: <span className="text-gray-200">{stats.total_candles}</span></span>
            <span>Earliest: <span className="text-gray-200">{stats.earliest?.split('T')[0] ?? '—'}</span></span>
            <span>Latest: <span className="text-gray-200">{stats.latest?.split('T')[0] ?? '—'}</span></span>
          </div>
        )}
      </div>

      {/* Price chart */}
      {!isLoading && chartData?.length > 0 && (
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">{symbol} — Close Price</h3>
          <ResponsiveContainer width="100%" height={250}>
            <ComposedChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#2a2d3a" />
              <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 9 }} tickLine={false} axisLine={false} />
              <YAxis yAxisId="price" tick={{ fill: '#6b7280', fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis yAxisId="vol" orientation="right" tick={{ fill: '#6b7280', fontSize: 9 }} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ background: '#1a1d27', border: '1px solid #2a2d3a', borderRadius: 8, fontSize: 11 }}
              />
              <Bar yAxisId="vol" dataKey="volume" fill="#2a2d3a" opacity={0.8} />
              <Line yAxisId="price" type="monotone" dataKey="close" stroke="#6366f1" strokeWidth={2} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Ingest panel */}
      <div className="card">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">Ingest Historical Data</h3>
        <div className="flex gap-3 items-end flex-wrap">
          <div>
            <label className="stat-label block mb-1">Symbol</label>
            <input
              value={ingestSymbol}
              onChange={(e) => setIngestSymbol(e.target.value)}
              className="bg-surface border border-surface-border rounded px-3 py-1.5 text-sm text-gray-200 w-32 focus:outline-none focus:border-brand"
            />
          </div>
          <div>
            <label className="stat-label block mb-1">Days back</label>
            <input
              type="number"
              value={daysBack}
              onChange={(e) => setDaysBack(e.target.value)}
              className="bg-surface border border-surface-border rounded px-3 py-1.5 text-sm text-gray-200 w-24 focus:outline-none focus:border-brand"
            />
          </div>
          <button
            className="btn-primary"
            onClick={() => ingest.mutate()}
            disabled={ingest.isPending}
          >
            {ingest.isPending ? 'Ingesting…' : 'Start Ingestion'}
          </button>
          {ingest.isSuccess && (
            <span className="text-success text-sm">
              ✓ {(ingest.data as Record<string, unknown>)?.rows_inserted as number} rows inserted
            </span>
          )}
        </div>
      </div>
    </div>
  )
}
