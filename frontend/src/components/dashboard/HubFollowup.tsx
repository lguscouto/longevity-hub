import { useEffect, useMemo, useState } from 'react'
import { Activity, CalendarDays, Check, ChevronLeft, ChevronRight, CircleDashed, ClipboardCheck, Download, Dumbbell, Footprints, Lightbulb, Moon } from 'lucide-react'
import { requestJson } from '../../lib/api'
import { Button, Select } from '../ui'

type SeriesPoint = { date_ref: string; value: number | null; status: string; observed_value: number | null; has_observation?: boolean }
type SeriesResponse = { label: string; points: SeriesPoint[] }
type InsightEvidence = { metric?: string; days?: number; values?: number[]; unit?: string; deficit_minutes?: number; observed_days?: number; eligible_dates?: string[]; expected_days?: number; previous_window_deficit_minutes?: number | null; previous_window_observed_days?: number }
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

const CALENDAR_BANDS = [
  { min: 90, tone: 'top', label: '90–100' },
  { min: 75, tone: 'good', label: '75–89' },
  { min: 60, tone: 'notice', label: '60–74' },
  { min: 40, tone: 'caution', label: '40–59' },
  { min: -Infinity, tone: 'low', label: '0–39' },
]

function calendarTone(point: SeriesPoint | undefined): string {
  if (point?.value == null) return point?.has_observation ? 'unscored' : 'missing'
  const value = point.value
  return CALENDAR_BANDS.find(band => value >= band.min)?.tone ?? 'missing'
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
    if (!day) return <span key={`blank-${index}`} aria-hidden="true" />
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
      className="fv-day" data-tone={calendarTone(point)}>
        <strong aria-hidden="true">{day.slice(-2)}</strong>
        <span aria-hidden="true">{point?.value != null ? Math.round(point.value) : point?.has_observation ? '•' : '–'}</span>
      </button>

  }

  return (
    <section aria-label="Calendário de saúde" className="fv-followup fv-calendar">
      <header className="fv-followup-heading">
        <CalendarDays aria-hidden="true" />
        <h3>Calendário de saúde</h3>
      </header>
      <div className="fv-calendar-controls">
          <label className="sr-only" htmlFor="healthmap-metric">Indicador do calendário</label>
          <Select id="healthmap-metric" value={metric} onChange={event => setMetric(event.target.value as HeatMetric)}>{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select>
          <div role="group" aria-label="Período do calendário" className="fv-calendar-period">
            {(['month', 'year'] as const).map(item => <button key={item} type="button" aria-pressed={range === item} onClick={() => setRange(item)}>{item === 'month' ? 'Mês' : 'Ano'}</button>)}
          </div>
      </div>
      <div className="fv-calendar-nav">
        <Button variant="secondary" size="sm" aria-label="Período anterior" title="Período anterior" onClick={() => movePeriod(-1)}><ChevronLeft aria-hidden="true" /></Button>
        <strong aria-live="polite">{periodLabel}</strong>
        <Button variant="secondary" size="sm" aria-label="Próximo período" title="Próximo período" disabled={last >= todayDate} onClick={() => movePeriod(1)}><ChevronRight aria-hidden="true" /></Button>
      </div>
      {loading && <p role="status" className="mt-2 text-sm text-content-secondary">Carregando medições do calendário…</p>}
      {error && <p role="alert" className="mt-2 text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar a série deste calendário.</p>}
      {(data || !loading) && !error && (
        <div data-calendar-days role="group" aria-label="Dias do período selecionado. Use as setas para navegar e Enter para abrir o dia." aria-busy={loading} className="fv-calendar-days">
          {range === 'month' ? <div className="fv-calendar-month">
            {['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'].map(weekday => <span key={weekday} aria-hidden="true">{weekday}</span>)}
            {monthlyCells.map(renderCell)}
          </div> : <div className="fv-calendar-year">{weeks.map((week, index) => <div key={index}>{Array.from({ length: 7 }, (_, day) => renderCell(week[day] ?? null, index * 7 + day))}</div>)}</div>}
        </div>
      )}
      <ul className="fv-calendar-legend" aria-label="Legenda do calendário">
        {CALENDAR_BANDS.map(band => <li key={band.tone} data-tone={band.tone}><span className="fv-band-key" aria-hidden="true" />{band.label}</li>)}
        <li data-tone="missing"><span aria-hidden="true">–</span> Sem observação</li>
        <li data-tone="unscored"><span aria-hidden="true">•</span> Dado sem nota</li>
      </ul>
    </section>
  )
}

type InsightsResponse = {
  insights: Insight[]
  sleep_deficit: Record<string, { window_days: number; observed_days: number; required_days: number; deficit_minutes: number | null; status: string }>
}

const insightNumber = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })
const formatDeficit = (minutes: number) => `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}min`

