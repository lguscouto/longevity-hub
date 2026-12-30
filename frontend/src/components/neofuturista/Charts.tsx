import { useState } from 'react'
import {
  Bar,
  BarChart,
  LineChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Scatter,
  ScatterChart,
} from 'recharts'
import { Button } from '../ui'
import {
  activityGroups,
  colors,
  duration,
  formatDate,
  monday,
  muscles,
  number,
  performance,
  shift,
  title,
  totalMinutes,
  type Session,
} from './data'

type Selection = { rows: Session[]; select: (item: Session) => void }
type Slice = { name: string; value: number; fill: string }
function Ring({
  items,
  active,
  choose,
  center,
}: {
  items: Slice[]
  active?: string
  choose?: (name: string) => void
  center: string
}) {
  const total = items.reduce((sum, item) => sum + item.value, 0)
  const current = items.find((item) => item.name === active)
  if (!total) return <p>Sem volume registrado</p>
  let cursor = 0
  const segments = items
    .filter((item) => item.value > 0)
    .map((item) => {
      const start = cursor
      cursor += (item.value / total) * 100
      return { item, start, end: cursor }
    })
  return (
    <>
      <div className="nf-ring">
        <div
          className="nf-wheel"
          role="img"
          aria-label={items
            .map(
              (item) =>
                item.name + ' ' + number((item.value / total) * 100) + '%',
            )
            .join(', ')}
          style={{
            background:
              'conic-gradient(' +
              segments
                .map(
                  ({ start, end, item }) =>
                    item.fill + ' ' + start + '% ' + end + '%',
                )
                .join(',') +
              ')',
          }}
          onClick={(event) => {
            const bounds = event.currentTarget.getBoundingClientRect()
            const x = event.clientX - bounds.left - bounds.width / 2
            const y = event.clientY - bounds.top - bounds.height / 2
            const angle = ((Math.atan2(x, -y) / (2 * Math.PI) + 1) % 1) * 100
            const segment = segments.find(
              ({ start, end }) => angle >= start && angle < end,
            )
            if (segment) choose?.(segment.item.name)
          }}
        />
        <b>
          {current ? (
            <span>
              {current.name}
              <strong>{number((current.value / total) * 100)}%</strong>
              {current.value} séries
            </span>
          ) : (
            center
          )}
        </b>
      </div>
      <div className="nf-ring-rows">
        {items.map((item) => (
          <Button
            key={item.name}
            className="nf-list"
            aria-pressed={active === item.name}
            onClick={() => choose?.(item.name ?? '')}
            disabled={!choose}
          >
            <span className="nf-ring-label">
              <i style={{ background: item.fill }} />
              {item.name}
            </span>
            <span>
              {choose ? item.value + ' séries' : duration(item.value)} ·{' '}
              {number((item.value / total) * 100)}%
            </span>
          </Button>
        ))}
      </div>
    </>
  )
}
function Heatmap({ today, all }: { today: string; all: Session[] }) {
  const counts = new Map<string, number>()
  for (const s of all)
    counts.set(s.workout_date, (counts.get(s.workout_date) ?? 0) + 1)
  const start = shift(today, -364)
  const first = monday(start)
  const days = Array.from({ length: 371 }, (_, i) => shift(first, i))
  return (
    <article className="nf-card">
      <h2>Consistência anual</h2>
      <small>
        {formatDate(start)} — {formatDate(today)} ·{' '}
        {days.filter((d) => d >= start && d <= today && counts.has(d)).length}{' '}
        dias ativos
      </small>
      <div className="nf-heat">
        {days.map((d) => {
          const count = counts.get(d) ?? 0
          return (
            <span
              key={d}
              title={
                formatDate(d, { dateStyle: 'medium' }) +
                ' · ' +
                count +
                ' atividades'
              }
              style={{
                visibility: d < start || d > today ? 'hidden' : 'visible',
                opacity: count ? Math.min(1, 0.4 + count * 0.2) : 0.13,
                background: count ? '#ff7847' : 'currentColor',
              }}
            />
          )
        })}
      </div>
    </article>
  )
}
export function Statistics({
  rows,
  all,
  start,
  today,
  select,
}: Selection & { all: Session[]; start: string; today: string }) {
  const groups = activityGroups(rows)
  const total = totalMinutes(rows)
  const weeks = new Map<string, Record<string, number | string>>()
  for (let d = monday(start); d <= today; d = shift(d, 7))
    weeks.set(d, { date: formatDate(d) })
  for (const s of rows) {
    const week = weeks.get(monday(s.workout_date))!
    week[s.category] = Number(week[s.category] ?? 0) + s.duration_min
  }
  const heart = rows.filter((s) => s.zepp_heart_zones?.zones?.length === 5)
  const zones = Array.from({ length: 5 }, (_, i) =>
    heart.reduce((sum, s) => sum + s.zepp_heart_zones!.zones[i].seconds, 0),
  )
  const seconds = zones.reduce((a, b) => a + b, 0)
  return (
    <>
      <div className="nf-between nf-summary">
        <strong>
          {rows.length ? duration(total) + ' de treino' : 'Sem atividades'}
        </strong>
        {rows.length > 0 && (
          <strong className="nf-activity-count">
            {rows.length} {rows.length === 1 ? 'atividade' : 'atividades'}
          </strong>
        )}
        <span>{new Set(rows.map((s) => s.workout_date)).size} dias ativos</span>
      </div>
      <div className="nf-stats">
        <article className="nf-card">
          <h2>Volume semanal</h2>
          <strong>{rows.length ? duration(total) : '—'}</strong>
          <small>Tempo por modalidade · minutos</small>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={[...weeks.values()]}>
              <XAxis dataKey="date" minTickGap={28} />
              <YAxis width={40} />
              <Tooltip formatter={(n) => duration(Number(n))} />
              {groups.map((g) => (
                <Bar
                  key={g.name}
                  dataKey={g.name}
                  stackId="total"
                  fill={g.fill}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </article>
        <article className="nf-card">
          <h2>Duração média por sessão</h2>
          <strong>{rows.length ? duration(total / rows.length) : '—'}</strong>
          {groups.map((g) => (
            <div className="nf-entry nf-between" key={g.name}>
              {g.name}
              <b>{duration(g.minutes / g.count)}</b>
            </div>
          ))}
        </article>
        <article className="nf-card">
          <h2>Distribuição do volume</h2>
          <small>Participação no tempo treinado</small>
          <Ring
            items={groups.map((g) => ({ ...g, value: g.minutes }))}
            center={duration(total)}
          />
        </article>
      </div>
      <div className="nf-pair">
        <article className="nf-card">
          <h2>Distribuição por zonas</h2>
          {seconds ? (
            <>
              <small>{heart.length} sessões com cinco zonas</small>
              {zones.map((value, i) => (
                <div
                  key={i}
                  className="nf-zone"
                  style={
                    {
                      '--zone': [
                        '#60b0cf',
                        '#68a3cc',
                        '#65bca5',
                        '#e5aa42',
                        '#f86543',
                      ][i],
                    } as React.CSSProperties
                  }
                >
                  <span>
                    Z{i + 1} ·{' '}
                    {
                      [
                        'Muito leve',
                        'Leve',
                        'Moderada',
                        'Intensa',
                        'Muito intensa',
                      ][i]
                    }
                  </span>
                  <progress
                    max={seconds}
                    value={value}
                    aria-label={'Zona ' + (i + 1)}
                  />
                  {number((100 * value) / seconds)}%
                </div>
              ))}
            </>
          ) : (
            <p>Sem distribuição por zona disponível.</p>
          )}
        </article>
        <article className="nf-card">
          <h2>Últimas atividades</h2>
          {rows.slice(0, 6).map((s) => (
            <Button key={s.id} className="nf-list" onClick={() => select(s)}>
              <b>
                {formatDate(s.workout_date)} · {title(s)}
              </b>
              <span>{duration(s.duration_min)}</span>
            </Button>
          ))}
        </article>
      </div>
      <Heatmap all={all} today={today} />
    </>
  )
}
function Performance({
  rows,
  category,
  select,
}: Selection & { category: string }) {
  const data = performance(rows, category)
  const pace = category === 'Corrida'
  const units = pace ? 'min/km' : 'km/h'
  const format = (v: number) =>
    pace
      ? Math.floor(Math.round(v * 60) / 60) +
        ':' +
        String(Math.round(v * 60) % 60).padStart(2, '0')
      : number(v)
  const hr = data.filter((d) => d.hr && d.hr > 0)
  if (!data.length) return null
  return (
    <>
      <h2>{category}</h2>
      <div className="nf-pair">
        <article className="nf-card">
          <h2>
            Tendência de {pace ? 'ritmo' : 'velocidade'} · {units}
          </h2>
          <small>
            {data.length >= 3
              ? 'Média móvel de 3 sessões'
              : 'Sessões registradas'}
          </small>
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={data}>
              <XAxis dataKey="date" />
              <YAxis tickFormatter={format} domain={['auto', 'auto']} />
              <Tooltip
                formatter={(value) => format(Number(value)) + ' ' + units}
              />
              <Line
                dataKey="value"
                name={pace ? 'Ritmo' : 'Velocidade'}
                stroke="none"
                dot={{ r: 4, fill: colors[0], stroke: colors[0] }}
                isAnimationActive={false}
              />
              <Line
                dataKey="average"
                name="Média móvel"
                stroke="currentColor"
                strokeWidth={1.8}
                type="monotone"
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
          <details>
            <summary>Ver sessões</summary>
            {data.map((d) => (
              <Button
                key={d.session.id}
                onClick={() => select(d.session)}
                className="nf-list"
              >
                {d.date} · {title(d.session)}
                <span>
                  {format(d.value)} {units}
                </span>
              </Button>
            ))}
          </details>
        </article>
        <article className="nf-card">
          <h2>Eficiência aeróbica</h2>
          <small>
            Frequência cardíaca média e {pace ? 'ritmo' : 'velocidade'} por
            sessão
          </small>
          {hr.length ? (
            <ResponsiveContainer width="100%" height={250}>
              <ScatterChart>
                <XAxis
                  dataKey="hr"
                  type="number"
                  name="FC média"
                  unit=" bpm"
                  domain={['auto', 'auto']}
                />
                <YAxis
                  dataKey="value"
                  type="number"
                  name={units}
                  tickFormatter={format}
                  domain={['auto', 'auto']}
                />
                <Tooltip
                  formatter={(v, n) =>
                    n === units ? format(Number(v)) : String(v)
                  }
                />
                <Scatter
                  data={hr}
                  fill={pace ? colors[0] : colors[1]}
                  onClick={(p) => select(p.payload.session)}
                  isAnimationActive={false}
                />
              </ScatterChart>
            </ResponsiveContainer>
          ) : (
            <p>Sem frequência cardíaca nas sessões compatíveis.</p>
          )}
        </article>
      </div>
    </>
  )
}
export function Evolution({ rows, select }: Selection) {
  const [active, setActive] = useState('')
  const groups = muscles(rows)
  const current = groups.find((g) => g.name === active) ?? groups[0]
  const series = current
    ? Object.entries(current.history)
        .reverse()
        .map(([d, count]) => ({ date: formatDate(d), count }))
    : []
  return (
    <>
      <article className="nf-card nf-history">
        <h2>Histórico de séries</h2>
        <small>
          {groups.reduce((n, g) => n + g.count, 0)} séries · {groups.length}{' '}
          grupos
        </small>
        <div className="nf-muscle-summary">
          <Ring
            items={groups.map((g, i) => ({
              name: g.name,
              value: g.count,
              fill: colors[i % colors.length],
            }))}
            active={current?.name}
            choose={setActive}
            center={groups.reduce((n, g) => n + g.count, 0) + ' séries'}
          />
        </div>
        {current ? (
          <details>
            <summary>Histórico de {current.name}</summary>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={series}>
                <XAxis dataKey="date" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar
                  name="Séries"
                  dataKey="count"
                  fill={colors[0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </details>
        ) : (
          <p>Sem séries registradas.</p>
        )}
      </article>
      {['Corrida', 'Ciclismo'].map((category) => (
        <Performance
          key={category}
          rows={rows}
          category={category}
          select={select}
        />
      ))}
      {!rows.some(
        (s) =>
          ['Corrida', 'Ciclismo'].includes(s.category) &&
          s.duration_min > 0 &&
          s.distance_km > 0,
      ) && <p>Sem corrida ou ciclismo com distância e duração registradas.</p>}
    </>
  )
}
