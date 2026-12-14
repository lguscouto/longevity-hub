import React, { useEffect, useState, useMemo } from 'react'
import {
  Activity,
  Search,
  Flame,
  Clock,
  Heart,
  TrendingUp,
  MapPin,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react'

import { requestJson } from '../lib/api'
import { WorkoutSession } from '../types'
import { EmptyState, LoadingPanel, InlineError, Input, ResponsiveDataTable, DataColumn, Button } from './ui'

interface WorkoutsTableProps {
  initialLimit?: number
}

const CATEGORIES = ['Todas', 'Corrida', 'Ciclismo', 'Treino Força', 'Caminhada', 'Outros'] as const
type CategoryFilter = typeof CATEGORIES[number]

const formatDate = (isoDate: string) => {
  try {
    const parts = isoDate.split('-')
    if (parts.length === 3) {
      return `${parts[2]}/${parts[1]}/${parts[0]}`
    }
    return isoDate
  } catch {
    return isoDate
  }
}

const getCategoryBadgeClass = (category: string) => {
  switch (category) {
    case 'Corrida':
      return 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20'
    case 'Ciclismo':
      return 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
    case 'Treino Força':
      return 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
    case 'Caminhada':
      return 'bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border-cyan-500/20'
    default:
      return 'bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20'
  }
}

const NoValue = () => <span className="text-slate-400">—</span>

const formatVolumeCompact = (kg: number) =>
  kg >= 1000 ? `${(kg / 1000).toFixed(1)} t` : `${Math.round(kg)} kg`

/** Colunas canônicas (UX_UI_41): mesma fonte para tabela desktop e Row Card mobile. */
const WORKOUT_COLUMNS: DataColumn<WorkoutSession>[] = [
  {
    key: 'date',
    header: 'Data / Hora',
    priority: 'primary',
    render: (w) => (
      <div className="flex items-center justify-between gap-2 md:block">
        <span className="font-semibold text-slate-900 dark:text-white block">{formatDate(w.workout_date)}</span>
        <span className="text-xs font-normal text-slate-400 flex items-center gap-1">
          <Clock className="h-3 w-3 inline" aria-hidden="true" /> {w.workout_time}
        </span>
      </div>
    ),
  },
  {
    key: 'modality',
    header: 'Modalidade',
    priority: 'primary',
    render: (w) => (
      <div className="flex items-center gap-2 flex-wrap">
        <span
          className={`inline-flex items-center px-2 py-0.5 rounded-radius-full text-xs font-bold border ${getCategoryBadgeClass(
            w.category
          )}`}
        >
          {w.category}
        </span>
        <span className="text-xs font-medium text-slate-700 dark:text-slate-200">{w.activity_type}</span>
        {w.city && (
          <span className="text-xs font-normal text-slate-400 flex items-center gap-0.5">
            <MapPin className="h-2.5 w-2.5 inline" aria-hidden="true" /> {w.city}
          </span>
        )}
      </div>
    ),
  },
  {
    key: 'duration',
    header: 'Duração',
    cellClassName: 'font-semibold text-slate-800 dark:text-slate-200',
    render: (w) => `${w.duration_min} min`,
  },
  {
    key: 'volume_sets',
    header: 'Volume / Séries',
    priority: 'secondary',
    render: (w) => {
      const hasVol = w.volume_kg != null && w.volume_kg > 0
      const hasSets = w.sets_count != null && w.sets_count > 0
      if (!hasVol && !hasSets) return <NoValue />
      return (
        <div className="flex flex-col text-xs">
          {hasVol && (
            <span className="font-bold text-purple-700 dark:text-purple-300">
              {formatVolumeCompact(w.volume_kg!)}
            </span>
          )}
          {hasSets && (
            <span className="text-slate-500 dark:text-slate-400">
              {w.sets_count} {w.sets_count === 1 ? 'série' : 'séries'}
              {w.reps_count != null && w.reps_count > 0 ? ` · ${w.reps_count} reps` : ''}
            </span>
          )}
        </div>
      )
    },
  },
  {
    key: 'distance',
    header: 'Distância',
    cellClassName: 'text-slate-700 dark:text-slate-300',
    render: (w) => (w.distance_km > 0 ? <span className="font-semibold">{w.distance_km} km</span> : <NoValue />),
  },
  {
    key: 'calories',
    header: 'Calorias',
    cellClassName: 'text-slate-700 dark:text-slate-300',
    render: (w) =>
      w.calories > 0 ? (
        <span className="inline-flex items-center gap-1 font-semibold">
          <Flame className="h-3.5 w-3.5 text-amber-500 inline" aria-hidden="true" />
          {w.calories} kcal
        </span>
      ) : (
        <NoValue />
      ),
  },
  {
    key: 'hr',
    header: 'FC Média / Máx',
    cellClassName: 'text-slate-700 dark:text-slate-300',
    render: (w) =>
      w.avg_hr != null || w.max_hr != null ? (
        <span className="inline-flex items-center gap-1">
          <Heart className="h-3.5 w-3.5 text-rose-500 inline" aria-hidden="true" />
          <span className="font-semibold">{w.avg_hr ?? '—'}</span>
          <span className="text-slate-400">/</span>
          <span className="text-slate-500 dark:text-slate-400">{w.max_hr ?? '—'}</span>
          <span className="text-xs text-slate-400">bpm</span>
        </span>
      ) : (
        <NoValue />
      ),
  },
  {
    key: 'te',
    header: 'Efeito do treino (TE)',
    render: (w) => {
      const aerobicTe =
        w.zepp_summary?.aerobic_training_effect ??
        (w.training_effect != null && w.training_effect > 0 ? w.training_effect / 10 : null)
      const anaerobicTe = w.zepp_summary?.anaerobic_training_effect
      if (aerobicTe == null && (anaerobicTe == null || anaerobicTe <= 0)) return <NoValue />
      return (
        <div className="flex flex-col gap-0.5 items-start">
          {aerobicTe != null && (
            <span className="inline-flex items-center gap-1 font-bold text-amber-600 dark:text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-radius-sm text-xs border border-amber-500/20">
              <TrendingUp className="h-3 w-3 inline" aria-hidden="true" />
              TE {aerobicTe.toFixed(1)}
            </span>
          )}
          {anaerobicTe != null && anaerobicTe > 0 && (
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Anaer. {anaerobicTe.toFixed(1)}
            </span>
          )}
        </div>
      )
    },
  },
  {
    key: 'steps',
    header: 'Passos',
    priority: 'detail',
    cellClassName: 'text-slate-700 dark:text-slate-300',
    render: (w) => (w.steps != null && w.steps > 0 ? w.steps.toLocaleString('pt-BR') : <NoValue />),
  },
  {
    key: 'source',
    header: 'Fonte',
    priority: 'detail',
    render: (w) => (
      <span className="px-2 py-0.5 rounded-radius-full text-xs font-semibold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
        {w.source || 'Origem não informada'}
      </span>
    ),
  },
]

export const WorkoutsTable: React.FC<WorkoutsTableProps> = ({ initialLimit = 50 }) => {
  const [workouts, setWorkouts] = useState<WorkoutSession[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedCategory, setSelectedCategory] = useState<CategoryFilter>('Todas')
  const [searchQuery, setSearchQuery] = useState('')
  const [limit, setLimit] = useState(initialLimit)

  const fetchWorkouts = async () => {
    setLoading(true)
    setError(null)
    try {
      const categoryParam = selectedCategory !== 'Todas' ? `&category=${encodeURIComponent(selectedCategory)}` : ''
      const data = await requestJson<WorkoutSession[]>(`/api/workouts?limit=${limit}${categoryParam}`)
      setWorkouts(Array.isArray(data) ? data : [])
    } catch (err: any) {
      setError(err?.message || 'Não foi possível carregar os treinos.')
      setWorkouts([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setLimit(initialLimit)
  }, [selectedCategory, initialLimit])

  useEffect(() => {
    void fetchWorkouts()
  }, [selectedCategory, limit])

  const filteredWorkouts = useMemo(() => {
    return workouts.filter((w) => {
      const matchesSearch =
        !searchQuery ||
        w.activity_type.toLowerCase().includes(searchQuery.toLowerCase()) ||
        w.category.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (w.city && w.city.toLowerCase().includes(searchQuery.toLowerCase()))
      return matchesSearch
    })
  }, [workouts, searchQuery])

  return (
    <div className="surface-card p-6 rounded-radius-xl border border-slate-200 dark:border-slate-800 space-y-5 shadow-sm">
      {/* Header with Title and Refresh */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-radius-md bg-indigo-500/10 border border-indigo-500/20 text-indigo-600 dark:text-indigo-400">
            <Activity className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Histórico Detalhado de Treinos
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Origem indicada por sessão, quando disponível
            </p>
          </div>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={fetchWorkouts}
          disabled={loading}
          loading={loading}
          loadingText="Atualizando..."
          leftIcon={RefreshCw}
          aria-label="Atualizar treinos"
        >
          Atualizar
        </Button>
      </div>

      {/* Controls: Search and Category Pills */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        {/* Category Pills — overflow-x-auto legítimo (UX_UI_41): faixa de filtros, não dado clínico */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 md:pb-0 scrollbar-none">
          <SlidersHorizontal className="h-3.5 w-3.5 text-slate-400 mr-1 hidden sm:inline" aria-hidden="true" />
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              onClick={() => setSelectedCategory(cat)}
              className={`relative px-3 py-1 min-h-[36px] sm:min-h-[32px] after:content-[''] after:absolute after:top-1/2 after:left-1/2 after:-translate-x-1/2 after:-translate-y-1/2 after:min-h-[44px] after:w-full md:after:hidden rounded-radius-full text-xs font-bold transition-all shrink-0 focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none ${
                selectedCategory === cat
                  ? 'bg-emerald-500 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-800/80 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        {/* Search Bar */}
        <div className="w-full md:w-64">
          <Input
            type="text"
            placeholder="Buscar esporte ou cidade..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            leftIcon={<Search className="h-3.5 w-3.5 text-slate-400" />}
          />
        </div>
      </div>

      {/* Table Content */}
      {loading ? (
        <LoadingPanel message="Carregando histórico de sessões..." skeletonRows={4} />
      ) : error ? (
        <InlineError message={error} onRetry={fetchWorkouts} />
      ) : filteredWorkouts.length === 0 ? (
        <EmptyState
          title="Nenhuma sessão de treino encontrada."
          description={
            searchQuery || selectedCategory !== 'Todas'
              ? 'Tente ajustar os filtros ou o termo de busca para localizar suas sessões.'
              : 'Sincronize o Zepp para importar o histórico completo.'
          }
          icon={Activity}
          secondaryAction={
            searchQuery || selectedCategory !== 'Todas'
              ? {
                  label: 'Limpar filtros',
                  onClick: () => {
                    setSearchQuery('')
                    setSelectedCategory('Todas')
                  },
                }
              : undefined
          }
        />
      ) : (
        <ResponsiveDataTable
          caption={`Histórico de treinos (${filteredWorkouts.length} sessões)`}
          columns={WORKOUT_COLUMNS}
          rows={filteredWorkouts}
          getRowKey={(w) => w.id}
          getRowLabel={(w) => `${w.activity_type} em ${formatDate(w.workout_date)} às ${w.workout_time}`}
          stickyFirstColumn
          footer={
            workouts.length >= limit && limit < 500 ? (
              <div className="mt-3 py-3 border-t border-slate-200 dark:border-slate-800 text-center">
                <button
                  type="button"
                  onClick={() => setLimit((prev) => Math.min(prev + 50, 500))}
                  className="inline-flex items-center gap-1.5 px-4 py-2 min-h-[44px] rounded-xl border border-slate-200 dark:border-slate-800 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition shadow-sm"
                >
                  <span>Carregar mais treinos (+50)</span>
                </button>
              </div>
            ) : null
          }
        />
      )}
    </div>
  )
}
