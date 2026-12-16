import { useEffect, useState } from 'react'
import { Check, Sparkles } from 'lucide-react'
import { requestJson } from '../../lib/api'
import { Button } from '../ui'

type CheckinSummary = {
  date_ref?: string
  energy_score?: number | null
  readiness_self_score?: number | null
  perceived_sleep_quality?: number | null
  mood_score?: number | null
  perceived_stress?: number | null
  soreness_score?: number | null
  tags?: string[]
}

const SCORE_ITEMS: Array<{ key: keyof CheckinSummary; label: string }> = [
  { key: 'readiness_self_score', label: 'Disposição' },
  { key: 'energy_score', label: 'Energia' },
  { key: 'perceived_sleep_quality', label: 'Sono' },
  { key: 'mood_score', label: 'Humor' },
  { key: 'perceived_stress', label: 'Estresse' },
  { key: 'soreness_score', label: 'Dores' },
]

const TAG_LABELS: Record<string, string> = {
  cafe_pos_14h: 'Café pós-14h',
  alcool: 'Álcool',
  sauna: 'Sauna',
  meditacao: 'Meditação',
  luz_matinal: 'Luz matinal',
  dor_cabeca: 'Dor de cabeça',
}

export function DailyCheckinStrip({
  selectedDate,
  refreshKey = 0,
  onOpen,
}: {
  selectedDate: string
  refreshKey?: number
  onOpen: () => void
}) {
  const [summary, setSummary] = useState<CheckinSummary | null>(null)

  useEffect(() => {
    let active = true
    requestJson<CheckinSummary>(`/api/checkins/${encodeURIComponent(selectedDate)}`)
      .then(data => {
        if (active) setSummary(data && typeof data === 'object' ? data : null)
      })
      .catch(() => {
        if (active) setSummary(null)
      })
    return () => { active = false }
  }, [selectedDate, refreshKey])

  const recordedScores = SCORE_ITEMS
    .map(item => {
      const value = summary?.[item.key]
      return typeof value === 'number' && Number.isFinite(value)
        ? { label: item.label, value }
        : null
    })
    .filter((entry): entry is { label: string; value: number } => entry !== null)

  const tags = Array.isArray(summary?.tags) ? summary.tags.filter(Boolean) : []
  const hasCheckin = recordedScores.length > 0 || tags.length > 0

  return (
    <section aria-label="Check-in" className={`fv-checkin-strip${hasCheckin ? ' is-recorded' : ''}`}>
      <div className="fv-checkin-main">
        <span className="fv-checkin-icon" aria-hidden="true">
          {hasCheckin ? <Check /> : <Sparkles />}
        </span>
        <div className="fv-checkin-copy">
          <div className="fv-checkin-title-row">
            <h3>Check-in diário</h3>
            <span className={`fv-checkin-status${hasCheckin ? ' is-done' : ''}`}>
              {hasCheckin ? 'Registrado' : '30s'}
            </span>
          </div>
          {hasCheckin ? (
            <ul className="fv-checkin-chips" aria-label="Percepções registradas no dia">
              {recordedScores.slice(0, 4).map(item => (
                <li key={item.label} className="fv-checkin-chip">
                  <span>{item.label}</span>
                  <strong>{item.value}/5</strong>
                </li>
              ))}
              {tags.slice(0, 2).map(tag => (
                <li key={tag} className="fv-checkin-chip is-tag">
                  {TAG_LABELS[tag] ?? tag}
                </li>
              ))}
            </ul>
          ) : (
            <p className="fv-checkin-prompt">
              Registre disposição, energia, sono percebido e fatores do dia para complementar os sinais objetivos.
            </p>
          )}
        </div>
      </div>

      <div className="fv-checkin-action">
        <Button variant="primary" size="sm" onClick={onOpen}>
          Registrar check-in
        </Button>
      </div>
    </section>
  )
}
