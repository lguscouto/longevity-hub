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
  supplements,
  pausedItems = [],
  takenIds,
  allTakenIds = takenIds,
  completionPct,
  onToggleLog,
  onOpenAddModal,
}) => {
  return (
    <div className="space-y-4">
      <section className="bio-routine-progress" aria-labelledby="routine-progress-title">
        <h3 id="routine-progress-title"><Activity aria-hidden="true" /> Registros do dia</h3>
        <div className="bio-routine-progress-label">
          {supplements.length > 0 && <strong>{completionPct}%</strong>}
          <span>{takenIds.length} de {supplements.length} itens registrados</span>
        </div>
        {supplements.length > 0 && <progress aria-labelledby="routine-progress-title" value={takenIds.length} max={supplements.length} />}
        <p>Marque apenas o uso confirmado. Sem registro, o uso é desconhecido.</p>
      </section>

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
                <div className="bio-routine-period">
                  <div className="flex items-center gap-2">
                    <div className={`p-1.5 rounded-lg border ${period.accentColor}`}>
                      <PeriodIcon className="h-4 w-4" />
                    </div>
                    <div>
                      <h4>
                        {period.label}
                      </h4>
                    </div>
                  </div>
                  <span>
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
                        className="bio-routine-dose"
                      >
                          <span className="bio-routine-dose-icon" aria-hidden="true">
                            {isTaken ? (
                              <CheckCircle2 />
                            ) : (
                              <Circle />
                            )}
                          </span>
                          <span className="bio-routine-dose-body">
                            <strong>{supp.name}</strong>
                            <span className="bio-routine-dose-tags">
                              <span
                                className={`text-xs uppercase font-extrabold px-1.5 py-0.5 rounded border ${getCategoryBadgeClasses(
                                  supp.category
                                )}`}
                              >
                                {supp.category || 'Suplemento'}
                              </span>
                              <span className="bio-routine-dose-status">{isTaken ? 'Tomado' : 'Sem registro'}</span>
                            </span>
                            <span><b>{supp.dosage}</b> · Plano · {[supp.frequency, supp.timing].filter(Boolean).join(' · ') || 'Sem horário ou frequência'}</span>
                            {supp.notes && <span>{supp.notes}</span>}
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
