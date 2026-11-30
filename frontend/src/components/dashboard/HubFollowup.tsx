import { useEffect, useMemo, useState } from 'react'
import { Activity, CalendarDays, Download, Lightbulb, Moon } from 'lucide-react'
import { requestJson } from '../../lib/api'
import { Select } from '../ui'

type SeriesPoint = { date_ref: string; value: number | null; status: string; observed_value: number | null; has_observation?: boolean }
type SeriesResponse = { label: string; points: SeriesPoint[] }
type InsightEvidence = { metric?: string; days?: number; values?: number[]; unit?: string; deficit_minutes?: number; observed_days?: number; eligible_dates?: string[]; expected_days?: number }
type Insight = { id: string; category: string; relevance: string; period: { start: string; end: string }; metrics: string[]; evidence: InsightEvidence[]; message: string }

const METRICS = {
  readiness: 'Prontidão diária',
  sleep_composite: 'Sono noturno',
  hrv_nightly: 'VFC · RMSSD noturna',
  readiness_heart_rate: 'FC da prontidão',
  steps: 'Adesão à meta de passos',
} as const
type HeatMetric = keyof typeof METRICS
type HeatRange = 'month' | 'year'

const RELEVANCE_LABELS: Record<string, string> = { low: 'baixa', moderate: 'moderada', high: 'alta' }
const UNSCORED_DAY: Record<string, string> = {
  calibrating: 'referência em calibração',
  insufficient_data: 'prontidão em calibração',
  coverage_unknown: 'cobertura não verificável',
  insufficient_coverage: 'cobertura insuficiente',
  invalid: 'medição inválida',
  target_missing: 'meta indisponível',
}

function describeEvidence(item: InsightEvidence): string {
  if (item.deficit_minutes != null) {
    const deficit = `${Math.floor(item.deficit_minutes / 60)}h ${String(item.deficit_minutes % 60).padStart(2, '0')}min de déficit`
    return `${deficit} · ${item.observed_days ?? 0}/${item.expected_days ?? '—'} dias elegíveis`
  }
  const values = item.values?.map(value => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)).join(', ')
  return [item.metric, item.days ? `${item.days} dias` : null, values ? `${values} ${item.unit ?? ''}`.trim() : null].filter(Boolean).join(' · ')
}

