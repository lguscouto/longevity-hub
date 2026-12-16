import React from 'react'
import { render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { requestJson } from '../../lib/api'
import { FormaViva } from './FormaViva'
import type { Indicator, ReadinessPayload } from './ReadinessPanel'

vi.mock('../../lib/api', () => ({ requestJson: vi.fn() }))

function makePayload(dateRef: string, overrides: Partial<ReadinessPayload> = {}): ReadinessPayload {
  return {
    date_ref: dateRef,
    score: 74,
    label: 'Boa',
    classification: 'Boa',
    state: 'ready',
    confidence: 'high',
    confidence_index: 88,
    primary_action: 'Mantenha o ritmo habitual.',
    factors: [],
    limitations: [],
    components: [],
    coverage: { objective_components: 3, objective_weight: 1, status: 'complete' },
    comparisons: {
      previous_day: { score: 72, delta: 2 },
      previous_7_days: { average: 70, days_with_score: 7, delta: 4 },
    },
    indicators: {},
    ...overrides,
  }
}

describe('FormaViva — card Composição', () => {
  beforeEach(() => {
    vi.mocked(requestJson).mockReset()
    vi.mocked(requestJson).mockResolvedValue({ points: [] })
  })

  it('exibe o último peso válido do período com data explícita quando não há registro no dia selecionado', () => {
    render(
      <FormaViva
        payload={makePayload('2026-08-15')}
        daily={{ date_ref: '2026-08-15', weight_kg: null, body_fat_pct: null }}
        measurements={[
          { date_ref: '2026-08-10', weight_kg: 72.1 },
          { date_ref: '2026-08-13', weight_kg: 71.4 },
          { date_ref: '2026-08-15', weight_kg: null },
          { date_ref: '2026-08-16', weight_kg: 70.9 },
        ]}
        revision={1}
        tone="text-emerald-600"
        confidence="alta"
        favorite={false}
        toggleFavorite={() => {}}
      >
        <div>Detalhes</div>
      </FormaViva>,
    )

    const card = screen.getByRole('heading', { name: 'Composição' }).closest('article')
    expect(card).not.toBeNull()
    const scoped = within(card as HTMLElement)
    expect(scoped.getByText('71,4 kg')).toBeInTheDocument()
    expect(scoped.queryByText('Sem registro')).not.toBeInTheDocument()
    const fallbackNote = scoped.getByText(/Último em/i)
    expect(fallbackNote).toHaveTextContent('Último em 13/08')
    expect(fallbackNote).toHaveAttribute(
      'title',
      'Sem registro em 15/08/2026 · último peso medido em 13/08/2026',
    )
    expect(scoped.getByText('13/08').tagName).toBe('TIME')
    expect(scoped.getByText('13/08')).toHaveAttribute('datetime', '2026-08-13')
    expect(scoped.getByText('71,4–72,1 kg')).toBeInTheDocument()
    expect(scoped.getByText('2 pesagens')).toBeInTheDocument()
  })

  it('exibe o peso do dia selecionado sem rótulo de fallback quando há pesagem na data', () => {
    render(
      <FormaViva
        payload={makePayload('2026-08-13')}
        daily={{ date_ref: '2026-08-13', weight_kg: 71.4, body_fat_pct: 19.2 }}
        measurements={[
          { date_ref: '2026-08-10', weight_kg: 72.1 },
          { date_ref: '2026-08-13', weight_kg: 71.4 },
        ]}
        revision={1}
        tone="text-emerald-600"
        confidence="alta"
        favorite={false}
        toggleFavorite={() => {}}
      >
        <div>Detalhes</div>
      </FormaViva>,
    )

    const card = screen.getByRole('heading', { name: 'Composição' }).closest('article')
    const scoped = within(card as HTMLElement)
    expect(scoped.getByText('71,4 kg')).toBeInTheDocument()
    expect(scoped.getByText('Gordura · 19,2 %')).toBeInTheDocument()
    expect(scoped.queryByText(/Último em/i)).not.toBeInTheDocument()
  })

  it('mantém Sem registro quando não há nenhum peso válido no período', () => {
    render(
      <FormaViva
        payload={makePayload('2026-08-15')}
        daily={{ date_ref: '2026-08-15', weight_kg: null }}
        measurements={[
          { date_ref: '2026-08-13', weight_kg: null },
          { date_ref: '2026-08-15', weight_kg: 0 },
        ]}
        revision={1}
        tone="text-emerald-600"
        confidence="alta"
        favorite={false}
        toggleFavorite={() => {}}
      >
        <div>Detalhes</div>
      </FormaViva>,
    )

    const card = screen.getByRole('heading', { name: 'Composição' }).closest('article')
    const scoped = within(card as HTMLElement)
    expect(scoped.getByText('Sem registro')).toBeInTheDocument()
    expect(scoped.queryByText(/Último em/i)).not.toBeInTheDocument()
  })

  it('inclui o ano na data do último registro quando pertence a um ano anterior', () => {
    render(
      <FormaViva
        payload={makePayload('2026-01-04')}
        daily={{ date_ref: '2026-01-04', weight_kg: null }}
        measurements={[
          { date_ref: '2025-12-28', weight_kg: 70.2 },
          { date_ref: '2026-01-04', weight_kg: null },
        ]}
        revision={1}
        tone="text-emerald-600"
        confidence="alta"
        favorite={false}
        toggleFavorite={() => {}}
      >
        <div>Detalhes</div>
      </FormaViva>,
    )

    const card = screen.getByRole('heading', { name: 'Composição' }).closest('article')
    const scoped = within(card as HTMLElement)
    expect(scoped.getByText('70,2 kg')).toBeInTheDocument()
    expect(scoped.getByText(/Último em/i)).toHaveTextContent('Último em 28/12/2025')
  })
})

describe('FormaViva — auditoria de consistência e primeira dobra 2.0', () => {
  beforeEach(() => {
    vi.mocked(requestJson).mockReset()
    vi.mocked(requestJson).mockResolvedValue({ points: [] })
  })

  it('não classifica VFC acima do habitual neutra como atenção e destaca o fator negativo real', () => {
    const sleep: Indicator = {
      metric_key: 'sleep_composite', label: 'Sono', value: 340, unit: 'min', score: 69.2,
      classification: 'Regular', status: 'eligible', confidence: 'medium',
      reference: { type: 'personal_target', value: 420, unit: 'min' },
      sleep_components: {
        duration: { value: 340, score: 54.0, weight: 0.5, status: 'eligible' },
        continuity: { value: 6, score: 95.5, weight: 0.3, status: 'eligible' },
        deep: { value: 52, share_pct: 15.3, score: 90, weight: 0.1, status: 'eligible' },
        rem: { value: 88, share_pct: 25.9, score: 90, weight: 0.1, status: 'eligible' },
      },
      sleep_context: {
        start_local: '2026-10-15T00:15:00-03:00',
        end_local: '2026-10-15T06:01:00-03:00',
        light_minutes: 200,
        awakenings: 2, zepp_score: 68, latency_minutes: 10, efficiency_pct: 94.2,
        adult_reference_applicable: true, adult_duration_context: false,
      },
    }
    const hrv: Indicator = {
      metric_key: 'hrv_nightly', label: 'VFC · RMSSD noturno', value: 44, unit: 'ms', score: 84.1,
      classification: 'Boa', status: 'eligible', confidence: 'low',
      personal_status: 'acima do habitual', method: 'zepp_rmssd_window_median@1',
      baseline: { status: 'ok', kind: 'principal', median: 36, p16: 31.0, p84: 41.0 },
      metric_provenance: { signal_quality: 'unknown', coverage_pct: 96.0 },
      sparkline: [{ date_ref: '2026-10-15', value: 44 }],
    }
    const heart: Indicator = {
      metric_key: 'readiness_heart_rate', label: 'FC média na janela de sono', value: 61, unit: 'bpm', score: 72.0,
      classification: 'Regular', status: 'eligible', confidence: 'low',
      personal_status: 'abaixo do habitual', method: 'zepp_sleep_window_heart_rate_mean@1',
      baseline: { status: 'ok', kind: 'principal', median: 68.5, p16: 64.0, p84: 73.0 },
      metric_provenance: { signal_quality: 'unknown', coverage_pct: 100 },
      sparkline: [{ date_ref: '2026-10-15', value: 61 }],
    }
    const payload = makePayload('2026-10-15', {
      score: 76,
      label: 'Regular',
      classification: 'Regular',
      confidence: 'low',
      confidence_index: 59,
      factors: [
        { metric: 'sleep_composite', label: 'Sono', impact: 'negative', contribution: 24.5 },
        { metric: 'hrv_nightly', label: 'VFC · RMSSD noturno · acima do habitual', impact: 'neutral', contribution: 28.0 },
        { metric: 'readiness_heart_rate', label: 'FC média na janela de sono · abaixo do habitual', impact: 'negative', contribution: 19.2 },
      ],
      indicators: {
        sleep_composite: sleep,
        hrv_nightly: hrv,
        readiness_heart_rate: heart,
      },
    })

    render(
      <FormaViva
        payload={payload}
        sleep={sleep}
        hrv={hrv}
        heart={heart}
        daily={{ date_ref: '2026-10-15', sleep_minutes: 340 }}
        measurements={[]}
        revision={1}
        tone="text-state-attention"
        confidence="Baixa"
        favorite={false}
        toggleFavorite={() => {}}
      >
        <div>Detalhes</div>
      </FormaViva>,
    )

    // Atenção destaca Sono abaixo da meta, nunca VFC acima
    const attentionCard = screen.getByRole('heading', { name: 'Atenção' }).closest('article') as HTMLElement
    expect(within(attentionCard).getByText('Sono abaixo da meta')).toBeInTheDocument()
    expect(within(attentionCard).getByText('5h40')).toBeInTheDocument()
    expect(within(attentionCard).getByText('+1 fator')).toBeInTheDocument()
    expect(within(attentionCard).queryByText(/VFC acima/i)).not.toBeInTheDocument()

    // Motivo da confiança baixa visível com 3/3 sinais
    const readinessCard = screen.getByRole('heading', { name: 'Prontidão diária' }).closest('article') as HTMLElement
    expect(within(readinessCard).getByText('3/3 sinais')).toBeInTheDocument()
    expect(within(readinessCard).getByText(/Qualidade PPG não informada pelo sensor/i)).toBeInTheDocument()

    // Rotulagem metodológica explícita de VFC noturna e FC no sono
    expect(screen.getByRole('heading', { name: 'VFC noturna' })).toBeInTheDocument()
    expect(screen.getByText('Mediana no sono')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'FC no sono' })).toBeInTheDocument()
    expect(screen.getByText('Média na janela de sono')).toBeInTheDocument()

    // Fases de sono visíveis diretamente no cartão (incluindo Leve)
    const sleepCard = screen.getByRole('heading', { name: 'Sono' }).closest('article') as HTMLElement
    expect(within(sleepCard).getByText('00:15–06:01')).toBeInTheDocument()
    expect(within(sleepCard).getByText('52m')).toBeInTheDocument()
    expect(within(sleepCard).getByText('1h28')).toBeInTheDocument()
    expect(within(sleepCard).getByText('3h20')).toBeInTheDocument()
    expect(within(sleepCard).getByText('6m')).toBeInTheDocument()
  })
})
