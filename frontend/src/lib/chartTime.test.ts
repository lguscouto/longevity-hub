import { describe, expect, it } from 'vitest'
import { calendarWindow, dailyPath, dayIndex, daySlots } from './chartTime'

describe('Tempo civil dos gráficos', () => {
  const sample = (day: string, value: number | null) => ({ date_ref: '2026-03-' + day, value })
  it('rejeita datas inexistentes e preserva ponto único e zero', () => {
    expect(dayIndex('2026-02-30')).toBeNaN()
    expect(dailyPath([], Number)).toBe('')
    expect(dailyPath([sample('01', 0)], Number)).toBe('M50,0h0')
  })
  it('não liga ausências explícitas nem dias omitidos', () => {
    const rows = [sample('01', 0), sample('02', null), sample('03', 2), sample('05', 99999), sample('06', 1)]
    expect(dailyPath(rows, Number)).toBe('M0,0h0M40,2h0M80,99999h0L100,1')
    expect(daySlots(rows).center('2026-03-03')).toBeCloseTo(100 * 2.5 / 6)
  })
  it.each([7, 30, 90])('limita a %i dias corridos mesmo com falhas', days => {
    const rows = [0, days - 1, days].map(i => ({ date_ref: new Date(Date.UTC(2026, 4, 1-i)).toISOString().slice(0,10) }))
    expect(calendarWindow(rows, days)).toEqual([rows[1], rows[0]])
  })
})
