import { Activity, FlaskConical, HeartPulse, Scale, Wind } from 'lucide-react'
import type { RecordsState } from '../../lib/useDashboardRecords'
import { normalizeLabMetricKey, type LabResult } from '../labs/labMarkers'
import {
  displayMeasurement as display,
  formatDurationCompact,
  formatFullDatePtBr,
  latestValidMeasurement,
  metricSource,
  pressureRows,
} from './dailyMeasurements'

type Row = { label: string; value: string | null; date?: string | null; source?: string | null; state?: RecordsState }
type Pillar = { id: string; title: string; icon: typeof Activity; rows: Row[] }

function latestLab(labs: LabResult[], key: string, cutoff: string): LabResult | undefined {
  return labs
    .filter(item => normalizeLabMetricKey(item.metric_key) === key && /^\d{4}-\d{2}-\d{2}/.test(item.collected_at) && item.collected_at.slice(0, 10) <= cutoff && Number.isFinite(item.value))
    .sort((a, b) => String(b.collected_at).localeCompare(String(a.collected_at)))[0]
}

function makeRow(label: string, value: string | null, date?: string | null, source?: string | null): Row {
  return { label, value, date, source }
}

function formatStateValue(value: string | null, state?: RecordsState, emptyLabel = 'Sem registro'): string {
  if (state === 'error') return 'Consulta indisponível'
  if (state === 'loading' || state === 'idle') return 'Consultando…'
  return value ?? emptyLabel
}

function HbA1cGauge({ value }: { value: number }) {
  // Referência clínica laboratorial ADA/SBD: <5,7% normal, 5,7–6,4% faixa intermediária, >=6,5% elevado.
  const min = 4.0
  const max = 8.0
  const pct = Math.max(2, Math.min(98, ((value - min) / (max - min)) * 100))
  return (
    <div
      className="fv-hba1c-gauge"
      role="img"
      aria-label={`Hemoglobina glicada em ${display(value, '%')}; referência clínica laboratorial abaixo de 5,7%, faixa intermediária de 5,7% a 6,4% e elevada a partir de 6,5%`}
    >
      <div className="fv-hba1c-track">
        <span className="fv-hba1c-zone is-normal" style={{ width: '42.5%' }} />
        <span className="fv-hba1c-zone is-borderline" style={{ width: '20%' }} />
        <span className="fv-hba1c-zone is-high" style={{ width: '37.5%' }} />
        <span className="fv-hba1c-marker" style={{ left: `${pct}%` }} aria-hidden="true" />
      </div>
      <div className="fv-hba1c-ticks" aria-hidden="true">
        <span>4%</span>
        <span style={{ left: '42.5%' }} className="fv-hba1c-tick-mid">5,7%</span>
        <span style={{ left: '62.5%' }} className="fv-hba1c-tick-mid">6,5%</span>
      </div>
      <p className="fv-hba1c-caption">Referência clínica laboratorial</p>
    </div>
  )
}

function PillarCoverageBar({ available, total }: { available: number; total: number }) {
  const ratio = total > 0 ? Math.min(100, Math.max(0, (available / total) * 100)) : 0
  return (
    <div
      className="fv-pillar-bar"
      role="progressbar"
      aria-label="Cobertura de registros do pilar"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={available}
    >
      <span style={{ width: `${ratio}%` }} />
    </div>
  )
}

