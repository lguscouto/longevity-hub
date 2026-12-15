import { Brand } from './ui/Brand';
import React from 'react';
import {
  Activity,
  ShieldCheck,
  Dna,
  Footprints,
  Moon,
  History,
  Camera,
  Dumbbell,
  Pill,
  FlaskConical,
  Sparkles,
  User,
  UserCheck,
  KeyRound,
} from 'lucide-react';
import { HeaderUtilityActions } from './HeaderUtilityActions';
import { useScrollActiveIntoView } from '../hooks/useScrollActiveIntoView';
import { SyncState } from './ui/SyncStatusBadge';

export type PrimaryTab = 'today' | 'health' | 'workouts' | 'interventions' | 'ai' | 'profile';

export function resolvePrimaryTab(tab: string): PrimaryTab {
  switch (tab) {
    case 'labs':
    case 'biomarkers':
    case 'steps':
    case 'sleep':
    case 'timeline':
    case 'physical-assessments':
    case 'health':
      return 'health';
    case 'workouts':
    case 'personal':
      return 'workouts';
    case 'supplements':
    case 'n-of-1':
    case 'interventions':
      return 'interventions';
    case 'ai':
      return 'ai';
    case 'profile':
    case 'integrations':
    case 'system':
    case 'diagnostics':
    case 'access':
    case 'profile-access':
      return 'profile';
    case 'overview':
    case 'today':
    default:
      return 'today';
  }
}

interface PrimaryNavItem {
  id: PrimaryTab;
  label: string;
  shortLabel: string;
  icon: React.ComponentType<{ className?: string }>;
  targetTab: string;
}

const PRIMARY_NAV_ITEMS: PrimaryNavItem[] = [
  { id: 'today', label: 'Hoje', shortLabel: 'Hoje', icon: Activity, targetTab: 'overview' },
  { id: 'health', label: 'Saúde', shortLabel: 'Saúde', icon: ShieldCheck, targetTab: 'labs' },
  { id: 'workouts', label: 'Treinos', shortLabel: 'Treino', icon: Dumbbell, targetTab: 'workouts' },
  { id: 'interventions', label: 'Rotina', shortLabel: 'Rotina', icon: Pill, targetTab: 'supplements' },
  { id: 'ai', label: 'IA e Copiloto', shortLabel: 'IA', icon: Sparkles, targetTab: 'ai' },
  { id: 'profile', label: 'Perfil', shortLabel: 'Perfil', icon: User, targetTab: 'profile' },
];

