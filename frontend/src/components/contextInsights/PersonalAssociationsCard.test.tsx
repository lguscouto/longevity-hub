import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import React from 'react'

import { PersonalAssociationsCard } from './PersonalAssociationsCard'
import { requestJson } from '../../lib/api'

vi.mock('../../lib/api', async () => {
  const actual = await vi.importActual<typeof import('../../lib/api')>('../../lib/api')
  return {
    ...actual,
    requestJson: vi.fn(),
  }
})

const requestJsonMock = vi.mocked(requestJson)

const mockResponse = {
  total: 1,
  items: [
    {
      id: 'pa-1',
      target_metric: 'hrv_ms',
      factor: 'alcohol',
      factor_name: 'Consumo de Álcool',
      window_hours: 24,
      sample_size: 12,
      effect_size: -1.2,
      mean_delta_pct: -28.5,
      correlation: -0.65,
      shrinkage_factor: 0.8,
      confidence: 'high',
      data_coverage_pct: 75.0,
      user_feedback_balance: 2,
      headline: 'Consumo de Álcool associado a redução de 28.5% no HRV',
      evidence_text: 'No seu histórico pessoal (n=12), episódios de consumo de álcool foram acompanhados por redução média de 28.5% no HRV (janela de 24h).',
      metadata: {
        positive_feedback_count: 2,
        negative_feedback_count: 0,
      },
    },
  ],
}