export function HealthPillars({
  metric,
  selectedDate,
  labs,
  cgmSummary,
  measurements = [],
  formaViva = false,
  metricState = 'ready',
  historyState = metricState,
  labState = 'ready',
  cgmState = 'ready',
}: {
  metric: Record<string, unknown> | null
  selectedDate: string
  labs: LabResult[]
  metricState?: RecordsState
  historyState?: RecordsState
  labState?: RecordsState
  cgmState?: RecordsState
  cgmSummary: { date_ref: string; mean_glucose: number } | null
  measurements?: (Record<string, unknown> & { date_ref: string })[]
  formaViva?: boolean
}) {
  const hba1c = latestLab(labs, 'hba1c', selectedDate)
  const triglycerides = latestLab(labs, 'triglycerides', selectedDate)
  const glucose = cgmSummary?.date_ref === selectedDate ? display(cgmSummary.mean_glucose, 'mg/dL') : null

  const rawWeight = typeof metric?.weight_kg === 'number' && Number.isFinite(metric.weight_kg) && metric.weight_kg > 0 ? metric.weight_kg : null
  const fallbackWeight = rawWeight == null ? latestValidMeasurement(measurements, 'weight_kg', selectedDate, { positiveOnly: true }) : null
  const weightVal = rawWeight ?? fallbackWeight?.value ?? null
  const weightDate = rawWeight != null ? selectedDate : fallbackWeight?.date_ref ?? null
  const weightSource = rawWeight != null ? metricSource(metric, 'weight_kg') : fallbackWeight?.source ?? null
  const weightIsFallback = rawWeight == null && fallbackWeight != null && fallbackWeight.date_ref !== selectedDate

  const rawBodyFat = typeof metric?.body_fat_pct === 'number' && Number.isFinite(metric.body_fat_pct) && metric.body_fat_pct > 0 ? metric.body_fat_pct : null
  const fallbackBodyFat = rawBodyFat == null ? latestValidMeasurement(measurements, 'body_fat_pct', selectedDate, { positiveOnly: true }) : null
  const bodyFatVal = rawBodyFat ?? fallbackBodyFat?.value ?? null
  const bodyFatDate = rawBodyFat != null ? selectedDate : fallbackBodyFat?.date_ref ?? null
  const bodyFatSource = rawBodyFat != null ? metricSource(metric, 'body_fat_pct') : fallbackBodyFat?.source ?? null

  const rawWaist = typeof metric?.waist_cm === 'number' && Number.isFinite(metric.waist_cm) && metric.waist_cm > 0 ? metric.waist_cm : null
  const fallbackWaist = rawWaist == null ? latestValidMeasurement(measurements, 'waist_cm', selectedDate, { positiveOnly: true }) : null
  const waistVal = rawWaist ?? fallbackWaist?.value ?? null
  const waistDate = rawWaist != null ? selectedDate : fallbackWaist?.date_ref ?? null
  const waistSource = rawWaist != null ? metricSource(metric, 'waist_cm') : fallbackWaist?.source ?? null

  const pressure = pressureRows(metric)
  const sleepCompact = formatDurationCompact(metric?.sleep_minutes)
  const hrvDaily = display(metric?.hrv_ms, 'ms')
  const rhrDaily = display(metric?.rhr_bpm, 'bpm')
  const loadDaily = display(metric?.training_load_daily)
  const vo2Display = display(metric?.vo2_max)
  const spo2Display = display(metric?.spo2_avg_pct, '%')
  const stepsDisplay = typeof metric?.steps === 'number' && Number.isFinite(metric.steps)
    ? metric.steps.toLocaleString('pt-BR')
    : null

  if (formaViva) {
    const recoveryCount = [sleepCompact, hrvDaily, rhrDaily, loadDaily].filter(v => v != null).length
    const cardioValues = [vo2Display, ...pressure.map(p => p.value), stepsDisplay, spo2Display]
    const cardioCount = cardioValues.filter(v => v != null).length
    const metabolicValues = [glucose, hba1c ? display(hba1c.value, hba1c.unit) : null, triglycerides ? display(triglycerides.value, triglycerides.unit) : null]
    const metabolicCount = metabolicValues.filter(v => v != null).length
    const compositionValues = [
      weightVal != null ? display(weightVal, 'kg') : null,
      bodyFatVal != null ? display(bodyFatVal, '%') : null,
      waistVal != null ? display(waistVal, 'cm') : null,
      ...(metric?.grip_strength_kg != null ? [display(metric.grip_strength_kg, 'kg')] : []),
    ]
    const compositionCount = compositionValues.filter(v => v != null).length

    const vo2DateText = typeof metric?.vo2_max_measured_at === 'string' && metric.vo2_max_measured_at
      ? formatFullDatePtBr(metric.vo2_max_measured_at)
      : null
    const latestLabDate = hba1c?.collected_at ?? triglycerides?.collected_at ?? null
    const labFooterDate = latestLabDate ? formatFullDatePtBr(latestLabDate) : null
    const pressureText = metricState === 'error' && pressure.every(row => row.value == null)
      ? 'Pressão arterial: consulta indisponível'
      : (metricState === 'loading' || metricState === 'idle') && pressure.every(row => row.value == null)
        ? 'Pressão arterial: consultando…'
        : pressure.every(row => row.value == null)
          ? 'Pressão arterial: sem registro'
          : pressure.map(row => `${row.label}: ${row.value}`).join(' · ')

    const countLabel = (available: number, total: number, state: RecordsState) => {
      if (available === 0 && (state === 'loading' || state === 'idle')) return 'Consultando…'
      if (available === 0 && state === 'error') return 'Indisponível'
      return `${available}/${total} registros`
    }

    return (
      <section className="fv-pillars-section" aria-label="Pilares da saúde">
        <header className="fv-pillars-header">
          <h3>Pilares da saúde</h3>
          <p>Organização dos registros disponíveis. Os pilares não recebem nota geral nem interpretação clínica.</p>
        </header>

        <div className="fv-pillars-grid">
          {/* 1. Recuperação */}
          <article className="fv-pillar-card" data-pillar="recovery">
            <header className="fv-pillar-head">
              <h4><HeartPulse aria-hidden="true" />Recuperação</h4>
              <span className="fv-pillar-count">{countLabel(recoveryCount, 4, metricState)}</span>
            </header>
            <div className="fv-pillar-quad">
              <div>
                <span className="fv-pillar-label">Sono</span>
                <strong className="fv-pillar-num">{formatStateValue(sleepCompact, metricState)}</strong>
              </div>
              <div>
                <span className="fv-pillar-label" title="Média aritmética das amostras noturnas de RMSSD">RMSSD · média</span>
                <strong className="fv-pillar-num">{formatStateValue(hrvDaily, metricState)}</strong>
              </div>
              <div>
                <span className="fv-pillar-label" title="Estimativa de FC de repouso do wearable">FC repouso</span>
                <strong className="fv-pillar-num">{formatStateValue(rhrDaily, metricState)}</strong>
              </div>
              <div>
                <span className="fv-pillar-label">Carga de treino</span>
                <strong className="fv-pillar-num">{formatStateValue(loadDaily, metricState)}</strong>
              </div>
            </div>
            <p className="fv-pillar-foot">
              {formatFullDatePtBr(selectedDate)}
              {metricSource(metric, 'hrv_ms') || metricSource(metric, 'rhr_bpm')
                ? ` · ${metricSource(metric, 'hrv_ms') ?? metricSource(metric, 'rhr_bpm')}`
                : ''}
            </p>
            <PillarCoverageBar available={recoveryCount} total={4} />
          </article>

          {/* 2. Cardiovascular */}
          <article className="fv-pillar-card" data-pillar="cardiovascular">
            <header className="fv-pillar-head">
              <h4><Activity aria-hidden="true" />Cardiovascular</h4>
              <span className="fv-pillar-count">{countLabel(cardioCount, cardioValues.length, metricState)}</span>
            </header>
            <div className="fv-pillar-spotlight">
              <span className="fv-pillar-label">
                VO₂ máximo{vo2DateText ? ` · ${vo2DateText}` : ''}
              </span>
              {vo2Display != null ? (
                <p className="fv-pillar-hero-val">
                  <strong>{vo2Display}</strong> <span>mL/kg/min</span>
                </p>
              ) : (
                <p className="fv-pillar-empty">{formatStateValue(null, metricState)}</p>
              )}
            </div>
            <div className="fv-pillar-pair">
              <div>
                <span className="fv-pillar-label">SpO₂</span>
                <strong className="fv-pillar-num">{formatStateValue(spo2Display, metricState)}</strong>
              </div>
              <div>
                <span className="fv-pillar-label">Passos</span>
                <strong className="fv-pillar-num">{formatStateValue(stepsDisplay, metricState)}</strong>
              </div>
            </div>
            <p className="fv-pillar-foot">{pressureText}</p>
            <PillarCoverageBar available={cardioCount} total={cardioValues.length} />
          </article>

          {/* 3. Metabolismo */}
          <article className="fv-pillar-card" data-pillar="metabolic">
            <header className="fv-pillar-head">
              <h4><FlaskConical aria-hidden="true" />Metabolismo</h4>
              <span className="fv-pillar-count">{metabolicCount}/3 registros</span>
            </header>
            <div className="fv-pillar-spotlight">
              <span className="fv-pillar-label">Hemoglobina glicada</span>
              <p className="fv-pillar-hero-val">
                <strong>
                  {formatStateValue(hba1c ? display(hba1c.value, hba1c.unit) : null, labState)}
                </strong>
              </p>
              {hba1c && Number.isFinite(hba1c.value) && <HbA1cGauge value={hba1c.value} />}
            </div>
            <div className="fv-pillar-divider" />
            <div className="fv-pillar-pair">
              <div>
                <span className="fv-pillar-label">Triglicerídeos</span>
                <strong className="fv-pillar-num">
                  {formatStateValue(triglycerides ? display(triglycerides.value, triglycerides.unit) : null, labState)}
                </strong>
              </div>
              <div>
                <span className="fv-pillar-label">Glicose média · CGM</span>
                <strong className="fv-pillar-num">
                  {formatStateValue(glucose, cgmState, 'Indisponível')}
                </strong>
              </div>
            </div>
            <p className="fv-pillar-foot">
              {labFooterDate ? `Exames de ${labFooterDate}` : 'Sem exames recentes'}
              {glucose == null && cgmState === 'ready' ? ' · CGM indisponível' : ''}
            </p>
          </article>

          {/* 4. Composição corporal */}
          <article className="fv-pillar-card" data-pillar="composition">
            <header className="fv-pillar-head">
              <h4><Scale aria-hidden="true" />Composição corporal</h4>
              <span className="fv-pillar-count">{countLabel(compositionCount, compositionValues.length, historyState)}</span>
            </header>
            <div className="fv-pillar-spotlight">
              <span className="fv-pillar-label">
                {weightIsFallback ? 'Último peso registrado' : 'Peso registrado'}
              </span>
              {weightVal != null ? (
                <>
                  <p className="fv-pillar-hero-val">
                    <strong>{display(weightVal)}</strong> <span>kg</span>
                  </p>
                  {weightDate && (
                    <p className="fv-pillar-date">
                      <time dateTime={weightDate}>{formatFullDatePtBr(weightDate)}</time>
                      {weightSource ? ` · ${weightSource}` : ''}
                    </p>
                  )}
                </>
              ) : (
                <p className="fv-pillar-empty">{formatStateValue(null, historyState)}</p>
              )}
            </div>
            <div className="fv-pillar-divider" />
            <div className="fv-pillar-stack">
              <div>
                <span className="fv-pillar-label">Gordura corporal</span>
                <p className="fv-pillar-subval">
                  {bodyFatVal != null ? (
                    <>
                      <strong>{display(bodyFatVal, '%')}</strong>
                      {bodyFatDate && bodyFatDate !== selectedDate && (
                        <span> · {formatFullDatePtBr(bodyFatDate)}</span>
                      )}
                    </>
                  ) : formatStateValue(null, historyState)}
                </p>
              </div>
              <div>
                <span className="fv-pillar-label">Circunferência abdominal</span>
                <p className="fv-pillar-subval">
                  {waistVal != null ? (
                    <>
                      <strong>{display(waistVal, 'cm')}</strong>
                      {waistDate && waistDate !== selectedDate && (
                        <span> · {formatFullDatePtBr(waistDate)}</span>
                      )}
                    </>
                  ) : formatStateValue(null, historyState)}
                </p>
              </div>
              {metric?.grip_strength_kg != null && (
                <div>
                  <span className="fv-pillar-label">Força de preensão</span>
                  <p className="fv-pillar-subval"><strong>{display(metric.grip_strength_kg, 'kg')}</strong></p>
                </div>
              )}
            </div>
            <PillarCoverageBar available={compositionCount} total={compositionValues.length} />
          </article>
        </div>
      </section>
    )
  }

  const pillars: Pillar[] = [
    {
      id: 'recovery', title: 'Recuperação', icon: HeartPulse,
      rows: [
        { ...makeRow('Sono', display(metric?.sleep_minutes, 'min'), selectedDate, metricSource(metric, 'sleep_minutes')), state: metricState },
        { ...makeRow('VFC · RMSSD', hrvDaily, selectedDate, metricSource(metric, 'hrv_ms')), state: metricState },
        { ...makeRow('FC de repouso', rhrDaily, selectedDate, metricSource(metric, 'rhr_bpm')), state: metricState },
        { ...makeRow('Carga de treino', loadDaily, selectedDate, metricSource(metric, 'training_load_daily')), state: metricState },
      ],
    },
    {
      id: 'cardiovascular', title: 'Saúde cardiovascular', icon: Activity,
      rows: [
        { ...makeRow('VO₂ máximo', display(metric?.vo2_max, 'mL/kg/min'), String(metric?.vo2_max_measured_at ?? selectedDate), metricSource(metric, 'vo2_max')), state: metricState },
        ...pressure.map(row => ({ ...row, date: selectedDate, state: metricState })),
        { ...makeRow('Passos', display(metric?.steps, 'passos'), selectedDate, metricSource(metric, 'steps')), state: metricState },
        { ...makeRow('SpO₂', spo2Display, selectedDate, metricSource(metric, 'spo2_avg_pct')), state: metricState },
      ],
    },
    {
      id: 'metabolic', title: 'Saúde metabólica', icon: Wind,
      rows: [
        { ...makeRow('Glicose média · CGM', glucose, String(cgmSummary?.date_ref ?? ''), 'CGM'), state: cgmState },
        { ...makeRow('Hemoglobina glicada (HbA1c)', hba1c ? display(hba1c.value, hba1c.unit) : null, hba1c?.collected_at, hba1c?.record_origin), state: labState },
        { ...makeRow('Triglicerídeos', triglycerides ? display(triglycerides.value, triglycerides.unit) : null, triglycerides?.collected_at, triglycerides?.record_origin), state: labState },
      ],
    },
    {
      id: 'composition', title: 'Composição corporal', icon: Scale,
      rows: [
        { ...makeRow(weightIsFallback ? 'Último peso registrado' : 'Peso', display(weightVal, 'kg'), weightDate, weightSource), state: historyState },
        { ...makeRow('Gordura corporal', display(bodyFatVal, '%'), bodyFatDate, bodyFatSource), state: historyState },
        { ...makeRow('Circunferência abdominal', display(waistVal, 'cm'), waistDate, waistSource), state: historyState },
        ...(metric?.grip_strength_kg != null
          ? [{ ...makeRow('Força de preensão', display(metric.grip_strength_kg, 'kg'), selectedDate, metricSource(metric, 'grip_strength_kg')), state: metricState }]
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
                  <div key={row.label} className="grid min-h-12 grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-center gap-x-3 py-2">
                    <dt className="text-sm text-slate-600 dark:text-slate-400">{row.label}</dt>
                    <dd className="break-words text-right text-sm font-semibold tabular-nums text-slate-900 dark:text-slate-100">{formatStateValue(row.value, row.state)}</dd>
                    {row.value != null && <span className="col-span-2 text-xs text-slate-600 dark:text-slate-300">{row.date || 'Data não informada'}{row.source ? ` · ${row.source}` : ''}{row.state === 'refreshing' && ' · Atualizando…'}</span>}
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
