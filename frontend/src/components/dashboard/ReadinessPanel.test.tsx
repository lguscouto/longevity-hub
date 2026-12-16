import React from 'react'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { requestJson } from '../../lib/api'
import { ReadinessPanel } from './ReadinessPanel'
import { HealthHeatmap, WeeklySummary } from './HubFollowup'

vi.mock('../../lib/api', () => ({ requestJson: vi.fn() }))

describe('dashboard Longevidade Hub 3.0', () => {
  beforeEach(() => vi.mocked(requestJson).mockReset())

  it('mantém o valor visível e não cria nota para uma observação não verificável', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      date_ref: '2026-11-27', score: null, label: 'Dados insuficientes', classification: null,
      state: 'insufficient_data', confidence: 'unavailable', confidence_index: 0,
      primary_action: 'Confira a cobertura dos sinais antes de ajustar a atividade.',
      factors: [], limitations: ['VFC RMSSD: quality_unverified'], components: [],
      comparisons: { previous_day: { score: null, delta: null }, previous_7_days: { average: null, days_with_score: 0, delta: null } },
      indicators: {
        hrv_ms: {
          metric_key: 'hrv_ms', label: 'VFC RMSSD', value: 31, unit: 'ms', score: null,
          classification: null, status: 'quality_unverified', confidence: 'unavailable',
          source: 'Zepp', method: 'RMSSD_mean', baseline: null, reference: null,
          metric_provenance: { quality_status: 'not_verifiable', observed_at: '2026-11-28T10:00:00Z' },
          sparkline: [],
        },
      },
    })

    render(<ReadinessPanel selectedDate="2026-11-27" />)

    expect(await screen.findByRole('heading', { name: 'Dados insuficientes' })).toBeInTheDocument()
    expect(screen.getByText('31 ms')).toBeInTheDocument()
    expect(screen.getByLabelText('Sinais principais')).toHaveTextContent('Sem verificação')
    expect(screen.getByText('Origem ou qualidade não verificável')).toBeInTheDocument()
    expect(screen.queryByText('Não foi possível carregar')).not.toBeInTheDocument()
    expect(screen.getByText(/quality_unverified/)).toBeInTheDocument()
  })

  it('organiza prontidão, fatores, componentes com barras, comparações e orientação', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      date_ref: '2026-11-27', score: 58, label: 'Baixa', classification: 'Baixa',
      state: 'recover', confidence: 'medium', confidence_index: 72,
      primary_action: 'Priorize o descanso e avalie sua disposição antes de ajustar a intensidade.',
      factors: [
        { metric: 'sleep_minutes', label: 'Sono', impact: 'negative', contribution: -12, change_pct: -18 },
        { metric: 'hrv_ms', label: 'VFC RMSSD', impact: 'negative', contribution: -8, change_pct: -12 },
      ],
      limitations: [],
      components: [
        { metric_key: 'sleep_minutes', weight: 0.35, score: 53 },
        { metric_key: 'hrv_ms', weight: 0.3, score: 48 },
        { metric_key: 'rhr_bpm', weight: 0.25, score: 59 },
        { metric_key: 'energy_perceived', weight: 0.1, score: 72 },
      ],
      comparisons: {
        previous_day: { score: 54, delta: 4 },
        previous_7_days: { average: 56.5, days_with_score: 6, delta: 1.5 },
      },
      coverage: { objective_components: 3, objective_weight: 0.9, status: 'complete' },
      indicators: {
        sleep_minutes: { metric_key: 'sleep_minutes', label: 'Duração do sono', value: 390, unit: 'min', score: 53, classification: 'Baixa', status: 'scored', confidence: 'medium' },
        hrv_ms: { metric_key: 'hrv_ms', label: 'VFC RMSSD', value: 19, unit: 'ms', score: 48, classification: 'Baixa', status: 'scored', confidence: 'medium' },
        rhr_bpm: { metric_key: 'rhr_bpm', label: 'FC de repouso', value: 62, unit: 'bpm', score: 59, classification: 'Baixa', status: 'scored', confidence: 'medium' },
        energy_perceived: { metric_key: 'energy_perceived', label: 'Energia percebida', value: 3, unit: '1–5', score: 72, classification: 'Regular', status: 'scored', confidence: 'medium' },
      },
    })

    const onToggleFavorite = vi.fn()
    render(<ReadinessPanel selectedDate="2026-11-27" favoriteMetrics={['hrv_ms']} onToggleFavorite={onToggleFavorite} />)

    expect(await screen.findByRole('heading', { name: 'Baixa' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Prontidão diária 58 de 100' })).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Pontuação de Sono' })).toHaveAttribute('aria-valuenow', '53')
    expect(screen.getByText('53/100')).toBeInTheDocument()
    expect(screen.getByText(/Atenção: Sono, VFC RMSSD/)).toBeInTheDocument()
    expect(screen.getByText('54/100 · +4 pontos')).toBeInTheDocument()
    expect(screen.getByText('Orientação do dia')).toBeInTheDocument()
    expect(screen.getByText(/Priorize o descanso/)).toBeInTheDocument()
    expect(screen.getAllByRole('article').map(article => article.getAttribute('aria-label'))[0]).toBe('VFC RMSSD')
    const favoriteButton = screen.getByRole('button', { name: 'Remover VFC RMSSD dos favoritos' })
    expect(favoriteButton).toHaveAttribute('aria-pressed', 'true')
    fireEvent.click(favoriteButton)
    expect(onToggleFavorite).toHaveBeenCalledWith('hrv_ms')
    fireEvent.click(screen.getByRole('button', { name: 'Adicionar Prontidão diária aos favoritos' }))
    expect(onToggleFavorite).toHaveBeenCalledWith('readiness')
  })

  it('mantém a apresentação noturna para a versão 2.1 e explica o débito de sono recente', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      date_ref: '2026-11-30', score: 68, label: 'Regular', classification: 'Regular',
      state: 'moderate', confidence: 'moderate', confidence_index: 70,
      method_version: 'health-scoring@2.1.0',
      primary_action: 'A noite atual atingiu sua meta de sono. O déficit de noites anteriores ainda reduz a prontidão em 2,24 pontos.',
      factors: [{ metric: 'sleep_history', label: 'Déficit de sono recente (1 noite abaixo da meta)', impact: 'negative', contribution: -2.24 }],
      limitations: [],
      components: [
        { metric_key: 'sleep_composite', weight: 35 / 90, score: 46 },
        { metric_key: 'hrv_nightly', weight: 30 / 90, score: 85 },
        { metric_key: 'readiness_heart_rate', weight: 25 / 90, score: 85 },
      ],
      coverage: { objective_components: 3, objective_weight: 1, status: 'complete' },
      comparisons: { previous_day: { score: 67, delta: 1 }, previous_7_days: { average: null, days_with_score: 0, delta: null } },
      indicators: {
        sleep_composite: { metric_key: 'sleep_composite', label: 'Sono', value: 420, unit: 'min', score: 46, classification: 'Baixa', status: 'eligible', confidence: 'medium' },
        hrv_nightly: { metric_key: 'hrv_nightly', label: 'VFC · RMSSD noturno', value: 42, unit: 'ms', score: 85, classification: 'Boa', status: 'eligible', confidence: 'medium' },
        readiness_heart_rate: { metric_key: 'readiness_heart_rate', label: 'FC média na janela de sono', value: 62, unit: 'bpm', score: 85, classification: 'Boa', status: 'eligible', confidence: 'medium' },
      },
    })

    render(<ReadinessPanel selectedDate="2026-11-30" />)

    expect(await screen.findByRole('heading', { name: 'Regular' })).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Pontuação de Sono' })).toBeInTheDocument()
    expect(screen.getByText(/Atenção: Déficit de sono recente/)).toBeInTheDocument()
    expect(screen.getByText(/reduz a prontidão em 2,24 pontos/)).toBeInTheDocument()
  })

  it('distingue dia sem observação de um valor presente sem nota no calendário', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      label: 'Prontidão diária',
      points: [
        { date_ref: '2026-11-01', value: null, status: 'no_observation', observed_value: null, has_observation: false },
        { date_ref: '2026-11-02', value: null, status: 'quality_unverified', observed_value: 31, has_observation: true },
        { date_ref: '2026-11-03', value: 33, status: 'scored', observed_value: 33, has_observation: true },
      ],
    })

    render(<HealthHeatmap selectedDate="2026-11-03" onSelectDate={() => {}} />)

    expect(await screen.findByRole('button', { name: /01 de nov.*sem dados/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /02 de nov.*dado sem nota/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /03 de nov.*33\/100/i })).toBeInTheDocument()
  })

  it('exibe comparação e exporta o resumo semanal com sono elegível', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      week_start: '2026-11-23', week_end: '2026-11-29', in_progress: true,
      average_readiness: 65, previous_week: {
        average_readiness: 60, comparable_days: 5, delta: 5, comparable: true,
      },
      coverage: { days_with_readiness: 5, scored_days: 6, days_elapsed: 6, comparable_method: true },
      days: [
        { date_ref: '2026-11-27', readiness: 65, sleep_minutes: 480, sleep_eligible: true, workout_count: null },
        { date_ref: '2026-11-28', readiness: null, sleep_minutes: 600, sleep_eligible: false, workout_count: null },
      ],
      training: {
        session_count: 2, record_count: 2, sources: ['Hevy', 'Zepp'],
        source_counts: [{ source: 'Hevy', records: 1 }, { source: 'Zepp', records: 1 }],
        deduplication: 'not_cross_source_deduplicated',
      },
      checkin_days: 1,
      report_markdown: '# Resumo semanal de saúde\nDados sintéticos.',
    })

    render(<WeeklySummary selectedDate="2026-11-28" />)

    expect(await screen.findByText('65/100')).toBeInTheDocument()
    expect(screen.getByText(/Semana anterior: 60\/100 · \+5 pontos/)).toBeInTheDocument()
    expect(screen.getByText('8h 00min')).toBeInTheDocument()
    expect(screen.getByText('1/6 noites elegíveis')).toBeInTheDocument()
    expect(screen.getByText(/sem deduplicação cruzada/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Baixar relatório semanal em Markdown' })).toHaveAttribute(
      'download', 'longevidade-resumo-2026-11-23.md',
    )
  })

  it('renderiza o resumo semanal Forma Viva com adesão em 7 cápsulas e explica noites observadas não elegíveis', async () => {
    vi.mocked(requestJson).mockResolvedValueOnce({
      week_start: '2026-10-19', week_end: '2026-10-25', in_progress: true,
      average_readiness: 76,
      previous_week: { average_readiness: 79.5, comparable_days: 6, delta: null, comparable: false },
      coverage: { days_with_readiness: 2, scored_days: 2, days_elapsed: 2, comparable_method: true },
      days: [
        { date_ref: '2026-10-19', readiness: 75, readiness_comparable: true, sleep_minutes: 370, sleep_eligible: false, sleep_status: 'not_verifiable', checkin: false, step_adherence: true, workout_count: 1 },
        { date_ref: '2026-10-20', readiness: 77, readiness_comparable: true, sleep_minutes: 385, sleep_eligible: false, sleep_status: 'not_verifiable', checkin: true, step_adherence: false, workout_count: 0 },
      ],
      training: {
        session_count: 1, record_count: 1, sources: ['Hevy'],
        source_counts: [{ source: 'Hevy', records: 1 }],
        deduplication: 'not_cross_source_deduplicated',
      },
      checkin_days: 1,
      step_adherence: { eligible_days: 2, days_meeting_goal: 1 },
      report_markdown: '# Resumo semanal',
    })

    render(<WeeklySummary selectedDate="2026-10-20" formaViva onSelectDate={() => {}} />)

    const adherence = await screen.findByLabelText('Adesão semanal')
    expect(within(adherence).getByText('Adesão semanal')).toBeInTheDocument()
    expect(within(adherence).getAllByText('1/2 dias')).toHaveLength(2)
    expect(within(adherence).getByText('50% dos dias decorridos com check-in.')).toBeInTheDocument()
    expect(screen.getByRole('listitem', { name: 'Seg: sem check-in' })).toBeInTheDocument()
    expect(screen.getByRole('listitem', { name: 'Ter: check-in registrado' })).toBeInTheDocument()
    expect(screen.getByRole('listitem', { name: 'Qua: dia futuro' })).toBeInTheDocument()
    expect(screen.getByText(/2 noites observadas fora da média estrita/i)).toBeInTheDocument()
  })
})
