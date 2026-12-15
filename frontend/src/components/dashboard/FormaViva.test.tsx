import React from 'react'
import { render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { requestJson } from '../../lib/api'
import { FormaViva } from './FormaViva'
import type { ReadinessPayload } from './ReadinessPanel'

vi.mock('../../lib/api', () => ({ requestJson: vi.fn() }))

function makePayload(dateRef: string): ReadinessPayload {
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