function InsightVisual({ evidence }: { evidence: InsightEvidence }) {
  const { values, unit, deficit_minutes: current, previous_window_deficit_minutes: previous,
    observed_days: nights, previous_window_observed_days: previousNights } = evidence
  if (current != null && previous != null && nights && nights === previousNights) {
    const scale = Math.max(current, previous, 1)
    return <figure className="fv-insight-visual">
      <figcaption>Déficit por janela · {nights} noites elegíveis em cada</figcaption>
      {[{ label: 'Anterior', value: previous }, { label: 'Atual', value: current }].map(({ label, value }) => (
        <div key={label} className="fv-insight-bar-row">
          <span>{label}</span>
          <span className="fv-insight-bar" aria-hidden="true"><span style={{ width: `${100 * value / scale}%` }} /></span>
          <strong>{formatDeficit(value)}</strong>
        </div>
      ))}
    </figure>
  }
  if (!values || values.length < 2 || !values.every(Number.isFinite)) return null
  const low = Math.min(...values)
  const high = Math.max(...values)
  const formatValue = (value: number) => `${insightNumber.format(value)}${unit ? ` ${unit}` : ''}`
  const points = values.map((value, index) => {
    const x = 4 + index * 232 / (values.length - 1)
    const y = low === high ? 22 : 40 - (value - low) * 36 / (high - low)
    return `${x},${y}`
  }).join(' ')
  return <figure className="fv-insight-visual">
    <figcaption>Início {formatValue(values[0])} · fim {formatValue(values[values.length - 1])}</figcaption>
    <svg viewBox="0 0 240 44" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={points} vectorEffect="non-scaling-stroke" />
    </svg>
    <p>Faixa observada {formatValue(low)} a {formatValue(high)}</p>
  </figure>
}

