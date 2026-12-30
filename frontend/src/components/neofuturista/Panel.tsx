import { useEffect, useState, useRef, useMemo, lazy, Suspense } from 'react'
import {
  ArrowLeft,
  CalendarDays,
  ChartNoAxesCombined,
  ChartColumn,
  Orbit,
  LayoutGrid,
  Cable,
  Moon,
  HeartPulse,
  Zap,
  Sun,
  X,
  UserRound,
} from 'lucide-react'
import { Button, Select } from '../ui'
import { DASHBOARD_OPTIONS, type DashboardModel } from '../dashboard/preferences'
import {
  duration,
  formatDate,
  number,
  sessions,
  startDate,
  periods,
  overview,
  shift,
  title,
  muscles,
  type Profile,
  type Session,
} from './data'
import { LineChart, Line, ResponsiveContainer, Tooltip, YAxis } from 'recharts'
import { Statistics, Evolution } from './Charts'
import { Calendar, Integrations } from './Schedule'
import '@fontsource-variable/inter/wght.css'
import '@fontsource-variable/source-serif-4/wght.css'
import './panel.css'

const Anatomy = lazy(() => import('./Anatomy'))
const Connections = lazy(() => import('./Connections'))
const sections = [
  ['Visão geral', LayoutGrid],
  ['Estatísticas de treino', ChartColumn],
  ['Conexões de treino', Orbit],
  ['Evolução esportiva', ChartNoAxesCombined],
  ['Calendário de treinos', CalendarDays],
  ['Integrações', Cable],
] as const
type History = Awaited<ReturnType<typeof overview>>
function Indicator({
  label,
  icon: Icon,
  accent,
  value,
  progress,
  points,
  unit,
}: {
  label: string
  icon: typeof Moon
  accent: string
  value: string
  progress?: number | null
  points: { date_ref: string; value: number | null }[]
  unit: string
}) {
  const latest = points.filter((p) => p.value != null).slice(-1)[0]
  return (
    <article
      className="nf-card nf-indicator"
      style={{ '--accent': accent } as React.CSSProperties}
    >
      <div className="nf-row">
        <div
          className="nf-gauge"
          style={{
            background:
              'conic-gradient(var(--accent) ' +
              Math.min(100, Math.max(0, progress ?? 0)) +
              '%,var(--line) 0)',
          }}
        >
          <Icon size={21} />
        </div>
        <div>
          <small>{label}</small>
          <strong>{value}</strong>
        </div>
      </div>
      <div className="nf-spark">
        {latest ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={points}
              margin={{ left: 5, right: 5, top: 8, bottom: 5 }}
            >
              <YAxis hide domain={['dataMin - 1', 'dataMax + 1']} />
              <Tooltip
                labelFormatter={(d) => String(d)}
                formatter={(n) => [
                  unit === 'min'
                    ? duration(Number(n))
                    : number(Number(n)) + ' ' + unit,
                  label,
                ]}
                labelStyle={{ color: '#222' }}
              />
              <Line
                type="monotone"
                dataKey="value"
                stroke="currentColor"
                strokeWidth={1.6}
                dot={points.length < 5 ? { r: 3 } : false}
                activeDot={{ r: 4, fill: accent }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <small>Sem histórico</small>
        )}
      </div>
      <small className="nf-stamp">
        {latest
          ? 'Último registro · ' + formatDate(latest.date_ref)
          : 'Sem registro'}
      </small>
    </article>
  )
}
function Overview({
  profile,
  today,
  rows,
  history,
}: {
  profile: Profile
  today: string
  rows: Session[]
  history?: History
}) {
  const [day, sleep, ready, load] = history ?? []
  const steps = day?.indicators?.steps
  const goal = steps?.reference?.value
  const minutes = day?.indicators?.sleep_minutes?.value
  const current = load?.find((m) => m.date_ref === today)
  const daily = current?.training_load_daily
  const recent = useMemo(
    () => muscles(rows.filter((s) => s.workout_date >= shift(today, -6))),
    [rows, today],
  )
  const count = rows.filter((s) => s.workout_date === today).length
  const percent =
    goal && steps?.value != null ? Math.round((steps.value / goal) * 100) : null
  return (
    <>
      <section className="nf-banner">
        <div className="nf-row">
          {profile.avatar_url ? (
            <img src={profile.avatar_url} alt="" />
          ) : (
            <UserRound size={30} />
          )}
          <div>
            <small>
              {formatDate(today, {
                weekday: 'long',
                day: 'numeric',
                month: 'long',
                year: 'numeric',
              })}
            </small>
            <h1>Olá{profile.name ? ', ' + profile.name.split(' ')[0] : ''}.</h1>
          </div>
        </div>
        <div className="nf-today">
          <small>Rotina de hoje</small>
          <b>
            {count} {count === 1 ? 'treino' : 'treinos'}
          </b>
        </div>
      </section>
      <section className="nf-card nf-routine">
        <div className="nf-progress-value">
          <small>Meta diária</small>
          <strong>{percent == null ? '—' : percent + '%'}</strong>
        </div>
        <div>
          <div className="nf-between">
            <span>Passos</span>
            <span>
              {steps?.value != null
                ? number(steps.value)
                : 'Passos indisponíveis'}
              {goal ? ' / ' + number(goal) : ''}
            </span>
          </div>
          {percent !== null ? (
            <progress
              aria-label="Meta de passos"
              value={Math.min(100, percent)}
              max={100}
            />
          ) : (
            <small>
              {goal
                ? 'Aguardando registro de passos'
                : 'Meta de passos indisponível'}
            </small>
          )}
        </div>
      </section>
      <div className="nf-overview">
        <div className="nf-stack">
          <Indicator
            label="Sono"
            icon={Moon}
            value={minutes == null ? 'Sem dados' : duration(minutes)}
            progress={day?.indicators?.sleep_minutes?.score}
            points={
              sleep?.points.map((p) => ({ ...p, value: p.observed_value })) ??
              []
            }
            unit="min"
            accent="#8cc8cb"
          />
          <Indicator
            label="Prontidão"
            icon={HeartPulse}
            value={day?.score == null ? 'Sem dados' : number(day.score) + '%'}
            progress={day?.score}
            points={ready?.points ?? []}
            unit="%"
            accent="#b0c476"
          />
          <Indicator
            label="Carga de treino"
            icon={Zap}
            value={daily == null ? 'Sem dados' : number(daily)}
            progress={
              daily != null && current?.training_load_optimal_max
                ? (100 * daily) / current.training_load_optimal_max
                : null
            }
            points={
              load
                ?.map((m) => ({
                  date_ref: m.date_ref,
                  value: m.training_load_daily,
                }))
                .sort((a, b) => a.date_ref.localeCompare(b.date_ref)) ?? []
            }
            unit=""
            accent="#ab7cf5"
          />
        </div>
        <Suspense fallback={<p>Carregando mapa…</p>}>
          <Anatomy groups={recent} />
        </Suspense>
      </div>
    </>
  )
}
function Details({ item, close }: { item: Session; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      onCancel={close}
      aria-label="Detalhes do treino"
      className="nf-card nf-detail"
    >
      <div className="nf-between">
        <small>
          {item.category}
          {item.source ? ' · ' + item.source : ''}
        </small>
        <Button aria-label="Fechar" onClick={close}>
          <X size={18} />
        </Button>
      </div>
      <h2>{title(item)}</h2>
      <p>
        {formatDate(item.workout_date, { dateStyle: 'long' })} ·{' '}
        {item.workout_time || 'Horário indisponível'}
      </p>
      <div className="nf-detail-summary">
        <div>
          <strong>{duration(item.duration_min)}</strong>
          <small>Duração</small>
        </div>
        {item.distance_km > 0 && (
          <div>
            <strong>{number(item.distance_km)} km</strong>
            <small>Distância</small>
          </div>
        )}
      </div>
      {item.zepp_heart_zones?.zones.length === 5 && (
        <div className="nf-detail-zones">
          {item.zepp_heart_zones.zones.map((zone) => (
            <span
              key={zone.zone_number}
              title={zone.zone_label + ' · ' + number(zone.percent) + '%'}
              style={{ width: zone.percent + '%' }}
            />
          ))}
        </div>
      )}
      {item.avg_hr != null && <p>FC média · {item.avg_hr} bpm</p>}
      {item.calories > 0 && <p>{number(item.calories)} kcal</p>}
      {item.volume_kg != null && <p>Volume · {number(item.volume_kg)} kg</p>}
      {item.exercises.length > 0 && (
        <h2>Exercícios · {item.exercises.length}</h2>
      )}
      {item.exercises.map((ex, i) => (
        <div key={i} className="nf-entry">
          <b>{ex.title}</b>
          <small>{ex.muscle}</small>
          {ex.sets.map((set, j) => (
            <p key={j}>
              {j + 1} · {set.reps} rep. × {number(set.weight_kg)} kg
            </p>
          ))}
        </div>
      ))}
    </dialog>
  )
}
export default function Panel({
  profile,
  today,
  navigate,
  onModelChange,
}: {
  profile: Profile
  today: string
  navigate: (tab: string) => void
  onModelChange: (model: DashboardModel) => void
}) {
  const [page, setPage] = useState(0)
  const [period, setPeriod] = useState(2)
  const [selected, select] = useState<Session | null>(null)
  const [light, setLight] = useState(
    () => !document.documentElement.classList.contains('dark'),
  )
  const [all, setAll] = useState<Session[]>()
  const [history, setHistory] = useState<History>()
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setError('')
    sessions(startDate(today, 3), today, controller.signal)
      .then(setAll)
      .catch(() => {
        if (!controller.signal.aborted) setError('Falha ao carregar treinos.')
      })
    overview(today, controller.signal)
      .then(setHistory)
      .catch(() => {
        if (!controller.signal.aborted)
          setError('Falha ao carregar indicadores diários.')
      })
    return () => controller.abort()
  }, [today])
  const start = startDate(today, period)
  const rows = useMemo(
    () => all?.filter((s) => s.workout_date >= start) ?? [],
    [all, start],
  )
  return (
    <div className={'nf ' + (light ? 'nf-light' : '')}>
      <header className="nf-between">
        <div className="nf-row">
          <Orbit size={26} />
          <Select aria-label="Modelo" value="neofuturista"
            onChange={event => onModelChange(event.target.value as DashboardModel)}>
            {Object.entries(DASHBOARD_OPTIONS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
          <small>Painel do atleta</small>
        </div>
        <div className="nf-row">
          <Button aria-label="Alternar tema" onClick={() => setLight(!light)}>
            {light ? <Moon size={17} /> : <Sun size={17} />}
          </Button>
          <Button onClick={() => navigate('overview')}>
            <ArrowLeft size={16} /> Hub
          </Button>
        </div>
      </header>
      <div className="nf-shell">
        <nav aria-label="Painel do atleta">
          {sections.map(([name, Icon], index) => (
            <Button
              key={name}
              aria-label={name}
              title={name}
              aria-current={page === index ? 'page' : undefined}
              onClick={() => {
                setPage(index)
                window.scrollTo(0, 0)
              }}
            >
              <Icon size={21} />
            </Button>
          ))}
        </nav>
        <main>
          {error && <p role="alert">{error}</p>}
          {page !== 0 && (
            <div className="nf-between nf-heading">
              <h1>{sections[page][0]}</h1>
              {page < 4 && (
                <Select
                  aria-label="Período"
                  value={period}
                  onChange={(event) => setPeriod(Number(event.target.value))}
                >
                  {periods.map((label, i) => (
                    <option value={i} key={label}>
                      {label}
                    </option>
                  ))}
                </Select>
              )}
            </div>
          )}
          {page === 5 ? (
            <Integrations navigate={navigate} />
          ) : page === 4 ? (
            <Calendar today={today} select={select} />
          ) : !all ? (
            <p role="status">
              {error ? 'Treinos indisponíveis' : 'Carregando treinos…'}
            </p>
          ) : page === 0 ? (
            <Overview
              profile={profile}
              today={today}
              rows={all}
              history={history}
            />
          ) : (
            <>
              <small>
                {formatDate(start)} —{' '}
                {formatDate(today, { dateStyle: 'medium' })} · {rows.length}{' '}
                atividades
              </small>
              {page === 1 ? (
                <Statistics
                  rows={rows}
                  all={all}
                  start={start}
                  today={today}
                  select={select}
                />
              ) : page === 2 ? (
                <Suspense fallback={<p>Carregando conexões…</p>}>
                  <Connections rows={rows} select={select} />
                </Suspense>
              ) : (
                <Evolution rows={rows} select={select} />
              )}
            </>
          )}
        </main>
      </div>
      {selected && <Details item={selected} close={() => select(null)} />}
    </div>
  )
}