export interface HeaderProps {
  onOwnerLogout?: () => void;
  activeTab: string;
  setActiveTab?: (tab: string) => void;
  onSelectTab?: (tab: string) => void;
  onSync?: () => void;
  onSyncZepp?: () => void;
  onSyncGoogleHealth?: () => void;
  onOpenManualEntry: () => void;
  onOpenDoctorBriefing: () => void;
  onOpenAISettings: () => void;
  isSyncing: boolean;
  isSyncingGoogle?: boolean;
  lastSyncTime?: string | null;
  syncState?: SyncState;
  syncErrorMessage?: string | null;
  dataCoveredUntil?: string | null;
  onOpenSyncStatus?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  onOwnerLogout,
  activeTab,
  setActiveTab,
  onSelectTab,
  onSync,
  onSyncZepp,
  onSyncGoogleHealth,
  onOpenManualEntry,
  onOpenDoctorBriefing,
  onOpenAISettings,
  isSyncing,
  isSyncingGoogle = false,
  lastSyncTime,
  syncState,
  syncErrorMessage,
  dataCoveredUntil,
  onOpenSyncStatus,
}) => {
  const handleTabClick = (tabId: string) => {
    if (onSelectTab) {
      onSelectTab(tabId);
    } else if (setActiveTab) {
      setActiveTab(tabId);
    }
  };

  const primaryTab = resolvePrimaryTab(activeTab);

  const activeSubNavRef = useScrollActiveIntoView<HTMLButtonElement>({
    activeKey: activeTab,
    behavior: 'smooth',
    inline: 'nearest',
    block: 'nearest',
  });
  const activePrimaryNavRef = useScrollActiveIntoView<HTMLButtonElement>({
    activeKey: primaryTab,
    behavior: 'smooth',
    inline: 'nearest',
    block: 'nearest',
  });

  const inactivePrimaryClass =
    'text-content-secondary hover:bg-surface-tint hover:text-action-primary';
  const activePrimaryClass =
    'text-action-primary font-bold bg-surface-tint sm:bg-transparent sm:border-b-2 sm:border-action-primary';
  const inactiveSubClass = inactivePrimaryClass;
  const activeSubClass = 'bg-surface-tint text-action-primary font-bold';

  const renderSubNavButton = (
    id: string,
    label: string,
    Icon: React.ComponentType<{ className?: string }>,
    isActive: boolean
  ) => (
    <button
      key={id}
      ref={isActive ? activeSubNavRef : undefined}
      onClick={() => handleTabClick(id)}
      aria-current={isActive ? 'page' : undefined}
      className={`flex items-center gap-1.5 px-3 py-1.5 min-h-[36px] max-md:min-h-11 rounded-radius-md text-xs transition-colors shrink-0 whitespace-nowrap ${
        isActive ? activeSubClass : inactiveSubClass
      }`}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      <span>{label}</span>
    </button>
  );

  return (
    <header className="sticky top-0 z-sticky relative px-2.5 sm:px-6 py-1.5 sm:py-2.5 mb-3 sm:mb-6 space-y-1.5 sm:space-y-2">
      {/* Camada de fundo isolada para não criar containing-block no mobile para a Bottom Nav fixa */}
      <div
        aria-hidden="true"
        className="absolute inset-0 -z-10 bg-surface-panel border-b border-border-default pointer-events-none"
      />
      {/* Linha Superior: Marca e Ações (Separadas entre Clínicas e Infraestrutura) */}
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-1.5 sm:gap-3">
        {/* Marca / Identidade */}
        <div className="w-full md:w-auto min-w-0">
          <Brand heading />
          <p className="sr-only">Gestão e acompanhamento pessoal de saúde e longevidade</p>
        </div>

        {/* Ações Utilitárias Modulares: Clínicas, Infraestrutura e Preferências */}
        <HeaderUtilityActions
          onOwnerLogout={onOwnerLogout}
          onOpenManualEntry={onOpenManualEntry}
          onOpenDoctorBriefing={onOpenDoctorBriefing}
          onSync={onSync || onSyncZepp}
          onSyncZepp={onSyncZepp}
          onSyncGoogleHealth={onSyncGoogleHealth}
          onOpenAISettings={onOpenAISettings}
          isSyncing={isSyncing}
          isSyncingGoogle={isSyncingGoogle}
          lastSyncTime={lastSyncTime}
          syncState={syncState}
          syncErrorMessage={syncErrorMessage}
          dataCoveredUntil={dataCoveredUntil}
          onOpenSyncStatus={onOpenSyncStatus}
        />
      </div>

      {/* Linha Principal: Bottom Nav no Mobile (< sm) e Barra Consolidada no Desktop (>= sm) */}
      <div className="max-w-7xl mx-auto sm:py-0">
        <nav
          aria-label="Navegação Principal"
          className="mobile-bottom-nav fixed bottom-0 inset-x-0 z-sticky grid grid-cols-6 gap-0.5 bg-surface-panel border-t border-border-default px-1 py-1 sm:static sm:z-auto sm:gap-1 sm:p-0"
        >
          {PRIMARY_NAV_ITEMS.map((item) => {
            const isActive = primaryTab === item.id;
            const target = item.targetTab;
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                ref={isActive ? activePrimaryNavRef : undefined}
                type="button"
                onClick={() => handleTabClick(target)}
                aria-label={item.label}
                title={item.id === 'interventions' ? 'Rotina · Intervenções' : undefined}
                aria-current={isActive ? 'page' : undefined}
                className={`flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-2 px-0.5 sm:px-3.5 py-1 sm:py-2 min-h-[48px] sm:min-h-[44px] rounded-radius-md sm:rounded-none text-xs sm:text-sm transition-colors overflow-hidden focus-visible:-outline-offset-2 ${
                  isActive ? activePrimaryClass : inactivePrimaryClass
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="sm:hidden text-xs leading-tight">{item.shortLabel}</span>
                <span className="hidden sm:inline whitespace-nowrap">{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Linha Contextual: Sub-navegação contextual para Saúde, Intervenções ou Perfil */}
      {primaryTab === 'health' && (
        <div className="max-w-7xl mx-auto pt-0.5 animate-fadeIn">
          <div className="relative">
            <nav aria-label="Sub-navegação de Saúde" className="flex items-center gap-1 sm:gap-1.5 p-1 border-t border-border-default overflow-x-auto no-scrollbar">
              {renderSubNavButton('labs', 'Exames', Dna, activeTab === 'labs')}
              {renderSubNavButton('biomarkers', 'Biomarcadores', Activity, activeTab === 'biomarkers')}
              {renderSubNavButton('steps', 'Passos Diários', Footprints, activeTab === 'steps')}
              {renderSubNavButton('sleep', 'Sono', Moon, activeTab === 'sleep')}
              {renderSubNavButton('timeline', 'Linha do Tempo', History, activeTab === 'timeline')}
              {renderSubNavButton('physical-assessments', 'Avaliações Físicas', Camera, activeTab === 'physical-assessments')}
            </nav>
            {/* ds-exception: DSX-005 */}
            <div className="absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-surface-panel to-transparent pointer-events-none rounded-r-radius-lg sm:hidden" />
          </div>
        </div>
      )}

      {primaryTab === 'workouts' && (
        <div className="max-w-7xl mx-auto pt-0.5 animate-fadeIn">
          <div className="relative">
            <nav aria-label="Sub-navegação de Treinos" className="flex items-center gap-1 sm:gap-1.5 p-1 border-t border-border-default overflow-x-auto no-scrollbar">
              {renderSubNavButton('workouts', 'Sessões de Treino', Dumbbell, activeTab === 'workouts')}
              {renderSubNavButton('personal', 'Portal do Personal', UserCheck, activeTab === 'personal')}
            </nav>
          </div>
        </div>
      )}

      {primaryTab === 'interventions' && (
        <div className="max-w-7xl mx-auto pt-0.5 animate-fadeIn">
          <div className="relative">
            <nav aria-label="Sub-navegação de Intervenções" className="flex items-center gap-1 sm:gap-1.5 p-1 border-t border-border-default overflow-x-auto no-scrollbar">
              {renderSubNavButton('supplements', 'Suplementos e Hormônios', Pill, activeTab === 'supplements')}
              {renderSubNavButton('n-of-1', 'Experimentos pessoais', FlaskConical, activeTab === 'n-of-1')}
            </nav>
            {/* ds-exception: DSX-006 */}
            <div className="absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-surface-panel to-transparent pointer-events-none rounded-r-radius-lg sm:hidden" />
          </div>
        </div>
      )}

      {primaryTab === 'profile' && (
        <div className="max-w-7xl mx-auto pt-0.5 animate-fadeIn">
          <div className="relative">
            <nav aria-label="Sub-navegação de Perfil" className="flex items-center gap-1 sm:gap-1.5 p-1 border-t border-border-default overflow-x-auto no-scrollbar">
              {renderSubNavButton('profile', 'Meu Perfil', User, activeTab === 'profile' || !['integrations', 'system', 'diagnostics', 'access'].includes(activeTab))}
              {renderSubNavButton('integrations', 'Integrações', ShieldCheck, activeTab === 'integrations')}
              {renderSubNavButton('system', 'Diagnóstico e Sistema', Activity, activeTab === 'system' || activeTab === 'diagnostics')}
              {renderSubNavButton('access', 'Acessos', KeyRound, activeTab === 'access')}
            </nav>
            {/* ds-exception: DSX-007 */}
            <div className="absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-surface-panel to-transparent pointer-events-none rounded-r-radius-lg sm:hidden" />
          </div>
        </div>
      )}
    </header>
  );
};
