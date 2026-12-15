import { useEffect, useState, type ReactNode } from 'react'
import { Activity, ChevronDown, HeartPulse, Moon, Scale, ShieldCheck, Star, TriangleAlert } from 'lucide-react'
import { dailyPath, dayIndex, daySlots } from '../../lib/chartTime'
import { requestJson } from '../../lib/api'
import { Button, IconButton, Select } from '../ui'
import { displayMeasurement, metricSource } from './dailyMeasurements'
import type { Indicator, ReadinessPayload } from './ReadinessPanel'

type Point = { date_ref: string; value: number | null }
type SeriesPoint = Point & { observed_value?: number | null; measurement_method?: string | null }
type Reference = { center?: number; low?: number; high?: number; label: string }
type Metrics = Record<string, unknown> | null
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)
const readNumber = (v: unknown) => finite(v) ? v : null

export function endpointReference(indicator?: Indicator): Reference | undefined {
  if (!indicator) return undefined
  const b = indicator.baseline
  if (b?.status === 'ok' || (b?.status == null && finite(b?.median) && indicator.score != null)) {
    const center = finite(b?.median) ? b.median : undefined
    if (finite(b?.p16) && finite(b?.p84) && b.p16 <= b.p84) {
      return { center, low: b.p16, high: b.p84, label: b.kind === 'provisional' ? 'Faixa pessoal provisória' : 'Faixa pessoal (P16–P84)' }
    }
    if (center != null) return { center, label: 'Mediana pessoal' }
  }
  const target = indicator.reference
  if (target && finite(target.value) && (target.type === 'personal_target' || target.type === 'daily_target')) {
    return { center: target.value, label: target.type === 'personal_target' ? 'Meta pessoal' : 'Meta do dia' }
  }
}

const concise = (value: unknown, unit?: string) => displayMeasurement(value, unit) ?? 'Sem registro'
function shortDate(dateRef: string, referenceDate?: string) {
  const day = dateRef.slice(8, 10)
  const month = dateRef.slice(5, 7)
  const year = dateRef.slice(0, 4)
  if (referenceDate && referenceDate.slice(0, 4) !== year) return `${day}/${month}/${year}`
  return `${day}/${month}`
}
function fullDate(dateRef: string) {
  return `${dateRef.slice(8, 10)}/${dateRef.slice(5, 7)}/${dateRef.slice(0, 4)}`
}
function latestWeightMeasurement(
  measurements: (Record<string, unknown> & { date_ref: string })[],
  cutoffDate: string,
): { date_ref: string; value: number } | null {
  const hasCutoff = Number.isFinite(dayIndex(cutoffDate))
  let latest: { date_ref: string; value: number } | null = null
  for (const row of measurements) {
    const value = readNumber(row.weight_kg)
    if (value == null || value <= 0 || typeof row.date_ref !== 'string' || !Number.isFinite(dayIndex(row.date_ref))) continue
    if (hasCutoff && row.date_ref > cutoffDate) continue
    if (!latest || row.date_ref > latest.date_ref) latest = { date_ref: row.date_ref, value }
  }
  return latest
}
function duration(value: unknown) {
  if (!finite(value) || value < 0) return 'Sem registro'
  const minutes = Math.round(value)
  return `${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, '0')}`
}

