import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import React from 'react';
import { PhysicalAssessmentsView } from './PhysicalAssessmentsView';

// Global fetch mock
const mockFetch = vi.fn();
(globalThis as any).fetch = mockFetch;

const mockAssessments = [
  {
    id: 'ass-1',
    assessment_date: '2026-07-28',
    title: 'Avaliação Inicial',
    weight_kg: 78.5,
    body_fat_percentage: 16.5,
    waist_cm: 82.0,
    created_at: '2026-07-28T10:00:00Z',
    updated_at: '2026-07-28T10:00:00Z',
    photos: [
      {
        id: 'photo-1',
        assessment_id: 'ass-1',
        angle: 'front',
        body_state: 'relaxed',
        stored_filename: 'photo-1.jpg',
        relative_path: 'data/physical_assessments/ass-1/photo-1.jpg',
        mime_type: 'image/jpeg',
        file_size: 102400,
        sha256: 'abc123hash',
        display_order: 0,
        created_at: '2026-07-28T10:00:00Z',
        content_url: '/api/physical-assessments/ass-1/photos/photo-1/content',
      },
    ],
  },
];

describe('PhysicalAssessmentsView', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockFetch.mockImplementation(async (url: string) => {
      if (typeof url === 'string' && url.includes('/timeline')) {
        return {
          ok: true,
          json: async () => ({
            target_weight_kg: null,
            points: [],
            summary: {
              latest_weight_kg: null,
              weight_delta: null,
              latest_body_fat_pct: null,
              body_fat_delta: null,
              latest_lean_mass_kg: null,
              lean_mass_delta: null,
              total_points: 0,
              assessment_count: 0,
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => mockAssessments,
      };
    });
  });

  it('renders history view with assessments list', async () => {
    render(<PhysicalAssessmentsView />);

    expect(screen.getByText(/Carregando avaliações físicas/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    expect(screen.getByText('78,5 kg')).toBeInTheDocument();
    expect(screen.getByText('Gordura corporal')).toBeInTheDocument();
    expect(screen.getByText('16,5%')).toBeInTheDocument();

    const downloadLink = screen.getByRole('link', { name: /Baixar fotos da avaliação/i });
    expect(downloadLink).toBeInTheDocument();
    expect(downloadLink).toHaveAttribute('href', '/api/physical-assessments/ass-1/photos/download');
  });

  it('switches to create view when clicking Nova Avaliação button', async () => {
    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    const createBtn = screen.getByRole('button', { name: /Nova Avaliação/i });
    fireEvent.click(createBtn);

    expect(screen.getByText(/Dados Principais da Avaliação/i)).toBeInTheDocument();
    expect(screen.getByText(/Data da Avaliação/i)).toBeInTheDocument();
    expect(screen.getByText(/Salvar Avaliação Física/i)).toBeInTheDocument();
  });

  it('switches to compare view and renders comparison mode', async () => {
    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    const compareBtn = screen.getByRole('button', { name: /Comparar Períodos/i });
    fireEvent.click(compareBtn);

    expect(screen.getByText(/Seleção de Períodos para Comparação/i)).toBeInTheDocument();
    expect(screen.getByText(/Avaliação Anterior \(Baseline\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Avaliação Atual \(Evolução\)/i)).toBeInTheDocument();
  });

  it('opens edit modal and submits updated assessment metrics', async () => {
    mockFetch.mockImplementation(async (url: string, opts?: any) => {
      if (typeof url === 'string' && url.includes('/timeline')) {
        return {
          ok: true,
          json: async () => ({ target_weight_kg: null, points: [], summary: {} }),
        };
      }
      if (opts?.method === 'PATCH') {
        return {
          ok: true,
          json: async () => ({
            ...mockAssessments[0],
            weight_kg: 79.0,
          }),
        };
      }
      return {
        ok: true,
        json: async () => mockAssessments,
      };
    });

    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    const editBtn = screen.getByTitle('Editar avaliação');
    fireEvent.click(editBtn);

    expect(screen.getByText('Editar avaliação física')).toBeInTheDocument();

    const weightInput = screen.getByPlaceholderText('Ex: 78.5');
    expect(weightInput).toHaveValue(78.5);

    fireEvent.change(weightInput, { target: { value: '79.0' } });

    const saveBtn = screen.getByRole('button', { name: /Salvar Alterações/i });
    fireEvent.click(saveBtn);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(
        '/api/physical-assessments/ass-1',
        expect.objectContaining({
          method: 'PATCH',
          body: expect.stringContaining('"weight_kg":79'),
        })
      );
    });

    await waitFor(() => {
      expect(screen.queryByText('Editar avaliação física')).not.toBeInTheDocument();
      expect(screen.getByText('79 kg')).toBeInTheDocument();
    });
  });

  it('renders dedicated notes & bioimpedance section in details view with expand/collapse', async () => {
    const assessmentWithLongNotes = {
      ...mockAssessments[0],
      notes: 'Bioimpedância Fitdays (30/08/2026):\n- Peso: 89.6 kg\n- Gordura: 27.9%\n- Massa Muscular: 61.3 kg\n- Água: 51.9%\n- Taxa Muscular: 68.3%\n- Massa Livre: 64.6 kg\n- Gordura Visceral: 11.0\n- Massa Óssea: 3.3 kg',
    };

    mockFetch.mockImplementation(async (url: string) => {
      if (typeof url === 'string' && url.includes('/timeline')) {
        return {
          ok: true,
          json: async () => ({ target_weight_kg: null, points: [], summary: {} }),
        };
      }
      return {
        ok: true,
        json: async () => [assessmentWithLongNotes],
      };
    });

    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    const detailsBtn = screen.getByRole('button', { name: /Ver Detalhes/i });
    fireEvent.click(detailsBtn);

    await waitFor(() => {
      expect(screen.getByText('Anotações e bioimpedância')).toBeInTheDocument();
    });

    expect(screen.getByText(/Bioimpedância Fitdays/)).toBeInTheDocument();

    const expandBtn = screen.getByRole('button', { name: /Ver tudo/i });
    expect(expandBtn).toBeInTheDocument();

    fireEvent.click(expandBtn);
    expect(screen.getByRole('button', { name: /Recolher/i })).toBeInTheDocument();
  });

  it('navigates through 5 wizard steps forward and backward, verifying review summary', async () => {
    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    // Enter create mode
    fireEvent.click(screen.getByRole('button', { name: /Nova Avaliação/i }));

    // Step 1: Dados Básicos
    expect(screen.getByText(/Dados Principais da Avaliação/i)).toBeInTheDocument();
    const weightInput = screen.getByLabelText(/Peso \(kg\)/i);
    fireEvent.change(weightInput, { target: { value: '82.5' } });

    // Advance to Step 2: Medidas
    fireEvent.click(screen.getByRole('button', { name: /Próxima Etapa/i }));
    expect(screen.getByText(/Medidas corporais e circunferências/i)).toBeInTheDocument();
    const waistInput = screen.getByLabelText(/Cintura \(cm\)/i);
    fireEvent.change(waistInput, { target: { value: '84.0' } });

    // Advance to Step 3: Composição
    fireEvent.click(screen.getByRole('button', { name: /Próxima Etapa/i }));
    expect(screen.getByText(/Composição corporal e percentual de gordura/i)).toBeInTheDocument();
    const bodyFatInput = screen.getByLabelText(/Gordura Corporal \(%\)/i);
    fireEvent.change(bodyFatInput, { target: { value: '17.2' } });

    // Advance to Step 4: Fotos
    fireEvent.click(screen.getByRole('button', { name: /Próxima Etapa/i }));
    expect(screen.getByText(/Fotografias Corporais/i)).toBeInTheDocument();

    // Advance to Step 5: Revisão
    fireEvent.click(screen.getByRole('button', { name: /Próxima Etapa/i }));
    expect(screen.getByText(/Resumo para Conferência/i)).toBeInTheDocument();
    expect(screen.getByText('82.5 kg')).toBeInTheDocument();
    expect(screen.getByText(/Cintura: 84/i)).toBeInTheDocument();

    // Step back to Step 4
    fireEvent.click(screen.getByRole('button', { name: /Etapa Anterior/i }));
    expect(screen.getByText(/Fotografias Corporais/i)).toBeInTheDocument();
  });

  it('restores draft from localStorage and allows discarding it', async () => {
    localStorage.setItem(
      'longevidade_physical_assessment_draft',
      JSON.stringify({
        formDate: '2026-10-01',
        formTitle: 'Rascunho de Teste',
        formWeight: '80.0',
        formBodyFat: '15.0',
        formWaist: '81.0',
        formAbdomen: '',
        formHip: '',
        formNotes: 'Notas salvas no rascunho',
      })
    );

    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Nova Avaliação/i }));

    // Draft notification should appear
    expect(screen.getByText(/Rascunho de avaliação anterior recuperado automaticamente/i)).toBeInTheDocument();
    expect(screen.getByDisplayValue('Rascunho de Teste')).toBeInTheDocument();
    expect(screen.getByDisplayValue('80.0')).toBeInTheDocument();

    // Discard draft
    const discardBtn = screen.getByRole('button', { name: /Descartar rascunho/i });
    fireEvent.click(discardBtn);

    expect(screen.queryByText(/Rascunho de avaliação anterior recuperado automaticamente/i)).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue('Rascunho de Teste')).not.toBeInTheDocument();
  });

  it('confirms assessment deletion via accessible ConfirmDialog', async () => {
    mockFetch.mockImplementation(async (url: string, opts?: any) => {
      if (typeof url === 'string' && url.includes('/timeline')) {
        return {
          ok: true,
          json: async () => ({ target_weight_kg: null, points: [], summary: {} }),
        };
      }
      if (opts?.method === 'DELETE') {
        return {
          ok: true,
          json: async () => ({ status: 'deleted' }),
        };
      }
      return {
        ok: true,
        json: async () => mockAssessments,
      };
    });

    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('Avaliação Inicial')).toBeInTheDocument();
    });

    const deleteBtn = screen.getByTitle('Excluir avaliação');
    fireEvent.click(deleteBtn);

    // Confirm dialog should open
    await waitFor(() => {
      expect(screen.getByRole('alertdialog')).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Excluir avaliação?' })).toBeInTheDocument();
    });

    const dialog = screen.getByRole('alertdialog');
    const confirmBtn = within(dialog).getByRole('button', { name: 'Excluir avaliação' });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(
        '/api/physical-assessments/ass-1',
        expect.objectContaining({ method: 'DELETE' })
      );
    });
  });

  it('switches to Relatório Científico mode and navigates between all 3 scientific tabs', async () => {
    const threeAssessments = [
      {
        ...mockAssessments[0],
        id: 'ass-3',
        assessment_date: '2026-10-15',
        title: '15.10.2026',
        weight_kg: 80.2,
        body_fat_percentage: 21.0,
      },
      {
        ...mockAssessments[0],
        id: 'ass-2',
        assessment_date: '2026-10-08',
        title: '08.10.2026',
        weight_kg: 79.4,
        body_fat_percentage: 22.4,
      },
      {
        ...mockAssessments[0],
        id: 'ass-1',
        assessment_date: '2026-10-01',
        title: '01.10.2026',
        weight_kg: 80.0,
        body_fat_percentage: 22.0,
      },
    ];

    const mockReport = {
      athlete: {
        height_cm: 175.0,
        profile_height_cm: 175.0,
        height_assumed: false,
        chronological_age: 34,
        target_weight_kg: 76.0,
        target_body_fat_pct: 14.0,
      },
      assessments: [
        {
          id: 'ass-1',
          assessment_date: '2026-10-01',
          title: '01.10.2026',
          weight_kg: 80.0,
          body_fat_percentage: 22.0,
          waist_cm: 85.0,
          metrics: {
            weight_kg: 80.0,
            body_fat_percentage: 22.0,
            fat_mass_kg: 17.6,
            ffm_calc_kg: 62.4,
            muscle_mass_kg: 58.4,
            skeletal_muscle_kg: 32.8,
            skeletal_muscle_pct: 41.0,
            tbw_liters: 42.8,
            body_water_pct: 53.5,
            dry_lean_mass_kg: 18.7,
            ffm_hydration_pct: 68.59,
            ffmi: 20.38,
            ffmi_normalized: 20.68,
            fmi: 5.75,
            mfr: 3.32,
            waist_cm: 85.0,
            whtr: 0.486,
            bmr_kcal: 1680,
            segmental: { trunk: { fat_pct: 45.0, muscle_kg: 8.5 } },
          },
          photos: [mockAssessments[0].photos[0]],
        },
        {
          id: 'ass-2',
          assessment_date: '2026-10-08',
          title: '08.10.2026',
          weight_kg: 79.4,
          body_fat_percentage: 22.4,
          waist_cm: 83.5,
          metrics: {
            weight_kg: 79.4,
            body_fat_percentage: 22.4,
            fat_mass_kg: 17.79,
            ffm_calc_kg: 61.61,
            muscle_mass_kg: 57.6,
            skeletal_muscle_kg: 32.16,
            skeletal_muscle_pct: 40.5,
            tbw_liters: 41.92,
            body_water_pct: 52.8,
            dry_lean_mass_kg: 18.74,
            ffm_hydration_pct: 68.04,
            ffmi: 20.12,
            ffmi_normalized: 20.42,
            fmi: 5.81,
            mfr: 3.24,
            waist_cm: 83.5,
            whtr: 0.477,
            bmr_kcal: 1665,
            segmental: {},
          },
          photos: [],
        },
        {
          id: 'ass-3',
          assessment_date: '2026-10-15',
          title: '15.10.2026',
          weight_kg: 80.2,
          body_fat_percentage: 21.0,
          metrics: {
            weight_kg: 80.2,
            body_fat_percentage: 21.0,
            fat_mass_kg: 16.84,
            ffm_calc_kg: 63.36,
            muscle_mass_kg: 59.5,
            skeletal_muscle_kg: 33.68,
            skeletal_muscle_pct: 42.0,
            tbw_liters: 43.63,
            body_water_pct: 54.4,
            dry_lean_mass_kg: 18.74,
            ffm_hydration_pct: 68.86,
            ffmi: 20.69,
            ffmi_normalized: 20.99,
            fmi: 5.5,
            mfr: 3.53,
            bmr_kcal: 1705,
            segmental: { trunk: { fat_pct: 44.2, muscle_kg: 8.7 } },
          },
          photos: [mockAssessments[0].photos[0]],
        },
      ],
      step_deltas: [
        { from_id: 'ass-1', to_id: 'ass-2', from_date: '2026-10-01', to_date: '2026-10-08', deltas: { tbw_liters: -0.88 } },
        { from_id: 'ass-2', to_id: 'ass-3', from_date: '2026-10-08', to_date: '2026-10-15', deltas: { tbw_liters: 1.71 } },
      ],
      total_deltas: {
        fat_mass_kg: -0.76,
        ffm_calc_kg: 0.96,
        skeletal_muscle_kg: 0.88,
        tbw_liters: 0.83,
        dry_lean_mass_kg: 0.04,
      },
      thermodynamics: {
        days: 14,
        fm_energy_kcal: -7174,
        ffm_energy_kcal: 1728,
        net_energy_kcal: -5446,
        daily_net_kcal: -389,
      },
      macro_context: null,
      intervals_context: {
        steps: [
          {
            label: '01/10 – 08/10',
            start_date: '2026-10-01',
            end_date: '2026-10-08',
            avg_steps: 8500,
            avg_sleep_minutes: 330,
            workouts_count: 4,
            workout_duration_min: 180,
            total_volume_kg: 12000,
            total_sets: 40,
            total_reps: 400,
            total_calories: 1400,
          },
        ],
        overall: {
          start_date: '2026-10-01',
          end_date: '2026-10-15',
          workouts_count: 4,
          workout_duration_min: 180,
          total_volume_kg: 12000,
          total_sets: 40,
          total_reps: 400,
          total_calories: 1400,
        },
      },
      verdict: {
        status: 'recomposition',
        headline: 'Melhora Clara — Recomposição Corporal Positiva',
        summary: 'Massa gorda reduziu -0.76 kg enquanto massa livre de gordura subiu +0.96 kg.',
        hydration_artifact_detected: true,
        hydration_explanation: 'Queda de água corporal em 08/10/2026 elevou a impedância temporariamente.',
      },
      goal_projection: {
        target_body_fat_pct: 14.0,
        target_weight_kg: 76.0,
        current_ffm_kg: 63.36,
        current_fat_mass_kg: 16.84,
        weight_at_target_bf_keeping_ffm: 73.67,
        fat_to_lose_keeping_ffm: 6.53,
        ffm_needed_at_target_weight: 65.36,
        ffm_to_gain_for_target_weight: 2.0,
      },
      pose_triptychs: [
        {
          angle: 'front',
          body_state: 'relaxed',
          title: 'Frente - Relaxado',
          anatomical_focus: 'Contorno abdominal e vasto lateral.',
          technical_observation: 'Evolução de contorno observada.',
          slots: [
            { assessment_id: 'ass-1', assessment_date: '2026-10-01', photo: mockAssessments[0].photos[0] },
            { assessment_id: 'ass-2', assessment_date: '2026-10-08', photo: null },
            { assessment_id: 'ass-3', assessment_date: '2026-10-15', photo: mockAssessments[0].photos[0] },
          ],
        },
      ],
    };

    mockFetch.mockImplementation(async (url: string) => {
      if (typeof url === 'string' && url.includes('/scientific-report')) {
        return { ok: true, json: async () => mockReport };
      }
      if (typeof url === 'string' && url.includes('/timeline')) {
        return { ok: true, json: async () => ({ target_weight_kg: null, points: [], summary: {} }) };
      }
      return { ok: true, json: async () => threeAssessments };
    });

    render(<PhysicalAssessmentsView />);

    await waitFor(() => {
      expect(screen.getByText('15.10.2026')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Relatório Científico/i }));

    await waitFor(() => {
      expect(screen.getByText(/Melhora Clara — Recomposição Corporal Positiva/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/Queda de água corporal em 08\/10\/2026/i)).toBeInTheDocument();
    expect(screen.getByText('Frente - Relaxado')).toBeInTheDocument();
    expect(screen.getByText('Pose não capturada')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Baixar Painel Tríptico \(JPG\)/i })).toBeInTheDocument();

    // Alterna para Aba 2: Física da BIA
    fireEvent.click(screen.getByRole('button', { name: /Física da BIA/i }));
    expect(screen.getByText(/Princípio Físico \(Z = R \+ jXc\)/i)).toBeInTheDocument();

    // Alterna para Aba 3: Termodinâmica & Segmentar
    fireEvent.click(screen.getByRole('button', { name: /Termodinâmica & Segmentar/i }));
    expect(screen.getByText(/Termodinâmica Tecidual \(Wishnofsky \/ Hall/i)).toBeInTheDocument();
    expect(screen.getByText(/Projeção Matemática de Meta/i)).toBeInTheDocument();
  });
});


