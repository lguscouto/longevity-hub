import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { SyncLogsPanel } from './SyncLogsPanel';
import { requestJson } from '../lib/api';

vi.mock('../lib/api', () => ({
  requestJson: vi.fn(),
}));

describe('SyncLogsPanel', () => {
  beforeEach(() => {
    vi.mocked(requestJson).mockReset();
  });

  it('carrega e exibe logs sanitizados com filtros por nível e origem', async () => {
    vi.mocked(requestJson).mockResolvedValue({
      entries: [
        {
          timestamp: '2026-12-15 14:35:00',
          level: 'ERROR',
          origin: 'http',
          source: 'zepp',
          event: 'source_failed',
          status: 'error',
          error_type: 'ZeppCloudFetchError',
          duration_s: 14.2,
          message: 'Falha na sincronização Zepp: timeout ao coletar dados.',
        },
        {
          timestamp: '2026-12-15 14:30:00',
          level: 'WARNING',
          origin: 'http',
          source: 'lock',
          event: 'lock_busy',
          status: 'lock_busy',
          message: 'Sincronização recusada (HTTP 409): lock ocupado (reconciliação/backup de inicialização).',
        },
      ],
      total_returned: 2,
      available_levels: ['ERROR', 'WARNING', 'INFO'],
    });

    render(<SyncLogsPanel />);

    expect(await screen.findByText(/Falha na sincronização Zepp: timeout/)).toBeInTheDocument();
    expect(screen.getByText('(ZeppCloudFetchError)')).toBeInTheDocument();
    expect(screen.getByText(/14\.2s/)).toBeInTheDocument();
    expect(screen.getByText(/Sincronização recusada \(HTTP 409\): lock ocupado/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Filtrar por nível do log'), {
      target: { value: 'ERROR' },
    });

    await waitFor(() => {
      const urls = vi.mocked(requestJson).mock.calls.map(([u]) => String(u));
      expect(urls.some((u) => u.includes('level=ERROR'))).toBe(true);
    });

    fireEvent.change(screen.getByLabelText('Filtrar por origem do log'), {
      target: { value: 'lock' },
    });

    await waitFor(() => {
      const urls = vi.mocked(requestJson).mock.calls.map(([u]) => String(u));
      expect(urls.some((u) => u.includes('source=lock'))).toBe(true);
    });
  });

  it('exibe estado vazio quando não há registros', async () => {
    vi.mocked(requestJson).mockResolvedValue({
      entries: [],
      total_returned: 0,
      available_levels: ['ERROR', 'WARNING', 'INFO'],
    });

    render(<SyncLogsPanel />);

    expect(await screen.findByText('Nenhum registro encontrado')).toBeInTheDocument();
  });

  it('exibe erro explícito com opção de tentar novamente quando a API falha', async () => {
    vi.mocked(requestJson).mockRejectedValueOnce(new Error('Serviço indisponível'));

    render(<SyncLogsPanel />);

    expect(await screen.findByText('Falha ao consultar os logs')).toBeInTheDocument();
    expect(screen.getByText('Serviço indisponível')).toBeInTheDocument();
  });
});