export function VisualTrend({ points, label, unit, reference, score = false, bars = false, mini = false }: {
  points: Point[]; label: string; unit?: string; reference?: Reference; score?: boolean; bars?: boolean; mini?: boolean
}) {
  const rows = points.filter(point => Number.isFinite(dayIndex(point.date_ref))).sort((a, b) => a.date_ref.localeCompare(b.date_ref))
  const values = rows.filter((point): point is Point & { value: number } => finite(point.value))
  if (!values.length) return <p className="fv-muted text-xs">Sem série no período</p>
  const bounds = reference ? [reference.center, reference.low, reference.high].filter(finite) : []
  const amounts = [...values.map(point => point.value), ...bounds]
  const observedMin = Math.min(...amounts)
  const observedMax = Math.max(...amounts)
  const pad = (observedMax - observedMin || Math.max(1, Math.abs(observedMax) * .12)) * .12
  const low = score ? 0 : bars ? Math.min(0, observedMin) : observedMin - pad
  const high = score ? 100 : observedMax === low ? low + 1 : observedMax + (bars ? 0 : pad)
  const height = mini ? 32 : 120
  const scaled = (value: number) => Math.max(0, Math.min(1, (value - low) / (high - low || 1)))
  const y = (value: number) => 4 + (height - 8) * (1 - scaled(value))
  const slots = daySlots(rows)
  const last = rows[rows.length - 1].date_ref
  const band = reference?.low != null && reference.high != null
  const bandText = reference ? `${reference.label}: ${band ? `${concise(reference.low)}–${concise(reference.high, unit)}` : concise(reference.center, unit)}` : ''
  const columnWidth = Math.min(7, slots.width * .60)
  const plot = bars ? values.map((point) => {
    const x = slots.center(point.date_ref)
    const h = Math.abs(y(point.value) - y(0))
    return <rect key={point.date_ref} x={x - columnWidth / 2} y={point.value === 0 ? y(0) - 1 : Math.min(y(0), y(point.value))}
      width={columnWidth} height={Math.max(1.25, h)} rx={Math.min(2.5, columnWidth / 2)} className="fv-bar" />
  }) : <g transform="scale(.1 1)"><path className="fv-path" d={dailyPath(rows, y, true)} /></g>
  return <figure className={mini ? 'fv-figure is-mini' : score ? 'fv-figure fv-score-scale' : 'fv-figure'}>
    <div className="fv-plot">
      {!mini && <div className="fv-axis" aria-hidden="true"><span>{concise(high)}</span><span className="max-sm:invisible">{concise((high + low) / 2)}</span><span>{concise(low)}</span></div>}
      <svg viewBox={`0 0 100 ${height}`} preserveAspectRatio="none" role="img" aria-label={`${label}; ${values.length} observações em ${Math.round(100 / slots.width)} dias.${score ? ' Escala de 0 a 100.' : ''}${bandText ? ` ${bandText}` : ''}`}>
        {band && <rect className="fv-band" x="0" width="100" y={y(reference.high!)} height={y(reference.low!) - y(reference.high!)} />}
        {!mini && [low, (low + high) / 2, high].map(value => <path key={value} className="fv-axis-rule" d={`M0,${y(value)}H100`} />)}
        {reference?.center != null && <path className="fv-reference" d={`M0,${y(reference.center)}H100`} />}
        {plot}
      </svg>
    </div>
    {!mini && <figcaption className="fv-plot-caption"><span>{rows[0].date_ref.slice(8)}/{rows[0].date_ref.slice(5,7)}</span>{bandText && <span>{bandText}</span>}<span>{last.slice(8)}/{last.slice(5,7)}</span></figcaption>}
  </figure>
}

const orbit = 'M134 23C157 22 176 38 197 45C225 54 244 65 249 91C253 113 242 128 253 153C267 184 246 208 224 218C206 227 193 217 174 235C150 257 121 253 103 240C89 230 74 232 57 226C27 217 17 194 24 174C29 158 16 141 18 117C20 90 43 79 54 61C68 38 86 40 107 40C119 40 121 26 134 23Z'

function OrganicScore({ score, tone }: { score: number | null; tone: string }) {
  const value = finite(score) ? score : null
  return <div className="fv-orb" role="img" aria-label={value == null ? 'Prontidão sem pontuação' : `Prontidão diária ${value} de 100`}>
    <svg viewBox="0 0 280 280" aria-hidden="true">
      <defs><radialGradient id="forma-viva-orbit" cx=".42" cy=".35" r=".72"><stop className="fv-orbit-high" /><stop offset=".58" className="fv-orbit-middle" /><stop offset="1" className="fv-orbit-low" /></radialGradient></defs>
      <path d={orbit} className="fv-orbit-rim" />
      <path d={orbit} fill="url(#forma-viva-orbit)" className="fv-orbit-body" />
      {[.864, .736, .614].map(scale => <path key={scale} d={orbit} transform={`translate(${140 * (1-scale)} ${140 * (1-scale)}) scale(${scale})`} className="fv-orbit-contour" />)}
      <circle cx="140" cy="140" r="66" className="fv-orbit-core" />
      <circle cx="140" cy="140" r="76" fill="none" strokeWidth="7" className="fv-orbit-track" />
      {value != null && value > 0 && <circle cx="140" cy="140" r="76" fill="none" stroke="currentColor" strokeWidth="9" pathLength="100" strokeDasharray={`${Math.min(100, value)} 100`} strokeLinecap="round" transform="rotate(-90 140 140)" className={tone} />}
    </svg>
    <div className="fv-orb-number" aria-hidden="true"><strong>{value ?? '—'}</strong>{value != null && <span>/100</span>}</div>
  </div>
}

