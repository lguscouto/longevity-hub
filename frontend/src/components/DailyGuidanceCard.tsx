import React, { useEffect, useState } from 'react'
import { DailySignals, type DailySignal } from './dashboard/DailySignals'
import { formatIsoDatePtBr } from '../lib/formatters'
import { requestJson } from '../lib/api'

interface Factor {
  metric: string
  label: string
  change_pct?: number
  impact: 'positive' | 'negative' | 'neutral'
}

interface GuidanceIndicator {
  value?: number | null
  unit?: string
  label?: string
  method?: string | null
  status?: string
}

interface GuidanceResponse {
  state: 'optimal' | 'moderate' | 'recover' | 'insufficient_data'
  label: string
  confidence: string
  score?: number | null
  factors: Factor[]
  primary_action: string
  limitations: string[]
  coverage?: { objective_components: number }
  method_version?: string
  indicators?: Record<string, GuidanceIndicator>
}

function formatSleepSignal(minutes: number | null | undefined): string {
  if (typeof minutes !== 'number' || !Number.isFinite(minutes) || minutes <= 0) return 'Sem registro'
  const safeMinutes = Math.round(minutes)
  const hours = Math.floor(safeMinutes / 60)
  const mins = safeMinutes % 60
  return `${hours}h ${String(mins).padStart(2, '0')}m`
}

function formatNumericSignal(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'Sem registro'
  return new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
}

function resolveGuidanceSignals(guidance: GuidanceResponse, fallback?: DailySignal[]): DailySignal[] | undefined {
  if (!fallback || !guidance.method_version?.startsWith('health-scoring@2.') || !guidance.indicators) {
    return fallback
  }
  const sleep = guidance.indicators.sleep_composite
  const hrv = guidance.indicators.hrv_nightly
  const heart = guidance.indicators.readiness_heart_rate
  if (!sleep && !hrv && !heart) return fallback

  const hasSleep = typeof sleep?.value === 'number' && Number.isFinite(sleep.value) && sleep.value > 0
  const hasHrv = typeof hrv?.value === 'number' && Number.isFinite(hrv.value)
  const hasHeart = typeof heart?.value === 'number' && Number.isFinite(heart.value)

  const hrvLabel = hrv?.method === 'zepp_rmssd_window_median@1' ? 'VFC noturna' : 'VFC (RMSSD)'
  const heartLabel = heart?.method === 'zepp_sleep_window_heart_rate_mean@1'
    ? 'FC no sono'
    : heart?.method === 'awake_resting'
      ? 'FC repouso'
      : heart?.method?.startsWith('zepp_')
        ? 'FC (Zepp)'
        : 'FC no sono'

  return [
    {
      label: 'Sono',
      value: hasSleep ? formatSleepSignal(sleep?.value) : 'Sem registro',
    },
    {
      label: hrvLabel,
      value: hasHrv ? formatNumericSignal(hrv?.value) : 'Sem registro',
      unit: hasHrv ? (hrv?.unit ?? 'ms') : undefined,
    },
    {
      label: heartLabel,
      value: hasHeart ? formatNumericSignal(heart?.value) : 'Sem registro',
      unit: hasHeart ? (heart?.unit ?? 'bpm') : undefined,
    },
  ]
}

interface DailyGuidanceCardProps {
  selectedDate: string
  refreshKey?: number
  signals?: DailySignal[]
  presentation?: 'default' | 'editorial'
}

