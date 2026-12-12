import React, { useEffect, useState } from 'react';
import {
  ShieldCheck,
  Activity,
  RefreshCw,
  Dumbbell,
} from 'lucide-react';
import { ProfileData } from './ProfileTypes';
import { StatusBadge, Button } from '../ui';
import { requestJson } from '../../lib/api';
import { formatIsoDatePtBr } from '../../lib/formatters';
import { profileDateFormatter } from '../../lib/profileDate';

type SourceStatus = {
  status: string | null;
  last_attempt: string | null;
  last_success: string | null;
  latest_data: string | null;
  recovery: 'retry' | 'wait' | 'configure' | null;
};
type SyncDetails = {
  last_attempt_status?: string | null;
  sources?: Partial<Record<'zepp' | 'google_health' | 'hevy', SourceStatus>>;
};

const LABELS: Record<string, string> = {
  success: 'Concluída',
  no_new_data: 'Sem dados novos',
  partial: 'Parcial',
  error: 'Falhou',
  running: 'Em andamento',
  interrupted: 'Interrompida',
  not_configured: 'Configuração ausente',
};

const RECOVERY: Record<NonNullable<SourceStatus['recovery']>, string> = {
  retry: 'Confira a conexão e tente sincronizar novamente.',
  wait: 'Aguarde a conclusão da tentativa em andamento.',
  configure: 'Configure esta integração para sincronizar.',
};

function SyncSourceStatus({ data, timeZone }: { data?: SourceStatus; timeZone?: string | null }) {
  if (!data) return null;
  const formatter = profileDateFormatter(timeZone, { dateStyle: 'short', timeStyle: 'short' });
  const time = (value: string | null) => {
    if (!value) return '—';
    const date = new Date(value.includes('T') ? value : value.replace(' ', 'T') + 'Z');
    return Number.isFinite(date.getTime()) ? formatter.format(date) : '—';
  };
  return (
    <div className="mb-3 space-y-1 text-xs text-slate-600 dark:text-slate-400">
      <p className="font-semibold text-slate-800 dark:text-slate-100">{LABELS[data.status ?? ''] ?? 'Sem histórico de sincronização'}</p>
      <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 tabular-nums">
        <dt>Última tentativa</dt><dd>{time(data.last_attempt)}</dd>
        <dt>Último sucesso</dt><dd>{time(data.last_success)}</dd>
        <dt>Dado mais recente</dt><dd>{formatIsoDatePtBr(data.latest_data)}</dd>
      </dl>
      {data.recovery && <p>{RECOVERY[data.recovery]}</p>}
    </div>
  );
}

export interface ProfileIntegrationsSectionProps {
  profile: ProfileData;
  onOpenGoogleHealthModal?: () => void;
  onSyncZepp?: (full?: boolean) => void;
  isSyncingZepp?: boolean;
  onSyncGoogleHealth?: () => void;
  isSyncingGoogle?: boolean;
}

