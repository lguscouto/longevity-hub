import { Activity, HeartPulse, Scale, Wind } from 'lucide-react'
import type { LabResult } from '../labs/labMarkers'
import { displayMeasurement as display, metricSource, pressureRows } from './dailyMeasurements'

type Row = { label: string; value: string | null; date?: string | null; source?: string | null }
type Pillar = { id: string; title: string; icon: typeof Activity; rows: Row[] }

function latestLab(labs: LabResult[], keys: string[]): LabResult | undefined {
  return labs
    .filter(item => keys.includes(item.metric_key) && Number.isFinite(item.value))
    .sort((a, b) => String(b.collected_at).localeCompare(String(a.collected_at)))[0]
}

function makeRow(label: string, value: string | null, date?: string | null, source?: string | null): Row {
  return { label, value, date, source }
}

export function HealthPillars({
  metric,
  selectedDate,
  labs,
  cgmSummary,
}: {
  metric: Record<string, unknown> | null
  selectedDate: string
  labs: LabResult[]
  cgmSummary: Record<string, unknown> | null
}) {
  const hba1c = latestLab(labs, ['hba1c'])
  const triglycerides = latestLab(labs, ['triglycerides'])
  const waist = display(metric?.waist_cm, 'cm')
  const bodyFat = display(metric?.body_fat_pct, '%')
  const weight = display(metric?.weight_kg, 'kg')
  const glucose = display(cgmSummary?.mean_glucose, 'mg/dL')
  const pillars: Pillar[] = [
    {
      id: 'recovery', title: 'Recuperação', icon: HeartPulse,
      rows: [
        makeRow('Sono', display(metric?.sleep_minutes, 'min'), selectedDate, metricSource(metric, 'sleep_minutes')),
        makeRow('VFC · RMSSD', display(metric?.hrv_ms, 'ms'), selectedDate, metricSource(metric, 'hrv_ms')),
        makeRow('FC de repouso', display(metric?.rhr_bpm, 'bpm'), selectedDate, metricSource(metric, 'rhr_bpm')),
        makeRow('Carga de treino', display(metric?.training_load_daily), selectedDate, metricSource(metric, 'training_load_daily')),
      ],
    },
    {
      id: 'cardiovascular', title: 'Saúde cardiovascular', icon: Activity,
      rows: [
        makeRow('VO₂ máximo', display(metric?.vo2_max, 'mL/kg/min'), String(metric?.vo2_max_measured_at ?? selectedDate), metricSource(metric, 'vo2_max')),
        ...pressureRows(metric).map(row => ({ ...row, date: selectedDate })),
        makeRow('Passos', display(metric?.steps, 'passos'), selectedDate, metricSource(metric, 'steps')),
        makeRow('SpO₂', display(metric?.spo2_avg_pct, '%'), selectedDate, metricSource(metric, 'spo2_avg_pct')),
      ],
    },
    {
      id: 'metabolic', title: 'Saúde metabólica', icon: Wind,
      rows: [
        makeRow('Glicose média · CGM', glucose, String(cgmSummary?.date_ref ?? ''), 'CGM'),
        makeRow('Hemoglobina glicada', hba1c ? display(hba1c.value, hba1c.unit) : null, hba1c?.collected_at, hba1c?.record_origin),
        makeRow('Triglicerídeos', triglycerides ? display(triglycerides.value, triglycerides.unit) : null, triglycerides?.collected_at, triglycerides?.record_origin),
      ],
    },
    {
      id: 'composition', title: 'Composição corporal', icon: Scale,
      rows: [
        makeRow('Peso', weight, selectedDate, metricSource(metric, 'weight_kg')),
        makeRow('Gordura corporal', bodyFat, selectedDate, metricSource(metric, 'body_fat_pct')),
        makeRow('Circunferência abdominal', waist, selectedDate, metricSource(metric, 'waist_cm')),
        ...(metric?.grip_strength_kg != null
          ? [makeRow('Força de preensão', display(metric.grip_strength_kg, 'kg'), selectedDate, metricSource(metric, 'grip_strength_kg'))]
          : []),
      ],
    },
  ]

  return (
    <section className="space-y-3" aria-label="Pilares da saúde">
      <header>
        <h3 className="text-lg font-bold text-slate-950 dark:text-white">Pilares da saúde</h3>
        <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">Organização dos registros disponíveis. Os pilares não recebem nota geral nem interpretação clínica.</p>
      </header>
      <div className="grid gap-3 xl:grid-cols-2">
        {pillars.map(pillar => {
          const Icon = pillar.icon
          const available = pillar.rows.filter(row => row.value != null)
          return (
            <article key={pillar.id} className="surface-card rounded-radius-lg border border-slate-200 p-4 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Icon aria-hidden="true" className="h-4 w-4 text-emerald-700 dark:text-emerald-400" />
                <h4 className="font-semibold text-slate-900 dark:text-slate-100">{pillar.title}</h4>
                <span className="ml-auto text-xs text-slate-500 dark:text-slate-400">{available.length}/{pillar.rows.length} registros</span>
              </div>
              <dl className="mt-3 divide-y divide-slate-100 dark:divide-slate-800">
                {pillar.rows.map(row => (
                  <div key={row.label} className="grid min-h-12 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 py-2">
                    <dt className="text-sm text-slate-600 dark:text-slate-400">{row.label}</dt>
                    <dd className="text-right text-sm font-semibold tabular-nums text-slate-900 dark:text-slate-100">{row.value ?? 'Sem registro'}</dd>
                    <span className="col-span-2 text-xs text-slate-500 dark:text-slate-500">{row.date || 'Data não informada'}{row.source ? ` · ${row.source}` : ''}</span>
                  </div>
                ))}
              </dl>
            </article>
          )
        })}
      </div>
    </section>
  )
}
