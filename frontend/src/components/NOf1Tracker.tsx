import React, { useState } from 'react';
import { FlaskConical, Plus, Scale } from 'lucide-react';
import { ConfounderBalanceModal } from './contextInsights/ConfounderBalanceModal';
import { Card, EmptyState, Modal, Button, FormField, Input, Select } from './ui';
import './BioIntelligenceTheme.css';
import { formatIsoDatePtBr, formatLocalDateKey } from '../lib/formatters';

const METRIC_LABELS: Record<string, string> = {
  hrv_ms: 'HRV (ms)',
  rhr_bpm: 'FC de Repouso (bpm)',
  sleep_total_min: 'Sono Total (min)',
  sleep_minutes: 'Sono Total (min)',
  sleep_deep_min: 'Sono profundo (min)',
  sleep_rem_min: 'Sono REM (min)',
  sleep_score: 'Score de Sono',
  readiness_score: 'Prontidão',
  glucose_mgdl: 'Glicemia (mg/dL)',
  steps: 'Passos',
  weight_kg: 'Peso (kg)',
};

function metricUnit(key: string) {
  if (key === 'steps') return 'passos';
  if (key === 'sleep_score' || key === 'readiness_score') return 'pontos';
  return METRIC_LABELS[key]?.match(/\(([^)]+)\)$/)?.[1] ?? 'unidade não informada';
}

const numberFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const signedFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2, signDisplay: 'exceptZero' });
const probabilityFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 4 });

interface Observation {
  date_ref: string;
  value: number;
  source?: string | null;
  method?: string | null;
}

interface NOf1Experiment {
  id?: number;
  title: string;
  hypothesis?: string;
  metric_key: string;
  control_start: string;
  control_end: string;
  treatment_start: string;
  treatment_end: string;
  control_mean?: number | null;
  treatment_mean?: number | null;
  diff_mean?: number | null;
  cohens_d?: number | null;
  p_value?: number | null;
  inference?: {
    status: 'unavailable' | 'exploratory';
    message: string | null;
    limitation: string;
  };
  status?: string;
  adherence?: string;
  simultaneous_changes?: string;
  control_observations?: number;
  treatment_observations?: number;
  control_missing?: number | null;
  treatment_missing?: number | null;
  control_elapsed_days?: number | null;
  treatment_elapsed_days?: number | null;
  control_coverage_pct?: number | null;
  treatment_coverage_pct?: number | null;
  control_excluded?: number;
  treatment_excluded?: number;
  control_series?: Observation[];
  treatment_series?: Observation[];
  unknown_origin_observations?: number;
}

interface NOf1TrackerProps {
  experiments: NOf1Experiment[];
  onCreateExperiment: (expData: any) => Promise<void>;
}

