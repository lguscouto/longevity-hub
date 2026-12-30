import { useEffect, useState } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  Watch,
  Cloud,
  Dumbbell,
  Orbit,
  ChartLine,
} from 'lucide-react'
import { Button } from '../ui'
import { requestJson } from '../../lib/api'
import {
  asDate,
  color,
  dateKey,
  duration,
  formatDate,
  monday,
  sessions,
  shift,
  title,
  type Session,
  type Sync,
} from './data'

export function Calendar({
  today,
  select,
}: {
  today: string
  select: (session: Session) => void
}) {
  const [cursor, setCursor] = useState(today)
  const [weekly, setWeekly] = useState(false)
  const [rows, setRows] = useState<Session[]>()
  const [failed, setFailed] = useState(false)
  const first = cursor.slice(0, 7) + '-01'
  const next = asDate(first)
  next.setUTCMonth(next.getUTCMonth() + 1)
  const start = monday(weekly ? cursor : first)
  const end = weekly
    ? shift(start, 6)
    : shift(monday(shift(dateKey(next), -1)), 6)
  useEffect(() => {
    const controller = new AbortController()
    setRows(undefined)
    setFailed(false)
    sessions(start, end, controller.signal)
      .then(setRows)
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [start, end])
  const days = []
  for (let day = start; day <= end; day = shift(day, 1)) days.push(day)
  const move = (n: number) =>
    setCursor(
      weekly
        ? shift(cursor, n * 7)
        : n === 1
          ? dateKey(next)
          : shift(first, -1),
    )
  return (
    <article className="nf-card">
      <div className="nf-between">
        <div className="nf-row">
          <Button aria-label="Anterior" onClick={() => move(-1)}>
            <ChevronLeft size={18} />
          </Button>
          <h2>
            {weekly
              ? formatDate(start) +
                ' – ' +
                formatDate(end, { dateStyle: 'medium' })
              : formatDate(first, { month: 'long', year: 'numeric' })}
          </h2>
          <Button aria-label="Próximo" onClick={() => move(1)}>
            <ChevronRight size={18} />
          </Button>
        </div>
        <div className="nf-row">
          <Button onClick={() => setCursor(today)}>Hoje</Button>
          <Button aria-pressed={!weekly} onClick={() => setWeekly(false)}>
            Mês
          </Button>
          <Button aria-pressed={weekly} onClick={() => setWeekly(true)}>
            Semana
          </Button>
        </div>
      </div>
      {failed ? (
        <p role="alert">Calendário indisponível</p>
      ) : !rows ? (
        <p>Carregando…</p>
      ) : (
        <>
          {!rows.length && <p>Sem treinos no período</p>}
          <div className="nf-calendar">
            {days.map((day) => (
              <div
                key={day}
                className="nf-day"
                data-outside={!weekly && day.slice(0, 7) !== first}
              >
                <b aria-current={day === today ? 'date' : undefined}>
                  {formatDate(day, { weekday: 'short', day: 'numeric' })}
                </b>
                {rows
                  .filter((s) => s.workout_date === day)
                  .reverse()
                  .map((s) => (
                    <Button
                      key={s.id}
                      className="nf-event"
                      style={
                        { '--accent': color(s.category) } as React.CSSProperties
                      }
                      onClick={() => select(s)}
                    >
                      <span className="nf-event-info">
                        <small>{s.category}</small>
                        <b>{title(s)}</b>
                        <small>
                          {s.workout_time || '—'} · {duration(s.duration_min)}
                        </small>
                      </span>
                    </Button>
                  ))}
              </div>
            ))}
          </div>
        </>
      )}
    </article>
  )
}
const labels: Record<string, string> = {
  success: 'Concluída',
  ok: 'Concluída',
  partial: 'Parcial',
  error: 'Falhou',
  running: 'Em andamento',
  no_new_data: 'Sem novos dados',
  lock_busy: 'Sistema ocupado',
  interrupted: 'Interrompida',
}
export function Integrations({
  navigate,
}: {
  navigate: (tab: string) => void
}) {
  const [sync, setSync] = useState<Sync>()
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    requestJson<Sync>('/api/sync/status?details=true', {
      signal: controller.signal,
      cache: 'no-store',
    })
      .then(setSync)
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [])
  return (
    <article className="nf-card">
      <div className="nf-links">
        <div>
          {(
            [
              ['zepp', 'Zepp', Watch],
              ['google_health', 'Google Health', Cloud],
              ['hevy', 'Hevy', Dumbbell],
            ] as const
          ).map(([key, name, Icon]) => {
            const source = sync?.sources?.[key]
            return (
              <div className="nf-source" key={key}>
                <Icon size={24} />
                <div>
                  <b>{name}</b>
                  <p>
                    {failed
                      ? 'Indisponível'
                      : !sync
                        ? 'Consultando…'
                        : (labels[source?.status ?? ''] ??
                          source?.status ??
                          'Sem status registrado')}
                  </p>
                  <small>
                    Último sucesso ·{' '}
                    {source?.last_success
                      ? new Date(source.last_success).toLocaleString('pt-BR')
                      : 'Sem registro'}
                  </small>
                </div>
              </div>
            )
          })}
        </div>
        <div className="nf-source">
          <Orbit />
          Longevidade Hub
        </div>
        <div className="nf-source">
          <ChartLine />
          Análises esportivas
        </div>
      </div>
      <div className="nf-row">
        <Button onClick={() => navigate('integrations')}>
          Gerenciar integrações
        </Button>
        <Button onClick={() => navigate('system')}>Configurações</Button>
      </div>
    </article>
  )
}
