import React from 'react'
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { WorkoutSessionCard } from './WorkoutSessionCard'

describe('WorkoutSessionCard (Zepp Fases A e B)', () => {
  it('renderiza zonas de FC, musculação estruturada PT-BR e resumo corrigido', () => {
    const workout = {
      id: 'w-zepp-52',
      title: 'Treino Força',
      source: 'Zepp',
      workout_date: '2026-11-20',
      workout_time: '18:00',
      duration_min: 45,
      calories: 280,
      distance_km: 0,
      training_effect: 32,
      category: 'Treino Força',
      activity_type: 'Treino Força',
    }
    const details = {
      ...workout,
      zepp_summary: {
        anaerobic_training_effect: 2.4,
        average_pace_s_per_km: 350,
        exercise_load: 85,
      },
      zepp_heart_zones: {
        total_seconds: 600,
        zone_count: 6,
        zones: [
          { zone_index: 1, zone_number: 0, zone_label: 'Abaixo de Z1', lower_bpm: 0, upper_bpm: 109, seconds: 100, percent: 16.7 },
          { zone_index: 2, zone_number: 1, zone_label: 'Zona 1', lower_bpm: 109, upper_bpm: 139, seconds: 200, percent: 33.3 },
          { zone_index: 3, zone_number: 2, zone_label: 'Zona 2', lower_bpm: 139, upper_bpm: 158, seconds: 300, percent: 50.0 },
        ],
      },
      zepp_strength: {
        total_sets: 3,
        total_reps: 30,
        total_volume_kg: 1200,
        rest_seconds: 120,
        exercise_groups: [
          {
            action_code: 6,
            action_name_pt: 'Supino Reto',
            muscle_group: 'chest',
            muscle_group_pt: 'Peitoral',
            sets: 3,
            total_reps: 30,
            volume_kg: 1200,
            max_weight_kg: 50,
          },
        ],
        sets: [
          {
            set_index: 1,
            action_code: 6,
            action_name_pt: 'Supino Reto',
            muscle_group: 'chest',
            muscle_group_pt: 'Peitoral',
            reps: 10,
            weight_value: 40,
            weight_unit: 'kg',
            weight_kg: 40,
            avg_hr: 128,
          },
        ],
      },
    }

    render(
      <WorkoutSessionCard
        workout={workout as any}
        isExpanded
        details={details as any}
        isLoadingDetails={false}
        onToggleExpand={vi.fn()}
        onOpenExerciseMedia={vi.fn()}
      />
    )

    expect(screen.getByRole('img', { name: 'Distribuição por zonas de frequência cardíaca' })).toBeInTheDocument()
    expect(screen.getByText('Zona 2')).toBeInTheDocument()
    expect(screen.getByText('50.0%')).toBeInTheDocument()
    expect(screen.getByText('Musculação Estruturada (Zepp)')).toBeInTheDocument()
    expect(screen.getByText('Supino Reto')).toBeInTheDocument()
    expect(screen.getByText('Peitoral')).toBeInTheDocument()
    expect(screen.getByText('5:50 /km')).toBeInTheDocument()
    expect(screen.getByText('2.4')).toBeInTheDocument()
  })

  it('exibe Carga, Séries e TE no card fechado de musculação Zepp e alinha TE aeróbico/anaeróbico expandido', () => {
    const workout = {
      id: 'w-zepp-closed',
      title: 'Treino Força',
      source: 'Zepp',
      workout_date: '2026-11-24',
      workout_time: '18:30',
      duration_min: 48,
      calories: 310,
      distance_km: 0,
      training_effect: 34,
      volume_kg: 5880,
      sets_count: 12,
      reps_count: 140,
      category: 'Treino Força',
      activity_type: 'Treino Força',
      zepp_summary: {
        aerobic_training_effect: 3.4,
        anaerobic_training_effect: 2.1,
      },
    }

    render(
      <WorkoutSessionCard
        workout={workout as any}
        isExpanded={false}
        details={workout as any}
        isLoadingDetails={false}
        onToggleExpand={vi.fn()}
        onOpenExerciseMedia={vi.fn()}
      />
    )

    expect(screen.getByText('Volume')).toBeInTheDocument()
    expect(screen.getByText('5.9 t')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    expect(screen.getByText('3.4')).toBeInTheDocument()
    expect(screen.getByText('310 kcal')).toBeInTheDocument()

    render(
      <WorkoutSessionCard
        workout={workout as any}
        isExpanded
        details={workout as any}
        isLoadingDetails={false}
        onToggleExpand={vi.fn()}
        onOpenExerciseMedia={vi.fn()}
      />
    )
    const additional = within(screen.getByRole('region', { name: 'Detalhes adicionais do treino Zepp' }))
    expect(additional.getByText('Efeito aeróbico')).toBeInTheDocument()
    expect(additional.getByText('Efeito anaeróbico')).toBeInTheDocument()
    expect(additional.getByText('2.1')).toBeInTheDocument()
  })
})
