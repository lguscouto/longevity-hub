import { useEffect, useState, type ReactNode } from 'react'
import { Activity, ChevronDown, HeartPulse, Moon, Scale, ShieldCheck, Star, TriangleAlert } from 'lucide-react'
import { dailyPath, dayIndex, daySlots } from '../../lib/chartTime'
import { requestJson } from '../../lib/api'
import { Button, IconButton, Select } from '../ui'
import {
  displayMeasurement,
  formatDurationCompact,
  formatFullDatePtBr,
  formatShortDatePtBr,
  formatStageDuration,
  latestValidMeasurement,
  metricSource,
} from './dailyMeasurements'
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
const duration = (value: unknown) => formatDurationCompact(value) ?? 'Sem registro'

function formatIndicatorDisplay(indicator?: Indicator): string | null {
  if (!indicator || !finite(indicator.value)) return null
  if (indicator.metric_key === 'sleep_composite' || indicator.metric_key === 'sleep_minutes') {
    return duration(indicator.value)
  }
  return concise(indicator.value, indicator.unit)
}

function formatReferenceValue(target: Reference, indicator?: Indicator): string {
  const isSleep = indicator?.metric_key === 'sleep_composite' || indicator?.metric_key === 'sleep_minutes'
  if (target.low != null && target.high != null) {
    return isSleep
      ? `${duration(target.low)}–${duration(target.high)}`
      : `${concise(target.low)}–${concise(target.high, indicator?.unit)}`
  }
  if (target.center != null) {
    return isSleep ? duration(target.center) : concise(target.center, indicator?.unit)
  }
  return ''
}

function confidenceLimitationReason(payload: ReadinessPayload, indicators: Array<Indicator | undefined>): string | null {
  if (payload.score == null || payload.confidence !== 'low') return null
  const reasons: string[] = []
  const hasUnknownSignalQuality = indicators.some(
    indicator => indicator?.metric_provenance?.signal_quality === 'unknown',
  )
  const hasProvisionalBaseline = indicators.some(
    indicator =>
      indicator?.baseline?.kind === 'provisional' ||
      Object.values(indicator?.sleep_components ?? {}).some(part => part.baseline?.kind === 'provisional'),
  )
  if (hasUnknownSignalQuality) reasons.push('qualidade PPG não informada pelo sensor')
  if (hasProvisionalBaseline) reasons.push('referência pessoal provisória (14d)')
  if (!reasons.length) return null
  const combined = reasons.join(' · ')
  return combined.charAt(0).toUpperCase() + combined.slice(1)
}

function resolveAttentionState(
  payload: ReadinessPayload,
  sleep?: Indicator,
  hrv?: Indicator,
  heart?: Indicator,
) {
  const negativeFactors = payload.factors.filter(factor => factor.impact === 'negative')
  const primaryFactor =
    negativeFactors.find(factor => payload.indicators[factor.metric]?.value != null) ??
    negativeFactors[0]

  if (primaryFactor) {
    const subject = payload.indicators[primaryFactor.metric]
    let label = primaryFactor.label
    if (primaryFactor.metric === 'sleep_composite' || primaryFactor.metric === 'sleep_minutes') {
      const targetVal = sleep?.reference?.value
      label = finite(sleep?.value) && finite(targetVal) && sleep.value < targetVal
        ? 'Sono abaixo da meta'
        : 'Sono em atenção'
    } else if (primaryFactor.metric === 'hrv_nightly' || primaryFactor.metric === 'hrv_ms') {
      label = hrv?.personal_status ? `VFC ${hrv.personal_status}` : 'VFC em atenção'
    } else if (primaryFactor.metric === 'readiness_heart_rate' || primaryFactor.metric === 'rhr_bpm') {
      label = heart?.personal_status ? `FC no sono ${heart.personal_status}` : 'FC em atenção'
    }
    const secondaryFactors = negativeFactors.filter(factor => factor !== primaryFactor)
    return {
      label,
      subject,
      valueText: formatIndicatorDisplay(subject),
      target: subject ? endpointReference(subject) : undefined,
      secondaryCount: secondaryFactors.length,
      secondaryTitle: secondaryFactors.map(factor => factor.label).join(' · '),
    }
  }

  // Fallback direcional: VFC só é adversa abaixo do habitual; FC apenas acima/elevada.
  const adverseHrv = hrv?.personal_status && /abaixo/.test(hrv.personal_status) ? hrv : undefined
  const adverseHeart = heart?.personal_status && /elevada|muito acima|acima do habitual/.test(heart.personal_status) ? heart : undefined
  const fallbackSubject = adverseHrv ?? adverseHeart
  if (fallbackSubject) {
    return {
      label: fallbackSubject === hrv ? 'VFC abaixo' : 'FC acima',
      subject: fallbackSubject,
      valueText: formatIndicatorDisplay(fallbackSubject),
      target: endpointReference(fallbackSubject),
      secondaryCount: 0,
      secondaryTitle: '',
    }
  }
  return null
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
    {!mini && <figcaption className="fv-plot-caption"><span>{rows[0].date_ref.slice(8)}/{rows[0].date_ref.slice(5, 7)}</span>{bandText && <span>{bandText}</span>}<span>{last.slice(8)}/{last.slice(5, 7)}</span></figcaption>}
  </figure>
}

