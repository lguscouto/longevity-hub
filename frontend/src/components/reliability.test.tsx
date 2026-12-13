import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { calculateNightEfficiency, calculateSleepRegularity, summarizeSleep } from './sleep/types'
import { HealthPillars } from './dashboard/HealthPillars'
import { describeRecovery } from './dashboard/ReadinessPanel'
import { CGMDashboard } from './CGMDashboard'
import { evaluateDerivedMetric } from './labs/derivedBiomarkerReferences'
import { getMetricDisplayName } from './labs/labMarkers'
import { EvidenceBlock } from './ai/EvidenceBlock'

const day = '2026-11-28'
const lab = { metric_key: 'hba1c', metric_name: 'Hemoglobina', value: 5.2, unit: '%', collected_at: day }
const summary = { date_ref: day, mean_glucose: 108, total_readings: 9 }

describe('Confiabilidade da apresentação', () => {
  it('C01 preserva a data de corte e distingue erros por fonte', () => {
    render(<HealthPillars metric={null} selectedDate={day} labs={[lab, { ...lab, collected_at: '2026-11-29', value: 9 }]}
      cgmSummary={null} cgmState="error" />)
    expect(screen.getByText('1/3 registros')).toBeVisible()
    expect(screen.getByText(/5[,.]2\s*%/)).toBeVisible()
    expect(screen.getByText('Consulta indisponível')).toBeVisible()
  })

  it('C02 não rotula texto gerado como medição', () => {
    render(<EvidenceBlock insight={{ category: 'sono', headline: 'Resumo', insight_text: 'Hipótese', actionable_steps: '' }} />)
    expect(screen.queryByText('Dado medido')).toBeNull()
    expect(screen.getByText(/Fontes não disponibilizadas/)).toBeVisible()
  })

  it.each([0, 39, 40, 41, 48, 59, 60, 61, 74, 75, 76, 89, 90, 91, 100, null])('C03 preserva a faixa de %s', score => {
    const text = describeRecovery(score)
    expect(text).toMatch(score === null ? /cobertura/ : score < 60 ? /abaixo/ : score < 75 ? /mistos/ : /próximos/)
  })

  it('C04 exige insumos independentes, preserva o zero observado e os valores completos', () => {
    const night = { date_ref: day, sleep_minutes: 420 }
    const partial = { ...night, sleep_start: '2026-11-27T23:00:00' }
    expect(calculateNightEfficiency(420, null)).toBeNull()
    expect(calculateNightEfficiency(420, 0)).toBe(100)
    expect(calculateNightEfficiency(420, 35)).toBe(92)
    expect(calculateSleepRegularity([night, partial]).score).toBeNull()
    expect(calculateSleepRegularity([partial, { ...night, sleep_start: day }]).score).toBeNull()
    expect(calculateSleepRegularity([partial, { ...partial, date_ref: '2026-11-29', sleep_start: '2026-11-28T23:00:00' }]).score).toBe(100)
    expect(summarizeSleep([night])).toMatchObject({ avgTotal: 420, avgDeep: null, efficiencyPct: null })
    expect(summarizeSleep([night, { ...partial, sleep_deep_min: 0, sleep_rem_min: 90, sleep_awake_min: 35 }]))
      .toMatchObject({ avgDeep: 0, avgRem: 90, efficiencyPct: 92, efficiencyCount: 1 })
  })

  it('C05 usa a chave canônica para separar HbA1c e hemoglobina', () => {
    expect(getMetricDisplayName(lab)).toContain('HbA1c')
    expect(getMetricDisplayName({ ...lab, metric_key: 'hemoglobin' })).not.toContain('HbA1c')
  })

  it('C06 usa apenas o último resumo até o dia escolhido', () => {
    render(<CGMDashboard selectedDate="2026-11-29" summaries={[{ ...summary, date_ref: '2026-11-30', mean_glucose: 123 }, summary]} />)
    expect(screen.getByText(/28\/11\/2026/)).toBeVisible()
    expect(screen.getByText('108 mg/dL')).toBeVisible()
    expect(screen.queryByText(/Sensor ativo|undefined%|123 mg/)).toBeNull()
  })

  it.each(['phenoage', 'kdm_bioage_v2'])('C07 apresenta a diferença do modelo %s sem inferir trajetória', key => {
    const result = evaluateDerivedMetric(key, 41, { age: 45 })
    expect(result.status).toBe('optimal')
    expect(result.clinicalNote).toMatch(/4 anos abaixo/)
    expect(result.clinicalNote + result.optimalText).not.toMatch(/rejuvenescimento/i)
  })
})
