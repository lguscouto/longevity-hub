import React from 'react'
import {
  Dumbbell,
  Activity,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Play,
  MapPin,
} from 'lucide-react'
import {
  WorkoutSession,
  WorkoutExercise,
  ExerciseMedia,
  ZeppWorkoutDecoded,
  ZeppWorkoutPoint,
  ZeppHeartZonesSummary,
  ZeppStrengthSummary,
} from '../../types'
import { Button } from '../ui'

interface WorkoutSessionCardProps {
  workout: WorkoutSession
  isExpanded: boolean
  details: WorkoutSession
  isLoadingDetails: boolean
  onToggleExpand: (workoutId: string) => void
  onOpenExerciseMedia: (
    title: string,
    media: ExerciseMedia | null,
    workoutId?: string,
    exerciseIndex?: number
  ) => void
}

const formatDate = (isoDate: string) => {
  try {
    const parts = isoDate.split('-')
    if (parts.length === 3) {
      return `${parts[2]}/${parts[1]}/${parts[0]}`
    }
    return isoDate
  } catch {
    return isoDate
  }
}

const formatDuration = (mins: number) => {
  const totalMinutes = Math.round(mins)
  const hours = Math.floor(totalMinutes / 60)
  const remainingMins = totalMinutes % 60
  if (hours > 0) {
    return `${hours}h ${remainingMins}m`
  }
  return `${remainingMins}m`
}

const formatVolume = (kg: number) => {
  if (kg >= 1000) {
    return `${(kg / 1000).toFixed(1)} t`
  }
  return `${Math.round(kg)} kg`
}

const formatSecondsMmSs = (totalSeconds: number) => {
  const rounded = Math.max(0, Math.round(totalSeconds))
  const mins = Math.floor(rounded / 60)
  const secs = rounded % 60
  return `${mins}:${String(secs).padStart(2, '0')}`
}

const formatPaceSecPerKm = (secondsPerKm: number) => {
  if (!Number.isFinite(secondsPerKm) || secondsPerKm <= 0) return '—'
  const mins = Math.floor(secondsPerKm / 60)
  const secs = Math.round(secondsPerKm % 60)
  if (secs === 60) return `${mins + 1}:00 /km`
  return `${mins}:${String(secs).padStart(2, '0')} /km`
}

interface ZeppDetailMetricSpec {
  label: string
  unit: string
  aliases: readonly string[]
  format?: (val: number) => string
}

const ZEPP_DETAIL_METRICS: readonly ZeppDetailMetricSpec[] = [
  { label: 'Desnível acumulado', unit: ' m', aliases: ['ascent', 'totalascent', 'elevationgain', 'totalclimb', 'elevationgainm'] },
  { label: 'Descida acumulada', unit: ' m', aliases: ['elevationloss', 'totaldescent', 'altitudedescend', 'elevationlossm'] },
  { label: 'Carga do exercício', unit: '', aliases: ['exerciseload'] },
  { label: 'Efeito aeróbico', unit: '', aliases: ['aerobictrainingeffect'], format: (val) => val.toFixed(1) },
  { label: 'Efeito anaeróbico', unit: '', aliases: ['anaerobiceffect', 'anaerobictrainingeffect'], format: (val) => val.toFixed(1) },
  { label: 'Potência média', unit: ' W', aliases: ['avgpower', 'averagepower', 'meanpower', 'averagepowerw'] },
  { label: 'Potência máxima', unit: ' W', aliases: ['maxpower', 'maxpowerw'] },
  { label: 'Cadência média', unit: ' spm', aliases: ['avgcadence', 'averagecadence', 'meancadence', 'averagecadencespm'] },
  { label: 'Cadência máxima', unit: ' spm', aliases: ['maxcadence', 'maxcadencespm'] },
  { label: 'Comprimento da passada', unit: ' cm', aliases: ['stridelength', 'averagestridelength', 'averagestridelengthcm'] },
  { label: 'Ritmo médio', unit: '', aliases: ['averagerunningpace', 'avgpace', 'averagepacesperkm'], format: formatPaceSecPerKm },
  { label: 'FC mínima', unit: ' bpm', aliases: ['minhrbpm', 'minheartrate'] },
  { label: 'Tempo ativo', unit: '', aliases: ['movingtimeseconds'], format: formatSecondsMmSs },
  { label: 'Tempo pausado', unit: '', aliases: ['pausedtimeseconds'], format: formatSecondsMmSs },
  { label: 'VO₂ Max (sessão)', unit: ' mL/kg/min', aliases: ['vo2max'] },
  { label: 'Contato com o solo', unit: ' ms', aliases: ['avggroundcontactms', 'averagegct'] },
  { label: 'Oscilação vertical', unit: ' mm', aliases: ['avgverticaloscillationmm', 'averagevo'] },
  { label: 'Razão vertical', unit: '%', aliases: ['avgverticalstrideratiopct'] },
]