export const DailyGuidanceCard: React.FC<DailyGuidanceCardProps> = ({ selectedDate, refreshKey, signals, presentation = 'default' }) => {
  const [guidance, setGuidance] = useState<GuidanceResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let isMounted = true
    setLoading(true)
    setFailed(false)
    setGuidance(null)
    requestJson<GuidanceResponse>(`/api/daily-guidance?date_ref=${selectedDate}`)
      .then((data) => {
        if (isMounted) setGuidance(data)
      })
      .catch(() => {
        if (isMounted) setFailed(true)
      })
      .finally(() => {
        if (isMounted) setLoading(false)
      })

    return () => {
      isMounted = false
    }
  }, [selectedDate, refreshKey])

  if (failed) return <div role="status" className={`surface-card p-4 text-sm ${presentation === 'editorial' ? 'rounded-radius-xl' : ''}`}>Não foi possível carregar a orientação diária. Tente atualizar os dados.</div>
  if (!guidance) return loading ? <div role="status" className={`surface-card p-4 text-sm ${presentation === 'editorial' ? 'rounded-radius-xl' : ''}`}>Carregando orientação diária...</div> : null

  const stateKey = guidance?.state in { optimal: 1, moderate: 1, recover: 1, insufficient_data: 1 }
    ? guidance.state
    : 'insufficient_data'

  const stateColors = {
    optimal: 'text-state-favorable',
    moderate: 'text-state-attention',
    recover: 'text-state-caution',
    insufficient_data: 'text-state-missing',
  }[stateKey]

  const factorsList = Array.isArray(guidance?.factors) ? guidance.factors : []
  const limitationsList = Array.isArray(guidance?.limitations) ? guidance.limitations : []
  const guidanceLabel = !guidance.label || /^(unavailable|insufficient_data)$/i.test(guidance.label.trim())
    ? 'Dados insuficientes'
    : guidance.label
  const coverageText = guidance.method_version?.startsWith('health-scoring@2.') && guidance.coverage
    ? `${guidance.coverage.objective_components} de 3 sinais objetivos elegíveis`
    : null

  if (presentation === 'editorial') {
    return (
      <section aria-label="Orientação do dia" className="rounded-radius-xl border border-emerald-500/30 bg-emerald-500/5 p-5 sm:p-6 dark:border-emerald-800/60 dark:bg-emerald-950/25">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">Orientação do dia</h3>
          <span className="rounded-radius-full border border-emerald-500/30 bg-white/80 px-2.5 py-1 text-xs font-semibold text-emerald-800 dark:border-emerald-700/60 dark:bg-slate-900/70 dark:text-emerald-300">
            {guidanceLabel}
          </span>
        </div>
        <p className="mt-3 max-w-4xl text-lg font-medium leading-relaxed text-slate-800 sm:text-xl dark:text-slate-100">
          {guidance.primary_action || 'Confira seus registros e observe como você está hoje.'}
        </p>
        {limitationsList.length > 0 && (
          <p className="mt-3 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Dados limitados: {limitationsList.join('; ')}
          </p>
        )}
        {coverageText && <p className="mt-2 text-xs font-semibold text-slate-600 dark:text-slate-400">{coverageText}</p>}
      </section>
    )
  }

  const insufficient = stateKey === 'insufficient_data'
  const confidence = ({ high: 'alta', medium: 'moderada', low: 'baixa' } as Record<string, string>)[guidance.confidence] ?? 'indisponível'
  const reason = insufficient && limitationsList.length > 0
    ? limitationsList.join(' · ')
    : guidance.primary_action || 'Sem dados suficientes para recomendar intensidade.'
  const resolvedSignals = resolveGuidanceSignals(guidance, signals)

  return (
    <section aria-label="Prontidão do dia" className="space-y-3 rounded-radius-lg border border-border-default border-l-4 border-l-brand bg-surface-card p-3 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className={`text-2xl font-extrabold tracking-tight sm:text-3xl ${stateColors}`}>{guidanceLabel}</h2>
          <p className="mt-1 text-xs text-content-secondary">
            {formatIsoDatePtBr(selectedDate)} · Confiança do modelo {confidence}
          </p>
          {coverageText && <p className="mt-1 text-xs text-content-secondary">{coverageText}</p>}
        </div>
        <div className="shrink-0 text-right">
          <span className="block text-xs font-semibold text-content-secondary">Prontidão</span>
          <strong className="text-2xl tabular-nums">{guidance.score ?? '—'}</strong>
          {guidance.score != null && <span className="text-xs text-content-secondary">/100</span>}
        </div>
      </div>
      {factorsList.length > 0 && (
        <ul aria-label="Fatores observados" className="flex flex-wrap gap-x-4 gap-y-1 text-sm font-semibold">
          {factorsList.map((factor, index) => (
            <li key={index} className={factor.impact === 'negative' ? 'text-state-attention' : factor.impact === 'positive' ? 'text-state-favorable' : 'text-content-secondary'}>
              {factor.impact === 'negative' ? 'Atenção · ' : factor.impact === 'positive' ? 'Favorável · ' : ''}
              {factor.label}
              {typeof factor.change_pct === 'number' && Number.isFinite(factor.change_pct) && factor.change_pct !== 0 &&
                ` (${factor.change_pct > 0 ? '+' : ''}${factor.change_pct.toLocaleString('pt-BR')}%)`}
            </li>
          ))}
        </ul>
      )}
      {(insufficient || !factorsList.length) && <p className="text-sm text-content-secondary">{reason}</p>}
      {resolvedSignals && <DailySignals signals={resolvedSignals} />}
      {!insufficient && factorsList.length > 0 && <p className="text-sm font-medium text-content-primary">{reason}</p>}
      {!insufficient && limitationsList.length > 0 && <p className="text-xs text-content-secondary">{limitationsList.join(' · ')}</p>}
    </section>
  )
}
