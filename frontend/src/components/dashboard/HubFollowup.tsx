import { useEffect, useMemo, useState } from 'react'
import { Activity, CalendarDays, Download, Lightbulb, Moon } from 'lucide-react'
import { requestJson } from '../../lib/api'
import { Button, Select } from '../ui'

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
const WEEKLY_SLEEP_STATUS: Record<string, string> = {
  no_observation: 'sem medição',
  quality_unknown: 'qualidade indisponível',
  not_verifiable: 'qualidade não verificável',
  invalid: 'medição inválida',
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

export function HealthHeatmap({ selectedDate, todayDate = selectedDate, onSelectDate, refreshKey = 0 }: { selectedDate: string; todayDate?: string; onSelectDate: (date: string) => void; refreshKey?: number }) {
  const [metric, setMetric] = useState<HeatMetric>('readiness')
  const [range, setRange] = useState<HeatRange>('month')
  const [visibleDate, setVisibleDate] = useState(selectedDate)
  const [focusDate, setFocusDate] = useState(selectedDate)
  const [data, setData] = useState<SeriesResponse | null>(null)
  const [loadedQuery, setLoadedQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const date = useMemo(() => {
    const [year, month, day] = visibleDate.split('-').map(Number)
    return new Date(Date.UTC(year, month - 1, day))
  }, [visibleDate])
  const start = range === 'month'
    ? dateKey(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), 1)))
    : dateKey(new Date(Date.UTC(date.getUTCFullYear(), 0, 1)))

  const last = range === 'month'
    ? dateKey(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)))
    : dateKey(new Date(Date.UTC(date.getUTCFullYear(), 11, 31)))
  const end = last < todayDate ? last : todayDate
  const query = new URLSearchParams({ metric, start_date: start, end_date: end }).toString()
  const periodLabel = new Intl.DateTimeFormat('pt-BR', {
    ...(range === 'month' ? { month: 'long' } : {}), year: 'numeric', timeZone: 'UTC',
  }).format(date)
  const movePeriod = (offset: number) => {
    const next = range === 'month'
      ? new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + offset, 1))
      : new Date(Date.UTC(date.getUTCFullYear() + offset, 0, 1))
    const key = dateKey(next)
    if (key <= todayDate) {
      setVisibleDate(key)
      setFocusDate(key)
    }
  }

  useEffect(() => {
    let current = true
    setLoading(true)
    setError(false)
    requestJson<SeriesResponse>(`/api/dashboard/series?${query}`)
      .then(result => { if (current) { setData(result); setLoadedQuery(query) } })
      .catch(() => { if (current) { setData(null); setError(true) } })
      .finally(() => { if (current) setLoading(false) })
    return () => { current = false }
  }, [query, refreshKey])

  const points = (loadedQuery === query ? data?.points : null) ?? []
  const byDate = new Map(points.map(point => [point.date_ref, point]))
  const dates: string[] = []
  const startDate = new Date(`${start}T00:00:00Z`)
  for (const cursor = new Date(startDate); dateKey(cursor) <= end; cursor.setUTCDate(cursor.getUTCDate() + 1)) dates.push(dateKey(cursor))
  const activeFocus = dates.includes(focusDate) ? focusDate : dates.includes(selectedDate) ? selectedDate : dates[0]

  const monthlyOffset = (new Date(`${start}T00:00:00Z`).getUTCDay() + 6) % 7
  const monthlyCells: Array<string | null> = [...Array(monthlyOffset).fill(null), ...dates]
  const weeks: Array<Array<string | null>> = []
  const weekOffset = (new Date(`${start}T00:00:00Z`).getUTCDay() + 6) % 7
  const annualPadded = [...Array(weekOffset).fill(null), ...dates]
  for (let index = 0; index < annualPadded.length; index += 7) weeks.push(annualPadded.slice(index, index + 7))

  const describe = (dateRef: string, point?: SeriesPoint) => {
    if (loadedQuery !== query && loading) return `${formatDate(dateRef)} · carregando medição`
    if (!point || (!point.has_observation && point.value == null)) return `${formatDate(dateRef)} · sem dados`
    if (point.value == null) return `${formatDate(dateRef)} · ${UNSCORED_DAY[point.status] ?? 'dado sem nota'}`
    return `${formatDate(dateRef)} · ${Math.round(point.value)}/100`
  }
  const renderCell = (day: string | null, index: number) => {
    if (!day) return <span key={`blank-${index}`} aria-hidden="true" className="h-11 w-11" />
    const point = byDate.get(day)
    const label = describe(day, point)
    return <button key={day} type="button" onClick={() => { setFocusDate(day); onSelectDate(day) }}
      onFocus={() => setFocusDate(day)} tabIndex={day === activeFocus ? 0 : -1}
      onKeyDown={event => {
        const offsets: Record<string, number> = range === 'month'
          ? { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
          : { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1 }
        const offset = offsets[event.key]
        if (offset == null) return
        event.preventDefault()
        const next = dates[dates.indexOf(day) + offset]
        if (next) event.currentTarget.closest('[data-calendar-days]')?.querySelector<HTMLButtonElement>(`[data-date="${next}"]`)?.focus()
      }}
      data-date={day} aria-label={label} aria-pressed={day === selectedDate} title={label}
      className={`h-11 w-11 shrink-0 rounded-radius-sm border transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-emerald-500 ${cellStyle(point)} ${day === selectedDate ? 'ring-2 ring-inset ring-slate-950 dark:ring-white' : ''}`}>
        <span aria-hidden="true" className="rounded-radius-sm bg-surface-panel px-1 text-xs font-semibold text-content-primary">{day.slice(-2)}</span>
      </button>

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
          <Select id="healthmap-metric" value={metric} onChange={event => setMetric(event.target.value as HeatMetric)} className="min-h-9 max-md:min-h-11 px-2 text-xs">{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select>
          <div role="group" aria-label="Período do calendário" className="flex rounded-radius-md border border-slate-300 p-0.5 dark:border-slate-700">
            {(['month', 'year'] as const).map(item => <button key={item} type="button" aria-pressed={range === item} onClick={() => setRange(item)} className={`min-h-8 max-md:min-h-11 max-md:min-w-11 rounded px-2 text-xs font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${range === item ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900' : 'text-slate-600 dark:text-slate-300'}`}>{item === 'month' ? 'Mês' : 'Ano'}</button>)}
          </div>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button variant="secondary" size="sm" className="min-h-11" onClick={() => movePeriod(-1)}>Anterior</Button>
        <span aria-live="polite" className="text-sm font-semibold text-content-primary">{periodLabel}</span>
        <Button variant="secondary" size="sm" className="min-h-11" disabled={last >= todayDate} onClick={() => movePeriod(1)}>Próximo</Button>
      </div>
      {loading && <p role="status" className="mt-2 text-sm text-content-secondary">Carregando medições do calendário…</p>}
      {error && <p role="alert" className="mt-2 text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar a série deste calendário.</p>}
      {(data || !loading) && !error && (
        <div data-calendar-days role="group" aria-label="Dias do período selecionado. Use as setas para navegar e Enter para abrir o dia." aria-busy={loading} className="mt-4 overflow-x-auto p-1">
          {range === 'month' ? <div className="grid w-fit grid-cols-7 gap-0.5">
            {['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'].map(weekday => <span key={weekday} aria-hidden="true" className="flex justify-center text-xs text-content-secondary">{weekday}</span>)}
            {monthlyCells.map(renderCell)}
          </div> : <div className="flex w-fit gap-0.5">{weeks.map((week, index) => <div key={index} className="flex w-11 flex-col gap-0.5">{Array.from({ length: 7 }, (_, day) => renderCell(week[day] ?? null, index * 7 + day))}</div>)}</div>}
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
          <div className="flex flex-wrap items-center justify-between gap-2"><div className="flex items-center gap-2"><Moon aria-hidden="true" className="h-4 w-4 text-indigo-600 dark:text-indigo-300" /><h4 className="text-sm font-semibold">Déficit estimado de sono</h4></div><label className="sr-only" htmlFor="sleep-deficit-window">Janela de sono</label><Select id="sleep-deficit-window" value={windowDays} onChange={event => setWindowDays(event.target.value as typeof windowDays)} className="min-h-9 max-md:min-h-11 px-2 text-xs">{['7', '14', '30'].map(value => <option key={value} value={value}>{value} dias</option>)}</Select></div>
          <p className="mt-2 text-sm text-slate-700 dark:text-slate-300">{deficit?.status === 'available' && deficit.deficit_minutes != null ? `${Math.floor(deficit.deficit_minutes / 60)}h ${String(deficit.deficit_minutes % 60).padStart(2, '0')}min estimados · ${deficit.observed_days}/${windowDays} noites com dados` : `Dados elegíveis insuficientes (${deficit?.observed_days ?? 0}/${deficit?.required_days ?? '—'} noites necessárias).`}</p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Estimativa em relação à meta pessoal de sono configurada. Noites ausentes não contam como déficit.</p>
        </div>
        {payload?.insights?.length ? <ul className="mt-3 space-y-2">{payload.insights.map(insight => <li key={insight.id} className="rounded-radius-lg border border-slate-200 p-3 text-sm text-slate-800 dark:border-slate-800 dark:text-slate-200"><p>{insight.message}</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{formatDate(insight.period.start)} a {formatDate(insight.period.end)} · relevância {RELEVANCE_LABELS[insight.relevance] ?? insight.relevance}</p>{insight.evidence.length > 0 && <ul className="mt-2 space-y-1 text-xs text-slate-600 dark:text-slate-400" aria-label="Evidências do insight">{insight.evidence.map((item, index) => <li key={`${item.metric ?? 'evidence'}-${index}`}>{describeEvidence(item)}</li>)}</ul>}</li>)}</ul> : <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">Nenhum padrão recente atingiu os limites definidos para gerar um insight.</p>}
      </>}
    </section>
  )
}

type WeeklyDay = {
  date_ref: string
  readiness: number | null
  readiness_comparable?: boolean
  sleep_minutes: number | null
  sleep_eligible: boolean
  sleep_status?: string
  sleep_device_changed?: boolean
  workout_count: number | null
  checkin?: boolean
  step_adherence?: boolean | null
}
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
  step_adherence?: { eligible_days: number; days_meeting_goal: number }
  report_markdown: string
}

export function WeeklySummary({ selectedDate, onSelectDate, refreshKey = 0 }: { selectedDate: string; onSelectDate?: (day: string) => void; refreshKey?: number }) {
  const [loaded, setPayload] = useState<WeeklyResponse | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let current = true
    setError(false)
    requestJson<WeeklyResponse>(`/api/dashboard/weekly?week_of=${encodeURIComponent(selectedDate)}`)
      .then(result => { if (current) setPayload(result) })
      .catch(() => { if (current) { setPayload(null); setError(true) } })
    return () => { current = false }
  }, [selectedDate, refreshKey])
  const payload = loaded && selectedDate >= loaded.week_start && selectedDate <= loaded.week_end ? loaded : null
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
        {payload && <a href={reportHref} download={`longevidade-resumo-${payload.week_start}.md`} className="inline-flex min-h-9 max-md:min-h-11 items-center gap-2 rounded-radius-md border border-slate-300 px-3 text-xs font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-900" aria-label="Baixar relatório semanal em Markdown"><Download aria-hidden="true" className="h-4 w-4" />Baixar relatório</a>}
      </div>
      {error ? <p role="alert" className="mt-3 text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar o resumo semanal.</p> : payload ? <>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{formatDate(payload.week_start)} a {formatDate(payload.week_end)} · {payload.in_progress ? 'semana em andamento' : 'semana fechada'} · {payload.coverage.days_elapsed}/7 dias decorridos</p>
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-content-secondary">Prontidão média comparável</p><p className="mt-1 font-semibold tabular-nums">{payload.average_readiness == null ? 'Sem dados comparáveis' : `${payload.average_readiness}/100`}</p><p className="text-xs text-content-secondary">{payload.coverage.days_with_readiness}/{payload.coverage.days_elapsed} dias compatíveis · {payload.coverage.scored_days} dias com nota</p><p className="mt-1 text-xs text-content-secondary">{previousWeekText}</p>{payload.previous_week.comparable && <p className="text-xs text-content-secondary">{payload.previous_week.comparable_days}/7 dias compatíveis na semana anterior</p>}</div>
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-content-secondary">Sono médio observado</p><p className="mt-1 font-semibold tabular-nums">{sleepAverage == null ? 'Sem registro elegível' : `${Math.floor(sleepAverage / 60)}h ${String(sleepAverage % 60).padStart(2, '0')}min`}</p><p className="text-xs text-content-secondary">{sleepValues.length}/{payload.coverage.days_elapsed} noites elegíveis</p></div>
          <div className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-900"><p className="text-xs text-content-secondary">Adesão registrada</p><p className="mt-1 font-semibold tabular-nums">{payload.checkin_days}/{payload.coverage.days_elapsed} dias com check-in</p><p className="text-xs text-content-secondary">{payload.step_adherence?.eligible_days ? `Meta de passos atingida em ${payload.step_adherence.days_meeting_goal}/${payload.step_adherence.eligible_days} dias com medida e meta` : 'Sem dias comparáveis para a meta de passos'}</p></div>
        </div>
        <p className="mt-3 text-xs text-content-secondary">Treinos · {payload.training.source_counts.map(item => `${item.source}: ${item.records}`).join(' · ') || 'sem registros'}{payload.training.sources.length > 1 && ' · sem deduplicação cruzada'}</p>
        <details className="mt-3 rounded-radius-md border border-border-subtle px-3">
          <summary className="cursor-pointer py-3 text-sm font-semibold focus-visible:outline focus-visible:outline-border-focus">Evidências por dia</summary>
          <ul className="divide-y divide-border-subtle">
            {payload.days.map(day => {
              const sleep = day.sleep_eligible && day.sleep_minutes != null
                ? `${Math.floor(day.sleep_minutes / 60)}h ${String(day.sleep_minutes % 60).padStart(2, '0')}min`
                : WEEKLY_SLEEP_STATUS[day.sleep_status ?? ''] ?? 'qualidade não elegível'
              return <li key={day.date_ref} className="flex flex-wrap items-center justify-between gap-2 py-2 text-xs">
                <div>
                  <p className="font-semibold">{formatDate(day.date_ref)}</p>
                  <p className="text-content-secondary">Prontidão · {day.readiness ?? 'sem nota'}{day.readiness_comparable === false && day.readiness != null ? ' (fora da comparação)' : ''}</p>
                  <p className="text-content-secondary">Sono · {sleep}{day.sleep_device_changed && ' · troca de dispositivo registrada'}</p>
                  <p className="text-content-secondary">Check-in · {day.checkin ? 'registrado' : 'sem registro'} · Meta de passos · {day.step_adherence == null ? 'indisponível' : day.step_adherence ? 'atingida' : 'abaixo da meta'}</p>
                </div>
                {onSelectDate && <Button variant="ghost" size="sm" aria-label={`Abrir indicadores de ${formatDate(day.date_ref)}`} onClick={() => onSelectDate(day.date_ref)}>Abrir dia</Button>}
              </li>
            })}
          </ul>
        </details>
      </> : <p role="status" className="mt-3 text-sm text-slate-500">Carregando resumo…</p>}
    </section>
  )
}