function BodyCompositionPlot({
  measurements,
  cutoffDate,
}: {
  measurements: (Record<string, unknown> & { date_ref: string })[]
  cutoffDate: string
}) {
  const rows = measurements
    .filter(row => Number.isFinite(dayIndex(row.date_ref)) && row.date_ref <= cutoffDate)
    .map(row => ({
      date_ref: row.date_ref,
      value: finite(row.weight_kg) && row.weight_kg > 0 ? row.weight_kg : null,
    }))
    .sort((a, b) => a.date_ref.localeCompare(b.date_ref))

  const observed = rows.filter((point): point is { date_ref: string; value: number } => point.value != null)
  if (!observed.length) return null

  const startDay = dayIndex(rows[0].date_ref)
  const endDay = Math.max(dayIndex(cutoffDate), dayIndex(rows[rows.length - 1].date_ref))
  const spanDays = Math.max(1, endDay - startDay)
  const values = observed.map(item => item.value)
  const minVal = Math.min(...values)
  const maxVal = Math.max(...values)
  const spread = maxVal - minVal || 1
  const padLeft = 10
  const padRight = 10
  const width = 220
  const height = 44
  const plotW = width - padLeft - padRight
  const xOf = (dateRef: string) =>
    spanDays === 0 ? width / 2 : padLeft + ((dayIndex(dateRef) - startDay) / spanDays) * plotW
  const yOf = (val: number) =>
    minVal === maxVal ? height / 2 : 9 + (1 - (val - minVal) / spread) * (height - 18)

  // Conecta exclusivamente dias consecutivos; lacunas reais permanecem abertas.
  const segments: Array<{ x1: number; y1: number; x2: number; y2: number; key: string }> = []
  for (let i = 1; i < observed.length; i += 1) {
    const prev = observed[i - 1]
    const curr = observed[i]
    if (dayIndex(curr.date_ref) === dayIndex(prev.date_ref) + 1) {
      segments.push({
        key: `${prev.date_ref}-${curr.date_ref}`,
        x1: xOf(prev.date_ref),
        y1: yOf(prev.value),
        x2: xOf(curr.date_ref),
        y2: yOf(curr.value),
      })
    }
  }

  const latestPoint = observed[observed.length - 1]
  const hasRange = minVal !== maxVal
  const rangeText = hasRange ? `${concise(minVal)}–${concise(maxVal, 'kg')}` : null
  const ariaRange = rangeText ?? concise(minVal, 'kg')

  return (
    <figure className="fv-body-chart">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label={`Evolução de peso: ${observed.length} ${observed.length === 1 ? 'registro' : 'registros'} no período, faixa de ${ariaRange}. Lacunas entre dias sem pesagem são preservadas.`}
      >
        <line x1={padLeft} y1={9} x2={width - padRight} y2={9} className="fv-body-guide" />
        <line x1={padLeft} y1={height - 9} x2={width - padRight} y2={height - 9} className="fv-body-guide" />
        {segments.map(seg => (
          <line key={seg.key} x1={seg.x1} y1={seg.y1} x2={seg.x2} y2={seg.y2} className="fv-body-segment" />
        ))}
        {observed.map(point => {
          const cx = xOf(point.date_ref)
          const cy = yOf(point.value)
          const isLatest = point.date_ref === latestPoint.date_ref
          return (
            <g key={point.date_ref}>
              <line x1={cx} y1={cy} x2={cx} y2={height - 5} className="fv-body-stem" />
              {isLatest && <circle cx={cx} cy={cy} r={6} className="fv-body-dot-halo" />}
              <circle cx={cx} cy={cy} r={isLatest ? 3.5 : 2.8} className={isLatest ? 'fv-body-dot is-latest' : 'fv-body-dot'}>
                <title>{`${formatFullDatePtBr(point.date_ref)}: ${concise(point.value, 'kg')}`}</title>
              </circle>
            </g>
          )
        })}
      </svg>
      <figcaption className="fv-body-caption">
        <span>{rangeText ?? 'Registro único no período'}</span>
        <span>{observed.length} {observed.length === 1 ? 'pesagem' : 'pesagens'}</span>
      </figcaption>
    </figure>
  )
}

