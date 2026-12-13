import React from 'react';
import {
  Sparkles,
  Bot,
  RefreshCw,
  Clock,
  History,
  ShieldCheck,
  Info,
} from 'lucide-react';
import { Button, EmptyState } from '../ui';
import { EvidenceBlock } from './EvidenceBlock';
import { AIResponseData, ActiveReportMeta, SavedReportItem, TimeWindow } from './types';

export interface AnalysisPanelProps {
  data: AIResponseData | null;
  activeReportMeta: ActiveReportMeta | null;
  reports: SavedReportItem[];
  isGenerating: boolean;
  generatingWindow: TimeWindow | null;
  elapsedSeconds: number;
  selectedModel: string;
  timeWindowLabels: Record<TimeWindow, string>;
  onGenerateAnalysis: (win: TimeWindow) => void;
  onCancelAnalysis: () => void;
  onSelectReport: (id: number) => void;
  onGoToHistory: () => void;
  onGoToChat: () => void;
}

export const AnalysisPanel: React.FC<AnalysisPanelProps> = ({
  data,
  activeReportMeta,
  reports,
  isGenerating,
  generatingWindow,
  elapsedSeconds,
  timeWindowLabels,
  onGenerateAnalysis,
  onCancelAnalysis,
  onSelectReport,
  onGoToHistory,
  onGoToChat,
}) => {

  return (
    <div className="space-y-6">
      {/* Header do Painel de Análise */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-cyan-800 dark:text-cyan-300" aria-hidden="true" />{' '}
            Síntese de tendências de saúde
          </h3>
          {activeReportMeta?.created_at && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-radius-full bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-600 dark:text-slate-300">
              <Clock className="h-3 w-3 text-data-derived" aria-hidden="true" />
              {new Date(activeReportMeta.created_at).toLocaleDateString([], {
                day: '2-digit',
                month: '2-digit',
              })}{' '}
              às{' '}
              {new Date(activeReportMeta.created_at).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
              })}
              <span className="text-content-secondary">·</span>
              <span className="font-semibold text-cyan-800 dark:text-cyan-300">
                {activeReportMeta.model?.split('/')[1] || activeReportMeta.model}
              </span>
            </span>
          )}
          {activeReportMeta?.time_window && (
            <span
              className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-radius-full text-xs font-black uppercase tracking-wider ${
                activeReportMeta.time_window === 'today'
                  ? 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30'
                  : activeReportMeta.time_window === '7d'
                  ? 'bg-cyan-500/15 text-cyan-800 dark:text-cyan-300 border border-cyan-500/30'
                  : 'bg-blue-500/15 text-blue-600 dark:text-blue-400 border border-blue-500/30'
              }`}
            >
              {timeWindowLabels[activeReportMeta.time_window] || 'Janela não informada'}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {reports.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              onClick={onGoToHistory}
              leftIcon={History}
              title="Ver análises anteriores"
            >
              Ver histórico ({reports.length})
            </Button>
          )}
        </div>
      </div>

      {/* Quadro de Transparência e Confiança dos Dados Fisiológicos (UX-P1-14) */}
      {data && (
        <div className="bg-slate-50 dark:bg-slate-950/70 border border-slate-200 dark:border-slate-800 rounded-radius-lg p-5 space-y-3.5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 dark:border-slate-800 pb-2.5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-800 dark:text-emerald-300 shrink-0" />
              <span className="text-xs font-bold text-slate-900 dark:text-white">
                Origem e transparência dos dados
              </span>
            </div>
          </div>
          <p className="text-sm text-slate-700 dark:text-slate-200">
            Fontes não disponibilizadas neste relatório. A janela solicitada não confirma quais medições foram utilizadas.
          </p>
          <div className="text-xs text-slate-600 dark:text-slate-300 flex items-center gap-1.5 pt-0.5">
            <Info className="h-4 w-4 text-state-attention shrink-0" />
            <span>
              Síntese gerada por IA. Confira os resultados nas fontes originais antes de tirar conclusões.
            </span>
          </div>
        </div>
      )}

      {/* Resumo da Síntese */}
      {data?.summary && (
        <div className="p-4 rounded-radius-md bg-cyan-500/5 border border-cyan-500/20 text-xs text-slate-700 dark:text-slate-300 italic font-medium leading-relaxed">
          "{data.summary}"
        </div>
      )}

      {/* Estado Vazio */}
      {!data && !isGenerating && (
        <EmptyState
          title="Nenhuma análise gerada recentemente"
          description="Escolha um período acima (Hoje 24h, Semana 7d ou Mês 30d) para gerar uma análise integrada dos seus exames, sono, treinos e medições com o Copiloto."
          icon={Bot}
          action={{
            label: 'Gerar análise',
            onClick: () => onGenerateAnalysis('30d'),
          }}
          secondaryAction={
            reports.length > 0
              ? {
                  label: `Abrir análise mais recente (${new Date(
                    reports[0].created_at
                  ).toLocaleDateString([], { day: '2-digit', month: '2-digit' })})`,
                  onClick: () => onSelectReport(reports[0].id),
                }
              : undefined
          }
        />
      )}

      {/* Progresso de Geração */}
      {isGenerating && (
        <div className="surface-card rounded-radius-lg p-5 space-y-3">
          <div role="status" className="flex items-center gap-2 text-sm text-content-primary">
            <RefreshCw aria-hidden="true" className="h-5 w-5 animate-spin" />
            Gerando análise{generatingWindow ? ` · ${timeWindowLabels[generatingWindow]}` : ''}
          </div>
          <p className="text-sm text-content-secondary">Tempo decorrido: {elapsedSeconds}s</p>
          <Button variant="outline" size="sm" onClick={onCancelAnalysis}>Cancelar análise</Button>
        </div>
      )}

      {/* Lista de Insights com EvidenceBlock */}
      {data?.insights && data.insights.length > 0 && (
        <div className="space-y-4">
          {data.insights.map((item, idx) => (
            <EvidenceBlock
              key={idx}
              insight={item}
                sourceContext={activeReportMeta?.time_window
                  ? { timeWindowLabel: timeWindowLabels[activeReportMeta.time_window] }
                  : undefined}
            />
          ))}

          {/* Botão de Transição para o Chat */}
          <div className="p-4 rounded-radius-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 shadow-xs">
            <div className="text-xs text-slate-600 dark:text-slate-400">
              Deseja aprofundar algum ponto desta análise ou tirar dúvidas sobre seus resultados?
            </div>
            <Button
              variant="primary"
              size="sm"
              onClick={onGoToChat}
              leftIcon={Bot}
              className="bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold shrink-0"
            >
              Conversar com o Copiloto
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
