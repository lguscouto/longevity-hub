import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { LongevityPanel } from './LongevityPanel'

describe('LongevityPanel — visualização gráfica Forma Viva 2.0', () => {
  it('renderiza os três anéis gráficos (Cronológica, PhenoAge, KDM) e rodapé de VO₂ máximo sem linguagem de rejuvenescimento', () => {
    const onRecalculate = vi.fn()
    render(
      <LongevityPanel
        chronologicalAge={38}
        latestRecord={{
          status: 'complete',
          pheno_age: 34.2,
          chronological_age: 38.0,
          age_delta: -3.8,
          calculated_at: '2026-09-15',
          biomarkers_used: ['glucose_mgdl', 'albumin_gdl'],
        }}
        latestKdmRecord={{
          status: 'complete',
          kdm_age: 36.4,
          chronological_age: 38.0,
          kdm_delta: -1.6,
          calculated_at: '2026-09-15',
          biomarkers_used: ['albumin', 'creatinine'],
        }}
        phenoHistory={[]}
        vo2Max={46.5}
        vo2MaxDate="2026-09-20"
        vo2MaxSource="Zepp"
        selectedDate="2026-10-03"
        todayDate="2026-10-03"
        onRecalculate={onRecalculate}
      />,
    )

    expect(screen.getByRole('img', { name: /Cronológica: 38 anos/i })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /PhenoAge: 34,2 anos/i })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /KDM: 36,4 anos/i })).toBeInTheDocument()
    expect(screen.getByText(/VO₂ máx\. 46,5 mL\/kg\/min/i)).toBeInTheDocument()
    expect(screen.queryByText(/rejuvenescimento/i)).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Calcular/i }))
    expect(screen.getByRole('dialog', { name: /Calcular PhenoAge/i })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Calcular com exames registrados/i }))
    expect(onRecalculate).toHaveBeenCalledWith({})
  })

  it('mostra ausência explícita e marcadores faltantes quando PhenoAge e KDM estão incompletos', () => {
    render(
      <LongevityPanel
        chronologicalAge={38}
        latestRecord={{ status: 'incomplete', missing: ['glucose_mgdl', 'hscrp_mgl'] }}
        latestKdmRecord={{ status: 'incomplete', missing_biomarkers: ['systolic_bp'] }}
        phenoHistory={[]}
        vo2Max={null}
        selectedDate="2026-10-03"
        todayDate="2026-10-03"
        onRecalculate={vi.fn()}
      />,
    )

    expect(screen.getByRole('img', { name: /PhenoAge: indisponível/i })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /KDM: indisponível/i })).toBeInTheDocument()
    expect(screen.getByText(/VO₂ máx\. sem registro/i)).toBeInTheDocument()
  })
})
