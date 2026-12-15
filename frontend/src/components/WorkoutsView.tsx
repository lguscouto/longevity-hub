import React, { useEffect, useRef, useState } from 'react'
import {
  Dumbbell,
  RefreshCw,
  Search,
  CheckCircle2,
  AlertCircle,
  BookOpen,
} from 'lucide-react'

import { requestJson } from '../lib/api'
import { formatIsoDatePtBr } from '../lib/formatters'
import { WorkoutSession, WorkoutsSummary, ExerciseMedia } from '../types'
import { ExerciseDetailModal } from './ExerciseDetailModal'
import { ExerciseCatalogView } from './ExerciseCatalogView'
import { EmptyState, LoadingIndicator, ErrorState, Input, Button } from './ui'
import './BioIntelligenceTheme.css'
import { WorkoutSummaryCards } from './workouts/WorkoutSummaryCards'
import { WorkoutSessionCard } from './workouts/WorkoutSessionCard'

interface WorkoutsViewProps {
  onSyncZepp?: () => void
  isSyncingZepp?: boolean
}

type PeriodFilter = 7 | 30 | 90 | 2026 | 0 // 0 = Todos, 2026 = Desde Jan/2026
type SourceFilter = 'all' | 'Hevy' | 'Zepp'

export const WorkoutsView: React.FC<WorkoutsViewProps> = ({
  onSyncZepp,
  isSyncingZepp = false,
}) => {
  const [activeMainTab, setActiveMainTab] = useState<'workouts' | 'catalog'>('workouts')

  const [workouts, setWorkouts] = useState<WorkoutSession[]>([])
  const [summary, setSummary] = useState<WorkoutsSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Filtros
  const [sourceFilter, setSourceFilter] = useState<SourceFilter>('all')
  const [selectedPeriod, setSelectedPeriod] = useState<PeriodFilter>(2026)
  const [searchQuery, setSearchQuery] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [selectedCategory, setSelectedCategory] = useState<string>('Todas')
  const [limit, setLimit] = useState(500)
  const prevSyncingRef = useRef(isSyncingZepp)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchQuery.trim())
    }, 250)
    return () => window.clearTimeout(timer)
  }, [searchQuery])

  // Estado de sincronização Hevy
  const [isSyncingHevy, setIsSyncingHevy] = useState(false)
  const [syncFeedback, setSyncFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null)

  // Sessões expandidas
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({})
  const [detailedWorkouts, setDetailedWorkouts] = useState<Record<string, WorkoutSession>>({})
  const [loadingDetails, setLoadingDetails] = useState<Record<string, boolean>>({})

  // Estado do Modal de Demonstração / GIF do Exercício
  const [modalExercise, setModalExercise] = useState<{
    title: string
    media: ExerciseMedia | null
    workoutId?: string
    exerciseIndex?: number
  } | null>(null)
  const [isExerciseModalOpen, setIsExerciseModalOpen] = useState(false)

  // Carrega lista de treinos e resumo
  const loadData = async () => {
    setLoading(true)
    setError(null)
    try {
      const periodParam =
        selectedPeriod === 2026
          ? 'start_date=2026-01-01'
          : selectedPeriod > 0
          ? `days=${selectedPeriod}`
          : ''
      const sourceParam = sourceFilter !== 'all' ? `source=${sourceFilter}` : ''
      const categoryParam = selectedCategory !== 'Todas' ? `category=${encodeURIComponent(selectedCategory)}` : ''
      const searchParam = debouncedSearch ? `search=${encodeURIComponent(debouncedSearch)}` : ''

      const queryParts = [periodParam, sourceParam, categoryParam, searchParam, `limit=${limit}`].filter(Boolean)
      const queryString = queryParts.length > 0 ? `?${queryParts.join('&')}` : ''

      const summaryParts = [periodParam, sourceParam].filter(Boolean)
      const summaryQuery = summaryParts.length > 0 ? `?${summaryParts.join('&')}` : ''

      const [workoutsData, summaryData] = await Promise.all([
        requestJson<WorkoutSession[]>(`/api/workouts${queryString}`),
        requestJson<WorkoutsSummary>(`/api/workouts/summary${summaryQuery}`),
      ])

      setWorkouts(Array.isArray(workoutsData) ? workoutsData : [])
      setSummary(summaryData)
    } catch (err: any) {
      setError(err?.message || 'Não foi possível carregar os dados de treinos.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData()
  }, [sourceFilter, selectedPeriod, selectedCategory, debouncedSearch, limit])

  useEffect(() => {
    if (prevSyncingRef.current && !isSyncingZepp) {
      void loadData()
    }
    prevSyncingRef.current = isSyncingZepp
  }, [isSyncingZepp])

  // Sincronizar Hevy
  const handleSyncHevy = async () => {
    setIsSyncingHevy(true)
    setSyncFeedback(null)
    try {
      const res = await requestJson<{ status: string; records_inserted: number; summary: string }>(
        '/api/workouts/hevy/sync',
        { method: 'POST', body: JSON.stringify({ max_pages: 50 }) }
      )
      setSyncFeedback({
        type: res.status === 'ERRO' ? 'error' : 'success',
        message: res.summary || `${res.records_inserted} treinos sincronizados do Hevy com sucesso!`,
      })
      await loadData()
    } catch (err: any) {
      setSyncFeedback({
        type: 'error',
        message: err?.message || 'Falha ao sincronizar com o Hevy.',
      })
    } finally {
      setIsSyncingHevy(false)
    }
  }

  // Expandir / recolher card com lazy load de detalhes
  const toggleExpand = async (workoutId: string) => {
    const isCurrentlyExpanded = !!expandedIds[workoutId]
    setExpandedIds((prev) => ({ ...prev, [workoutId]: !isCurrentlyExpanded }))

    if (!isCurrentlyExpanded && !detailedWorkouts[workoutId]) {
      setLoadingDetails((prev) => ({ ...prev, [workoutId]: true }))
      try {
        const details = await requestJson<WorkoutSession>(`/api/workouts/${workoutId}`)
        setDetailedWorkouts((prev) => ({ ...prev, [workoutId]: details }))
      } catch (err) {
        console.error('Erro ao carregar detalhes do treino:', err)
      } finally {
        setLoadingDetails((prev) => ({ ...prev, [workoutId]: false }))
      }
    }
  }

  const handleOpenExerciseMedia = (
    title: string,
    media: ExerciseMedia | null,
    workoutId?: string,
    exerciseIndex?: number
  ) => {
    setModalExercise({ title, media, workoutId, exerciseIndex })
    setIsExerciseModalOpen(true)
  }

  const handleReLinkSuccess = (updatedMedia: ExerciseMedia) => {
    if (!modalExercise?.workoutId || modalExercise.exerciseIndex === undefined) return
    const wId = modalExercise.workoutId
    const exIdx = modalExercise.exerciseIndex

    setDetailedWorkouts((prev) => {
      const current = prev[wId]
      if (!current || !current.exercises) return prev
      const newExercises = [...current.exercises]
      if (newExercises[exIdx]) {
        newExercises[exIdx] = {
          ...newExercises[exIdx],
          media: updatedMedia,
        }
      }
      return {
        ...prev,
        [wId]: {
          ...current,
          exercises: newExercises,
        },
      }
    })
  }

  return (
    <div className="bio-intelligence-theme bio-intelligence-workouts space-y-6">
      {/* Cabeçalho e Ações */}
      <header data-bio-theme-surface className="bio-workout-header">
        <h2><Dumbbell aria-hidden="true" />Treinos e desempenho</h2>

        <div className="bio-workout-controls">
          <div role="group" aria-label="Período dos treinos" className="bio-workout-segment bio-workout-period">
            {([
              { id: 7 as PeriodFilter, label: '7 dias' },
              { id: 30 as PeriodFilter, label: '30 dias' },
              { id: 90 as PeriodFilter, label: '90 dias' },
              { id: 2026 as PeriodFilter, label: 'Ano 2026' },
              { id: 0 as PeriodFilter, label: 'Tudo' },
            ]).map((p) => (
              <button
                key={p.id}
                type="button"
                aria-pressed={selectedPeriod === p.id}
                onClick={() => setSelectedPeriod(p.id)}
              >
                {p.label}
              </button>
            ))}
          </div>

          {/* Sync Hevy */}
          <Button
            variant="secondary"
            size="sm"
            onClick={handleSyncHevy}
            loading={isSyncingHevy}
            loadingText="Sincronizando Hevy..."
            leftIcon={RefreshCw}
            className="font-semibold"
          >
            Sincronizar Hevy
          </Button>

          {/* Sync Zepp */}
          {onSyncZepp && (
            <Button
              variant="secondary"
              size="sm"
              onClick={onSyncZepp}
              loading={isSyncingZepp}
              loadingText="Sincronizando Zepp..."
              leftIcon={RefreshCw}
              className="font-semibold"
            >
              Sincronizar Zepp
            </Button>
          )}
        </div>
      </header>

      {/* Navegação entre Abas Principais: Treinos vs Biblioteca */}
      <div role="group" aria-label="Área de treinos" className="bio-workout-segment bio-workout-views">
        <button
          type="button"
          aria-pressed={activeMainTab === 'workouts'}
          onClick={() => setActiveMainTab('workouts')}
        >
          <Dumbbell className="h-4 w-4" aria-hidden="true" />
          Histórico de Treinos
        </button>

        <button
          type="button"
          aria-pressed={activeMainTab === 'catalog'}
          onClick={() => setActiveMainTab('catalog')}
        >
          <BookOpen className="h-4 w-4" aria-hidden="true" />
          Biblioteca de Exercícios
        </button>
      </div>

      {activeMainTab === 'catalog' ? (
        <ExerciseCatalogView />
      ) : (
        <>
          {syncFeedback && (
            <div
              className={`flex items-center justify-between p-4 rounded-2xl border text-sm shadow-xs ${
                syncFeedback.type === 'success'
                  ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800/60 text-emerald-800 dark:text-emerald-300'
                  : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800/60 text-rose-800 dark:text-rose-300'
              }`}
            >
              <div className="flex items-center gap-2.5">
                {syncFeedback.type === 'success' ? (
                  <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400 flex-shrink-0" />
                ) : (
                  <AlertCircle className="h-5 w-5 text-rose-600 dark:text-rose-400 flex-shrink-0" />
                )}
                <span className="font-medium">{syncFeedback.message}</span>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setSyncFeedback(null)}
                className="text-xs opacity-75 hover:opacity-100 font-bold min-h-0 h-auto py-1 px-2"
              >
                Dispensar
              </Button>
            </div>
          )}

          <section aria-label="Resumo por período e origem" className="bio-workout-overview">
            <div className="bio-workout-overview-heading">
              <h3>Resumo por período e origem</h3>
              <div role="group" aria-label="Origem dos treinos" className="bio-workout-segment">
              {(['all', 'Hevy', 'Zepp'] as SourceFilter[]).map((src) => (
                <button
                  key={src}
                  type="button"
                  onClick={() => setSourceFilter(src)}
                  aria-pressed={sourceFilter === src}
                  data-workout-source={src}
                >
                  {src === 'all' ? 'Todas as fontes' : src}
                </button>
              ))}
              </div>
            </div>
            {summary && <WorkoutSummaryCards summary={summary} />}
          </section>

          <div className="bio-workout-search">
            <h3>Sessões de treino</h3>
            <Input
              type="text"
              aria-label="Buscar exercício ou treino"
              placeholder="Buscar exercício ou treino"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              leftIcon={<Search className="h-4 w-4" aria-hidden="true" />}
            />
          </div>

          {/* Contagem e Status de Treinos */}
          {!loading && !error && (
            <div aria-live="polite" className="flex flex-wrap items-center justify-between gap-2 text-sm text-content-secondary px-1">
              <span>
                Exibindo <strong className="text-slate-900 dark:text-white font-bold">{workouts.length}</strong>{' '}
                {workouts.length === 1 ? 'treino' : 'treinos'}
                {sourceFilter !== 'all' ? ` da fonte ${sourceFilter}` : ''}
                {selectedPeriod === 2026
                  ? ' em 2026 (desde 01/01/2026)'
                  : selectedPeriod > 0
                  ? ` nos últimos ${selectedPeriod} dias`
                  : ''}
              </span>
              {workouts.length >= limit && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setLimit((prev) => prev + 500)}
                  className="text-purple-600 dark:text-purple-400 hover:underline font-semibold min-h-0 h-auto py-0 px-1"
                >
                  Carregar mais (+500)...
                </Button>
              )}
            </div>
          )}

          {!loading && !error && workouts.length > 0 && (
            <details className="bio-workout-help">
              <summary>Como ler os treinos</summary>
              <p>A busca filtra apenas a lista de sessões. O resumo considera período e origem.</p>
              <p>Frequência conta sessões no período. Volume soma peso × repetições em kg. A carga cardiovascular é uma estimativa separada da Zepp.</p>
              <p>Abra duas sessões com o mesmo exercício para comparar séries normais com peso e repetições registrados.</p>
            </details>
          )}
          {/* Lista de Sessões de Treino */}
          {loading ? (
            <div className="p-12 flex justify-center bg-white dark:bg-slate-900/20 rounded-2xl border border-slate-200 dark:border-slate-800/50 shadow-xs">
              <LoadingIndicator label="Carregando treinos..." size="md" />
            </div>
          ) : error ? (
            <ErrorState
              title="Falha ao carregar treinos"
              message={error}
              onRetry={loadData}
            />
          ) : workouts.length === 0 ? (
            <EmptyState
              icon={Dumbbell}
              title="Nenhum treino encontrado"
              description="Não encontramos sessões para os filtros selecionados. Sincronize com a API do Hevy ou importe seus treinos do Zepp."
              action={{
                label: 'Sincronizar Treinos Hevy Agora',
                onClick: handleSyncHevy,
              }}
            />
          ) : (
            <div className="space-y-3">
              <SessionComparison sessions={workouts.flatMap(({ id }) =>
                expandedIds[id] && detailedWorkouts[id] ? [detailedWorkouts[id]] : []
              )} />
              {workouts.map((workout) => (
                <WorkoutSessionCard
                  key={workout.id}
                  workout={workout}
                  isExpanded={!!expandedIds[workout.id]}
                  details={detailedWorkouts[workout.id] || workout}
                  isLoadingDetails={!!loadingDetails[workout.id]}
                  onToggleExpand={toggleExpand}
                  onOpenExerciseMedia={handleOpenExerciseMedia}
                />
              ))}

              {workouts.length >= limit && (
                <div className="text-center pt-2">
                  <Button
                    variant="secondary"
                    size="md"
                    onClick={() => setLimit((prev) => prev + 500)}
                    className="text-xs font-bold"
                  >
                    Carregar mais treinos (+500)...
                  </Button>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* Modal de Detalhes / Animação GIF do Exercício */}
      {modalExercise && (
        <ExerciseDetailModal
          isOpen={isExerciseModalOpen}
          onClose={() => setIsExerciseModalOpen(false)}
          exerciseTitle={modalExercise.title}
          media={modalExercise.media}
          onReLinkSuccess={handleReLinkSuccess}
        />
      )}
    </div>
  )
}

function SessionComparison({ sessions }: { sessions: WorkoutSession[] }) {
  if (sessions.length < 2) return null
  const groups = new Map<string, { name: string; sessions: Map<string, string[]> }>()
  for (const session of sessions) {
    if (!session.source) continue
    for (const exercise of session.exercises ?? []) {
      const template = exercise.exercise_template_id?.trim()
      if (!template) continue
      const sets = (exercise.sets ?? []).filter(set =>
        set.set_type === 'normal' && Number.isFinite(set.weight_kg) && set.weight_kg > 0 &&
        Number.isInteger(set.reps) && set.reps > 0
      )
      if (!sets.length) continue
      const key = JSON.stringify([session.source, template, exercise.media?.catalog_id, exercise.media?.equipment])
      const group = groups.get(key) ?? {
        name: [exercise.title, session.source, '#' + template, exercise.media?.equipment_pt || exercise.media?.equipment].filter(Boolean).join(' · '),
        sessions: new Map<string, string[]>(),
      }
      const rows = group.sessions.get(session.id) ?? []
      rows.push(...sets.map(set => set.weight_kg.toLocaleString('pt-BR') + ' kg × ' + set.reps))
      group.sessions.set(session.id, rows)
      groups.set(key, group)
    }
  }
  const matches = [...groups].filter(([, group]) => group.sessions.size > 1)
  return (
    <section className="bio-workout-comparison" aria-label="Comparação das sessões abertas">
      <h3>Séries normais · peso × repetições</h3>
      <p>{matches.length ? 'Mesma origem e identificador. Confirme equipamento e execução antes de interpretar a progressão.' : 'Sem séries compatíveis nas sessões abertas. A comparação exige origem e identificador comuns, peso e repetições.'}</p>
      {matches.map(([key, group]) => (
        <div key={key} className="space-y-1 border-t border-border-subtle pt-2">
          <h4 className="font-semibold text-content-primary">{group.name}</h4>
          <ul className="bio-workout-compare-grid">
            {sessions.map(session => group.sessions.has(session.id) && (
              <li key={session.id}>
                <time dateTime={session.workout_date}>{formatIsoDatePtBr(session.workout_date)}</time> {session.workout_time}
                <p>{group.sessions.get(session.id)?.join(' / ')}</p>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}
