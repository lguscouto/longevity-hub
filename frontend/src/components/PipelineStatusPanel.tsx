import React from 'react'
import { Activity, AlertTriangle, CheckCircle2, Clock, Database, Dumbbell, Lock, RefreshCw, XCircle } from 'lucide-react'
import { EmptyState, Button } from './ui'

export interface PipelineRun {
  id?: number
  source: string
  run_at: string
  records_inserted: number
  status: string
  log_summary: string
}

export interface PipelineStatusPanelProps {
  runs: PipelineRun[]
  loading: boolean
  onRefresh: () => void
}

function formatRunAt(isoString: string): string {
  try {
    const normalized = isoString.includes('T')
      ? isoString
      : isoString.replace(' ', 'T')
    const hasZone = /(?:Z|[+-]\d{2}:\d{2})$/.test(normalized)
    // Timestamps de SQLite sem sufixo (YYYY-MM-DD HH:MM:SS) são salvos em UTC.
    const parsed = !isoString.includes('T') && !hasZone ? `${normalized}Z` : normalized
    const d = new Date(parsed)
    if (Number.isNaN(d.getTime())) return isoString
    return d.toLocaleString('pt-BR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return isoString
  }
}

const SOURCE_CONFIG: Record<string, { label: string; icon: React.FC<{ className?: string }>; color: string }> = {
  Zepp: { label: 'Zepp / Amazfit Wearable', icon: Activity, color: 'text-emerald-600 dark:text-emerald-400' },
  GoogleHealth: { label: 'Google Health Hub', icon: Database, color: 'text-cyan-600 dark:text-cyan-400' },
  GoogleHealthAPI: { label: 'Google Health API v4', icon: Database, color: 'text-cyan-600 dark:text-cyan-400' },
  Hevy: { label: 'Hevy (Treinos)', icon: Dumbbell, color: 'text-violet-600 dark:text-violet-400' },
  SyncAll: { label: 'Sincronização Unificada', icon: RefreshCw, color: 'text-emerald-600 dark:text-emerald-400' },
  ScheduledSync: { label: 'Sincronização Agendada', icon: Clock, color: 'text-cyan-600 dark:text-cyan-400' },
  SyncLock: { label: 'Lock de Sincronização', icon: Lock, color: 'text-amber-600 dark:text-amber-400' },
}

function getSourceConfig(source: string): { label: string; icon: React.FC<{ className?: string }>; color: string } {
  return SOURCE_CONFIG[source] ?? { label: source, icon: Database, color: 'text-slate-500 dark:text-slate-400' }
}

function normalizeStatus(status: string): string {
  return (status || '').trim().toLowerCase()
}

function StatusBadge({ status }: { status: string }) {
  const norm = normalizeStatus(status)
  if (norm === 'sucesso' || norm === 'ok' || norm === 'success') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700 dark:text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-radius-full border border-emerald-500/20">
        <CheckCircle2 className="w-3 h-3" /> Sucesso
      </span>
    )
  }
  if (norm === 'erro' || norm === 'error') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-bold text-rose-700 dark:text-rose-400 bg-rose-500/10 px-2 py-0.5 rounded-radius-full border border-rose-500/20">
        <XCircle className="w-3 h-3" /> Falha
      </span>
    )
  }
  if (norm === 'interrupted') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 dark:text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-radius-full border border-amber-500/20">
        <AlertTriangle className="w-3 h-3" /> Interrompida
      </span>
    )
  }
  if (norm === 'lock_busy') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 dark:text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-radius-full border border-amber-500/20">
        <Lock className="w-3 h-3" /> Lock ocupado
      </span>
    )
  }
  if (norm === 'aviso' || norm === 'partial' || norm === 'warning') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 dark:text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-radius-full border border-amber-500/20">
        <AlertTriangle className="w-3 h-3" /> Parcial
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 dark:text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-radius-full border border-amber-500/20">
      <Clock className="w-3 h-3" /> {status}
    </span>
  )
}