function SleepPhases({ sleep, daily }: { sleep?: Indicator; daily: Metrics }) {
  const parts = sleep?.sleep_components
  const phases = [
    ['Profundo', readNumber(parts?.deep?.value ?? (!parts ? daily?.sleep_deep_min : null)), 'deep'],
    ['REM', readNumber(parts?.rem?.value ?? (!parts ? daily?.sleep_rem_min : null)), 'rem'],
    ['Leve', readNumber(!parts ? daily?.sleep_light_min : null), 'light'],
    ['Acordado', readNumber(parts?.continuity?.value ?? (!parts ? daily?.sleep_awake_min : null)), 'awake'],
  ] as const
  const safe = phases.filter((phase) => phase[1] != null && phase[1] >= 0)
  if (!safe.length) return <p className="fv-muted text-xs">Fases indisponíveis</p>
  const total = safe.reduce((sum, [, value]) => sum + (value ?? 0), 0)
  return <details className="fv-phases">
    <summary>
      <span>Fases <ChevronDown aria-hidden="true" /></span>
      {total > 0 && <span className="fv-phase-track" aria-hidden="true">
        {safe.map(([label, value, stage]) => value! > 0 && <i key={label} className={`is-${stage}`} style={{ flexGrow: value! }} />)}
      </span>}
    </summary>
    <dl>{phases.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value != null && value >= 0 ? concise(value, 'min') : 'Sem registro'}</dd></div>)}</dl>
    <p>{parts ? 'Episódio do modelo' : 'Registro diário'} · {(parts ? sleep?.source : metricSource(daily,'sleep_minutes')) ?? 'Origem não informada'}. Proporção das fases disponíveis.</p>
  </details>
}

type TrendKey = 'score' | 'sleep' | 'hrv' | 'heart' | 'steps'
function ActivityTrend({ date, revision, indicators }: { date: string; revision: number; indicators: Record<TrendKey, Indicator | undefined> }) {
  const [key, setKey] = useState<TrendKey>('score')
  const [retry, setRetry] = useState(0)
  const [result, setResult] = useState<{ id: string; points: SeriesPoint[]; error: boolean }>()
  const indicator = indicators[key]
  const comparable = key === 'hrv' || key === 'heart' ? indicator?.sparkline : undefined
  const hasComparable = Boolean(comparable?.length)
  const metric = key === 'score' ? 'readiness' : indicator?.metric_key ?? ({ sleep:'sleep_composite', hrv:'hrv_nightly', heart:'readiness_heart_rate', steps:'steps' })[key]
  const id = `${date}|${metric}|${revision}|${retry}`
  useEffect(() => {
    if (hasComparable) return
    const controller = new AbortController()
    const end = new Date(`${date}T12:00:00Z`)
    if (Number.isNaN(end.valueOf())) return
    end.setUTCDate(end.getUTCDate() - 6)
    const start = end.toISOString().slice(0,10)
    const params = new URLSearchParams({ metric, start_date:start, end_date:date })
    requestJson<{ points: SeriesPoint[] }>(`/api/dashboard/series?${params}`, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setResult({ id, points: Array.isArray(data.points) ? data.points : [], error: false }) })
      .catch(() => { if (!controller.signal.aborted) setResult({ id, points: [], error: true }) })
    return () => controller.abort()
  }, [date, id, metric, hasComparable])
  const ready = result?.id === id ? result : undefined
  // Nightly sparklines are filtered by source, device and method in the day contract.
  const reference = hasComparable || key === 'steps' || key === 'sleep' ? endpointReference(indicator) : undefined
  const points = hasComparable ? comparable ?? [] : (ready?.points ?? []).map(point => ({
    date_ref: point.date_ref,
    value: key === 'score' ? point.value : point.observed_value ?? null,
  }))
  return <article className="fv-card fv-trend" data-forma-viva="tendencia">
    <header><h3 className="max-sm:sr-only">Tendência</h3><Activity aria-hidden="true" className="sm:hidden" /><div className="fv-trend-picker"><Select aria-label="Métrica da tendência" value={key} onChange={event => setKey(event.target.value as TrendKey)}>
      <option value="score">Prontidão</option><option value="sleep">Sono</option><option value="hrv">VFC</option><option value="heart">FC</option><option value="steps">Passos</option>
    </Select></div></header>
    {!ready && !hasComparable ? <p role="status" className="fv-muted text-sm">Carregando tendência…</p> : !hasComparable && ready?.error ? <div role="alert"><p>Histórico indisponível.</p><Button size="sm" variant="ghost" onClick={() => setRetry(n=>n+1)}>Tentar novamente</Button></div>
      : <VisualTrend points={points} bars={key === 'score' || key === 'steps'} score={key === 'score'} reference={reference} label={key === 'score' ? 'Prontidão nos últimos 7 dias' : indicator?.label ?? 'Medições dos últimos 7 dias'} unit={indicator?.unit} />}
  </article>
}

