import type { WorkoutSession, WorkoutSet } from '../../types'
import type { ReadinessPayload } from '../dashboard/ReadinessPanel'
import { requestJson } from '../../lib/api'

export type Exercise = {
  title: string
  target: string | null
  muscle: string | null
  sets: Pick<WorkoutSet, 'weight_kg' | 'reps' | 'set_type'>[]
}
export type Session = Omit<WorkoutSession, 'exercises'> & {
  exercises: Exercise[]
}
export type Point = {
  date_ref: string
  value: number | null
  observed_value: number | null
}
export type Metric = {
  date_ref: string
  training_load_daily: number | null
  training_load_optimal_max: number | null
}
export type Sync = {
  sources?: Record<
    string,
    { status: string | null; last_success: string | null }
  >
}
export type Profile = { name?: string; avatar_url?: string; timezone?: string }
export const colors = [
  '#FF7847',
  '#559AF5',
  '#AB7CF5',
  '#65BCA5',
  '#e5bb63',
  '#dd8ca8',
]
export const groups = [
  'Corrida',
  'Ciclismo',
  'Treino Força',
  'Natação',
  'Caminhada',
  'Outros',
]
export const color = (category: string) =>
  colors[groups.indexOf(category)] ?? colors[5]
export const dateKey = (d: Date) => d.toISOString().slice(0, 10)
export const asDate = (d: string) => new Date(d + 'T12:00:00Z')
export function shift(d: string, days: number) {
  const date = asDate(d)
  date.setUTCDate(date.getUTCDate() + days)
  return dateKey(date)
}
export const monday = (d: string) =>
  shift(d, -((asDate(d).getUTCDay() + 6) % 7))
export const formatDate = (
  d: string,
  options: Intl.DateTimeFormatOptions = { day: '2-digit', month: 'short' },
) => asDate(d).toLocaleDateString('pt-BR', { ...options, timeZone: 'UTC' })
export const number = (n: number) =>
  n.toLocaleString('pt-BR', { maximumFractionDigits: 1 })
export function duration(minutes: number) {
  const total = Math.round(minutes)
  return (
    (total >= 60 ? Math.floor(total / 60) + 'h ' : '') + (total % 60) + 'min'
  )
}
export const title = (s: Session) => s.title || s.activity_type || s.category
export const periods = ['7 dias', '4 semanas', '12 semanas', '12 meses']
export function startDate(today: string, period: number) {
  if (period !== 3) return shift(today, 1 - [7, 28, 84][period])
  const day = asDate(today)
  day.setUTCFullYear(day.getUTCFullYear() - 1)
  return shift(dateKey(day), 1)
}
export function sessions(start: string, end: string, signal: AbortSignal) {
  return requestJson<Session[]>(
    '/api/workouts/athlete?start_date=' + start + '&end_date=' + end,
    { signal, cache: 'no-store' },
  )
}
export function overview(today: string, signal: AbortSignal) {
  const range = 'start_date=' + shift(today, -13) + '&end_date=' + today
  const options = { signal, cache: 'no-store' as const }
  const series = (metric: string) =>
    requestJson<{ points: Point[] }>(
      '/api/dashboard/series?metric=' + metric + '&' + range,
      options,
    )
  return Promise.all([
    requestJson<ReadinessPayload>(
      '/api/dashboard/day?date_ref=' + today,
      options,
    ),
    series('sleep_minutes'),
    series('readiness'),
    requestJson<Metric[]>('/api/metrics?' + range, options),
  ])
}
export type Muscle = {
  target: string
  name: string
  count: number
  volume: number
  last: string
  exercises: Set<string>
  history: Record<string, number>
}
export function muscles(rows: Session[]) {
  const byTarget = new Map<string, Muscle>()
  for (const row of rows)
    for (const exercise of row.exercises) {
      if (!exercise.sets.length) continue
      const target =
        exercise.muscle && exercise.target ? exercise.target : 'unmapped'
      const group = byTarget.get(target) ?? {
        target,
        name: exercise.muscle || 'Sem classificação',
        count: 0,
        volume: 0,
        last: row.workout_date,
        exercises: new Set<string>(),
        history: {},
      }
      group.exercises.add(exercise.title)
      group.count += exercise.sets.length
      group.history[row.workout_date] =
        (group.history[row.workout_date] ?? 0) + exercise.sets.length
      for (const set of exercise.sets) group.volume += set.weight_kg * set.reps
      byTarget.set(target, group)
    }
  return [...byTarget.values()].sort((a, b) => b.count - a.count)
}
export const totalMinutes = (rows: Session[]) =>
  rows.reduce((sum, s) => sum + s.duration_min, 0)
export function activityGroups(rows: Session[]) {
  return [...new Set(rows.map((s) => s.category))]
    .map((category) => {
      const items = rows.filter((s) => s.category === category)
      return {
        name: category,
        minutes: totalMinutes(items),
        count: items.length,
        fill: color(category),
      }
    })
    .sort((a, b) => b.minutes - a.minutes)
}
export function performance(rows: Session[], category: string) {
  const data = rows
    .filter(
      (s) => s.category === category && s.distance_km > 0 && s.duration_min > 0,
    )
    .reverse()
    .map((s) => ({
      session: s,
      date: formatDate(s.workout_date),
      hr: s.avg_hr,
      value:
        category === 'Corrida'
          ? s.duration_min / s.distance_km
          : (60 * s.distance_km) / s.duration_min,
      average: undefined as number | undefined,
    }))
  data.forEach((item, i) => {
    if (i >= 2)
      item.average = (item.value + data[i - 1].value + data[i - 2].value) / 3
  })
  return data
}
