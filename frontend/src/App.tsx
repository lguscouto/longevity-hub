import React, { useCallback, useEffect, useRef, useState, Suspense, lazy } from 'react'
import { createPortal } from 'react-dom'
import { Activity, ChevronDown, Dna, Flame, Footprints, Heart, Moon, PlusCircle, RefreshCw, Shield, Wind, Zap } from 'lucide-react'
import { useDashboardRecords } from './lib/useDashboardRecords'
import type { LabResult } from './components/labs/labMarkers'
import type { CGMSummary } from './components/CGMDashboard'
import { Header } from './components/Header'
import { MetricCard } from './components/MetricCard'
import { OverviewSection } from './components/OverviewSection'
import { ErrorBoundary } from './components/ErrorBoundary'

// Lazy-loaded heavy components
const Neofuturista = lazy(() => import('./components/neofuturista/Panel'))
const PhenoAgeWidget = lazy(() => import('./components/PhenoAgeWidget').then(m => ({ default: m.PhenoAgeWidget })))
const LongevityPanel = lazy(() => import('./components/dashboard/LongevityPanel').then(m => ({ default: m.LongevityPanel })))
const LabResultsTable = lazy(() => import('./components/LabResultsTable').then(m => ({ default: m.LabResultsTable })))
const BiomarkersView = lazy(() => import('./components/labs/BiomarkersView').then(m => ({ default: m.BiomarkersView })))
const NOf1Tracker = lazy(() => import('./components/NOf1Tracker').then(m => ({ default: m.NOf1Tracker })))
const CGMDashboard = lazy(() => import('./components/CGMDashboard').then(m => ({ default: m.CGMDashboard })))
const ProfileView = lazy(() => import('./components/ProfileView').then(m => ({ default: m.ProfileView })))
const AICopilotView = lazy(() => import('./components/AICopilotView').then(m => ({ default: m.AICopilotView })))
const SupplementsView = lazy(() => import('./components/SupplementsView').then(m => ({ default: m.SupplementsView })))
const DoctorBriefingModal = lazy(() => import('./components/DoctorBriefingModal').then(m => ({ default: m.DoctorBriefingModal })))
const AISettingsModal = lazy(() => import('./components/AISettingsModal').then(m => ({ default: m.AISettingsModal })))
const SyncProgressModal = lazy(() => import('./components/SyncProgressModal').then(m => ({ default: m.SyncProgressModal })))
const ManualEntryModal = lazy(() => import('./components/ManualEntryModal').then(m => ({ default: m.ManualEntryModal })))
const DailyComplianceWidget = lazy(() => import('./components/DailyComplianceWidget').then(m => ({ default: m.DailyComplianceWidget })))
const PhysicalAssessmentsView = lazy(() => import('./components/PhysicalAssessmentsView').then(m => ({ default: m.PhysicalAssessmentsView })))
const PersonalTrainerView = lazy(() => import('./components/PersonalTrainerView').then(m => ({ default: m.PersonalTrainerView })))
const SleepView = lazy(() => import('./components/SleepView').then(m => ({ default: m.SleepView })))
const DailyStepsView = lazy(() => import('./components/steps/DailyStepsView').then(m => ({ default: m.DailyStepsView })))
const GoogleHealthAuthModal = lazy(() => import('./components/GoogleHealthAuthModal').then(m => ({ default: m.GoogleHealthAuthModal })))
const WorkoutsTable = lazy(() => import('./components/WorkoutsTable').then(m => ({ default: m.WorkoutsTable })))
const WorkoutsView = lazy(() => import('./components/WorkoutsView').then(m => ({ default: m.WorkoutsView })))
const TimelineView = lazy(() => import('./components/timeline/TimelineView').then(m => ({ default: m.TimelineView })))
const OnboardingModal = lazy(() => import('./components/onboarding/OnboardingModal').then(m => ({ default: m.OnboardingModal })))
const DashboardCoverage = lazy(() => import('./components/dashboard/DashboardSeries').then(m => ({ default: m.DashboardCoverage })))
const DashboardHistoryChart = lazy(() => import('./components/dashboard/DashboardSeries').then(m => ({ default: m.DashboardHistoryChart })))
const DashboardMetricTile = lazy(() => import('./components/dashboard/DashboardSeries').then(m => ({ default: m.DashboardMetricTile })))
const DashboardTrendChart = lazy(() => import('./components/dashboard/DashboardSeries').then(m => ({ default: m.DashboardTrendChart })))


import { Button, EmptyState, LoadingIndicator, Modal, Select, useToast } from './components/ui'
import { DateNavigator } from './components/DateNavigator'
import { DataConfidenceBadge } from './components/DataConfidenceBadge'
import { DailyGuidanceCard } from './components/DailyGuidanceCard'
import { DailyCheckinCard } from './components/DailyCheckinCard'
import { TrainingLoadWidget } from './components/TrainingLoadWidget'
import { EnergyCircadianWidget } from './components/EnergyCircadianWidget'
import { ApiError, requestJson } from './lib/api'
import { formatIsoDatePtBr, formatLocalDateKey } from './lib/formatters'
import { profileDateFormatter, profileDateKey } from './lib/profileDate'
import type { ManualMetricEntry } from './components/ManualEntryModal'
import { displayMeasurement, metricSource, pressureRows } from './components/dashboard/dailyMeasurements'
import {
  isValidSleepRecord,
  evaluateSyncStale,
  normalizeProviderLabel,
  resolveDailyMetricPresentation,
  type DailyCardMetricKey,
  type MetricProvenanceEntry,
} from './lib/dataSemantics'
import type { PipelineRun } from './components/PipelineStatusPanel'
import type { TimelineFilters } from './components/timeline/TimelineView'
import type { SyncState } from './components/ui/SyncStatusBadge'
import type { SyncProgress, SyncResult } from './components/SyncProgressModal'
import { DashboardEditor } from './components/dashboard/DashboardEditor'
import { CustomDashboard } from './components/dashboard/CustomDashboard'
import { ReadinessPanel } from './components/dashboard/ReadinessPanel'
import { HealthPillars } from './components/dashboard/HealthPillars'
import { DailyCheckinStrip } from './components/dashboard/DailyCheckinStrip'
import { HealthHeatmap, HubInsights, WeeklySummary } from './components/dashboard/HubFollowup'
import { calendarRange } from './components/dashboard/dateRange'
import {
  DASHBOARD_OPTIONS,
  type DashboardModel,
  DASHBOARD_STORAGE_KEY,
  readDashboardPreferences,
  type CustomModel,
  type DashboardLayout,
  type DashboardPreferences,
  type WidgetId,
} from './components/dashboard/preferences'

type Tab =
  | 'overview'
  | 'today'
  | 'timeline'
  | 'workouts'
  | 'neofuturista'
  | 'labs'
  | 'biomarkers'
  | 'steps'
  | 'health'
  | 'supplements'
  | 'interventions'
  | 'sleep'
  | 'ai'
  | 'n-of-1'
  | 'physical-assessments'
  | 'personal'
  | 'profile'
  | 'integrations'
  | 'system'
  | 'diagnostics'
  | 'access'

type DailyMetric = {
  date_ref: string
  steps?: number | null
  rhr_bpm?: number | null
  hrv_ms?: number | null
  sleep_minutes?: number | null
  sleep_deep_min?: number | null
  sleep_light_min?: number | null
  sleep_rem_min?: number | null
  sleep_awake_min?: number | null
  sleep_start?: string | null
  sleep_end?: string | null
  sleep_score?: number | null
  vo2_max?: number | null
  vo2_max_measured_at?: string | null
  weight_kg?: number | null
  body_fat_pct?: number | null
  waist_cm?: number | null
  grip_strength_kg?: number | null
  hrv_method?: string | null
  systolic_bp?: number | null
  diastolic_bp?: number | null
  blood_pressure_paired?: boolean
  spo2_avg_pct?: number | null
  spo2_min_pct?: number | null
  respiratory_rate_rpm?: number | null
  pai_score?: number | null
  training_load_daily?: number | null
  training_load_rolling?: number | null
  training_load_optimal_min?: number | null
  training_load_optimal_max?: number | null
  training_sessions?: { count: number; duration_min: number }
  calories?: number | null
  source?: string | null
  metric_provenance?: Record<string, MetricProvenanceEntry>
}

function formatSleepMinutes(totalMinutes: number | null | undefined): string {
  if (totalMinutes == null || Number.isNaN(totalMinutes) || totalMinutes <= 0) return '—'
  const safeMinutes = Math.round(totalMinutes)
  const hours = Math.floor(safeMinutes / 60)
  const minutes = safeMinutes % 60
  return `${hours}h ${String(minutes).padStart(2, '0')}m`
}

function formatDecimal(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return '—'
  return new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
}

const VALID_TABS: Tab[] = [
  'overview',
  'today',
  'timeline',
  'workouts',
  'neofuturista',
  'labs',
  'biomarkers',
  'steps',
  'health',
  'supplements',
  'interventions',
  'sleep',
  'ai',
  'n-of-1',
  'physical-assessments',
  'personal',
  'profile',
  'integrations',
  'system',
  'diagnostics',
  'access',
]