export function FormaViva({ payload, sleep, hrv, heart, daily, measurements, revision, tone, confidence, favorite, toggleFavorite, children }: {
  payload: ReadinessPayload; sleep?: Indicator; hrv?: Indicator; heart?: Indicator; daily: Metrics;
  measurements: (Record<string, unknown> & { date_ref: string })[]; revision: number;
  tone: string; confidence: string; favorite: boolean; toggleFavorite: () => void; children: ReactNode
}) {
  const steps = payload.indicators.steps
  const signals = [
    { id:'hrv', title:'VFC', icon:HeartPulse, value:concise(hrv?.value, hrv?.unit ?? 'ms'), label: hrv?.label ?? 'VFC', points:hrv?.sparkline ?? [], reference:endpointReference(hrv) },
    { id:'heart', title:'FC', icon:Activity, value:concise(heart?.value, heart?.unit ?? 'bpm'), label: heart?.label ?? 'FC', points:heart?.sparkline ?? [], reference:endpointReference(heart) },
  ] as const
  const attention = payload.factors.find(factor => factor.impact === 'negative' && payload.indicators[factor.metric]?.value != null)
    ?? payload.factors.find(factor => factor.impact === 'negative')
  const outside = [hrv, heart].find(signal => signal?.personal_status && /abaixo|elevada|muito acima|acima do habitual/.test(signal.personal_status))
  const subject = outside ?? (attention ? payload.indicators[attention.metric] : undefined)
  const shortSignal = outside === hrv ? 'VFC' : 'FC'
  const attentionLabel = outside?.personal_status ? shortSignal + (/abaixo/.test(outside.personal_status) ? ' abaixo' : ' acima') : attention?.label
  const target = subject ? endpointReference(subject) : undefined
  const count = payload.coverage?.objective_components
  const rawDailyWeight = readNumber(daily?.weight_kg)
  const dailyWeight = rawDailyWeight != null && rawDailyWeight > 0 ? rawDailyWeight : null
  const latestWeight = dailyWeight == null ? latestWeightMeasurement(measurements, payload.date_ref) : null
  const weight = dailyWeight ?? latestWeight?.value ?? null
  const weightFallbackDate = dailyWeight == null && latestWeight && latestWeight.date_ref !== payload.date_ref
    ? latestWeight.date_ref
    : null
  const stepsValue = daily?.steps ?? steps?.value
  const stepTarget = endpointReference(steps)
  return <section className="fv-layout" aria-label="Prontidão diária">
    <div className="fv-bento">
      <article className="fv-card fv-readiness" data-forma-viva="prontidao">
        <header><h2 aria-label="Prontidão diária"><Activity aria-hidden="true" />Prontidão</h2><IconButton icon={Star} aria-label={`${favorite ? 'Remover dos' : 'Adicionar aos'} favoritos: Prontidão diária`} aria-pressed={favorite} onClick={toggleFavorite} className={favorite ? 'fv-favorite' : ''} /></header>
        <div className="fv-readiness-body">
          <OrganicScore score={payload.score} tone={tone} />
          <div><h3>{payload.score == null ? (count ? 'Sem nota' : 'Sem registro') : payload.classification || payload.label}</h3><p>Experimental</p>
            {payload.score != null && <p className="fv-confidence" title="Confiança do modelo"><ShieldCheck aria-hidden="true" className="size-3 shrink-0 sm:hidden" /><span className="max-sm:sr-only">Confiança </span>{confidence.toLocaleLowerCase('pt-BR')}</p>}
            <p className="fv-coverage" aria-label={count == null ? 'Cobertura indisponível' : `${count} de 3 elegíveis`}>{count == null ? 'Cobertura indisponível' : `${count}/3 sinais`}</p>
          </div>
        </div>
      </article>
      <article className="fv-card fv-sleep" data-forma-viva="sono"><header><h3><Moon aria-hidden="true" />Sono</h3></header>
        <strong className="fv-value">{duration(sleep ? sleep.value : daily?.sleep_minutes)}</strong>
        <SleepPhases sleep={sleep} daily={daily} />
      </article>
      <article className="fv-card fv-attention" data-forma-viva="atencao"><header><h3><TriangleAlert aria-hidden="true" />Atenção</h3></header>
        {attentionLabel ? <><strong title={outside?.personal_status ?? attention?.label}>{attentionLabel}</strong>{subject?.value != null && <p title={subject.label}>{concise(subject.value, subject.unit)}</p>}
          {target && <p className="fv-muted" title={target.label}><span className={target.low != null && target.high != null && target.label !== "Faixa pessoal provisória" ? "max-sm:sr-only" : undefined}>{target.low != null && target.high != null && target.label !== "Faixa pessoal provisória" ? "Faixa" : target.label} · </span> {target.low != null && target.high != null ? `${concise(target.low)}–${concise(target.high, subject?.unit)}` : concise(target.center, subject?.unit)}</p>}</> :
          <strong>{count === 3 ? 'Nenhum fator em destaque' : 'Cobertura insuficiente'}</strong>}
      </article>
      {signals.map(signal => <article key={signal.id} className={`fv-card fv-${signal.id}`} data-forma-viva={signal.id}>
        <header><h3><signal.icon aria-hidden="true" />{signal.title}</h3></header><strong className="fv-value">{signal.value}</strong>
        {signal.points.length > 0 && <VisualTrend mini points={signal.points} label={signal.label} reference={signal.reference} />}
      </article>)}
      <article className="fv-card fv-steps" data-forma-viva="atividade"><header><h3><Activity aria-hidden="true" />Passos</h3></header>
        <strong className="fv-value">{concise(stepsValue)}</strong>
        <VisualTrend mini bars points={measurements.map(row => ({ date_ref: row.date_ref, value: readNumber(row.steps) }))} reference={stepTarget} label="Evolução de passos" />
      </article>
      <article className="fv-card fv-body" data-forma-viva="composicao"><header><h3><Scale aria-hidden="true" />Composição</h3></header>
        <strong className="fv-value">{concise(weight, 'kg')}</strong>
        {weightFallbackDate && (
          <p
            className="fv-muted"
            title={`Sem registro em ${fullDate(payload.date_ref)} · último peso medido em ${fullDate(weightFallbackDate)}`}
          >
            Último em <time dateTime={weightFallbackDate}>{shortDate(weightFallbackDate, payload.date_ref)}</time>
          </p>
        )}
        {finite(daily?.body_fat_pct) && <span className="fv-muted text-xs">Gordura · {concise(daily.body_fat_pct, '%')}</span>}
        {measurements.some(row => finite(row.weight_kg)) && <VisualTrend mini points={measurements.map(row => ({ date_ref: row.date_ref, value: readNumber(row.weight_kg) }))} label="Evolução de peso" unit="kg" />}
      </article>
      <ActivityTrend date={payload.date_ref} revision={revision} indicators={{ score:undefined, sleep, hrv, heart, steps }} />
    </div>
    <details className="fv-evidence"><summary>Detalhes da prontidão e dos sinais</summary>{children}</details>
  </section>
}


export function LongevityHistory({ history, selectedDate }: { history: unknown[]; selectedDate: string }) {
  const observations = new Map<string, Point>()
  for (const entry of history) {
    if (!entry || typeof entry !== 'object') continue
    const row = entry as Record<string, unknown>
    const date = typeof row.calculated_at === 'string' ? row.calculated_at.slice(0, 10) : ''
    if (!Number.isFinite(dayIndex(date)) || date > selectedDate || !finite(row.pheno_age)) continue
    if (row.status && row.status !== 'complete') continue
    if (!observations.has(date)) observations.set(date, { date_ref: date, value: row.pheno_age })
  }
  const points = [...observations.values()]
  if (points.length < 2) return null
  return <details className="fv-evidence"><summary>Histórico de PhenoAge</summary>
    <VisualTrend points={points} label="PhenoAge calculada pelo modelo" unit="anos" />
    <p className="fv-muted text-xs">Estimativas por data de cálculo. A série conserva as lacunas entre observações.</p>
  </details>
}
