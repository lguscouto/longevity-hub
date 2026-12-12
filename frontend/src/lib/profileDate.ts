const DEFAULT_PROFILE_TIMEZONE = 'America/Sao_Paulo'

export function profileDateFormatter(timeZone: unknown, options: Intl.DateTimeFormatOptions) {
  try {
    return new Intl.DateTimeFormat('pt-BR', { ...options, timeZone: String(timeZone || DEFAULT_PROFILE_TIMEZONE) })
  } catch {
    return new Intl.DateTimeFormat('pt-BR', { ...options, timeZone: DEFAULT_PROFILE_TIMEZONE })
  }
}

export function profileDateKey(timeZone: unknown, instant = new Date()): string {
  const parts = profileDateFormatter(timeZone, { year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(instant)
  return ['year', 'month', 'day'].map(type => parts.find(part => part.type === type)?.value).join('-')
}

export function shiftCivilDate(day: string, offset: number): string {
  const date = new Date(`${day}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + offset)
  return date.toISOString().slice(0, 10)
}