const orbit = 'M134 23C157 22 176 38 197 45C225 54 244 65 249 91C253 113 242 128 253 153C267 184 246 208 224 218C206 227 193 217 174 235C150 257 121 253 103 240C89 230 74 232 57 226C27 217 17 194 24 174C29 158 16 141 18 117C20 90 43 79 54 61C68 38 86 40 107 40C119 40 121 26 134 23Z'

function OrganicScore({ score, tone }: { score: number | null; tone: string }) {
  const value = finite(score) ? score : null
  return <div className="fv-orb" role="img" aria-label={value == null ? 'Prontidão sem pontuação' : `Prontidão diária ${value} de 100`}>
    <svg viewBox="0 0 280 280" aria-hidden="true">
      <defs><radialGradient id="forma-viva-orbit" cx=".42" cy=".35" r=".72"><stop className="fv-orbit-high" /><stop offset=".58" className="fv-orbit-middle" /><stop offset="1" className="fv-orbit-low" /></radialGradient></defs>
      <path d={orbit} className="fv-orbit-rim" />
      <path d={orbit} fill="url(#forma-viva-orbit)" className="fv-orbit-body" />
      {[.864, .736, .614].map(scale => <path key={scale} d={orbit} transform={`translate(${140 * (1 - scale)} ${140 * (1 - scale)}) scale(${scale})`} className="fv-orbit-contour" />)}
      <circle cx="140" cy="140" r="66" className="fv-orbit-core" />
      <circle cx="140" cy="140" r="76" fill="none" strokeWidth="7" className="fv-orbit-track" />
      {value != null && value > 0 && <circle cx="140" cy="140" r="76" fill="none" stroke="currentColor" strokeWidth="9" pathLength="100" strokeDasharray={`${Math.min(100, value)} 100`} strokeLinecap="round" transform="rotate(-90 140 140)" className={tone} />}
    </svg>
    <div className="fv-orb-number" aria-hidden="true"><strong>{value ?? '—'}</strong>{value != null && <span>/100</span>}</div>
  </div>
}

function SleepPhases({ sleep, daily }: { sleep?: Indicator; daily: Metrics }) {
  const parts = sleep?.sleep_components
  const sameDurationAsDaily = finite(daily?.sleep_minutes) && finite(sleep?.value)
    && Math.abs(daily.sleep_minutes - sleep.value) <= 1
  const lightMinutes = readNumber(
    sleep?.sleep_context?.light_minutes ?? (!parts || sameDurationAsDaily ? daily?.sleep_light_min : null),
  )
  const phases = [
    { label: 'Profundo', value: readNumber(parts?.deep?.value ?? (!parts ? daily?.sleep_deep_min : null)), stage: 'deep', asleep: true },
    { label: 'REM', value: readNumber(parts?.rem?.value ?? (!parts ? daily?.sleep_rem_min : null)), stage: 'rem', asleep: true },
    { label: 'Leve', value: lightMinutes, stage: 'light', asleep: true },
    { label: 'Acordado', value: readNumber(parts?.continuity?.value ?? (!parts ? daily?.sleep_awake_min : null)), stage: 'awake', asleep: false },
  ] as const

  const recorded = phases.filter(phase => phase.value != null && phase.value >= 0)
  if (!recorded.length) return <p className="fv-muted text-xs">Fases indisponíveis</p>

  const totalBar = recorded.reduce((sum, item) => sum + (item.value ?? 0), 0)
  const asleepBase = readNumber(sleep?.value) ?? readNumber(daily?.sleep_minutes) ?? recorded.filter(p => p.asleep).reduce((s, p) => s + (p.value ?? 0), 0)
  const efficiency = readNumber(sleep?.sleep_context?.efficiency_pct)

  return (
    <div className="fv-sleep-visual">
      {totalBar > 0 && (
        <div
          className="fv-phase-track-rich"
          role="img"
          aria-label={`Distribuição de fases registradas: ${recorded.map(p => `${p.label} ${formatStageDuration(p.value)}`).join(', ')}`}
        >
          {recorded.map(phase => phase.value! > 0 && (
            <span
              key={phase.stage}
              className={`fv-phase-seg is-${phase.stage}`}
              style={{ flexGrow: phase.value! }}
              title={`${phase.label}: ${formatStageDuration(phase.value)}`}
            />
          ))}
        </div>
      )}

      <ul className="fv-sleep-stage-grid" aria-label="Resumo das fases registradas">
        {recorded.map(phase => {
          const share = phase.asleep && asleepBase > 0 ? Math.round((phase.value! / asleepBase) * 100) : null
          return (
            <li key={phase.stage} className="fv-sleep-stage-item">
              <span className={`fv-stage-dot is-${phase.stage}`} aria-hidden="true" />
              <span className="fv-stage-name">{phase.label}</span>
              <strong className="fv-stage-val">
                {formatStageDuration(phase.value)}
                {share != null && <span className="fv-stage-pct"> · {share}%</span>}
              </strong>
            </li>
          )
        })}
      </ul>

      <details className="fv-phases">
        <summary>
          <span>Fases e origem <ChevronDown aria-hidden="true" /></span>
          {efficiency != null && <span className="fv-muted text-xs">Eficiência {concise(efficiency, '%')}</span>}
        </summary>
        <dl>
          {phases.map(phase => (
            <div key={phase.label}>
              <dt>{phase.label}</dt>
              <dd>{phase.value != null && phase.value >= 0 ? concise(phase.value, 'min') : 'Sem registro'}</dd>
            </div>
          ))}
        </dl>
        <p>
          {parts ? 'Episódio do modelo' : 'Registro diário'} · {(parts ? sleep?.source : metricSource(daily, 'sleep_minutes')) ?? 'Origem não informada'}. Tempo acordado exibido à parte das fases dormidas.
        </p>
      </details>
    </div>
  )
}

