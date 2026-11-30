import React from 'react';
import {
  Dna,
  Info,
} from 'lucide-react';
import { BiologicalAgeInfo } from './ProfileTypes';
import { StatusBadge } from '../ui';

export interface BiologicalAgeSnapshotCardProps {
  biologicalAge?: BiologicalAgeInfo | null;
  chronologicalAge?: number | null;
}

export const BiologicalAgeSnapshotCard: React.FC<BiologicalAgeSnapshotCardProps> = ({
  biologicalAge,
  chronologicalAge,
}) => {
  const hasData =
    biologicalAge &&
    biologicalAge.biological_age !== undefined &&
    biologicalAge.biological_age !== null;

  if (!hasData) {
    return (
      <div
        className="p-6 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs"
        role="region"
        aria-label="Resumo de Idade Biológica"
      >
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-radius-md bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
              <Dna className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Estimativas de idade biológica
              </h3>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Modelo Phenotypic Age & KDM BioAge
              </span>
            </div>
          </div>
          <StatusBadge variant="neutral">Sem dados de exames</StatusBadge>
        </div>

        <div className="p-4 rounded-radius-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700/60 flex items-start gap-3 text-xs text-slate-600 dark:text-slate-300">
          <Info className="h-5 w-5 text-indigo-500 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold text-slate-800 dark:text-slate-200">
              Como interpretar PhenoAge?
            </p>
            <p className="leading-relaxed">
              <strong>PhenoAge</strong> é um modelo de idade fenotípica que combina idade cronológica e 9 biomarcadores laboratoriais. Foi desenvolvido e avaliado em coortes populacionais para estudar diferenças de risco de mortalidade entre pessoas; não mede diretamente o envelhecimento celular e não fornece diagnóstico nem previsão clínica individual.
            </p>
            <a href="https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002718" target="_blank" rel="noreferrer" className="inline-flex min-h-9 items-center text-xs font-semibold text-indigo-700 underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-indigo-300">
              Estudo de validação em coorte populacional
            </a>
            <p className="text-slate-500 dark:text-slate-400 pt-1">
              Registre seus exames na aba <em>Exames</em> para visualizar seu relatório biológico completo.
            </p>
          </div>
        </div>
      </div>
    );
  }

  const bioAge = biologicalAge!.biological_age!;
  const chronoAge = biologicalAge!.chronological_age ?? chronologicalAge;
  const delta = biologicalAge!.age_delta ?? (chronoAge != null ? Number((bioAge - chronoAge).toFixed(1)) : null);
  const method = biologicalAge!.method || (biologicalAge!.record_origin === 'kdm' ? 'KDM' : 'PhenoAge');
  const sourceUrl = method === 'KDM'
    ? 'https://www.sciencedirect.com/science/article/abs/pii/S0047637405002654'
    : 'https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002718';

  return (
    <div
      className="p-6 rounded-radius-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs space-y-5"
      role="region"
      aria-label="Resumo de Idade Biológica"
    >
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-radius-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20">
            <Dna className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Estimativa de idade fenotípica ({method})
              </h3>
              <StatusBadge variant="neutral">
                Estimativa exploratória
              </StatusBadge>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Método e data do cálculo
              {biologicalAge?.calculated_at && ` • Atualizado em ${biologicalAge.calculated_at.slice(0, 10)}`}
            </p>
          </div>
        </div>
      </div>

      {/* Grid de Destaque da Idade e Ritmo */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Idade Biológica */}
        <div className="p-4 rounded-radius-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 shadow-xs flex flex-col justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
            Idade estimada pelo modelo
          </span>
          <div className="my-2">
            <div className="text-3xl font-extrabold text-indigo-600 dark:text-indigo-400">
              {bioAge.toFixed(1)}{' '}
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">anos</span>
            </div>
          </div>
          <span className="text-xs text-slate-600 dark:text-slate-400">
            Idade Cronológica: {chronoAge !== undefined && chronoAge !== null ? `${chronoAge} anos` : 'Não informada'}
          </span>
        </div>

        {/* Delta Biológico */}
        <div className="p-4 rounded-radius-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 shadow-xs flex flex-col justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
            Diferença para a idade cronológica
          </span>
          <div className="my-2 text-3xl font-extrabold tabular-nums text-slate-900 dark:text-white">
            {delta == null ? '—' : `${delta > 0 ? '+' : ''}${delta.toFixed(1)}`}{' '}
            {delta != null && <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">anos</span>}
          </div>
          <span className="text-xs text-slate-600 dark:text-slate-400">
            {delta == null ? 'Sem idade cronológica comparável.' : 'Diferença aritmética entre a estimativa do método e a idade cronológica; não representa anos ganhos ou perdidos.'}
          </span>
        </div>

        {/* Contexto metodológico */}
        <div className="p-4 rounded-radius-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 shadow-xs flex flex-col justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Interpretação</span>
          <div className="my-2 flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Info className="h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400" aria-hidden="true" />
            Resultado populacional
          </div>
          <span className="text-xs text-slate-600 dark:text-slate-400">
            Uma medição não define a saúde individual nem a velocidade do envelhecimento. Compare apenas resultados datados e obtidos por métodos e unidades compatíveis.
          </span>
          <a href={sourceUrl} target="_blank" rel="noreferrer" className="mt-2 inline-flex min-h-9 items-center text-xs font-semibold text-indigo-700 underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-indigo-300">
            Referência do método
          </a>
        </div>
      </div>
    </div>
  );
};
