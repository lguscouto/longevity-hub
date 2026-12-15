import React from 'react';
import {
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Clock,
  Cloud,
  CloudOff,
  KeyRound,
  ChevronDown,
} from 'lucide-react';
import { STALE_THRESHOLDS } from '../../lib/dataSemantics';

export type SyncState =
  | 'never'
  | 'syncing'
  | 'success'
  | 'partial'
  | 'interrupted'
  | 'error'
  | 'expired'
  | 'disconnected'
  | 'unavailable'
  | 'stale';

export interface SyncStatusBadgeProps {
  state: SyncState;
  sourceLabel?: string;
  lastSyncTime?: string | null;
  dataCoveredUntil?: string | null;
  partialCount?: {
    imported: number;
    unprocessable: number;
  };
  errorMessage?: string | null;
  onClick?: () => void;
  disabled?: boolean;
  compact?: boolean;
  hideMobileLabel?: boolean;
  wrapLabel?: boolean;
  className?: string;
}

interface StateConfig {
  label: string;
  badgeLabel: string;
  icon: React.ComponentType<{ className?: string }>;
  containerClass: string;
  iconClass: string;
  textClass: string;
  ariaDescription: string;
}

const STATE_CONFIGS: Record<SyncState, StateConfig> = {
  unavailable: {
    label: 'Estado da sincronização indisponível',
    badgeLabel: 'Estado indisponível',
    icon: CloudOff,
    containerClass: 'bg-slate-100 dark:bg-slate-800/80 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300',
    iconClass: 'text-slate-500 dark:text-slate-400',
    textClass: 'text-slate-700 dark:text-slate-300',
    ariaDescription: 'Não foi possível carregar o estado da sincronização.',
  },
  never: {
    label: 'Nunca sincronizado',
    badgeLabel: 'Não sincronizado',
    icon: Cloud,
    containerClass:
      'bg-slate-100 dark:bg-slate-800/80 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300',
    iconClass: 'text-slate-500 dark:text-slate-400',
    textClass: 'text-slate-700 dark:text-slate-300',
    ariaDescription: 'Nenhuma sincronização foi realizada ainda.',
  },
  syncing: {
    label: 'Sincronizando...',
    badgeLabel: 'Sincronizando',
    icon: RefreshCw,
    containerClass:
      'bg-cyan-50 dark:bg-cyan-950/40 border-cyan-200 dark:border-cyan-800/60 text-cyan-800 dark:text-cyan-300',
    iconClass: 'text-cyan-600 dark:text-cyan-400 animate-spin',
    textClass: 'text-cyan-800 dark:text-cyan-300 font-semibold',
    ariaDescription: 'Sincronização em andamento com as fontes de saúde.',
  },
  success: {
    label: 'Sincronizado',
    badgeLabel: 'Sincronizado',
    icon: CheckCircle2,
    containerClass:
      'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800/60 text-emerald-800 dark:text-emerald-300',
    iconClass: 'text-emerald-600 dark:text-emerald-400',
    textClass: 'text-emerald-800 dark:text-emerald-300 font-semibold',
    ariaDescription: 'Fontes de dados sincronizadas com sucesso.',
  },
  partial: {
    label: 'Sincronizado com pendências',
    badgeLabel: 'Sucesso parcial',
    icon: AlertTriangle,
    containerClass:
      'bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800/60 text-amber-800 dark:text-amber-300',
    iconClass: 'text-amber-600 dark:text-amber-400',
    textClass: 'text-amber-800 dark:text-amber-300 font-semibold',
    ariaDescription: 'Sincronização concluída parcialmente com registros não processados.',
  },
  interrupted: {
    label: 'Sincronização interrompida',
    badgeLabel: 'Interrompida',
    icon: AlertTriangle,
    containerClass:
      'bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800/60 text-amber-800 dark:text-amber-300',
    iconClass: 'text-amber-600 dark:text-amber-400',
    textClass: 'text-amber-800 dark:text-amber-300 font-semibold',
    ariaDescription: 'A sincronização anterior foi interrompida antes de concluir.',
  },
  error: {
    label: 'Falha na sincronização',
    badgeLabel: 'Erro',
    icon: AlertCircle,
    containerClass:
      'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800/60 text-rose-800 dark:text-rose-300',
    iconClass: 'text-rose-600 dark:text-rose-400',
    textClass: 'text-rose-800 dark:text-rose-300 font-semibold',
    ariaDescription: 'Ocorreu um erro ao sincronizar as fontes de dados.',
  },
  expired: {
    label: 'Token expirado',
    badgeLabel: 'Conectar',
    icon: KeyRound,
    containerClass:
      'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800/60 text-rose-800 dark:text-rose-300',
    iconClass: 'text-rose-600 dark:text-rose-400',
    textClass: 'text-rose-800 dark:text-rose-300 font-semibold',
    ariaDescription: 'A autorização de acesso expirou. Conecte novamente para continuar sincronizando seus dados.',
  },
  disconnected: {
    label: 'Fonte desconectada',
    badgeLabel: 'Desconectado',
    icon: CloudOff,
    containerClass:
      'bg-slate-100 dark:bg-slate-800/80 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300',
    iconClass: 'text-slate-500 dark:text-slate-400',
    textClass: 'text-slate-700 dark:text-slate-300',
    ariaDescription: 'Nenhum dispositivo ou aplicativo está conectado.',
  },
  stale: {
    label: `Sincronização antiga (>${STALE_THRESHOLDS.WEARABLE_HOURS}h)`,
    badgeLabel: 'Sincronização antiga',
    icon: Clock,
    containerClass:
      'bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800/60 text-amber-800 dark:text-amber-300',
    iconClass: 'text-amber-600 dark:text-amber-400',
    textClass: 'text-amber-800 dark:text-amber-300 font-medium',
    ariaDescription: `Última sincronização há mais de ${STALE_THRESHOLDS.WEARABLE_HOURS} horas.`,
  },
};

