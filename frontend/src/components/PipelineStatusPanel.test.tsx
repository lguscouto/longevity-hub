import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

import { PipelineStatusPanel, PipelineRun } from './PipelineStatusPanel'

describe('PipelineStatusPanel', () => {
  it('shows "Nenhuma fonte encontrada" when runs list is empty and not loading', () => {
    render(
      <PipelineStatusPanel
        runs={[]}
        loading={false}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText('Nenhuma fonte encontrada')).toBeInTheDocument()
    expect(screen.getByText(/Sync Zepp/)).toBeInTheDocument()
  })

  it('shows loading state', () => {
    render(
      <PipelineStatusPanel
        runs={[]}
        loading={true}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText('Carregando histórico...')).toBeInTheDocument()
  })

  it('renders successful runs with records inserted', () => {
    const runs: PipelineRun[] = [
      { source: 'Zepp', run_at: '2026-07-30T10:00:00', records_inserted: 150, status: 'sucesso', log_summary: 'Importados 150 registros' },
    ]
    render(
      <PipelineStatusPanel
        runs={runs}
        loading={false}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText(/Zepp/)).toBeInTheDocument()
    expect(screen.getByText('Sucesso')).toBeInTheDocument()
    expect(screen.getByText(/150 recs/)).toBeInTheDocument()
  })

  it('shows "0 registros válidos" for a successful run with zero records', () => {
    const runs: PipelineRun[] = [
      { source: 'Zepp', run_at: '2026-07-30T10:00:00', records_inserted: 0, status: 'sucesso', log_summary: '0 registros novos' },
    ]
    render(
      <PipelineStatusPanel
        runs={runs}
        loading={false}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText('0 registros válidos')).toBeInTheDocument()
    expect(screen.getByText('Sucesso')).toBeInTheDocument()
  })

  it('shows "Falha" badge and error message for failed runs', () => {
    const runs: PipelineRun[] = [
      { source: 'GoogleFit', run_at: '2026-07-30T10:00:00', records_inserted: 0, status: 'erro', log_summary: 'Arquivo não encontrado' },
    ]
    render(
      <PipelineStatusPanel
        runs={runs}
        loading={false}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText('Falha')).toBeInTheDocument()
    expect(screen.getByText('Arquivo não encontrado').closest('p')).toBeInTheDocument()
  })

  it('renders multiple runs from different sources', () => {
    const runs: PipelineRun[] = [
      { source: 'Zepp', run_at: '2026-07-30T10:00:00', records_inserted: 100, status: 'sucesso', log_summary: 'Zepp ok' },
      { source: 'GoogleFit', run_at: '2026-07-30T09:00:00', records_inserted: 0, status: 'erro', log_summary: 'Falha na importação' },
    ]
    render(
      <PipelineStatusPanel
        runs={runs}
        loading={false}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText('Sucesso')).toBeInTheDocument()
    expect(screen.getByText('Falha')).toBeInTheDocument()
    expect(screen.getByText(/100 recs/)).toBeInTheDocument()
  })

  it('renders interrupted, lock_busy and uppercase SUCESSO states with full messages', () => {
    const runs: PipelineRun[] = [
      {
        id: 3,
        source: 'SyncAll',
        run_at: '2026-12-15 17:04:45',
        records_inserted: 0,
        status: 'interrupted',
        log_summary: 'Sincronização interrompida na etapa Zepp antes da conclusão (origem: interface web).',
      },
      {
        id: 2,
        source: 'SyncLock',
        run_at: '2026-12-15 15:14:52',
        records_inserted: 0,
        status: 'lock_busy',
        log_summary: 'Sincronização bloqueada: outra operação ocupava o lock (origem: interface web).',
      },
      {
        id: 1,
        source: 'ScheduledSync',
        run_at: '2026-12-15 10:06:37',
        records_inserted: 0,
        status: 'SUCESSO',
        log_summary: 'Sincronização agendada concluída em 394.8s. Status: SUCESSO.',
      },
    ]
    render(
      <PipelineStatusPanel
        runs={runs}
        loading={false}
        onRefresh={vi.fn()}
      />,
    )

    expect(screen.getByText('Interrompida')).toBeInTheDocument()
    expect(screen.getByText('Lock ocupado')).toBeInTheDocument()
    expect(screen.getByText('Sucesso')).toBeInTheDocument()
    expect(screen.getByText(/etapa Zepp antes da conclusão/)).toBeInTheDocument()
    expect(screen.getByText(/outra operação ocupava o lock/)).toBeInTheDocument()
    expect(screen.getByText(/Sincronização agendada concluída/)).toBeInTheDocument()
  })
})