function DailySeries({ label, points, unit }: { unit: string; label: string; points: Observation[] }) {
  return (
    <section className="min-w-0">
      <h5 className="font-semibold text-content-primary">{label}</h5>
      {points.length === 0 ? <p className="mt-1">Sem observações registradas.</p> : (
        <table className="mt-1 w-full table-fixed text-left">
          <caption className="sr-only">Medições diárias de {label.toLowerCase()}</caption>
          <thead className="text-content-secondary">
            <tr>
              <th scope="col" className="w-24 py-1 font-medium">Data</th>
              <th scope="col" className="w-16 py-1 font-medium">Valor ({unit})</th>
              <th scope="col" className="py-1 font-medium">Origem</th>
            </tr>
          </thead>
          <tbody>
            {points.map(point => (
              <tr key={point.date_ref} className="border-t border-border-subtle align-top">
                <td className="py-1 tabular-nums">{formatIsoDatePtBr(point.date_ref)}</td>
                <td className="break-words py-1 tabular-nums">{numberFormat.format(point.value)}</td>
                <td className="break-words py-1">
                  {point.source || 'Sem registro'}
                  {point.method && <span className="block text-content-tertiary">{point.method}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function PeriodSummary({ experiment, period, label }: {
  experiment: NOf1Experiment;
  period: 'control' | 'treatment';
  label: string;
}) {
  const mean = experiment[`${period}_mean`];
  const days = experiment[`${period}_elapsed_days`];
  const coverage = experiment[`${period}_coverage_pct`];
  const excluded = experiment[`${period}_excluded`];
  const observations = experiment[`${period}_observations`];
  const missing = experiment[`${period}_missing`];
  return (
    <div className="bio-experiment-period" data-period={period}>
      <dt className="font-semibold text-content-primary">{label}</dt>
      <dd className="mt-1 text-content-secondary">
        {formatIsoDatePtBr(experiment[`${period}_start`])} a {formatIsoDatePtBr(experiment[`${period}_end`])}
      </dd>
      <dd className="mt-2 font-semibold tabular-nums">Média {mean == null ? 'indisponível' : `${numberFormat.format(mean)} ${metricUnit(experiment.metric_key)}`}</dd>
      <dd className="mt-1 text-content-secondary">
        {days === 0 ? 'Período ainda sem dias decorridos.' : days == null
          ? `Observações: ${observations ?? '—'} · dias sem dados até hoje: ${missing ?? '—'}`
          : `${observations ?? '—'}/${days} dias com observação (${coverage == null ? '—' : numberFormat.format(coverage) + '%'}) · ${missing ?? '—'} sem dados`}
        {!!excluded && <span className="block">{excluded} {excluded === 1 ? 'dia excluído' : 'dias excluídos'}</span>}
      </dd>
      {days != null && days > 0 && coverage != null && Number.isFinite(coverage) && coverage >= 0 && coverage <= 100 && (
        <dd><progress aria-label={`Cobertura do período de ${label.toLowerCase()}`} value={coverage} max={100} /></dd>
      )}
    </div>
  );
}

export const NOf1Tracker: React.FC<NOf1TrackerProps> = ({ experiments, onCreateExperiment }) => {
  const [showModal, setShowModal] = useState(false);
  const [selectedExperimentForBalance, setSelectedExperimentForBalance] = useState<NOf1Experiment | null>(null);
  const todayStr = formatLocalDateKey();
  const [formData, setFormData] = useState({
    title: '',
    hypothesis: '',
    metric_key: 'hrv_ms',
    control_start: todayStr,
    control_end: todayStr,
    treatment_start: todayStr,
    treatment_end: todayStr,
    status: 'em_andamento',
    adherence: '',
    simultaneous_changes: '',
    save_incomplete: true,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await onCreateExperiment(formData); setShowModal(false); } catch { /* Erro exibido pelo aplicativo. */ }
  };

  return (
    <div className="bio-intelligence-theme bio-intelligence-routine bio-experiments surface-panel rounded-radius-xl p-4 sm:p-6 border border-slate-200 dark:border-slate-800 shadow-sm">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-violet-600 dark:text-violet-400" aria-hidden="true" /> Experimentos pessoais
          </h3>
          <p className="text-sm text-content-secondary">Compare seus indicadores entre períodos de controle e intervenção.</p>
          <p className="text-sm text-content-secondary">Estatísticas exploratórias não demonstram causalidade nem substituem avaliação clínica.</p>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={() => setShowModal(true)}
          leftIcon={Plus}
          className="bg-violet-600 hover:bg-violet-500 w-full sm:w-auto shrink-0"
        >
          Criar Experimento
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {experiments.length === 0 ? (
          <div className="col-span-full">
            <EmptyState
              icon={FlaskConical}
              title="Nenhum experimento pessoal ativo"
              description="Compare períodos com e sem uma mudança para identificar padrões nos seus dados."
              action={{
                label: 'Criar Experimento',
                onClick: () => setShowModal(true),
                icon: Plus,
              }}
            />
          </div>
        ) : (
          experiments.map((exp, idx) => (
              <Card key={exp.id ?? idx} className="bio-experiment-card min-w-0 space-y-3 p-3 sm:p-4">
                  <div>
                    <h4 className="break-words text-base font-bold text-content-primary">{exp.title}</h4>
                    <p className="mt-1 text-content-secondary">{METRIC_LABELS[exp.metric_key] ?? exp.metric_key}</p>
                  </div>

                {exp.hypothesis && (
                  <p className="break-words text-content-secondary">
                    <strong className="text-content-primary">Hipótese</strong> · {exp.hypothesis}
                  </p>
                )}
                <div className="bio-experiment-result">
                  <p className="text-content-secondary">Diferença observada (intervenção − controle)</p>
                  <p className="text-base font-bold tabular-nums text-content-primary">
                    {exp.diff_mean == null ? 'Indisponível' : `${signedFormat.format(exp.diff_mean)} ${metricUnit(exp.metric_key)}`}
                  </p>
                </div>
                <dl className="bio-experiment-periods">
                  <PeriodSummary experiment={exp} period="control" label="Controle" />
                  <PeriodSummary experiment={exp} period="treatment" label="Intervenção" />
                </dl>
                <details className="rounded-radius-md border border-border-subtle px-3">
                  <summary className="min-h-11 cursor-pointer py-2.5 font-semibold text-content-primary focus-visible:outline focus-visible:outline-border-focus">
                    Séries por dia
                  </summary>
                  <div className="grid gap-3 pb-3 text-content-secondary">
                    <p>Os dias sem observação ficam fora da tabela e aparecem na cobertura acima.</p>
                    <DailySeries unit={metricUnit(exp.metric_key)} label="Controle" points={exp.control_series ?? []} />
                    <DailySeries unit={metricUnit(exp.metric_key)} label="Intervenção" points={exp.treatment_series ?? []} />
                  </div>
                </details>

                <div className="space-y-2 text-content-secondary">
                  <p className="break-words">Aderência informada: {exp.adherence || 'não informada'} · Mudanças simultâneas: {exp.simultaneous_changes || 'não informadas'}</p>
                  {!!exp.unknown_origin_observations && <p>Há observações com fonte ou método sem registro.</p>}
                  {exp.id && (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => setSelectedExperimentForBalance(exp)}
                      leftIcon={Scale}
                      className="text-violet-700 dark:text-violet-300 text-xs py-1"
                    >
                      Fatores de influência registrados
                    </Button>
                  )}
                </div>
                <div className="space-y-1 border-t border-border-subtle pt-3 text-content-secondary">
                  {exp.inference?.status === 'exploratory' && exp.p_value != null && exp.cohens_d != null ? (
                    <>
                      <h5 className="font-semibold text-content-primary">Estimativa exploratória</h5>
                      <p>Welch · {exp.p_value < 0.0001 ? 'p < 0,0001' : `p = ${probabilityFormat.format(exp.p_value)}`} · d de Cohen = {numberFormat.format(exp.cohens_d)}</p>
                    </>
                  ) : (
                    <>
                      <h5 className="font-semibold text-content-primary">Estimativa indisponível</h5>
                      {exp.inference?.message && <p>{exp.inference.message}</p>}
                    </>
                  )}
                  {exp.inference?.limitation && <p>{exp.inference.limitation}</p>}
                </div>
              </Card>
          ))
        )}
      </div>

      <Modal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        title="Criar experimento pessoal"
        size="lg"
        icon={
          <div className="p-2 rounded-radius-md bg-violet-500/10 text-violet-600 dark:text-violet-400 border border-violet-500/20 shrink-0">
            <FlaskConical className="h-5 w-5" aria-hidden="true" />
          </div>
        }
      >
        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          <FormField id="nof1-title" label="Título do Experimento" required>
            <Input
              id="nof1-title"
              type="text"
              value={formData.title}
              onChange={e => setFormData({...formData, title: e.target.value})}
              required
            />
          </FormField>

          <FormField id="nof1-hypothesis" label="Hipótese">
            <Input
              id="nof1-hypothesis"
              type="text"
              value={formData.hypothesis}
              onChange={e => setFormData({...formData, hypothesis: e.target.value})}
            />
          </FormField>
          <FormField id="nof1-adherence" label="Aderência observada (opcional)">
            <Input id="nof1-adherence" value={formData.adherence} onChange={e => setFormData({...formData, adherence: e.target.value})} />
          </FormField>
          <FormField id="nof1-changes" label="Outras mudanças no período (opcional)">
            <Input id="nof1-changes" value={formData.simultaneous_changes} onChange={e => setFormData({...formData, simultaneous_changes: e.target.value})} />
          </FormField>

          <FormField id="nof1-metric" label="Métrica Testada">
            <Select
              id="nof1-metric"
              value={formData.metric_key}
              onChange={e => setFormData({...formData, metric_key: e.target.value})}
            >
              <option value="hrv_ms">HRV (Variabilidade da Frequência Cardíaca)</option>
              <option value="sleep_deep_min">Sono Profundo (minutos)</option>
              <option value="sleep_rem_min">Sono REM (minutos)</option>
              <option value="rhr_bpm">Frequência Cardíaca de Repouso (RHR)</option>
              <option value="readiness_score">Prontidão</option>
            </Select>
          </FormField>

          <div className="grid grid-cols-2 gap-3">
            <FormField id="nof1-control-start" label="Início do controle">
              <Input
                id="nof1-control-start"
                type="date"
                value={formData.control_start}
                onChange={e => setFormData({...formData, control_start: e.target.value})}
              />
            </FormField>
            <FormField id="nof1-control-end" label="Fim Controle">
              <Input
                id="nof1-control-end"
                type="date"
                value={formData.control_end}
                onChange={e => setFormData({...formData, control_end: e.target.value})}
              />
            </FormField>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <FormField id="nof1-treatment-start" label="Início da intervenção">
              <Input
                id="nof1-treatment-start"
                type="date"
                value={formData.treatment_start}
                onChange={e => setFormData({...formData, treatment_start: e.target.value})}
              />
            </FormField>
            <FormField id="nof1-treatment-end" label="Fim Intervenção">
              <Input
                id="nof1-treatment-end"
                type="date"
                value={formData.treatment_end}
                onChange={e => setFormData({...formData, treatment_end: e.target.value})}
              />
            </FormField>
          </div>

          <div className="flex justify-end gap-2 mt-4 pt-2 border-t border-slate-200 dark:border-slate-800">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setShowModal(false)}
            >
              Cancelar
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              className="bg-violet-600 hover:bg-violet-500"
            >
              Salvar experimento
            </Button>
          </div>
        </form>
      </Modal>

      {selectedExperimentForBalance && (
        <ConfounderBalanceModal
          isOpen={true}
          onClose={() => setSelectedExperimentForBalance(null)}
          experimentId={selectedExperimentForBalance.id}
          experimentTitle={selectedExperimentForBalance.title}
        />
      )}
    </div>
  );
};

