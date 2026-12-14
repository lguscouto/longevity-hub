import React from 'react';
import { Activity, CheckCircle2, Circle } from 'lucide-react';
import { EmptyState } from '../ui';
import { formatIsoDatePtBr } from '../../lib/formatters';
import { Supplement, CHRONO_PERIODS, getPeriodForTiming, getCategoryBadgeClasses } from './types';

export interface RoutineTodayViewProps {
  selectedDate: string;
  supplements: Supplement[];
  pausedItems?: Supplement[];
  takenIds: number[];
  allTakenIds?: number[];
  completionPct: number;
  onToggleLog: (id: number) => void;
  onOpenAddModal: () => void;
}

export const RoutineTodayView: React.FC<RoutineTodayViewProps> = ({
  selectedDate,
  supplements,
  pausedItems = [],
  takenIds,
  allTakenIds = takenIds,
  completionPct,
  onToggleLog,
  onOpenAddModal,
}) => {
  return (
    <div className="space-y-6">
      {/* Card de Progresso Geral da Adesão */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-sm space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Activity className="h-4 w-4 text-emerald-500" />
              Registros de uso em {formatIsoDatePtBr(selectedDate)}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Marque apenas o uso confirmado na data selecionada. Sem registro, o uso é desconhecido. Pausas na data selecionada ficam fora do percentual do plano atual.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-600 dark:text-slate-400">
              {takenIds.length} de {supplements.length} itens registrados
            </span>
            <span className="text-xs font-black px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              {supplements.length ? `${completionPct}%` : '—'}
            </span>
          </div>
        </div>

        {/* Barra de Progresso */}
        <div className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-2.5 overflow-hidden">
          <div
            className="bg-emerald-500 h-2.5 rounded-full transition-all duration-300 ease-out"
            style={{ width: `${completionPct}%` }}
          />
        </div>
      </div>

      {pausedItems.length > 0 && (
        <section className="rounded-radius-lg border border-border-default bg-surface-panel p-4" aria-labelledby="routine-paused-title">
          <h3 id="routine-paused-title" className="text-sm font-bold text-content-primary">Itens pausados</h3>
          <p className="mt-1 text-sm text-content-secondary">Ficam fora da contagem. Para retomar, abra Minha rotina na data de hoje.</p>
          <ul className="mt-3 space-y-2">
            {pausedItems.map((item) => (
              <li key={item.id} className="text-sm text-content-secondary">
                <strong className="break-words text-content-primary">{item.name}</strong>{' · '}
                {item.routine_pause?.resume_on
                  ? `Retorno previsto em ${formatIsoDatePtBr(item.routine_pause.resume_on)}`
                  : 'Retomada manual'}
                {allTakenIds.includes(item.id) && ' · Uso registrado nesta data'}
              </li>
            ))}
          </ul>
        </section>
      )}

      {supplements.length === 0 ? (
        <EmptyState
          title={pausedItems.length ? 'Nenhum item ativo nesta data' : 'Nenhum item cadastrado'}
          description={pausedItems.length
            ? 'Os itens em pausa continuam disponíveis em Minha rotina.'
            : 'Adicione seus suplementos, vitaminas e medicamentos para acompanhar sua rotina diária.'}
          action={{
            label: 'Adicionar item',
            onClick: onOpenAddModal,
          }}
        />
      ) : (
        <div className="space-y-6">
          {CHRONO_PERIODS.map((period) => {
            const items = supplements.filter((s) => getPeriodForTiming(s.timing) === period.key);
            if (items.length === 0) return null;

            const takenCount = items.filter((s) => takenIds.includes(s.id)).length;
            const PeriodIcon = period.icon;

            return (
              <div key={period.key} className="space-y-3">
                {/* Cabeçalho do Período */}
                <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-2">
                  <div className="flex items-center gap-2">
                    <div className={`p-1.5 rounded-lg border ${period.accentColor}`}>
                      <PeriodIcon className="h-4 w-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
                        {period.label}
                      </h4>
                      <span className="text-xs text-slate-500 dark:text-slate-400">
                        {period.description}
                      </span>
                    </div>
                  </div>
                  <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                    {takenCount} de {items.length} com registro
                  </span>
                </div>

                {/* Doses do Período */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {items.map((supp) => {
                    const isTaken = takenIds.includes(supp.id);

                    return (
                      <button
                        type="button"
                        key={supp.id}
                        onClick={() => onToggleLog(supp.id)}
                        aria-pressed={isTaken}
                        aria-label={`Marcar dose de ${supp.name} · ${isTaken ? 'Tomado' : 'Sem registro'}`}
                        className={`w-full p-4 rounded-2xl border transition-all cursor-pointer flex items-center justify-between gap-3 text-left focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:outline-none ${
                          isTaken
                            ? 'bg-emerald-500/10 dark:bg-emerald-950/20 border-emerald-500/30 dark:border-emerald-500/40 text-slate-900 dark:text-white shadow-sm'
                            : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 text-slate-700 dark:text-slate-300'
                        }`}
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="shrink-0" aria-hidden="true">
                            {isTaken ? (
                              <CheckCircle2 className="h-6 w-6 text-emerald-600 dark:text-emerald-400" />
                            ) : (
                              <Circle className="h-6 w-6 text-slate-400 dark:text-slate-600" />
                            )}
                          </span>
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <h5
                                className={`text-sm font-bold truncate ${
                                  isTaken
                                    ? 'line-through text-slate-500 dark:text-slate-400'
                                    : 'text-slate-900 dark:text-white'
                                }`}
                              >
                                {supp.name}
                              </h5>
                              <span
                                className={`text-xs uppercase font-extrabold px-1.5 py-0.5 rounded border ${getCategoryBadgeClasses(
                                  supp.category
                                )}`}
                              >
                                {supp.category || 'Suplemento'}
                              </span>
                            </div>
                            <div className="flex flex-wrap items-center gap-1 text-xs text-content-secondary mt-0.5">
                              <span className="font-extrabold text-cyan-600 dark:text-cyan-400">
                                {supp.dosage}
                              </span>
                              <span>•</span>
                              <span>Plano · {[supp.frequency, supp.timing].filter(Boolean).join(' · ') || 'Sem horário ou frequência'}</span>
                            </div>
                            {supp.notes && (
                              <p className="text-xs text-content-secondary break-words mt-1">
                                {supp.notes}
                              </p>
                            )}
                          </div>
                        </div>

                        <span className="text-xs font-semibold text-content-secondary shrink-0">
                          {isTaken ? 'Tomado' : 'Sem registro'}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
