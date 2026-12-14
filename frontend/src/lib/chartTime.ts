const DAY = 86400000

export function dayIndex(date: string) {
  const stamp = Date.parse(date + 'T00:00:00Z')
  return Number.isFinite(stamp) && new Date(stamp).toISOString().slice(0, 10) === date ? stamp / DAY : NaN
}

export function calendarWindow<T extends { date_ref: string }>(rows: T[], days: number) {
  const sorted = rows.filter(row => Number.isFinite(dayIndex(row.date_ref)))
    .sort((a, b) => a.date_ref.localeCompare(b.date_ref))
  if (!sorted.length) return sorted
  const end = dayIndex(sorted[sorted.length - 1].date_ref)
  return sorted.filter(row => end - dayIndex(row.date_ref) < days)
}

export function daySlots(rows: { date_ref: string }[]) {
  const start = rows.length ? dayIndex(rows[0].date_ref) : 0
  const count = rows.length ? dayIndex(rows[rows.length - 1].date_ref) - start + 1 : 1
  return {
    width: 100 / count,
    center: (date: string) => (dayIndex(date) - start + 0.5) * 100 / count,
  }
}

// A zero-length segment with round caps keeps isolated observations visible.
export function dailyPath(rows: { date_ref: string; value: number | null }[], y: (v: number) => number, bars = false) {
  const points = calendarWindow(rows, Infinity)
  if (!points.length) return ''
  const start = dayIndex(points[0].date_ref)
  const span = dayIndex(points[points.length - 1].date_ref) - start
  const slots = daySlots(points)
  let previous = NaN
  return points.map(({ date_ref, value }) => {
    if (value == null || !Number.isFinite(value)) { previous = NaN; return '' }
    const day = dayIndex(date_ref)
    const x = bars ? slots.center(date_ref) * 10 : span ? (day - start) * 100 / span : 50
    const position = x + ',' + y(value)
    const command = day === previous + 1 ? 'L' + position : 'M' + position + 'h0'
    previous = day
    return command
  }).join('')
}
