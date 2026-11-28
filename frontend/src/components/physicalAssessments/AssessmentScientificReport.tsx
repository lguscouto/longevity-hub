import React, { useMemo, useState } from 'react';
import {
  Activity,
  AlertCircle,
  Camera,
  CheckCircle2,
  Download,
  Droplets,
  Flame,
  Maximize2,
  Microscope,
  RefreshCw,
  Scale,
  Sparkles,
  Target,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { Button, EmptyState, FormField, Select } from '../ui';
import {
  ANGLE_LABELS,
  BODY_STATE_LABELS,
  Photo,
  PhysicalAssessment,
  ScientificPointMetrics,
  ScientificReportAssessmentPoint,
  ScientificReportData,
} from './types';

interface AssessmentScientificReportProps {
  assessments: PhysicalAssessment[];
  reportIds: string[];
  setReportIds: (ids: string[]) => void;
  scientificReport: ScientificReportData | null;
  reportLoading: boolean;
  reportError: string | null;
  onRunScientificReport: (idsOverride?: string[]) => void;
  onOpenLightbox: (photo: Photo) => void;
}

type ScientificTab = 'composition' | 'bia' | 'thermo';

function formatDateBr(dateStr?: string | null): string {
  if (!dateStr) return '—';
  return new Date(dateStr.slice(0, 10) + 'T00:00:00').toLocaleDateString('pt-BR');
}

function formatSleepMinutes(mins?: number | null): string {
  if (mins === null || mins === undefined || mins <= 0) return '—';
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  return `${h}h${String(m).padStart(2, '0')}m`;
}

function formatDelta(val?: number | null, unit = '', digits = 2): string {
  if (val === null || val === undefined) return '—';
  const rounded = Number(val.toFixed(digits));
  const sign = rounded > 0 ? '+' : '';
  return `${sign}${rounded}${unit ? ` ${unit}` : ''}`;
}

function formatMetric(val?: number | null, unit = ''): string {
  if (val === null || val === undefined) return '—';
  return `${val}${unit ? ` ${unit}` : ''}`;
}

const SEGMENTAL_ROWS: { key: string; label: string }[] = [
  { key: 'left_arm', label: 'Braço Esquerdo' },
  { key: 'right_arm', label: 'Braço Direito' },
  { key: 'trunk', label: 'Tronco' },
  { key: 'left_leg', label: 'Perna Esquerda' },
  { key: 'right_leg', label: 'Perna Direita' },
];

export const AssessmentScientificReport: React.FC<AssessmentScientificReportProps> = ({
  assessments,
  reportIds,
  setReportIds,
  scientificReport,
  reportLoading,
  reportError,
  onRunScientificReport,
  onOpenLightbox,
}) => {
  const [activeTab, setActiveTab] = useState<ScientificTab>('composition');
  const [selectedAngle, setSelectedAngle] = useState<string>('all');

  const slot1Id = reportIds[0] || '';
  const slot2Id = reportIds[1] || '';
  const slot3Id = reportIds[2] || '';

  const updateSlot = (slotIdx: number, value: string) => {
    const next = [slot1Id, slot2Id, slot3Id];
    next[slotIdx] = value;
    const cleaned = Array.from(new Set(next.filter(Boolean)));
    setReportIds(next.filter((_, i) => i < 3 && (i < 2 || Boolean(next[i]))));
    if (cleaned.length >= 2) {
      onRunScientificReport(cleaned);
    }
  };

  const handleSelectLatestThree = () => {
    const ids = assessments.slice(0, Math.min(3, assessments.length)).map(a => a.id).reverse();
    setReportIds(ids);
    onRunScientificReport(ids);
  };

  const handleSelectSpreadThree = () => {
    if (assessments.length < 2) return;
    if (assessments.length === 2) {
      const ids = [assessments[1].id, assessments[0].id];
      setReportIds(ids);
      onRunScientificReport(ids);
      return;
    }
    const oldest = assessments[assessments.length - 1].id;
    const mid = assessments[Math.floor((assessments.length - 1) / 2)].id;
    const latest = assessments[0].id;
    const ids = Array.from(new Set([oldest, mid, latest]));
    setReportIds(ids);
    onRunScientificReport(ids);
  };

  const angleCounts = useMemo(() => {
    const counts: Record<string, number> = { all: 0 };
    if (!scientificReport) return counts;
    for (const item of scientificReport.pose_triptychs) {
      counts.all += 1;
      counts[item.angle] = (counts[item.angle] || 0) + 1;
    }
    return counts;
  }, [scientificReport]);

  const filteredTriptychs = useMemo(() => {
    if (!scientificReport) return [];
    if (selectedAngle === 'all') return scientificReport.pose_triptychs;
    return scientificReport.pose_triptychs.filter(t => t.angle === selectedAngle);
  }, [scientificReport, selectedAngle]);

  const activeIdsParam = useMemo(() => {
    if (!scientificReport) return '';
    return scientificReport.assessments.map(a => a.id).join(',');
  }, [scientificReport]);

  if (assessments.length < 2) {
    return (
      <EmptyState
        icon={Microscope}
        title="São necessárias pelo menos 2 avaliações"
        description="Cadastre ao menos duas avaliações físicas para liberar o comparativo técnico, cálculos científicos e trípticos fotográficos."
      />
    );
  }

  const points: ScientificReportAssessmentPoint[] = scientificReport?.assessments || [];
  const firstPt = points[0];
  const lastPt = points[points.length - 1];
  const totalDeltas = scientificReport?.total_deltas || {};

  const verdictColorMap: Record<string, string> = {
    recomposition: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
    improved: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
    hydration_noise: 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300',
    stable: 'border-cyan-500/30 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300',
    regressed: 'border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300',
  };

  const trajectoryBars: {
    label: string;
    key: keyof ScientificPointMetrics;
    unit: string;
    min: number;
    max: number;
    better: 'low' | 'high';
  }[] = [
    { label: 'Gordura Corporal (%)', key: 'body_fat_percentage', unit: '%', min: 12, max: 32, better: 'low' },
    { label: 'Massa Gorda (kg)', key: 'fat_mass_kg', unit: 'kg', min: 10, max: 26, better: 'low' },
    { label: 'Massa Muscular (kg)', key: 'muscle_mass_kg', unit: 'kg', min: 45, max: 65, better: 'high' },
    { label: 'M. Musc. Esquelética (%)', key: 'skeletal_muscle_pct', unit: '%', min: 35, max: 46, better: 'high' },
  ];

  const comparisonTableRows: {
    label: string;
    key: keyof ScientificPointMetrics;
    unit: string;
    deltaDigits?: number;
  }[] = [
    { label: 'Peso Total', key: 'weight_kg', unit: 'kg' },
    { label: 'Gordura Corporal', key: 'body_fat_percentage', unit: '%' },
    { label: 'Massa Gorda (FM)', key: 'fat_mass_kg', unit: 'kg' },
    { label: 'Massa Livre de Gordura (FFM)', key: 'ffm_calc_kg', unit: 'kg' },
    { label: 'Massa Muscular Total', key: 'muscle_mass_kg', unit: 'kg' },
    { label: 'M. Musc. Esquelética (SMM)', key: 'skeletal_muscle_kg', unit: 'kg' },
    { label: 'Água Corporal Total (TBW)', key: 'tbw_liters', unit: 'L' },
    { label: 'Massa Magra Seca (Prot.+Osso)', key: 'dry_lean_mass_kg', unit: 'kg' },
    { label: 'Gordura Subcutânea', key: 'subcutaneous_fat_pct', unit: '%' },
    { label: 'FFMI (kg/m²)', key: 'ffmi', unit: '' },
    { label: 'FFMI Normalizado (1.80 m)', key: 'ffmi_normalized', unit: '' },
    { label: 'FMI (kg/m²)', key: 'fmi', unit: '' },
    { label: 'Razão Músculo/Gordura (MFR)', key: 'mfr', unit: '' },
    { label: 'Cintura', key: 'waist_cm', unit: 'cm', deltaDigits: 1 },
    { label: 'Relação Cintura/Estatura (WHtR)', key: 'whtr', unit: '', deltaDigits: 3 },
    { label: 'TMB Fitdays', key: 'bmr_kcal', unit: 'kcal', deltaDigits: 0 },
  ];

  return (
    <div className="space-y-6">
      {/* 1. Painel de Seleção das 3 Coletas */}
      <div className="glass-panel p-6 rounded-surface-md border border-slate-200 dark:border-slate-800 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
          <div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Microscope className="h-5 w-5 text-cyan-600 dark:text-cyan-400" />
              Relatório Técnico-Científico &amp; Tríptico Visual
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Compare até 3 avaliações em ordem cronológica com partição corporal, física da BIA, termodinâmica e painéis fotográficos.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" variant="outline" size="sm" leftIcon={Sparkles} onClick={handleSelectLatestThree}>
              Últimas 3 Avaliações
            </Button>
            {assessments.length >= 3 && (
              <Button type="button" variant="outline" size="sm" onClick={handleSelectSpreadThree}>
                Início → Meio → Atual
              </Button>
            )}
            <Button
              type="button"
              variant="primary"
              size="sm"
              leftIcon={RefreshCw}
              loading={reportLoading}
              loadingText="Calculando..."
              onClick={() => onRunScientificReport()}
              disabled={reportIds.filter(Boolean).length < 2}
            >
              Atualizar Relatório
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            { idx: 0, label: 'Avaliação 1 (Baseline)', val: slot1Id, optional: false },
            { idx: 1, label: 'Avaliação 2 (Intermediária)', val: slot2Id, optional: false },
            { idx: 2, label: 'Avaliação 3 (Atual)', val: slot3Id, optional: true },
          ].map(slot => (
            <div
              key={slot.idx}
              className="p-3.5 rounded-surface-sm bg-slate-50/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800"
            >
              <FormField id={`report-slot-${slot.idx}`} label={slot.label}>
                <Select
                  id={`report-slot-${slot.idx}`}
                  value={slot.val}
                  onChange={e => updateSlot(slot.idx, e.target.value)}
                >
                  <option value="">{slot.optional ? 'Opcional (2 coletas)' : 'Selecione...'}</option>
                  {assessments.map(a => (
                    <option key={a.id} value={a.id}>
                      {formatDateBr(a.assessment_date)} — {a.title || 'Sem título'} ({a.weight_kg ? `${a.weight_kg} kg` : 'sem peso'})
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>
          ))}
        </div>

        {reportError && (
          <div
            role="alert"
            className="p-3 rounded-surface-sm border border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{reportError}</span>
          </div>
        )}
      </div>

      {reportLoading && !scientificReport && (
        <div className="glass-panel p-10 rounded-surface-md border border-slate-200 dark:border-slate-800 text-center text-slate-500 dark:text-slate-400 flex flex-col items-center gap-3">
          <RefreshCw className="h-7 w-7 animate-spin text-cyan-500" />
          <p className="text-sm">Processando cálculos científicos e alinhando trípticos...</p>
        </div>
      )}

      {scientificReport && points.length >= 2 && (
        <>
          {/* 2. Veredito Executivo & Alerta Hídrico */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div
              className={`lg:col-span-2 p-5 rounded-surface-md border flex flex-col justify-between gap-3 ${
                verdictColorMap[scientificReport.verdict.status] || verdictColorMap.stable
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  Veredito Técnico — Houve Melhora ou Piora?
                </span>
                <span className="px-2.5 py-0.5 rounded-pill text-xs font-semibold bg-white/80 dark:bg-slate-900/80 text-slate-800 dark:text-slate-100 border border-slate-200 dark:border-slate-700">
                  {scientificReport.thermodynamics.days} dias ({formatDateBr(firstPt.assessment_date)} → {formatDateBr(lastPt.assessment_date)})
                </span>
              </div>
              <div>
                <h4 className="text-lg font-bold text-slate-900 dark:text-white">
                  {scientificReport.verdict.headline}
                </h4>
                <p className="text-sm text-slate-700 dark:text-slate-200 mt-1 leading-relaxed">
                  {scientificReport.verdict.summary}
                </p>
              </div>
            </div>

            <div className="p-5 rounded-surface-md border border-slate-200 dark:border-slate-800 bg-white/70 dark:bg-slate-900/70 flex flex-col justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                <Droplets className="h-4 w-4 shrink-0" />
                Diagnóstico de Impedância (BIA)
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                {scientificReport.verdict.hydration_artifact_detected && scientificReport.verdict.hydration_explanation
                  ? scientificReport.verdict.hydration_explanation
                  : 'Não houve inversão hídrica relevante nos intervalos intermediários; as leituras de bioimpedância acompanharam de forma consistente a evolução estrutural.'}
              </p>
              <div className="text-xs text-slate-500 dark:text-slate-400 pt-1 border-t border-slate-200 dark:border-slate-800">
                Estatura base: <strong className="text-slate-800 dark:text-slate-200">{scientificReport.athlete.height_cm} cm</strong>
                {scientificReport.athlete.height_assumed ? ' (padrão estimado)' : ''}
              </div>
            </div>
          </div>

          {/* 3. Painel Científico Interativo em 3 Abas */}
          <div className="glass-panel p-6 rounded-surface-md border border-slate-200 dark:border-slate-800 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
              <div>
                <h4 className="text-base font-bold text-slate-900 dark:text-white">
                  Painel de Cálculos Científicos
                </h4>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Fracionamento compartimental, índices antropométricos, física de impedância e balanço energético.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 bg-slate-100 dark:bg-slate-900 p-1 rounded-surface-sm border border-slate-200 dark:border-slate-800">
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  leftIcon={Scale}
                  onClick={() => setActiveTab('composition')}
                  className={
                    activeTab === 'composition'
                      ? '!bg-cyan-600 hover:!bg-cyan-500 !text-white shadow-xs'
                      : ''
                  }
                >
                  Composição &amp; Índices
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  leftIcon={Droplets}
                  onClick={() => setActiveTab('bia')}
                  className={
                    activeTab === 'bia'
                      ? '!bg-cyan-600 hover:!bg-cyan-500 !text-white shadow-xs'
                      : ''
                  }
                >
                  Física da BIA
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  leftIcon={Flame}
                  onClick={() => setActiveTab('thermo')}
                  className={
                    activeTab === 'thermo'
                      ? '!bg-cyan-600 hover:!bg-cyan-500 !text-white shadow-xs'
                      : ''
                  }
                >
                  Termodinâmica &amp; Segmentar
                </Button>
              </div>
            </div>

            {/* ABA 1: COMPOSIÇÃO & ÍNDICES */}
            {activeTab === 'composition' && (
              <div className="space-y-5">
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                  <div className="p-3.5 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800">
                    <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                      <span>Massa Gorda (FM)</span>
                      <TrendingDown className="h-3.5 w-3.5 text-emerald-500" />
                    </div>
                    <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                      {formatMetric(lastPt.metrics.fat_mass_kg, 'kg')}
                    </div>
                    <div className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                      {formatDelta(totalDeltas.fat_mass_kg, 'kg')} no período
                    </div>
                  </div>

                  <div className="p-3.5 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800">
                    <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                      <span>Massa Livre de Gordura</span>
                      <TrendingUp className="h-3.5 w-3.5 text-cyan-500" />
                    </div>
                    <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                      {formatMetric(lastPt.metrics.ffm_calc_kg, 'kg')}
                    </div>
                    <div className="text-xs font-semibold text-cyan-600 dark:text-cyan-400">
                      {formatDelta(totalDeltas.ffm_calc_kg, 'kg')} no período
                    </div>
                  </div>

                  <div className="p-3.5 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800">
                    <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                      <span>M. Musc. Esquelética</span>
                      <Activity className="h-3.5 w-3.5 text-emerald-500" />
                    </div>
                    <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                      {formatMetric(lastPt.metrics.skeletal_muscle_kg, 'kg')}
                    </div>
                    <div className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                      {formatDelta(totalDeltas.skeletal_muscle_kg, 'kg')} ({formatMetric(lastPt.metrics.skeletal_muscle_pct, '%')})
                    </div>
                  </div>

                  <div className="p-3.5 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800">
                    <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                      <span>FFMI / FMI (kg/m²)</span>
                      <Target className="h-3.5 w-3.5 text-violet-500" />
                    </div>
                    <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                      {formatMetric(lastPt.metrics.ffmi)} / {formatMetric(lastPt.metrics.fmi)}
                    </div>
                    <div className="text-xs font-semibold text-violet-600 dark:text-violet-400">
                      FFMI norm: {formatMetric(lastPt.metrics.ffmi_normalized)}
                    </div>
                  </div>
                </div>

                {/* Barras Comparativas */}
                <div className="p-4 rounded-surface-sm bg-slate-50/70 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      Trajetória Comparativa ({points.map(p => formatDateBr(p.assessment_date)).join(' → ')})
                    </span>
                    <span className="text-slate-500 dark:text-slate-400">
                      Azul: Baseline • Âmbar: Intermediária • Verde: Atual
                    </span>
                  </div>
                  <div className="space-y-2.5">
                    {trajectoryBars.map(bar => {
                      const vals = points.map(p => p.metrics[bar.key] as number | null | undefined);
                      if (vals.every(v => v === null || v === undefined)) return null;
                      const firstVal = vals[0];
                      const lastVal = vals[vals.length - 1];
                      const delta =
                        typeof firstVal === 'number' && typeof lastVal === 'number'
                          ? Number((lastVal - firstVal).toFixed(2))
                          : null;
                      const barColors = ['bg-cyan-500', 'bg-amber-500', 'bg-emerald-500', 'bg-violet-500'];
                      return (
                        <div key={bar.key} className="space-y-1 text-xs">
                          <div className="flex flex-wrap justify-between gap-2">
                            <span className="text-slate-600 dark:text-slate-300 font-medium">{bar.label}</span>
                            <span className="font-mono text-slate-800 dark:text-slate-200">
                              {vals.map(v => (typeof v === 'number' ? `${v}${bar.unit === '%' ? '%' : ''}` : '—')).join(' → ')}{' '}
                              {delta !== null && (
                                <strong
                                  className={
                                    (bar.better === 'low' && delta <= 0) || (bar.better === 'high' && delta >= 0)
                                      ? 'text-emerald-600 dark:text-emerald-400'
                                      : 'text-amber-600 dark:text-amber-400'
                                  }
                                >
                                  ({formatDelta(delta, bar.unit)})
                                </strong>
                              )}
                            </span>
                          </div>
                          <div className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${points.length}, minmax(0, 1fr))` }}>
                            {vals.map((v, i) => {
                              const pct =
                                typeof v === 'number'
                                  ? Math.max(12, Math.min(100, ((v - bar.min) / (bar.max - bar.min)) * 100))
                                  : 0;
                              const colorClass = i === points.length - 1 ? 'bg-emerald-500' : barColors[i] || 'bg-cyan-500';
                              return (
                                <div key={i} className="h-2 rounded-pill bg-slate-200 dark:bg-slate-800 overflow-hidden">
                                  <div className={`h-full rounded-pill ${colorClass}`} style={{ width: `${pct.toFixed(1)}%` }} />
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Tabela Científica Consolidada */}
                <div className="overflow-x-auto no-scrollbar">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 font-bold">
                        <th className="py-2 px-3">Indicador Científico</th>
                        {points.map((pt, i) => (
                          <th key={pt.id} className="py-2 px-3">
                            {formatDateBr(pt.assessment_date)} ({`A${i + 1}`})
                          </th>
                        ))}
                        <th className="py-2 px-3 text-right">Delta (A1 → A{points.length})</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                      {comparisonTableRows.map(row => {
                        const vals = points.map(p => p.metrics[row.key] as number | null | undefined);
                        if (vals.every(v => v === null || v === undefined)) return null;
                        const delta = totalDeltas[row.key as string];
                        return (
                          <tr key={row.key} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                            <td className="py-2 px-3 font-medium text-slate-700 dark:text-slate-300">{row.label}</td>
                            {vals.map((v, idx) => (
                              <td key={idx} className="py-2 px-3 font-mono text-slate-900 dark:text-slate-100">
                                {formatMetric(v, row.unit)}
                              </td>
                            ))}
                            <td className="py-2 px-3 text-right font-mono font-semibold text-slate-800 dark:text-slate-200">
                              {formatDelta(delta, row.unit, row.deltaDigits ?? 2)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* ABA 2: FÍSICA DA BIA & HIDRATAÇÃO */}
            {activeTab === 'bia' && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {points.map((pt, idx) => {
                    const stepDelta = idx > 0 ? scientificReport.step_deltas[idx - 1]?.deltas : null;
                    return (
                      <div
                        key={pt.id}
                        className="p-4 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 space-y-2 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900 dark:text-white">
                            A{idx + 1} • {formatDateBr(pt.assessment_date)}
                          </span>
                          {stepDelta?.tbw_liters !== null && stepDelta?.tbw_liters !== undefined && (
                            <span
                              className={`font-mono font-semibold ${
                                stepDelta.tbw_liters >= 0
                                  ? 'text-emerald-600 dark:text-emerald-400'
                                  : 'text-amber-600 dark:text-amber-400'
                              }`}
                            >
                              {formatDelta(stepDelta.tbw_liters, 'L')}
                            </span>
                          )}
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500 dark:text-slate-400">Água Corporal (TBW):</span>
                          <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                            {formatMetric(pt.metrics.tbw_liters, 'L')} ({formatMetric(pt.metrics.body_water_pct, '%')})
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500 dark:text-slate-400">Massa Seca (Prot.+Osso):</span>
                          <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                            {formatMetric(pt.metrics.dry_lean_mass_kg, 'kg')}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500 dark:text-slate-400">Hidratação da FFM:</span>
                          <span className="font-mono font-semibold text-cyan-600 dark:text-cyan-400">
                            {formatMetric(pt.metrics.ffm_hydration_pct, '%')}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div className="p-4 rounded-surface-sm bg-slate-50/70 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 space-y-2 text-xs leading-relaxed">
                  <div className="font-bold text-slate-900 dark:text-white">
                    Princípio Físico (Z = R + jXc) e Referência de Pace &amp; Rathbun (73.2%)
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">
                    Na bioimpedância elétrica, a água eletrolítica intra e extracelular é o meio condutor da corrente; o tecido adiposo funciona como isolante. Quando ocorre queda temporária de TBW (como após semanas de maior volume de treino com sono curto), a resistência (R) aumenta e o modelo da balança subestima a FFM, convertendo perda hídrica em falso ganho percentual de gordura — o que é desmascarado ao observar a estabilidade da Massa Magra Seca (Proteína + Osso).
                  </p>
                  <div className="flex flex-wrap justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400">
                    <span>
                      Variação acumulada de Massa Magra Seca:{' '}
                      <strong className="text-slate-900 dark:text-white font-mono">
                        {formatDelta(totalDeltas.dry_lean_mass_kg, 'kg')}
                      </strong>
                    </span>
                    <span>
                      Variação líquida de TBW:{' '}
                      <strong className="text-slate-900 dark:text-white font-mono">
                        {formatDelta(totalDeltas.tbw_liters, 'L')}
                      </strong>
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* ABA 3: TERMODINÂMICA, TREINO & SEGMENTAR */}
            {activeTab === 'thermo' && (
              <div className="space-y-5">
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {/* Balanço Termodinâmico */}
                  <div className="p-4 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
                    <div className="font-bold text-slate-900 dark:text-white">
                      Termodinâmica Tecidual (Wishnofsky / Hall — {scientificReport.thermodynamics.days} dias)
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 dark:text-slate-400">Energia de Massa Gorda (9.440 kcal/kg):</span>
                      <span className="font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                        {formatDelta(scientificReport.thermodynamics.fm_energy_kcal, 'kcal', 0)}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 dark:text-slate-400">Energia de FFM (1.800 kcal/kg):</span>
                      <span className="font-mono font-semibold text-cyan-600 dark:text-cyan-400">
                        {formatDelta(scientificReport.thermodynamics.ffm_energy_kcal, 'kcal', 0)}
                      </span>
                    </div>
                    <div className="flex justify-between pt-1.5 border-t border-slate-200 dark:border-slate-800">
                      <span className="font-semibold text-slate-800 dark:text-slate-200">Saldo Energético Líquido:</span>
                      <span className="font-mono font-bold text-slate-900 dark:text-white">
                        {formatDelta(scientificReport.thermodynamics.net_energy_kcal, 'kcal', 0)} (
                        {formatDelta(scientificReport.thermodynamics.daily_net_kcal, 'kcal/dia', 0)})
                      </span>
                    </div>
                    {scientificReport.macro_context && (
                      <div className="pt-2 border-t border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300">
                        Macro desde {formatDateBr(scientificReport.macro_context.start_date)} ({scientificReport.macro_context.total_days} dias):{' '}
                        <strong className="font-mono text-slate-900 dark:text-white">
                          {formatDelta(scientificReport.macro_context.weight_delta_kg, 'kg')}
                        </strong>{' '}
                        peso |{' '}
                        <strong className="font-mono text-emerald-600 dark:text-emerald-400">
                          {formatDelta(scientificReport.macro_context.fat_mass_delta_kg, 'kg')}
                        </strong>{' '}
                        gordura
                        {scientificReport.macro_context.partition_efficiency_pct !== null &&
                          scientificReport.macro_context.partition_efficiency_pct !== undefined &&
                          ` (${scientificReport.macro_context.partition_efficiency_pct}% eficiência)`}
                      </div>
                    )}
                  </div>

                  {/* Projeção de Meta */}
                  <div className="p-4 rounded-surface-sm bg-white/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
                    <div className="font-bold text-slate-900 dark:text-white">
                      Projeção Matemática de Meta ({scientificReport.goal_projection.target_body_fat_pct}% BF)
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 dark:text-slate-400">FFM atual preservada:</span>
                      <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                        {formatMetric(scientificReport.goal_projection.current_ffm_kg, 'kg')}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 dark:text-slate-400">
                        Peso teórico a {scientificReport.goal_projection.target_body_fat_pct}% BF (mantendo FFM):
                      </span>
                      <span className="font-mono font-semibold text-cyan-600 dark:text-cyan-400">
                        {formatMetric(scientificReport.goal_projection.weight_at_target_bf_keeping_ffm, 'kg')}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 dark:text-slate-400">Gordura restante a perder (FFM constante):</span>
                      <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                        {formatMetric(scientificReport.goal_projection.fat_to_lose_keeping_ffm, 'kg')}
                      </span>
                    </div>
                    {scientificReport.goal_projection.target_weight_kg && (
                      <div className="flex justify-between pt-1.5 border-t border-slate-200 dark:border-slate-800">
                        <span className="text-slate-600 dark:text-slate-300">
                          Para {scientificReport.goal_projection.target_body_fat_pct}% BF em {scientificReport.goal_projection.target_weight_kg} kg:
                        </span>
                        <span className="font-mono font-semibold text-violet-600 dark:text-violet-400">
                          FFM {formatMetric(scientificReport.goal_projection.ffm_needed_at_target_weight, 'kg')} (
                          {formatDelta(scientificReport.goal_projection.ffm_to_gain_for_target_weight, 'kg')})
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Treino, Passos e Sono por Sub-período */}
                {scientificReport.intervals_context.steps.length > 0 && (
                  <div className="overflow-x-auto no-scrollbar">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 font-bold">
                          <th className="py-2 px-3">Janela (Treino &amp; Recuperação)</th>
                          <th className="py-2 px-3">Passos/dia</th>
                          <th className="py-2 px-3">Sono Médio</th>
                          <th className="py-2 px-3">Sessões</th>
                          <th className="py-2 px-3">Duração</th>
                          <th className="py-2 px-3">Volume Força</th>
                          <th className="py-2 px-3 text-right">Séries / Reps</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                        {scientificReport.intervals_context.steps.map((iv, i) => (
                          <tr key={i} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                            <td className="py-2 px-3 font-semibold text-slate-800 dark:text-slate-200">{iv.label}</td>
                            <td className="py-2 px-3 font-mono">{iv.avg_steps ?? '—'}</td>
                            <td className="py-2 px-3 font-mono">{formatSleepMinutes(iv.avg_sleep_minutes)}</td>
                            <td className="py-2 px-3 font-mono">{iv.workouts_count}</td>
                            <td className="py-2 px-3 font-mono">{iv.workout_duration_min} min</td>
                            <td className="py-2 px-3 font-mono">{iv.total_volume_kg.toLocaleString('pt-BR')} kg</td>
                            <td className="py-2 px-3 text-right font-mono">
                              {iv.total_sets} / {iv.total_reps}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* Simetria Segmentar (Limb Dados) */}
                {points.some(p => Object.keys(p.metrics.segmental || {}).length > 0) && (
                  <div className="overflow-x-auto no-scrollbar">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 font-bold">
                          <th className="py-2 px-3">Segmento (Limb Dados)</th>
                          {points.map((pt, i) => (
                            <th key={pt.id} className="py-2 px-3">
                              {formatDateBr(pt.assessment_date)} ({`A${i + 1}`})
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                        {SEGMENTAL_ROWS.map(seg => (
                          <tr key={seg.key} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                            <td className="py-2 px-3 font-medium text-slate-700 dark:text-slate-300">{seg.label}</td>
                            {points.map(pt => {
                              const entry = pt.metrics.segmental?.[seg.key];
                              return (
                                <td key={pt.id} className="py-2 px-3 font-mono text-slate-800 dark:text-slate-200">
                                  {entry
                                    ? `${entry.muscle_kg ?? '—'} kg | ${entry.fat_pct ?? '—'}%`
                                    : '—'}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 4. Galeria de Trípticos Fotográficos Lado a Lado */}
          <div className="space-y-4">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div>
                <h4 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Camera className="h-5 w-5 text-cyan-500" />
                  Comparação Visual Lado a Lado ({points.length} Avaliações + HUD)
                </h4>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Todas as fotos alinhadas cronologicamente por pose com métricas integradas. Clique em qualquer foto para ampliar ou baixe o painel tríptico em JPG.
                </p>
              </div>

              {scientificReport.pose_triptychs.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 py-1">
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() => setSelectedAngle('all')}
                    className={
                      selectedAngle === 'all'
                        ? '!bg-cyan-600 hover:!bg-cyan-500 !text-white shadow-xs'
                        : 'bg-slate-100 dark:bg-slate-800'
                    }
                  >
                    Todos ({angleCounts.all})
                  </Button>
                  {(['front', 'back', 'left_side', 'right_side', 'other'] as const).map(angleKey => {
                    const count = angleCounts[angleKey] || 0;
                    if (count === 0) return null;
                    return (
                      <Button
                        key={angleKey}
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => setSelectedAngle(angleKey)}
                        className={
                          selectedAngle === angleKey
                            ? '!bg-cyan-600 hover:!bg-cyan-500 !text-white shadow-xs'
                            : 'bg-slate-100 dark:bg-slate-800'
                        }
                      >
                        {ANGLE_LABELS[angleKey] || angleKey} ({count})
                      </Button>
                    );
                  })}
                </div>
              )}
            </div>

            {filteredTriptychs.map((pose, pIdx) => (
              <div
                key={`${pose.angle}-${pose.body_state}-${pIdx}`}
                className="glass-panel p-5 sm:p-6 rounded-surface-md border border-slate-200 dark:border-slate-800 space-y-4"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-3.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold text-cyan-600 dark:text-cyan-400 uppercase tracking-wider">
                      {pose.title}
                    </span>
                    {pose.body_state !== 'unspecified' && (
                      <span className="px-2.5 py-0.5 rounded-pill text-xs font-semibold border bg-cyan-500/10 text-cyan-600 dark:text-cyan-300 border-cyan-500/30">
                        {BODY_STATE_LABELS[pose.body_state] || pose.body_state}
                      </span>
                    )}
                  </div>

                  <a
                    href={`/api/physical-assessments/triptych?ids=${encodeURIComponent(activeIdsParam)}&angle=${encodeURIComponent(pose.angle)}&body_state=${encodeURIComponent(pose.body_state)}`}
                    download
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-surface-sm text-xs font-semibold bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-100 border border-slate-200 dark:border-slate-700 transition-colors shrink-0"
                  >
                    <Download className="h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400" />
                    Baixar Painel Tríptico (JPG)
                  </a>
                </div>

                <div
                  className={
                    points.length === 2
                      ? 'grid grid-cols-1 md:grid-cols-2 gap-4'
                      : 'grid grid-cols-1 md:grid-cols-3 gap-4'
                  }
                >
                  {pose.slots.map((slot, sIdx) => {
                    const pt = points[sIdx];
                    const m = pt?.metrics;
                    const accentHeader =
                      sIdx === points.length - 1
                        ? 'text-emerald-600 dark:text-emerald-400 border-emerald-500/30 bg-emerald-500/5'
                        : sIdx === 0
                        ? 'text-cyan-600 dark:text-cyan-400 border-cyan-500/30 bg-cyan-500/5'
                        : 'text-amber-600 dark:text-amber-400 border-amber-500/30 bg-amber-500/5';

                    return (
                      <div
                        key={slot.assessment_id}
                        className="rounded-surface-sm border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-950/90 overflow-hidden flex flex-col justify-between"
                      >
                        <div className={`px-3.5 py-2.5 border-b flex items-center justify-between text-xs font-bold ${accentHeader}`}>
                          <span>
                            A{sIdx + 1} • {formatDateBr(slot.assessment_date)}
                          </span>
                          <span>{sIdx === 0 ? 'Baseline' : sIdx === points.length - 1 ? 'Atual' : 'Intermediária'}</span>
                        </div>

                        {slot.photo ? (
                          <div className="relative group h-80 sm:h-96 bg-slate-950 flex items-center justify-center overflow-hidden">
                            <img
                              src={slot.photo.content_url}
                              alt={`${pose.title} — ${formatDateBr(slot.assessment_date)}`}
                              onClick={() => slot.photo && onOpenLightbox(slot.photo)}
                              className="w-full h-full object-contain p-1.5 cursor-pointer group-hover:scale-105 transition-transform duration-300"
                            />
                            <IconButtonZoomHint onClick={() => slot.photo && onOpenLightbox(slot.photo)} />
                          </div>
                        ) : (
                          <div className="h-80 sm:h-96 bg-slate-100 dark:bg-slate-900/80 flex flex-col items-center justify-center text-center p-6 gap-2 text-slate-500 dark:text-slate-400">
                            <Camera className="h-8 w-8 opacity-40" />
                            <span className="text-xs font-semibold">Pose não capturada</span>
                            <span className="text-xs opacity-80">Omitida em {formatDateBr(slot.assessment_date)}</span>
                          </div>
                        )}

                        <div className="p-3 bg-slate-50 dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 space-y-1 text-xs font-mono">
                          <div className="flex justify-between">
                            <span className="text-slate-500 dark:text-slate-400">Peso / BF%:</span>
                            <strong className="text-slate-900 dark:text-white">
                              {formatMetric(m?.weight_kg, 'kg')} • {formatMetric(m?.body_fat_percentage, '%')}
                            </strong>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-500 dark:text-slate-400">Gordura / MM:</span>
                            <span className="text-slate-700 dark:text-slate-200">
                              {formatMetric(m?.fat_mass_kg, 'kg')} • {formatMetric(m?.muscle_mass_kg ?? m?.ffm_calc_kg, 'kg')}
                            </span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-500 dark:text-slate-400">FFMI / Água:</span>
                            <span className="text-slate-700 dark:text-slate-200">
                              {formatMetric(m?.ffmi)} • {formatMetric(m?.body_water_pct, '%')}
                            </span>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div className="p-3.5 rounded-surface-sm bg-slate-50/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                  <div className="font-semibold text-slate-800 dark:text-slate-200">
                    Foco Anatômico: <span className="font-normal text-slate-600 dark:text-slate-300">{pose.anatomical_focus}</span>
                  </div>
                  <div className="text-slate-600 dark:text-slate-400">
                    {pose.technical_observation}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

const IconButtonZoomHint: React.FC<{ onClick: () => void }> = ({ onClick }) => (
  <Button
    type="button"
    variant="secondary"
    size="sm"
    leftIcon={Maximize2}
    onClick={onClick}
    aria-label="Ampliar fotografia"
    className="absolute bottom-2.5 right-2.5 opacity-0 group-hover:opacity-100 transition-opacity"
  >
    Ampliar
  </Button>
);
