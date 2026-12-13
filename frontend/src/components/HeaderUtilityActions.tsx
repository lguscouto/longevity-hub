import React from 'react';
import {
  PlusCircle,
  Stethoscope,
  RefreshCw,
  Settings,
  Moon,
  Sun,
  LogOut,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { SyncStatusBadge, SyncState } from './ui/SyncStatusBadge';
import { Button } from './ui';

export interface HeaderUtilityActionsProps {
  onOwnerLogout?: () => void;
  onOpenManualEntry: () => void;
  onOpenDoctorBriefing: () => void;
  onSync?: () => void;
  onSyncZepp?: () => void;
  onSyncGoogleHealth?: () => void;
  onOpenAISettings: () => void;
  isSyncing: boolean;
  isSyncingGoogle?: boolean;
  lastSyncTime?: string | null;
  syncState?: SyncState;
  dataCoveredUntil?: string | null;
  onOpenSyncStatus?: () => void;
}

/**
 * Componente modular de ações utilitárias do cabeçalho.
 * Agrupa semanticamente:
 * 1. Ações clínicas operacionais ("Ações do dia"): Registrar Métrica e Doctor Briefing
 * 2. Infraestrutura e Sincronização Unificada: Wearables e Treinos (Zepp, Google Health e Hevy)
 * 3. Preferências e Configurações: Configuração de IA e Alternador de Tema
 */
export const HeaderUtilityActions: React.FC<HeaderUtilityActionsProps> = ({
  onOwnerLogout,
  onOpenManualEntry,
  onOpenDoctorBriefing,
  onSync,
  onSyncZepp,
  onSyncGoogleHealth,
  onOpenAISettings,
  isSyncing,
  isSyncingGoogle = false,
  lastSyncTime,
  syncState,
  dataCoveredUntil,
  onOpenSyncStatus,
}) => {
  const { theme, toggleTheme } = useTheme();

  const handleSyncTrigger = onSync || onSyncZepp;

  const effectiveSyncState: SyncState =
    syncState ||
    (isSyncing || isSyncingGoogle
      ? 'syncing'
      : lastSyncTime
      ? 'success'
      : 'never');

  return (
    <div
      role="toolbar"
      aria-label="Ações de utilidade e controle"
      className="flex items-center flex-nowrap sm:flex-wrap justify-between md:justify-end gap-1 sm:gap-2 w-full md:w-auto"
    >
      {/* 1. Cluster Clínico Operacional ("Ações do Dia") */}
      <div
        role="group"
        aria-label="Ações do dia"
        className="flex items-center flex-nowrap justify-start gap-1 sm:gap-2 shrink-0"
      >
        <Button
          type="button"
          onClick={onOpenManualEntry}
          title="Registrar medição manual (pressão arterial, peso, dinamometria, VO2 max)"
          aria-label="Registrar medição manual"
          variant="primary"
          size="sm"
          className="min-h-11 min-w-11 max-sm:px-2"
          leftIcon={PlusCircle}
        >
          <span className="hidden sm:inline">Registrar medição</span>
          <span className="hidden min-[400px]:inline sm:hidden">Registrar</span>
        </Button>

        <Button
          type="button"
          onClick={onOpenDoctorBriefing}
          title="Gerar um resumo dos seus dados para levar à consulta médica"
          aria-label="Resumo para consulta"
          variant="ghost"
          size="sm"
          className="min-h-11 min-w-11 max-sm:px-2"
          leftIcon={Stethoscope}
        >
          <span className="hidden sm:inline">Resumo para consulta</span>
          <span className="hidden min-[400px]:inline sm:hidden">Resumo</span>
        </Button>
      </div>

      <div
        className="h-5 w-px bg-slate-200 dark:bg-slate-700 hidden sm:block mx-0.5"
        aria-hidden="true"
      />

      {/* 2. Cluster Técnico / Infraestrutura e Preferências (Botão Único Unificado) */}
      <div
        role="group"
        aria-label="Controle de sincronização e configurações"
        className="flex items-center gap-0.5 sm:gap-1.5 shrink-0"
      >
        <SyncStatusBadge
          state={effectiveSyncState}
          sourceLabel=""
          lastSyncTime={lastSyncTime}
          dataCoveredUntil={dataCoveredUntil}
          onClick={onOpenSyncStatus}
          hideMobileLabel
          className="shrink-0"
        />

        <button
          type="button"
          onClick={() => handleSyncTrigger?.()}
          disabled={isSyncing || isSyncingGoogle}
          title={
            isSyncing || isSyncingGoogle
              ? 'Sincronizando dados de Zepp, Google Health e Hevy...'
              : lastSyncTime
              ? `Sincronizar agora (Zepp, Google Health e Hevy). Última atualização: ${lastSyncTime}.`
              : 'Clique para sincronizar dados de Zepp, Google Health e Hevy.'
          }
          aria-label="Sincronizar"
          className="relative flex items-center justify-center gap-1.5 px-2 min-h-11 rounded-radius-md text-xs font-semibold text-content-secondary hover:text-action-primary hover:bg-surface-tint transition-colors disabled:opacity-50 shrink-0"
        >
          <RefreshCw
            className={`h-4 w-4 text-action-primary shrink-0 ${
              isSyncing || isSyncingGoogle ? 'animate-spin' : ''
            }`}
            aria-hidden="true"
          />
          <span className="hidden sm:inline">
            {isSyncing || isSyncingGoogle ? 'Sincronizando...' : 'Sincronizar'}
          </span>
        </button>

        <button
          type="button"
          onClick={onOpenAISettings}
          className="relative p-1.5 min-h-[44px] min-w-[32px] sm:min-w-[40px] after:content-[''] after:absolute after:top-1/2 after:left-1/2 after:-translate-x-1/2 after:-translate-y-1/2 after:min-w-[44px] after:min-h-[44px] md:after:hidden rounded-radius-md hover:bg-slate-200/60 dark:hover:bg-slate-800/60 text-slate-600 dark:text-slate-300 transition shrink-0 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none flex items-center justify-center cursor-pointer"
          title="Configurações de IA e Chaves de API"
          aria-label="Configurações de IA e Chaves de API"
        >
          <Settings className="h-4 w-4" aria-hidden="true" />
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          className="relative p-1.5 min-h-[44px] min-w-[32px] sm:min-w-[40px] after:content-[''] after:absolute after:top-1/2 after:left-1/2 after:-translate-x-1/2 after:-translate-y-1/2 after:min-w-[44px] after:min-h-[44px] md:after:hidden rounded-radius-md hover:bg-slate-200/60 dark:hover:bg-slate-800/60 text-slate-600 dark:text-slate-300 transition shrink-0 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none flex items-center justify-center cursor-pointer"
          title={
            theme === 'dark'
              ? 'Alternar para tema claro'
              : 'Alternar para tema escuro'
          }
          aria-label={
            theme === 'dark'
              ? 'Alternar para tema claro'
              : 'Alternar para tema escuro'
          }
        >
          {theme === 'dark' ? (
            <Sun className="h-4 w-4 text-amber-400" />
          ) : (
            <Moon className="h-4 w-4 text-slate-600 dark:text-slate-300" />
          )}
        </button>
        {onOwnerLogout && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onOwnerLogout}
            aria-label="Sair da conta do proprietário"
            title="Sair da conta do proprietário"
            className="min-h-[44px] min-w-[32px] sm:min-w-[44px] !px-1.5 !py-1.5 flex items-center justify-center rounded-radius-md text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </Button>
        )}
      </div>
    </div>
  );
};
