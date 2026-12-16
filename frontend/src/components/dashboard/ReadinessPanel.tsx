import { dailyPath } from '../../lib/chartTime'
import { useEffect, useState } from 'react'
import { Activity, HeartPulse, Moon, Star, Wind, Zap } from 'lucide-react'
import { formatIsoDatePtBr, formatMetricValueString } from '../../lib/formatters'
import { requestJson } from '../../lib/api'
import { Button, Input, Select } from '../ui'
import type { FavoriteMetric } from './preferences'
import { FormaViva, VisualTrend, endpointReference } from './FormaViva'

type SparkPoint = { date_ref: string; value: number }
type Baseline = {
  median?: number | null
  p16?: number | null
  p84?: number | null
  status?: string
  window_days?: number
  valid_days?: number
  required_days?: number
  recent_valid_days?: number
  required_recent_days?: number
  kind?: 'principal' | 'provisional'
}
type SleepPart = { value: number | null; score: number | null; weight: number; status: string; share_pct?: number; baseline?: Baseline; formula?: string }
export type Indicator = {
  metric_key: string
  label: string
  value: number | null
  unit: string
  score: number | null
  classification: string | null
  status: string
  reason?: string | null
  confidence: string
  baseline?: Baseline | null
  delta_pct?: number | null
  reference?: { type?: string; value?: number; unit?: string; source?: string } | null
  source?: string | null
  method?: string | null
  method_version?: string
  sparkline?: SparkPoint[]
  metric_provenance?: Record<string, unknown>
  personal_status?: string | null
  delta_bpm?: number | null
  sustained_elevation?: boolean
  aha_context?: string
  cardiovascular?: Record<string, Indicator>
  daily_measurement?: { value: number; method: string | null }
  sleep_components?: Record<string, SleepPart>
  sleep_context?: { start_local?: string; end_local?: string; light_minutes?: number | null; awakenings: number | null; long_awakenings?: number | null; zepp_score: number | null; latency_minutes: number | null; efficiency_pct: number | null; adult_reference_applicable: boolean; adult_duration_context: boolean }
  regularity?: { valid_nights: number; required_nights: number; onset_variation_minutes?: number; wake_variation_minutes?: number }
}
export type ReadinessPayload = {
  date_ref: string
  score: number | null
  label: string
  classification: string | null
  state: string
  confidence: string
  confidence_index: number
  method_version?: string
  primary_action: string
  factors: Array<{ metric: string; label: string; impact: 'positive' | 'negative' | 'neutral'; contribution: number; change_pct?: number }>
  limitations: string[]
  components: Array<{ metric_key: string; weight: number; score: number }>
  comparisons: {
    previous_day: { score: number | null; delta: number | null }
    previous_7_days: { average: number | null; days_with_score: number; delta: number | null }
  }
  coverage: { objective_components: number; objective_weight: number; status: 'complete' | 'partial' | 'insufficient' }
  indicators: Record<string, Indicator>
}

const DEFINITIONS = [
  { key: 'sleep_minutes', icon: Moon },
  { key: 'hrv_ms', icon: HeartPulse },
  { key: 'rhr_bpm', icon: Activity },
  { key: 'respiratory_rate_rpm', icon: Wind },
  { key: 'steps', icon: Activity },
  { key: 'energy_perceived', icon: Zap },
] as const

const READINESS_COMPONENTS = [
  { key: 'sleep_minutes', label: 'Sono' },
  { key: 'hrv_ms', label: 'VFC · RMSSD' },
  { key: 'rhr_bpm', label: 'FC de repouso' },
  { key: 'energy_perceived', label: 'Disposição' },
] as const

const NIGHTLY_KEYS: Record<string, string> = {
  sleep_minutes: 'sleep_composite', hrv_ms: 'hrv_nightly', rhr_bpm: 'readiness_heart_rate',
}

function scoreToneClass(score: number | null, kind: 'text' | 'fill' = 'fill'): string {
  if (score == null) return kind === 'text' ? 'text-slate-500 dark:text-slate-400' : 'bg-slate-300 dark:bg-slate-700'
  if (score >= 75) return kind === 'text' ? 'text-state-favorable' : 'bg-state-favorable'
  if (score >= 60) return kind === 'text' ? 'text-state-attention' : 'bg-state-attention'
  if (score >= 40) return kind === 'text' ? 'text-state-caution' : 'bg-state-caution'
  return kind === 'text' ? 'text-state-alert' : 'bg-state-alert'
}