const ZONE_BAR_COLORS: Record<number, string> = {
  0: '#64748b',
  1: '#0ea5e9',
  2: '#10b981',
  3: '#f59e0b',
  4: '#f97316',
  5: '#e11d48',
}

function ZeppHeartZonesBlock({ summary }: { summary: ZeppHeartZonesSummary }) {
  if (!summary?.zones?.length || summary.total_seconds <= 0) return null
  return (
    <div className="mb-4 rounded-radius-md border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 p-3.5 shadow-2xs">
      <div className="flex items-center justify-between gap-2 mb-2.5 flex-wrap">
        <h5 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider">
          Zonas de Frequência Cardíaca
        </h5>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          Tempo classificado: {formatSecondsMmSs(summary.total_seconds)}
        </span>
      </div>
      <div
        role="img"
        aria-label="Distribuição por zonas de frequência cardíaca"
        className="w-full h-3 rounded-radius-full overflow-hidden flex bg-slate-100 dark:bg-slate-800 mb-3"
      >
        {summary.zones.map((zone) => {
          if (zone.seconds <= 0) return null
          const color = ZONE_BAR_COLORS[zone.zone_number] ?? '#64748b'
          return (
            <div
              key={zone.zone_index}
              title={`${zone.zone_label} (${zone.lower_bpm}–${zone.upper_bpm} bpm): ${formatSecondsMmSs(zone.seconds)} (${zone.percent.toFixed(1)}%)`}
              style={{ width: `${zone.percent}%`, backgroundColor: color }}
              className="h-full transition-all"
            />
          )
        })}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
        {summary.zones.map((zone) => {
          const color = ZONE_BAR_COLORS[zone.zone_number] ?? '#64748b'
          return (
            <div
              key={zone.zone_index}
              className="flex items-center justify-between gap-2 rounded-radius-sm bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800/70 px-2.5 py-1.5"
            >
              <div className="flex items-center gap-1.5 min-w-0">
                <span className="h-2.5 w-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: color }} aria-hidden="true" />
                <div className="min-w-0">
                  <span className="font-semibold text-slate-800 dark:text-slate-200 block truncate">{zone.zone_label}</span>
                  <span className="text-xs text-slate-500 dark:text-slate-400 block">
                    {zone.lower_bpm > 0 ? `${zone.lower_bpm}–${zone.upper_bpm}` : `≤ ${zone.upper_bpm}`} bpm
                  </span>
                </div>
              </div>
              <div className="text-right flex-shrink-0">
                <span className="font-bold text-slate-900 dark:text-white block">{zone.percent.toFixed(1)}%</span>
                <span className="text-xs text-slate-500 dark:text-slate-400 block">{formatSecondsMmSs(zone.seconds)}</span>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function ZeppStrengthBlock({ strength }: { strength: ZeppStrengthSummary }) {
  if (!strength) return null
  const groups = Array.isArray(strength.exercise_groups) ? strength.exercise_groups : []
  const sets = Array.isArray(strength.sets) ? strength.sets : []
  if (!groups.length && !sets.length) return null

  return (
    <div className="mb-4 rounded-radius-md border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 p-3.5 shadow-2xs space-y-3">
      <div className="flex items-center justify-between gap-2 flex-wrap border-b border-slate-200 dark:border-slate-800 pb-2">
        <h5 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider">
          Musculação Estruturada (Zepp)
        </h5>
        <div className="flex items-center gap-3 text-xs text-slate-600 dark:text-slate-300 flex-wrap">
          <span><strong>{strength.total_sets}</strong> séries</span>
          <span><strong>{strength.total_reps}</strong> reps</span>
          {strength.total_volume_kg != null && strength.total_volume_kg > 0 && (
            <span className="font-bold text-purple-700 dark:text-purple-300">{formatVolume(strength.total_volume_kg)} volume</span>
          )}
          {strength.rest_seconds != null && strength.rest_seconds > 0 && (
            <span>Descanso {formatSecondsMmSs(strength.rest_seconds)}</span>
          )}
        </div>
      </div>

      {groups.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {groups.map((grp, idx) => (
            <div
              key={`${grp.action_code}-${idx}`}
              className="rounded-radius-sm bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800/70 p-2.5 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-slate-900 dark:text-white truncate"><span>{grp.action_name_pt}</span>{grp.action_code != null && ` · #${grp.action_code}`}</span>
                {grp.muscle_group_pt && (
                  <span className="px-1.5 py-0.5 rounded-radius-sm bg-purple-50 dark:bg-purple-500/15 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-500/30 font-semibold flex-shrink-0">
                    {grp.muscle_group_pt}
                  </span>
                )}
              </div>
              <div className="mt-1 flex items-center gap-3 text-slate-600 dark:text-slate-400 flex-wrap">
                <span>{grp.sets} {grp.sets === 1 ? 'série' : 'séries'} · {grp.total_reps} reps</span>
                {grp.volume_kg != null && grp.volume_kg > 0 && <span>Volume: {Math.round(grp.volume_kg)} kg</span>}
                {grp.max_weight_kg != null && grp.max_weight_kg > 0 && <span>Máx: {grp.max_weight_kg} kg</span>}
              </div>
            </div>
          ))}
        </div>
      )}

      {sets.length > 0 && (
        <details>
          <summary className="cursor-pointer text-xs font-semibold text-slate-700 dark:text-slate-300">
            Detalhamento por série ({sets.length})
          </summary>
          <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
            {sets.map((s) => (
              <div
                key={s.set_index}
                className="rounded-radius-sm bg-slate-50 dark:bg-slate-950/70 border border-slate-200/90 dark:border-slate-800/60 p-2 text-xs"
              >
                <div className="flex items-center justify-between gap-1 mb-0.5">
                  <span className="font-bold text-slate-700 dark:text-slate-300 truncate">
                    #{s.set_index} {s.action_name_pt || `Exercício #${s.action_code}`}
                  </span>
                </div>
                <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {s.weight_kg != null && s.weight_kg > 0 ? `${s.weight_kg} kg` : 'Peso Corpóreo'} · {s.reps} reps
                  </span>
                  {s.avg_hr != null && <span>{s.avg_hr} bpm</span>}
                </div>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  )
}

function findZeppNumber(node: unknown, aliases: readonly string[], depth = 0): number | null {
  if (depth > 6 || !node || typeof node !== 'object' || Array.isArray(node)) return null
  const values = node as Record<string, unknown>
  for (const [key, value] of Object.entries(values)) {
    const normalized = key.replace(/[^a-z0-9]/gi, '').toLowerCase()
    if (aliases.includes(normalized) && typeof value === 'number' && Number.isFinite(value)) return value
  }
  for (const value of Object.values(values)) {
    const found = findZeppNumber(value, aliases, depth + 1)
    if (found != null) return found
  }
  return null
}

const CURVE_LABELS: Record<string, { title: string; unit: string; color: string }> = {
  heart_rate: { title: 'Frequência cardíaca', unit: 'bpm', color: '#e11d48' },
  speed: { title: 'Velocidade', unit: 'm/s', color: '#0891b2' },
  cadence: { title: 'Cadência', unit: 'passos/min', color: '#7c3aed' },
  stride: { title: 'Passada', unit: 'cm', color: '#16a34a' },
  distance: { title: 'Distância acumulada', unit: 'm', color: '#d97706' },
}

function WorkoutCurve({ title, unit, color, points }: { title: string; unit: string; color: string; points: ZeppWorkoutPoint[] }) {
  const gaps = points.filter(point => !Number.isFinite(point.value)).map(point => Date.parse(point.timestamp))
  const valid = points.map((point) => ({ ...point, time: Date.parse(point.timestamp) }))
    .filter((point) => Number.isFinite(point.time) && Number.isFinite(point.value))
    .sort((a, b) => a.time - b.time)
  if (!valid.length) return null
  const values = valid.map((point) => point.value)
  const minimum = Math.min(...valid.map((point) => point.min ?? point.value))
  const maximum = Math.max(...valid.map((point) => point.max ?? point.value))
  const first = valid[0].time
  const last = valid[valid.length - 1].time
  const yFor = (value: number) => maximum === minimum ? 50 : 94 - ((value - minimum) / (maximum - minimum)) * 84
  const xFor = (time: number) => last === first ? 50 : ((time - first) / (last - first)) * 100
  const segments: string[] = []
  let segment: string[] = []
  valid.forEach((point, index) => {
    if (index > 0 && (point.time - valid[index - 1].time > 120_000 || gaps.some(time => time > valid[index - 1].time && time < point.time))) {
      if (segment.length) segments.push(segment.join(' '))
      segment = []
    }
    segment.push(`${xFor(point.time)},${yFor(point.value)}`)
  })
  if (segment.length) segments.push(segment.join(' '))
  const mean = values.reduce((total, value) => total + value, 0) / values.length
  return <article className="rounded-radius-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900/60 p-3 min-w-0">
    <h5 className="text-xs font-semibold text-slate-800 dark:text-slate-200">{title}</h5>
    <svg role="img" aria-label={`${title}: ${valid.length} amostras`} viewBox="0 0 100 100" preserveAspectRatio="none" className="w-full h-20 mt-2">
      <line x1="0" x2="100" y1="94" y2="94" stroke="currentColor" opacity="0.15" vectorEffect="non-scaling-stroke" />
      {valid.filter((point) => point.min != null && point.max != null).map((point) => <line key={`range-${point.timestamp}`} x1={xFor(point.time)} x2={xFor(point.time)} y1={yFor(point.min!)} y2={yFor(point.max!)} stroke={color} opacity="0.35" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />)}
      {valid.map(point => <circle key={point.timestamp} cx={xFor(point.time)} cy={yFor(point.value)} r="1" fill={color} />)}
      {segments.map((segmentPoints, index) => <polyline key={`${title}-${index}`} points={segmentPoints} fill="none" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />)}
    </svg>
    <p className="text-xs text-slate-500 dark:text-slate-400">{minimum.toFixed(1)}–{maximum.toFixed(1)} {unit} · média {mean.toFixed(1)}</p>
  </article>
}

function WorkoutRoute({ route, dropped }: { route: ZeppWorkoutDecoded['route']; dropped: number }) {
  if (route.length < 2) return null
  const latitudes = route.map((point) => point.latitude)
  const longitudes = route.map((point) => point.longitude)
  const minLat = Math.min(...latitudes), maxLat = Math.max(...latitudes)
  const minLon = Math.min(...longitudes), maxLon = Math.max(...longitudes)
  const points = route.map((point) => `${((point.longitude - minLon) / (maxLon - minLon || 1)) * 96 + 2},${98 - ((point.latitude - minLat) / (maxLat - minLat || 1)) * 96}`).join(' ')
  const routeStart = points.split(' ')[0].split(',')
  const routeEnd = points.split(' ')[points.split(' ').length - 1].split(',')
  return <div className="rounded-radius-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900/60 p-3">
    <h5 className="text-xs font-semibold text-slate-800 dark:text-slate-200">Percurso registrado</h5>
    <svg role="img" aria-label={`Percurso do treino com ${route.length} pontos`} viewBox="0 0 100 100" className="w-full h-44 mt-2 rounded-radius-sm bg-slate-50 dark:bg-slate-800/60">
      <polyline points={points} fill="none" stroke="#0891b2" strokeWidth="2.5" vectorEffect="non-scaling-stroke" />
      <circle cx={routeStart[0]} cy={routeStart[1]} r="2.5" fill="#16a34a" />
      <circle cx={routeEnd[0]} cy={routeEnd[1]} r="2.5" fill="#e11d48" />
    </svg>
    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Exibição local sem serviço externo de mapas.{dropped ? ` ${dropped} ponto(s) foram descartados por dados inválidos.` : ''}</p>
  </div>
}

function ZeppWorkoutDetail({
  decoded,
  status,
  hideRawStrengthSets = false,
}: {
  decoded?: ZeppWorkoutDecoded | null
  status?: string | null
  hideRawStrengthSets?: boolean
}) {
  if (!decoded) {
    if (hideRawStrengthSets) return null
    const message = status === 'pending' ? 'O detalhe do treino está na fila para nova tentativa.'
      : status === 'last_error' ? 'O Zepp retornou erro ao buscar este detalhe; a sincronização tentará novamente.'
        : 'Sem séries ou detalhes expandidos disponíveis para este treino.'
    return <p className="text-xs text-slate-500 dark:text-slate-400">{message}</p>
  }
  const curves = Object.entries(decoded.series || {}).flatMap(([key, series]) => {
    const definition = CURVE_LABELS[key]
    return definition && series.points?.length ? [{ ...definition, points: series.points }] : []
  })
  const showStrength = !hideRawStrengthSets && !!decoded.strength_sets?.length
  const formatLapDuration = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`
  return <div className="space-y-3">
    {curves.length > 0 && <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
      {curves.map((curve) => <WorkoutCurve key={curve.title} {...curve} />)}
    </div>}
    <WorkoutRoute route={decoded.route || []} dropped={decoded.route_dropped_points || 0} />
    {!!decoded.laps?.length && <div className="overflow-x-auto rounded-radius-md border border-slate-200 dark:border-slate-700">
      <table className="w-full text-xs text-left"><caption className="sr-only">Voltas registradas pelo Zepp</caption>
        <thead className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300"><tr><th className="p-2">Volta</th><th className="p-2">Distância</th><th className="p-2">Duração</th><th className="p-2">FC média</th></tr></thead>
        <tbody>{decoded.laps.map((lap) => <tr key={lap.index} className="border-t border-slate-200 dark:border-slate-700"><td className="p-2">{lap.index}</td><td className="p-2">{lap.distance_m.toFixed(0)} m</td><td className="p-2">{formatLapDuration(lap.duration_seconds)}</td><td className="p-2">{lap.avg_hr ? `${lap.avg_hr} bpm` : '—'}</td></tr>)}</tbody>
      </table>
    </div>}
    {showStrength && <div className="space-y-2">
      <h5 className="text-xs font-semibold text-slate-800 dark:text-slate-200">Séries de força ({decoded.strength_sets.length})</h5>
      {decoded.strength_sets.map((set) => <div key={set.set_index} className="flex flex-wrap gap-x-3 rounded-radius-sm border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900/60 px-3 py-2 text-xs text-slate-700 dark:text-slate-300">
        <span>Série {set.set_index}</span><span>{set.action_name_pt || `Exercício #${set.action_code}`}</span><span>{set.reps} repetições</span>
        {set.weight_kg != null && <span>{set.weight_kg} kg</span>}{set.avg_hr != null && <span>{set.avg_hr} bpm</span>}
      </div>)}
    </div>}
    {!curves.length && decoded.route.length < 2 && !decoded.laps.length && !showStrength && !hideRawStrengthSets && <p className="text-xs text-slate-500 dark:text-slate-400">O detalhe foi recebido, mas não contém séries, percurso, voltas ou séries de força reconhecíveis.</p>}
  </div>
}

const getSetTypeBadge = (type?: string) => {
  switch ((type || '').toLowerCase()) {
    case 'warmup':
      return (
        <span className="text-xs uppercase font-bold px-1.5 py-0.5 rounded bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-400 border border-amber-200 dark:border-amber-500/30">
          Aquecimento
        </span>
      )
    case 'drop_set':
      return (
        <span className="text-xs uppercase font-bold px-1.5 py-0.5 rounded bg-purple-50 dark:bg-purple-500/15 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-500/30">
          Drop Set
        </span>
      )
    case 'failure':
      return (
        <span className="text-xs uppercase font-bold px-1.5 py-0.5 rounded bg-rose-50 dark:bg-rose-500/15 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-500/30">
          Falha
        </span>
      )
    default:
      return (
        <span className="text-xs uppercase font-semibold px-1.5 py-0.5 rounded bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-500/30">
          Normal
        </span>
      )
  }
}

export const WorkoutSessionCard: React.FC<WorkoutSessionCardProps> = ({
  workout,
  isExpanded,
  details,
  isLoadingDetails,
  onToggleExpand,
  onOpenExerciseMedia,
}) => {
  const isHevy = workout.source?.toLowerCase() === 'hevy'
  const exercises: WorkoutExercise[] = Array.isArray(details.exercises) ? details.exercises : []
  const zeppExtraMetrics = ZEPP_DETAIL_METRICS.flatMap((metric) => {
    const value = findZeppNumber(details.zepp_summary, metric.aliases) ?? findZeppNumber(details.zepp_detail, metric.aliases)
    return value == null ? [] : [{ ...metric, value }]
  })
  const resolvedAerobicTe =
    findZeppNumber(details.zepp_summary, ['aerobictrainingeffect']) ??
    findZeppNumber(workout.zepp_summary, ['aerobictrainingeffect']) ??
    (workout.training_effect != null && workout.training_effect > 0 ? workout.training_effect / 10 : null)

  return (
    <div className="bg-white dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700/80 rounded-radius-xl overflow-hidden shadow-xs hover:shadow-md transition-all duration-200">
      {/* Header do Card (Clicável) */}
      {/* ds-exception: DSX-015 */}
      <button
        type="button"
        onClick={() => onToggleExpand(workout.id)}
        aria-expanded={isExpanded}
        aria-label={`${isExpanded ? 'Recolher' : 'Expandir'} detalhes do treino ${workout.title || workout.category}`}
        className="w-full text-left p-4 cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-50/80 dark:hover:bg-slate-800/30 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-500"
      >
        <div className="flex items-center gap-3.5">
          {/* Badge de Ícone da Fonte */}
          <div
            className={`p-2.5 rounded-radius-lg border flex-shrink-0 ${
              isHevy
                ? 'bg-purple-50 dark:bg-purple-500/10 border-purple-200 dark:border-purple-500/30 text-purple-600 dark:text-purple-400'
                : 'bg-emerald-50 dark:bg-emerald-500/10 border-emerald-200 dark:border-emerald-500/30 text-emerald-600 dark:text-emerald-400'
            }`}
          >
            {isHevy ? (
              <Dumbbell className="h-5 w-5" aria-hidden="true" />
            ) : (
              <Activity className="h-5 w-5" aria-hidden="true" />
            )}
          </div>

          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-bold text-slate-900 dark:text-white text-base">
                {workout.title || workout.category}
              </span>
              <span
                className={`text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded-radius-full border ${
                  isHevy
                    ? 'bg-purple-50 dark:bg-purple-500/10 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-500/20'
                    : 'bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-500/20'
                }`}
              >
                {workout.source || 'Origem não informada'}
              </span>
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 flex items-center gap-2">
              <span>{formatDate(workout.workout_date)}</span>
              {workout.workout_time && workout.workout_time !== '00:00' && (
                <>
                  <span>•</span>
                  <span>{workout.workout_time}</span>
                </>
              )}
              <span>•</span>
              <span>{workout.activity_type || workout.category}</span>
            </div>
          </div>
        </div>

        {/* Resumo da Sessão (unificado para Hevy e Zepp) */}
        <div className="flex items-center gap-4 text-right">
          <div className="flex items-center flex-wrap justify-end gap-3 text-xs">
            {workout.volume_kg != null && workout.volume_kg > 0 ? (
              <div className="text-right">
                <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400 block">Volume</span>
                <span className="font-black text-purple-700 dark:text-purple-300">{formatVolume(workout.volume_kg)}</span>
              </div>
            ) : null}

            {workout.sets_count != null ? (
              <div className="text-right">
                <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400 block">Séries</span>
                <span className="font-bold text-slate-800 dark:text-slate-200">{workout.sets_count}</span>
              </div>
            ) : null}

            {!isHevy && workout.calories > 0 && (
              <div className="text-right">
                <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400 block">Calorias</span>
                <span className="font-bold text-amber-600 dark:text-amber-300">{workout.calories} kcal</span>
              </div>
            )}

            {workout.distance_km > 0 && (
              <div className="text-right">
                <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400 block">Distância</span>
                <span className="font-bold text-cyan-600 dark:text-cyan-300">{workout.distance_km.toFixed(2)} km</span>
              </div>
            )}

            {resolvedAerobicTe != null && resolvedAerobicTe > 0 && (
              <div className="text-right">
                <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400 block">TE</span>
                <span className="font-bold text-cyan-700 dark:text-cyan-300">{resolvedAerobicTe.toFixed(1)}</span>
              </div>
            )}

            <div className="text-right">
              <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400 block">Duração</span>
              <span className="font-bold text-slate-800 dark:text-slate-200">{formatDuration(workout.duration_min)}</span>
            </div>
          </div>

          {/* Chevron */}
          <div className="text-slate-400 dark:text-slate-500 hover:text-slate-700 dark:hover:text-white p-1">
            {isExpanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
          </div>
        </div>
      </button>

      {/* Conteúdo Expansível */}
      {isExpanded && (
        <div className="border-t border-slate-200 dark:border-slate-800/80 bg-slate-50/70 dark:bg-slate-950/60 p-4 sm:p-5">
          {isLoadingDetails ? (
            <div className="py-6 text-center text-xs text-slate-500 dark:text-slate-400">
              <RefreshCw className="h-4 w-4 animate-spin mx-auto mb-2 text-purple-600 dark:text-purple-400" />
              Carregando detalhes dos exercícios...
            </div>
          ) : isHevy && exercises.length > 0 ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between text-xs font-bold text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800 pb-2">
                <span>EXERCÍCIOS REALIZADOS ({exercises.length})</span>
                <span>{workout.sets_count ?? '—'} SÉRIES TOTAIS</span>
              </div>

              <div className="grid grid-cols-1 gap-3">
                {exercises.map((ex, exIdx) => (
                  <div
                    key={ex.id || exIdx}
                    className="bg-white dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800/80 rounded-radius-lg p-3.5 shadow-2xs"
                  >
                    <div className="flex items-center justify-between gap-3 mb-2.5">
                      <div className="flex items-center gap-3 min-w-0">
                        {/* Miniatura do Exercício com Trigger para Modal do GIF */}
                        {/* ds-exception: DSX-016 */}
                        <button
                          type="button"
                          onClick={() => onOpenExerciseMedia(ex.title, ex.media || null, workout.id, exIdx)}
                          className="relative w-11 h-11 rounded-radius-lg bg-slate-100 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 overflow-hidden flex-shrink-0 cursor-pointer group shadow-2xs hover:border-purple-400 dark:hover:border-purple-500/60 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-500 text-left"
                          title="Clique para ver animação e execução"
                          aria-label={`Ver animação e execução de ${ex.title}`}
                        >
                          {ex.media?.image_url ? (
                            <img
                              src={ex.media.image_url}
                              alt={ex.title}
                              className="w-full h-full object-cover group-hover:scale-110 transition duration-300"
                              loading="lazy"
                            />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center text-slate-400">
                              <Dumbbell className="h-5 w-5" aria-hidden="true" />
                            </div>
                          )}
                          <div className="absolute inset-0 bg-slate-900/40 opacity-0 group-hover:opacity-100 transition flex items-center justify-center">
                            <Play className="h-3.5 w-3.5 text-white fill-current" aria-hidden="true" />
                          </div>
                        </button>

                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="text-xs text-purple-600 dark:text-purple-400 font-mono font-bold">#{exIdx + 1}</span>
                            <h4
                              onClick={() => onOpenExerciseMedia(ex.title, ex.media || null, workout.id, exIdx)}
                              className="text-sm font-bold text-slate-900 dark:text-white hover:text-purple-600 dark:hover:text-purple-400 transition cursor-pointer truncate"
                            >
                              {ex.title}
                            </h4>
                          </div>
                          {ex.exercise_template_id && <p className="text-xs text-content-secondary [overflow-wrap:anywhere]">Exercício · #{ex.exercise_template_id}</p>}
                          {ex.media && (
                            <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                              <span className="text-xs text-slate-500 dark:text-slate-400 capitalize truncate max-w-[150px]">
                                {ex.media.name} {ex.media.catalog_id && `· #${ex.media.catalog_id}`}
                              </span>
                              {ex.media.target_pt && (
                                <span className="text-xs font-bold px-1.5 py-0.5 rounded-radius-sm bg-purple-50 dark:bg-purple-500/15 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-500/30">
                                  {ex.media.target_pt}
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="flex items-center gap-2 flex-shrink-0">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => onOpenExerciseMedia(ex.title, ex.media || null, workout.id, exIdx)}
                          leftIcon={Play}
                          title="Ver execução em GIF animado"
                          aria-label={`Ver GIF animado de ${ex.title}`}
                          className="min-h-0 h-auto py-1 px-2.5 text-xs font-bold"
                        >
                          Ver GIF
                        </Button>
                        {ex.notes && (
                          <span className="text-xs text-slate-500 dark:text-slate-400 italic hidden sm:inline">“{ex.notes}”</span>
                        )}
                      </div>
                    </div>

                    {/* Tabela de Séries */}
                    {Array.isArray(ex.sets) && ex.sets.length > 0 ? (
                      <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2 mt-2">
                        {ex.sets.map((set, sIdx) => (
                          <div
                            key={set.id || sIdx}
                            className="bg-slate-50 dark:bg-slate-950/70 border border-slate-200/90 dark:border-slate-800/60 rounded-radius-md p-2 text-xs flex flex-col justify-between shadow-2xs"
                          >
                            <div className="flex items-center justify-between mb-1">
                              <span className="text-xs text-slate-500 dark:text-slate-400 font-bold uppercase">Série {sIdx + 1}</span>
                              {getSetTypeBadge(set.set_type)}
                            </div>
                            <div className="font-black text-slate-900 dark:text-white text-sm">
                              {set.weight_kg > 0 ? `${set.weight_kg} kg` : 'Peso Corpóreo'}
                            </div>
                            <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center justify-between mt-1">
                              <span className="font-semibold text-slate-700 dark:text-slate-300">{set.reps} reps</span>
                              {set.rpe && (
                                <span className="text-amber-600 dark:text-amber-400 text-xs font-bold">RPE {set.rpe}</span>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400 dark:text-slate-500 italic">Sem séries registradas para este exercício.</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            /* Detalhes Zepp / Cardio */
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              {workout.avg_hr && workout.avg_hr > 0 ? (
                <div className="p-3 bg-white dark:bg-slate-900/60 rounded-radius-lg border border-slate-200 dark:border-slate-800 shadow-2xs">
                  <span className="text-slate-500 dark:text-slate-400 block mb-1 font-medium">FC Média</span>
                  <span className="text-sm font-bold text-slate-900 dark:text-white">{workout.avg_hr} bpm</span>
                </div>
              ) : null}
              {workout.max_hr && workout.max_hr > 0 ? (
                <div className="p-3 bg-white dark:bg-slate-900/60 rounded-radius-lg border border-slate-200 dark:border-slate-800 shadow-2xs">
                  <span className="text-slate-500 dark:text-slate-400 block mb-1 font-medium">FC Máxima</span>
                  <span className="text-sm font-bold text-rose-600 dark:text-rose-400">{workout.max_hr} bpm</span>
                </div>
              ) : null}
              {resolvedAerobicTe != null && resolvedAerobicTe > 0 ? (
                <div className="p-3 bg-white dark:bg-slate-900/60 rounded-radius-lg border border-slate-200 dark:border-slate-800 shadow-2xs">
                  <span className="text-slate-500 dark:text-slate-400 block mb-1 font-medium">TE Aeróbico</span>
                  <span className="text-sm font-bold text-cyan-600 dark:text-cyan-400">{resolvedAerobicTe.toFixed(1)}</span>
                </div>
              ) : null}
              {workout.steps && workout.steps > 0 ? (
                <div className="p-3 bg-white dark:bg-slate-900/60 rounded-radius-lg border border-slate-200 dark:border-slate-800 shadow-2xs">
                  <span className="text-slate-500 dark:text-slate-400 block mb-1 font-medium">Passos da Sessão</span>
                  <span className="text-sm font-bold text-slate-900 dark:text-white">{workout.steps.toLocaleString('pt-BR')}</span>
                </div>
              ) : null}
              {workout.device && (
                <div className="p-3 bg-white dark:bg-slate-900/60 rounded-radius-lg border border-slate-200 dark:border-slate-800 shadow-2xs">
                  <span className="text-slate-500 dark:text-slate-400 block mb-1 font-medium">Dispositivo</span>
                  <span className="text-sm font-semibold text-slate-700 dark:text-slate-300">{workout.device}</span>
                </div>
              )}
              {workout.city && (
                <div className="p-3 bg-white dark:bg-slate-900/60 rounded-radius-lg border border-slate-200 dark:border-slate-800 shadow-2xs">
                  <span className="text-slate-500 dark:text-slate-400 block mb-1 font-medium">Localização</span>
                  <span className="text-sm font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5 text-slate-400 dark:text-slate-500" aria-hidden="true" />
                    {workout.city}
                  </span>
                </div>
              )}
            </div>
          )}
          {!isHevy && (
            <section className="mt-4 border-t border-slate-200 dark:border-slate-800 pt-4" aria-label="Detalhes adicionais do treino Zepp">
              <h4 className="text-xs font-bold text-slate-700 dark:text-slate-300 mb-2">Detalhes adicionais do Zepp</h4>
              {details.zepp_heart_zones && <ZeppHeartZonesBlock summary={details.zepp_heart_zones} />}
              {details.zepp_strength && <ZeppStrengthBlock strength={details.zepp_strength} />}
              {zeppExtraMetrics.length ? (
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {zeppExtraMetrics.map((metric) => <div key={metric.label} className="rounded-radius-sm bg-white dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 p-3">
                    <span className="block text-xs text-slate-500 dark:text-slate-400">{metric.label}</span>
                    <span className="font-semibold text-slate-900 dark:text-white">{metric.format ? metric.format(metric.value) : `${metric.value}${metric.unit}`}</span>
                  </div>)}
                </div>
              ) : details.zepp_detail && !details.zepp_heart_zones && !details.zepp_strength ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">O detalhe foi recebido, mas ainda não contém campos adicionais reconhecidos pelo painel.</p>
              ) : !details.zepp_heart_zones && !details.zepp_strength ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">Detalhes adicionais indisponíveis para este treino.</p>
              ) : null}
              <div className="mt-3">
                <ZeppWorkoutDetail
                  decoded={details.zepp_detail_decoded}
                  status={details.zepp_detail_status}
                  hideRawStrengthSets={Boolean(details.zepp_strength)}
                />
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  )
}
