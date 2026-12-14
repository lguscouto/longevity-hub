import { formatMetricValue } from '../../lib/formatters'

export type DailySignal = { label: string; value: string; unit?: string }

export function DailySignals({ signals }: { signals: DailySignal[] }) {
  return (
    <dl aria-label="Sinais principais" className="grid grid-cols-3 divide-x divide-border-default rounded-radius-md bg-surface-canvas py-2">
      {signals.map(({ label, value, unit }) => (
        <div key={label} className="min-w-0 px-1.5 text-center sm:px-3">
          <dt className="text-xs font-medium text-content-secondary">{label}</dt>
          <dd className="mt-1 text-sm font-bold tabular-nums text-content-primary sm:text-lg">
            {formatMetricValue(value, unit).formattedString}
          </dd>
        </div>
      ))}
    </dl>
  )
}
