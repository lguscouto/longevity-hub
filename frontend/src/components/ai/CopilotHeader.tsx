import React from 'react';
import { ChevronDown, Sparkles, ShieldCheck, Settings } from 'lucide-react';
import { Button, IconButton } from '../ui';
import { TimeWindow } from './types';

export interface CopilotHeaderProps {
  selectedModel: string;
  activeProvider: string;
  privacyModeLabel: string;
  privacyModeDescription: string;
  hasApiKey: boolean;
  isGenerating: boolean;
  generatingWindow: TimeWindow | null;
  onOpenSettings: () => void;
  onGenerateAnalysis: (win: TimeWindow) => void;
}

export const CopilotHeader: React.FC<CopilotHeaderProps> = ({
  selectedModel,
  activeProvider,
  privacyModeLabel,
  privacyModeDescription,
  hasApiKey,
  isGenerating,
  generatingWindow,
  onOpenSettings,
  onGenerateAnalysis,
}) => {
  const periods = [
    { window: 'today', label: 'Hoje (24h)', description: 'Recuperação, sono da última noite e medições de hoje' },
    { window: '7d', label: 'Semana (7d)', description: 'Médias dos últimos 7 dias, recuperação semanal e carga de treinos' },
    { window: '30d', label: 'Mês (30d)', description: 'Visão geral dos últimos 30 dias com exames de sangue, estimativas de idade biológica e rotina' },
  ] as const;

  return (
    <section data-bio-theme-surface className="copilot-intro" aria-labelledby="copilot-heading">
      <div className="copilot-intro-main">
        <div className="flex items-start gap-3">
          <span className="copilot-intro-icon" aria-hidden="true"><Sparkles size={22} /></span>
          <div>
            <h2 id="copilot-heading" className="font-extrabold tracking-tight text-xl sm:text-2xl">
              Copiloto de Longevidade
            </h2>
            <p className="text-sm leading-snug text-content-secondary">
              Explore seus dados de saúde por período.
            </p>
          </div>
        </div>
        <IconButton
          icon={Settings}
          onClick={onOpenSettings}
          aria-label="Configurar chaves de API e provedores"
          title="Configurar chaves de API e provedores"
          variant="secondary"
          size="md"
        />
      </div>

      <div className="copilot-intro-controls">
        <div role="group" aria-label="Gerar análise por período" className="copilot-periods">
          {periods.map(({ window, label, description }) => (
            <Button
              key={window}
              type="button"
              variant={generatingWindow === window ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => onGenerateAnalysis(window)}
              disabled={isGenerating || !hasApiKey}
              loading={generatingWindow === window}
              loadingText="Analisando"
              title={description}
              className="copilot-period"
            >
              {label}
            </Button>
          ))}
        </div>

        <div className="copilot-disclosure">
          <div role="status" aria-label="Aviso de envio para IA externa" className="flex items-start gap-2">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-semibold">Envio externo com revisão prévia</p>
              <p className="text-content-secondary [overflow-wrap:anywhere]">
                <strong>{activeProvider.toUpperCase()}</strong> · <span>{selectedModel}</span> · {privacyModeLabel}
              </p>
            </div>
          </div>
          <details className="copilot-privacy">
            <summary>
              <ChevronDown size={16} aria-hidden="true" />
              Orientações e privacidade
            </summary>
            <div className="space-y-2 text-content-secondary">
              <p>{privacyModeDescription}</p>
              <p>As respostas são informativas e podem conter erros. Dados insuficientes de recuperação limitam recomendações de treino. Confirme decisões de saúde com um profissional.</p>
            </div>
          </details>
        </div>
      </div>

      {!hasApiKey && (
        <div className="mt-3 p-3 rounded-radius-md bg-amber-500/10 border border-amber-500/20 text-amber-800 dark:text-amber-300 text-sm flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Nenhuma chave de API configurada para o provedor selecionado. Adicione sua chave para
              habilitar as análises com IA.
            </span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={onOpenSettings}
            className="font-bold underline hover:text-slate-900 dark:hover:text-white min-h-[44px]"
          >
            Configurar agora
          </Button>
        </div>
      )}
    </section>
  );
};
