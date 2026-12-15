import React from 'react'
import { Activity, Award, Clock, Flame } from 'lucide-react'
import { WorkoutsSummary } from '../../types'

interface WorkoutSummaryCardsProps {
  summary: WorkoutsSummary
}

const formatDuration = (mins: number) => {
  const totalMinutes = Math.round(mins)
  const hours = Math.floor(totalMinutes / 60)
  const remainingMins = totalMinutes % 60
  if (hours > 0) {
    return `${hours}h ${remainingMins}m`
  }
  return `${remainingMins}m`
}

const formatVolume = (kg: number) => {
  if (kg >= 1000) {
    return `${(kg / 1000).toFixed(1)} t`
  }
  return `${Math.round(kg)} kg`
}

export const WorkoutSummaryCards: React.FC<WorkoutSummaryCardsProps> = ({ summary }) => {
  const total = summary.total_workouts ?? 0
  const hevy = summary.hevy_workouts ?? 0
  const zepp = summary.zepp_workouts ?? 0
  const showsSourceSplit = hevy > 0 && zepp > 0 && hevy + zepp === total
  const cards = [
    { tone: 'sessions', title: 'Total de sessões', value: total, icon: Activity, note: <><span data-workout-source="Hevy">{hevy} Hevy</span> · <span data-workout-source="Zepp">{zepp} Zepp</span></> },
    { tone: 'volume', title: 'Volume total de força', value: formatVolume(summary.total_volume_kg ?? 0), icon: Award,
      note: (summary.total_sets ?? 0) > 0 ? `${summary.total_sets} séries · ${summary.total_reps ?? 0} reps` : 'Sem séries registradas' },
    { tone: 'duration', title: 'Tempo em treino', value: formatDuration(summary.total_duration_min ?? 0), icon: Clock,
      note: `Média de ${total > 0 ? Math.round((summary.total_duration_min ?? 0) / total) : 0} min por sessão` },
    { tone: 'energy', title: 'Calorias gastas', value: `${(summary.total_calories ?? 0).toLocaleString('pt-BR')} kcal`, icon: Flame,
      note: (summary.avg_hr ?? 0) > 0 ? `FC média ${Math.round(summary.avg_hr)} bpm` : null },
  ]

  return (
    <div className="bio-workout-summary">
      {cards.map(({ tone, title, value, icon: Icon, note }) => (
        <article key={tone} className="bio-workout-kpi" data-workout-tone={tone}>
          <h4><Icon aria-hidden="true" /> {title}</h4>
          <strong>{value}</strong>
          {note && <p>{note}</p>}
          {tone === 'sessions' && showsSourceSplit && (
            <div className="bio-workout-source-bar" aria-hidden="true">
              <span data-workout-source="Hevy" style={{ flexGrow: hevy }} />
              <span data-workout-source="Zepp" style={{ flexGrow: zepp }} />
            </div>
          )}
        </article>
      ))}
    </div>
  )
}