type TrendKey = 'score' | 'sleep' | 'hrv' | 'heart' | 'steps'
function ActivityTrend({ date, revision, indicators }: { date: string; revision: number; indicators: Record<TrendKey, Indicator | undefined> }) {
  const [key, setKey] = useState<TrendKey>('score')
  const [retry, setRetry] = useState(0)
  const [result, setResult] = useState<{ id: string; points: SeriesPoint[]; error: boolean }>()
  const indicator = indicators[key]
  const comparable = key === 'hrv' || key === 'heart' ? indicator?.sparkline : undefined
  const hasComparable = Boolean(comparable?.length)
  const metric = key === 'score' ? 'readiness' : indicator?.metric_key ?? ({ sleep: 'sleep_composite', hrv: 'hrv_nightly', heart: 'readiness_heart_rate', steps: 'steps' })[key]
  const id = `${date}|${metric}|${revision}|${retry}`
  useEffect(() => {
    if (hasComparable) return
    const controller = new AbortController()
    const end = new Date(`${date}T12:00:00Z`)
    if (Number.isNaN(end.valueOf())) return
    end.setUTCDate(end.getUTCDate() - 6)
    const start = end.toISOString().slice(0, 10)
    const params = new URLSearchParams({ metric, start_date: start, end_date: date })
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
    {!ready && !hasComparable ? <p role="status" className="fv-muted text-sm">Carregando tendência…</p> : !hasComparable && ready?.error ? <div role="alert"><p>Histórico indisponível.</p><Button size="sm" variant="ghost" onClick={() => setRetry(n => n + 1)}>Tentar novamente</Button></div>
      : <VisualTrend points={points} bars={key === 'score' || key === 'steps'} score={key === 'score'} reference={reference} label={key === 'score' ? 'Prontidão nos últimos 7 dias' : indicator?.label ?? 'Medições dos últimos 7 dias'} unit={indicator?.unit} />}
  </article>
}

export function FormaViva({ payload, sleep, hrv, heart, daily, measurements, revision, tone, confidence, favorite, toggleFavorite, children }: {
  payload: ReadinessPayload; sleep?: Indicator; hrv?: Indicator; heart?: Indicator; daily: Metrics;
  measurements: (Record<string, unknown> & { date_ref: string })[]; revision: number;
  tone: string; confidence: string; favorite: boolean; toggleFavorite: () => void; children: ReactNode
}) {
  const steps = payload.indicators.steps
  const hrvMethodNote = hrv?.method === 'zepp_rmssd_window_median@1'
    ? 'Mediana no sono'
    : hrv?.method ? hrv.method : null
  const heartTitle = heart?.method === 'zepp_sleep_window_heart_rate_mean@1'
    ? 'FC no sono'
    : heart?.method === 'awake_resting'
      ? 'FC repouso'
      : 'FC'
  const heartMethodNote = heart?.method === 'zepp_sleep_window_heart_rate_mean@1'
    ? 'Média na janela de sono'
    : heart?.label && heart.label !== heartTitle ? heart.label : null

  const signals = [
    {
      id: 'hrv',
      title: hrv?.method === 'zepp_rmssd_window_median@1' ? 'VFC noturna' : 'VFC',
      subtitle: hrvMethodNote,
      neutralNote: hrv?.personal_status === 'acima do habitual' ? 'Acima da faixa pessoal' : null,
      icon: HeartPulse,
      value: concise(hrv?.value, hrv?.unit ?? 'ms'),
      label: hrv?.label ?? 'VFC',
      points: hrv?.sparkline ?? [],
      reference: endpointReference(hrv),
    },
    {
      id: 'heart',
      title: heartTitle,
      subtitle: heartMethodNote,
      neutralNote: null,
      icon: Activity,
      value: concise(heart?.value, heart?.unit ?? 'bpm'),
      label: heart?.label ?? 'FC',
      points: heart?.sparkline ?? [],
      reference: endpointReference(heart),
    },
  ] as const

  const attentionState = resolveAttentionState(payload, sleep, hrv, heart)
  const count = payload.coverage?.objective_components
  const confidenceReason = confidenceLimitationReason(payload, [sleep, hrv, heart])

  const rawDailyWeight = readNumber(daily?.weight_kg)
  const dailyWeight = rawDailyWeight != null && rawDailyWeight > 0 ? rawDailyWeight : null
  const latestWeight = dailyWeight == null ? latestValidMeasurement(measurements, 'weight_kg', payload.date_ref, { positiveOnly: true }) : null
  const weight = dailyWeight ?? latestWeight?.value ?? null
  const weightFallbackDate = dailyWeight == null && latestWeight && latestWeight.date_ref !== payload.date_ref
    ? latestWeight.date_ref
    : null

  const dailyBodyFat = readNumber(daily?.body_fat_pct)
  const latestBodyFat = dailyBodyFat == null ? latestValidMeasurement(measurements, 'body_fat_pct', payload.date_ref, { positiveOnly: true }) : null

  const stepsValue = daily?.steps ?? steps?.value
  const stepTarget = endpointReference(steps)
  const sleepWindow = sleep?.sleep_context?.start_local && sleep?.sleep_context?.end_local
    ? `${sleep.sleep_context.start_local.slice(11, 16)}–${sleep.sleep_context.end_local.slice(11, 16)}`
    : null
  const sleepTarget = endpointReference(sleep)

  return <section className="fv-layout" aria-label="Prontidão diária">
    <div className="fv-bento">
      <article className="fv-card fv-readiness" data-forma-viva="prontidao">
        <header><h2 aria-label="Prontidão diária"><Activity aria-hidden="true" />Prontidão</h2><IconButton icon={Star} aria-label={`${favorite ? 'Remover dos' : 'Adicionar aos'} favoritos: Prontidão diária`} aria-pressed={favorite} onClick={toggleFavorite} className={favorite ? 'fv-favorite' : ''} /></header>
        <div className="fv-readiness-body">
          <OrganicScore score={payload.score} tone={tone} />
          <div className="fv-readiness-meta">
            <h3>{payload.score == null ? (count ? 'Sem nota' : 'Sem registro') : payload.classification || payload.label}</h3>
            <p>Experimental</p>
            {payload.score != null && (
              <p className="fv-confidence" title={confidenceReason ? `Confiança do modelo: ${confidenceReason}` : 'Confiança do modelo'}>
                <ShieldCheck aria-hidden="true" className="size-3 shrink-0 sm:hidden" />
                <span className="max-sm:sr-only">Confiança </span>{confidence.toLocaleLowerCase('pt-BR')}
              </p>
            )}
            <p className="fv-coverage" aria-label={count == null ? 'Cobertura indisponível' : `${count} de 3 elegíveis`}>{count == null ? 'Cobertura indisponível' : `${count}/3 sinais`}</p>
            {confidenceReason && <p className="fv-confidence-note">{confidenceReason}</p>}
          </div>
        </div>
      </article>

      <article className="fv-card fv-sleep" data-forma-viva="sono">
        <header>
          <h3><Moon aria-hidden="true" />Sono</h3>
          {sleepWindow && <span className="fv-chip-subtle">{sleepWindow}</span>}
        </header>
        <div className="fv-sleep-hero">
          <strong className="fv-value">{duration(sleep ? sleep.value : daily?.sleep_minutes)}</strong>
          {sleepTarget?.center != null && <span className="fv-muted text-xs">Meta {duration(sleepTarget.center)}</span>}
        </div>
        <SleepPhases sleep={sleep} daily={daily} />
      </article>

      <article className="fv-card fv-attention" data-forma-viva="atencao">
        <header>
          <h3><TriangleAlert aria-hidden="true" />Atenção</h3>
          {attentionState && attentionState.secondaryCount > 0 && (
            <span className="fv-chip-attention" title={attentionState.secondaryTitle}>
              +{attentionState.secondaryCount} {attentionState.secondaryCount === 1 ? 'fator' : 'fatores'}
            </span>
          )}
        </header>
        {attentionState ? (
          <>
            <strong title={attentionState.subject?.personal_status ?? attentionState.label}>{attentionState.label}</strong>
            {attentionState.valueText && (
              <p className="fv-attention-val" title={attentionState.subject?.label}>{attentionState.valueText}</p>
            )}
            {attentionState.target && (
              <p className="fv-muted text-xs" title={attentionState.target.label}>
                <span className={attentionState.target.low != null && attentionState.target.high != null && attentionState.target.label !== 'Faixa pessoal provisória' ? 'max-sm:sr-only' : undefined}>
                  {attentionState.target.low != null && attentionState.target.high != null && attentionState.target.label !== 'Faixa pessoal provisória' ? 'Faixa' : attentionState.target.label} ·{' '}
                </span>
                {formatReferenceValue(attentionState.target, attentionState.subject)}
              </p>
            )}
          </>
        ) : (
          <strong>{count === 3 ? 'Nenhum fator em destaque' : 'Cobertura insuficiente'}</strong>
        )}
      </article>

      {signals.map(signal => (
        <article key={signal.id} className={`fv-card fv-${signal.id}`} data-forma-viva={signal.id}>
          <header>
            <h3><signal.icon aria-hidden="true" />{signal.title}</h3>
          </header>
          <strong className="fv-value">{signal.value}</strong>
          {signal.subtitle && <p className="fv-signal-sub">{signal.subtitle}</p>}
          {signal.neutralNote && <p className="fv-signal-neutral">{signal.neutralNote}</p>}
          {signal.points.length > 0 && <VisualTrend mini points={signal.points} label={signal.label} reference={signal.reference} />}
        </article>
      ))}

      <article className="fv-card fv-steps" data-forma-viva="atividade">
        <header>
          <h3><Activity aria-hidden="true" />Passos</h3>
          {stepTarget?.center != null && <span className="fv-muted text-xs">Meta {concise(stepTarget.center)}</span>}
        </header>
        <strong className="fv-value">{concise(stepsValue)}</strong>
        <VisualTrend mini bars points={measurements.map(row => ({ date_ref: row.date_ref, value: readNumber(row.steps) }))} reference={stepTarget} label="Evolução de passos" />
      </article>

      <article className="fv-card fv-body" data-forma-viva="composicao">
        <header><h3><Scale aria-hidden="true" />Composição</h3></header>
        <strong className="fv-value">{concise(weight, 'kg')}</strong>
        {weightFallbackDate && (
          <p
            className="fv-muted text-xs"
            title={`Sem registro em ${formatFullDatePtBr(payload.date_ref)} · último peso medido em ${formatFullDatePtBr(weightFallbackDate)}`}
          >
            Último em <time dateTime={weightFallbackDate}>{formatShortDatePtBr(weightFallbackDate, payload.date_ref)}</time>
          </p>
        )}
        {dailyBodyFat != null && <span className="fv-muted text-xs">Gordura · {concise(dailyBodyFat, '%')}</span>}
        {dailyBodyFat == null && latestBodyFat != null && (
          <span className="fv-muted text-xs">
            Gordura · {concise(latestBodyFat.value, '%')} ({formatShortDatePtBr(latestBodyFat.date_ref, payload.date_ref)})
          </span>
        )}
        <BodyCompositionPlot measurements={measurements} cutoffDate={payload.date_ref} />
      </article>

      <ActivityTrend date={payload.date_ref} revision={revision} indicators={{ score: undefined, sleep, hrv, heart, steps }} />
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