describe('PersonalAssociationsCard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders card header and loaded personal associations', async () => {
    requestJsonMock.mockResolvedValueOnce(mockResponse)

    render(<PersonalAssociationsCard />)

    expect(screen.getByText('Padrões da sua rotina')).toBeInTheDocument()
    expect(screen.getByText(/Análise estatística/i)).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Consumo de Álcool')).toBeInTheDocument()
    })

    expect(screen.getByText('HRV (VFC)')).toBeInTheDocument()
    expect(screen.getByText(/Consumo de Álcool associado a redução de 28.5% no HRV/i)).toBeInTheDocument()
    expect(screen.getByText(/n = 12 observações/i)).toBeInTheDocument()
    expect(screen.getByText(/Janela: 24h/i)).toBeInTheDocument()
    expect(screen.queryByText(/Ajuste estatístico/i)).not.toBeInTheDocument()
    expect(screen.getByText(/Calibrado \(\+2\)/i)).toBeInTheDocument()
    expect(screen.getByText('Alta confiança')).toBeInTheDocument()
  })

  it('renders comparison block, translated labels and sleep Xh YYm formatting', async () => {
    requestJsonMock.mockResolvedValueOnce({
      total: 2,
      items: [
        {
          id: 'pa-sleep',
          target_metric: 'sleep_minutes',
          target_metric_name: 'Duração do Sono',
          unit: 'min',
          factor: 'stress',
          factor_name: 'Estresse Diário Elevado',
          window_hours: 24,
          sample_size: 60,
          unexposed_sample_size: 188,
          mean_delta_pct: -27.4,
          mean_delta_abs: -86.2,
          exposed_mean: 230.6,
          unexposed_mean: 316.8,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Estresse Diário Elevado associado a redução de 27.4% no Duração do Sono',
          evidence_text: 'No seu histórico pessoal (n=60)...',
          practical_takeaway:
            'Quando ocorre "estresse diário elevado", seu sono cai em média 1h 26m (3h 51m vs. 5h 17m habitual).',
        },
        {
          id: 'pa-hrv',
          target_metric: 'hrv_ms',
          target_metric_name: 'HRV (VFC)',
          unit: 'ms',
          factor: 'acute_training_load',
          factor_name: 'Carga de Treino Elevada',
          window_hours: 24,
          sample_size: 118,
          unexposed_sample_size: 185,
          mean_delta_pct: -3.7,
          mean_delta_abs: -1.2,
          exposed_mean: 32.4,
          unexposed_mean: 33.6,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Carga de Treino Elevada associado a redução de 3.7% no HRV (VFC)',
          evidence_text: 'No seu histórico pessoal (n=118)...',
          practical_takeaway:
            'Após "carga de treino elevada", seu HRV cai 1.2 ms (32.4 ms vs. 33.6 ms habitual).',
        },
      ],
    })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Estresse Diário Elevado')).toBeInTheDocument()
    })

    expect(screen.getByText('Duração do Sono')).toBeInTheDocument()
    expect(screen.getByText('HRV (VFC)')).toBeInTheDocument()
    expect(screen.queryByText('SLEEP MINUTES')).not.toBeInTheDocument()
    expect(screen.queryByText('HRV MS')).not.toBeInTheDocument()

    expect(screen.getByText('3h 51m')).toBeInTheDocument()
    expect(screen.getByText('5h 17m')).toBeInTheDocument()
    expect(screen.getByText('-1h 26m (-27.4%)')).toBeInTheDocument()
    expect(screen.getByText('32.4 ms')).toBeInTheDocument()
    expect(screen.getByText('33.6 ms')).toBeInTheDocument()
    expect(screen.getByText('-1.2 ms (-3.7%)')).toBeInTheDocument()
    expect(screen.getAllByText('Com esse padrão')).toHaveLength(2)
    expect(screen.getAllByText('Habitual (sem)')).toHaveLength(2)
    expect(screen.getAllByText('Diferença média')).toHaveLength(2)
  })

  it('deduplicates redundant windows and maintains counter vs displayed cards invariant on impact filter', async () => {
    const user = userEvent.setup()
    requestJsonMock.mockResolvedValueOnce({
      total: 4,
      items: [
        {
          id: 'pa-dup-24',
          target_metric: 'hrv_ms',
          target_metric_name: 'HRV (VFC)',
          unit: 'ms',
          factor: 'acute_training_load',
          factor_name: 'Carga de Treino Elevada',
          window_hours: 24,
          sample_size: 118,
          unexposed_sample_size: 185,
          mean_delta_pct: -3.7,
          mean_delta_abs: -1.2,
          exposed_mean: 32.4,
          unexposed_mean: 33.6,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Carga de Treino Elevada (24h)',
          evidence_text: 'Evidência 24h',
          practical_takeaway: 'Resumo 24h',
        },
        {
          id: 'pa-dup-48',
          target_metric: 'hrv_ms',
          target_metric_name: 'HRV (VFC)',
          unit: 'ms',
          factor: 'acute_training_load',
          factor_name: 'Carga de Treino Elevada',
          window_hours: 48,
          sample_size: 170,
          unexposed_sample_size: 133,
          mean_delta_pct: -3.6,
          mean_delta_abs: -1.1,
          exposed_mean: 32.4,
          unexposed_mean: 33.5,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Carga de Treino Elevada (48h)',
          evidence_text: 'Evidência 48h',
          practical_takeaway: 'Resumo 48h',
        },
        {
          id: 'pa-pos',
          target_metric: 'rhr_bpm',
          target_metric_name: 'FC de Repouso',
          unit: 'bpm',
          factor: 'late_bedtime',
          factor_name: 'Dormir Tarde (Madrugada)',
          window_hours: 24,
          sample_size: 151,
          unexposed_sample_size: 139,
          mean_delta_pct: -3.2,
          mean_delta_abs: -2.3,
          exposed_mean: 67.7,
          unexposed_mean: 70.0,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'positive',
          impact_label: 'Impacto Favorável',
          user_feedback_balance: 0,
          headline: 'Dormir Tarde positivo',
          evidence_text: 'Evidência pos',
          practical_takeaway: 'Resumo positivo',
        },
        {
          id: 'pa-neu',
          target_metric: 'hrv_ms',
          target_metric_name: 'HRV (VFC)',
          unit: 'ms',
          factor: 'high_activity_steps',
          factor_name: 'Dia Muito Ativo (≥10 mil passos)',
          window_hours: 24,
          sample_size: 134,
          unexposed_sample_size: 169,
          mean_delta_pct: -0.3,
          mean_delta_abs: -0.1,
          exposed_mean: 33.0,
          unexposed_mean: 33.1,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'neutral',
          impact_label: 'Boa Adaptação / Estável',
          user_feedback_balance: 0,
          headline: 'Passos neutro',
          evidence_text: 'Evidência neutra',
          practical_takeaway: 'Resumo neutro',
        },
      ],
    })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Carga de Treino Elevada')).toBeInTheDocument()
    })

    // Janela duplicada 48h deve ter sido deduplicada; apenas 3 itens únicos permanecem
    expect(screen.queryByText('Resumo 48h')).not.toBeInTheDocument()
    expect(screen.getByText('Resumo 24h')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Todos (3)' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Exigem Atenção (1)' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Favoráveis (1)' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Boa Adaptação (1)' })).toBeInTheDocument()

    // Filtrar por Boa Adaptação (1) deve mostrar exatamente 1 cartão
    await user.click(screen.getByRole('button', { name: 'Boa Adaptação (1)' }))
    expect(screen.getByText('Resumo neutro')).toBeInTheDocument()
    expect(screen.queryByText('Resumo 24h')).not.toBeInTheDocument()
    expect(screen.queryByText('Resumo positivo')).not.toBeInTheDocument()
  })

  it('submits quick feedback directly from association card', async () => {
    const user = userEvent.setup()
    requestJsonMock.mockResolvedValueOnce({
      total: 1,
      items: [
        {
          ...mockResponse.items[0],
          last_observation_at: '2026-09-24',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
        },
      ],
    })
    requestJsonMock.mockResolvedValueOnce({ status: 'ok', feedback_id: 'fb-99' })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Consumo de Álcool')).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: 'Confirmar padrão Consumo de Álcool' }))

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        '/api/context/feedback',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            metric: 'hrv_ms',
            date_ref: '2026-09-24',
            is_helpful: true,
            factor_key: 'alcohol',
            user_rating: 'relevant',
          }),
        }),
      )
    })

    expect(screen.getByText('Obrigado pelo feedback')).toBeInTheDocument()
  })

  it('handles empty state when no associations are found', async () => {
    requestJsonMock.mockResolvedValueOnce({ total: 0, items: [] })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText(/Nenhuma associação com histórico suficiente/i)).toBeInTheDocument()
    })
  })

  it('triggers recompute when clicking Recalcular button', async () => {
    const user = userEvent.setup()
    requestJsonMock.mockResolvedValueOnce(mockResponse)
    requestJsonMock.mockResolvedValueOnce({ status: 'ok', computed_count: 1, items: [] })
    requestJsonMock.mockResolvedValueOnce(mockResponse)

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Consumo de Álcool')).toBeInTheDocument()
    })

    const recomputeBtn = screen.getByRole('button', { name: /Recalcular/i })
    await user.click(recomputeBtn)

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        '/api/context/associations/recompute',
        expect.objectContaining({ method: 'POST' })
      )
    })
  })

  it('filters by metric when clicking metric pill', async () => {
    const user = userEvent.setup()
    requestJsonMock.mockResolvedValueOnce(mockResponse)
    requestJsonMock.mockResolvedValueOnce({ total: 0, items: [] })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Consumo de Álcool')).toBeInTheDocument()
    })

    const hrvBtn = screen.getByRole('button', { name: 'HRV' })
    await user.click(hrvBtn)

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        expect.stringContaining('metric=hrv_ms')
      )
    })
  })

  it('supports Sono Profundo, Sono REM and Bateria Corporal metric tabs', async () => {
    const user = userEvent.setup()
    requestJsonMock.mockResolvedValueOnce(mockResponse)
    requestJsonMock.mockResolvedValueOnce({
      total: 1,
      items: [
        {
          id: 'pa-deep',
          target_metric: 'sleep_deep_min',
          target_metric_name: 'Sono Profundo',
          unit: 'min',
          factor: 'stress',
          factor_name: 'Estresse Diário Elevado',
          window_hours: 24,
          sample_size: 56,
          unexposed_sample_size: 186,
          mean_delta_pct: -20.9,
          mean_delta_abs: -13.0,
          exposed_mean: 49.5,
          unexposed_mean: 62.5,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Estresse Diário Elevado associado a redução de 20.9% no Sono Profundo',
          evidence_text: 'Evidência sono profundo',
          practical_takeaway:
            'Quando ocorre "estresse diário elevado", seu sono profundo cai em média 13 min (50 min vs. 1h 02m habitual).',
        },
      ],
    })
    requestJsonMock.mockResolvedValueOnce({
      total: 1,
      items: [
        {
          id: 'pa-bb',
          target_metric: 'body_battery_start',
          target_metric_name: 'Bateria Corporal',
          unit: 'pts',
          factor: 'late_bedtime',
          factor_name: 'Dormir Tarde (Madrugada)',
          window_hours: 24,
          sample_size: 70,
          unexposed_sample_size: 48,
          mean_delta_pct: -22.8,
          mean_delta_abs: -8.7,
          exposed_mean: 29.5,
          unexposed_mean: 38.2,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Dormir Tarde (Madrugada) associado a redução de 22.8% no Bateria Corporal',
          evidence_text: 'Evidência bateria',
          practical_takeaway:
            'Após "dormir tarde (madrugada)", sua bateria corporal inicia 8.7 pts mais baixa (29.5 pts vs. 38.2 pts habitual).',
        },
      ],
    })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Consumo de Álcool')).toBeInTheDocument()
    })

    expect(screen.getByRole('button', { name: 'Sono Profundo' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sono REM' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Bateria Corporal' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Sono Profundo' }))
    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(expect.stringContaining('metric=sleep_deep_min'))
    })
    expect(screen.getByText('50 min')).toBeInTheDocument()
    expect(screen.getByText('1h 03m')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Bateria Corporal' }))
    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        expect.stringContaining('metric=body_battery_start'),
      )
    })
    expect(screen.getByText('29.5 pts')).toBeInTheDocument()
    expect(screen.getByText('38.2 pts')).toBeInTheDocument()
  })

  it('toggles visibility of stable (Boa Adaptação) patterns and persists preference', async () => {
    const user = userEvent.setup()
    requestJsonMock.mockResolvedValueOnce({
      total: 2,
      items: [
        {
          id: 'pa-neg-1',
          target_metric: 'sleep_minutes',
          target_metric_name: 'Duração do Sono',
          unit: 'min',
          factor: 'stress',
          factor_name: 'Estresse Diário Elevado',
          window_hours: 24,
          sample_size: 60,
          unexposed_sample_size: 188,
          mean_delta_pct: -27.4,
          mean_delta_abs: -86.2,
          exposed_mean: 230.6,
          unexposed_mean: 316.8,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'negative',
          impact_label: 'Exige Atenção / Desgaste',
          user_feedback_balance: 0,
          headline: 'Estresse reduz sono',
          evidence_text: 'Evidência',
          practical_takeaway: 'Sono cai em média 1h 26m.',
        },
        {
          id: 'pa-neu-1',
          target_metric: 'hrv_ms',
          target_metric_name: 'HRV (VFC)',
          unit: 'ms',
          factor: 'high_activity_steps',
          factor_name: 'Dia Muito Ativo (≥10 mil passos)',
          window_hours: 24,
          sample_size: 134,
          unexposed_sample_size: 169,
          mean_delta_pct: -0.3,
          mean_delta_abs: -0.1,
          exposed_mean: 33.0,
          unexposed_mean: 33.1,
          shrinkage_factor: 1.0,
          confidence: 'high',
          impact_type: 'neutral',
          impact_label: 'Boa Adaptação / Estável',
          user_feedback_balance: 0,
          headline: 'HRV estável',
          evidence_text: 'Evidência neutra',
          practical_takeaway: 'Seu HRV permanece estável.',
        },
      ],
    })

    render(<PersonalAssociationsCard />)

    await waitFor(() => {
      expect(screen.getByText('Estresse Diário Elevado')).toBeInTheDocument()
    })

    // Padrão estável está visível por padrão com o selo Boa Adaptação / Estável
    expect(screen.getByText('Dia Muito Ativo (≥10 mil passos)')).toBeInTheDocument()
    expect(screen.getByText('Boa Adaptação / Estável')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Todos (2)' })).toBeInTheDocument()

    // Clica para ocultar padrões estáveis
    await user.click(screen.getByRole('button', { name: 'Ocultar padrões estáveis (1)' }))

    expect(localStorage.getItem('longevity-routine-hide-stable')).toBe('true')
    expect(screen.queryByText('Dia Muito Ativo (≥10 mil passos)')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Todos (1)' })).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Mostrar também padrões estáveis (1)' }),
    ).toBeInTheDocument()

    // Clicar diretamente na pílula Boa Adaptação (1) ainda permite visualizar os padrões estáveis
    await user.click(screen.getByRole('button', { name: 'Boa Adaptação (1)' }))
    expect(screen.getByText('Dia Muito Ativo (≥10 mil passos)')).toBeInTheDocument()
    expect(screen.queryByText('Estresse Diário Elevado')).not.toBeInTheDocument()

    // Voltar para Todos (1) e reexibir padrões estáveis
    await user.click(screen.getByRole('button', { name: 'Todos (1)' }))
    await user.click(screen.getByRole('button', { name: 'Mostrar também padrões estáveis (1)' }))
    expect(localStorage.getItem('longevity-routine-hide-stable')).toBe('false')
    expect(screen.getByText('Dia Muito Ativo (≥10 mil passos)')).toBeInTheDocument()
  })
})