function normalizeTab(rawTab: string | null | undefined): Tab {
  if (!rawTab) return 'overview'
  const clean = rawTab.replace(/^#/, '').trim().split(/[?&#/]/)[0].toLowerCase()
  if (clean === 'today') return 'overview'
  if (clean === 'health') return 'labs'
  if (clean === 'biomarcadores') return 'biomarkers'
  if (clean === 'interventions') return 'supplements'
  if (clean === 'diagnostics') return 'system'
  if (clean === 'profile-access' || clean === 'acessos') return 'access'
  if (clean === 'trainer' || clean === 'treinador' || clean === 'personal-trainer') return 'personal'
  if (VALID_TABS.includes(clean as Tab)) {
    return clean as Tab
  }
  return 'overview'
}

function getInitialTab(): Tab {
  try {
    const hash = window.location.hash
    if (hash) {
      const normalized = normalizeTab(hash)
      if (normalized) return normalized
    }
    const saved = localStorage.getItem('longevidade_active_tab')
    if (saved) {
      const normalized = normalizeTab(saved)
      if (normalized) return normalized
    }
  } catch {
    // fallback
  }
  return 'overview'
}

export default function App({
  onOwnerLogout,
  publicUrl,
}: {
  onOwnerLogout?: () => void
  publicUrl?: string | null
} = {}) {
  const { showToast } = useToast()
  const [activeTab, setActiveTab] = useState<Tab>(getInitialTab)
  const [historyDate, setHistoryDate] = useState<string | null>(null)
  const [civilClock, setCivilClock] = useState(() => new Date())
  const [timelineFilters, setTimelineFilters] = useState<TimelineFilters>()
  const [daysRange, setDaysRange] = useState<number>(30)
  const [dashboardPreferences, setDashboardPreferences] = useState<DashboardPreferences>(readDashboardPreferences)
  const [isDashboardEditorOpen, setIsDashboardEditorOpen] = useState(false)
  const [isCheckinDialogOpen, setIsCheckinDialogOpen] = useState(false)
  const [dashboardStorageError, setDashboardStorageError] = useState(false)
  const [customMetrics, setCustomMetrics] = useState<DailyMetric[]>([])
  const [customMetricsState, setCustomMetricsState] = useState<'idle' | 'loading' | 'loaded' | 'error'>('idle')
  const [customMetricsError, setCustomMetricsError] = useState<string | null>(null)
  const [customMetricsRetry, setCustomMetricsRetry] = useState(0)
  const [checkinPortalContainer] = useState(() => document.createElement('div'))
  // Suspense can reveal the slot without another render of App.
  const setCheckinSlot = useCallback((node: HTMLDivElement | null) => {
    if (node) node.appendChild(checkinPortalContainer)
    else checkinPortalContainer.remove()
  }, [checkinPortalContainer])

  useEffect(() => {
    try {
      localStorage.setItem(DASHBOARD_STORAGE_KEY, JSON.stringify(dashboardPreferences))
      setDashboardStorageError(false)
    } catch {
      setDashboardStorageError(true)
    }
  }, [dashboardPreferences])



  const handleSelectTab = (targetTab: string) => {
    const normalized = normalizeTab(targetTab)
    setActiveTab(normalized)
  }

  useEffect(() => {
    if (activeTab !== 'overview') setIsCheckinDialogOpen(false)
  }, [activeTab])

  useEffect(() => {
    try {
      localStorage.setItem('longevidade_active_tab', activeTab)
      if (window.location.hash !== `#${activeTab}`) {
        window.location.hash = activeTab
      }
    } catch {
      // ignore
    }
  }, [activeTab])

  useEffect(() => {
    const handleHashChange = () => {
      const normalized = normalizeTab(window.location.hash)
      setActiveTab(normalized)
    }
    window.addEventListener('hashchange', handleHashChange)
    return () => window.removeEventListener('hashchange', handleHashChange)
  }, [])

  useEffect(() => {
    if (activeTab !== 'overview') setIsDashboardEditorOpen(false)
  }, [activeTab])

  const [metrics, setMetrics] = useState<DailyMetric[]>([])
  const labSource = useDashboardRecords<LabResult>('/api/labs')
  const labs = labSource.rows
  const labRegion = useRef<HTMLElement>(null)
  const [phenoHistory, setPhenoHistory] = useState<any[]>([])
  const [latestKdmRecord, setLatestKdmRecord] = useState<any | null>(null)
  const [experiments, setExperiments] = useState<any[]>([])
  const cgmSource = useDashboardRecords<CGMSummary>('/api/cgm/summary')
  const cgmSummaries = cgmSource.rows
  const [profile, setProfile] = useState<any>({
    name: 'Paciente Longevidade',
    chronological_age: null,
    height_cm: null,
    current_weight_kg: null,
    target_weight_kg: null,
  })
  const [ownerProfileLoaded, setOwnerProfileLoaded] = useState(false)
  const todayDate = profileDateKey(profile.timezone, civilClock)
  const selectedDate = historyDate && historyDate < todayDate ? historyDate : todayDate
  const setSelectedDate = (day: string) => setHistoryDate(day < todayDate ? day : null)

  useEffect(() => {
    const updateClock = () => {
      const now = new Date()
      if (profileDateKey(profile.timezone, now) !== todayDate) setCivilClock(now)
    }
    const timer = window.setInterval(updateClock, 15_000)
    document.addEventListener('visibilitychange', updateClock)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', updateClock)
    }
  }, [profile.timezone, todayDate])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [otherErrors, setModuleErrors] = useState<Record<string, string>>({})
  const moduleErrors: Record<string, string> = { ...otherErrors }
  if (labSource.state === 'error') moduleErrors.Exames = 'Exames'
  if (cgmSource.state === 'error') moduleErrors.Glicemia = 'Glicemia'
  const [showManualModal, setShowManualModal] = useState(false)
  const [showDoctorModal, setShowDoctorModal] = useState(false)
  const [showAISettings, setShowAISettings] = useState(false)
  const [showGoogleHealthModal, setShowGoogleHealthModal] = useState(false)
  const [showOnboardingModal, setShowOnboardingModal] = useState(false)
  const [doctorBriefingMd, setDoctorBriefingMd] = useState('')

  const [isSyncing, setIsSyncing] = useState(false)
  const [isSyncingGoogle, setIsSyncingGoogle] = useState(false)
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null)
  const lastSyncDate = lastSyncAt ? new Date(lastSyncAt) : null
  const lastSyncTime = lastSyncDate && Number.isFinite(lastSyncDate.getTime())
    ? profileDateFormatter(profile.timezone, { dateStyle: 'short', timeStyle: 'short' }).format(lastSyncDate)
    : null
  const [syncState, setSyncState] = useState<SyncState>('never')
  const [syncErrorMessage, setSyncErrorMessage] = useState<string | null>(null)
  const [dataCoveredUntil, setDataCoveredUntil] = useState<string | null>(null)
  const [syncResult, setSyncResult] = useState<SyncResult | null>(null)
  const [syncProgress, setSyncProgress] = useState<SyncProgress | null>(null)
  const [isSyncModalOpen, setIsSyncModalOpen] = useState(false)
  const [showWorkoutsTable, setShowWorkoutsTable] = useState(false)

  const [pipelineRuns, setPipelineRuns] = useState<PipelineRun[]>([])
  const [pipelineLoading, setPipelineLoading] = useState(false)

  const historySectionRef = useRef<HTMLDivElement>(null)

  const [aiChatMessages, setAiChatMessages] = useState<import('./components/ai/types').ChatMessage[]>([
    {
      sender: 'ai',
      text: 'Olá! Sou o seu Copiloto. Como posso ajudar você hoje?',
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ])

  const manualTriggerRef = useRef<HTMLButtonElement>(null)
  const refreshSequence = useRef(0)

  const activeMetric = metrics.find((metric) => metric.date_ref === selectedDate) ?? null
  const dayMeasurements = [
    ...pressureRows(activeMetric),
    { label: 'Peso', value: displayMeasurement(activeMetric?.weight_kg, 'kg'), source: metricSource(activeMetric, 'weight_kg') },
    { label: 'Circunferência abdominal', value: displayMeasurement(activeMetric?.waist_cm, 'cm'), source: metricSource(activeMetric, 'waist_cm') },
    { label: 'Gordura corporal', value: displayMeasurement(activeMetric?.body_fat_pct, '%'), source: metricSource(activeMetric, 'body_fat_pct') },
    { label: 'Força de preensão', value: displayMeasurement(activeMetric?.grip_strength_kg, 'kg'), source: metricSource(activeMetric, 'grip_strength_kg') },
  ].filter(row => row.value != null)
  const sleepRecorded = isValidSleepRecord(activeMetric)
  const hasAnyDayData = Boolean(
    activeMetric && (
      sleepRecorded ||
      dayMeasurements.length > 0 ||
      activeMetric.steps != null ||
      activeMetric.rhr_bpm != null ||
      activeMetric.hrv_ms != null ||
      activeMetric.vo2_max != null ||
      activeMetric.calories != null ||
      activeMetric.respiratory_rate_rpm != null ||
      activeMetric.spo2_avg_pct != null
    )
  )
  const activeCustomLayout = dashboardPreferences.active === 'classic'
    ? null
    : dashboardPreferences.layouts[dashboardPreferences.active]
  const customWidgetsKey = activeCustomLayout?.widgets.map(widget => widget.id).sort().join(',') ?? ''
  const customNeedsMetricRange = activeCustomLayout?.widgets.some(widget =>
    ['metrics', 'training', 'sleep', 'steps', 'chart', 'coverage', 'sleepChart', 'stepsChart', 'pillars', 'longevity'].includes(widget.id),
  ) ?? false
  const customDateRange = calendarRange(selectedDate, daysRange)

  useEffect(() => {
    if (activeTab !== 'overview' || !activeCustomLayout || !customNeedsMetricRange) {
      setCustomMetrics([])
      setCustomMetricsError(null)
      setCustomMetricsState('idle')
      return
    }
    if (loading) {
      setCustomMetrics([])
      setCustomMetricsError(null)
      setCustomMetricsState('loading')
      return
    }
    let isCurrent = true
    const query = new URLSearchParams({ start_date: customDateRange.startDate, end_date: customDateRange.endDate })
    setCustomMetrics([])
    setCustomMetricsError(null)
    setCustomMetricsState('loading')
    requestJson<DailyMetric[]>(`/api/metrics?${query.toString()}`)
      .then(rows => {
        if (!isCurrent) return
        setCustomMetrics(Array.isArray(rows) ? rows : [])
        setCustomMetricsState('loaded')
      })
      .catch(caught => {
        if (!isCurrent) return
        setCustomMetrics([])
        setCustomMetricsError(caught instanceof ApiError ? caught.message : 'Não foi possível carregar o histórico do painel.')
        setCustomMetricsState('error')
      })
    return () => { isCurrent = false }
  }, [activeTab, dashboardPreferences.active, customWidgetsKey, customNeedsMetricRange, selectedDate, daysRange, loading, customMetricsRetry])

  const customActiveMetric = customMetrics.find(metric => metric.date_ref === selectedDate) ?? null
  const effectiveCustomMetric = customActiveMetric ?? activeMetric
  const effectiveCustomMeasurements = customMetrics.length > 0 ? customMetrics : metrics
  const pillarMetricState = customMetricsState === 'error' && !effectiveCustomMetric
    ? 'error'
    : (loading || customMetricsState === 'loading') && !effectiveCustomMetric
      ? 'loading'
      : 'ready'
  const pillarHistoryState = customMetricsState === 'error' && customMetrics.length === 0
    ? 'error'
    : (loading || customMetricsState === 'loading') && customMetrics.length === 0
      ? 'loading'
      : 'ready'

  const buildMetricCard = (config: {
    metricKey: DailyCardMetricKey
    title: string
    hasValue: boolean
    value: string
    unit?: string
    rangeType?: 'target' | 'optimal' | 'reference'
    rangeValue?: string
    defaultNature: 'observed' | 'model'
    defaultSubtitle?: string
    measuredAtDate?: string | null
    termKey?: string
    icon: typeof Activity
  }) => {
    const presentation = resolveDailyMetricPresentation({
      metricKey: config.metricKey,
      hasValue: config.hasValue,
      hasAnyDayData,
      defaultNature: config.defaultNature,
      selectedDate,
      rowSource: activeMetric?.source,
      provenance: activeMetric?.metric_provenance?.[config.metricKey],
      measuredAtDate: config.measuredAtDate,
      sleepStart: activeMetric?.sleep_start,
      sleepEnd: activeMetric?.sleep_end,
      hrvMethod: activeMetric?.hrv_method,
    })

    return {
      metricKey: config.metricKey,
      title: config.title,
      recordDate: config.hasValue
        ? config.metricKey === 'vo2_max' && !config.measuredAtDate
          ? 'Data da medição indisponível'
          : formatIsoDatePtBr(config.measuredAtDate || selectedDate)
        : undefined,
      provider: normalizeProviderLabel(activeMetric?.metric_provenance?.[config.metricKey]?.source ?? activeMetric?.source),
      value: config.hasValue ? config.value : '—',
      unit: config.hasValue ? config.unit : undefined,
      rangeType: config.hasValue ? config.rangeType : undefined,
      rangeValue: config.hasValue ? config.rangeValue : undefined,
      sourceKind: presentation.sourceKind,
      sourceLabel: presentation.sourceLabel,
      sourceTooltip: presentation.sourceTooltip,
      termKey: config.termKey,
      subtitle: config.hasValue ? config.defaultSubtitle : presentation.absenceSubtitle,
      icon: config.icon,
      color: 'emerald' as const,
    }
  }

  const primaryMetricCards = [
    buildMetricCard({
      metricKey: 'steps',
      title: 'Passos 24h',
      hasValue: activeMetric?.steps != null,
      value: activeMetric?.steps != null ? activeMetric.steps.toLocaleString('pt-BR') : '—',
      unit: 'passos',
      rangeType: 'reference',
      rangeValue: '10.000 passos',
      defaultNature: 'observed',
      icon: Footprints,
    }),
    buildMetricCard({
      metricKey: 'rhr_bpm',
      title: 'FC Repouso',
      hasValue: activeMetric?.rhr_bpm != null,
      value: activeMetric?.rhr_bpm != null ? formatDecimal(activeMetric.rhr_bpm) : '—',
      unit: 'bpm',
      rangeType: 'reference',
      rangeValue: '< 55 bpm',
      defaultNature: 'observed',
      termKey: 'rhr',
      icon: Heart,
    }),
    buildMetricCard({
      metricKey: 'hrv_ms',
      title: 'HRV (RMSSD)',
      hasValue: activeMetric?.hrv_ms != null,
      value: activeMetric?.hrv_ms != null ? formatDecimal(activeMetric.hrv_ms) : '—',
      unit: 'ms',
      rangeType: 'reference',
      rangeValue: '> 50 ms',
      defaultNature: 'observed',
      termKey: 'hrv',
      icon: Zap,
    }),
    buildMetricCard({
      metricKey: 'sleep_minutes',
      title: 'Sono Total',
      hasValue: sleepRecorded,
      value: sleepRecorded ? formatSleepMinutes(activeMetric?.sleep_minutes) : '—',
      rangeType: 'reference',
      rangeValue: '8h',
      defaultNature: 'observed',
      termKey: 'sleep_efficiency',
      icon: Moon,
    }),
    buildMetricCard({
      metricKey: 'vo2_max',
      title: 'VO₂ Máximo',
      hasValue: activeMetric?.vo2_max != null,
      value: activeMetric?.vo2_max != null ? formatDecimal(activeMetric.vo2_max) : '—',
      unit: 'mL/kg/min',
      rangeType: 'reference',
      rangeValue: '> 45 mL/kg/min',
      defaultNature: 'model',
      measuredAtDate: activeMetric?.vo2_max_measured_at,
      termKey: 'vo2max',
      icon: Wind,
    }),
  ]

  const secondaryMetricCards = [
    buildMetricCard({
      metricKey: 'calories',
      title: 'Calorias Ativas',
      hasValue: activeMetric?.calories != null,
      value: activeMetric?.calories != null ? String(Math.round(activeMetric.calories)) : '—',
      unit: 'kcal',
      defaultNature: 'model',
      defaultSubtitle: 'Estimativa 24h',
      icon: Flame,
    }),
    buildMetricCard({
      metricKey: 'respiratory_rate_rpm',
      title: 'Taxa Respiratória',
      hasValue: activeMetric?.respiratory_rate_rpm != null,
      value: activeMetric?.respiratory_rate_rpm != null ? formatDecimal(activeMetric.respiratory_rate_rpm) : '—',
      unit: 'rpm',
      rangeType: 'reference',
      rangeValue: '12–20 rpm',
      defaultNature: 'observed',
      termKey: 'respiratory_rate',
      icon: Activity,
    }),
    buildMetricCard({
      metricKey: 'spo2_avg_pct',
      title: 'SpO₂ Médio',
      hasValue: activeMetric?.spo2_avg_pct != null,
      value: activeMetric?.spo2_avg_pct != null ? formatDecimal(activeMetric.spo2_avg_pct) : '—',
      unit: '%',
      rangeType: 'reference',
      rangeValue: '≥ 95%',
      defaultNature: 'observed',
      icon: Shield,
    }),
  ]

  const fetchDashboardData = async () => {
    const sequence = ++refreshSequence.current
    setLoading(true)
    setError(null)
    const errorsMap: Record<string, string> = {}
    const isToday = activeTab === 'overview'
    const classic = isToday && dashboardPreferences.active === 'classic'
    const widgets = customWidgetsKey.split(',')
    const pillars = isToday && widgets.includes('pillars')
    const sources = Promise.all([
      labSource.load(activeTab === 'labs' || activeTab === 'biomarkers' || pillars),
      cgmSource.load(classic || pillars || (isToday && (widgets.includes('glucose') || widgets.includes('metrics')))),
    ])

    // Modo isolado: quando no Portal do Personal, não busca dados médicos privados
    if (activeTab === 'personal') {
      try {
        const nextProfile = await requestJson<any>('/api/physical-assessments/athlete-profile').catch(() => null)
        if (sequence !== refreshSequence.current) return
        if (nextProfile) setProfile(nextProfile)
        setLoading(false)
        return
      } catch {
        if (sequence !== refreshSequence.current) return
        setLoading(false)
        return
      }
    }

    try {
      const [nextMetrics, nextProfile] = await Promise.all([
        requestJson<DailyMetric[]>(`/api/metrics?start_date=${encodeURIComponent(selectedDate)}&end_date=${encodeURIComponent(selectedDate)}`),
        requestJson<any>('/api/profile'),
      ])
      if (sequence !== refreshSequence.current) return
      setMetrics(Array.isArray(nextMetrics) ? nextMetrics : [])
      if (nextProfile) {
        setProfile(nextProfile)
        setOwnerProfileLoaded(true)
        if (nextProfile.onboarding_completed === false) setShowOnboardingModal(true)
      }
      setModuleErrors({})
      setLoading(false)
      setGuidanceRevision(previous => previous + 1)


      const needsAge = activeTab === 'labs' || classic || (isToday && (widgets.includes('age') || widgets.includes('longevity')))

      const optional = <T,>(path: string, area: string, fallback: T): Promise<T> =>
        requestJson<T>(path).catch(() => {
          errorsMap[area] = `Falha ao carregar ${area}`
          return fallback
        })
      const [nextPhenoHistory, nextKdmRecord, nextExperiments, syncStatus] = await Promise.all([
        needsAge ? optional<any[]>('/api/phenoage/history', 'PhenoAge', []) : [],
        needsAge ? optional<any>('/api/kdm/latest', 'KDM', null) : null,
        activeTab === 'n-of-1' ? optional<any[]>('/api/n-of-1', 'Experimentos', []) : [],

        optional<{ last_sync?: string | null; last_status?: string | null; last_error?: string | null } | null>('/api/metrics/sync/status', 'Sincronização', null),
      ])
      if (sequence !== refreshSequence.current) return
      setModuleErrors(errorsMap)

      if (syncStatus?.last_sync) {
        const timestamp = syncStatus.last_sync.replace(' ', 'T')
        setLastSyncAt(/(?:Z|[+-]\d{2}:\d{2})$/.test(timestamp) ? timestamp : `${timestamp}Z`)
      } else setLastSyncAt(null)
      setSyncErrorMessage(syncStatus?.last_error ?? null)
      if (syncStatus?.last_status === 'success' || syncStatus?.last_status === 'ok') setSyncState('success')
      else if (syncStatus?.last_status === 'partial') setSyncState('partial')
      else if (syncStatus?.last_status === 'interrupted') setSyncState('interrupted')
      else if (syncStatus?.last_status === 'error') setSyncState('error')
      else if (syncStatus?.last_status === 'not_configured') setSyncState('disconnected')
      else if (syncStatus?.last_status === 'running') setSyncState('syncing')
      else if (syncStatus) setSyncState('never')


      const normalizedPhenoHistory = Array.isArray(nextPhenoHistory) ? nextPhenoHistory : []
      setPhenoHistory(normalizedPhenoHistory)
      const nestedKdmFromPheno = normalizedPhenoHistory[0]?.kdm ?? normalizedPhenoHistory[0]?.kdm_result ?? null
      setLatestKdmRecord(Array.isArray(nextKdmRecord) ? nextKdmRecord[0] ?? nestedKdmFromPheno : nextKdmRecord ?? nestedKdmFromPheno)
      setExperiments(Array.isArray(nextExperiments) ? nextExperiments : [])

    } catch (caught) {
      if (sequence !== refreshSequence.current) return
      setMetrics([])

      setPhenoHistory([])
      setLatestKdmRecord(null)
      setExperiments([])

      setError(caught instanceof ApiError ? caught.message : 'Não foi possível carregar os dados do dashboard.')
    } finally {
      if (sequence === refreshSequence.current) setLoading(false)
      await sources
    }
  }

  useEffect(() => {
    void fetchDashboardData()
  }, [selectedDate, activeTab, dashboardPreferences.active, customWidgetsKey])

  useEffect(() => {
    if (activeTab === 'profile' || activeTab === 'system') {
      void fetchPipelineRuns()
    }
  }, [activeTab])

  useEffect(() => {
    if (!isSyncing) return

    let active = true
    let requestInFlight = false
    let observedRunningState = false
    const pollSyncProgress = async () => {
      if (requestInFlight) return
      requestInFlight = true
      try {
        const status = await requestJson<SyncProgress & { is_syncing: boolean }>('/api/sync/status')
        if (!active) return
        if (status.is_syncing) observedRunningState = true
        if (status.is_syncing || observedRunningState) setSyncProgress(status)
      } catch {
        // A falha no polling não interrompe a sincronização nem a requisição principal.
      } finally {
        requestInFlight = false
      }
    }

    void pollSyncProgress()
    const timer = setInterval(() => void pollSyncProgress(), 1500)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [isSyncing])

  const handleSyncZepp = async (full: boolean = false) => {
    if (isSyncing || isSyncingGoogle) return
    setIsSyncing(true)
    setSyncState('syncing')
    setSyncResult(null)
    setSyncProgress(null)
    setIsSyncModalOpen(true)

    try {
      const isFull = full === true
      const endpoint = isFull ? '/api/sync/all?full=true' : '/api/sync/all'
      const result = await requestJson<SyncResult>(endpoint, { method: 'POST' })
      setSyncProgress(null)
      setSyncResult(result)
      if (result.status === 'disconnected') {
        setSyncState('disconnected')
        return
      }

      const zeppCount =
        result.zepp && typeof result.zepp === 'object'
          ? result.zepp.records_inserted ?? 0
          : typeof result.zepp === 'number'
          ? result.zepp
          : result.zepp_records_imported ?? 0
      const googleCount =
        result.google_health && typeof result.google_health === 'object'
          ? result.google_health.records_inserted ?? 0
          : typeof result.google_health === 'number'
          ? result.google_health
          : result.google_health_records_imported ?? 0
      const hevyCount =
        result.hevy && typeof result.hevy === 'object'
          ? (result.hevy as { records_inserted?: number }).records_inserted ?? 0
          : typeof result.hevy === 'number'
          ? result.hevy
          : result.hevy_records_imported ?? 0
      const importedTotal = zeppCount + googleCount + hevyCount

      const zeppSkipped =
        typeof result.zepp === 'object' ? result.zepp.records_skipped ?? 0 : 0
      const googleSkipped =
        typeof result.google_health === 'object' ? result.google_health.records_skipped ?? 0 : 0
      const hevySkipped =
        typeof result.hevy === 'object' ? (result.hevy as { records_skipped?: number }).records_skipped ?? 0 : 0
      const unprocessable = (result.unprocessable_records ?? 0) + zeppSkipped + googleSkipped + hevySkipped
      const warningsList = (result.warnings ?? []).concat(
        typeof result.zepp === 'object' ? result.zepp.warnings ?? [] : [],
        typeof result.hevy === 'object' ? (result.hevy as { warnings?: string[] }).warnings ?? [] : []
      )

      const coveredUntil =
        result.data_covered_until ||
        (typeof result.zepp === 'object' ? result.zepp.data_covered_until : undefined)
      setDataCoveredUntil(coveredUntil ?? null)

      if (result.status === 'ok' || result.status === 'partial') {
        if (result.status === 'partial' || unprocessable > 0 || warningsList.length > 0) {
          setSyncState('partial')
          showToast({
            title: 'Sincronização parcial',
            message: unprocessable || warningsList.length
              ? `${importedTotal} importados · ${unprocessable || warningsList.length} com avisos`
              : `${importedTotal} importados · uma ou mais fontes não foram sincronizadas`,
            type: 'partial',
            duration: 0,
            action: {
              label: 'Ver detalhes',
              onClick: () => setIsSyncModalOpen(true),
            },
          })
        } else {
          setSyncState('success')
          setSyncErrorMessage(null)
          showToast({
            title: 'Sincronização concluída',
            message: importedTotal > 0 ? `${importedTotal} novos registros sincronizados (Zepp, Google e Hevy).` : 'Sincronização concluída. Não encontramos dados novos.',
            type: 'success',
          })
        }
        await requestJson('/api/kdm/calculate', { method: 'POST' }).catch(() => null)
        await fetchDashboardData()
      }
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) {
        setSyncProgress(null)
        setSyncState('syncing')
        setSyncResult({
          status: 'warning',
          message: caught.message || 'A sincronização do Zepp já está em andamento. Aguarde a conclusão antes de iniciar outra.',
        })
        showToast({
          title: 'Sincronização em andamento',
          message: caught.message || 'A sincronização do Zepp já está em andamento. Aguarde a conclusão.',
          type: 'warning',
        })
      } else {
        const progress = await requestJson<SyncProgress>('/api/sync/status').catch(() => null)
        if (progress) setSyncProgress(progress)
        const errMsg = caught instanceof ApiError ? caught.message : 'Falha ao sincronizar as fontes.'
        const isExp = errMsg.toLowerCase().includes('token') || errMsg.toLowerCase().includes('expirad')
        setSyncState(isExp ? 'expired' : 'error')
        setSyncErrorMessage(errMsg)
        setSyncResult({
          status: isExp ? 'expired' : 'error',
          message: errMsg,
        })
        showToast({
          title: isExp ? 'Token expirado' : 'Falha na sincronização',
          message: errMsg,
          type: 'error',
          duration: 0,
          action: {
            label: isExp ? 'Conectar novamente' : 'Ver detalhes',
            onClick: isExp ? () => setShowGoogleHealthModal(true) : () => setIsSyncModalOpen(true),
          },
        })
      }
    } finally {
      setIsSyncing(false)
    }
  }

  const handleSyncGoogleHealth = async () => {
    if (isSyncing || isSyncingGoogle) return
    try {
      const status = await requestJson<{ connected: boolean; reauthentication_required: boolean }>('/api/google-health/status')
      if (!status.connected || status.reauthentication_required) {
        setSyncState(status.reauthentication_required ? 'expired' : 'disconnected')
        setShowGoogleHealthModal(true)
        return
      }
    } catch {
      // prossegue para sync se falhar verificação
    }

    setIsSyncingGoogle(true)
    setSyncState('syncing')
    setSyncResult(null)
    setSyncProgress({
      is_syncing: true,
      current_source: 'google_health',
      source_statuses: { zepp: 'skipped', google_health: 'running', hevy: 'skipped' },
    })
    setIsSyncModalOpen(true)

    try {
      const result = await requestJson<SyncResult>('/api/google-health/sync', { method: 'POST' })
      setSyncResult(result)
      if (result.status === 'ok' || result.status === 'partial') {
        const partial = result.status === 'partial'
        setSyncState(partial ? 'partial' : 'success')
        showToast({
          title: partial ? 'Google Health sincronizado parcialmente' : 'Google Health sincronizado',
          message: result.outcome === 'no_new_data'
            ? 'Nenhum dado novo encontrado.'
            : result.message ?? 'Sincronização do Google Health concluída.',
          type: partial ? 'partial' : 'success',
        })
        await requestJson('/api/kdm/calculate', { method: 'POST' }).catch(() => null)
        await fetchDashboardData()
      } else {
        setSyncState(result.status === 'disconnected' ? 'disconnected' : 'error')
      }
    } catch (caught) {
      const errMsg = caught instanceof ApiError ? caught.message : 'Falha ao sincronizar com Google Health API.'
      const isExp = errMsg.toLowerCase().includes('token') || errMsg.toLowerCase().includes('expirad')
      setSyncState(isExp ? 'expired' : 'error')
      setSyncResult({
        status: isExp ? 'expired' : 'error',
        message: errMsg,
      })
      showToast({
        title: isExp ? 'Token expirado' : 'Falha no Google Health',
        message: errMsg,
        type: 'error',
        duration: 0,
        action: {
          label: isExp ? 'Conectar novamente' : 'Ver detalhes',
          onClick: isExp ? () => setShowGoogleHealthModal(true) : () => setIsSyncModalOpen(true),
        },
      })
    } finally {
      setIsSyncingGoogle(false)
      setSyncProgress(null)
    }
  }

  const fetchPipelineRuns = async () => {
    setPipelineLoading(true)
    try {
      const data = await requestJson<PipelineRun[]>('/api/pipeline-runs?limit=20')
      setPipelineRuns(Array.isArray(data) ? data : [])
    } catch {
      setPipelineRuns([])
    } finally {
      setPipelineLoading(false)
    }
  }

  const handleViewPipelineHistory = () => {
    setActiveTab('system')
    void fetchPipelineRuns()
    if (historySectionRef.current) {
      setTimeout(() => {
        historySectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 100)
    }
  }

  const handleSaveMetric = async (entry: ManualMetricEntry) => {
    await requestJson('/api/metrics', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(entry),
    })
    await requestJson('/api/kdm/calculate', { method: 'POST' }).catch(() => null)
    setActiveTab('overview')
    if (entry.date_ref === selectedDate) await fetchDashboardData()
    else setSelectedDate(entry.date_ref)
    showToast('Medição registrada com sucesso.')
  }

  const handleRecalculatePheno = async (inputData: any) => {
    try {
      const response = await requestJson<any>('/api/phenoage/calculate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(inputData),
      })
      if (response?.saved === false && response?.result) {
        setPhenoHistory((prev) => [{ ...response.result, calculated_at: formatLocalDateKey() }, ...prev])
        await requestJson('/api/kdm/calculate', { method: 'POST' }).catch(() => null)
      } else {
        await requestJson('/api/kdm/calculate', { method: 'POST' }).catch(() => null)
        await fetchDashboardData()
      }
      showToast('Estimativa de idade biológica atualizada.')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Não foi possível recalcular o PhenoAge.')
    }
  }

  const handleCreateExperiment = async (expData: any) => {
    try {
      await requestJson('/api/n-of-1', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(expData),
      })
      await fetchDashboardData()
      showToast('Experimento pessoal criado com sucesso.')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Não foi possível criar o experimento.')
      throw caught
    }
  }

  const handleAddBatchLabs = async (recordsToSave: any[], allowDuplicates = false) => {
    try {
      await requestJson('/api/labs/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          records: recordsToSave,
          confirmed: true,
          allow_duplicates: allowDuplicates,
        }),
      })
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Não foi possível salvar os exames.')
      throw caught
    }
    let refreshFailed = false
    try { await requestJson('/api/kdm/calculate', { method: 'POST' }) } catch { refreshFailed = true }
    try { await fetchDashboardData() } catch { refreshFailed = true }
    showToast(refreshFailed ? 'Exames salvos. Não foi possível atualizar todos os indicadores.' : 'Exames registrados com sucesso.')
  }

  const handleUpdateProfile = async (updatedData: any) => {
    try {
      await requestJson('/api/profile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updatedData),
      })
      await requestJson('/api/kdm/calculate', { method: 'POST' }).catch(() => null)
      await fetchDashboardData()
      showToast('Perfil atualizado.')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Não foi possível atualizar o perfil.')
    }
  }

  const handleOpenDoctorBriefing = async () => {
    try {
      const data = await requestJson<{ markdown: string }>('/api/reports/doctor-briefing')
      setDoctorBriefingMd(data.markdown)
      setShowDoctorModal(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Não foi possível gerar o briefing.')
    }
  }

  const closeManualEntry = () => {
    setShowManualModal(false)
    manualTriggerRef.current?.focus()
  }

  const openManualEntry = () => {
    setCivilClock(new Date())
    setShowManualModal(true)
  }

  const [guidanceRevision, setGuidanceRevision] = useState<number>(0)

  const handleCheckinUpdated = () => {
    setGuidanceRevision((prev) => prev + 1)
  }

  const selectDashboard = (model: DashboardModel) => {
    // O painel independente usa a rota para manter o último modelo do Hub disponível no retorno.
    if (model !== 'neofuturista') setDashboardPreferences(current => ({ ...current, active: model }))
    handleSelectTab(model === 'neofuturista' ? 'neofuturista' : 'overview')
  }

  const saveDashboardLayout = (layout: DashboardLayout) => {
    const model = dashboardPreferences.active
    if (model === 'classic') return
    setDashboardPreferences(current => ({
      ...current,
      layouts: { ...current.layouts, [model]: layout },
    }))
    setIsDashboardEditorOpen(false)
    showToast('Composição do painel salva neste navegador.')
  }

  const historicalAgeNotice = selectedDate !== todayDate && (
    <p className="mb-2 text-xs text-content-secondary">
      Estimativas mais recentes, fora do filtro histórico. PhenoAge · {formatIsoDatePtBr(phenoHistory[0]?.calculated_at)} · KDM · {formatIsoDatePtBr(latestKdmRecord?.calculated_at)}
    </p>
  )
  const renderCustomWidget = (id: WidgetId): React.ReactNode => {
    switch (id) {
      case 'guidance':
        return <DailyGuidanceCard selectedDate={selectedDate} refreshKey={guidanceRevision} presentation="editorial" />
      case 'readiness':
        return <ReadinessPanel
          selectedDate={selectedDate}
          refreshKey={guidanceRevision}
          formaViva={dashboardPreferences.active === 'hub3'}
          daily={effectiveCustomMetric}
          measurements={effectiveCustomMeasurements}
          favoriteMetrics={dashboardPreferences.favoriteMetrics}
          onToggleFavorite={metric => setDashboardPreferences(current => ({
            ...current,
            favoriteMetrics: current.favoriteMetrics.includes(metric)
              ? current.favoriteMetrics.filter(item => item !== metric)
              : [...current.favoriteMetrics, metric],
          }))}
        />
      case 'pillars':
        return <HealthPillars
          metric={effectiveCustomMetric}
          selectedDate={selectedDate}
          labs={labs}
          metricState={pillarMetricState}
          historyState={pillarHistoryState}
          labState={labSource.state}
          cgmState={cgmSource.state}
          cgmSummary={cgmSummaries.find(summary => summary.date_ref === selectedDate) ?? null}
          measurements={effectiveCustomMeasurements}
          formaViva={dashboardPreferences.active === 'hub3'}
        />
      case 'healthmap':
        return <HealthHeatmap selectedDate={selectedDate} todayDate={todayDate} onSelectDate={setSelectedDate} refreshKey={guidanceRevision} />
      case 'insights':
        return <HubInsights selectedDate={selectedDate} refreshKey={guidanceRevision} />
      case 'weekly':
        return <WeeklySummary selectedDate={selectedDate} formaViva={dashboardPreferences.active === 'hub3'} refreshKey={guidanceRevision} onSelectDate={day => {
          setSelectedDate(day)
          document.getElementById('dashboard-date-controls')?.focus()
        }} />
      case 'longevity':
        if (dashboardPreferences.active === 'hub3') {
          return (
            <Suspense fallback={<div role="status" className="fv-longevity-panel">Carregando longevidade…</div>}>
              <LongevityPanel
                chronologicalAge={typeof profile.chronological_age === 'number' && Number.isFinite(profile.chronological_age) ? profile.chronological_age : null}
                latestRecord={phenoHistory[0]}
                latestKdmRecord={latestKdmRecord}
                phenoHistory={phenoHistory}
                vo2Max={typeof effectiveCustomMetric?.vo2_max === 'number' && Number.isFinite(effectiveCustomMetric.vo2_max) ? effectiveCustomMetric.vo2_max : null}
                vo2MaxDate={effectiveCustomMetric?.vo2_max_measured_at ?? null}
                vo2MaxSource={metricSource(effectiveCustomMetric, 'vo2_max')}
                selectedDate={selectedDate}
                todayDate={todayDate}
                hasModuleError={Boolean(moduleErrors['PhenoAge'] || moduleErrors['KDM'])}
                onRecalculate={handleRecalculatePheno}
              />
            </Suspense>
          )
        }
        return (
          <section aria-label="Painel de longevidade" className="surface-card fv-longevity space-y-4 rounded-radius-xl border border-slate-200 p-4 dark:border-slate-800 sm:p-5">
            <header>
              <h3 className="text-lg font-bold text-slate-950 dark:text-white">Longevidade</h3>
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">Idades biológicas e medidas relacionadas são exibidas separadamente, com método e data disponíveis.</p>
            </header>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-radius-md bg-surface-canvas p-3"><p className="text-xs text-content-secondary">Idade cronológica</p><p className="mt-1 font-semibold tabular-nums">{profile.chronological_age != null ? `${formatDecimal(profile.chronological_age)} anos` : 'Não informada'}</p></div>
              <div className="rounded-radius-md bg-surface-canvas p-3"><p className="text-xs text-content-secondary">VO₂ máximo · {customActiveMetric?.vo2_max_measured_at ?? 'data não informada'}</p><p className="mt-1 font-semibold tabular-nums">{customActiveMetric?.vo2_max != null ? `${formatDecimal(customActiveMetric.vo2_max)} mL/kg/min` : 'Sem registro nesta data'}</p></div>
              <div className="rounded-radius-md bg-surface-canvas p-3"><p className="text-xs text-content-secondary">Estimativas biológicas</p><p className="mt-1 text-sm text-slate-700 dark:text-slate-300">PhenoAge e KDM têm metodologias e limitações distintas.</p></div>
            </div>
            {moduleErrors['PhenoAge'] || moduleErrors['KDM'] ? <div role="status">Não foi possível carregar as estimativas de idade biológica.</div> : <>{historicalAgeNotice}<PhenoAgeWidget latestRecord={phenoHistory[0]} latestKdmRecord={latestKdmRecord} onRecalculate={handleRecalculatePheno} /></>}
          </section>
        )
      case 'metrics':
        return (
          <section aria-label="Indicadores do dia" className="divide-y divide-slate-200 dark:divide-slate-800">
            {[
              { key: 'sleep_minutes', title: 'Sono', value: isValidSleepRecord(customActiveMetric) ? formatSleepMinutes(customActiveMetric?.sleep_minutes) : null },
              { key: 'steps', title: 'Passos', value: customActiveMetric?.steps != null ? `${customActiveMetric.steps.toLocaleString('pt-BR')}` : null },
              { key: 'hrv_ms', title: 'VFC', value: customActiveMetric?.hrv_ms != null ? `${Math.round(customActiveMetric.hrv_ms)} ms` : null },
            ].map(row => (
              <div key={row.title} className="flex min-h-[68px] items-center justify-between gap-4 px-2 py-3 sm:min-h-[78px] sm:px-4">
                <div>
                  <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100 sm:text-lg">{row.title}</h3>
                  {row.value != null && customMetricsState === 'loaded' && <p className="text-xs text-content-secondary">
                    {formatIsoDatePtBr(selectedDate)} · {normalizeProviderLabel(customActiveMetric?.metric_provenance?.[row.key]?.source ?? customActiveMetric?.source) || 'Origem não informada'}
                  </p>}
                </div>
                <p className="text-right text-2xl font-bold tabular-nums tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                  {customMetricsState === 'loading' ? 'Carregando…' : customMetricsState === 'error' ? 'Indisponível' : row.value ?? 'Sem registro'}
                </p>
              </div>
            ))}
          </section>
        )
      case 'checkin':
        if (dashboardPreferences.active === 'hub3') {
          return (
            <DailyCheckinStrip
              selectedDate={selectedDate}
              refreshKey={guidanceRevision}
              onOpen={() => setIsCheckinDialogOpen(true)}
            />
          )
        }
        return (
          <section className={`rounded-radius-xl border p-4 ${dashboardPreferences.active === 'modular' ? 'border-violet-500/30 bg-surface-card' : 'border-slate-200 bg-surface-card dark:border-slate-800'}`} aria-label="Check-in">
            <h3 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Check-in</h3>
            <Button
              variant="primary"
              className={`mt-3 min-h-11 w-full justify-center ${dashboardPreferences.active === 'modular' ? 'border-violet-700 bg-violet-700 text-white hover:bg-violet-800' : ''}`}
              onClick={() => setIsCheckinDialogOpen(true)}
            >Registrar check-in</Button>
          </section>
        )
      case 'routine':
        return (
          <details className="group border-b border-slate-200 py-3 dark:border-slate-800">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 rounded-radius-md text-base font-semibold text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:text-slate-100">
              <span>Rotina</span><span className="text-sm font-normal text-slate-600 group-open:hidden dark:text-slate-400">Ver registros ›</span><span className="hidden text-sm font-normal text-slate-600 group-open:inline dark:text-slate-400">Fechar</span>
            </summary>
            <div className="pt-3"><DailyComplianceWidget selectedDate={selectedDate} /></div>
          </details>
        )
      case 'training':
        return (
          <details className="group border-b border-slate-200 py-3 dark:border-slate-800">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 rounded-radius-md text-base font-semibold text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 dark:text-slate-100">
              <span>Treino</span>
              <span className="text-sm font-normal text-slate-600 dark:text-slate-400">
                {customMetricsState === 'loading' ? 'Carregando…' : customMetricsState === 'error' ? 'Indisponível' : !customActiveMetric?.training_sessions ? 'Sem registro' : customActiveMetric.training_sessions.count > 0 ? 'Realizado' : 'Sem treino registrado'}
              </span>
            </summary>
            <div className="pt-3">
              <TrainingLoadWidget
                dailyLoad={customActiveMetric?.training_load_daily}
                rollingLoad={customActiveMetric?.training_load_rolling}
                optimalMin={customActiveMetric?.training_load_optimal_min}
                optimalMax={customActiveMetric?.training_load_optimal_max}
                workoutCount={customActiveMetric?.training_sessions?.count}
                workoutDurationMin={customActiveMetric?.training_sessions?.duration_min}
              />
            </div>
          </details>
        )
      case 'energy': {
        const energy = <EnergyCircadianWidget selectedDate={selectedDate} />
        return dashboardPreferences.active === 'hub3' ? <details className="fv-evidence"><summary>Energia e ritmo circadiano</summary>{energy}</details> : energy
      }
      case 'age':
        return moduleErrors['PhenoAge'] || moduleErrors['KDM']
          ? <div role="status" className="surface-card rounded-radius-xl p-4">Não foi possível carregar as estimativas de idade biológica.</div>
          : <>{historicalAgeNotice}<PhenoAgeWidget latestRecord={phenoHistory[0]} latestKdmRecord={latestKdmRecord} onRecalculate={handleRecalculatePheno} /></>
      case 'glucose':
        {
          const selectedCgmSummary = cgmSummaries.find(summary => summary.date_ref === selectedDate)
          return (
            <section className="rounded-radius-xl border border-violet-200 bg-white p-4 shadow-xs dark:border-violet-900/60 dark:bg-slate-900" aria-label="Glicemia">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100">Glicemia</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Resumo do monitor contínuo para {selectedDate}</p>
                </div>
                {moduleErrors['Glicemia'] ? (
                  <p role="status" className="text-sm text-rose-700 dark:text-rose-300">Falha ao carregar</p>
                ) : cgmSource.pending ? (
                  <p role="status">Consultando glicemia…</p>
                ) : selectedCgmSummary && Number.isFinite(selectedCgmSummary.mean_glucose) ? (
                  <p className="text-xl font-bold text-violet-800 dark:text-violet-300">{selectedCgmSummary.mean_glucose} mg/dL</p>
                ) : (
                  <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
                    <span aria-hidden="true" className="text-xl text-violet-600 dark:text-violet-400">◌</span>
                    <span>Sem dados para esta data</span>
                  </div>
                )}
              </div>
              <details className="group mt-3 border-t border-violet-100 pt-2 dark:border-violet-900/50">
                <summary className="flex min-h-11 cursor-pointer items-center text-xs font-semibold text-violet-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500 dark:text-violet-300">Importar CSV e ver detalhes</summary>
                <div className="pt-2">
                  {!moduleErrors['Glicemia'] && !cgmSource.pending && (
                    <CGMDashboard selectedDate={selectedDate} summaries={cgmSummaries} onRefreshData={fetchDashboardData} />
                  )}
                </div>
              </details>
            </section>
          )
        }
      case 'sleep':
        return (
          <Suspense fallback={<div role="status" className="surface-card rounded-radius-xl p-4">Carregando histórico de sono…</div>}>
            <DashboardMetricTile metric="sleep_minutes" rows={customMetrics} selectedDate={selectedDate} range={customDateRange} loading={customMetricsState === 'loading'} error={customMetricsState === 'error'} />
          </Suspense>
        )
      case 'steps':
        return (
          <Suspense fallback={<div role="status" className="surface-card rounded-radius-xl p-4">Carregando histórico de passos…</div>}>
            <DashboardMetricTile metric="steps" rows={customMetrics} selectedDate={selectedDate} range={customDateRange} loading={customMetricsState === 'loading'} error={customMetricsState === 'error'} />
          </Suspense>
        )
      case 'sleepChart':
      case 'stepsChart':
        return (
          <Suspense fallback={<div role="status" className="surface-card rounded-radius-xl p-4">Carregando histórico…</div>}>
            <DashboardHistoryChart metric={id === 'sleepChart' ? 'sleep_minutes' : 'steps'} rows={customMetrics} startDate={customDateRange.startDate} endDate={selectedDate} loading={customMetricsState === 'loading'} error={customMetricsState === 'error'} />
          </Suspense>
        )
      case 'chart':
        return (
          <Suspense fallback={<div role="status" className="surface-card rounded-radius-xl p-4">Carregando gráfico…</div>}>
            <DashboardTrendChart rows={customMetrics} metric={activeCustomLayout?.trendMetric ?? 'hrv_ms'} startDate={customDateRange.startDate} endDate={selectedDate} loading={customMetricsState === 'loading'} error={customMetricsState === 'error'} />
          </Suspense>
        )
      case 'coverage':
        return (
          <Suspense fallback={<div role="status" className="surface-card rounded-radius-xl p-4">Carregando resumo…</div>}>
            <DashboardCoverage rows={customMetrics} metric={activeCustomLayout?.trendMetric ?? 'hrv_ms'} startDate={customDateRange.startDate} endDate={selectedDate} loading={customMetricsState === 'loading'} error={customMetricsState === 'error'} />
          </Suspense>
        )
      default:
        return null
    }
  }

  if (activeTab === 'neofuturista') {
    return <ErrorBoundary>
      <Suspense fallback={<LoadingIndicator label="Carregando Neofuturista…" />}>
        <Neofuturista profile={profile} today={todayDate} navigate={handleSelectTab} onModelChange={selectDashboard} />
      </Suspense>
    </ErrorBoundary>
  }
  return (
    <div className="min-h-screen bg-surface-canvas text-content-primary pb-24 sm:pb-12 font-sans">
      {createPortal(<DailyCheckinCard selectedDate={selectedDate} onCheckinUpdated={handleCheckinUpdated} />, checkinPortalContainer)}
      {activeTab !== 'personal' && (
        <Header
          onOwnerLogout={onOwnerLogout}
          activeTab={activeTab}
          setActiveTab={handleSelectTab}
          onSelectTab={handleSelectTab}
          onSync={handleSyncZepp}
          onSyncZepp={handleSyncZepp}
          onSyncGoogleHealth={handleSyncGoogleHealth}
          onOpenManualEntry={openManualEntry}
          onOpenDoctorBriefing={handleOpenDoctorBriefing}
          onOpenAISettings={() => setShowAISettings(true)}
          isSyncing={isSyncing}
          isSyncingGoogle={isSyncingGoogle}
          lastSyncTime={lastSyncTime}
          syncState={moduleErrors['Sincronização'] ? 'unavailable' :
            syncState === 'success' && evaluateSyncStale(lastSyncAt) ? 'stale' : syncState}
          syncErrorMessage={syncErrorMessage}
          dataCoveredUntil={dataCoveredUntil}
          onOpenSyncStatus={() => isSyncing || isSyncingGoogle ? setIsSyncModalOpen(true) : handleSelectTab('integrations')}
        />
      )}

      <ErrorBoundary>
        <Suspense
          fallback={
            <div className="max-w-7xl mx-auto px-6 py-12">
              <div className="space-y-4 p-8 rounded-2xl bg-white/80 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 animate-pulse">
                <div className="h-8 w-48 bg-slate-200 dark:bg-slate-800 rounded" />
                <div className="h-32 bg-slate-200/60 dark:bg-slate-800/60 rounded-xl" />
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <div className="h-24 bg-slate-200/60 dark:bg-slate-800/60 rounded-xl" />
                  <div className="h-24 bg-slate-200/60 dark:bg-slate-800/60 rounded-xl" />
                  <div className="h-24 bg-slate-200/60 dark:bg-slate-800/60 rounded-xl" />
                </div>
              </div>
            </div>
          }
        >
          <main className={`max-w-7xl mx-auto px-3.5 sm:px-6 ${activeTab === 'overview' ? 'space-y-3 sm:space-y-5' : 'space-y-5 sm:space-y-8'}`}>
            {error && !(activeTab === 'overview' && activeCustomLayout && customMetricsError === error) && (
              <div role="alert" className="rounded-2xl border border-rose-500/50 bg-rose-500/10 dark:bg-rose-950/40 p-4 text-rose-900 dark:text-rose-100">
                {error}
              </div>
            )}

            {Object.keys(moduleErrors).length > 0 && (
              <div
                role="status"
                className="rounded-radius-xl border border-amber-500/50 bg-amber-500/10 dark:bg-amber-950/40 p-4 text-amber-900 dark:text-amber-100 flex items-center justify-between text-sm"
              >
                <span>
                  <strong>Aviso de integridade:</strong> Falha ao carregar dados de:{' '}
                  {Object.keys(moduleErrors).join(', ')}.
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    if (activeTab === 'labs' && labSource.state === 'error') labRegion.current?.focus()
                    void fetchDashboardData()
                  }}
                  aria-label="Tentar carregar os dados novamente"
                >
                  Tentar novamente
                </Button>
              </div>
            )}

            {showManualModal && ownerProfileLoaded && activeTab !== 'personal' && (
              <ManualEntryModal
                isOpen={showManualModal}
                initialDate={selectedDate}
                todayDate={todayDate}
                onClose={closeManualEntry}
                onSaveMetric={handleSaveMetric}
              />
            )}

            {activeTab === 'overview' && dashboardPreferences.active === 'classic' && (
              <>
                <section aria-label="Cabeçalho do Dia" className="flex flex-wrap items-center justify-between gap-2">
                  <DateNavigator
                    showRange={false}
                    compact
                    selectedDate={selectedDate}
                    todayDate={todayDate}
                    onDateChange={setSelectedDate}
                    daysRange={daysRange}
                    onDaysRangeChange={setDaysRange}
                  />

                  <h2 className="sr-only">Visão Geral</h2>
                  <div className="flex min-w-0 flex-1 items-center justify-end gap-2 max-sm:basis-full">
                    <div className="flex-1 sm:flex-initial sm:w-44">
                      <label htmlFor="dashboard-model" className="sr-only">Modelo</label>
                      <Select
                        id="dashboard-model"
                        aria-label="Modelo"
                        value={dashboardPreferences.active}
                        onChange={event => selectDashboard(event.target.value as DashboardModel)}
                        className="min-h-11 py-1.5 text-xs font-semibold"
                      >
                        {Object.entries(DASHBOARD_OPTIONS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                      </Select>
                    </div>
                    <button
                      type="button"
                      aria-label="Atualizar dados"
                      onClick={() => { void fetchDashboardData(); setCustomMetricsRetry(value => value + 1) }}
                      className="rounded-radius-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 min-h-11 min-w-11 flex items-center justify-center p-2 transition focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none shrink-0"
                    >
                      <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
                    </button>
                  </div>
                  {dashboardStorageError && (
                    <p role="status" className="w-full text-xs text-amber-700 dark:text-amber-300">Não foi possível salvar as preferências neste navegador.</p>
                  )}
                </section>

                <DailyGuidanceCard
                  selectedDate={selectedDate}
                  refreshKey={guidanceRevision}
                  signals={primaryMetricCards.filter(card => ['sleep_minutes', 'hrv_ms', 'rhr_bpm'].includes(card.metricKey))
                    .reverse().map(card => ({
                      label: card.title,
                      value: card.value === '—' ? 'Sem registro' : card.value,
                      unit: card.unit,
                    }))}
                />
                <DataConfidenceBadge selectedDate={selectedDate} />

                {/* Camada 1: Métricas Vitais de Hoje */}
                <section aria-label="Métricas do Dia" className="space-y-4">
                  <div>
                    <h3 className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2.5">
                      Indicadores Principais
                    </h3>
                    <div className="grid gap-2 sm:gap-4 grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
                      {primaryMetricCards.map((card) => (
                        <MetricCard key={card.title} {...card} />
                      ))}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-xs font-semibold text-slate-500 dark:text-slate-400 mb-2">
                       Indicadores Complementares
                    </h3>
                    <div className="grid gap-3.5 sm:gap-4 grid-cols-1 sm:grid-cols-3">
                      {secondaryMetricCards.map((card) => (
                        <MetricCard key={card.title} {...card} />
                      ))}
                    </div>
                  </div>

                  {dayMeasurements.length > 0 && (
                    <section aria-label="Medições do dia" className="space-y-2">
                      <h3 className="text-xs font-semibold text-slate-500 dark:text-slate-400">Medições do dia</h3>
                      <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                        {dayMeasurements.map(row => (
                          <div key={row.label} className="surface-card rounded-radius-lg border border-slate-200 p-3 dark:border-slate-800">
                            <dt className="text-sm text-slate-600 dark:text-slate-400">{row.label}</dt>
                            <dd className="font-semibold tabular-nums text-slate-950 dark:text-slate-100">{row.value}</dd>
                            <dd className="text-xs text-slate-500 dark:text-slate-400">
                              <time dateTime={selectedDate}>{formatIsoDatePtBr(selectedDate)}</time> · {row.source ?? 'Origem não informada'}
                            </dd>
                          </div>
                        ))}
                      </dl>
                    </section>
                  )}

                  {!loading && !error && !hasAnyDayData && (
                    <EmptyState
                      title="Ainda não há dados para este dia"
                      description="Registre uma medição ou sincronize seus dispositivos para acompanhar sua evolução."
                      absenceKind="no_data"
                      source="Dispositivos e registros"
                      lastSync={lastSyncTime ?? undefined}
                      pipelineSteps={[
                        { step: 1, label: 'Perfil e metas', done: true },
                        { step: 2, label: 'Conectar dispositivos (Zepp / Google Health)', active: true },
                        { step: 3, label: 'Registrar primeiros dados (manual ou CSV)' },
                        { step: 4, label: 'Acompanhar seus dados (HRV, sono e passos)' },
                        { step: 5, label: 'Análise de evolução (PhenoAge, KDM e Copiloto)' },
                      ]}
                      action={{
                        label: 'Registrar medição',
                        onClick: openManualEntry,
                        icon: PlusCircle,
                      }}
                      secondaryAction={{
                        label: 'Configurar integrações',
                        onClick: () => setActiveTab('profile'),
                      }}
                      className="my-4"
                    />
                  )}
                </section>
              </>
            )}

            {activeTab === 'overview' && dashboardPreferences.active === 'classic' && (
              <div ref={setCheckinSlot} data-testid="dashboard-checkin-slot" />
            )}

            {activeTab === 'overview' && dashboardPreferences.active === 'classic' && (
              <>
                {/* Camada 2: Contexto Operacional & Recuperação */}
                <OverviewSection
                  id="overview-context"
                  title="Recuperação e contexto"
                  subtitle="Treino, recuperação, energia e rotina"
                  icon={Heart}
                >
                  <div className="grid gap-6 lg:grid-cols-2">
                    <DailyComplianceWidget selectedDate={selectedDate} />
                    <TrainingLoadWidget
                      dailyLoad={activeMetric?.training_load_daily}
                      rollingLoad={activeMetric?.training_load_rolling}
                      optimalMin={activeMetric?.training_load_optimal_min}
                      optimalMax={activeMetric?.training_load_optimal_max}
                      workoutCount={activeMetric?.training_sessions?.count}
                      workoutDurationMin={activeMetric?.training_sessions?.duration_min}
                    />
                  </div>
                  <EnergyCircadianWidget selectedDate={selectedDate} />
                </OverviewSection>

                {/* Camada 3: Análises Avançadas & Biomarcadores */}
                <OverviewSection
                  id="overview-advanced"
                  title="Análises"
                  subtitle="Idade biológica, glicose e histórico de treinos"
                  icon={Dna}
                  collapsible={true}
                  defaultCollapsed={true}
                  storageKey="longevidade_overview_advanced_collapsed"
                >
                  <div className="grid gap-6 lg:grid-cols-2">
                    {moduleErrors['PhenoAge'] || moduleErrors['KDM'] ? <div role="status">Não foi possível carregar as estimativas de idade biológica.</div> : <>{historicalAgeNotice}<PhenoAgeWidget
                      latestRecord={phenoHistory[0]}
                      latestKdmRecord={latestKdmRecord}
                      onRecalculate={handleRecalculatePheno}
                    /></>}
                    {moduleErrors['Glicemia'] ? <div role="status">Não foi possível carregar os dados de glicemia.</div>
                      : cgmSource.pending ? <LoadingIndicator label="Consultando glicemia…" />
                      : <CGMDashboard selectedDate={selectedDate} summaries={cgmSummaries} onRefreshData={fetchDashboardData} />}
                  </div>

                  <div className="space-y-3 pt-2">
                    <div className="flex items-center justify-between">
                      <button
                        type="button"
                        onClick={() => setShowWorkoutsTable((prev) => !prev)}
                        className="inline-flex items-center gap-2 text-xs font-bold text-slate-700 dark:text-slate-300 hover:text-emerald-600 dark:hover:text-emerald-400 transition-colors py-1.5 px-3 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none"
                      >
                        <Activity className="w-4 h-4 text-emerald-500" />
                        <span>{showWorkoutsTable ? 'Ocultar Histórico de Treinos' : 'Ver Histórico Detalhado de Treinos'}</span>
                        <ChevronDown className={`w-3.5 h-3.5 transition-transform duration-200 ${showWorkoutsTable ? 'rotate-180' : ''}`} />
                      </button>
                    </div>
                    {showWorkoutsTable && (
                      <Suspense fallback={<div className="py-6 flex justify-center"><LoadingIndicator label="Carregando treinos..." /></div>}>
                        <WorkoutsTable />
                      </Suspense>
                    )}
                  </div>
                </OverviewSection>
              </>
            )}

            {activeTab === 'overview' && activeCustomLayout && (
              <CustomDashboard
                model={dashboardPreferences.active as CustomModel}
                layout={activeCustomLayout}
                selectedDate={selectedDate}
                todayDate={todayDate}
                daysRange={daysRange}
                onDateChange={setSelectedDate}
                onDaysRangeChange={setDaysRange}
                onModelChange={selectDashboard}
                renderWidget={renderCustomWidget}
                storageError={dashboardStorageError}
                metricLoadError={customMetricsError}
                onRetry={() => {
                  setCustomMetricsRetry(value => value + 1)
                  void fetchDashboardData()
                }}
                onCustomize={() => setIsDashboardEditorOpen(true)}
              />
            )}

            {activeTab === 'overview' && activeCustomLayout && isDashboardEditorOpen && (
              <DashboardEditor
                model={dashboardPreferences.active as CustomModel}
                layout={activeCustomLayout}
                onSave={saveDashboardLayout}
                onClose={() => setIsDashboardEditorOpen(false)}
              />
            )}

            {activeTab === 'overview' && activeCustomLayout && isCheckinDialogOpen && (
              <Modal
                isOpen
                onClose={() => setIsCheckinDialogOpen(false)}
                title="Check-in diário"
                description={`Registros de energia, humor, estresse e observações para ${selectedDate}.`}
                size="xl"
              >
                <div ref={setCheckinSlot} data-testid="dashboard-checkin-slot" />
              </Modal>
            )}

            {activeTab === 'timeline' && (
              <Suspense fallback={<div className="py-12 flex justify-center"><LoadingIndicator label="Carregando Linha do Tempo..." size="md" /></div>}>
                <TimelineView
                  filters={timelineFilters}
                  onFilterChange={setTimelineFilters}
                  selectedDate={selectedDate}
                  onOpenDay={day => { setSelectedDate(day); handleSelectTab('overview') }}
                />
              </Suspense>
            )}

            {activeTab === 'workouts' && (
              <Suspense fallback={<div className="py-12 flex justify-center"><LoadingIndicator label="Carregando painel de treinos..." size="md" /></div>}>
                <WorkoutsView onSyncZepp={handleSyncZepp} isSyncingZepp={isSyncing} />
              </Suspense>
            )}
            {(activeTab === 'labs' || activeTab === 'biomarkers' || activeTab === 'steps') && (
              <div className="space-y-4">
                {activeTab === 'labs' && (
                  <section ref={labRegion} tabIndex={-1} aria-label="Resultados dos exames"
                    aria-busy={labSource.pending || labSource.state === 'refreshing'}>
                    {labSource.pending && <p role="status">Carregando exames…</p>}
                    {labSource.state === 'refreshing' && <p role="status">Atualizando exames…</p>}
                    {!labSource.pending && labSource.state !== 'error' && (
                      <LabResultsTable labs={labs} onAddBatchLabs={handleAddBatchLabs} onRefreshData={fetchDashboardData} />
                    )}
                  </section>
                )}

                {activeTab === 'biomarkers' && (
                  labSource.pending ? <p role="status">Carregando exames…</p> :
                  <BiomarkersView labs={labs} labsLoadError={Boolean(moduleErrors['Exames'])} onRefreshData={fetchDashboardData} />
                )}

                {activeTab === 'steps' && (
                  <Suspense
                    fallback={
                      <div className="py-12 flex justify-center">
                        <LoadingIndicator label="Carregando histórico e análises de passos..." size="md" />
                      </div>
                    }
                  >
                    <DailyStepsView onSyncZepp={handleSyncZepp} isSyncingZepp={isSyncing} />
                  </Suspense>
                )}
              </div>
            )}
            {activeTab === 'supplements' && <SupplementsView selectedDate={selectedDate} todayDate={todayDate} />}
            {activeTab === 'sleep' && <SleepView />}
            {activeTab === 'ai' && <AICopilotView onOpenSettings={() => setShowAISettings(true)} chatMessages={aiChatMessages} setChatMessages={setAiChatMessages} />}
            {activeTab === 'n-of-1' && (moduleErrors['Experimentos'] ? <div role="status">Não foi possível carregar os experimentos.</div> : <NOf1Tracker experiments={experiments} onCreateExperiment={handleCreateExperiment} />)}
            {activeTab === 'physical-assessments' && <PhysicalAssessmentsView publicUrl={publicUrl} />}
            {activeTab === 'personal' && (
              <Suspense
                fallback={
                  <div className="py-12 flex justify-center">
                    <LoadingIndicator label="Carregando portal do personal..." size="md" />
                  </div>
                }
              >
                <PersonalTrainerView
                  isIsolated={true}
                  onRequestUnlock={() => { window.location.hash = 'overview' }}
                  onOwnerLogout={onOwnerLogout}
                />
              </Suspense>
            )}
            {['profile', 'integrations', 'system', 'access'].includes(activeTab) && (
              <ProfileView
                profile={profile}
                onUpdateProfile={handleUpdateProfile}
                pipelineRuns={pipelineRuns}
                pipelineLoading={pipelineLoading}
                onRefreshPipeline={fetchPipelineRuns}
                historySectionRef={historySectionRef}
                onOpenGoogleHealthModal={() => setShowGoogleHealthModal(true)}
                activeSubTab={
                  activeTab === 'integrations'
                    ? 'integrations'
                    : activeTab === 'system'
                      ? 'system'
                      : activeTab === 'access'
                        ? 'access'
                        : 'profile'
                }
                onSelectSubTab={(subTab) => setActiveTab(subTab as Tab)}
                onSyncZepp={handleSyncZepp}
                isSyncingZepp={isSyncing}
                onSyncGoogleHealth={handleSyncGoogleHealth}
                isSyncingGoogle={isSyncingGoogle}
                onOpenAISettings={() => setShowAISettings(true)}
                onOpenDoctorBriefing={handleOpenDoctorBriefing}
                hideSubTabNav
                publicUrl={publicUrl}
              />
            )}
          </main>

          <footer className="mt-16 border-t border-slate-200 dark:border-slate-800/80 py-8 px-4 sm:px-6 lg:px-8 text-xs text-slate-500 dark:text-slate-400">
            <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-700 dark:text-slate-300">Longevidade Hub</span>
                <span>v2.9.0</span>
                <span className="text-content-secondary">•</span>
                <span>Armazenamento local e privacidade de dados</span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-2xl text-center sm:text-right">
                Aviso Clínico: Este aplicativo organiza e analisa dados de saúde coletados pelo próprio usuário. Não substitui o diagnóstico, acompanhamento ou prescrição médica.
              </p>
            </div>
          </footer>

          <Suspense fallback={null}>
            {activeTab !== 'personal' && showAISettings && (
              <AISettingsModal
                isOpen={showAISettings}
                onClose={() => setShowAISettings(false)}
                onRefreshSettings={fetchDashboardData}
                onSyncZeppFull={() => {
                  setShowAISettings(false)
                  void handleSyncZepp(true)
                }}
                isSyncingZepp={isSyncing}
                onOpenOnboarding={() => {
                  setShowAISettings(false)
                  setShowOnboardingModal(true)
                }}
              />
            )}
            {activeTab !== 'personal' && showGoogleHealthModal && (
              <GoogleHealthAuthModal
                isOpen={showGoogleHealthModal}
                onClose={() => setShowGoogleHealthModal(false)}
                onSyncSuccess={() => {
                  void fetchDashboardData()
                  void fetchPipelineRuns()
                }}
              />
            )}
            {activeTab !== 'personal' && isSyncModalOpen && (
              <SyncProgressModal
                isOpen={isSyncModalOpen}
                onClose={() => setIsSyncModalOpen(false)}
                isSyncing={isSyncing || isSyncingGoogle}
                syncResult={syncResult}
                syncProgress={syncProgress}
                onViewHistory={handleViewPipelineHistory}
                onReauthenticate={() => setShowGoogleHealthModal(true)}
                onRetrySync={() => void handleSyncZepp()}
              />
            )}
            {activeTab !== 'personal' && showDoctorModal && (
              <DoctorBriefingModal isOpen={showDoctorModal} onClose={() => setShowDoctorModal(false)} markdownContent={doctorBriefingMd} />
            )}
            {activeTab !== 'personal' && showOnboardingModal && (
              <OnboardingModal
                isOpen={showOnboardingModal}
                onClose={() => setShowOnboardingModal(false)}
                profile={profile}
                onOpenGoogleHealthModal={() => {
                  setShowOnboardingModal(false)
                  setShowGoogleHealthModal(true)
                }}
                onComplete={(updatedProfile, startSync) => {
                  if (updatedProfile) setProfile(updatedProfile)
                  setShowOnboardingModal(false)
                  showToast({
                    title: 'Bem-vindo ao Longevidade Hub!',
                    message: 'Configurações iniciais salvas com sucesso.',
                    type: 'success',
                  })
                  if (startSync) {
                    void handleSyncZepp(false)
                  }
                }}
              />
            )}
          </Suspense>
        </Suspense>
      </ErrorBoundary>
    </div>
  )
}
