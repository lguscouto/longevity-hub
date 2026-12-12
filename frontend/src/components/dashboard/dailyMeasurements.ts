export type MeasurementRow = { label: string; value: string | null; source?: string | null }

export function displayMeasurement(value: unknown, unit = ''): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)}${unit ? ` ${unit}` : ''}`
}

export function metricSource(metric: Record<string, unknown> | null, metricKey: string): string | null {
  const provenance = metric?.metric_provenance
  if (!provenance || typeof provenance !== 'object') return null
  const item = (provenance as Record<string, unknown>)[metricKey]
  if (!item || typeof item !== 'object') return null
  const source = (item as Record<string, unknown>).source
  return typeof source === 'string' && source.trim() ? source : null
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
