import React, { useEffect, useRef, useState } from 'react'
import { Calendar, ChevronLeft, ChevronRight, RotateCcw } from 'lucide-react'
import { requestJson } from '../lib/api'
import { Button, Input } from './ui'

type Point = { timestamp: string; value: number; unit?: string }
type SeriesResponse = { points: Point[] }
type Capability = {
  stream: string
  status: string
  fetched_at?: string | null
  last_success_at?: string | null
  received_count: number
  accepted_count: number
  rejected_count: number
  duplicate_count: number
  error_code?: string | null
}
type DailyQuality = {
  metric_key: string; source: string; sample_count?: number | null; quality_status: string; coverage_pct?: number | null
  method?: string | null; device_id?: string | null; original_reference?: string | null; parser_version?: string | null
}
type DailyResponse = {
  metrics: Record<string, unknown> | null
  quality: DailyQuality[]
  sleep_episodes: Record<string, unknown>[]
  oxygen_events: { event_type: string; item: Record<string, unknown> }[]
  lactate_threshold: { id: string; item: Record<string, unknown> }[]
  charge_insights: { id: string; item: Record<string, unknown> }[]
}
type NutritionResponse = {
  items: { item: Record<string, unknown> }[]
  totals: { items_count: number; calories_kcal?: number | null; protein_g?: number | null; carbohydrates_g?: number | null; fat_g?: number | null }
}

function eventFields(item: Record<string, unknown>): [string, string][] {
  return Object.entries(item).filter(([, value]) => ['string', 'number', 'boolean'].includes(typeof value))
    .filter(([key]) => !['id', 'userid', 'deviceid', 'devicesn'].includes(key.toLowerCase().replace(/[^a-z]/g, '')))
    .slice(0, 12).map(([key, value]) => [key.replace(/([A-Z])/g, ' $1').replace(/_/g, ' ').toLowerCase(), String(value)])
}

function streamStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    available: 'disponível', no_data: 'sem dados', partial: 'cobertura parcial',
    unavailable: 'indisponível', disabled: 'não habilitado', error: 'falha',
  }
  return labels[status] || status
}

function streamErrorLabel(code?: string | null): string {
  const labels: Record<string, string> = {
    not_enabled: 'coletor opcional desativado', subtype_limited: 'consulta limitada ao subtipo click',
    collection_incomplete: 'coleta incompleta',
  }
  return code ? (labels[code] || code) : ''
}

function nutritionDetails(item: Record<string, unknown>): string[] {
  const fields: [string, string[], string][] = [
    ['proteína', ['protein_g', 'proteinGrams', 'protein'], 'g'],
    ['carboidratos', ['carbohydrates_g', 'carbohydrate_g', 'carbohydrateGrams', 'carbs_g', 'carbs'], 'g'],
    ['gordura', ['fat_g', 'fatGrams', 'fat'], 'g'],
  ]
  return fields.flatMap(([label, keys, unit]) => {
    const key = keys.find((candidate) => item[candidate] != null)
    if (!key) return []
    const value = item[key]
    const valueHasUnit = key.endsWith('_g') || key.endsWith('Grams')
    return [`${label}: ${String(value)}${valueHasUnit ? ` ${unit}` : ''}`]
  })
}

type HourlyStepsData = {
  hourly?: number[]
  total_steps?: number
  active_minutes?: number
  sedentary_minutes?: number
}

function formatMinutesHm(minutes: number): string {
  const rounded = Math.max(0, Math.round(minutes))
  const h = Math.floor(rounded / 60)
  const m = rounded % 60
  return h > 0 ? `${h}h ${String(m).padStart(2, '0')}m` : `${m} min`
}