export const SyncStatusBadge: React.FC<SyncStatusBadgeProps> = ({
  state,
  sourceLabel = 'Zepp',
  lastSyncTime,
  dataCoveredUntil,
  partialCount,
  errorMessage,
  onClick,
  disabled = false,
  compact = false,
  hideMobileLabel = false,
  wrapLabel = false,
  className = '',
}) => {
  const config = STATE_CONFIGS[state] || STATE_CONFIGS.never;
  const Icon = config.icon;

  const tooltipParts = [
    sourceLabel ? `${sourceLabel}: ${config.label}` : `Sincronização global · ${config.label}`,
    lastSyncTime ? `Última sincronização: ${lastSyncTime}` : null,
    dataCoveredUntil ? `Dados cobertos até: ${dataCoveredUntil}` : null,
    partialCount
      ? `${partialCount.imported} importados · ${partialCount.unprocessable} não processados`
      : null,
    errorMessage ? `Detalhes: ${errorMessage}` : null,
    onClick ? 'Ver estado das fontes em Integrações' : null,
  ].filter(Boolean);

  const fullAriaLabel = tooltipParts.join(' · ');

  const content = (
    <>
      <span className="relative flex items-center justify-center shrink-0">
        <Icon className={`h-3.5 w-3.5 ${config.iconClass}`} aria-hidden="true" />
      </span>

      <span className={`flex items-center gap-1.5 min-w-0 ${wrapLabel ? 'whitespace-normal leading-tight sm:truncate' : 'truncate'}`}>
        {/* Mobile ou modo compacto */}
        <span className={`${compact ? 'inline' : hideMobileLabel ? 'hidden' : 'inline sm:hidden'} ${wrapLabel ? 'min-w-0 break-words' : ''} ${config.textClass}`}>
          {state === 'syncing' ? 'Sincronizando' : config.badgeLabel}
        </span>

        {/* Desktop / Expansivo (apenas quando não compacto) */}
        {!compact && (
          <span
            className={`hidden sm:inline-flex items-center gap-1 ${config.textClass}`}
          >
            {sourceLabel ? (
              <>
                <span>{sourceLabel}</span>
                <span className="text-slate-400 dark:text-slate-600 font-normal">·</span>
              </>
            ) : null}
            <span>
              {state === 'syncing'
                ? 'Sincronizando fontes...'
                : state === 'partial' && partialCount
                ? `${partialCount.imported} ok · ${partialCount.unprocessable} avisos`
                : state === 'success' && lastSyncTime
                ? `${sourceLabel ? 'sincronizado' : 'Sincronizado'} ${lastSyncTime}`
                : config.label}
            </span>
            {dataCoveredUntil && state === 'success' && (
              <>
                <span className="text-slate-400 dark:text-slate-600 font-normal">·</span>
                <span className="text-slate-500 dark:text-slate-400 font-normal">
                  dados até {dataCoveredUntil}
                </span>
              </>
            )}
          </span>
        )}
      </span>

      {onClick && (
        <ChevronDown
          className="h-3 w-3 opacity-60 ml-0.5 shrink-0"
          aria-hidden="true"
        />
      )}
    </>
  );

  const baseClasses = `inline-flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 py-1.5 min-h-[44px] sm:min-h-[36px] rounded-radius-md border text-xs shadow-xs transition select-none ${
    config.containerClass
  } ${className}`;

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        disabled={disabled || state === 'syncing'}
        aria-label={fullAriaLabel}
        title={fullAriaLabel}
        className={`${baseClasses} hover:brightness-95 dark:hover:brightness-110 active:scale-98 cursor-pointer disabled:cursor-not-allowed disabled:opacity-60 focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none relative after:content-[''] after:absolute after:top-1/2 after:left-1/2 after:-translate-x-1/2 after:-translate-y-1/2 after:min-h-[44px] after:w-full md:after:hidden`}
      >
        {content}
      </button>
    );
  }

  return (
    <div
      role="status"
      aria-live="polite"
      aria-label={fullAriaLabel}
      title={fullAriaLabel}
      className={baseClasses}
    >
      {content}
    </div>
  );
};
