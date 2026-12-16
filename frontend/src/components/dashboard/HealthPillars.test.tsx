import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HealthPillars } from './HealthPillars'

describe('HealthPillars — Forma Viva 2.0', () => {
  it('exibe o último peso registrado no pilar Composição corporal quando a data não possui pesagem', () => {
    render(
      <HealthPillars
        formaViva
        selectedDate="2026-10-15"
        metric={{
          date_ref: '2026-10-15',
          sleep_minutes: 425,
          hrv_ms: 44.5,
          rhr_bpm: 56,
          training_load_daily: 0,
          vo2_max: 45.2,
          vo2_max_measured_at: '2026-09-20',
          spo2_avg_pct: 98.4,
          steps: 8120,
          weight_kg: null,
          body_fat_pct: null,
          waist_cm: null,
          metric_provenance: {
            hrv_ms: { source: 'Zepp' },
            rhr_bpm: { source: 'Zepp' },
          },
        }}
        measurements={[
          { date_ref: '2026-09-29', weight_kg: 71.2, waist_cm: 79.0, source: 'Zepp' },
          { date_ref: '2026-10-05', weight_kg: 71.5, body_fat_pct: 17.4, source: 'Zepp' },
          { date_ref: '2026-10-14', weight_kg: 71.8, source: 'Zepp' },
          { date_ref: '2026-10-15', weight_kg: null },
        ]}
        labs={[
          { metric_key: 'hba1c', metric_name: 'Hemoglobina Glicada', value: 5.2, unit: '%', collected_at: '2026-09-10' },
          { metric_key: 'triglycerides', metric_name: 'Triglicerídeos', value: 84, unit: 'mg/dL', collected_at: '2026-09-10' },
        ]}
        cgmSummary={null}
      />,
    )

    // Recuperação
    const recovery = screen.getByRole('heading', { name: 'Recuperação' }).closest('article') as HTMLElement
    expect(within(recovery).getByText('4/4 registros')).toBeInTheDocument()
    expect(within(recovery).getByText('7h05')).toBeInTheDocument()
    expect(within(recovery).getByText('RMSSD · média')).toBeInTheDocument()
    expect(within(recovery).getByText('44,5 ms')).toBeInTheDocument()
    expect(within(recovery).getByText('56 bpm')).toBeInTheDocument()
    expect(within(recovery).getByText('0')).toBeInTheDocument()

    // Metabolismo com gauge de referência clínica
    const metabolic = screen.getByRole('heading', { name: 'Metabolismo' }).closest('article') as HTMLElement
    expect(within(metabolic).getByText('5,2 %')).toBeInTheDocument()
    expect(within(metabolic).getByText('Referência clínica laboratorial')).toBeInTheDocument()
    expect(within(metabolic).getByText('84 mg/dL')).toBeInTheDocument()

    // Composição corporal (fallback datado de peso)
    const composition = screen.getByRole('heading', { name: 'Composição corporal' }).closest('article') as HTMLElement
    expect(within(composition).getByText('Último peso registrado')).toBeInTheDocument()
    expect(within(composition).getByText('71,8')).toBeInTheDocument()
    expect(within(composition).getByText('14/10/2026')).toBeInTheDocument()
    expect(within(composition).getByText('17,4 %')).toBeInTheDocument()
    expect(within(composition).getByText('79 cm')).toBeInTheDocument()
  })

  it('preserva estados de erro de exames e CGM sem inventar medições', () => {
    render(
      <HealthPillars
        formaViva
        selectedDate="2026-12-15"
        metric={null}
        measurements={[]}
        labs={[]}
        labState="error"
        cgmState="error"
        cgmSummary={null}
      />,
    )

    const metabolic = screen.getByRole('heading', { name: 'Metabolismo' }).closest('article') as HTMLElement
    expect(within(metabolic).getAllByText('Consulta indisponível').length).toBeGreaterThanOrEqual(2)
  })

  it('distingue carregamento e erro de métricas diárias em vez de mostrar 0/4 registros ou Sem registro', () => {
    const { rerender } = render(
      <HealthPillars
        formaViva
        selectedDate="2026-10-15"
        metric={null}
        measurements={[]}
        labs={[]}
        metricState="loading"
        historyState="loading"
        cgmSummary={null}
      />,
    )

    const recovery = screen.getByRole('heading', { name: 'Recuperação' }).closest('article') as HTMLElement
    const composition = screen.getByRole('heading', { name: 'Composição corporal' }).closest('article') as HTMLElement
    expect(within(recovery).getAllByText('Consultando…').length).toBeGreaterThanOrEqual(4)
    expect(within(recovery).queryByText('0/4 registros')).not.toBeInTheDocument()
    expect(within(recovery).queryByText('Sem registro')).not.toBeInTheDocument()
    expect(within(composition).getAllByText('Consultando…').length).toBeGreaterThanOrEqual(3)

    rerender(
      <HealthPillars
        formaViva
        selectedDate="2026-10-15"
        metric={null}
        measurements={[]}
        labs={[]}
        metricState="error"
        historyState="error"
        cgmSummary={null}
      />,
    )

    expect(within(recovery).getByText('Indisponível')).toBeInTheDocument()
    expect(within(recovery).getAllByText('Consulta indisponível').length).toBe(4)
    expect(within(recovery).queryByText('Sem registro')).not.toBeInTheDocument()
    expect(within(composition).getByText('Indisponível')).toBeInTheDocument()
    expect(within(composition).getAllByText('Consulta indisponível').length).toBe(3)
  })
})
