import { useSyncExternalStore, type ReactNode } from 'react'
import { SlidersHorizontal } from 'lucide-react'
import { Button, Select } from '../ui'
import { DateNavigator } from '../DateNavigator'
import { DASHBOARD_MODELS, DASHBOARD_OPTIONS, type CustomModel, type DashboardLayout, type DashboardModel, type WidgetArea, type WidgetId } from './preferences'
import '../BioIntelligenceTheme.css'
import './Hub3BioIntelligence.css'

const MOBILE_CONTROLS_QUERY = '(max-width: 639px)'
function subscribeMobileControls(update: () => void) {
  const media = window.matchMedia?.(MOBILE_CONTROLS_QUERY)
  media?.addEventListener?.('change', update)
  return () => media?.removeEventListener?.('change', update)
}
const usesMobileControls = () => window.matchMedia?.(MOBILE_CONTROLS_QUERY).matches ?? false

function formatDashboardDate(date: string): string {
  const [year, month, day] = date.split('-').map(Number)
  const parsed = new Date(year, month - 1, day, 12)
  return Number.isNaN(parsed.getTime())
    ? date
    : parsed.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short', year: 'numeric' })
}

interface CustomDashboardProps {
  model: CustomModel
  layout: DashboardLayout
  selectedDate: string
  todayDate: string
  daysRange: number
  onDateChange: (date: string) => void
  onDaysRangeChange: (days: number) => void
  onModelChange: (model: DashboardModel) => void
  renderWidget: (id: WidgetId) => ReactNode
  storageError?: boolean
  metricLoadError?: string | null
  onRetry?: () => void
  onCustomize: () => void
}