function dateKey(date: Date): string {
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, '0')}-${String(date.getUTCDate()).padStart(2, '0')}`
}

function formatDate(value: string): string {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, month - 1, day, 12).toLocaleDateString('pt-BR', { day: '2-digit', month: 'short', year: 'numeric' })
}

function cellStyle(point: SeriesPoint | undefined): string {
  if (!point || (!point.has_observation && point.value == null)) return 'border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-slate-900'
  if (point.value == null) return 'border-slate-400 bg-slate-300 dark:border-slate-600 dark:bg-slate-700'
  if (point.value >= 90) return 'border-emerald-800 bg-emerald-700 dark:border-emerald-300 dark:bg-emerald-500'
  if (point.value >= 75) return 'border-emerald-500 bg-emerald-300 dark:border-emerald-700 dark:bg-emerald-800'
  if (point.value >= 60) return 'border-yellow-500 bg-yellow-300 dark:border-yellow-700 dark:bg-yellow-800'
  if (point.value >= 40) return 'border-orange-500 bg-orange-300 dark:border-orange-700 dark:bg-orange-800'
  return 'border-red-600 bg-red-400 dark:border-red-500 dark:bg-red-700'
}

export function HealthHeatmap({ selectedDate, onSelectDate, refreshKey = 0 }: { selectedDate: string; onSelectDate: (date: string) => void; refreshKey?: number }) {
  const [metric, setMetric] = useState<HeatMetric>('readiness')
  const [range, setRange] = useState<HeatRange>('month')
  const [data, setData] = useState<SeriesResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const date = useMemo(() => {
    const [year, month, day] = selectedDate.split('-').map(Number)
    return new Date(Date.UTC(year, month - 1, day))
  }, [selectedDate])
  const start = range === 'month'
    ? dateKey(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), 1)))
    : dateKey(new Date(Date.UTC(date.getUTCFullYear(), 0, 1)))

  useEffect(() => {
    let current = true
    setLoading(true)
    setError(false)
    const query = new URLSearchParams({ metric, start_date: start, end_date: selectedDate })
    requestJson<SeriesResponse>(`/api/dashboard/series?${query.toString()}`)
      .then(result => { if (current) setData(result) })
      .catch(() => { if (current) { setData(null); setError(true) } })
      .finally(() => { if (current) setLoading(false) })
    return () => { current = false }
  }, [metric, start, selectedDate, refreshKey])

  const points = data?.points ?? []
  const byDate = new Map(points.map(point => [point.date_ref, point]))
  const dates: string[] = []
  const startDate = new Date(`${start}T00:00:00Z`)
  for (const cursor = new Date(startDate); cursor <= date; cursor.setUTCDate(cursor.getUTCDate() + 1)) dates.push(dateKey(cursor))

  const monthlyOffset = (new Date(`${start}T00:00:00Z`).getUTCDay() + 6) % 7
  const monthlyCells: Array<string | null> = [...Array(monthlyOffset).fill(null), ...dates]
  const weeks: Array<Array<string | null>> = []
  const weekOffset = (new Date(`${start}T00:00:00Z`).getUTCDay() + 6) % 7
  const annualPadded = [...Array(weekOffset).fill(null), ...dates]
  for (let index = 0; index < annualPadded.length; index += 7) weeks.push(annualPadded.slice(index, index + 7))

  const describe = (dateRef: string, point?: SeriesPoint) => {
    if (!point || (!point.has_observation && point.value == null)) return `${formatDate(dateRef)} · sem dados`
    if (point.value == null) return `${formatDate(dateRef)} · ${UNSCORED_DAY[point.status] ?? 'dado sem nota'}`
    return `${formatDate(dateRef)} · ${Math.round(point.value)}/100`
  }
  const renderCell = (day: string | null, index: number) => {
    if (!day) return <span key={`blank-${index}`} aria-hidden="true" className="h-5 w-5" />
    const point = byDate.get(day)
    const label = describe(day, point)
    return <button key={day} type="button" onClick={() => onSelectDate(day)} aria-label={label} aria-pressed={day === selectedDate} title={label} className={`h-5 w-5 rounded-radius-sm border transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${cellStyle(point)} ${day === selectedDate ? 'ring-2 ring-slate-950 ring-offset-1 dark:ring-white dark:ring-offset-slate-950' : ''}`} />
  }

  return (
    <section aria-label="Calendário de saúde" className="surface-card rounded-radius-xl border border-slate-200 p-4 dark:border-slate-800 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <CalendarDays aria-hidden="true" className="mt-0.5 h-4 w-4 text-emerald-700 dark:text-emerald-400" />
          <div><h3 className="font-bold text-slate-950 dark:text-white">Calendário de saúde</h3><p className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">Selecione um dia para abrir os indicadores daquela data.</p></div>
        </div>
        <div className="flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="healthmap-metric">Indicador do calendário</label>
          <Select id="healthmap-metric" value={metric} onChange={event => setMetric(event.target.value as HeatMetric)} className="min-h-9 px-2 text-xs">{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select>
          <div role="group" aria-label="Período do calendário" className="flex rounded-radius-md border border-slate-300 p-0.5 dark:border-slate-700">
            {(['month', 'year'] as const).map(item => <button key={item} type="button" aria-pressed={range === item} onClick={() => setRange(item)} className={`min-h-8 rounded px-2 text-xs font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${range === item ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900' : 'text-slate-600 dark:text-slate-300'}`}>{item === 'month' ? 'Mês' : 'Ano'}</button>)}
          </div>
        </div>
      </div>
      {loading ? <p role="status" className="mt-4 text-sm text-slate-500">Carregando calendário…</p> : error ? <p role="alert" className="mt-4 text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar a série deste calendário.</p> : (
        <div className="mt-4 overflow-x-auto pb-1">
          {range === 'month' ? <div className="grid w-fit grid-cols-7 gap-1.5" aria-label="Dias do período selecionado">
            {['S', 'T', 'Q', 'Q', 'S', 'S', 'D'].map((weekday, index) => <span key={`${weekday}-${index}`} aria-hidden="true" className="mb-1 flex h-5 w-5 items-center justify-center text-xs text-slate-500">{weekday}</span>)}
            {monthlyCells.map(renderCell)}
          </div> : <div className="flex w-fit gap-1" aria-label="Dias do ano selecionado">{weeks.map((week, index) => <div key={index} className="flex flex-col gap-1">{Array.from({ length: 7 }, (_, day) => renderCell(week[day] ?? null, index * 7 + day))}</div>)}</div>}
        </div>
      )}
      <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-2 text-xs text-slate-600 dark:text-slate-400" aria-label="Legenda do calendário">
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm border border-slate-300 bg-slate-100 dark:border-slate-700 dark:bg-slate-900" />Sem observação</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm border border-slate-400 bg-slate-300 dark:border-slate-600 dark:bg-slate-700" />Dado sem nota</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-emerald-700 dark:bg-emerald-500" />90–100</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-emerald-300 dark:bg-emerald-800" />75–89</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-yellow-300 dark:bg-yellow-800" />60–74</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-orange-300 dark:bg-orange-800" />40–59</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-red-400 dark:bg-red-700" />0–39</li>
      </ul>
    </section>
  )
}

