import React from 'react'
import { render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DailyGuidanceCard } from './DailyGuidanceCard'
import { requestJson } from '../lib/api'

vi.mock('../lib/api', () => ({ requestJson: vi.fn() }))

describe('DailyGuidanceCard', () => {
  beforeEach(() => vi.mocked(requestJson).mockReset())

  it('shows an error instead of treating a failed request as missing data', async () => {
    vi.mocked(requestJson).mockRejectedValueOnce(new Error('offline'))
    render(<DailyGuidanceCard selectedDate="2026-11-11" />)
    expect(await screen.findByText(/Não foi possível carregar a orientação diária/)).toBeInTheDocument()
  })

  it('translates unavailable and omits a missing factor percentage', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({ state: 'insufficient_data', confidence: 'unavailable', label: 'unavailable', factors: [{ label: 'Sono', impact: 'neutral' }], limitations: [] })
    render(<DailyGuidanceCard selectedDate="2026-11-11" />)
    expect(await screen.findByRole('heading', { name: 'Dados insuficientes' })).toBeInTheDocument()
    expect(screen.getByText('Sono')).toBeInTheDocument()
    expect(screen.queryByText(/undefined%/)).not.toBeInTheDocument()
  })

  it('displays v2 nightly model indicators instead of mismatched daily fallback signals', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      state: 'moderate',
      confidence: 'low',
      label: 'Regular',
      score: 79,
      method_version: 'health-scoring@2.1.0',
      coverage: { objective_components: 3 },
      factors: [
        { metric: 'sleep_composite', label: 'Sono', impact: 'negative' },
        { metric: 'hrv_nightly', label: 'VFC · RMSSD noturno · acima do habitual', change_pct: 12.5, impact: 'neutral' },
        { metric: 'readiness_heart_rate', label: 'FC média na janela de sono · abaixo do habitual', impact: 'negative' },
      ],
      primary_action: 'Priorize uma oportunidade adequada de sono.',
      limitations: [],
      indicators: {
        sleep_composite: { value: 410, unit: 'min', label: 'Sono', status: 'eligible' },
        hrv_nightly: { value: 42.0, unit: 'ms', label: 'VFC · RMSSD noturno', method: 'zepp_rmssd_window_median@1', status: 'eligible' },
        readiness_heart_rate: { value: 58.0, unit: 'bpm', label: 'FC média na janela de sono', method: 'zepp_sleep_window_heart_rate_mean@1', status: 'eligible' },
      },
    })

    render(
      <DailyGuidanceCard
        selectedDate="2026-11-11"
        signals={[
          { label: 'Sono Total', value: '6h 50m' },
          { label: 'HRV (RMSSD)', value: '44,5', unit: 'ms' },
          { label: 'FC Repouso', value: '54', unit: 'bpm' },
        ]}
      />,
    )

    const signalsRegion = await screen.findByLabelText('Sinais principais')
    expect(within(signalsRegion).getByText('Sono')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('6h 50m')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('VFC noturna')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('42 ms')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('FC no sono')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('58 bpm')).toBeInTheDocument()
    expect(within(signalsRegion).queryByText('44,5 ms')).not.toBeInTheDocument()
    expect(within(signalsRegion).queryByText('54 bpm')).not.toBeInTheDocument()
  })

  it('falls back to prop signals when guidance has no v2 nightly indicators', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      state: 'optimal',
      confidence: 'high',
      label: 'Favorável',
      score: 86,
      factors: [],
      primary_action: 'Boa janela para atividade.',
      limitations: [],
    })

    render(
      <DailyGuidanceCard
        selectedDate="2026-10-03"
        signals={[
          { label: 'Sono Total', value: '7h 45m' },
          { label: 'HRV (RMSSD)', value: '64,5', unit: 'ms' },
          { label: 'FC Repouso', value: '48', unit: 'bpm' },
        ]}
      />,
    )

    const signalsRegion = await screen.findByLabelText('Sinais principais')
    expect(within(signalsRegion).getByText('7h 45m')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('64,5 ms')).toBeInTheDocument()
    expect(within(signalsRegion).getByText('48 bpm')).toBeInTheDocument()
  })
})