function HourlyStepsChart({ data, dailyDistanceM }: { data?: HourlyStepsData | null; dailyDistanceM?: number | null }) {
  const hourly = Array.isArray(data?.hourly) && data.hourly.length === 24 ? data.hourly : null
  if (!hourly && dailyDistanceM == null) return null
  const maxSteps = hourly ? Math.max(1, ...hourly) : 1
  return (
    <section aria-label="Distribuição horária de passos Zepp" className="rounded-radius-md border border-slate-200 dark:border-slate-700 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-semibold text-slate-900 dark:text-white">Passos por hora e movimento diário</h4>
        <div className="flex flex-wrap gap-3 text-xs text-slate-500 dark:text-slate-400">
          {data?.total_steps != null && <span>Total: <strong className="text-slate-800 dark:text-slate-200">{data.total_steps.toLocaleString('pt-BR')}</strong></span>}
          {dailyDistanceM != null && <span>Distância: <strong className="text-slate-800 dark:text-slate-200">{(dailyDistanceM / 1000).toFixed(2)} km</strong></span>}
          {data?.active_minutes != null && <span>Ativo: <strong className="text-emerald-700 dark:text-emerald-300">{data.active_minutes} min</strong></span>}
          {data?.sedentary_minutes != null && <span>Sedentário: <strong className="text-slate-800 dark:text-slate-200">{(data.sedentary_minutes / 60).toFixed(1)} h</strong></span>}
        </div>
      </div>
      {hourly && (
        <>
          <svg
            role="img"
            aria-label="Passos por hora nas 24 horas do dia"
            viewBox="0 0 240 60"
            preserveAspectRatio="none"
            className="w-full h-24 mt-3 rounded-radius-sm bg-slate-50 dark:bg-slate-800/50"
          >
            {hourly.map((steps, hour) => {
              const barHeight = steps > 0 ? Math.max(2, (steps / maxSteps) * 52) : 0
              return (
                <rect
                  key={hour}
                  x={hour * 10 + 1}
                  y={56 - barHeight}
                  width={8}
                  height={barHeight}
                  rx={1.5}
                  fill="#0ea5e9"
                >
                  <title>{`${String(hour).padStart(2, '0')}h: ${steps.toLocaleString('pt-BR')} passos`}</title>
                </rect>
              )
            })}
          </svg>
          <div className="mt-1 flex justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>00h</span>
            <span>06h</span>
            <span>12h</span>
            <span>18h</span>
            <span>23h</span>
          </div>
        </>
      )}
    </section>
  )
}