function formatDelta(value: number | null): string {
  if (value == null) return ''
  const formatted = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(Math.abs(value))
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${formatted} pontos`
}

const CONFIDENCE_LABELS: Record<string, string> = {
  high: 'Alta', medium: 'Moderada', low: 'Baixa', unavailable: 'Dados insuficientes',
}
const STATUS_LABELS: Record<string, string> = {
  scored: 'Nota disponível', no_observation: 'Sem medição nesta data',
  quality_unverified: 'Origem ou qualidade não verificável', stale: 'Medição desatualizada',
  baseline_insufficient: 'Histórico pessoal insuficiente', incompatible_method: 'Método não comparável',
  invalid_value: 'Valor fora do domínio válido', personal_target_missing: 'Meta pessoal não configurada',
  not_scored: 'Sem metodologia disponível',
  missing: 'Sem medição nesta data',
  invalid: 'Medição inválida ou conflitante',
  coverage_unknown: 'Cobertura não verificável',
  insufficient_coverage: 'Cobertura da noite insuficiente',
  calibrating: 'Referência em calibração',
  eligible: 'Medição elegível',
  target_missing: 'Meta de sono indisponível',
}
const METHOD_EXPLANATIONS: Record<string, string> = {
  sleep_minutes: 'Aderência à meta de duração de sono configurada (minutos observados ÷ meta, limitada a 100).',
  hrv_ms: 'RMSSD comparado à mediana pessoal e ao desvio absoluto mediano na escala logarítmica; exige protocolo, origem e dispositivo comparáveis.',
  rhr_bpm: 'FC de repouso comparada à mediana pessoal por desvio robusto; valores muito baixos também podem reduzir a nota experimental.',
  respiratory_rate_rpm: 'Variação em relação à mediana pessoal por desvio robusto; a nota permanece experimental.',
  steps: 'Aderência à meta diária de passos resolvida pelo mesmo critério da área Passos; não representa uma escala clínica.',
  energy_perceived: 'Escala subjetiva do check-in de energia convertida de 1–5 para 0–100.',
  sleep_composite: 'O composto usa duração (50%), continuidade (30%), sono profundo (10%) e REM (10%). Para r = duração/meta, a nota de duração é 85×r quando r≥0,80 e 85×r×(r/0,80)² abaixo disso. É uma heurística experimental do Hub, sem validação clínica.',
  hrv_nightly: 'Mediana do RMSSD das janelas do episódio de sono, comparada a noites do mesmo dispositivo. A cobertura descreve onde houve amostras.',
  readiness_heart_rate: 'O cálculo compara a FC com o histórico do mesmo método. A média noturna, a estimativa Zepp e o repouso acordado têm referências pessoais próprias.',
}

function formatValue(value: number | null, unit: string, key: string): string {
  if (value == null || !Number.isFinite(value)) return 'Sem registro'
  if (key === 'sleep_minutes' || key === 'sleep_composite') {
    const minutes = Math.round(value)
    return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}m`
  }
  const formatted = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: key === 'rhr_bpm' || key === 'steps' ? 0 : 1 }).format(value)
  return formatMetricValueString(formatted, unit)
}

