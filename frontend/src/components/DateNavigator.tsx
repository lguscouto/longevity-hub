import React from 'react';
import { Calendar, ChevronLeft, ChevronRight, RotateCcw } from 'lucide-react';
import { TimeRangeControl, TimeRangeOption } from './ui';
import { shiftCivilDate } from '../lib/profileDate';

const DAYS_RANGE_OPTIONS: TimeRangeOption<number>[] = [
  { value: 7, label: 'Últimos 7 dias', shortLabel: '7 dias', ariaLabel: 'Últimos 7 dias' },
  { value: 30, label: 'Últimos 30 dias', shortLabel: '30 dias', ariaLabel: 'Últimos 30 dias' },
  { value: 90, label: 'Últimos 90 dias', shortLabel: '90 dias', ariaLabel: 'Últimos 90 dias' },
];

interface DateNavigatorProps {
  selectedDate: string; // ISO format 'YYYY-MM-DD'
  todayDate: string;
  onDateChange: (dateStr: string) => void;
  daysRange: number;
  onDaysRangeChange: (range: number) => void;
  showRange?: boolean;
  compact?: boolean;
  rangeAccent?: 'emerald' | 'indigo' | 'slate' | 'cyan' | 'violet';
}

export const DateNavigator: React.FC<DateNavigatorProps> = ({
  selectedDate,
  todayDate,
  onDateChange,
  daysRange,
  onDaysRangeChange,
  showRange = true,
  compact = false,
  rangeAccent = 'emerald',
}) => {
  const formattedDateStr = new Date(`${selectedDate}T00:00:00Z`).toLocaleDateString('pt-BR', {
    timeZone: 'UTC',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  });

  return (
    <div className={`${compact
      ? 'flex min-w-0 max-w-full flex-wrap items-center justify-between gap-2'
      : 'max-w-full min-w-0 pb-4 border-b border-border-default flex flex-col lg:flex-row flex-wrap items-center justify-between gap-3 sm:gap-4'}`}>
      <p className={compact ? 'sr-only' : 'w-full text-xs text-content-secondary'}><strong>Dia selecionado</strong> · Indicadores e check-in. O último registro disponível pode ser de outra data.</p>
      {/* Esquerda: Seletor de Data & Navegação Dia-a-Dia */}
      <div className={`flex flex-wrap items-center gap-1 sm:flex-nowrap sm:gap-3 ${compact ? 'w-auto max-w-full justify-start' : 'w-full justify-between lg:w-auto lg:justify-start'}`}>
        <div className="flex items-center gap-0.5 sm:gap-1 bg-surface-panel p-1 rounded-radius-md border border-border-default min-w-0">
          <button
            onClick={() => onDateChange(shiftCivilDate(selectedDate, -1))}
            className="inline-flex items-center justify-center max-md:min-h-11 max-md:min-w-11 p-1.5 sm:p-2 rounded-radius-md hover:bg-slate-200/80 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white transition shrink-0 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none"
            title="Dia Anterior"
            aria-label="Dia Anterior"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </button>

          <div className="flex items-center gap-1.5 sm:gap-2 px-1.5 sm:px-3 min-w-0">
            <Calendar className="hidden sm:block h-3.5 w-3.5 sm:h-4 sm:w-4 text-emerald-600 dark:text-emerald-400 shrink-0" aria-hidden="true" />
            <input
              type="date"
              value={selectedDate}
              max={todayDate}
              aria-label="Data do painel"
              title="Dia selecionado para os indicadores e o check-in"
              onChange={e => { if (e.target.value && e.target.value <= todayDate) onDateChange(e.target.value) }}
              className="max-md:min-h-11 bg-transparent text-slate-900 dark:text-white font-bold text-xs rounded-radius-sm px-0.5 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:ring-offset-1 dark:focus-visible:ring-offset-slate-950 focus-visible:outline-none cursor-pointer max-w-[110px] sm:max-w-none"
            />
          </div>

          <button
            onClick={() => onDateChange(shiftCivilDate(selectedDate, 1))}
            disabled={selectedDate >= todayDate}
            className="inline-flex items-center justify-center max-md:min-h-11 max-md:min-w-11 p-1.5 sm:p-2 rounded-radius-md hover:bg-slate-200/80 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white transition shrink-0 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none disabled:opacity-50"
            title="Dia Seguinte"
            aria-label="Dia Seguinte"
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <button
          onClick={() => onDateChange(todayDate)}
          className="max-md:min-h-11 min-w-11 justify-center flex items-center gap-1 px-1 sm:px-3 py-1.5 sm:py-2 rounded-radius-md bg-surface-panel hover:bg-surface-tint text-action-primary text-xs font-semibold border border-border-default transition shrink-0 focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none"
          title="Ir para o Dia de Hoje" aria-label="Ir para o Dia de Hoje"
        >
          <RotateCcw className="hidden sm:block h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400" aria-hidden="true" />
          <span>Hoje</span>
        </button>
      </div>

      {/* Centro: Exibição da Data por Extenso */}
      <div className={`${compact ? 'hidden' : 'text-center lg:text-left'}`}>
        <span className="text-xs font-bold text-slate-800 dark:text-slate-200 capitalize">
          {formattedDateStr}
        </span>
      </div>

      {/* Direita: Intervalo de Gráficos (7, 30, 90 dias) */}
      {showRange && <div className={`max-w-full overflow-x-auto no-scrollbar ${compact ? 'flex w-full justify-start sm:w-auto sm:justify-end' : 'flex w-full justify-center lg:justify-end sm:w-auto'}`}>
        <TimeRangeControl<number>
          value={daysRange}
          onChange={onDaysRangeChange}
          options={DAYS_RANGE_OPTIONS}
          label="Período"
          activeColor={rangeAccent}
        />
      </div>}
      {showRange && <p aria-live="polite" className="w-full text-xs text-content-secondary">
        Janela histórica de gráficos, cobertura e comparações · {shiftCivilDate(selectedDate, 1 - daysRange).split('-').reverse().join('/')} a {selectedDate.split('-').reverse().join('/')}. O dia e a semana permanecem iguais.
      </p>}
    </div>
  );
};