function localDate(offsetDays = 0): string {
  const date = new Date()
  date.setDate(date.getDate() + offsetDays)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function shiftIsoDate(isoDate: string, offsetDays: number): string {
  const parts = isoDate.split('-').map(Number)
  if (parts.length !== 3 || parts.some((n) => !Number.isFinite(n))) return localDate(offsetDays)
  const d = new Date(parts[0], parts[1] - 1, parts[2] + offsetDays)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function formatDateBrShort(isoDate: string): string {
  const parts = isoDate.split('-')
  return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : isoDate
}

function formatNapInterval(startIso?: string, endIso?: string): string | null {
  if (!startIso) return null
  const formatOne = (iso?: string) => {
    if (!iso) return ''
    const parsed = Date.parse(iso)
    if (Number.isFinite(parsed)) {
      return new Date(parsed).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
    }
    const timePart = iso.split('T')[1]
    return timePart ? timePart.slice(0, 5) : iso
  }
  const startLabel = formatOne(startIso)
  const endLabel = formatOne(endIso)
  if (startLabel && endLabel) return `${startLabel}–${endLabel}`
  return startLabel || null
}

function Series({ title, points, color, unit }: { title: string; points: Point[]; color: string; unit: string }) {
  const values = points.map((point) => point.value)
  const min = values.length ? Math.min(...values) : 0
  const max = values.length ? Math.max(...values) : 1
  const timestamps = points.map((point) => Date.parse(point.timestamp))
  const validTimestamps = timestamps.filter(Number.isFinite)
  const firstTimestamp = validTimestamps.length ? Math.min(...validTimestamps) : 0
  const lastTimestamp = validTimestamps.length ? Math.max(...validTimestamps) : firstTimestamp
  const coords = points.map((point, index) => {
    const x = points.length < 2 ? 50 : (Number.isFinite(timestamps[index]) && lastTimestamp > firstTimestamp
      ? ((timestamps[index] - firstTimestamp) / (lastTimestamp - firstTimestamp)) * 100
      : (index / (points.length - 1)) * 100)
    const y = max === min ? 50 : 100 - ((point.value - min) / (max - min)) * 100
    return `${x},${y}`
  })
  const segments = points.slice(1).flatMap((point, index) => {
    const previous = points[index]
    const gapMs = Date.parse(point.timestamp) - Date.parse(previous.timestamp)
    if (!Number.isFinite(gapMs) || gapMs > 90 * 60 * 1000) return []
    const [x1, y1] = coords[index].split(',')
    const [x2, y2] = coords[index + 1].split(',')
    return [{ x1, y1, x2, y2, key: `${previous.timestamp}-${point.timestamp}` }]
  })
  return <article className="rounded-radius-md border border-slate-200 dark:border-slate-700 p-4 min-w-0">
    <h4 className="font-semibold text-slate-900 dark:text-white">{title}</h4>
    {points.length ? <>
      <svg role="img" aria-label={`${title}, ${points.length} amostras`} viewBox="0 0 100 100" preserveAspectRatio="none" className="w-full h-24 mt-3 overflow-visible">
        {segments.map((segment) => <line key={segment.key} x1={segment.x1} y1={segment.y1} x2={segment.x2} y2={segment.y2} stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />)}
      </svg>
      <p className="text-xs text-slate-500 dark:text-slate-400">{points.length} amostras · {min}–{max} {unit}</p>
    </> : <p className="text-sm text-slate-500 dark:text-slate-400 mt-3">Sem amostras neste período.</p>}
  </article>
}

function SleepHypnogram({ episodes }: { episodes: Record<string, unknown>[] }) {
  const segments = episodes.flatMap((episode) => Array.isArray(episode.stages) ? episode.stages : [])
    .filter((item): item is { stage: string; start_time: string; end_time: string; raw_mode?: number | null } =>
      !!item && typeof item === 'object' && typeof (item as { stage?: unknown }).stage === 'string'
      && typeof (item as { start_time?: unknown }).start_time === 'string'
      && typeof (item as { end_time?: unknown }).end_time === 'string')
    .map((item) => ({ ...item, start: Date.parse(item.start_time), end: Date.parse(item.end_time) }))
    .filter((item) => Number.isFinite(item.start) && Number.isFinite(item.end) && item.end > item.start)
    .sort((a, b) => a.start - b.start)
  if (!segments.length) return <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">Sem estágios com horários verificáveis neste episódio.</p>
  const first = Math.min(...segments.map((item) => item.start))
  const last = Math.max(...segments.map((item) => item.end))
  const rows: Record<string, { y: number; color: string; label: string }> = {
    awake: { y: 8, color: '#f59e0b', label: 'Acordado' },
    rem: { y: 27, color: '#8b5cf6', label: 'REM' },
    light: { y: 46, color: '#38bdf8', label: 'Leve' },
    deep: { y: 65, color: '#1d4ed8', label: 'Profundo' },
    unknown: { y: 84, color: '#64748b', label: 'Desconhecido' },
  }
  return <div className="mt-3">
    <svg role="img" aria-label={`Hipnograma com ${segments.length} intervalos de estágio`} viewBox="0 0 100 100" preserveAspectRatio="none" className="w-full h-28 rounded-radius-sm bg-slate-50 dark:bg-slate-800/50">
      {Object.entries(rows).map(([key, row]) => <line key={key} x1="0" x2="100" y1={row.y + 7} y2={row.y + 7} stroke="currentColor" opacity="0.12" vectorEffect="non-scaling-stroke" />)}
      {segments.map((item, index) => {
        const row = rows[item.stage] || rows.unknown
        const x = ((item.start - first) / (last - first || 1)) * 100
        const width = Math.max(0.3, ((item.end - item.start) / (last - first || 1)) * 100)
        return <rect key={`${item.start_time}-${index}`} x={x} y={row.y} width={width} height="14" rx="1" fill={row.color}>
          <title>{`${row.label}: ${new Date(item.start).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}–${new Date(item.end).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}${item.raw_mode != null ? ` (código ${item.raw_mode})` : ''}`}</title>
        </rect>
      })}
    </svg>
    <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
      {Object.entries(rows).map(([key, row]) => <span key={key} className="inline-flex items-center gap-1"><i className="h-2 w-2 rounded-full" style={{ backgroundColor: row.color }} />{row.label}</span>)}
    </div>
  </div>
}

export const ZeppRecoveryPanel: React.FC = () => {
  const today = localDate()
  const [selectedDate, setSelectedDate] = useState<string>(() => localDate())
  const [series, setSeries] = useState<Record<string, Point[]>>({})
  const [capabilities, setCapabilities] = useState<Capability[]>([])
  const [meals, setMeals] = useState<Record<string, unknown>[]>([])
  const [nutritionTotals, setNutritionTotals] = useState<NutritionResponse['totals'] | null>(null)
  const [daily, setDaily] = useState<Record<string, unknown> | null>(null)
  const [dailyQuality, setDailyQuality] = useState<DailyQuality[]>([])
  const [sleepEpisodes, setSleepEpisodes] = useState<Record<string, unknown>[]>([])
  const [oxygenEvents, setOxygenEvents] = useState<DailyResponse['oxygen_events']>([])
  const [lactateEvents, setLactateEvents] = useState<DailyResponse['lactate_threshold']>([])
  const [chargeInsights, setChargeInsights] = useState<DailyResponse['charge_insights']>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [enabled, setEnabled] = useState(false)
  const loadedDateRef = useRef<string | null>(null)

  useEffect(() => {
    if (!enabled || loadedDateRef.current === selectedDate) return
    let active = true
    setLoading(true)
    setError(null)
    const end = selectedDate
    const start = shiftIsoDate(selectedDate, -29)
    const requests = [
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=hrv_rmssd.value&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=body_battery.total&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=all_day_stress.value&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=body_battery.physical&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=body_battery.mental&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=heart_rate_band.value&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=heart_rate_event.value&start=${start}&end=${end}&resolution=hour`),
      requestJson<SeriesResponse>(`/api/zepp/series?data_type=respiratory_rate.value&start=${start}&end=${end}&resolution=hour`),
      requestJson<{ streams: Capability[] }>('/api/zepp/capabilities'),
      requestJson<DailyResponse>(`/api/zepp/daily?date=${end}`),
      requestJson<NutritionResponse>(`/api/zepp/nutrition?start=${start}&end=${end}&limit=200`),
    ]
    Promise.allSettled(requests).then((results) => {
      if (!active) return
      const nextSeries: Record<string, Point[]> = {}
      const names = ['hrv', 'battery', 'stress', 'physical', 'mental', 'heartRate', 'heartRateEvent', 'respiratory']
      const failures: string[] = []
      names.forEach((name, index) => {
        const result = results[index]
        if (result.status === 'fulfilled') nextSeries[name] = (result.value as SeriesResponse).points
        else failures.push(name)
      })
      setSeries(nextSeries)
      if (results[8].status === 'fulfilled') setCapabilities((results[8].value as { streams: Capability[] }).streams)
      if (results[9].status === 'fulfilled') {
        const current = results[9].value as DailyResponse
        setDaily(current.metrics)
        setDailyQuality(current.quality || [])
        setSleepEpisodes(current.sleep_episodes || [])
        setOxygenEvents(current.oxygen_events || [])
        setLactateEvents(current.lactate_threshold || [])
        setChargeInsights(current.charge_insights || [])
      }
      if (results[10].status === 'fulfilled') {
        const nutrition = results[10].value as NutritionResponse
        setMeals(nutrition.items.map((row) => row.item).filter((item): item is Record<string, unknown> => !!item))
        setNutritionTotals(nutrition.totals)
      }
      const failedCount = results.filter((result) => result.status === 'rejected').length
      if (failedCount) setError(`${failedCount} consulta(s) falharam. Os demais fluxos continuam disponíveis.`)
      if (results.some((result) => result.status === 'fulfilled')) {
        loadedDateRef.current = selectedDate
      }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [enabled, selectedDate])

  const individualNaps = sleepEpisodes
    .flatMap((episode) => (Array.isArray(episode.naps) ? episode.naps : []))
    .filter(
      (nap): nap is { start_time?: string; end_time?: string; duration_minutes?: number } =>
        !!nap && typeof nap === 'object'
    )
  const isTodaySelected = selectedDate === today

  return <details aria-label="Recuperação Zepp" onToggle={(event) => setEnabled(event.currentTarget.open)} className="group glass-panel rounded-radius-lg p-5 space-y-5">
    <summary className="cursor-pointer list-none flex items-center justify-between gap-3 font-bold text-lg text-slate-900 dark:text-white select-none">
      <span>Séries e indicadores do Zepp</span>
      <span className="text-xs font-medium text-slate-500 dark:text-slate-400 inline-flex items-center gap-1.5">
        <span className="group-open:hidden">Expandir</span>
        <span className="hidden group-open:inline">Recolher</span>
        <span aria-hidden="true" className="inline-block transition-transform group-open:rotate-180">▾</span>
      </span>
    </summary>
    <section className="space-y-5 pt-2">
    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <p className="text-sm text-slate-500 dark:text-slate-400">Dados do wearable apresentados separadamente dos cálculos de prontidão e Energy Bank.</p>
      <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Navegação histórica do painel Zepp">
        <Button
          type="button"
          variant="outline"
          size="sm"
          leftIcon={ChevronLeft}
          aria-label="Dia anterior do Zepp"
          onClick={() => setSelectedDate((prev) => shiftIsoDate(prev, -1))}
        >
          Anterior
        </Button>
        <div className="w-40">
          <Input
            type="date"
            aria-label="Data dos indicadores do Zepp"
            value={selectedDate}
            max={today}
            onChange={(e) => {
              if (e.target.value) setSelectedDate(e.target.value)
            }}
            leftIcon={<Calendar className="h-3.5 w-3.5" aria-hidden="true" />}
            className="min-h-[36px] py-1 text-xs rounded-radius-md"
          />
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          rightIcon={ChevronRight}
          aria-label="Dia seguinte do Zepp"
          disabled={isTodaySelected}
          onClick={() => setSelectedDate((prev) => {
            const next = shiftIsoDate(prev, 1)
            return next > today ? today : next
          })}
        >
          Próximo
        </Button>
        {!isTodaySelected && (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            leftIcon={RotateCcw}
            onClick={() => setSelectedDate(today)}
          >
            Hoje
          </Button>
        )}
      </div>
    </div>
    {loading && <p className="text-sm text-slate-500">Carregando dados adicionais do Zepp…</p>}
    {error && <p role="status" className="text-sm text-amber-700 dark:text-amber-300">Alguns dados do Zepp não estão disponíveis: {error}</p>}
    <section aria-label="Resumo de sono do Zepp" className="rounded-radius-md border border-slate-200 dark:border-slate-700 p-4">
      <h4 className="font-semibold text-slate-900 dark:text-white">
        {isTodaySelected ? 'Resumo de sono do último dia' : `Resumo de sono — ${formatDateBrShort(selectedDate)}`}
      </h4>
      <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
        {([['Score do sono', 'sleep_score', ''], ['Despertares', 'sleep_awakenings', ''], ['Sono registrado', 'sleep_minutes', ' min'], ['Sono profundo', 'sleep_deep_min', ' min'], ['Sono leve', 'sleep_light_min', ' min'], ['Sono REM', 'sleep_rem_min', ' min'], ['FC repouso', 'rhr_bpm', ' bpm']] as const).map(([label, key, suffix]) => {
          const value = daily?.[key]
          return <div key={key} className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
            <span className="block text-xs text-slate-500 dark:text-slate-400">{label}</span>
            <span className="font-semibold text-slate-900 dark:text-white">{value == null ? 'Sem dado' : `${String(value)}${suffix}`}</span>
          </div>
        })}
      </div>
      {((daily && (
        daily.sleep_time_in_bed_min != null ||
        daily.sleep_efficiency_pct != null ||
        daily.sleep_latency_min != null ||
        daily.sleep_lingering_min != null ||
        (typeof daily.nap_minutes === 'number' && daily.nap_minutes > 0)
      )) || individualNaps.length > 0) && (
        <div className="mt-3 grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs">
          {typeof daily?.sleep_time_in_bed_min === 'number' && (
            <div className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
              <span className="block text-slate-500 dark:text-slate-400">Tempo na cama</span>
              <span className="font-semibold text-slate-900 dark:text-white">{formatMinutesHm(daily.sleep_time_in_bed_min)}</span>
            </div>
          )}
          {typeof daily?.sleep_efficiency_pct === 'number' && (
            <div className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
              <span className="block text-slate-500 dark:text-slate-400">Eficiência do sono</span>
              <span className="font-semibold text-emerald-700 dark:text-emerald-300">{daily.sleep_efficiency_pct}%</span>
            </div>
          )}
          {typeof daily?.sleep_latency_min === 'number' && (
            <div className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
              <span className="block text-slate-500 dark:text-slate-400">Latência</span>
              <span className="font-semibold text-slate-900 dark:text-white">{daily.sleep_latency_min} min</span>
            </div>
          )}
          {typeof daily?.sleep_lingering_min === 'number' && (
            <div className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
              <span className="block text-slate-500 dark:text-slate-400">Pós-acordar na cama</span>
              <span className="font-semibold text-slate-900 dark:text-white">{daily.sleep_lingering_min} min</span>
            </div>
          )}
          {((typeof daily?.nap_minutes === 'number' && daily.nap_minutes > 0) || individualNaps.length > 0) && (
            <div className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
              <span className="block text-slate-500 dark:text-slate-400">Cochilos diurnos</span>
              <span className="font-semibold text-slate-900 dark:text-white">
                {daily?.nap_count ? `${String(daily.nap_count)}× · ` : individualNaps.length > 0 ? `${individualNaps.length}× · ` : ''}
                {typeof daily?.nap_minutes === 'number'
                  ? `${daily.nap_minutes} min`
                  : `${individualNaps.reduce((acc, item) => acc + Number(item.duration_minutes || 0), 0)} min`}
              </span>
            </div>
          )}
        </div>
      )}
      {individualNaps.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
          <span className="font-medium text-slate-500 dark:text-slate-400">Horários dos cochilos:</span>
          {individualNaps.map((nap, idx) => {
            const interval = formatNapInterval(nap.start_time, nap.end_time)
            return (
              <span
                key={`${nap.start_time || 'nap'}-${idx}`}
                className="inline-flex items-center gap-1 rounded-radius-sm bg-slate-100 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 px-2 py-0.5 font-mono"
              >
                {interval || `Cochilo #${idx + 1}`}
                {typeof nap.duration_minutes === 'number' && nap.duration_minutes > 0 ? ` (${nap.duration_minutes} min)` : ''}
              </span>
            )
          })}
        </div>
      )}
      {daily && <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
        {daily.hrv_method ? `HRV: ${String(daily.hrv_method)} (${String(daily.hrv_source || 'origem não informada')}) · ` : ''}
        {sleepEpisodes.length ? `${sleepEpisodes.length} episódio(s) de sono com horários preservados` : 'Sem episódio de sono estruturado neste dia.'}
      </p>}
      {sleepEpisodes.length > 0 && <SleepHypnogram episodes={sleepEpisodes} />}
      {sleepEpisodes.some((episode) => !!episode.unparsed_stage_fields && Object.keys(episode.unparsed_stage_fields as Record<string, unknown>).length > 0) && <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Campos complementares do sono foram preservados sem inferir uma categoria.</p>}
    </section>
    <HourlyStepsChart
      data={(daily?.hourly_steps as HourlyStepsData | null | undefined) ?? null}
      dailyDistanceM={typeof daily?.daily_distance_m === 'number' ? daily.daily_distance_m : null}
    />
    {!!daily?.all_day_stress_summary && typeof daily.all_day_stress_summary === 'object' && <section aria-label="Estatísticas de estresse Zepp" className="rounded-radius-md border border-slate-200 dark:border-slate-700 p-4">
      <h4 className="font-semibold text-slate-900 dark:text-white">Estatísticas de estresse</h4>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm text-slate-600 dark:text-slate-300">
        {Object.entries(daily.all_day_stress_summary as Record<string, unknown>).filter(([, value]) => typeof value === 'number').map(([key, value]) => (
          <span key={key}>{key.replace(/([A-Z])/g, ' $1').toLowerCase()}: <strong>{String(value)}</strong></span>
        ))}
        <span>amostras válidas: <strong>{String(daily.all_day_stress_samples ?? 0)}</strong></span>
      </div>
    </section>}
    <section aria-label="Outras métricas do Zepp" className="rounded-radius-md border border-slate-200 dark:border-slate-700 p-4">
      <h4 className="font-semibold text-slate-900 dark:text-white">Outras métricas registradas</h4>
      <div className="mt-3 grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-2 text-sm">
        {([['SpO₂ média', 'spo2_avg_pct', '%'], ['SpO₂ mínimo', 'spo2_min_pct', '%'], ['SpO₂ máximo', 'spo2_max_pct', '%'], ['Amostras SpO₂', 'spo2_measurement_count', ''], ['ODI', 'spo2_odi_index', ''], ['Evento OSA', 'spo2_osa_decrease_pct', '%'], ['Respiração média', 'respiratory_rate_rpm', ' rpm'], ['PAI diário', 'pai_daily', ' pontos'], ['PAI total', 'pai_total', ' pontos'], ['VO₂ máximo', 'vo2_max', ''], ['VO₂ Max Corrida', 'vo2_max_run', ' mL/kg/min'], ['VO₂ Max Caminhada', 'vo2_max_walking', ' mL/kg/min'], ['Desvio de temperatura da pele', 'skin_temp_delta_c', ' °C']] as const).map(([label, key, suffix]) => {
          const value = daily?.[key]
          return <div key={key} className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
            <span className="block text-xs text-slate-500 dark:text-slate-400">{label}</span>
            <span className="font-semibold text-slate-900 dark:text-white">{value == null ? 'Sem dado' : `${String(value)}${suffix}`}</span>
            {key === 'vo2_max' && (daily?.vo2_max_measured_at || daily?.vo2_max_modality) ? (
              <span className="block text-xs text-slate-500">
                {[
                  daily?.vo2_max_modality === 'run' ? 'Corrida' : daily?.vo2_max_modality === 'walking' ? 'Caminhada' : null,
                  daily?.vo2_max_measured_at ? String(daily.vo2_max_measured_at) : null,
                ].filter(Boolean).join(' · ')}
              </span>
            ) : null}
          </div>
        })}
      </div>
      <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
        {oxygenEvents.length} evento(s) ODI/OSA detalhado(s) para a data. PAI diário e total permanecem separados.
      </p>
      {!!daily?.pai_zones && typeof daily.pai_zones === 'object' && <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
        Contribuições PAI por zona: {Object.entries(daily.pai_zones as Record<string, unknown>).filter(([, value]) => typeof value === 'number').map(([key, value]) => `${key.replace(/_/g, ' ')} ${value}`).join(' · ') || 'sem valores por zona'}.
      </p>}
      {!!daily?.readiness_components && typeof daily.readiness_components === 'object' && <details className="mt-3">
        <summary className="cursor-pointer text-xs font-semibold text-slate-700 dark:text-slate-300">Componentes de prontidão e linhas de base</summary>
        <ul className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-1 text-xs text-slate-500 dark:text-slate-400">
          {Object.entries(daily.readiness_components as Record<string, unknown>).map(([key, value]) => <li key={key}>{key}: {String(value)}</li>)}
        </ul>
      </details>}
      {dailyQuality.length > 0 && <details className="mt-3">
        <summary className="cursor-pointer text-xs font-semibold text-slate-700 dark:text-slate-300">Origem e qualidade dos dados do dia</summary>
        <ul className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-1 text-xs text-slate-500 dark:text-slate-400">
          {dailyQuality.map((item) => <li key={`${item.metric_key}-${item.source}`}>
            {item.metric_key.replace(/_/g, ' ')} · {item.source} · {item.quality_status}
            {item.sample_count != null ? ` · ${item.sample_count} amostras` : ''}
            {item.method ? ` · método ${item.method}` : ''}
            {item.device_id ? ` · dispositivo ${item.device_id}` : ''}
            {item.parser_version ? ` · parser ${item.parser_version}` : ''}
            {item.original_reference ? <span className="ml-1" title={item.original_reference}>· snapshot {item.original_reference.slice(-12)}</span> : ''}
          </li>)}
        </ul>
      </details>}
    </section>
    {(lactateEvents.length > 0 || chargeInsights.length > 0) && <section aria-label="Informações adicionais do Zepp" className="grid grid-cols-1 lg:grid-cols-2 gap-3">
      {[['Limiar de lactato', lactateEvents], ['Insights de Charge', chargeInsights]].map(([title, events]) => {
        const typedEvents = events as DailyResponse['lactate_threshold']
        return <article key={title as string} className="rounded-radius-md border border-slate-200 dark:border-slate-700 p-4">
          <h4 className="font-semibold text-slate-900 dark:text-white">{title as string}</h4>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">Dados proprietários do Zepp; exibidos sem classificação clínica.</p>
          <ul className="mt-3 space-y-2 text-sm">{typedEvents.map((event) => <li key={event.id} className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
            {eventFields(event.item).map(([key, value]) => <span key={key} className="mr-3 inline-block">{key}: <strong>{value}</strong></span>)}
          </li>)}</ul>
        </article>
      })}
    </section>}
    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
      <Series title="HRV RMSSD" points={series.hrv || []} color="#6366f1" unit="ms" />
      <Series title="BioCharge total" points={series.battery || []} color="#10b981" unit="pontos" />
      <Series title="BioCharge físico" points={series.physical || []} color="#14b8a6" unit="pontos" />
      <Series title="BioCharge mental" points={series.mental || []} color="#8b5cf6" unit="pontos" />
      <Series title="Estresse" points={series.stress || []} color="#f59e0b" unit="pontos" />
      <Series title="FC por minuto (band_data)" points={series.heartRate || []} color="#ef4444" unit="bpm" />
      <Series title="FC de eventos" points={series.heartRateEvent || []} color="#f97316" unit="bpm" />
      <Series title="Frequência respiratória Zepp" points={series.respiratory || []} color="#0ea5e9" unit="respirações/min" />
    </div>
    <details>
      <summary className="cursor-pointer font-semibold text-slate-800 dark:text-slate-200">Disponibilidade dos fluxos</summary>
      {capabilities.length ? <ul className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm">
        {capabilities.map((item) => <li key={item.stream} className="flex flex-col sm:flex-row sm:justify-between gap-1 rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
          <span>{item.stream.replace(/_/g, ' ')}</span><span className="text-xs text-slate-500">{streamStatusLabel(item.status)} · recebidos {item.received_count} · aceitos {item.accepted_count} · rejeitados {item.rejected_count} · repetidos {item.duplicate_count}{item.last_success_at ? ` · último sucesso ${item.last_success_at}` : item.error_code ? ` · ${streamErrorLabel(item.error_code)}` : ' · sem sucesso registrado'}</span>
        </li>)}
      </ul> : <p className="mt-2 text-sm text-content-secondary">A sincronização ainda não registrou a cobertura por fluxo.</p>}
    </details>
    <details>
      <summary className="cursor-pointer font-semibold text-slate-800 dark:text-slate-200">Alimentação registrada no Zepp</summary>
      {nutritionTotals && <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
        {([['Energia (kcal)', nutritionTotals.calories_kcal], ['Proteína (g)', nutritionTotals.protein_g], ['Carboidratos (g)', nutritionTotals.carbohydrates_g], ['Gordura (g)', nutritionTotals.fat_g]] as const)
          .filter(([, value]) => value != null).map(([label, value]) => <div key={label} className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2"><span className="block text-slate-500">Total importado · {label}</span><strong>{value}</strong></div>)}
      </div>}
      {meals.length ? <ul className="mt-3 space-y-2 text-sm">{meals.map((meal, index) => {
        const details = nutritionDetails(meal)
        const caloriesKcal = meal.calories_kcal ?? meal.caloriesKcal ?? meal.kcal
        return <li key={String(meal.id || meal.mealId || index)} className="rounded-radius-sm bg-slate-50 dark:bg-slate-800/60 px-3 py-2">
          {String(meal.name || meal.foodName || meal.title || 'Registro alimentar')}
          {caloriesKcal != null ? ` · ${String(caloriesKcal)} kcal` : meal.calories != null ? ` · calorias Zepp ${String(meal.calories)}` : meal.energy != null ? ` · energia Zepp ${String(meal.energy)}` : ''}
          {meal.time != null ? ` · ${String(meal.time)}` : ''}
          {details.length > 0 && <span className="block mt-1 text-xs text-slate-500">{details.join(' · ')}</span>}
        </li>
      })}</ul> : <p className="mt-2 text-sm text-content-secondary">Nenhum registro alimentar disponível nos últimos 30 dias.</p>}
    </details>
    </section>
  </details>
}