export function HubInsights({ selectedDate, refreshKey = 0 }: { selectedDate: string; refreshKey?: number }) {
  const [windowDays, setWindowDays] = useState<'7' | '14' | '30'>('7')
  const [result, setResult] = useState<{ key: string; payload: InsightsResponse | null } | null>(null)
  const key = `${selectedDate}:${refreshKey}`
  useEffect(() => {
    let current = true
    requestJson<InsightsResponse>(`/api/dashboard/insights?date_ref=${encodeURIComponent(selectedDate)}`)
      .then(payload => { if (current) setResult({ key, payload }) })
      .catch(() => { if (current) setResult({ key, payload: null }) })
    return () => { current = false }
  }, [selectedDate, key])
  const loaded = result?.key === key
  const payload = loaded && Array.isArray(result.payload?.insights) ? result.payload : null
  const deficit = payload?.sleep_deficit?.[windowDays]
  const minutes = deficit?.status === 'available' ? deficit.deficit_minutes : null
  return (
    <section aria-label="Insights de saúde" className="fv-followup fv-insights">
      <header className="fv-followup-heading">
        <Lightbulb aria-hidden="true" />
        <div><h3>Insights e fatores recentes</h3></div>
      </header>
      {!loaded ? <p role="status">Carregando insights…</p> : !payload ? (
        <p role="alert">Não foi possível carregar os insights.</p>
      ) : <>
        <div className="fv-insight-sleep">
          <div className="fv-insight-sleep-top">
            <h4><Moon aria-hidden="true" /> Déficit estimado de sono</h4>
            <label className="sr-only" htmlFor="sleep-deficit-window">Janela de sono</label>
            <Select id="sleep-deficit-window" value={windowDays} onChange={event => setWindowDays(event.target.value as typeof windowDays)}>
              {['7', '14', '30'].map(value => <option key={value} value={value}>{value} dias</option>)}
            </Select>
          </div>
          <div aria-live="polite" className="fv-sleep-result">
            {minutes != null && <strong className="fv-sleep-duration">{formatDeficit(minutes)}</strong>}
            {!deficit && <strong>Meta pessoal de sono indisponível</strong>}
            {deficit && <>
              <div className="fv-sleep-coverage">
                <label htmlFor="fv-sleep-coverage">{deficit.observed_days === 0 ? 'Sem noites elegíveis' : 'Noites elegíveis'}</label>
                <strong>{deficit.observed_days}/{deficit.window_days}</strong>
              </div>
              <progress id="fv-sleep-coverage" value={deficit.observed_days} max={deficit.window_days} />
              {minutes == null && <p>São necessárias {deficit.required_days} noites elegíveis.</p>}
            </>}
          </div>
          <details><summary>Como a estimativa é feita</summary>
            <p>O Hub soma quanto faltou para atingir sua meta de sono em cada noite elegível. Noites sem dados ficam fora da conta.</p>
          </details>
        </div>
        <div className="fv-insight-patterns">
          {payload.insights.length ? <>
            <h4>Padrões recentes</h4>
            <p>Associações não comprovam causalidade.</p>
            <ul className="fv-insight-list">
            {payload.insights.map(insight => <li key={insight.id}>
              <strong>{insight.message}</strong>
              <p>{formatDate(insight.period.start)} a {formatDate(insight.period.end)} · relevância {RELEVANCE_LABELS[insight.relevance] ?? insight.relevance}</p>
              {insight.evidence.map((item, index) => <InsightVisual key={`visual-${index}`} evidence={item} />)}
              {insight.evidence.length > 0 && <details><summary>Ver evidências</summary>
                <ul aria-label="Evidências do insight">{insight.evidence.map((item, index) => <li key={`${item.metric ?? 'evidence'}-${index}`}>{describeEvidence(item)}</li>)}</ul>
              </details>}
            </li>)}
          </ul></> : <p>Nenhum padrão recente foi sinalizado pelo Hub.</p>}
        </div>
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

const WEEKDAY_SHORT = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'] as const

function weekDatesFromMonday(weekStart: string): string[] {
  const [year, month, day] = weekStart.split('-').map(Number)
  if (!year || !month || !day) return []
  return Array.from({ length: 7 }, (_, idx) => {
    const d = new Date(Date.UTC(year, month - 1, day + idx))
    return dateKey(d)
  })
}

function readinessBandTone(score: number | null | undefined): string {
  if (score == null || !Number.isFinite(score)) return 'missing'
  return CALENDAR_BANDS.find(band => score >= band.min)?.tone ?? 'missing'
}

export function WeeklySummary({ selectedDate, onSelectDate, refreshKey = 0, formaViva = false }: { selectedDate: string; onSelectDate?: (day: string) => void; refreshKey?: number; formaViva?: boolean }) {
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
  const observedSleepDays = payload?.days
    .filter(day => typeof day.sleep_minutes === 'number' && Number.isFinite(day.sleep_minutes) && day.sleep_minutes > 0) ?? []
  const sleepAverage = sleepValues.length ? Math.round(sleepValues.reduce((sum, value) => sum + value, 0) / sleepValues.length) : null
  const reportHref = payload ? `data:text/markdown;charset=utf-8,${encodeURIComponent(payload.report_markdown)}` : undefined
  const weekDelta = payload?.previous_week.delta
  const previousWeekText = payload?.previous_week.comparable && payload.previous_week.average_readiness != null
    ? `Semana anterior: ${payload.previous_week.average_readiness}/100 · ${weekDelta == null ? 'comparável' : `${weekDelta > 0 ? '+' : ''}${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(weekDelta)} pontos`}`
    : `Comparação indisponível (${payload?.previous_week.comparable_days ?? 0}/7 dias compatíveis)`

  if (formaViva) {
    const allWeekDates = payload ? weekDatesFromMonday(payload.week_start) : []
    const daysByDate = new Map((payload?.days ?? []).map(day => [day.date_ref, day]))
    const elapsedCount = payload?.coverage.days_elapsed ?? 0
    const checkinPct = elapsedCount > 0 && payload ? Math.round((payload.checkin_days / elapsedCount) * 100) : 0
    const stepEligible = payload?.step_adherence?.eligible_days ?? 0
    const stepMet = payload?.step_adherence?.days_meeting_goal ?? 0
    const stepPct = stepEligible > 0 ? Math.round((stepMet / stepEligible) * 100) : 0
    const maxSleepBar = Math.max(480, ...observedSleepDays.map(d => d.sleep_minutes ?? 0))

    return (
      <section aria-label="Resumo semanal" className="fv-followup fv-weekly">
        <header className="fv-weekly-head">
          <div className="fv-followup-heading">
            <Activity aria-hidden="true" />
            <div>
              <h3>Resumo semanal</h3>
              {payload && (
                <p>
                  {formatDate(payload.week_start)} a {formatDate(payload.week_end)} · {payload.in_progress ? 'semana em andamento' : 'semana fechada'} · {elapsedCount}/7 dias decorridos
                </p>
              )}
            </div>
          </div>
          {payload && (
            <a
              href={reportHref}
              download={`longevidade-resumo-${payload.week_start}.md`}
              className="fv-weekly-download"
              aria-label="Baixar relatório semanal em Markdown"
            >
              <Download aria-hidden="true" className="h-4 w-4" />
              Baixar relatório
            </a>
          )}
        </header>

        {error ? (
          <p role="alert" className="text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar o resumo semanal.</p>
        ) : payload ? (
          <>
            <div className="fv-weekly-grid">
              {/* Bloco 1: Prontidão da semana + gráfico 7 dias + comparativo */}
              <div className="fv-weekly-block">
                <div className="fv-weekly-kpi-head">
                  <div>
                    <span className="fv-weekly-kicker">Prontidão média comparável</span>
                    <div className="fv-weekly-hero-line">
                      <strong>{payload.average_readiness == null ? 'Sem dados comparáveis' : `${payload.average_readiness}/100`}</strong>
                      {payload.previous_week.comparable && weekDelta != null && (
                        <span className={`fv-weekly-delta ${weekDelta > 0 ? 'is-up' : weekDelta < 0 ? 'is-down' : ''}`}>
                          {weekDelta > 0 ? '+' : ''}{new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(weekDelta)} pts
                        </span>
                      )}
                    </div>
                  </div>
                  <span className="fv-weekly-meta-pill">
                    {payload.coverage.days_with_readiness}/{elapsedCount} dias compatíveis
                  </span>
                </div>

                <div className="fv-weekly-columns" aria-label="Prontidão por dia">
                  {allWeekDates.map((dateRef, idx) => {
                    const day = daysByDate.get(dateRef)
                    const weekday = WEEKDAY_SHORT[idx]
                    const dayNum = dateRef.slice(8)
                    if (!day) {
                      return (
                        <div key={dateRef} className="fv-week-col is-future" aria-hidden="true">
                          <span className="fv-week-col-day">{weekday}</span>
                          <div className="fv-week-col-track is-future" />
                          <span className="fv-week-col-val">·</span>
                          <span className="fv-week-col-num">{dayNum}</span>
                        </div>
                      )
                    }
                    const score = day.readiness
                    const hasScore = score != null && Number.isFinite(score)
                    const tone = readinessBandTone(score)
                    const pct = hasScore ? Math.max(8, Math.min(100, score)) : 0
                    const label = `${formatDate(day.date_ref)}: ${hasScore ? `${score} de 100` : 'sem nota'}${day.readiness_comparable === false && hasScore ? ', fora da comparação' : ''}`

                    if (!onSelectDate) {
                      return (
                        <div key={dateRef} className="fv-week-col" data-tone={tone}>
                          <span className="fv-week-col-day">{weekday}</span>
                          <div className="fv-week-col-track">
                            {hasScore && <i style={{ height: `${pct}%` }} />}
                          </div>
                          <span className="fv-week-col-val">{hasScore ? score : '—'}</span>
                          <span className="fv-week-col-num">{dayNum}</span>
                        </div>
                      )
                    }

                    return (
                      <Button
                        key={dateRef}
                        size="sm"
                        variant="ghost"
                        className="fv-week-col"
                        data-tone={tone}
                        aria-current={day.date_ref === selectedDate ? 'date' : undefined}
                        aria-label={label}
                        onClick={() => onSelectDate(day.date_ref)}
                      >
                        <span className="fv-week-col-day">{weekday}</span>
                        <span className="fv-week-col-track" aria-hidden="true">
                          {hasScore && <i style={{ height: `${pct}%` }} />}
                        </span>
                        <span className="fv-week-col-val">{hasScore ? score : '—'}</span>
                        <span className="fv-week-col-num">{dayNum}</span>
                      </Button>
                    )
                  })}
                </div>

                {payload.previous_week.comparable && payload.previous_week.average_readiness != null && payload.average_readiness != null ? (
                  <div className="fv-weekly-compare" aria-label="Comparação com a semana anterior">
                    <div className="fv-weekly-compare-row">
                      <span>Anterior</span>
                      <span className="fv-weekly-compare-track" aria-hidden="true">
                        <i className="is-prev" style={{ width: `${Math.min(100, payload.previous_week.average_readiness)}%` }} />
                      </span>
                      <strong>{payload.previous_week.average_readiness}/100</strong>
                    </div>
                    <div className="fv-weekly-compare-row">
                      <span>Atual</span>
                      <span className="fv-weekly-compare-track" aria-hidden="true">
                        <i className="is-curr" style={{ width: `${Math.min(100, payload.average_readiness)}%` }} />
                      </span>
                      <strong>{payload.average_readiness}/100</strong>
                    </div>
                  </div>
                ) : (
                  <p className="fv-weekly-note">{previousWeekText}</p>
                )}
              </div>

              {/* Bloco 2: Sono da semana */}
              <div className="fv-weekly-block is-sleep">
                <div className="fv-weekly-kpi-head">
                  <div>
                    <span className="fv-weekly-kicker"><Moon aria-hidden="true" /> Sono médio observado</span>
                    <div className="fv-weekly-hero-line">
                      <strong>
                        {sleepAverage == null
                          ? 'Sem registro elegível'
                          : `${Math.floor(sleepAverage / 60)}h ${String(sleepAverage % 60).padStart(2, '0')}min`}
                      </strong>
                    </div>
                  </div>
                  <span className="fv-weekly-meta-pill">{sleepValues.length}/{elapsedCount} noites elegíveis</span>
                </div>

                <div className="fv-weekly-sleep-bars" aria-label="Duração de sono registrada na semana">
                  {allWeekDates.map((dateRef, idx) => {
                    const day = daysByDate.get(dateRef)
                    const mins = day?.sleep_minutes
                    const hasVal = typeof mins === 'number' && Number.isFinite(mins) && mins > 0
                    const pct = hasVal ? Math.max(10, Math.min(100, (mins / maxSleepBar) * 100)) : 0
                    return (
                      <div key={dateRef} className={`fv-sleep-mini-col${!day ? ' is-future' : ''}`}>
                        <span className="fv-sleep-mini-track" aria-hidden="true">
                          {hasVal && (
                            <i
                              className={day?.sleep_eligible ? 'is-eligible' : 'is-unverified'}
                              style={{ height: `${pct}%` }}
                              title={`${WEEKDAY_SHORT[idx]}: ${Math.floor(mins / 60)}h${String(Math.round(mins % 60)).padStart(2, '0')}${day?.sleep_eligible ? '' : ' (não elegível)'}`}
                            />
                          )}
                        </span>
                        <span className="fv-sleep-mini-val">
                          {hasVal ? `${Math.floor(mins / 60)}h${String(Math.round(mins % 60)).padStart(2, '0')}` : day ? '—' : '·'}
                        </span>
                        <span className="fv-sleep-mini-day">{WEEKDAY_SHORT[idx]}</span>
                      </div>
                    )
                  })}
                </div>

                {sleepAverage == null && observedSleepDays.length > 0 ? (
                  <p className="fv-weekly-note">
                    {observedSleepDays.length} {observedSleepDays.length === 1 ? 'noite observada' : 'noites observadas'} fora da média estrita (qualidade não verificável no resumo diário).
                  </p>
                ) : (
                  <p className="fv-weekly-note">
                    {sleepValues.length > 0
                      ? `Média calculada sobre ${sleepValues.length} ${sleepValues.length === 1 ? 'noite elegível' : 'noites elegíveis'} na semana.`
                      : 'Nenhuma noite com registro elegível nesta semana.'}
                  </p>
                )}
              </div>
            </div>

            {/* Bloco 3: Adesão semanal em cápsulas (Seg–Dom) + Passos e Treinos */}
            <div className="fv-adherence-panel" aria-label="Adesão semanal">
              <div className="fv-adherence-head">
                <h4><ClipboardCheck aria-hidden="true" />Adesão semanal</h4>
                <strong className="fv-adherence-count">{payload.checkin_days}/{elapsedCount} dias</strong>
              </div>

              <div className="fv-adherence-grid" role="list" aria-label="Check-ins por dia da semana">
                {allWeekDates.map((dateRef, idx) => {
                  const day = daysByDate.get(dateRef)
                  const weekday = WEEKDAY_SHORT[idx]
                  const status = !day ? 'future' : day.checkin ? 'done' : 'missed'
                  const ariaStatus = status === 'done'
                    ? `${weekday}: check-in registrado`
                    : status === 'missed'
                      ? `${weekday}: sem check-in`
                      : `${weekday}: dia futuro`
                  return (
                    <div key={dateRef} role="listitem" className="fv-adherence-col" aria-label={ariaStatus}>
                      <span className="fv-adherence-day">{weekday}</span>
                      <span className={`fv-adherence-slot is-${status}`} aria-hidden="true">
                        {status === 'done' ? <Check /> : status === 'missed' ? '–' : <CircleDashed />}
                      </span>
                    </div>
                  )
                })}
              </div>

              <p className="fv-adherence-caption">
                {elapsedCount > 0
                  ? `${checkinPct}% dos dias decorridos com check-in.`
                  : 'Nenhum dia decorrido nesta semana.'}
              </p>

              <div className="fv-weekly-companions">
                <div className="fv-weekly-companion">
                  <div className="fv-weekly-companion-top">
                    <span><Footprints aria-hidden="true" />Meta de passos</span>
                    <strong>
                      {stepEligible > 0 ? `${stepMet}/${stepEligible} dias` : 'Sem comparação'}
                    </strong>
                  </div>
                  {stepEligible > 0 ? (
                    <div className="fv-companion-bar" aria-hidden="true">
                      <span style={{ width: `${stepPct}%` }} />
                    </div>
                  ) : (
                    <p className="fv-weekly-note">Sem dias comparáveis para a meta de passos</p>
                  )}
                </div>

                <div className="fv-weekly-companion">
                  <div className="fv-weekly-companion-top">
                    <span><Dumbbell aria-hidden="true" />Treinos registrados</span>
                    <strong>{payload.training.record_count}</strong>
                  </div>
                  <p className="fv-weekly-note">
                    {payload.training.source_counts.map(item => `${item.source}: ${item.records}`).join(' · ') || 'Sem registros'}
                    {payload.training.sources.length > 1 && (payload.training.deduplication === 'source_by_modality' ? ' · Força pelo Hevy e cardio pelo Zepp' : ' · sem deduplicação cruzada')}
                  </p>
                </div>
              </div>
            </div>

            <details className="fv-inline-disclosure">
              <summary>Evidências por dia</summary>
              <ul className="divide-y divide-border-default">
                {payload.days.map(day => {
                  const sleep = day.sleep_eligible && day.sleep_minutes != null
                    ? `${Math.floor(day.sleep_minutes / 60)}h ${String(Math.round(day.sleep_minutes % 60)).padStart(2, '0')}min`
                    : WEEKLY_SLEEP_STATUS[day.sleep_status ?? ''] ?? 'qualidade não elegível'
                  return (
                    <li key={day.date_ref} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                      <div>
                        <p className="font-semibold text-content-primary">{formatDate(day.date_ref)}</p>
                        <p className="text-content-secondary">Prontidão · {day.readiness ?? 'sem nota'}{day.readiness_comparable === false && day.readiness != null ? ' (fora da comparação)' : ''}</p>
                        <p className="text-content-secondary">Sono · {sleep}{day.sleep_device_changed && ' · troca de dispositivo registrada'}</p>
                        <p className="text-content-secondary">Check-in · {day.checkin ? 'registrado' : 'sem registro'} · Meta de passos · {day.step_adherence == null ? 'indisponível' : day.step_adherence ? 'atingida' : 'abaixo da meta'}</p>
                      </div>
                      {onSelectDate && <Button variant="ghost" size="sm" aria-label={`Abrir indicadores de ${formatDate(day.date_ref)}`} onClick={() => onSelectDate(day.date_ref)}>Abrir dia</Button>}
                    </li>
                  )
                })}
              </ul>
            </details>
          </>
        ) : (
          <p role="status" className="text-sm text-content-secondary">Carregando resumo…</p>
        )}
      </section>
    )
  }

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
        <p className="mt-3 text-xs text-content-secondary">Treinos · {payload.training.source_counts.map(item => `${item.source}: ${item.records}`).join(' · ') || 'sem registros'}{payload.training.sources.length > 1 && (payload.training.deduplication === 'source_by_modality' ? ' · Força pelo Hevy e cardio pelo Zepp' : ' · sem deduplicação cruzada')}</p>
        <details className="mt-3 rounded-radius-md border border-border-subtle px-3">
          <summary className="cursor-pointer py-3 text-sm font-semibold focus-visible:outline focus-visible:outline-border-focus">Evidências por dia</summary>
          <ul className="divide-y divide-border-subtle">
            {payload.days.map(day => {
              const sleep = day.sleep_eligible && day.sleep_minutes != null
                ? `${Math.floor(day.sleep_minutes / 60)}h ${String(Math.round(day.sleep_minutes % 60)).padStart(2, '0')}min`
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
