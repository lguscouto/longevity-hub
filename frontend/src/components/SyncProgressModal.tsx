import React, { useEffect, useMemo, useState } from 'react'
import {
  X,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Activity,
  Shield,
  Dumbbell,
  Eye,
  KeyRound,
  Clock,
  ChevronDown,
} from 'lucide-react'
import { Modal, IconButton, Button } from './ui'

export interface SyncSourceDetail {
  records_inserted?: number
  records_skipped?: number
  status?: string
  summary?: string
  warnings?: string[]
  data_covered_until?: string
  last_sync?: string
}

export interface SyncResult {
  status: 'ok' | 'error' | 'warning' | 'partial' | 'expired' | 'disconnected' | 'stale'
  outcome?: 'success' | 'partial' | 'error' | 'no_new_data' | 'not_configured'
  message?: string
  zepp_records_imported?: number
  google_health_records_imported?: number
  hevy_records_imported?: number
  total_sources?: number
  zepp?: SyncSourceDetail | number
  google_health?: SyncSourceDetail | number
  hevy?: SyncSourceDetail | number | { status?: string; reason?: string; records_inserted?: number; warnings?: string[] }
  warnings?: string[]
  unprocessable_records?: number
  data_covered_until?: string
  last_sync?: string
}

export type SyncSourceKey = 'zepp' | 'google_health' | 'hevy'

export interface SyncProgress {
  is_syncing: boolean
  current_source?: SyncSourceKey | 'finalizing' | null
  source_statuses?: Partial<Record<SyncSourceKey, 'pending' | 'running' | 'completed' | 'partial' | 'error' | 'skipped'>>
}

export interface SyncProgressModalProps {
  isOpen: boolean
  onClose: () => void
  isSyncing: boolean
  syncResult?: SyncResult | null
  syncProgress?: SyncProgress | null
  onViewHistory?: () => void
  onReauthenticate?: () => void
  onRetrySync?: () => void
}

function getRecordCount(raw: unknown, explicitField?: number): number {
  if (typeof explicitField === 'number') return explicitField
  if (typeof raw === 'number') return raw
  if (raw && typeof raw === 'object' && 'records_inserted' in raw) {
    const recs = (raw as Record<string, unknown>).records_inserted
    if (typeof recs === 'number') return recs
  }
  return 0
}

function getSkippedCount(raw: unknown): number {
  if (raw && typeof raw === 'object' && 'records_skipped' in raw) {
    const skipped = (raw as Record<string, unknown>).records_skipped
    if (typeof skipped === 'number') return skipped
  }
  return 0
}

