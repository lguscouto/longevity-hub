import { dayIndex } from '../../lib/chartTime'

export type MeasurementRow = { label: string; value: string | null; source?: string | null }

export type DatedMeasurement = {
  date_ref: string
  value: number
  source: string | null
}

export function displayMeasurement(value: unknown, unit = ''): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)}${unit ? ` ${unit}` : ''}`
}

export function formatDurationCompact(value: unknown): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return null
  const minutes = Math.round(value)
  return `${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, '0')}`
}

export function formatStageDuration(value: unknown): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return null
  const minutes = Math.round(value)
  if (minutes < 60) return `${minutes}m`
  return `${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, '0')}`
}

export function formatShortDatePtBr(dateRef: string, referenceDate?: string): string {
  const day = dateRef.slice(8, 10)
  const month = dateRef.slice(5, 7)
  const year = dateRef.slice(0, 4)
  if (referenceDate && referenceDate.slice(0, 4) !== year) return `${day}/${month}/${year}`
  return `${day}/${month}`
}

export function formatFullDatePtBr(dateRef: string): string {
  if (!/^\d{4}-\d{2}-\d{2}/.test(dateRef)) return dateRef
  return `${dateRef.slice(8, 10)}/${dateRef.slice(5, 7)}/${dateRef.slice(0, 4)}`
}

export function metricSource(metric: Record<string, unknown> | null, metricKey: string): string | null {
  const provenance = metric?.metric_provenance
  if (!provenance || typeof provenance !== 'object') return null
  const item = (provenance as Record<string, unknown>)[metricKey]
  if (!item || typeof item !== 'object') return null
  const source = (item as Record<string, unknown>).source
  return typeof source === 'string' && source.trim() ? source : null
}

export function latestValidMeasurement(
  measurements: (Record<string, unknown> & { date_ref: string })[],
  metricKey: string,
  cutoffDate: string,
  { positiveOnly = false }: { positiveOnly?: boolean } = {},
): DatedMeasurement | null {
  const hasCutoff = Number.isFinite(dayIndex(cutoffDate))
  let latest: DatedMeasurement | null = null
  for (const row of measurements) {
    const raw = row[metricKey]
    if (typeof raw !== 'number' || !Number.isFinite(raw)) continue
    if (positiveOnly && raw <= 0) continue
    if (typeof row.date_ref !== 'string' || !Number.isFinite(dayIndex(row.date_ref))) continue
    if (hasCutoff && row.date_ref > cutoffDate) continue
    if (!latest || row.date_ref > latest.date_ref) {
      latest = {
        date_ref: row.date_ref,
        value: raw,
        source: metricSource(row, metricKey) ?? (typeof row.source === 'string' ? row.source : null),
      }
    }
  }
  return latest
}

export function pressureRows(metric: Record<string, unknown> | null): MeasurementRow[] {
  const systolic = displayMeasurement(metric?.systolic_bp)
  const diastolic = displayMeasurement(metric?.diastolic_bp)
  const systolicSource = metricSource(metric, 'systolic_bp')
  if (metric?.blood_pressure_paired === true && systolic != null && diastolic != null) {
    return [{ label: 'Pressão arterial', value: `${systolic}/${diastolic} mmHg`, source: systolicSource }]
  }
  if (systolic == null && diastolic == null) return [{ label: 'Pressão arterial', value: null }]
  return [
    { label: 'Pressão sistólica', value: systolic == null ? null : `${systolic} mmHg`, source: systolicSource },
    { label: 'Pressão diastólica', value: diastolic == null ? null : `${diastolic} mmHg`, source: metricSource(metric, 'diastolic_bp') },
  ].filter(row => row.value != null)
}