function Sparkline({ points, label }: { points: SparkPoint[]; label: string }) {
  const values = points.map(point => point.value).filter(Number.isFinite)
  if (!values.length) return <span className="text-xs text-slate-500 dark:text-slate-400">Histórico curto</span>
  const min = Math.min(...values)
  const max = Math.max(...values)
  const spread = max - min || 1
  const path = dailyPath(points, value => 28 - ((value - min) / spread) * 24)
  return (
    <svg aria-label={`Tendência de ${label} nos dias registrados`} role="img" viewBox="0 0 100 32" className="h-8 w-full overflow-visible text-emerald-600 dark:text-emerald-400">
      <path d={path} fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

type MetricSeries = { points: Array<{ date_ref: string; value: number | null; status: string; observed_value: number | null; measurement_method?: string | null }> }

function referenceProgress(baseline: Baseline) {
  return `${baseline.valid_days ?? 0}/${baseline.required_days ?? '—'} noites válidas em ${baseline.window_days ?? '—'} dias`
}

function NightlyContext({ indicator }: { indicator: Indicator }) {
  const { sleep_components: parts, sleep_context: context, regularity, cardiovascular } = indicator
  if (parts) {
    const labels: Record<string, string> = { duration: 'Duração', continuity: 'Tempo acordado (WASO)', deep: 'Sono profundo', rem: 'Sono REM' }
    return <div className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-400">
      {context?.start_local && context?.end_local && <p>Episódio principal · {context.start_local.slice(11, 16)} às {context.end_local.slice(11, 16)}</p>}
      <dl className="space-y-2">
        {Object.entries(parts).map(([key, part]) => <div key={key} className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
          <dt className="font-semibold text-slate-800 dark:text-slate-200">{labels[key]} · {part.weight * 100}%</dt>
          <dd>{part.value == null ? 'Sem registro' : `${part.value} min`}{part.share_pct != null ? ` (${part.share_pct}%)` : ''} · {part.score == null ? STATUS_LABELS[part.status] : `${Math.round(part.score)}/100`}</dd>
        </div>)}
      </dl>
      {context?.awakenings != null && <p>Despertares registrados pela Zepp · {context.awakenings}</p>}
      {context?.long_awakenings != null && <p>Despertares acima de 5 min · {context.long_awakenings}{context.adult_reference_applicable ? ' (referência adulta até 1)' : ''}.</p>}
      {(context?.latency_minutes != null || context?.efficiency_pct != null) && <p>
        {context.latency_minutes == null ? '' : `Latência de ${context.latency_minutes} min${context.adult_reference_applicable ? ' (referência adulta até 30 min)' : ''}. `}
        {context.efficiency_pct == null ? '' : `Eficiência de ${context.efficiency_pct}%${context.adult_reference_applicable ? ' (referência adulta a partir de 85%)' : ''}.`}
      </p>}
      {context?.adult_reference_applicable && parts.continuity?.value != null && <p>Referência adulta de continuidade · até 20 min acordado após adormecer.</p>}
      {context?.adult_duration_context && <p>O consenso AASM/SRS recomenda ao menos 7 h habituais para adultos de 18 a 60 anos.</p>}
      {context?.zepp_score != null && <p>Nota da Zepp · {context.zepp_score}/100</p>}
      {regularity && <p>Regularidade · {regularity.onset_variation_minutes == null
        ? `${regularity.valid_nights}/${regularity.required_nights} noites válidas nos 7 dias anteriores`
        : `Variação de ${regularity.onset_variation_minutes} min ao adormecer e ${regularity.wake_variation_minutes} min ao despertar`}</p>}
    </div>
  }
  if (!cardiovascular) return null
  return <div className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-400">
    <h5 className="font-semibold text-slate-800 dark:text-slate-200">Avaliação cardiovascular</h5>
    {Object.entries(cardiovascular).map(([series, heart]) => <div key={series}>
      <p className="font-semibold text-slate-800 dark:text-slate-200">{heart.label}</p>
      <p>{formatValue(heart.value, heart.unit, heart.metric_key)}
        {heart.personal_status ? ` · ${heart.personal_status}` : heart.value != null ? ` · ${STATUS_LABELS[heart.status] ?? heart.status}` : ''}
        {heart.delta_bpm != null ? ` (${heart.delta_bpm > 0 ? '+' : ''}${heart.delta_bpm.toLocaleString('pt-BR')} bpm)` : ''}
      </p>
      {heart.aha_context && <p>AHA · {heart.aha_context} de 60–100 bpm</p>}
      {heart.aha_context?.startsWith('abaixo') && <p>Valores abaixo de 60 bpm dependem do contexto individual.</p>}
      {heart.sustained_elevation && <p>Acima do habitual por três dias consecutivos.</p>}
    </div>)}
  </div>
}

function shiftDate(dateRef: string, daysBack: number): string {
  const [year, month, day] = dateRef.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day - daysBack))
  return date.toISOString().slice(0, 10)
}