export const ProfileIntegrationsSection: React.FC<ProfileIntegrationsSectionProps> = ({
  profile,
  onOpenGoogleHealthModal,
  onSyncZepp,
  isSyncingZepp = false,
  onSyncGoogleHealth,
  isSyncingGoogle = false,
}) => {
  const [details, setDetails] = useState<SyncDetails | null>(null);
  const [revision, setRevision] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setError(false);
    requestJson<SyncDetails>('/api/sync/status?details=true', { signal: controller.signal, cache: 'no-store' })
      .then(data => { if (!controller.signal.aborted) setDetails(data); })
      .catch(() => { if (!controller.signal.aborted) setError(true); })
      .finally(() => { if (!controller.signal.aborted) setIsLoading(false); });
    return () => controller.abort();
  }, [isSyncingZepp, isSyncingGoogle, revision]);

  return (
    <div className="space-y-6 animate-fadeIn" role="region" aria-label="Integrações e dispositivos">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
            Fontes de dados e dispositivos conectados
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Conecte sensores e dispositivos para sincronizar métricas de frequência cardíaca, sono e recuperação.
          </p>
        </div>
        <Button variant="secondary" size="sm" leftIcon={RefreshCw} loading={isLoading} loadingText="Consultando…" onClick={() => setRevision(value => value + 1)}>
          Atualizar estado
        </Button>
      </div>

      {error && <p role="alert" className="text-sm text-rose-700 dark:text-rose-300">Não foi possível consultar o estado das fontes.</p>}
      {details?.last_attempt_status === 'lock_busy' && (
        <p role="status" className="text-sm text-amber-800 dark:text-amber-300">Outra sincronização ocupava o sistema na última tentativa. Aguarde a conclusão e tente novamente.</p>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Card Zepp OS */}
        <div className="p-5 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-radius-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                  <Activity className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-slate-900 dark:text-white">Zepp OS (Amazfit)</h4>
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400 mb-4 leading-relaxed">
              Origem principal para frequência cardíaca de repouso, HRV, fases do sono e passos.
            </p>
            <SyncSourceStatus data={details?.sources?.zepp} timeZone={profile.timezone} />
          </div>

          <div className="flex flex-wrap gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
            {onSyncZepp && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => onSyncZepp(false)}
                loading={isSyncingZepp}
                loadingText="Sincronizando..."
                leftIcon={RefreshCw}
                className="bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold"
              >
                Sincronizar Zepp
              </Button>
            )}
            {onSyncZepp && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => onSyncZepp(true)}
                disabled={isSyncingZepp}
              >
                Sincronizar tudo
              </Button>
            )}
          </div>
        </div>

        {/* Card Google Health Connect */}
        <div className="p-5 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-radius-md bg-blue-500/10 text-blue-600 dark:text-blue-400">
                  <ShieldCheck className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-slate-900 dark:text-white">Google Health</h4>
                  <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                    Pixel Watch e Health Connect · API v4
                  </span>
                </div>
              </div>
              {profile.google_connected ? (
                <StatusBadge variant="success">Conectado</StatusBadge>
              ) : (
                <StatusBadge variant="neutral">Não Conectado</StatusBadge>
              )}
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400 mb-4 leading-relaxed">
              Sincronização de biomarcadores adicionais, agregação de dispositivos e redundância dos dados.
            </p>
            <SyncSourceStatus data={details?.sources?.google_health} timeZone={profile.timezone} />
          </div>

          <div className="flex flex-wrap gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
            {profile.google_connected ? (
              <>
                {onSyncGoogleHealth && (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={onSyncGoogleHealth}
                    loading={isSyncingGoogle}
                    loadingText="Sincronizando..."
                    leftIcon={RefreshCw}
                    className="bg-blue-600 hover:bg-blue-500 text-white font-bold"
                  >
                    Sincronizar Google Health
                  </Button>
                )}
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={onOpenGoogleHealthModal}
                >
                  Configurações Google
                </Button>
              </>
            ) : (
              <Button
                variant="primary"
                size="sm"
                onClick={onOpenGoogleHealthModal}
                className="bg-blue-600 hover:bg-blue-500 text-white font-bold"
              >
                Conectar Google Health
              </Button>
            )}
          </div>
        </div>

        {/* Card Hevy */}
        <div className="p-5 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs flex flex-col justify-between md:col-span-2">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-radius-md bg-violet-500/10 text-violet-600 dark:text-violet-400">
                  <Dumbbell className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-slate-900 dark:text-white">Hevy (Treinos de Força)</h4>
                  <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                    Cargas, séries e volume muscular
                  </span>
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400 mb-4 leading-relaxed">
              Importação contínua de treinos de musculação e hipertrofia para cálculo de carga crônica e manutenção da massa magra.
            </p>
            <SyncSourceStatus data={details?.sources?.hevy} timeZone={profile.timezone} />
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-slate-100 dark:border-slate-800 text-xs">
            <span className="text-slate-500 dark:text-slate-400">Gerenciado nas Configurações Centrais</span>
          </div>
        </div>
      </div>
    </div>
  );
};