export const SyncProgressModal: React.FC<SyncProgressModalProps> = ({
  isOpen,
  onClose,
  isSyncing,
  syncResult,
  syncProgress,
  onViewHistory,
  onReauthenticate,
  onRetrySync,
}: SyncProgressModalProps) => {
  const [elapsedSeconds, setElapsedSeconds] = useState(0)

  useEffect(() => {
    let timer: ReturnType<typeof setInterval> | undefined
    if (isOpen && isSyncing) {
      setElapsedSeconds(0)
      timer = setInterval(() => {
        setElapsedSeconds((previous) => previous + 1)
      }, 1000)
    }
    return () => {
      if (timer) clearInterval(timer)
    }
  }, [isOpen, isSyncing])

  const zeppCount = getRecordCount(syncResult?.zepp, syncResult?.zepp_records_imported)
  const googleCount = getRecordCount(
    syncResult?.google_health,
    syncResult?.google_health_records_imported
  )
  const hevyCount = getRecordCount(syncResult?.hevy, syncResult?.hevy_records_imported)
  const zeppSkipped = getSkippedCount(syncResult?.zepp)
  const googleSkipped = getSkippedCount(syncResult?.google_health)
  const hevySkippedCount = getSkippedCount(syncResult?.hevy)
  const hevySkipped =
    Boolean(syncResult?.hevy &&
    typeof syncResult.hevy === 'object' &&
    'status' in syncResult.hevy &&
    (syncResult.hevy as { status?: string }).status === 'skipped')
  const hevyError =
    Boolean(syncResult?.hevy &&
    typeof syncResult.hevy === 'object' &&
    'status' in syncResult.hevy &&
    (syncResult.hevy as { status?: string }).status === 'error')

  const unprocessableTotal =
    (syncResult?.unprocessable_records ?? 0) + zeppSkipped + googleSkipped + hevySkippedCount
  const importedTotal = zeppCount + googleCount + hevyCount

  const sourceProgress = (source: SyncSourceKey, completedLabel: string) => {
    const status = syncProgress?.source_statuses?.[source]
    if (syncProgress?.current_source === source || status === 'running') {
      return { label: 'Sincronizando...', tone: 'text-cyan-600 dark:text-cyan-400 font-semibold animate-pulse' }
    }
    if (status === 'pending') {
      return { label: 'Na fila', tone: 'text-slate-500 dark:text-slate-400 font-medium' }
    }
    if (status === 'completed') {
      return { label: 'Concluído', tone: 'text-emerald-600 dark:text-emerald-400 font-semibold' }
    }
    if (status === 'partial') {
      return { label: 'Concluído com avisos', tone: 'text-amber-600 dark:text-amber-400 font-semibold' }
    }
    if (status === 'error') {
      return { label: 'Falhou', tone: 'text-rose-600 dark:text-rose-400 font-semibold' }
    }
    if (status === 'skipped') {
      return { label: 'Não configurado', tone: 'text-slate-500 dark:text-slate-400 font-medium' }
    }
    if (isSyncing) {
      return { label: 'Aguardando etapa', tone: 'text-slate-500 dark:text-slate-400 font-medium' }
    }
    return { label: completedLabel, tone: 'text-emerald-600 dark:text-emerald-400 font-bold' }
  }

  const allWarnings = useMemo(() => {
    const list: string[] = []
    if (syncResult?.warnings && Array.isArray(syncResult.warnings)) {
      list.push(...syncResult.warnings)
    }
    if (
      syncResult?.zepp &&
      typeof syncResult.zepp === 'object' &&
      Array.isArray(syncResult.zepp.warnings)
    ) {
      list.push(...syncResult.zepp.warnings)
    }
    if (
      syncResult?.google_health &&
      typeof syncResult.google_health === 'object' &&
      Array.isArray(syncResult.google_health.warnings)
    ) {
      list.push(...syncResult.google_health.warnings)
    }
    if (
      syncResult?.hevy &&
      typeof syncResult.hevy === 'object' &&
      'warnings' in syncResult.hevy &&
      Array.isArray((syncResult.hevy as SyncSourceDetail).warnings)
    ) {
      list.push(...((syncResult.hevy as SyncSourceDetail).warnings || []))
    }
    return list
  }, [syncResult])

  const isExpired =
    !isSyncing &&
    (syncResult?.status === 'expired' ||
      syncResult?.message?.toLowerCase().includes('token expirado') ||
      syncResult?.message?.toLowerCase().includes('reautenticar'))

  const isDisconnected = !isSyncing && syncResult?.status === 'disconnected'
  const isStale = !isSyncing && syncResult?.status === 'stale'
  const hasError = !isSyncing && (syncResult?.status === 'error' || Boolean(isExpired))
  const isWarning = !isSyncing && syncResult?.status === 'warning'
  const isPartial =
    !isSyncing &&
    (syncResult?.status === 'partial' ||
      (syncResult?.status === 'ok' && (unprocessableTotal > 0 || allWarnings.length > 0)))
  const isSuccess =
    !isSyncing && syncResult?.status === 'ok' && !isPartial && !isExpired && !hasError

  const warningProgress = { label: 'Em andamento', tone: 'text-amber-600 dark:text-amber-400 font-semibold' }
  const zeppProgress = isWarning ? warningProgress : sourceProgress('zepp', `${zeppCount} registros`)
  const googleProgress = isWarning ? warningProgress : sourceProgress('google_health', `${googleCount} registros`)
  const hevyProgress = isWarning ? warningProgress : sourceProgress('hevy', `${hevyCount} treinos`)

  const dataCoveredUntil =
    syncResult?.data_covered_until ||
    (typeof syncResult?.zepp === 'object' ? syncResult?.zepp?.data_covered_until : undefined)

  const heading = useMemo(() => {
    if (isSyncing) return 'Sincronizando seus dados...'
    if (isExpired) return 'Sua conexão expirou'
    if (isDisconnected) return 'Fonte de dados desconectada'
    if (isStale) return 'Dados desatualizados'
    if (isPartial) return 'Sincronização concluída com alguns avisos'
    if (isSuccess && syncResult?.outcome === 'no_new_data') return 'Sem dados novos'
    if (isSuccess) {
      return 'Sincronização concluída'
    }
    if (isWarning) return 'Sincronização em andamento'
    if (hasError) return 'Não foi possível concluir a sincronização'
    return 'Sincronização'
  }, [syncResult?.outcome, hasError, isDisconnected, isExpired, isPartial, isStale, isSuccess, isSyncing, isWarning])

  const description = useMemo(() => {
    if (isSyncing) {
      const sourceLabels: Record<NonNullable<SyncProgress['current_source']>, string> = {
        zepp: 'Coletando dados do Zepp / Amazfit',
        google_health: 'Sincronizando Google Health',
        hevy: 'Buscando treinos no Hevy',
        finalizing: 'Consolidando os resultados',
      }
      const stage = syncProgress?.current_source
        ? sourceLabels[syncProgress.current_source]
        : syncProgress?.is_syncing === false
        ? 'Etapas concluídas; aguardando a resposta final do servidor'
        : 'Conectando ao serviço de sincronização'
      return `${stage} (${elapsedSeconds}s)`
    }
    if (isExpired) {
      return (
        syncResult?.message ??
        'Sua autorização expirou. Conecte a conta novamente para continuar sincronizando seus dados.'
      )
    }
    if (isDisconnected) {
      return (
        syncResult?.message ??
        'Nenhuma fonte de saúde está conectada. Conecte um dispositivo ou uma conta nas configurações.'
      )
    }
    if (isStale) {
      return (
        syncResult?.message ??
        'Sua última sincronização foi há mais de 24 horas. Sincronize novamente para atualizar seus dados.'
      )
    }
    if (isPartial) {
      return `${importedTotal} registros importados · ${unprocessableTotal || allWarnings.length} não puderam ser processados. Veja os detalhes abaixo.`
    }
    if (isSuccess) {
      return importedTotal > 0
        ? `Seus dados foram atualizados com sucesso.${
            dataCoveredUntil ? ` Dados disponíveis até ${dataCoveredUntil}.` : ''
          }`
        : 'A sincronização terminou, mas não encontramos dados novos.'
    }
    if (isWarning) {
      return (
        syncResult?.message ??
        'A sincronização já está em andamento. Aguarde a conclusão antes de iniciar outra.'
      )
    }
    if (hasError) {
      return syncResult?.message ?? 'Não foi possível concluir a sincronização. Verifique sua conexão e tente novamente.'
    }
    return 'Aguardando a atualização dos seus dados...'
  }, [
    allWarnings.length,
    dataCoveredUntil,
    elapsedSeconds,
    hasError,
    importedTotal,
    isDisconnected,
    isExpired,
    isPartial,
    isStale,
    isSuccess,
    isSyncing,
    isWarning,
    syncResult?.message,
    syncProgress?.current_source,
    syncProgress?.is_syncing,
    unprocessableTotal,
  ])

  if (!isOpen) return null

  const statusTone = isSuccess
    ? 'border-emerald-500/30 bg-white dark:bg-slate-900'
    : isPartial || isWarning || isStale
    ? 'border-amber-500/40 bg-white dark:bg-slate-900'
    : hasError || isExpired
    ? 'border-rose-500/40 bg-white dark:bg-slate-900'
    : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      showCloseButton={false}
      ariaLabel={heading}
      size="md"
      className={statusTone}
      contentClassName="p-6 text-center"
    >
      {!isSyncing && (
        <div className="flex justify-end -mt-2 -mr-2 mb-1">
          <IconButton
            icon={X}
            onClick={onClose}
            aria-label="Fechar"
            variant="ghost"
            size="sm"
            className="text-slate-400 hover:text-slate-900 dark:hover:text-white"
          />
        </div>
      )}

      <div className="flex flex-col items-center justify-center mb-6">
        {isSyncing ? (
          <div className="relative w-20 h-20 mb-4 flex items-center justify-center">
            <div className="absolute inset-0 rounded-full border-4 border-emerald-500/20 border-t-emerald-500 animate-spin" />
            <RefreshCw className="w-8 h-8 text-emerald-600 dark:text-emerald-400 animate-pulse" />
          </div>
        ) : isSuccess ? (
          <div className="w-20 h-20 rounded-full bg-emerald-500/10 border border-emerald-500/40 flex items-center justify-center mb-4 text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="w-10 h-10" />
          </div>
        ) : isPartial ? (
          <div className="w-20 h-20 rounded-full bg-amber-500/10 border border-amber-500/40 flex items-center justify-center mb-4 text-amber-600 dark:text-amber-400">
            <AlertTriangle className="w-10 h-10" />
          </div>
        ) : isExpired ? (
          <div className="w-20 h-20 rounded-full bg-rose-500/10 border border-rose-500/40 flex items-center justify-center mb-4 text-rose-600 dark:text-rose-400">
            <KeyRound className="w-10 h-10" />
          </div>
        ) : isStale ? (
          <div className="w-20 h-20 rounded-full bg-amber-500/10 border border-amber-500/40 flex items-center justify-center mb-4 text-amber-600 dark:text-amber-400">
            <Clock className="w-10 h-10" />
          </div>
        ) : isWarning ? (
          <div className="w-20 h-20 rounded-full bg-amber-500/10 border border-amber-500/40 flex items-center justify-center mb-4 text-amber-600 dark:text-amber-400">
            <AlertCircle className="w-10 h-10" />
          </div>
        ) : hasError ? (
          <div className="w-20 h-20 rounded-full bg-rose-500/10 border border-rose-500/40 flex items-center justify-center mb-4 text-rose-600 dark:text-rose-400">
            <AlertCircle className="w-10 h-10" />
          </div>
        ) : (
          <div className="w-20 h-20 rounded-full bg-amber-500/10 border border-amber-500/40 flex items-center justify-center mb-4 text-amber-600 dark:text-amber-400">
            <AlertCircle className="w-10 h-10" />
          </div>
        )}

        <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">{heading}</h2>
        <p
          className={`text-xs mt-1 leading-relaxed ${
            hasError || isExpired
              ? 'text-rose-600 dark:text-rose-300'
              : isPartial || isWarning || isStale
              ? 'text-amber-600 dark:text-amber-400'
              : 'text-slate-600 dark:text-slate-400'
          }`}
        >
          {description}
        </p>
      </div>

      <div
        className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-2 mb-6 overflow-hidden"
        role={isSyncing ? 'progressbar' : undefined}
        aria-label={isSyncing ? 'Progresso da sincronização' : undefined}
        aria-valuetext={isSyncing ? description : undefined}
      >
        <div
          className={`h-full transition-all duration-500 ${
            isSyncing
              ? 'sync-progress-indeterminate w-1/3 bg-cyan-500'
              : isSuccess
              ? 'w-full bg-emerald-500'
              : isPartial || isWarning || isStale
              ? 'w-full bg-amber-500'
              : 'w-full bg-rose-500'
          }`}
        />
      </div>

      <div className="space-y-2 mb-6 text-left">
        <div
          className={`flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/80 border text-xs ${
            hasError
              ? 'border-rose-500/30'
              : isPartial || isWarning
              ? 'border-amber-500/30'
              : 'border-slate-200 dark:border-slate-800'
          }`}
        >
          <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300 font-medium">
            <Activity className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
            <span>Zepp / Amazfit (sono, frequência cardíaca, passos)</span>
          </div>
          <span className={zeppProgress.tone}>
            {zeppProgress.label}
          </span>
        </div>

        <div
          className={`flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/80 border text-xs ${
            hasError
              ? 'border-rose-500/30'
              : isPartial || isWarning
              ? 'border-amber-500/30'
              : 'border-slate-200 dark:border-slate-800'
          }`}
        >
          <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300 font-medium">
            <Shield className="w-4 h-4 text-cyan-600 dark:text-cyan-400 shrink-0" />
            <span>Google Health (passos, sono, frequência cardíaca, peso)</span>
          </div>
          <span className={googleProgress.tone}>
            {googleProgress.label}
          </span>
        </div>

        <div
          className={`flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/80 border text-xs ${
            hasError || hevyError
              ? 'border-rose-500/30'
              : isPartial || isWarning
              ? 'border-amber-500/30'
              : 'border-slate-200 dark:border-slate-800'
          }`}
        >
          <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300 font-medium">
            <Dumbbell className="w-4 h-4 text-purple-600 dark:text-purple-400 shrink-0" />
            <span>Hevy (musculação, séries, volume)</span>
          </div>
          <span className={hevyProgress.tone}>
            {hevyError
              ? 'Falhou'
              : hevySkipped
              ? 'Não configurado'
              : hevyProgress.label}
          </span>
        </div>
      </div>

      {/* Detalhes expansíveis com progressive disclosure para avisos parciais */}
      {(allWarnings.length > 0 || unprocessableTotal > 0) && !isSyncing && (
        <details className="mb-6 text-left rounded-radius-md border border-amber-500/30 bg-amber-500/5 p-3 text-xs group">
          <summary className="font-semibold text-amber-800 dark:text-amber-300 cursor-pointer flex items-center justify-between select-none list-none">
            <span>
              Ver detalhes ({unprocessableTotal > 0 ? `${unprocessableTotal} não processados` : ''}
              {unprocessableTotal > 0 && allWarnings.length > 0 ? ' · ' : ''}
              {allWarnings.length > 0 ? `${allWarnings.length} avisos` : ''})
            </span>
            <ChevronDown className="h-4 w-4 text-amber-600 transition-transform group-open:rotate-180" />
          </summary>
          <div className="mt-3 pt-2 border-t border-amber-500/20 space-y-1.5 text-slate-700 dark:text-slate-300">
            {allWarnings.length > 0 ? (
              allWarnings.map((warn, index) => (
                <div key={index} className="flex items-start gap-1.5 font-mono text-xs leading-tight">
                  <span className="text-amber-600 dark:text-amber-400">•</span>
                  <span>{warn}</span>
                </div>
              ))
            ) : (
              <p className="text-slate-500 dark:text-slate-400">
                Alguns registros não foram importados porque a data ou o formato não pôde ser reconhecido.
              </p>
            )}
          </div>
        </details>
      )}

      {!isSyncing && (
        <div className="flex flex-col gap-2">
          {isExpired && onReauthenticate && (
            <Button
              type="button"
              variant="primary"
              size="md"
              onClick={() => {
                onClose()
                onReauthenticate()
              }}
              leftIcon={KeyRound}
              className="w-full bg-rose-600 hover:bg-rose-500 text-white"
            >
              Conectar novamente
            </Button>
          )}

          {hasError && onRetrySync && !isExpired && (
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={() => {
                onClose()
                onRetrySync()
              }}
              leftIcon={RefreshCw}
              className="w-full"
            >
              Tentar novamente
            </Button>
          )}

          {onViewHistory && (
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={() => {
                onClose()
                onViewHistory()
              }}
              leftIcon={Eye}
              className="w-full text-slate-800 dark:text-slate-200"
            >
              Ver histórico
            </Button>
          )}

          <Button
            type="button"
            variant={isSuccess ? 'primary' : hasError ? 'destructive' : 'secondary'}
            size="md"
            onClick={onClose}
            className="w-full"
          >
            {isSuccess ? 'Fechar e atualizar painel' : 'Fechar'}
          </Button>
        </div>
      )}
    </Modal>
  )
}
