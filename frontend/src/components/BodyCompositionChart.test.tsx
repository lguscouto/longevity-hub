import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import React from 'react';
import { BodyCompositionChart, TimelineData } from './BodyCompositionChart';

import { PersonalTrainerComposition } from './personalTrainer/PersonalTrainerComposition';
import { AssessmentHistory } from './physicalAssessments/AssessmentHistory';

// Global fetch mock
const mockFetch = vi.fn();
(globalThis as any).fetch = mockFetch;

const mockTimelineData: TimelineData = {
  target_weight_kg: 75.0,
  points: [
    {
      date: '2026-05-01',
      weight_kg: 82.0,
      body_fat_pct: 20.0,
      lean_mass_kg: 65.6,
      fat_mass_kg: 16.4,
      source: 'Zepp',
      is_physical_assessment: false,
      assessment_id: null,
      assessment_title: null,
      photo_count: 0,
      waist_cm: null,
      abdomen_cm: null,
      hip_cm: null,
    },
    {
      date: '2026-06-01',
      weight_kg: 80.0,
      body_fat_pct: 18.5,
      lean_mass_kg: 65.2,
      fat_mass_kg: 14.8,
      source: 'GoogleHealth',
      is_physical_assessment: false,
      assessment_id: null,
      assessment_title: null,
      photo_count: 0,
      waist_cm: null,
      abdomen_cm: null,
      hip_cm: null,
    },
    {
      date: '2026-07-01',
      weight_kg: 78.5,
      body_fat_pct: 16.5,
      lean_mass_kg: 65.55,
      fat_mass_kg: 12.95,
      source: 'Avaliação Física',
      is_physical_assessment: true,
      assessment_id: 'ass-xyz',
      assessment_title: 'Avaliação Trimestral',
      photo_count: 3,
      waist_cm: 81.0,
      abdomen_cm: 83.0,
      hip_cm: 98.0,
    },
  ],
  summary: {
    latest_weight_kg: 78.5,
    weight_delta: -3.5,
    latest_body_fat_pct: 16.5,
    body_fat_delta: -3.5,
    latest_lean_mass_kg: 65.55,
    lean_mass_delta: -0.05,
    total_points: 3,
    assessment_count: 1,
  },
};

describe('BodyCompositionChart', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-07-05T12:00:00Z'));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it.each(['Personal', 'Avaliações'])('C08 mantém a lacuna e as duas escalas em %s', async view => {
    mockFetch.mockResolvedValueOnce({ ok: true, json: async () => ({
      ...mockTimelineData,
      points: mockTimelineData.points.map((point, i) => i === 1 ? { ...point, body_fat_pct: null } : point),
    }) });
    render(view === 'Personal'
      ? <PersonalTrainerComposition assessments={[]} />
      : <AssessmentHistory assessments={[]} chartRefreshKey={0} onSelectAssessment={vi.fn()} onOpenCreate={vi.fn()}
          onOpenEdit={vi.fn()} onDeleteAssessment={vi.fn()} />);
    expect(await screen.findByRole('group', { name: 'Peso (kg) · 3 de 3 registros' })).toBeVisible();
    expect(screen.getByRole('group', { name: 'Gordura (%) · 2 de 3 registros' })).toBeVisible();
    expect(screen.getByText(/lacunas indicam/)).toBeVisible();
  });

  it('renders loading state and then chart with KPIs', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockTimelineData,
    });

    render(<BodyCompositionChart />);

    expect(screen.getByText(/Carregando evolução da composição corporal/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Evolução da Composição Corporal')).toBeInTheDocument();
    });

    // Check KPI values
    expect(screen.getByText('78.5 kg')).toBeInTheDocument();
    expect(screen.getByText('-3.5 kg')).toBeInTheDocument();
    expect(screen.getByText('16.5%')).toBeInTheDocument();
    expect(screen.getByText('-3.5%')).toBeInTheDocument();
    expect(screen.getByText('65.55 kg')).toBeInTheDocument();
    expect(screen.getByText('Meta:')).toBeInTheDocument();
    expect(screen.getByText('75 kg')).toBeInTheDocument();
  });

  it('switches between view modes (tabs)', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockTimelineData,
    });

    render(<BodyCompositionChart />);

    await waitFor(() => {
      expect(screen.getByText('Evolução da Composição Corporal')).toBeInTheDocument();
    });

    // Switch to Massa Magra vs Gorda
    const compTab = screen.getByRole('button', { name: /Massa Magra vs. Gorda/i });
    fireEvent.click(compTab);
    expect(compTab.className).toContain('bg-cyan-800');

    // Switch to Medidas (cm)
    const measurementsTab = screen.getByRole('button', { name: /Medidas \(cm\)/i });
    fireEvent.click(measurementsTab);
    expect(measurementsTab.className).toContain('bg-purple-600');

    // Switch back to Peso & % Gordura
    const weightTab = screen.getByRole('button', { name: /Peso & % Gordura/i });
    fireEvent.click(weightTab);
    expect(weightTab.className).toContain('bg-emerald-700');
  });

  it('switches time range filters', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockTimelineData,
    });

    render(<BodyCompositionChart />);

    await waitFor(() => {
      expect(screen.getByText('Evolução da Composição Corporal')).toBeInTheDocument();
    });

    const range1M = screen.getByRole('radio', { name: /1M/i });
    fireEvent.click(range1M);
    expect(range1M.className).toContain('bg-slate-800');

    const rangeAll = screen.getByRole('radio', { name: /todo o histórico|tudo/i });
    fireEvent.click(rangeAll);
    expect(rangeAll.className).toContain('bg-slate-800');
  });

  it('renders nothing when there are 0 points', async () => {
    mockFetch.mockResolvedValueOnce({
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
    });

    const { container } = render(<BodyCompositionChart />);

    await waitFor(() => {
      expect(screen.queryByText(/Carregando evolução/i)).not.toBeInTheDocument();
    });

    expect(container.firstChild).toBeNull();
  });
});
