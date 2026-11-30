import React, { useEffect, useState } from 'react'
import { Modal } from '../ui'
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  Scale,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react'
import { fetchBeforeAfterIntervention, fetchNOf1Confounders } from './api'
import type { BeforeAfterAnalysisResponse, ConfounderReport, CovariateItem } from './types'

const PHASE_LABELS = { before: 'Antes', during: 'Durante', after: 'Após' } as const
const PHASE_STATUS_LABELS: Record<string, string> = {
  completed: 'Período concluído',
  ongoing: 'Intervenção em andamento',
  window_limited: 'Janela limitada para comparação',
  not_started: 'Período ainda não iniciado',
  available: 'Período posterior disponível',
  partial: 'Período posterior parcial',
}

export interface ConfounderBalanceModalProps {
  isOpen: boolean
  onClose: () => void
  experimentId?: number
  experimentTitle?: string
  interventionId?: number
  interventionName?: string
  initialData?: ConfounderReport
}

export const ConfounderBalanceModal: React.FC<ConfounderBalanceModalProps> = ({
  isOpen,
  onClose,
  experimentId,
  experimentTitle,
  interventionId,
  interventionName,
  initialData,
}) => {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [report, setReport] = useState<ConfounderReport | null>(initialData || null)
  const [beforeAfterData, setBeforeAfterData] = useState<BeforeAfterAnalysisResponse | null>(null)

  useEffect(() => {
    if (!isOpen) return

    if (initialData) {
      setReport(initialData)
      return
    }

    const loadData = async () => {
      setLoading(true)
      setError(null)
      try {
        if (experimentId) {
          const res = await fetchNOf1Confounders(experimentId)
          setReport(res)
        } else if (interventionId) {
          const res = await fetchBeforeAfterIntervention(interventionId)
          setBeforeAfterData(res)
          setReport(res.confounder_report)
        }
      } catch (err: any) {
        setError(err.message || 'Não foi possível analisar os fatores que podem influenciar o resultado.')
      } finally {
        setLoading(false)
      }
    }

    loadData()
  }, [isOpen, experimentId, interventionId, initialData])

  if (!isOpen) return null

  const getCategoryBadge = (category: string) => {
    switch (category) {
      case 'substance':
        return (
          <span className="px-1.5 py-0.5 rounded text-xs font-bold bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/20">
            Substância
          </span>
        )
      case 'exercise':
        return (
          <span className="px-1.5 py-0.5 rounded text-xs font-bold bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20">
            Exercício
          </span>
        )
      case 'routine':
        return (
          <span className="px-1.5 py-0.5 rounded text-xs font-bold bg-blue-500/10 text-blue-700 dark:text-blue-400 border border-blue-500/20">
            Rotina
          </span>
        )
      case 'supplement':
        return (
          <span className="px-1.5 py-0.5 rounded text-xs font-bold bg-purple-500/10 text-purple-700 dark:text-purple-400 border border-purple-500/20">
            Suplementação
          </span>
        )
      case 'sleep':
        return (
          <span className="px-1.5 py-0.5 rounded text-xs font-bold bg-indigo-500/10 text-indigo-700 dark:text-indigo-400 border border-indigo-500/20">
            Sono
          </span>
        )
      default:
        return (
          <span className="px-1.5 py-0.5 rounded text-xs font-bold bg-slate-500/10 text-slate-700 dark:text-slate-400 border border-slate-500/20">
            {category}
          </span>
        )
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Fatores que podem influenciar o resultado"
      description="Comparamos os períodos para identificar fatores da sua rotina que podem influenciar a análise."
      icon={
        <span className="p-1.5 rounded-xl bg-violet-500/10 text-violet-600 dark:text-violet-400 border border-violet-500/20 shrink-0">
          <Scale className="h-5 w-5" />
        </span>
      }
      size="3xl"
      closeButtonAriaLabel="Fechar modal"
      footer={
        <div className="flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 transition"
          >
            Fechar
          </button>
        </div>
      }
    >
      {(experimentTitle || interventionName) && (
        <div className="mb-4">
          <span className="inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold bg-violet-100 text-violet-800 dark:bg-violet-950/50 dark:text-violet-300 border border-violet-200 dark:border-violet-800/60">
            {experimentTitle || interventionName}
          </span>
        </div>
      )}

      <div className="space-y-4 pr-1">
        {loading && (
            <div className="py-16 text-center text-slate-500 space-y-2">
              <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-violet-500 border-t-transparent" />
              <p className="text-xs font-medium">Analisando sua rotina em busca de fatores que podem influenciar o resultado...</p>
            </div>
          )}

          {error && (
            <div className="p-4 rounded-2xl bg-rose-500/10 border border-rose-500/30 text-rose-800 dark:text-rose-300 text-xs flex items-center justify-between">
              <span>{error}</span>
              <button
                onClick={onClose}
                className="px-2.5 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 font-semibold"
              >
                Fechar
              </button>
            </div>
          )}

          {!loading && !error && report && (
            <>
              {/* Janelas Temporais */}
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                  <span className="text-xs uppercase font-bold text-slate-500 dark:text-slate-400 block tracking-wider">
                    Período de Controle
                  </span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200 mt-0.5 block">
                    {report.control_period.start} até {report.control_period.end} ({report.control_period.days} dias)
                  </span>
                </div>
                <div className="p-3 rounded-2xl bg-violet-500/5 dark:bg-violet-950/30 border border-violet-500/20">
                  <span className="text-xs uppercase font-bold text-violet-600 dark:text-violet-400 block tracking-wider">
                    Período de Intervenção
                  </span>
                  <span className="font-semibold text-violet-900 dark:text-violet-200 mt-0.5 block">
                    {report.treatment_period.start} até {report.treatment_period.end} ({report.treatment_period.days} dias)
                  </span>
                </div>
              </div>

              {beforeAfterData?.phase_summaries && (
                <section aria-label="Resultados descritivos por fase" className="space-y-2 rounded-radius-lg border border-slate-200 p-3 dark:border-slate-800">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">Antes, durante e após</h3>
                    <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">Médias e medianas descritivas de {beforeAfterData.target_metric_name ?? beforeAfterData.target_metric ?? 'métrica selecionada'}; não demonstram causalidade.</p>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-3">
                    {Object.entries(PHASE_LABELS).map(([key, label]) => {
                      const phase = beforeAfterData.phase_summaries?.[key as keyof typeof PHASE_LABELS]
                      if (!phase) return null
                      const numberFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
                      const dates = phase.period.start && phase.period.end
                        ? `${phase.period.start} até ${phase.period.end}`
                        : PHASE_STATUS_LABELS[phase.status] ?? 'Janela indisponível'
                      return (
                        <div key={key} className="rounded-radius-md bg-slate-50 p-3 dark:bg-slate-950/60">
                          <h4 className="text-xs font-bold text-slate-800 dark:text-slate-200">{label}</h4>
                          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{dates}</p>
                          <p className="mt-2 text-sm font-semibold tabular-nums text-slate-900 dark:text-white">
                            {phase.data_status === 'available' && phase.statistics.mean != null
                              ? `Média ${numberFormat.format(phase.statistics.mean)} · mediana ${numberFormat.format(phase.statistics.median ?? phase.statistics.mean)}`
                              : 'Sem observações suficientes'}
                          </p>
                          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{phase.period.observations_count}/{phase.period.calendar_days} dias com observação</p>
                          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{PHASE_STATUS_LABELS[phase.status] ?? phase.status}</p>
                        </div>
                      )
                    })}
                  </div>
                  <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">Dados ausentes permanecem lacunas. A comparação é observacional e não atribui mudanças à intervenção.</p>
                </section>
              )}

              {/* Banner de Viés Explicativo */}
              {report.has_severe_confounding ? (
                <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 dark:bg-amber-950/30 text-amber-950 dark:text-amber-200 space-y-1.5">
                  <div className="flex items-center gap-2 font-bold text-xs sm:text-sm text-amber-800 dark:text-amber-400">
                    <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                    <span>Encontramos {report.imbalanced_factors_count} fator(es) que podem influenciar o resultado</span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                    {report.warning_summary}
                  </p>
                </div>
              ) : (
                <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 dark:bg-emerald-950/30 text-emerald-950 dark:text-emerald-200 space-y-1.5">
                  <div className="flex items-center gap-2 font-bold text-xs sm:text-sm text-emerald-800 dark:text-emerald-400">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                    <span>Poucos fatores que podem influenciar o resultado foram encontrados.</span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                    {report.warning_summary}
                  </p>
                </div>
              )}

              {/* Tabela de Balanço de Covariáveis */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                    Detalhamento dos fatores de influência
                  </h3>
                  <span className="text-xs text-slate-500 dark:text-slate-400">
                    Critério de Desequilíbrio: |d| ≥ 0.30 ou |Δ%| ≥ 20%
                  </span>
                </div>

                <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
                  <table className="w-full text-left text-xs border-collapse">
                    <caption className="sr-only">Detalhamento dos fatores de influência</caption>
                    <thead>
                      <tr className="bg-slate-50 dark:bg-slate-950 border-b border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-400">
                        <th scope="col" className="py-2.5 px-3 font-semibold">Fator de influência</th>
                        <th scope="col" className="py-2.5 px-3 font-semibold text-right">Controle</th>
                        <th scope="col" className="py-2.5 px-3 font-semibold text-right">Intervenção</th>
                        <th scope="col" className="py-2.5 px-3 font-semibold text-right">Δ%</th>
                        <th scope="col" className="py-2.5 px-3 font-semibold text-right">Cohen's d</th>
                        <th scope="col" className="py-2.5 px-3 font-semibold text-center">Balanço</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                      {report.covariates.map((cov: CovariateItem) => {
                        const isPos = cov.delta_pct > 0
                        return (
                          <tr
                            key={cov.key}
                            className={`hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition ${
                              cov.is_imbalanced ? 'bg-amber-50/40 dark:bg-amber-950/15' : ''
                            }`}
                          >
                            <td className="py-2.5 px-3">
                              <div className="flex items-center gap-1.5 flex-wrap">
                                <span className="font-semibold text-slate-900 dark:text-white">
                                   {cov.name}
                                </span>
                                {getCategoryBadge(cov.category)}
                              </div>
                              {cov.detail_text && (
                                <span className="text-xs text-slate-500 dark:text-slate-400 block mt-0.5">
                                  {cov.detail_text}
                                </span>
                              )}
                            </td>
                            <td className="py-2.5 px-3 text-right font-medium text-slate-700 dark:text-slate-300">
                              {cov.control_mean} {cov.unit}
                            </td>
                            <td className="py-2.5 px-3 text-right font-medium text-slate-700 dark:text-slate-300">
                              {cov.treatment_mean} {cov.unit}
                            </td>
                            <td className="py-2.5 px-3 text-right font-semibold">
                              <span
                                className={
                                  cov.delta_pct === 0
                                    ? 'text-slate-500'
                                    : isPos
                                    ? 'text-emerald-700 dark:text-emerald-400'
                                    : 'text-rose-700 dark:text-rose-400'
                                }
                              >
                                {cov.delta_pct > 0 ? `+${cov.delta_pct}%` : `${cov.delta_pct}%`}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-right font-mono font-bold text-slate-700 dark:text-slate-300">
                              {cov.standardized_diff}
                            </td>
                            <td className="py-2.5 px-3 text-center">
                              {cov.is_imbalanced ? (
                                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold bg-amber-500/15 text-amber-800 dark:text-amber-400 border border-amber-500/30">
                                  <AlertTriangle className="h-3 w-3" /> Desequilibrado
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20">
                                  <CheckCircle2 className="h-3 w-3" /> Balanceado
                                </span>
                              )}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Salvaguarda Clínica / Aviso Metodológico */}
              <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-400 flex items-start gap-2.5">
                <ShieldAlert className="h-4 w-4 shrink-0 text-slate-500 mt-0.5" />
                <div className="space-y-0.5">
                  <span className="font-bold text-slate-800 dark:text-slate-200 block">
                    Como interpretar este resultado
                  </span>
                  <p className="leading-relaxed">
                    {report.disclaimer}
                  </p>
                </div>
              </div>
            </>
          )}
        </div>
    </Modal>
  )
}