function getRunMessage(run: PipelineRun): string {
  const norm = normalizeStatus(run.status)
  if (norm === 'erro' || norm === 'error') {
    return run.log_summary || 'Falha de importação'
  }
  if (norm === 'interrupted' || norm === 'lock_busy' || norm === 'aviso' || norm === 'partial' || norm === 'warning') {
    return run.log_summary || 'Execução não concluída normalmente'
  }
  if (run.records_inserted === 0 && run.source !== 'ScheduledSync') {
    return '0 registros válidos'
  }
  return run.log_summary || `${run.records_inserted} registro(s) importado(s)`
}

export const PipelineStatusPanel: React.FC<PipelineStatusPanelProps> = ({ runs, loading, onRefresh }) => {
  return (
    <div className="surface-panel rounded-radius-xl p-6 border border-slate-200 dark:border-slate-800 space-y-5 shadow-sm">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Activity className="h-5 w-5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" /> Histórico de Sincronizações
          </h3>
          <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">Últimas execuções do pipeline de importação</p>
        </div>
        {onRefresh && (
          <Button
            variant="secondary"
            size="sm"
            onClick={onRefresh}
            disabled={loading}
            loading={loading}
            loadingText="Carregando..."
            aria-label="Atualizar histórico"
          >
            Atualizar
          </Button>
        )}
      </div>

      {loading && (
        <div className="flex items-center justify-center py-12 text-slate-500 dark:text-slate-400 text-sm">
          <div className="animate-spin h-5 w-5 border-2 border-emerald-500 border-t-transparent rounded-radius-full mr-3" />
          Carregando histórico...
        </div>
      )}

      {!loading && runs.length === 0 && (
        <EmptyState
          icon={Database}
          title="Nenhuma fonte encontrada"
          description={
            <span>
              Nenhuma execução de sincronização registrada ainda. Clique em{' '}
              <strong className="text-emerald-600 dark:text-emerald-400">Sync Zepp</strong> no cabeçalho para iniciar a primeira importação.
            </span>
          }
        />
      )}

      {!loading && runs.length > 0 && (
        <div className="space-y-2">
          {runs.map((run) => {
            const sourceCfg = getSourceConfig(run.source)
            const Icon = sourceCfg.icon
            const runMessage = getRunMessage(run)
            const normStatus = normalizeStatus(run.status)
            const isError = normStatus === 'erro' || normStatus === 'error'
            const isWarning =
              normStatus === 'interrupted' ||
              normStatus === 'lock_busy' ||
              normStatus === 'aviso' ||
              normStatus === 'partial' ||
              normStatus === 'warning'
            const isZero = run.records_inserted === 0 && !isError && !isWarning && run.source !== 'ScheduledSync'

            return (
              <div
                key={run.id ?? `${run.source}-${run.run_at}`}
                className={`flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3.5 rounded-radius-lg border text-xs transition ${
                  isError
                    ? 'bg-rose-500/10 dark:bg-rose-950/20 border-rose-500/20'
                    : isWarning || isZero
                      ? 'bg-amber-500/10 dark:bg-amber-950/20 border-amber-500/20'
                      : 'bg-slate-50 dark:bg-slate-900/80 border-slate-200 dark:border-slate-800'
                }`}
              >
                <div className="flex items-start sm:items-center gap-3 min-w-0">
                  <Icon className={`w-4 h-4 shrink-0 mt-0.5 sm:mt-0 ${sourceCfg.color}`} />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-slate-900 dark:text-slate-200 text-xs">{sourceCfg.label}</span>
                      <StatusBadge status={run.status} />
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5 break-words">
                      {runMessage}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0 sm:ml-3">
                  {!isError && !isWarning && (
                    <span className="text-xs font-mono tabular-nums text-slate-600 dark:text-slate-400">
                      {run.records_inserted} recs
                    </span>
                  )}
                  <span className="text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap tabular-nums">
                    {formatRunAt(run.run_at)}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
