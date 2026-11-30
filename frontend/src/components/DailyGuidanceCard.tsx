import React, { useEffect, useState } from 'react'
import { Compass, ArrowUpRight, ArrowDownRight } from 'lucide-react'
import { requestJson } from '../lib/api'

interface Factor {
  metric: string
  label: string
  change_pct?: number
  impact: 'positive' | 'negative' | 'neutral'
}

interface GuidanceResponse {
  state: 'optimal' | 'moderate' | 'recover' | 'insufficient_data'
  label: string
  confidence: string
  score?: number | null
  factors: Factor[]
  primary_action: string
  limitations: string[]
  coverage?: { objective_components: number }
  method_version?: string
}

interface DailyGuidanceCardProps {
  selectedDate: string
  refreshKey?: number
  presentation?: 'default' | 'editorial'
}

export const DailyGuidanceCard: React.FC<DailyGuidanceCardProps> = ({ selectedDate, refreshKey, presentation = 'default' }) => {
  const [guidance, setGuidance] = useState<GuidanceResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let isMounted = true
    setLoading(true)
    setFailed(false)
    setGuidance(null)
    requestJson<GuidanceResponse>(`/api/daily-guidance?date_ref=${selectedDate}`)
      .then((data) => {
        if (isMounted) setGuidance(data)
      })
      .catch(() => {
        if (isMounted) setFailed(true)
      })
      .finally(() => {
        if (isMounted) setLoading(false)
      })

    return () => {
      isMounted = false
    }
  }, [selectedDate, refreshKey])

  if (failed) return <div role="status" className={`surface-card p-4 text-sm ${presentation === 'editorial' ? 'rounded-radius-xl' : ''}`}>Não foi possível carregar a orientação diária. Tente atualizar os dados.</div>
  if (!guidance) return loading ? <div role="status" className={`surface-card p-4 text-sm ${presentation === 'editorial' ? 'rounded-radius-xl' : ''}`}>Carregando orientação diária...</div> : null

  const stateKey = guidance?.state in { optimal: 1, moderate: 1, recover: 1, insufficient_data: 1 }
    ? guidance.state
    : 'insufficient_data'

  const stateColors = {
    optimal: 'bg-emerald-500/5 dark:bg-emerald-950/20 border-emerald-500/30 text-emerald-600 dark:text-emerald-400',
    moderate: 'bg-amber-500/5 dark:bg-amber-950/20 border-amber-500/30 text-amber-600 dark:text-amber-400',
    recover: 'bg-violet-500/5 dark:bg-violet-950/20 border-violet-500/30 text-violet-600 dark:text-violet-400',
    insufficient_data: 'bg-slate-500/5 dark:bg-slate-900 border-slate-500/30 text-slate-600 dark:text-slate-400',
  }[stateKey]

  const factorsList = Array.isArray(guidance?.factors) ? guidance.factors : []
  const limitationsList = Array.isArray(guidance?.limitations) ? guidance.limitations : []
  const guidanceLabel = !guidance.label || /^(unavailable|insufficient_data)$/i.test(guidance.label.trim())
    ? 'Dados insuficientes'
    : guidance.label
  const coverageText = guidance.method_version?.startsWith('health-scoring@2.') && guidance.coverage
    ? `${guidance.coverage.objective_components} de 3 sinais objetivos elegíveis`
    : null

  if (presentation === 'editorial') {
    return (
      <section aria-label="Orientação do dia" className="rounded-radius-xl border border-emerald-500/30 bg-emerald-500/5 p-5 sm:p-6 dark:border-emerald-800/60 dark:bg-emerald-950/25">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">Orientação do dia</h3>
          <span className="rounded-radius-full border border-emerald-500/30 bg-white/80 px-2.5 py-1 text-xs font-semibold text-emerald-800 dark:border-emerald-700/60 dark:bg-slate-900/70 dark:text-emerald-300">
            {guidanceLabel}
          </span>
        </div>
        <p className="mt-3 max-w-4xl text-lg font-medium leading-relaxed text-slate-800 sm:text-xl dark:text-slate-100">
          {guidance.primary_action || 'Confira seus registros e observe como você está hoje.'}
        </p>
        {limitationsList.length > 0 && (
          <p className="mt-3 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Dados limitados: {limitationsList.join('; ')}
          </p>
        )}
        {coverageText && <p className="mt-2 text-xs font-semibold text-slate-600 dark:text-slate-400">{coverageText}</p>}
      </section>
    )
  }

  if (stateKey === 'insufficient_data') {
    const reasonText =
      limitationsList.length > 0
        ? limitationsList.join(' • ')
        : guidance?.primary_action && !/^sem dados suficientes/i.test(guidance.primary_action.trim())
          ? guidance.primary_action
          : 'Aguardando histórico contínuo de sono, VFC e recuperação para recomendar intensidade.'

    return (
      <div className="px-4 py-3.5 rounded-radius-xl surface-card border border-slate-200 dark:border-slate-800 shadow-xs space-y-2.5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="flex items-start sm:items-center gap-3 min-w-0">
            <div className="p-2 rounded-radius-md bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-500 dark:text-slate-400 shrink-0">
              <Compass className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Orientação diária
                </span>
                <span className="text-slate-300 dark:text-slate-700" aria-hidden="true">•</span>
                <h2 className="text-sm font-bold text-slate-900 dark:text-white tracking-tight">
                  {guidanceLabel}
                </h2>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5 leading-relaxed">
                {reasonText}
              </p>
              {coverageText && <p className="mt-1 text-xs font-semibold text-slate-600 dark:text-slate-400">{coverageText}</p>}
            </div>
          </div>

          {guidance?.score != null && (
            <div className="text-left sm:text-right shrink-0">
              <span className="text-xl font-black text-slate-900 dark:text-white tabular-nums">{guidance.score}</span>
              <span className="text-xs font-bold uppercase block text-slate-500 dark:text-slate-400">Prontidão</span>
            </div>
          )}
        </div>

        {factorsList.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pt-1.5 border-t border-slate-100 dark:border-slate-800/80">
            <span className="text-xs font-bold text-slate-500 dark:text-slate-400">Fatores Chave:</span>
            {factorsList.map((factor, idx) => (
              <span
                key={idx}
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-radius-md text-xs font-bold border ${
                  factor.impact === 'negative'
                    ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                    : 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                }`}
              >
                {factor.impact === 'negative' ? <ArrowDownRight className="h-3.5 w-3.5" aria-hidden="true" /> : <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />}
                {factor.label} {typeof factor.change_pct === 'number' && Number.isFinite(factor.change_pct) && factor.change_pct !== 0 && `(${factor.change_pct > 0 ? '+' : ''}${factor.change_pct}%)`}
              </span>
            ))}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className={`p-6 rounded-radius-xl surface-card border ${stateColors} shadow-sm space-y-4`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-radius-md bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
            <Compass className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-black uppercase tracking-wider opacity-75">Como estou hoje?</span>
              <span className="px-2 py-0.5 rounded-radius-full text-xs font-bold bg-slate-900/10 dark:bg-white/10 uppercase">
                {({ high: 'Confiança alta', medium: 'Confiança moderada', low: 'Confiança baixa', unavailable: 'Dados insuficientes' } as Record<string, string>)[guidance?.confidence] || 'Dados insuficientes'}
              </span>
            </div>
            <h2 className="text-xl font-black text-slate-900 dark:text-white tracking-tight">{guidanceLabel}</h2>
          </div>
        </div>

        {guidance?.score != null && (
          <div className="text-right">
            <span className="text-3xl font-black text-slate-900 dark:text-white tracking-tight">{guidance.score}</span>
            <span className="text-xs font-bold uppercase block text-slate-500 dark:text-slate-400">Score Prontidão</span>
          </div>
        )}
      </div>

      <div className="p-4 rounded-radius-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-800/80">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 block mb-1">
          Ação Recomendada Hoje
        </span>
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          {guidance?.primary_action || 'Sem dados suficientes para recomendar intensidade.'}
        </p>
      </div>

      {limitationsList.length > 0 && (
        <div className="p-3 rounded-radius-md bg-slate-500/10 border border-slate-500/20 text-xs text-slate-600 dark:text-slate-400 space-y-1">
          <span className="font-bold">Limitações de Dados:</span>
          <ul className="list-disc list-inside">
            {limitationsList.map((lim, idx) => (
              <li key={idx}>{lim}</li>
            ))}
          </ul>
        </div>
      )}

      {factorsList.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs font-bold text-slate-500 dark:text-slate-400">Fatores Chave:</span>
          {factorsList.map((factor, idx) => (
            <span
              key={idx}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-radius-md text-xs font-bold border ${
                factor.impact === 'negative'
                  ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
                  : 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
              }`}
            >
              {factor.impact === 'negative' ? <ArrowDownRight className="h-3.5 w-3.5" aria-hidden="true" /> : <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />}
              {factor.label} {typeof factor.change_pct === 'number' && Number.isFinite(factor.change_pct) && factor.change_pct !== 0 && `(${factor.change_pct > 0 ? '+' : ''}${factor.change_pct}%)`}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
