import React from 'react';
import {
  Database,
  Lock,
  Sparkles,
  Settings,
} from 'lucide-react';
import { PipelineStatusPanel, PipelineRun } from '../PipelineStatusPanel';
import { SyncLogsPanel } from '../SyncLogsPanel';
import { DataQualityPanel } from '../DataQualityPanel';
import { StatusBadge, Button } from '../ui';

export interface ProfileSystemSectionProps {
  pipelineRuns?: PipelineRun[];
  pipelineLoading?: boolean;
  onRefreshPipeline?: () => void;
  historySectionRef?: React.Ref<HTMLDivElement>;
  onOpenAISettings?: () => void;
}

export const ProfileSystemSection: React.FC<ProfileSystemSectionProps> = ({
  pipelineRuns = [],
  pipelineLoading = false,
  onRefreshPipeline = () => {},
  historySectionRef,
  onOpenAISettings,
}) => {
  return (
    <div className="min-w-0 space-y-6 animate-fadeIn [overflow-wrap:anywhere]" role="region" aria-label="Diagnóstico e Sistema">
      <section className="space-y-3 rounded-radius-xl border border-border-default bg-surface-card p-5">
        <h3 className="text-base font-bold">Privacidade e cópias de segurança</h3>
        <dl className="grid gap-4 text-sm sm:grid-cols-3">
          <div><dt className="font-semibold">Exportação</dt><dd className="text-content-secondary">O resumo para consulta e o relatório semanal contêm informações pessoais. Guarde o arquivo em local privado. Ele não restaura o sistema.</dd></div>
          <div><dt className="font-semibold">Backup</dt><dd className="text-content-secondary">O ZIP local inclui o banco, fotos disponíveis e manifesto. Não é criptografado e não inclui as credenciais do cofre. Proteja e verifique a cópia.</dd></div>
          <div><dt className="font-semibold">Restauração</dt><dd className="text-content-secondary">Restaure primeiro em uma pasta isolada. Substituir a base em uso pode apagar registros posteriores à cópia.</dd></div>
        </dl>
        <details className="text-sm">
          <summary className="min-h-11 cursor-pointer py-3 font-semibold text-action-primary">Onde consultar o procedimento</summary>
          No projeto, abra <code className="break-all">docs/operacao-backup-e-fontes.md</code>. A criação, a verificação e a restauração são manuais. Esta tela não executa essas operações.
        </details>
      </section>
      {/* Card de Infraestrutura Local-First */}
      <div className="p-5 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-radius-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <Database className="h-6 w-6" aria-hidden="true" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="text-sm font-bold text-slate-900 dark:text-white">Armazenamento local</h4>
                <StatusBadge variant="success">Armazenamento local ativo</StatusBadge>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Seus dados ficam armazenados neste dispositivo, normalmente no arquivo <code>data/longevity.sqlite3</code>.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400 bg-white dark:bg-slate-800/80 px-3 py-2 rounded-radius-md border border-slate-200 dark:border-slate-700">
            <Lock className="h-4 w-4 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
            <span>Dados ficam neste dispositivo; integrações e solicitações à IA podem compartilhá-los com os serviços configurados.</span>
          </div>
        </div>
      </div>

      {/* Card Inteligência Artificial & Modelos (BYOK) - Configurações Técnicas e Privacidade (U22-P1-68, U22-P1-69) */}
      <div className="p-5 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs flex flex-col justify-between">
        <div>
          <div className="flex flex-wrap gap-3 items-center justify-between mb-3">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-radius-md bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                <Sparkles className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-900 dark:text-white">IA e provedores</h4>
                <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                  OpenAI, Anthropic e OpenRouter (chave própria)
                </span>
              </div>
            </div>
            <StatusBadge variant="info">Configuração Local</StatusBadge>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400 mb-4 leading-relaxed">
            Configure suas chaves, escolha entre OpenAI, Anthropic ou OpenRouter e ajuste quais dados serão enviados ao Copiloto.
          </p>
        </div>

        <div className="flex flex-wrap gap-3 items-center justify-between pt-3 border-t border-slate-100 dark:border-slate-800 text-xs">
          <span className="text-slate-500 dark:text-slate-400">Chaves armazenadas localmente de forma isolada</span>
          {onOpenAISettings && (
            <Button
              variant="primary"
              size="sm"
              onClick={onOpenAISettings}
              leftIcon={Settings}
              className="max-w-full whitespace-normal bg-indigo-600 hover:bg-indigo-700 text-white font-bold"
            >
              Configurar IA e privacidade
            </Button>
          )}
        </div>
      </div>

      {/* Auditoria de Qualidade e Cobertura dos Dados */}
      <div>
        <DataQualityPanel />
      </div>

      {/* Histórico de Sincronizações na parte de baixo do perfil */}
      <div ref={historySectionRef} className="space-y-6">
        <PipelineStatusPanel
          runs={pipelineRuns}
          loading={pipelineLoading}
          onRefresh={onRefreshPipeline}
        />
        <SyncLogsPanel />
      </div>
    </div>
  );
};