type InsightsResponse = {
  insights: Insight[]
  sleep_deficit: Record<string, { window_days: number; observed_days: number; required_days: number; deficit_minutes: number | null; status: string }>
}

export function HubInsights({ selectedDate, refreshKey = 0 }: { selectedDate: string; refreshKey?: number }) {
  const [payload, setPayload] = useState<InsightsResponse | null>(null)
  const [windowDays, setWindowDays] = useState<'7' | '14' | '30'>('7')
  const [error, setError] = useState(false)
  useEffect(() => {
    let current = true
    setError(false)
    requestJson<InsightsResponse>(`/api/dashboard/insights?date_ref=${encodeURIComponent(selectedDate)}`)
      .then(result => { if (current) setPayload(result) })
      .catch(() => { if (current) { setPayload(null); setError(true) } })
    return () => { current = false }
  }, [selectedDate, refreshKey])
  const deficit = payload?.sleep_deficit?.[windowDays]
  return (
    <section aria-label="Insights de saúde" className="surface-card rounded-radius-xl border border-slate-200 p-4 dark:border-slate-800 sm:p-5">
      <div className="flex items-start gap-2.5"><Lightbulb aria-hidden="true" className="mt-0.5 h-4 w-4 text-amber-600 dark:text-amber-400" /><div className="min-w-0 flex-1"><h3 className="font-bold text-slate-950 dark:text-white">Insights e fatores recentes</h3><p className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">Regras determinísticas com evidências rastreáveis; associações não comprovam causalidade.</p></div></div>
      {error ? <p role="alert" className="mt-4 text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar os insights.</p> : <>
        <div className="mt-4 rounded-radius-lg bg-slate-50 p-3 dark:bg-slate-900/70">
          <div className="flex flex-wrap items-center justify-between gap-2"><div className="flex items-center gap-2"><Moon aria-hidden="true" className="h-4 w-4 text-indigo-600 dark:text-indigo-300" /><h4 className="text-sm font-semibold">Déficit estimado de sono</h4></div><label className="sr-only" htmlFor="sleep-deficit-window">Janela de sono</label><Select id="sleep-deficit-window" value={windowDays} onChange={event => setWindowDays(event.target.value as typeof windowDays)} className="min-h-9 px-2 text-xs">{['7', '14', '30'].map(value => <option key={value} value={value}>{value} dias</option>)}</Select></div>
          <p className="mt-2 text-sm text-slate-700 dark:text-slate-300">{deficit?.status === 'available' && deficit.deficit_minutes != null ? `${Math.floor(deficit.deficit_minutes / 60)}h ${String(deficit.deficit_minutes % 60).padStart(2, '0')}min estimados · ${deficit.observed_days}/${windowDays} noites com dados` : `Dados elegíveis insuficientes (${deficit?.observed_days ?? 0}/${deficit?.required_days ?? '—'} noites necessárias).`}</p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Estimativa em relação à meta pessoal de sono configurada. Noites ausentes não contam como déficit.</p>
        </div>
        {payload?.insights?.length ? <ul className="mt-3 space-y-2">{payload.insights.map(insight => <li key={insight.id} className="rounded-radius-lg border border-slate-200 p-3 text-sm text-slate-800 dark:border-slate-800 dark:text-slate-200"><p>{insight.message}</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{formatDate(insight.period.start)} a {formatDate(insight.period.end)} · relevância {RELEVANCE_LABELS[insight.relevance] ?? insight.relevance}</p>{insight.evidence.length > 0 && <ul className="mt-2 space-y-1 text-xs text-slate-600 dark:text-slate-400" aria-label="Evidências do insight">{insight.evidence.map((item, index) => <li key={`${item.metric ?? 'evidence'}-${index}`}>{describeEvidence(item)}</li>)}</ul>}</li>)}</ul> : <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">Nenhum padrão recente atingiu os limites definidos para gerar um insight.</p>}
      </>}
    </section>
  )
}

type WeeklyDay = { date_ref: string; readiness: number | null; sleep_minutes: number | null; sleep_eligible: boolean; workout_count: number | null }
type WeeklyResponse = {
  week_start: string
  week_end: string
  in_progress: boolean
  average_readiness: number | null
  previous_week: { average_readiness: number | null; comparable_days: number; delta: number | null; comparable: boolean }
  coverage: { days_with_readiness: number; scored_days: number; days_elapsed: number; comparable_method: boolean }
  days: WeeklyDay[]
  training: { session_count: number; record_count: number; sources: string[]; source_counts: Array<{ source: string; records: number }>; deduplication: string }
  checkin_days: number
  report_markdown: string
}

export function WeeklySummary({ selectedDate, refreshKey = 0 }: { selectedDate: string; refreshKey?: number }) {
  const [payload, setPayload] = useState<WeeklyResponse | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let current = true
    setError(false)
    requestJson<WeeklyResponse>(`/api/dashboard/weekly?week_of=${encodeURIComponent(selectedDate)}`)
      .then(result => { if (current) setPayload(result) })
      .catch(() => { if (current) { setPayload(null); setError(true) } })
    return () => { current = false }
  }, [selectedDate, refreshKey])
  const sleepValues = payload?.days
    .filter(day => day.sleep_eligible)
    .map(day => day.sleep_minutes)
    .filter((value): value is number => typeof value === 'number' && Number.isFinite(value)) ?? []
  const sleepAverage = sleepValues.length ? Math.round(sleepValues.reduce((sum, value) => sum + value, 0) / sleepValues.length) : null
  const reportHref = payload ? `data:text/markdown;charset=utf-8,${encodeURIComponent(payload.report_markdown)}` : undefined
  const weekDelta = payload?.previous_week.delta
  const previousWeekText = payload?.previous_week.comparable && payload.previous_week.average_readiness != null
    ? `Semana anterior: ${payload.previous_week.average_readiness}/100 · ${weekDelta == null ? 'comparável' : `${weekDelta > 0 ? '+' : ''}${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(weekDelta)} pontos`}`
    : `Comparação indisponível (${payload?.previous_week.comparable_days ?? 0}/7 dias compatíveis)`
  return (
    <section aria-label="Resumo semanal" className="surface-card rounded-radius-xl border border-slate-200 p-4 dark:border-slate-800 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2"><Activity aria-hidden="true" className="h-4 w-4 text-sky-700 dark:text-sky-400" /><h3 className="font-bold text-slate-950 dark:text-white">Resumo semanal</h3></div>
        {payload && <a href={reportHref} download={`longevidade-resumo-${payload.week_start}.md`} className="inline-flex min-h-9 items-center gap-2 rounded-radius-md border border-slate-300 px-3 text-xs font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-900" aria-label="Baixar relatório semanal em Markdown"><Download aria-hidden="true" className="h-4 w-4" />Baixar relatório</a>}
      </div>
      {error ? <p role="alert" className="mt-3 text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar o resumo semanal.</p> : payload ? <>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{formatDate(payload.week_start)} a {formatDate(payload.week_end)} · {payload.in_progress ? 'semana em andamento' : 'semana fechada'}</p>
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-slate-500">Prontidão média comparável</p><p className="mt-1 font-semibold tabular-nums">{payload.average_readiness == null ? 'Sem dados comparáveis' : `${payload.average_readiness}/100`}</p><p className="text-xs text-slate-500">{payload.coverage.days_with_readiness} comparáveis · {payload.coverage.scored_days} notas · {payload.coverage.days_elapsed} dias</p><p className="mt-1 text-xs text-slate-600 dark:text-slate-400">{previousWeekText}</p></div>
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-slate-500">Sono médio observado</p><p className="mt-1 font-semibold tabular-nums">{sleepAverage == null ? 'Sem registro' : `${Math.floor(sleepAverage / 60)}h ${String(sleepAverage % 60).padStart(2, '0')}min`}</p><p className="text-xs text-slate-500">{sleepValues.length} noites</p></div>
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-slate-500">Treinos registrados</p><p className="mt-1 font-semibold tabular-nums">{payload.training.record_count} registros</p><p className="text-xs text-slate-500">{payload.training.source_counts.map(item => `${item.source}: ${item.records}`).join(' · ') || 'sem registros'}</p>{payload.training.sources.length > 1 && <p className="mt-1 text-xs text-slate-500">Contagens por origem; sem deduplicação cruzada.</p>}</div>
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-slate-500">Dias com dados</p><p className="mt-1 font-semibold tabular-nums">{payload.days.filter(day => day.sleep_minutes != null || day.readiness != null || day.workout_count != null).length}</p><p className="text-xs text-slate-500">até a data selecionada</p></div>
        </div>
      </> : <p role="status" className="mt-3 text-sm text-slate-500">Carregando resumo…</p>}
    </section>
  )
}
