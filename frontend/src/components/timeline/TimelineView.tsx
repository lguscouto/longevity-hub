import React, { useEffect, useState } from 'react'
import {
  Activity,
  Calendar,
  CalendarDays,
  Filter,
  Layers,
  PlusCircle,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react'
import {
  deleteHealthEvent,
  fetchMonthlySummaries,
  fetchTimelineFeed,
  fetchWeeklySummaries,
  syncUserTimezone,
  triggerTimelineReconcile,
} from './api'
import { AddHealthEventModal } from './AddHealthEventModal'
import { TimelineDayView } from './TimelineDayView'
import { TimelineMonthView } from './TimelineMonthView'
import { TimelineWeekView } from './TimelineWeekView'
import { InsightDrawer } from '../contextInsights/InsightDrawer'
import { PersonalAssociationsCard } from '../contextInsights/PersonalAssociationsCard'
import { ClinicalHistory } from './ClinicalHistory'
import { ConfirmDialog, InlineError, ErrorState, LoadingIndicator, Select, Button, Checkbox, EmptyState } from '../ui'
import { WeeklySummary } from '../dashboard/HubFollowup'
import { shiftCivilDate } from '../../lib/profileDate'
import { formatIsoDatePtBr, formatLocalDateKey } from '../../lib/formatters'
import type {
  TimelineDaySummary,
  TimelineMonthSummary,
  TimelineResponse,
  TimelineWeekSummary,
} from './types'

type ZoomLevel = 'day' | 'week' | 'month'

export type TimelineFilters = {
  zoomLevel: ZoomLevel
  selectedCategory: string
  onlySignificant: boolean
  daysRange: number
}

export const TimelineView: React.FC<{
  selectedDate?: string
  filters?: TimelineFilters
  onFilterChange?: (value: TimelineFilters) => void
  onOpenDay?: (day: string) => void
}> = ({ selectedDate = formatLocalDateKey(new Date()), filters, onFilterChange, onOpenDay }) => {
  const [reviewDay, setReviewDay] = useState<string | null>(null)
  const [localFilters, setLocalFilters] = useState<TimelineFilters>({
    zoomLevel: 'day', selectedCategory: '', onlySignificant: false, daysRange: 30,
  })
  const current = filters ?? localFilters
  const { zoomLevel, selectedCategory, onlySignificant, daysRange } = current
  const updateFilters = (patch: Partial<TimelineFilters>) => {
    const next = { ...current, ...patch }
    setLocalFilters(next)
    onFilterChange?.(next)
  }
  const [loading, setLoading] = useState<boolean>(true)
  const [reconciling, setReconciling] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  // Dados por nível de visualização
  const [dayFeed, setDayFeed] = useState<TimelineResponse | null>(null)
  const [weeksData, setWeeksData] = useState<TimelineWeekSummary[]>([])
  const [monthsData, setMonthsData] = useState<TimelineMonthSummary[]>([])


  // Drawer contextual
  const [drawerMetric, setDrawerMetric] = useState<string | null>(null)
  const [drawerDate, setDrawerDate] = useState<string | null>(null)

  // Modal de adição
  const [isAddModalOpen, setIsAddModalOpen] = useState<boolean>(false)

  // Sincroniza timezone do navegador silenciosamente na montagem
  useEffect(() => {
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone
      if (tz) {
        syncUserTimezone(tz).catch(() => {})
      }
    } catch {}
  }, [])

  const requestVersion = React.useRef(0)
  const loadData = async () => {
    const version = ++requestVersion.current
    setLoading(true)
    setError(null)
    try {
      if (zoomLevel === 'day') {
        const endDate = selectedDate
        const startDate = shiftCivilDate(endDate, 1 - daysRange)

        const res = await fetchTimelineFeed({
          startDate,
          endDate,
          category: selectedCategory || undefined,
          significance: onlySignificant ? 'significativa' : undefined,
          limit: 300,
        })
        if (version === requestVersion.current) setDayFeed(res)
      } else if (zoomLevel === 'week') {
        const weeks = await fetchWeeklySummaries(undefined, undefined, 8)
        if (version === requestVersion.current) setWeeksData(weeks)
      } else if (zoomLevel === 'month') {
        const months = await fetchMonthlySummaries(6)
        if (version === requestVersion.current) setMonthsData(months)
      }
    } catch (err: any) {
      if (version === requestVersion.current) setError(err?.message || 'Falha ao carregar a Linha do Tempo.')
    } finally {
      if (version === requestVersion.current) setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [zoomLevel, selectedCategory, onlySignificant, daysRange, selectedDate])

  const handleReconcile = async () => {
    setReconciling(true)
    try {
      await triggerTimelineReconcile()
      await loadData()
    } catch (err: any) {
      setError(err?.message || 'Erro ao reconciliar eventos.')
    } finally {
      setReconciling(false)
    }
  }

  const [eventToDelete, setEventToDelete] = useState<string | null>(null)
  const [deletingEvent, setDeletingEvent] = useState<boolean>(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const handleDeleteEvent = (eventId: string) => {
    setEventToDelete(eventId)
    setDeleteError(null)
  }

  const handleConfirmDelete = async () => {
    if (!eventToDelete) return
    setDeletingEvent(true)
    setDeleteError(null)
    try {
      await deleteHealthEvent(eventToDelete)
      setEventToDelete(null)
      await loadData()
    } catch (err: any) {
      setDeleteError(err?.message || 'Não foi possível excluir o evento.')
    } finally {
      setDeletingEvent(false)
    }
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      <div className="space-y-2 text-xs text-content-secondary">
        <p>Dia selecionado · {formatIsoDatePtBr(selectedDate)} {zoomLevel === 'day' ? `· Histórico de ${daysRange} dias até essa data` : '· Agrupamentos recentes independentes do dia'}</p>
        <p>Eventos registram acontecimentos. O check-in descreve sua percepção. Medições registram indicadores fisiológicos.</p>
        {onOpenDay && <Button variant="secondary" size="sm" onClick={() => onOpenDay(selectedDate)}>Abrir dia no painel</Button>}
      </div>
      <ClinicalHistory />
      {/* Barra de Ações e Cabeçalho */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-black tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
              Linha do Tempo
            </h2>
            <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              Contexto Longitudinal
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Correlação cronológica de treinos, exames, intervenções e estilo de vida.
          </p>
        </div>

        <div className="flex items-center flex-wrap gap-2.5">
          {/* Controle Segmentado de Zoom (Dia | Semana | Mês) */}
          <div className="flex items-center p-1 bg-slate-100 dark:bg-slate-800/80 rounded-2xl border border-slate-200/80 dark:border-slate-700/80">
            <button
              onClick={() => updateFilters({ zoomLevel: 'day' })}
              className={`max-md:min-h-11 max-md:min-w-11 px-3 py-1.5 rounded-xl text-xs font-bold transition ${
                zoomLevel === 'day'
                  ? 'bg-white dark:bg-slate-900 text-emerald-600 dark:text-emerald-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
              }`}
            >
              Dia
            </button>
            <button
              onClick={() => updateFilters({ zoomLevel: 'week' })}
              className={`max-md:min-h-11 max-md:min-w-11 px-3 py-1.5 rounded-xl text-xs font-bold transition ${
                zoomLevel === 'week'
                  ? 'bg-white dark:bg-slate-900 text-emerald-600 dark:text-emerald-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
              }`}
            >
              Semana
            </button>
            <button
              onClick={() => updateFilters({ zoomLevel: 'month' })}
              className={`max-md:min-h-11 max-md:min-w-11 px-3 py-1.5 rounded-xl text-xs font-bold transition ${
                zoomLevel === 'month'
                  ? 'bg-white dark:bg-slate-900 text-emerald-600 dark:text-emerald-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
              }`}
            >
              Mês
            </button>
          </div>

          {/* Botão de Reconciliação */}
          <button
            onClick={handleReconcile}
            disabled={reconciling}
            title="Reconcilia treinos, exames e suplementos para a Timeline"
            className="flex max-md:min-h-11 items-center gap-1.5 px-3 py-2 rounded-2xl text-xs font-semibold bg-white dark:bg-slate-800 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 shadow-sm transition disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${reconciling ? 'animate-spin text-emerald-500' : ''}`} />
            {reconciling ? 'Reconciliando...' : 'Reconciliar'}
          </button>

          {/* Botão Principal: Adicionar Evento */}
          <Button
            variant="primary"
            leftIcon={PlusCircle}
            onClick={() => setIsAddModalOpen(true)}
            size="sm"
          >
            Adicionar Evento
          </Button>
        </div>
      </div>

      {/* Barra de Filtros (visível no modo Dia) */}
      {zoomLevel === 'day' && (
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 rounded-2xl bg-white/40 dark:bg-slate-900/40 border border-slate-200/60 dark:border-slate-800/60 text-xs">
          <div className="flex items-center flex-wrap gap-2">
            <span className="text-slate-400 font-semibold flex items-center gap-1">
              <Filter className="h-3.5 w-3.5" /> Filtro:
            </span>
            {[
              { key: '', label: 'Todos' },
              { key: 'exercise', label: 'Treinos' },
              { key: 'clinical', label: 'Exames' },
              { key: 'intervention', label: 'Suplementos' },
              { key: 'lifestyle', label: 'Estilo de vida' },
              { key: 'symptom', label: 'Sintomas' },
            ].map(cat => (
              <button
                key={cat.key}
                onClick={() => updateFilters({ selectedCategory: cat.key })}
                className={`max-md:min-h-11 max-md:min-w-11 px-2.5 py-1 rounded-xl font-medium transition ${
                  selectedCategory === cat.key
                    ? 'bg-emerald-500 text-white shadow-sm font-bold'
                    : 'bg-slate-100 dark:bg-slate-800/80 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700'
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-1.5 cursor-pointer text-slate-600 dark:text-slate-400">
              <Checkbox
                checked={onlySignificant}
                onChange={e => updateFilters({ onlySignificant: e.target.checked })}
              />
              <span>Apenas significativas</span>
            </label>

            <div className="w-36">
              <Select
                value={daysRange}
                onChange={e => updateFilters({ daysRange: Number(e.target.value) })}
                aria-label="Filtrar período em dias"
                className="min-h-[36px] max-md:min-h-11 text-xs py-1.5"
              >
                <option value={7}>Últimos 7 dias</option>
                <option value={14}>Últimos 14 dias</option>
                <option value={30}>Últimos 30 dias</option>
                <option value={60}>Últimos 60 dias</option>
                <option value={90}>Últimos 90 dias</option>
              </Select>
            </div>
          </div>
        </div>
      )}

      {/* Padrões Pessoais Aprendidos (Fase 3) */}
      <PersonalAssociationsCard />

      {/* Conteúdo Principal */}
      {loading ? (
        <div className="p-12 flex justify-center">
          <LoadingIndicator label="Carregando Linha do Tempo..." size="md" />
        </div>
      ) : error ? (
        <ErrorState
          title="Não foi possível carregar a linha do tempo"
          message={error}
          onRetry={loadData}
        />
      ) : (
        <div>
          {zoomLevel === 'day' && (
            <div>
              {dayFeed && dayFeed.days.length > 0 ? (
                <div className="space-y-2 mt-2">
                  {dayFeed.days.map(d => (
                    <div key={d.date_ref}>
                      {onOpenDay && <>
                        <Button variant="ghost" size="sm" aria-expanded={reviewDay === d.date_ref}
                          onClick={() => setReviewDay(reviewDay === d.date_ref ? null : d.date_ref)}>
                          {reviewDay === d.date_ref ? 'Voltar aos eventos' : 'Revisar semana de ' + formatIsoDatePtBr(d.date_ref)}
                        </Button>
                        {reviewDay === d.date_ref && <WeeklySummary selectedDate={d.date_ref} onSelectDate={onOpenDay} />}
                      </>}
                      <TimelineDayView
                        day={d}
                        onDeleteManualEvent={handleDeleteEvent}
                        onExplainMetric={(m, dateRef) => {
                          setDrawerMetric(m)
                          setDrawerDate(dateRef)
                        }}
                      />
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState
                  absenceKind="no_data"
                  title="Nenhum evento registrado no período selecionado"
                  description='Use o botão "+ Adicionar Evento" para registrar contexto pessoal.'
                />
              )}
            </div>
          )}

          {zoomLevel === 'week' && (
            <TimelineWeekView
              weeks={weeksData}
              onSelectWeek={(start, end) => {
                updateFilters({ zoomLevel: 'day' })
              }}
            />
          )}

          {zoomLevel === 'month' && (
            <TimelineMonthView
              months={monthsData}
              onSelectMonth={() => {
                updateFilters({ zoomLevel: 'week' })
              }}
            />
          )}
        </div>
      )}

      {/* Modal para Adicionar Evento */}
      <AddHealthEventModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onSuccess={loadData}
      />

      {/* Drawer Contextual (Entender Mudança) */}
      <InsightDrawer
        isOpen={Boolean(drawerMetric && drawerDate)}
        onClose={() => {
          setDrawerMetric(null)
          setDrawerDate(null)
        }}
        metric={drawerMetric || ''}
        date={drawerDate || ''}
        onOpenAddEvent={d => {
          setDrawerMetric(null)
          setDrawerDate(null)
          setIsAddModalOpen(true)
        }}
      />

      {/* Confirmação de Exclusão de Evento */}
      <ConfirmDialog
        isOpen={Boolean(eventToDelete)}
        onClose={() => {
          setEventToDelete(null)
          setDeleteError(null)
        }}
        onConfirm={handleConfirmDelete}
        title="Remover evento?"
        description={
          deleteError ? (
            <div className="space-y-2">
              <p>Deseja remover este evento? Essa ação não pode ser desfeita.</p>
              <InlineError message={deleteError} />
            </div>
          ) : (
            'Deseja remover este evento? Essa ação não pode ser desfeita.'
          )
        }
        confirmLabel="Remover evento"
        cancelLabel="Cancelar"
        isDestructive={true}
        loading={deletingEvent}
      />
    </div>
  )
}
