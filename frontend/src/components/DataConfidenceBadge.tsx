import React, { useEffect, useState } from 'react'
import { ShieldCheck, ShieldAlert, Shield } from 'lucide-react'
import { requestJson } from '../lib/api'
import { formatDataFreshness, formatLocalDateKey, formatConfidenceLabel, STALE_THRESHOLDS } from '../lib/dataSemantics'

interface DataConfidenceBadgeProps {
  selectedDate: string
}

interface QualitySummary {
  date_ref: string
  coverage_pct: number
  confidence: 'high' | 'medium' | 'low' | 'unavailable'
  metrics_available: number
  metrics_expected: number
  warnings: string[]
  evaluated_at?: string
  last_sync_at?: string
}

export const DataConfidenceBadge: React.FC<DataConfidenceBadgeProps> = ({ selectedDate }) => {
  const [summary, setSummary] = useState<QualitySummary | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let isMounted = true
    setSummary(null)
    setFailed(false)
    requestJson<QualitySummary>(`/api/quality/daily?date_ref=${selectedDate}`)
      .then((data) => {
        if (isMounted) setSummary(data)
      })
      .catch(() => {
        if (isMounted) setFailed(true)
      })
    return () => {
      isMounted = false
    }
  }, [selectedDate])

  if (failed) return <span role="status" className="text-sm text-slate-600 dark:text-slate-400">Qualidade dos dados indisponível</span>
  if (!summary) return null

  const confidenceKey = summary?.confidence in { high: 1, medium: 1, low: 1, unavailable: 1 } ? summary.confidence : 'unavailable'

  const config = {
    high: {
      label: formatConfidenceLabel('high', true),
      bg: 'bg-emerald-500/10 text-state-favorable border-emerald-500/20',
      icon: ShieldCheck,
    },
    medium: {
      label: formatConfidenceLabel('medium', true),
      bg: 'bg-amber-500/10 text-state-attention border-amber-500/20',
      icon: Shield,
    },
    low: {
      label: formatConfidenceLabel('low', true),
      bg: 'bg-rose-500/10 text-state-alert border-rose-500/20',
      icon: ShieldAlert,
    },
    unavailable: {
      label: formatConfidenceLabel('unavailable', true),
      bg: 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-500/20',
      icon: ShieldAlert,
    },
  }[confidenceKey]

  const Icon = config.icon
  const hasCoverage = typeof summary.coverage_pct === 'number' && Number.isFinite(summary.coverage_pct)
  const hasCounts = Number.isFinite(summary.metrics_available) && Number.isFinite(summary.metrics_expected) && summary.metrics_expected > 0
  const percentage = hasCoverage ? new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(summary.coverage_pct) : null
  const isToday = selectedDate === formatLocalDateKey()
  const freshnessSource = summary.last_sync_at || summary.evaluated_at || (isToday ? selectedDate : undefined)
  const freshness = formatDataFreshness(freshnessSource, {
    isHistorical: !isToday,
    staleThresholdHours: summary.last_sync_at ? STALE_THRESHOLDS.WEARABLE_HOURS : undefined,
  })

  return (
    <div
      title={`Qualidade dos dados · ${config.label} · ${freshness.text}`}
      className={`flex max-w-full flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 rounded-radius-md text-xs font-semibold border ${config.bg} transition-all`}
    >
      <span className="inline-flex items-center gap-1">
        <Icon aria-hidden="true" className="h-3.5 w-3.5" />
        Qualidade dos dados · <span>{config.label}</span>
      </span>
      <span className="font-normal">
        Cobertura média do dia {hasCoverage ? <span>({percentage}%)</span> : 'indisponível'}
      </span>
      {hasCounts && <span className="font-normal">{summary.metrics_available}/{summary.metrics_expected} métricas disponíveis</span>}
      {freshness.isStale && (
        <span className="text-xs text-rose-500 font-bold ml-0.5">• Desatualizado</span>
      )}
    </div>
  )
}
