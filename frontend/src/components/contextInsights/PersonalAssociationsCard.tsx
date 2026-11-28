import React, { useEffect, useMemo, useState } from 'react'
import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Eye,
  EyeOff,
  Minus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import {
  fetchPersonalAssociations,
  recomputePersonalAssociations,
  submitInsightFeedback,
} from './api'
import type { PersonalAssociation } from './types'
import { EmptyState, Button, IconButton, useToast } from '../ui'

interface PersonalAssociationsCardProps {
  initialMetric?: string
}

type ImpactFilter = 'all' | 'negative' | 'positive' | 'neutral'

const HIDE_STABLE_STORAGE_KEY = 'longevity-routine-hide-stable'

const METRIC_LABELS: Record<string, string> = {
  hrv_ms: 'HRV (VFC)',
  rhr_bpm: 'FC de Repouso',
  sleep_minutes: 'Duração do Sono',
  sleep_deep_min: 'Sono Profundo',
  sleep_rem_min: 'Sono REM',
  body_battery_start: 'Bateria Corporal',
  weight_kg: 'Peso Corporal',
}

const METRIC_UNITS: Record<string, string> = {
  hrv_ms: 'ms',
  rhr_bpm: 'bpm',
  sleep_minutes: 'min',
  sleep_deep_min: 'min',
  sleep_rem_min: 'min',
  body_battery_start: 'pts',
  weight_kg: 'kg',
}

function getMetricDisplayName(item: PersonalAssociation): string {
  if (item.target_metric_name) return item.target_metric_name
  return METRIC_LABELS[item.target_metric] || (item.target_metric || '').replace(/_/g, ' ')
}

function getMetricUnit(item: PersonalAssociation): string {
  if (item.unit) return item.unit
  return METRIC_UNITS[item.target_metric] || ''
}

function formatMetricValue(metric: string, value: number, unit?: string | null): string {
  if (metric === 'sleep_minutes') {
    const totalMin = Math.max(0, Math.round(value))
    const hours = Math.floor(totalMin / 60)
    const mins = totalMin % 60
    return `${hours}h ${String(mins).padStart(2, '0')}m`
  }
  if (metric === 'sleep_deep_min' || metric === 'sleep_rem_min') {
    const totalMin = Math.max(0, Math.round(value))
    if (totalMin >= 60) {
      const hours = Math.floor(totalMin / 60)
      const mins = totalMin % 60
      return `${hours}h ${String(mins).padStart(2, '0')}m`
    }
    return `${totalMin} min`
  }
  const resolvedUnit = unit || METRIC_UNITS[metric] || ''
  return `${value.toFixed(1)} ${resolvedUnit}`.trim()
}

function formatDeltaValue(
  metric: string,
  deltaAbs?: number | null,
  deltaPct?: number | null,
  unit?: string | null,
): string {
  const pctStr =
    deltaPct != null ? `${deltaPct > 0 ? '+' : ''}${deltaPct.toFixed(1)}%` : null

  if (deltaAbs != null) {
    let absPart = ''
    if (
      metric === 'sleep_minutes' ||
      metric === 'sleep_deep_min' ||
      metric === 'sleep_rem_min'
    ) {
      const sign = deltaAbs > 0 ? '+' : deltaAbs < 0 ? '-' : ''
      const mins = Math.abs(Math.round(deltaAbs))
      if (mins >= 60) {
        absPart = `${sign}${Math.floor(mins / 60)}h ${String(mins % 60).padStart(2, '0')}m`
      } else {
        absPart = `${sign}${mins} min`
      }
    } else {
      const resolvedUnit = unit || METRIC_UNITS[metric] || ''
      const sign = deltaAbs > 0 ? '+' : ''
      absPart = `${sign}${deltaAbs.toFixed(1)} ${resolvedUnit}`.trim()
    }
    return pctStr ? `${absPart} (${pctStr})` : absPart
  }

  return pctStr || '—'
}

function resolveImpactType(item: PersonalAssociation): 'negative' | 'positive' | 'neutral' {
  if (
    item.impact_type === 'negative' ||
    item.impact_type === 'positive' ||
    item.impact_type === 'neutral'
  ) {
    return item.impact_type
  }
  const delta = item.mean_delta_pct ?? 0
  if (Math.abs(delta) < 2.0) return 'neutral'
  if (item.target_metric === 'rhr_bpm') return delta > 0 ? 'negative' : 'positive'
  if (
    item.target_metric === 'hrv_ms' ||
    item.target_metric === 'sleep_minutes' ||
    item.target_metric === 'sleep_deep_min' ||
    item.target_metric === 'sleep_rem_min' ||
    item.target_metric === 'body_battery_start'
  ) {
    return delta < 0 ? 'negative' : 'positive'
  }
  return 'neutral'
}

