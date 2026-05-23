import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { strategiesApi } from '../services/api'
import { TrendingUp, Play, Pause, Trash2 } from 'lucide-react'

const STATUS_COLORS: Record<string, string> = {
  active: 'badge-green',
  paused: 'badge-yellow',
  inactive: 'text-gray-500 text-xs px-2 py-0.5 rounded-full bg-gray-800',
  error: 'badge-red',
}

export default function Strategies() {
  const qc = useQueryClient()

  const { data: strategies = [], isLoading } = useQuery({
    queryKey: ['strategies'],
    queryFn: strategiesApi.list,
  })

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      strategiesApi.update(id, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['strategies'] }),
  })

  const deleteStrategy = useMutation({
    mutationFn: (id: string) => strategiesApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['strategies'] }),
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <TrendingUp className="w-5 h-5 text-brand" />
          <h2 className="font-semibold">Strategies</h2>
          <span className="badge-yellow">{strategies.length}</span>
        </div>
      </div>

      {isLoading ? (
        <p className="text-gray-500 text-sm">Loading…</p>
      ) : strategies.length === 0 ? (
        <div className="card text-center py-12">
          <TrendingUp className="w-8 h-8 text-gray-600 mx-auto mb-3" />
          <p className="text-gray-400">No strategies registered yet.</p>
          <p className="text-xs text-gray-600 mt-1">Create strategies via the API or Jupyter notebooks.</p>
        </div>
      ) : (
        <div className="card">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-th">Name</th>
                <th className="table-th">Version</th>
                <th className="table-th">Status</th>
                <th className="table-th">Timeframe</th>
                <th className="table-th">Universe</th>
                <th className="table-th text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {strategies.map((s: Record<string, unknown>) => (
                <tr key={String(s.id)} className="table-row">
                  <td className="table-td font-medium text-gray-200">{String(s.name)}</td>
                  <td className="table-td text-gray-500 text-xs">{String(s.version)}</td>
                  <td className="table-td">
                    <span className={STATUS_COLORS[String(s.status)] ?? ''}>
                      {String(s.status)}
                    </span>
                  </td>
                  <td className="table-td text-gray-400 text-xs">{String(s.timeframe ?? '—')}</td>
                  <td className="table-td text-gray-400 text-xs">{String(s.universe ?? 'custom')}</td>
                  <td className="table-td text-right">
                    <div className="flex items-center justify-end gap-1">
                      {s.status === 'active' ? (
                        <button
                          className="btn-ghost p-1"
                          onClick={() => updateStatus.mutate({ id: String(s.id), status: 'paused' })}
                          title="Pause"
                        >
                          <Pause className="w-3.5 h-3.5 text-warning" />
                        </button>
                      ) : (
                        <button
                          className="btn-ghost p-1"
                          onClick={() => updateStatus.mutate({ id: String(s.id), status: 'active' })}
                          title="Activate"
                        >
                          <Play className="w-3.5 h-3.5 text-success" />
                        </button>
                      )}
                      <button
                        className="btn-ghost p-1"
                        onClick={() => {
                          if (confirm('Delete this strategy?')) {
                            deleteStrategy.mutate(String(s.id))
                          }
                        }}
                        title="Delete"
                      >
                        <Trash2 className="w-3.5 h-3.5 text-danger" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
