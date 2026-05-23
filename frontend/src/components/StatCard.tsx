import clsx from 'clsx'

interface StatCardProps {
  label: string
  value: string | number
  sub?: string
  trend?: 'up' | 'down' | 'neutral'
  className?: string
}

export default function StatCard({ label, value, sub, trend, className }: StatCardProps) {
  return (
    <div className={clsx('card', className)}>
      <p className="stat-label">{label}</p>
      <p
        className={clsx('stat-value mt-1', {
          'text-success': trend === 'up',
          'text-danger': trend === 'down',
          'text-gray-100': trend === 'neutral' || !trend,
        })}
      >
        {value}
      </p>
      {sub && <p className="text-xs text-gray-500 mt-0.5">{sub}</p>}
    </div>
  )
}
