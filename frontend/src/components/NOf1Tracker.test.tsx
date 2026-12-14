import React from 'react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { NOf1Tracker } from './NOf1Tracker'

describe('experimentos pessoais', () => {
  it('mostra lacunas e evita estatísticas fictícias quando não há dados', () => {
    render(<NOf1Tracker experiments={[{ id: 1, title: 'Teste sintético', hypothesis: 'Observar sono', metric_key: 'hrv_ms',
      control_start: '2025-01-01', control_end: '2025-01-03', treatment_start: '2025-01-04', treatment_end: '2025-01-06',
      control_observations: 1, control_missing: 2, treatment_observations: 0, treatment_missing: 3,
      adherence: '2 dias', simultaneous_changes: 'Rotina' }]} onCreateExperiment={vi.fn()} />)
    expect(screen.getByText('Estimativa indisponível')).toBeVisible()
    expect(screen.getByText(/Observações: 1 · dias sem dados até hoje: 2/)).toBeVisible()
    expect(screen.getByText(/Aderência informada: 2 dias · Mudanças simultâneas: Rotina/)).toBeVisible()
    expect(screen.getByText(/Estatísticas exploratórias não demonstram causalidade/)).toBeVisible()
  })

  it('mostra a diferença observada, cobertura e datas sem inventar inferência', async () => {
    const user = userEvent.setup()
    render(<NOf1Tracker experiments={[{
      id: 1, title: 'Experimento sintético', metric_key: 'steps',
      control_start: '2025-01-01', control_end: '2025-01-04',
      treatment_start: '2025-01-05', treatment_end: '2025-01-07',
      control_mean: 0, treatment_mean: 3, diff_mean: 3,
      control_observations: 3, control_elapsed_days: 4, control_missing: 1,
      control_coverage_pct: 75,
      control_series: [
        { date_ref: '2025-01-01', value: 0, source: 'Zepp' },
        { date_ref: '2025-01-03', value: 0, source: 'Zepp' },
        { date_ref: '2025-01-04', value: 0, source: 'Zepp' },
      ],
      inference: {
        status: 'unavailable',
        message: 'Pelo menos um período tem valores constantes.',
        limitation: 'A comparação não ajusta a dependência entre dias.',
      },
    }]} onCreateExperiment={vi.fn()} />)
    expect(screen.getByText('+3 passos')).toBeVisible()
    expect(screen.getByText('Média 0 passos')).toBeVisible()
    expect(screen.getByText('3/4 dias com observação (75%) · 1 sem dados')).toBeVisible()
    expect(screen.getByText('Pelo menos um período tem valores constantes.')).toBeVisible()
    expect(screen.queryByText(/p =|d de Cohen/)).not.toBeInTheDocument()
    await user.click(screen.getByText('Séries por dia'))
    const table = screen.getByRole('table', { name: /controle/i })
    expect(within(table).getByText('03/01/2025')).toBeVisible()
    expect(within(table).queryByText('02/01/2025')).not.toBeInTheDocument()
  })
})