export function CustomDashboard({
  model,
  layout,
  selectedDate,
  todayDate,
  daysRange,
  onDateChange,
  onDaysRangeChange,
  onModelChange,
  renderWidget,
  storageError = false,
  metricLoadError,
  onRetry,
  onCustomize,
}: CustomDashboardProps) {
  const isMobile = useSyncExternalStore(subscribeMobileControls, usesMobileControls, () => false)
  const compactHubControls = isMobile && model === 'hub3'
  const count = layout.widgets.length
  const renderArea = (area: WidgetArea) => layout.widgets.filter(widget => widget.area === area).map(widget => (
    <div
      key={widget.id}
      className={model === 'modular' && widget.width === 'full' ? 'sm:col-span-2' : ''}
      data-dashboard-widget={widget.id}
    >
      {renderWidget(widget.id)}
    </div>
  ))

  const renderModelControls = (id: string) => (
    <>
      <div className="min-w-0 flex-1 space-y-1">
        <label htmlFor={id} className="sr-only">Modelo</label>
        <Select id={id} className="min-h-11" aria-label="Modelo" value={model}
          onChange={event => onModelChange(event.target.value as DashboardModel)}>
          {Object.entries(DASHBOARD_OPTIONS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      </div>
      <Button size="sm" variant="outline" onClick={onCustomize}
        leftIcon={model === 'trends' ? SlidersHorizontal : undefined}>Personalizar</Button>
    </>
  )

  return (
    <section
      aria-label={DASHBOARD_MODELS[model]}
      data-testid={`dashboard-${model}`}
      className={`min-w-0 space-y-3 sm:space-y-5${model === 'hub3' ? ' bio-intelligence-theme hub3-bio-intelligence' : ''}`}
    >
      <div id="dashboard-date-controls" tabIndex={-1} role="group" aria-label="Data dos indicadores" className="focus-visible:outline focus-visible:outline-border-focus flex flex-wrap items-center justify-between gap-2">
        <DateNavigator
          compact
          showRange={layout.widgets.some(({ id }) => ['sleep', 'steps', 'chart', 'coverage', 'sleepChart', 'stepsChart'].includes(id))}

          selectedDate={selectedDate}
          todayDate={todayDate}
          onDateChange={onDateChange}
          daysRange={daysRange}
          onDaysRangeChange={onDaysRangeChange}
        />

        {compactHubControls ? <details className="fv-mobile-options" onKeyDown={event => {
          if (event.key === 'Escape' && event.currentTarget.open) {
            event.currentTarget.open = false
            event.currentTarget.querySelector('summary')?.focus()
          }
        }}>
          <summary aria-label="Opções do painel" title="Opções do painel"><SlidersHorizontal aria-hidden="true" className="size-5" /></summary>
          <div className="fv-mobile-options-panel">{renderModelControls('dashboard-model')}</div>
        </details> : <div className="flex min-w-0 flex-1 items-center gap-2 max-sm:basis-full sm:min-w-72 sm:max-w-sm">
          {renderModelControls('dashboard-model')}
        </div>}
      </div>

      {storageError && (
        <p role="status" className="text-xs text-amber-800 dark:text-amber-300">Não foi possível salvar as preferências neste navegador.</p>
      )}

      <header className={model === 'hub3' ? 'sr-only' : undefined}>
        <p className="text-sm font-semibold text-content-secondary">{formatDashboardDate(selectedDate)}</p>
        <h2 className="mt-1 text-2xl font-extrabold tracking-tight text-content-primary sm:text-metric">{DASHBOARD_MODELS[model]}</h2>
        <p className="mt-1 max-w-3xl text-sm text-content-secondary">
          {model === 'day' && 'Orientação e sinais do dia selecionado.'}
          {model === 'trends' && 'Compare suas medições no período selecionado. Datas sem registro permanecem como lacunas.'}
          {model === 'modular' && 'Indicadores do dia selecionado. As comparações usam a janela indicada acima.'}
          {model === 'hub3' && 'Leitura experimental da prontidão, indicadores agrupados e evolução com cobertura explícita.'}
        </p>
      </header>

      {metricLoadError && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-radius-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-900 dark:text-rose-100">
          <span>{metricLoadError}</span>
          {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>Tentar novamente</Button>}
        </div>
      )}

      {count === 0 ? (
        <div className="surface-card rounded-radius-xl p-6 text-center">
          <p className="font-semibold text-slate-900 dark:text-slate-100">Seu painel está vazio.</p>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">Adicione widgets para montar a composição deste modelo.</p>
          <Button className="mt-4" onClick={onCustomize}>Abrir personalização</Button>
        </div>
      ) : model === 'day' ? (
        <div className="grid min-w-0 items-start gap-5 lg:grid-cols-3">
          <section className="min-w-0 space-y-5 lg:col-span-2" aria-label="Conteúdo principal do dia">
            <h3 className="sr-only">Principal</h3>
            {renderArea('main')}
          </section>
          <aside className="min-w-0 space-y-4 border-t border-slate-200 pt-4 lg:border-l lg:border-t-0 lg:pl-5 lg:pt-0 dark:border-slate-800" aria-label="Contexto e rotina do dia">
            <h3 className="sr-only">Lateral</h3>
            {renderArea('side')}
          </aside>
        </div>
      ) : model === 'trends' ? (
        <div className="min-w-0 space-y-5">
          <div className="grid min-w-0 items-start gap-4 lg:grid-cols-3">
            <section className="min-w-0 lg:col-span-2" aria-label="Gráfico em destaque">
              <h3 className="sr-only">Gráfico principal</h3>
              <div className="space-y-4">{renderArea('main')}</div>
            </section>
            <aside className="min-w-0" aria-label="Resumo e indicadores do período">
              <h3 className="sr-only">Resumo do período</h3>
              <div className="space-y-3">{renderArea('side')}</div>
            </aside>
          </div>
          <section aria-label="Outros históricos">
            <h3 className="sr-only">Histórico de sono e passos</h3>
            <div className="grid min-w-0 items-start gap-4 md:grid-cols-2">{renderArea('below')}</div>
          </section>
        </div>
      ) : model === 'hub3' ? (
        <section aria-label="Dashboard de saúde">
          <h3 className="sr-only">Painel Longevidade Hub 3.0</h3>
          <div data-hub3-grid className="hub3-bio-intelligence__grid min-w-0">{renderArea('main')}</div>
        </section>
      ) : (
        <section aria-label="Widgets do painel modular">
          <div className="grid min-w-0 items-start gap-4 sm:grid-cols-2">{renderArea('main')}</div>
        </section>
      )}
    </section>
  )
}
