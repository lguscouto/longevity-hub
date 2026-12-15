import React, { useCallback, useEffect, useState } from 'react';
import { FileText, RefreshCw, Search } from 'lucide-react';
import { requestJson } from '../lib/api';
import { Button, EmptyState, ErrorState, Input, Select, StatusBadge } from './ui';
import type { StatusVariant } from './ui/StatusBadge';

export interface SyncLogEntry {
  timestamp: string;
  level: string;
  origin?: string | null;
  source?: string | null;
  event?: string | null;
  status?: string | null;
  error_type?: string | null;
  duration_s?: number | null;
  message: string;
}

interface SyncLogsResponse {
  entries: SyncLogEntry[];
  total_returned: number;
  available_levels: string[];
}

const SOURCE_LABELS: Record<string, string> = {
  zepp: 'Zepp',
  google_health: 'Google Health',
  hevy: 'Hevy',
  kdm: 'KDM',
  lock: 'Lock',
  reconcile: 'Reconciliação',
  sync: 'Geral',
};

const ORIGIN_LABELS: Record<string, string> = {
  http: 'Manual (UI)',
  'http-zepp': 'Manual (Zepp)',
  'http-google': 'Manual (Google)',
  'http-hevy': 'Manual (Hevy)',
  scheduled: 'Agendado',
  webhook: 'Webhook',
  startup: 'Inicialização',
};

function levelVariant(level: string): StatusVariant {
  const norm = level.toUpperCase();
  if (norm === 'ERROR' || norm === 'CRITICAL') return 'error';
  if (norm === 'WARNING') return 'warning';
  return 'info';
}

function levelLabel(level: string): string {
  const norm = level.toUpperCase();
  if (norm === 'ERROR' || norm === 'CRITICAL') return 'Erro';
  if (norm === 'WARNING') return 'Aviso';
  return 'Info';
}

export const SyncLogsPanel: React.FC = () => {
  const [entries, setEntries] = useState<SyncLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [levelFilter, setLevelFilter] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');
  const [searchText, setSearchText] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(searchText.trim()), 250);
    return () => clearTimeout(timer);
  }, [searchText]);

  const fetchLogs = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({ limit: '100' });
        if (levelFilter) params.set('level', levelFilter);
        if (sourceFilter) params.set('source', sourceFilter);
        if (debouncedQuery) params.set('q', debouncedQuery);

        const data = await requestJson<SyncLogsResponse>(
          `/api/pipeline-runs/logs?${params.toString()}`,
          { signal, cache: 'no-store' }
        );
        if (!signal?.aborted) {
          setEntries(Array.isArray(data?.entries) ? data.entries : []);
        }
      } catch (err) {
        if (signal?.aborted) return;
        setError(
          err instanceof Error
            ? err.message
            : 'Não foi possível carregar os logs de sincronização.'
        );
        setEntries([]);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [levelFilter, sourceFilter, debouncedQuery]
  );

  useEffect(() => {
    const controller = new AbortController();
    void fetchLogs(controller.signal);
    return () => controller.abort();
  }, [fetchLogs]);

  return (
    <section
      aria-label="Logs detalhados de sincronização"
      className="surface-panel rounded-radius-xl p-5 sm:p-6 border border-border-default space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-content-primary flex items-center gap-2">
            <FileText className="h-5 w-5 text-brand shrink-0" aria-hidden="true" />
            <span>Logs de Sincronização</span>
          </h3>
          <p className="text-xs text-content-secondary mt-1">
            Registros sanitizados de sincronizações manuais, agendadas, webhooks e contenções de lock.
          </p>
        </div>

        <Button
          type="button"
          variant="secondary"
          size="sm"
          leftIcon={RefreshCw}
          onClick={() => void fetchLogs()}
          loading={loading}
          loadingText="Consultando..."
          aria-label="Atualizar logs de sincronização"
        >
          Atualizar
        </Button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
        <div className="sm:col-span-6">
          <Input
            type="search"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Buscar erro, etapa, lock, timeout, 401..."
            aria-label="Buscar nos logs de sincronização"
            leftIcon={<Search className="h-4 w-4" aria-hidden="true" />}
          />
        </div>

        <div className="sm:col-span-3">
          <Select
            value={levelFilter}
            onChange={(e) => setLevelFilter(e.target.value)}
            aria-label="Filtrar por nível do log"
          >
            <option value="">Todos os níveis</option>
            <option value="ERROR">Somente erros</option>
            <option value="WARNING">Avisos e contenções</option>
            <option value="INFO">Informativos</option>
          </Select>
        </div>

        <div className="sm:col-span-3">
          <Select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            aria-label="Filtrar por origem do log"
          >
            <option value="">Todas as etapas</option>
            <option value="zepp">Zepp</option>
            <option value="google_health">Google Health</option>
            <option value="hevy">Hevy</option>
            <option value="lock">Lock ocupado</option>
            <option value="reconcile">Reconciliação</option>
            <option value="sync">Geral</option>
          </Select>
        </div>
      </div>

      {error && (
        <ErrorState
          title="Falha ao consultar os logs"
          message={error}
          onRetry={() => void fetchLogs()}
        />
      )}

      {!error && loading && entries.length === 0 && (
        <div role="status" className="py-8 text-center text-sm text-content-secondary">
          Carregando logs de sincronização…
        </div>
      )}

      {!error && !loading && entries.length === 0 && (
        <EmptyState
          icon={FileText}
          title="Nenhum registro encontrado"
          description="Ajuste os filtros ou execute uma sincronização para visualizar os eventos aqui."
        />
      )}

      {!error && entries.length > 0 && (
        <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
          {entries.map((entry, idx) => (
            <article
              key={`${entry.timestamp}-${entry.event || 'log'}-${idx}`}
              className="rounded-radius-md border border-border-default bg-surface-card p-3 space-y-1.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <StatusBadge variant={levelVariant(entry.level)} size="sm">
                    {levelLabel(entry.level)}
                  </StatusBadge>
                  {entry.source && (
                    <span className="text-xs font-semibold text-content-primary">
                      {SOURCE_LABELS[entry.source] ?? entry.source}
                    </span>
                  )}
                  {entry.origin && (
                    <span className="text-xs text-content-secondary">
                      · {ORIGIN_LABELS[entry.origin] ?? entry.origin}
                    </span>
                  )}
                  {entry.error_type && (
                    <span className="font-mono text-xs text-state-alert">
                      ({entry.error_type})
                    </span>
                  )}
                  {typeof entry.duration_s === 'number' && (
                    <span className="font-mono text-xs text-content-secondary tabular-nums">
                      · {entry.duration_s.toFixed(1)}s
                    </span>
                  )}
                </div>
                <time className="font-mono text-xs text-content-secondary tabular-nums whitespace-nowrap">
                  {entry.timestamp}
                </time>
              </div>
              <p className="text-xs sm:text-sm text-content-primary break-words leading-relaxed">
                {entry.message}
              </p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
};