export const PersonalAssociationsCard: React.FC<PersonalAssociationsCardProps> = ({
  initialMetric,
}) => {
  const { showToast } = useToast()
  const [associations, setAssociations] = useState<PersonalAssociation[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [recomputing, setRecomputing] = useState<boolean>(false)
  const [selectedMetric, setSelectedMetric] = useState<string>(initialMetric || '')
  const [impactFilter, setImpactFilter] = useState<ImpactFilter>('all')
  const [hideStablePatterns, setHideStablePatterns] = useState<boolean>(() => {
    try {
      return localStorage.getItem(HIDE_STABLE_STORAGE_KEY) === 'true'
    } catch {
      return false
    }
  })
  const [expanded, setExpanded] = useState<boolean>(false)
  const [feedbackState, setFeedbackState] = useState<
    Record<string, 'submitting' | 'helpful' | 'not_helpful'>
  >({})

  const loadData = () => {
    setLoading(true)
    fetchPersonalAssociations(selectedMetric || undefined)
      .then(res => {
        if (res && Array.isArray(res.items)) {
          setAssociations(res.items.filter(it => Boolean(it && it.target_metric)))
        } else {
          setAssociations([])
        }
      })
      .catch(() => {
        setAssociations([])
      })
      .finally(() => {
        setLoading(false)
      })
  }

  useEffect(() => {
    setImpactFilter('all')
    loadData()
  }, [selectedMetric])

  const handleRecompute = async () => {
    setRecomputing(true)
    try {
      await recomputePersonalAssociations(selectedMetric || undefined)
      loadData()
    } catch (e: any) {
      showToast(e?.message || 'Falha ao recalcular padrões.', 'error')
    } finally {
      setRecomputing(false)
    }
  }

  const handleFeedback = async (item: PersonalAssociation, isHelpful: boolean) => {
    if (feedbackState[item.id] === 'submitting') return
    setFeedbackState(prev => ({ ...prev, [item.id]: 'submitting' }))
    try {
      await submitInsightFeedback({
        metric: item.target_metric,
        date_ref: item.last_observation_at || new Date().toISOString().slice(0, 10),
        is_helpful: isHelpful,
        factor_key: item.factor,
        user_rating: isHelpful ? 'relevant' : 'irrelevant',
      })
      setFeedbackState(prev => ({
        ...prev,
        [item.id]: isHelpful ? 'helpful' : 'not_helpful',
      }))
      setAssociations(prev =>
        prev.map(a =>
          a.id === item.id
            ? { ...a, user_feedback_balance: a.user_feedback_balance + (isHelpful ? 1 : -1) }
            : a,
        ),
      )
      showToast('Feedback registrado para calibrar seus padrões.', 'success')
    } catch (e: any) {
      setFeedbackState(prev => {
        const next = { ...prev }
        delete next[item.id]
        return next
      })
      showToast(e?.message || 'Não foi possível registrar o feedback.', 'error')
    }
  }

  const dedupedAssociations = useMemo(() => {
    const seen = new Set<string>()
    const out: PersonalAssociation[] = []
    for (const item of associations) {
      const key = `${item.factor}::${item.target_metric}`
      if (!seen.has(key)) {
        seen.add(key)
        out.push(item)
      }
    }
    return out
  }, [associations])

  const impactCounts = useMemo(() => {
    let negative = 0
    let positive = 0
    let neutral = 0
    for (const item of dedupedAssociations) {
      const t = resolveImpactType(item)
      if (t === 'negative') negative += 1
      else if (t === 'positive') positive += 1
      else neutral += 1
    }
    return {
      all: dedupedAssociations.length,
      negative,
      positive,
      neutral,
    }
  }, [dedupedAssociations])

  const toggleHideStablePatterns = () => {
    setHideStablePatterns(prev => {
      const next = !prev
      try {
        localStorage.setItem(HIDE_STABLE_STORAGE_KEY, String(next))
      } catch {}
      return next
    })
  }

  const filteredAssociations = useMemo(() => {
    if (impactFilter === 'all') {
      if (hideStablePatterns) {
        return dedupedAssociations.filter(item => resolveImpactType(item) !== 'neutral')
      }
      return dedupedAssociations
    }
    return dedupedAssociations.filter(item => resolveImpactType(item) === impactFilter)
  }, [dedupedAssociations, impactFilter, hideStablePatterns])

  const metricTabs = [
    { key: '', label: 'Todos' },
    { key: 'hrv_ms', label: 'HRV' },
    { key: 'rhr_bpm', label: 'FC Repouso' },
    { key: 'sleep_minutes', label: 'Sono' },
    { key: 'sleep_deep_min', label: 'Sono Profundo' },
    { key: 'sleep_rem_min', label: 'Sono REM' },
    { key: 'body_battery_start', label: 'Bateria Corporal' },
    { key: 'weight_kg', label: 'Peso' },
  ]

  const allTabCount = hideStablePatterns
    ? impactCounts.negative + impactCounts.positive
    : impactCounts.all

  const impactPills: Array<{ key: ImpactFilter; label: string; count: number }> = [
    { key: 'all', label: 'Todos', count: allTabCount },
    { key: 'negative', label: 'Exigem Atenção', count: impactCounts.negative },
    { key: 'positive', label: 'Favoráveis', count: impactCounts.positive },
    { key: 'neutral', label: 'Boa Adaptação', count: impactCounts.neutral },
  ]

  const getConfidenceBadge = (confidence: string) => {
    if (confidence === 'high') {
      return (
        <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20">
          Alta confiança
        </span>
      )
    }
    if (confidence === 'moderate') {
      return (
        <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/20">
          Moderada
        </span>
      )
    }
    return (
      <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400 border border-slate-200 dark:border-slate-700">
        Em aprendizado
      </span>
    )
  }

  const renderImpactBadge = (item: PersonalAssociation) => {
    const impactType = resolveImpactType(item)
    const deltaPct = item.mean_delta_pct ?? 0
    const DirectionIcon = deltaPct < 0 ? TrendingDown : deltaPct > 0 ? TrendingUp : Minus

    if (impactType === 'negative') {
      return (
        <span className="inline-flex items-center gap-1 text-xs font-bold px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/25">
          <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
          {item.impact_label || 'Exige Atenção'}
        </span>
      )
    }
    if (impactType === 'positive') {
      return (
        <span className="inline-flex items-center gap-1 text-xs font-bold px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25">
          <DirectionIcon className="h-3.5 w-3.5" aria-hidden="true" />
          {item.impact_label || 'Impacto Favorável'}
        </span>
      )
    }
    return (
      <span className="inline-flex items-center gap-1 text-xs font-bold px-2.5 py-0.5 rounded-full bg-sky-500/10 text-sky-700 dark:text-sky-300 border border-sky-500/25">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        {item.impact_label || 'Boa Adaptação'}
      </span>
    )
  }

  const visibleItems =
    expanded || impactFilter !== 'all'
      ? filteredAssociations
      : filteredAssociations.slice(0, 3)

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-surface-md p-5 shadow-sm space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-surface-sm bg-indigo-50 dark:bg-indigo-950/40 text-indigo-600 dark:text-indigo-400">
            <BrainCircuit className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h3 className="text-sm font-black text-slate-900 dark:text-white flex flex-wrap items-center gap-2">
              Padrões da sua rotina
              <span className="text-xs bg-indigo-100 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 font-bold px-2 py-0.5 rounded-full">
                Análise estatística
              </span>
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Como seus hábitos, treinos e horários afetam suas métricas comparado aos seus dias habituais.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={handleRecompute}
            loading={recomputing}
            loadingText="Recalcular"
            leftIcon={RefreshCw}
            title="Atualizar análise"
          >
            <span className="hidden sm:inline">Recalcular</span>
          </Button>
          <IconButton
            icon={expanded ? ChevronUp : ChevronDown}
            variant="ghost"
            size="sm"
            onClick={() => setExpanded(!expanded)}
            aria-label={expanded ? 'Recolher associações' : 'Expandir associações'}
            title={expanded ? 'Recolher' : 'Expandir'}
          />
        </div>
      </div>

      {/* Metric Filter Tabs */}
      <div className="flex flex-col gap-2">
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
          {metricTabs.map(tab => (
            <Button
              key={tab.key}
              variant={selectedMetric === tab.key ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => setSelectedMetric(tab.key)}
              className={`min-h-[32px] py-1 px-3 rounded-surface-sm whitespace-nowrap ${
                selectedMetric === tab.key
                  ? 'bg-indigo-600 hover:bg-indigo-500 border-indigo-600 text-white'
                  : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              {tab.label}
            </Button>
          ))}
        </div>

        {!loading && dedupedAssociations.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2 pb-1">
            <div className="flex items-center gap-1.5 overflow-x-auto">
              {impactPills.map(pill => (
                <Button
                  key={pill.key}
                  variant={impactFilter === pill.key ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => {
                    setImpactFilter(pill.key)
                    if (pill.key !== 'all') {
                      setExpanded(true)
                    }
                  }}
                  className={`min-h-[28px] py-1 px-2.5 rounded-full text-xs whitespace-nowrap ${
                    impactFilter === pill.key
                      ? 'bg-indigo-600 hover:bg-indigo-500 border-indigo-600 text-white font-bold'
                      : 'text-slate-600 dark:text-slate-300'
                  }`}
                >
                  {pill.label} ({pill.count})
                </Button>
              ))}
            </div>

            {impactCounts.neutral > 0 && impactFilter === 'all' && (
              <Button
                variant="ghost"
                size="sm"
                onClick={toggleHideStablePatterns}
                leftIcon={hideStablePatterns ? Eye : EyeOff}
                className="min-h-[28px] py-1 px-2.5 rounded-full text-xs text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 whitespace-nowrap"
              >
                {hideStablePatterns
                  ? `Mostrar também padrões estáveis (${impactCounts.neutral})`
                  : `Ocultar padrões estáveis (${impactCounts.neutral})`}
              </Button>
            )}
          </div>
        )}
      </div>

      {/* Body */}
      {loading ? (
        <div className="py-8 text-center text-slate-400 text-xs flex flex-col items-center justify-center gap-2">
          <RefreshCw className="h-5 w-5 animate-spin text-indigo-500" aria-hidden="true" />
          <span>Analisando seus padrões históricos...</span>
        </div>
      ) : filteredAssociations.length === 0 ? (
        <EmptyState
          icon={Sparkles}
          title={
            dedupedAssociations.length === 0
              ? 'Nenhuma associação com histórico suficiente encontrada'
              : impactFilter === 'all' && hideStablePatterns
                ? 'Apenas padrões estáveis (Boa Adaptação) encontrados'
                : 'Nenhum padrão nesta categoria de impacto'
          }
          description={
            dedupedAssociations.length === 0
              ? 'Conforme você registrar eventos manuais e sincronizar treinos e sono, o sistema poderá identificar padrões entre seus hábitos e indicadores.'
              : impactFilter === 'all' && hideStablePatterns
                ? 'Clique em "Mostrar também padrões estáveis" acima para visualizar os hábitos que não alteram negativamente esta métrica.'
                : 'Selecione outra categoria de impacto ou clique em "Todos" para visualizar todos os padrões identificados.'
          }
        />
      ) : (
        <div className="space-y-3">
          {visibleItems.map(item => {
            const impactType = resolveImpactType(item)
            const metricDisplay = getMetricDisplayName(item)
            const metricUnit = getMetricUnit(item)
            const hasComparison =
              item.exposed_mean != null && item.unexposed_mean != null
            const fbStatus = feedbackState[item.id]

            const deltaTextColor =
              impactType === 'negative'
                ? 'text-amber-700 dark:text-amber-300'
                : impactType === 'positive'
                  ? 'text-emerald-700 dark:text-emerald-300'
                  : 'text-sky-700 dark:text-sky-300'

            return (
              <div
                key={item.id}
                className="p-4 rounded-surface-md border border-slate-200/90 dark:border-slate-800/80 bg-slate-50/60 dark:bg-slate-800/40 space-y-3 hover:border-indigo-300 dark:hover:border-indigo-800 transition"
              >
                {/* Top row: Factor -> Metric + Badges */}
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-sm font-bold text-slate-900 dark:text-white">
                      {item.factor_name}
                    </span>
                    <ArrowRight
                      className="h-3.5 w-3.5 text-slate-400 shrink-0"
                      aria-hidden="true"
                    />
                    <span className="text-xs font-bold text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-950/50 border border-indigo-200/70 dark:border-indigo-800/60 px-2 py-0.5 rounded-surface-xs">
                      {metricDisplay}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {renderImpactBadge(item)}
                    {getConfidenceBadge(item.confidence)}
                  </div>
                </div>

                {/* Clear practical summary */}
                <div className="space-y-1">
                  <p className="text-xs sm:text-sm font-semibold text-slate-800 dark:text-slate-100 leading-relaxed">
                    {item.practical_takeaway || item.headline}
                  </p>
                  {item.practical_takeaway && item.headline && (
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {item.headline}
                    </p>
                  )}
                </div>

                {/* Concrete comparison block: With vs Habitual vs Difference */}
                {hasComparison && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 p-3 rounded-surface-sm bg-white dark:bg-slate-900/70 border border-slate-200/70 dark:border-slate-700/60">
                    <div className="space-y-0.5">
                      <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">
                        Com esse padrão
                      </span>
                      <div className="text-sm font-black text-slate-900 dark:text-white">
                        {formatMetricValue(
                          item.target_metric,
                          item.exposed_mean!,
                          metricUnit,
                        )}
                      </div>
                      <span className="text-xs text-slate-500 dark:text-slate-400 block">
                        em {item.sample_size} dias
                      </span>
                    </div>

                    <div className="space-y-0.5 sm:border-l sm:border-slate-200/70 dark:sm:border-slate-700/60 sm:pl-3">
                      <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">
                        Habitual (sem)
                      </span>
                      <div className="text-sm font-black text-slate-700 dark:text-slate-200">
                        {formatMetricValue(
                          item.target_metric,
                          item.unexposed_mean!,
                          metricUnit,
                        )}
                      </div>
                      {item.unexposed_sample_size != null && (
                        <span className="text-xs text-slate-500 dark:text-slate-400 block">
                          em {item.unexposed_sample_size} dias
                        </span>
                      )}
                    </div>

                    <div className="space-y-0.5 sm:border-l sm:border-slate-200/70 dark:sm:border-slate-700/60 sm:pl-3">
                      <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">
                        Diferença média
                      </span>
                      <div className={`text-sm font-black ${deltaTextColor}`}>
                        {formatDeltaValue(
                          item.target_metric,
                          item.mean_delta_abs,
                          item.mean_delta_pct,
                          metricUnit,
                        )}
                      </div>
                      <span className="text-xs text-slate-500 dark:text-slate-400 block">
                        janela de {item.window_hours}h
                      </span>
                    </div>
                  </div>
                )}

                {/* Footer metadata + 1-click feedback */}
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/60 dark:border-slate-700/50 text-xs text-slate-500 dark:text-slate-400">
                  <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                    <span className="font-semibold text-slate-700 dark:text-slate-300">
                      Baseado em n = {item.sample_size} observações
                    </span>
                    <span aria-hidden="true">•</span>
                    <span>Janela: {item.window_hours}h</span>
                    {item.user_feedback_balance !== 0 && (
                      <>
                        <span aria-hidden="true">•</span>
                        <span
                          className={`font-semibold inline-flex items-center gap-1 ${
                            item.user_feedback_balance > 0
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-amber-600 dark:text-amber-400'
                          }`}
                        >
                          {item.user_feedback_balance > 0 ? (
                            <>
                              <ThumbsUp className="h-3 w-3" aria-hidden="true" /> Calibrado (+
                              {item.user_feedback_balance})
                            </>
                          ) : (
                            <>
                              <ThumbsDown className="h-3 w-3" aria-hidden="true" /> Atenuado (
                              {item.user_feedback_balance})
                            </>
                          )}
                        </span>
                      </>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    {fbStatus === 'helpful' || fbStatus === 'not_helpful' ? (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Obrigado pelo feedback
                      </span>
                    ) : (
                      <>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={fbStatus === 'submitting'}
                          onClick={() => handleFeedback(item, true)}
                          leftIcon={ThumbsUp}
                          aria-label={`Confirmar padrão ${item.factor_name}`}
                          className="min-h-[28px] py-1 px-2 rounded-surface-xs text-xs text-slate-600 dark:text-slate-300 hover:text-emerald-700 dark:hover:text-emerald-300"
                        >
                          Faz sentido
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={fbStatus === 'submitting'}
                          onClick={() => handleFeedback(item, false)}
                          leftIcon={ThumbsDown}
                          aria-label={`Contestar padrão ${item.factor_name}`}
                          className="min-h-[28px] py-1 px-2 rounded-surface-xs text-xs text-slate-500 dark:text-slate-400 hover:text-amber-700 dark:hover:text-amber-300"
                        >
                          Não faz sentido
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            )
          })}

          {impactFilter === 'all' && filteredAssociations.length > 3 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setExpanded(!expanded)}
              className="w-full text-center text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:underline pt-1 min-h-0 h-auto"
            >
              {expanded
                ? 'Ver menos'
                : `Ver todos os ${filteredAssociations.length} padrões aprendidos`}
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