function MetricTile({
  indicator, icon: Icon, selectedDate, favoriteKey, isFavorite, onToggleFavorite, formaViva = false,
}: {
  indicator: Indicator
  icon: typeof Moon
  selectedDate: string
  favoriteKey: FavoriteMetric
  isFavorite: boolean
  formaViva?: boolean
  onToggleFavorite: (metric: FavoriteMetric) => void
}) {
  const provenance = indicator.metric_provenance ?? {}
  const scoreAvailable = indicator.score != null
  const canLoadSeries = indicator.metric_key !== 'energy_perceived'
  const [expanded, setExpanded] = useState(false)
  const [period, setPeriod] = useState('30')
  const [customRange, setCustomRange] = useState(() => ({ start: shiftDate(selectedDate, 29), end: selectedDate }))
  const [series, setSeries] = useState<MetricSeries | null>(null)
  const [seriesLoading, setSeriesLoading] = useState(false)
  const [seriesError, setSeriesError] = useState(false)

  useEffect(() => {
    setCustomRange({ start: shiftDate(selectedDate, 29), end: selectedDate })
  }, [selectedDate])

  useEffect(() => {
    if (!expanded || !canLoadSeries) return
    let current = true
    const days = Number(period)
    const startDate = period === 'custom' ? customRange.start : shiftDate(selectedDate, days - 1)
    const endDate = period === 'custom' ? customRange.end : selectedDate
    if (!startDate || !endDate || startDate > endDate || endDate > selectedDate) {
      setSeries(null)
      setSeriesError(true)
      setSeriesLoading(false)
      return
    }
    setSeriesLoading(true)
    setSeriesError(false)
    const query = new URLSearchParams({
      metric: indicator.metric_key,
      start_date: startDate,
      end_date: endDate,
    })
    requestJson<MetricSeries>(`/api/dashboard/series?${query.toString()}`)
      .then(result => { if (current) setSeries(result) })
      .catch(() => { if (current) { setSeries(null); setSeriesError(true) } })
      .finally(() => { if (current) setSeriesLoading(false) })
    return () => { current = false }
  }, [expanded, canLoadSeries, indicator.metric_key, period, customRange, selectedDate])

  const scorePoints = (series?.points ?? []).map(point => point.value).filter((value): value is number => typeof value === 'number' && Number.isFinite(value))
  const scoreSpread = Math.max(...scorePoints, 100) - Math.min(...scorePoints, 0) || 1
  const scorePath = dailyPath(series?.points ?? [], value => 32 - ((value - Math.min(...scorePoints, 0)) / scoreSpread) * 28)
  return (
    <article className="min-w-0 rounded-radius-lg border border-slate-200 bg-surface-card p-3.5 [overflow-wrap:anywhere] dark:border-slate-800 sm:p-4" aria-label={indicator.label}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <Icon aria-hidden="true" className="h-4 w-4 shrink-0 text-slate-500 dark:text-slate-400" />
          <h4 className="truncate text-sm font-semibold text-slate-800 dark:text-slate-100">{indicator.label}</h4>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            aria-label={`${isFavorite ? 'Remover' : 'Adicionar'} ${indicator.label} ${isFavorite ? 'dos' : 'aos'} favoritos`}
            aria-pressed={isFavorite}
            title={isFavorite ? 'Remover dos favoritos' : 'Adicionar aos favoritos'}
            onClick={() => onToggleFavorite(favoriteKey)}
            className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-radius-sm text-amber-600 hover:bg-amber-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:text-amber-400 dark:hover:bg-slate-800"
          ><Star aria-hidden="true" className={`h-4 w-4 ${isFavorite ? 'fill-current' : ''}`} /></button>
          {scoreAvailable ? (
            <span className="text-sm font-bold tabular-nums text-slate-800 dark:text-white">
              {Math.round(indicator.score!)}<span className="text-xs font-medium text-slate-500">/100</span>
            </span>
          ) : <span className="text-xs text-slate-500 dark:text-slate-400">Sem nota</span>}
        </div>
      </div>
      <p className="mt-2 text-xl font-bold tabular-nums tracking-tight text-slate-950 dark:text-white">
        {formatValue(indicator.value, indicator.unit, indicator.metric_key)}
      </p>
      <p className="mt-1 min-h-5 text-xs text-slate-600 dark:text-slate-400">
        {scoreAvailable ? [indicator.classification, indicator.personal_status].filter(Boolean).join(' · ') : STATUS_LABELS[indicator.status] ?? indicator.reason ?? 'Sem dados suficientes'}
      </p>
      {indicator.metric_key === 'hrv_nightly' && indicator.baseline && <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
        {referenceProgress(indicator.baseline)} · {indicator.baseline.recent_valid_days ?? 0}/{indicator.baseline.required_recent_days ?? 3} nos últimos 7 dias
        {indicator.baseline.kind === 'provisional' ? ' · referência provisória' : ''}
      </p>}
      {indicator.daily_measurement && <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
        Registro diário separado · {formatValue(indicator.daily_measurement.value, 'ms', indicator.metric_key)}
      </p>}
      <p className="mt-1 text-xs text-content-secondary">{formatIsoDatePtBr(selectedDate)} · {indicator.source || 'Origem não informada'}</p>
      <div className="mt-2"><Sparkline points={indicator.sparkline ?? []} label={indicator.label} /></div>
      <details className="mt-2 border-t border-slate-100 pt-2 dark:border-slate-800" onToggle={event => setExpanded(event.currentTarget.open)}>
        <summary className="min-h-9 cursor-pointer rounded text-xs font-semibold text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:text-slate-300">
          Histórico, referência e metodologia
        </summary>
        <dl className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-3 gap-y-1 text-xs text-slate-600 dark:text-slate-400">
          <dt>Baseline pessoal</dt>
          <dd className="text-right">{indicator.baseline?.median != null ? formatValue(indicator.baseline.median, indicator.unit, indicator.metric_key) : 'Indisponível'}</dd>
          {indicator.baseline && <><dt>Calibração</dt><dd className="text-right">{referenceProgress(indicator.baseline)}{indicator.baseline.kind ? ` · ${indicator.baseline.kind === 'principal' ? 'principal' : 'provisória'}` : ''}</dd></>}
          <dt>Referência</dt><dd className="text-right">{indicator.reference?.type === 'personal_target' && indicator.reference.value != null ? `Meta pessoal: ${formatValue(indicator.reference.value, indicator.reference.unit ?? indicator.unit, indicator.metric_key)}` : indicator.reference?.type === 'daily_target' && indicator.reference.value != null ? `Meta do dia: ${formatValue(indicator.reference.value, indicator.reference.unit ?? indicator.unit, indicator.metric_key)}${indicator.reference.source ? ` · ${indicator.reference.source}` : ''}` : 'Sem meta ou faixa aplicada'}</dd>
          <dt>Origem</dt><dd className="text-right">{indicator.source ?? 'Não informada'}</dd>
          <dt>Método</dt><dd className="text-right">{indicator.method ?? 'Não identificado'}</dd>
          {indicator.method_version && <><dt>Versão da metodologia</dt><dd className="text-right">{indicator.method_version}</dd></>}
          <dt>Qualidade</dt><dd className="text-right">{String(provenance.quality_status ?? STATUS_LABELS[indicator.status] ?? indicator.status)}</dd>
          <dt>Atualizada no sistema</dt><dd className="text-right">{typeof provenance.observed_at === 'string' ? new Date(provenance.observed_at).toLocaleString('pt-BR') : 'Horário não informado'}</dd>
          <dt>Confiança</dt><dd className="text-right">{CONFIDENCE_LABELS[indicator.confidence] ?? 'Dados insuficientes'}</dd>
          {typeof provenance.coverage_pct === 'number' && <><dt>Cobertura temporal</dt><dd className="text-right">{provenance.coverage_pct.toLocaleString('pt-BR')}%{typeof provenance.max_gap_minutes === 'number' ? ` · maior lacuna de ${provenance.max_gap_minutes} min` : ''}</dd></>}
          {provenance.signal_quality === 'unknown' && <><dt>Qualidade fisiológica</dt><dd className="text-right">Sem metadados verificáveis</dd></>}
        </dl>
        <NightlyContext indicator={indicator} />
        <p className="mt-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">{indicator.metric_key === 'energy_perceived' && indicator.method_version?.startsWith('health-scoring@2.') ? 'A disposição do check-in complementa a leitura dos três sinais objetivos.' : METHOD_EXPLANATIONS[indicator.metric_key] ?? 'Pontuação experimental calculada no Hub.'}</p>
        {canLoadSeries && <div className="mt-3 border-t border-slate-100 pt-3 dark:border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h5 className="text-xs font-semibold text-slate-800 dark:text-slate-200">Série diária e nota</h5>
            <label className="sr-only" htmlFor={`period-${indicator.metric_key}`}>Período do histórico</label>
            <Select id={`period-${indicator.metric_key}`} value={period} onChange={event => setPeriod(event.target.value)} className="min-h-9 px-2 text-xs">
              {['7', '30', '90', '180', '365'].map(days => <option key={days} value={days}>{days} dias</option>)}
              <option value="custom">Personalizado</option>
            </Select>
          </div>
          {period === 'custom' && <div className="mt-2 grid gap-2 sm:grid-cols-2">
            <div><label className="text-xs text-slate-600 dark:text-slate-400" htmlFor={`series-start-${indicator.metric_key}`}>Início</label><Input id={`series-start-${indicator.metric_key}`} type="date" min={shiftDate(selectedDate, 365)} max={selectedDate} value={customRange.start} onChange={event => setCustomRange(current => ({ ...current, start: event.target.value }))} className="mt-1 min-h-9 px-2 text-xs" /></div>
            <div><label className="text-xs text-slate-600 dark:text-slate-400" htmlFor={`series-end-${indicator.metric_key}`}>Fim</label><Input id={`series-end-${indicator.metric_key}`} type="date" min={shiftDate(selectedDate, 365)} max={selectedDate} value={customRange.end} onChange={event => setCustomRange(current => ({ ...current, end: event.target.value }))} className="mt-1 min-h-9 px-2 text-xs" /></div>
          </div>}
          {seriesLoading ? <p role="status" className="mt-2 text-xs text-slate-500">Carregando histórico…</p> : seriesError ? <p role="alert" className="mt-2 text-xs text-rose-700 dark:text-rose-300">Falha ao carregar o histórico.</p> : series?.points.length ? <>
            {formaViva && <VisualTrend label={indicator.label} unit={indicator.unit} reference={endpointReference(indicator)} points={indicator.sparkline ?? []} />}
            {scorePoints.length > 0 && <svg role="img" aria-label={`Evolução da nota de ${indicator.label} de ${series.points[0]?.date_ref} a ${series.points[series.points.length - 1]?.date_ref}`} viewBox="0 0 100 36" className="mt-2 h-14 w-full overflow-visible text-emerald-600 dark:text-emerald-400"><path d={scorePath} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>}
            <div className="mt-2 max-h-44 overflow-y-auto rounded border border-slate-100 dark:border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-50 text-slate-600 dark:bg-slate-900 dark:text-slate-400"><tr><th className="px-2 py-1.5 font-semibold">Data</th><th className="px-2 py-1.5 text-right font-semibold">Valor</th><th className="px-2 py-1.5 text-right font-semibold">Nota</th></tr></thead>
                <tbody>{series.points.slice().reverse().map(point => <tr key={point.date_ref} className="border-t border-slate-100 dark:border-slate-800"><td className="px-2 py-1.5 text-slate-600 dark:text-slate-400">{point.date_ref}</td><td className="px-2 py-1.5 text-right tabular-nums">{formatValue(point.observed_value, indicator.unit, indicator.metric_key)}</td><td className="px-2 py-1.5 text-right tabular-nums">{point.value == null ? '—' : `${Math.round(point.value)}/100`}</td></tr>)}</tbody>
              </table>
            </div>
          </> : <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Sem observações para o período.</p>}
        </div>}
      </details>
    </article>
  )
}

export function describeRecovery(score: number | null): string {
  if (score == null) return 'Ainda não há cobertura suficiente para estimar a prontidão com confiança.'
  if (score < 60) return 'Os sinais disponíveis sugerem recuperação abaixo das suas referências pessoais.'
  if (score < 75) return 'Há sinais mistos de recuperação. Considere como você está se sentindo antes de ajustar a rotina.'
  return 'Os sinais disponíveis estão próximos ou acima das suas referências pessoais.'
}

export function ReadinessPanel({
  selectedDate, refreshKey = 0, favoriteMetrics = [], onToggleFavorite = () => {},
  formaViva = false, daily = null, measurements = [],
}: {
  selectedDate: string
  formaViva?: boolean
  daily?: Record<string, unknown> | null
  measurements?: (Record<string, unknown> & { date_ref: string })[]
  refreshKey?: number
  favoriteMetrics?: FavoriteMetric[]
  onToggleFavorite?: (metric: FavoriteMetric) => void
}) {
  const [payload, setPayload] = useState<ReadinessPayload | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    let current = true
    setLoading(true)
    setError(false)
    requestJson<ReadinessPayload>(`/api/dashboard/day?date_ref=${encodeURIComponent(selectedDate)}`)
      .then(result => { if (current) setPayload(result) })
      .catch(() => { if (current) { setPayload(null); setError(true) } })
      .finally(() => { if (current) setLoading(false) })
    return () => { current = false }
  }, [selectedDate, refreshKey, retry])

  if (loading) return <section aria-label="Prontidão diária" aria-busy="true" className="surface-card animate-pulse rounded-radius-xl p-5"><div className="h-6 w-40 rounded bg-slate-200 dark:bg-slate-800" /><div className="mt-4 h-28 rounded bg-slate-100 dark:bg-slate-800" /></section>
  if (error) return <section aria-label="Prontidão diária" role="alert" className="surface-card rounded-radius-xl border border-rose-300 p-4 text-sm text-rose-800 dark:border-rose-900 dark:text-rose-200">Não foi possível carregar a prontidão. {formaViva ? <Button variant="ghost" size="sm" onClick={() => setRetry(count => count + 1)}>Tentar novamente</Button> : 'Atualize a dashboard para tentar novamente.'}</section>
  if (!payload?.indicators || !payload.comparisons || !Array.isArray(payload.factors) || !Array.isArray(payload.components)) {
    return <section role="status" className="surface-card p-4">Prontidão indisponível para este dia.</section>
  }

  const score = payload.score
  const nightly = payload.method_version?.startsWith('health-scoring@2.') ?? false
  const circumference = 2 * Math.PI * 42
  const offset = score == null ? circumference : circumference * (1 - score / 100)
  const comparison = payload.comparisons
  const factorSummary = [
    ...(['negative', 'positive'] as const).flatMap(impact => {
      const labels = payload.factors.filter(factor => factor.impact === impact).map(factor => factor.label)
      if (!labels.length) return []
      return [`${impact === 'negative' ? 'Atenção' : 'Favoráveis'}: ${labels.join(', ')}`]
    }),
  ].join(' · ')
  const recoveryDescription = describeRecovery(score)
  const listed = DEFINITIONS.map(definition => {
    const indicator = payload.indicators[(nightly && NIGHTLY_KEYS[definition.key]) || definition.key]
    return indicator ? { ...definition, indicator } : null
  }).filter((value): value is NonNullable<typeof value> => value !== null)
    .sort((left, right) => Number(favoriteMetrics.includes(right.key)) - Number(favoriteMetrics.includes(left.key)))
  const componentRows = READINESS_COMPONENTS.map(definition => {
    const key = (nightly && NIGHTLY_KEYS[definition.key]) || definition.key
    const indicator = payload.indicators[key]
    return {
      key, indicator, label: nightly ? indicator?.label ?? definition.label : definition.label,
      score: payload.components.find(component => component.metric_key === key)?.score ?? null,
    }
  })
  const ringTone = scoreToneClass(score, 'text')

  const evidence = (
    <section aria-label={formaViva ? "Método e sinais de prontidão" : "Prontidão diária"} className="space-y-3">
      <div data-hub3-readiness-hero className="bg-surface-card rounded-radius-lg border border-border-default p-3 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-[0.1em] text-content-secondary">Leitura do dia · {formatIsoDatePtBr(payload.date_ref)}</p>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
              <h2 className="text-base font-bold text-slate-950 dark:text-white">Prontidão diária</h2>
              <span className="rounded-radius-sm border border-border-default px-2 py-0.5 text-xs text-content-secondary">Experimental</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-label={`${favoriteMetrics.includes('readiness') ? 'Remover' : 'Adicionar'} Prontidão diária ${favoriteMetrics.includes('readiness') ? 'dos' : 'aos'} favoritos`}
              aria-pressed={favoriteMetrics.includes('readiness')}
              title={favoriteMetrics.includes('readiness') ? 'Remover dos favoritos' : 'Adicionar aos favoritos'}
              onClick={() => onToggleFavorite('readiness')}
              className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-radius-sm text-amber-600 hover:bg-amber-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:text-amber-400 dark:hover:bg-slate-800"
            ><Star aria-hidden="true" className={`h-4 w-4 ${favoriteMetrics.includes('readiness') ? 'fill-current' : ''}`} /></button>
          </div>
          <p className="text-xs text-content-secondary">
            Confiança do modelo: {CONFIDENCE_LABELS[payload.confidence] ?? 'indisponível'}{score != null && !nightly && Number.isFinite(payload.confidence_index) ? ` · ${Math.round(payload.confidence_index)}%` : ''}
          </p>
        </div>
        <div data-hub3-readiness-content>
          <div data-hub3-readiness-summary className="min-w-0">
            <div className="mt-4 grid grid-cols-[4.5rem_minmax(0,1fr)] items-center gap-3 sm:grid-cols-[108px_minmax(0,1fr)] sm:gap-5">
              <div className="flex justify-center sm:justify-start">
                <div className="relative size-[4.5rem] sm:size-28 shrink-0" role="img" aria-label={score == null ? (nightly ? 'Prontidão em calibração' : 'Prontidão sem pontuação: dados insuficientes') : `Prontidão diária ${score} de 100`}>
                  <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90">
                    <circle cx="50" cy="50" r="42" fill="none" stroke="currentColor" strokeWidth="7" className="text-slate-200 dark:text-slate-800" />
                    <circle cx="50" cy="50" r="42" fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round" strokeDasharray={circumference} strokeDashoffset={offset} className={ringTone} />
                  </svg>
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    <strong className="text-xl sm:text-metric tabular-nums text-content-primary">{score ?? '—'}</strong>
                    <span className="text-xs font-semibold text-content-secondary">de 100</span>
                  </div>
                </div>
              </div>
              <div className="min-w-0">
                <h3 className={`text-xl font-extrabold sm:text-3xl ${ringTone}`}>
                  {score == null ? (nightly ? 'Em calibração' : 'Dados insuficientes') : `${payload.classification || payload.label || 'Sem classificação'}${payload.coverage?.status === 'partial' ? ' · estimativa parcial' : ''}`}
                </h3>
                {factorSummary && <p className="mt-1 text-sm font-semibold text-content-primary">
                  {factorSummary}
                </p>}
                {!factorSummary && <p className="mt-1 text-sm text-content-secondary">{recoveryDescription}</p>}
              </div>
            </div>
            {factorSummary && <p className="mb-3 text-sm text-content-secondary">{recoveryDescription}</p>}
          </div>

          <aside data-hub3-signal-readout aria-label="Sinais objetivos da prontidão">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.1em] text-content-secondary">Sinais objetivos</p>
                <p className="mt-1 font-mono text-sm font-semibold tabular-nums text-content-primary">
                  {payload.coverage ? `${payload.coverage.objective_components} de 3 elegíveis` : 'Cobertura indisponível'}
                </p>
              </div>
              <span className="rounded-radius-sm border border-border-default px-2 py-1 text-xs text-content-secondary">
                {payload.coverage?.status === 'complete' ? 'Cobertura completa' : payload.coverage?.status === 'partial' ? 'Cobertura parcial' : payload.coverage?.status === 'insufficient' ? 'Cobertura insuficiente' : 'Sem confirmação'}
              </span>
            </div>
            <ul aria-label="Sinais principais" className="mt-2 divide-y divide-border-default">
              {componentRows.slice(0, 3).map(({ key, label, indicator }) => {
                const value = !indicator ? 'Sem registro'
                  : indicator.status === 'quality_unverified' ? 'Sem verificação'
                  : indicator.status === 'invalid' || indicator.status === 'invalid_value' ? STATUS_LABELS[indicator.status] ?? 'Medição inválida'
                  : formatValue(indicator.value, indicator.unit, key)
                return (
                  <li key={key} className="flex min-w-0 items-start justify-between gap-3 py-2.5">
                    <span className="min-w-0">
                      <span className="block text-xs font-medium text-content-secondary">{label}</span>
                      <span className="mt-0.5 block break-words text-xs text-content-secondary">{indicator?.source || 'Origem não informada'}</span>
                    </span>
                    <span className="shrink-0 text-right text-sm font-bold tabular-nums text-content-primary">{value}</span>
                  </li>
                )
              })}
            </ul>
          </aside>
        </div>

        <div data-hub3-model-details>
          <div className="min-w-0">
            <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
              {componentRows.map(component => component.key === 'energy_perceived' && nightly ? (
                <div key={component.key} className="flex items-start justify-between gap-3 text-sm">
                  <span className="text-slate-700 dark:text-slate-300">{component.label}</span>
                  <span className="text-right font-semibold text-slate-600 dark:text-slate-400">{component.indicator?.value != null ? `${component.indicator.value}/5` : 'Sem check-in'}</span>
                </div>
              ) : (
                <div key={component.key}>
                  <div className="flex items-center justify-between gap-3 text-sm">
                    <span className="text-slate-700 dark:text-slate-300">{component.label}</span>
                    <span className={`font-bold tabular-nums ${scoreToneClass(component.score, 'text')}`}>
                      {component.score == null ? (nightly ? STATUS_LABELS[component.indicator?.status] ?? 'Sem nota' : 'Sem nota') : `${Math.round(component.score)}/100`}
                    </span>
                  </div>
                  <div
                    className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800"
                    role="progressbar"
                    aria-label={`Pontuação de ${component.label}`}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={component.score == null ? undefined : Math.round(component.score)}
                    aria-valuetext={component.score == null ? (nightly ? STATUS_LABELS[component.indicator?.status] ?? 'Sem nota' : 'Sem nota; dados insuficientes') : `${Math.round(component.score)} de 100`}
                  >
                    <div className={`h-full rounded-full transition-[width] ${scoreToneClass(component.score)}`} style={{ width: `${Math.min(100, Math.max(0, component.score ?? 0))}%` }} />
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-4 rounded-radius-md bg-surface-canvas p-3">
              <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100">Orientação do dia</h4>
              <p className="mt-1 text-sm leading-relaxed text-slate-700 dark:text-slate-300">{payload.primary_action}</p>
            </div>
            <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600 dark:text-slate-400">
              <p>Ontem: <span className="font-semibold tabular-nums text-slate-800 dark:text-slate-200">{comparison.previous_day.score == null ? 'sem comparação' : `${comparison.previous_day.score}/100${comparison.previous_day.delta == null ? '' : ` · ${formatDelta(comparison.previous_day.delta)}`}`}</span></p>
              <p>7 dias anteriores: <span className="font-semibold tabular-nums text-slate-800 dark:text-slate-200">{comparison.previous_7_days.average == null ? 'sem base comparável' : `${comparison.previous_7_days.average.toLocaleString('pt-BR')}/100 · ${comparison.previous_7_days.days_with_score}/7 dias${comparison.previous_7_days.delta == null ? '' : ` · ${formatDelta(comparison.previous_7_days.delta)}`}`}</span></p>
            </div>
            {!nightly && payload.limitations?.length > 0 && <p className="mt-3 text-xs leading-relaxed text-slate-600 dark:text-slate-400">Limitações: {payload.limitations.join(' · ')}</p>}
          </div>
        </div>
        <p className="mt-3 border-t border-slate-100 pt-3 text-xs leading-relaxed text-slate-500 dark:border-slate-800 dark:text-slate-400">Pontuação experimental para acompanhamento pessoal. Não é escala clínica, diagnóstico ou recomendação médica.</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {listed.map(({ key, icon, indicator }) => <MetricTile key={key} indicator={indicator} icon={icon} selectedDate={selectedDate} formaViva={formaViva} favoriteKey={key} isFavorite={favoriteMetrics.includes(key)} onToggleFavorite={onToggleFavorite} />)}
      </div>
    </section>
  )
  return formaViva ? <FormaViva payload={payload} sleep={componentRows[0].indicator} hrv={componentRows[1].indicator}
    heart={componentRows[2].indicator} daily={daily} measurements={measurements} revision={refreshKey} tone={ringTone}
    confidence={CONFIDENCE_LABELS[payload.confidence] ?? 'indisponível'} favorite={favoriteMetrics.includes('readiness')}
    toggleFavorite={() => onToggleFavorite('readiness')}>{evidence}</FormaViva> : evidence
}
