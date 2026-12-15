import { daySlots } from '../../lib/chartTime';
import React, { useState, useMemo } from 'react';
import { Moon, Sun, Wind, BarChart2, Table } from 'lucide-react';
import { formatIsoDatePtBr } from '../../lib/formatters';
import { TimeRangeControl, EmptyState, Button } from '../ui';
import {
  DailyMetric,
  MonthlySleepSummary,
  SleepChartRange,
  SLEEP_CHART_RANGE_OPTIONS,
  formatMinutesToHHMM,
  formatDateTimeDetails,
  calculateNightEfficiency,
  summarizeSleep,
  getEfficiencyBadge,
} from './types';

export interface SleepStagesChartProps {
  chartData: DailyMetric[];
  chartRange: SleepChartRange;
  onChartRangeChange: (range: SleepChartRange) => void;
  selectedMonth: string;
  monthlySummaries: MonthlySleepSummary[];
  onClearMonthFilter: () => void;
}

const NIGHT_STAGES = [
  { key: 'sleep_deep_min', label: 'Profundo', color: 'bg-purple-600' },
  { key: 'sleep_rem_min', label: 'REM', color: 'bg-cyan-500' },
  { key: 'sleep_light_min', label: 'Leve', color: 'bg-slate-500' },
  { key: 'sleep_awake_min', label: 'Acordado', color: 'bg-amber-500' },
] as const;

function SleepNightDetails({ night }: { night: DailyMetric }) {
  const efficiency = getEfficiencyBadge(
    calculateNightEfficiency(night.sleep_minutes, night.sleep_awake_min),
    night.sleep_minutes,
  );
  const start = night.sleep_start ? formatDateTimeDetails(night.sleep_start) : null;
  const end = night.sleep_end ? formatDateTimeDetails(night.sleep_end) : null;
  return (
    <section aria-label={`Detalhes do sono de ${night.date_ref}`} className="bio-sleep-night">
      <div aria-live="polite" aria-atomic="true">
        <div className="bio-sleep-night-heading">
          <h4>Noite de <time dateTime={night.date_ref}>{formatIsoDatePtBr(night.date_ref)}</time></h4>
          <strong>Duração · {formatMinutesToHHMM(night.sleep_minutes)}</strong>
        </div>
        <dl className="bio-sleep-night-stages">
          {NIGHT_STAGES.map(stage => <div key={stage.key}>
            <dt><span aria-hidden="true" className={stage.color} />{stage.label}</dt>
            <dd>{formatMinutesToHHMM(night[stage.key])}</dd>
          </div>)}
        </dl>
      </div>
      {(start || end || efficiency || night.respiratory_rate_rpm != null) && <details>
        <summary>Horários e métricas da noite</summary>
        <dl className="bio-sleep-night-context">
          {start && <div><dt><Moon aria-hidden="true" />Dormiu</dt><dd>{start.time} ({start.date})</dd></div>}
          {end && <div><dt><Sun aria-hidden="true" />Acordou</dt><dd>{end.time} ({end.date})</dd></div>}
          {efficiency && <div><dt>Eficiência</dt><dd>{efficiency.pct}%{efficiency.tag ? ` · ${efficiency.tag}` : ''}</dd></div>}
          {night.respiratory_rate_rpm != null && <div><dt><Wind aria-hidden="true" />Frequência respiratória</dt><dd>{night.respiratory_rate_rpm.toFixed(1)} rpm</dd></div>}
        </dl>
      </details>}
    </section>
  );
}

export const SleepStagesChart: React.FC<SleepStagesChartProps> = ({
  chartData,
  chartRange,
  onChartRangeChange,
  selectedMonth,
  monthlySummaries,
  onClearMonthFilter,
}) => {
  const [hoveredMetric, setHoveredMetric] = useState<DailyMetric | null>(null);
  const [viewMode, setViewMode] = useState<'chart' | 'table'>('chart');

  const slots = daySlots(chartData);
  // Active tooltip data: hovered item, or fallback to latest record
  const activeTooltipData = useMemo<DailyMetric | null>(() => {
    if (hoveredMetric && chartData.includes(hoveredMetric)) return hoveredMetric;
    if (chartData.length > 0) return chartData[chartData.length - 1];
    return null;
  }, [hoveredMetric, chartData]);

  // Resumo condensado das métricas de sono do período (U22-P1-64 / U22-P1-65)
  const avgMetrics = useMemo(() => {
    const stats = summarizeSleep(chartData);

    const validEfficiencies = chartData
      .map((m) => calculateNightEfficiency(m.sleep_minutes, m.sleep_awake_min))
      .filter((v): v is number => v != null);

    const avgEff =
      validEfficiencies.length > 0
        ? Math.round(validEfficiencies.reduce((a, b) => a + b, 0) / validEfficiencies.length)
        : null;
    return { ...stats, efficiency: avgEff };
  }, [chartData]);

  // Dynamic max value in minutes for Y-axis scaling
  const maxMinutesInChart = useMemo(() => {
    if (chartData.length === 0) return 600;
    let maxFound = 0;
    chartData.forEach((m) => {
      const sum = (m.sleep_deep_min || 0) + (m.sleep_rem_min || 0) + (m.sleep_light_min || 0) + (m.sleep_awake_min || 0);
      const total = m.sleep_minutes && m.sleep_minutes > sum ? m.sleep_minutes : sum;
      if (total > maxFound) maxFound = total;
    });
    return Math.max(4, Math.ceil(maxFound / 4) * 4);
  }, [chartData]);

  return (
    <div className="glass-panel bio-sleep-phases rounded-radius-xl border border-slate-200 dark:border-slate-800">
      {/* Chart Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Moon className="h-5 w-5 text-brand" aria-hidden="true" />
            <h3 className="text-lg font-bold text-slate-900 dark:text-white tracking-tight">Fases do sono</h3>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-300 font-medium">
            Horas e minutos em Sono Profundo, REM, Leve e Acordado ({
              selectedMonth !== 'all'
                ? `${monthlySummaries.find((m) => m.monthKey === selectedMonth)?.label || selectedMonth} (${chartData.length} noites)`
                : chartRange === 'last20' ? 'Últimos 20 Registros' : chartRange === '30d' ? '30d' : chartRange === '60d' ? '60d' : 'Todo o Período'
            })
          </p>
        </div>

        {/* View Mode Toggle & Range Selector Controls */}
        <div className="flex items-center gap-2.5 flex-wrap">
          {/* Seletor Gráfico vs Tabela Acessível (U22-P1-35 / U22-P1-64) */}
          <div
            role="group"
            aria-label="Modo de visualização dos estágios de sono"
            className="flex items-center bg-slate-100 dark:bg-slate-900 p-0.5 rounded-radius-lg border border-slate-200 dark:border-slate-800 text-xs"
          >
            <Button
              type="button"
              variant={viewMode === 'chart' ? 'primary' : 'ghost'}
              size="sm"
              onClick={() => setViewMode('chart')}
              aria-pressed={viewMode === 'chart'}
              leftIcon={BarChart2}
              className="min-h-11 px-2.5 text-sm font-bold"
            >
              Gráfico
            </Button>
            <Button
              type="button"
              variant={viewMode === 'table' ? 'primary' : 'ghost'}
              size="sm"
              onClick={() => setViewMode('table')}
              aria-pressed={viewMode === 'table'}
              leftIcon={Table}
              className="min-h-11 px-2.5 text-sm font-bold"
            >
              Tabela
            </Button>
          </div>

          {selectedMonth === 'all' ? (
            <div className="flex items-center gap-2 overflow-x-auto no-scrollbar max-w-full">
              <TimeRangeControl<SleepChartRange>
                value={chartRange}
                onChange={onChartRangeChange}
                options={SLEEP_CHART_RANGE_OPTIONS}
                activeColor="emerald"
                size="sm"
              />
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={onClearMonthFilter}
                className="text-sm font-medium min-h-11 px-2.5"
              >
                Ver todo período
              </Button>
            </div>
          )}
        </div>
      </div>

      {/* Resumo Textual das Métricas do Período (U22-P1-64 / U22-P1-65) */}
      {chartData.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4 p-3 rounded-radius-lg bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800/80 text-xs">
          <div>
            <span className="text-slate-600 dark:text-slate-300 block font-medium">Duração média</span>
            <span className="text-sm font-bold text-slate-900 dark:text-white">
              {formatMinutesToHHMM(avgMetrics.avgTotal)}
            </span>
          </div>
          <div>
            <span className="text-slate-600 dark:text-slate-300 block font-medium">Eficiência média</span>
            <span className="text-sm font-bold text-emerald-800 dark:text-emerald-300">
              {avgMetrics.efficiency == null ? '—' : `${avgMetrics.efficiency}%`}
            </span>
          </div>
          <div>
            <span className="text-slate-600 dark:text-slate-300 block font-medium">Sono profundo médio</span>
            <span className="text-sm font-bold text-purple-800 dark:text-purple-300">
              {formatMinutesToHHMM(avgMetrics.avgDeep)}{' '}
              {avgMetrics.deepPct != null && <span className="text-xs font-normal">({avgMetrics.deepPct}%)</span>}
            </span>
          </div>
          <div>
            <span className="text-slate-600 dark:text-slate-300 block font-medium">Sono REM médio</span>
            <span className="text-sm font-bold text-cyan-800 dark:text-cyan-300">
              {formatMinutesToHHMM(avgMetrics.avgRem)}{' '}
              {avgMetrics.remPct != null && <span className="text-xs font-normal">({avgMetrics.remPct}%)</span>}
            </span>
          </div>
        </div>
      )}

      {/* Interactive Stacked Chart Component or Accessible Table */}
      {chartData.length === 0 ? (
        <div className="py-12">
          <EmptyState
            title="Sem registros de sono no período"
            description="Nenhum registro de sono disponível para o período selecionado."
            icon={Moon}
          />
        </div>
      ) : viewMode === 'table' ? (
        /* Alternativa Textual em Tabela Acessível (U22-P1-35 / U22-P1-64 / U22-P1-65) */
        <div className="overflow-x-auto max-h-80 border border-slate-200 dark:border-slate-800 rounded-radius-lg shadow-2xs">
          <table className="w-full text-xs text-left" aria-label="Tabela detalhada de estágios do sono">
            <caption className="sr-only">Detalhamento dos estágios e métricas de sono por noite</caption>
            <thead className="bg-slate-100 dark:bg-slate-900 text-slate-700 dark:text-slate-300 font-bold sticky top-0 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th scope="col" className="p-2.5">Data</th>
                <th scope="col" className="p-2.5">Duração Total</th>
                <th scope="col" className="p-2.5">Eficiência</th>
                <th scope="col" className="p-2.5">Profundo</th>
                <th scope="col" className="p-2.5">REM</th>
                <th scope="col" className="p-2.5">Leve</th>
                <th scope="col" className="p-2.5">Acordado</th>
                <th scope="col" className="p-2.5">Freq. Resp.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {chartData.map((m) => {
                const eff = calculateNightEfficiency(m.sleep_minutes, m.sleep_awake_min);
                const badge = getEfficiencyBadge(eff, m.sleep_minutes);
                return (
                  <tr key={m.date_ref} className="hover:bg-slate-50 dark:hover:bg-slate-900/50 transition-colors">
                    <td className="p-2.5 font-mono font-medium">{m.date_ref}</td>
                    <td className="p-2.5 font-bold text-slate-900 dark:text-white">
                      {formatMinutesToHHMM(m.sleep_minutes)}
                    </td>
                    <td className="p-2.5">
                      <span className={`font-semibold ${badge?.textClass || 'text-slate-700 dark:text-slate-300'}`}>
                        {badge?.pct != null ? `${badge.pct}%` : '—'}
                      </span>
                    </td>
                    <td className="p-2.5 text-purple-800 dark:text-purple-300 font-semibold">
                      {formatMinutesToHHMM(m.sleep_deep_min)}
                    </td>
                    <td className="p-2.5 text-cyan-800 dark:text-cyan-300 font-semibold">
                      {formatMinutesToHHMM(m.sleep_rem_min)}
                    </td>
                    <td className="p-2.5 text-slate-600 dark:text-slate-400">
                      {formatMinutesToHHMM(m.sleep_light_min)}
                    </td>
                    <td className="p-2.5 text-amber-800 dark:text-amber-300">
                      {formatMinutesToHHMM(m.sleep_awake_min)}
                    </td>
                    <td className="p-2.5 font-mono text-slate-600 dark:text-slate-300">
                      {m.respiratory_rate_rpm != null ? `${m.respiratory_rate_rpm.toFixed(1)} rpm` : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="relative pt-4 pb-2">
          {/* Y-Axis Grid Lines & Chart Area */}
          <div className="relative h-64 flex flex-col justify-between pl-12 pr-4 border-b border-slate-200 dark:border-slate-800">
            {/* Grid Lines */}
            {[1, 0.75, 0.5, 0.25, 0].map((ratio) => {
              const totalMins = maxMinutesInChart * ratio;
              const hhmm = formatMinutesToHHMM(totalMins);
              return (
                <div key={ratio} className="relative w-full border-b border-slate-200/60 dark:border-slate-800/60 flex items-center">
                  <span className="absolute -left-12 text-xs text-slate-600 dark:text-slate-300 font-mono">
                    {hhmm}
                  </span>
                </div>
              );
            })}

            {/* Bars Container */}
            <div className="absolute inset-y-0 left-12 right-4">
              {chartData.map((m, idx) => {
                const deep = m.sleep_deep_min || 0;
                const rem = m.sleep_rem_min || 0;
                const light = m.sleep_light_min || 0;
                const awake = m.sleep_awake_min || 0;
                const sum = deep + rem + light + awake;
                const totalMins = Math.max(sum, m.sleep_minutes || 0);

                const awakePct = (awake / maxMinutesInChart) * 100;
                const lightPct = (light / maxMinutesInChart) * 100;
                const remPct = (rem / maxMinutesInChart) * 100;
                const deepPct = (deep / maxMinutesInChart) * 100;

                const isSelected = activeTooltipData?.date_ref === m.date_ref;

                return (
                  <div
                    key={m.date_ref || idx}
                    tabIndex={0}
                    role="button"
                    aria-pressed={isSelected}
                    aria-label={`Estágios do sono em ${m.date_ref}: Total ${formatMinutesToHHMM(m.sleep_minutes)}, Profundo ${formatMinutesToHHMM(m.sleep_deep_min)}, REM ${formatMinutesToHHMM(m.sleep_rem_min)}, Leve ${formatMinutesToHHMM(m.sleep_light_min)}, Acordado ${formatMinutesToHHMM(m.sleep_awake_min)}`}
                    style={{ left: (slots.center(m.date_ref) - slots.width * 0.45) + '%', width: slots.width * 0.9 + '%' }}
                    onClick={() => setHoveredMetric(m)}
                    onMouseEnter={() => setHoveredMetric(m)}
                    onFocus={() => setHoveredMetric(m)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        setHoveredMetric(m);
                      }
                    }}
                    className="absolute bottom-0 flex flex-col justify-end h-full items-center cursor-pointer group focus-visible:ring-2 focus-visible:ring-cyan-500"
                  >
                    {/* Stacked Segments */}
                    <div
                      className={`w-full max-w-[28px] rounded-t-radius-sm overflow-hidden flex flex-col justify-end transition-all ${
                        isSelected ? 'ring-2 ring-cyan-400 brightness-110 z-10' : 'group-hover:brightness-110'
                      }`}
                      style={{ height: `${(totalMins / maxMinutesInChart) * 100}%` }}
                    >
                      {sum === 0 && m.sleep_minutes != null && <span className="text-content-secondary text-center" title="Fases indisponíveis">—</span>}
                      {/* Top: Awake (Orange) */}
                      {awakePct > 0 && (
                        <div
                          style={{ height: `${(awake / totalMins) * 100}%` }}
                          className="bg-amber-500 transition-all"
                          title={`Acordado: ${formatMinutesToHHMM(awake)}`}
                        />
                      )}
                      {/* Mid-High: Light (Slate/Gray) */}
                      {lightPct > 0 && (
                        <div
                          style={{ height: `${(light / totalMins) * 100}%` }}
                          className="bg-slate-500 transition-all"
                          title={`Leve: ${formatMinutesToHHMM(light)}`}
                        />
                      )}
                      {/* Mid-Low: REM (Cyan) */}
                      {remPct > 0 && (
                        <div
                          style={{ height: `${(rem / totalMins) * 100}%` }}
                          className="bg-cyan-500 transition-all"
                          title={`REM: ${formatMinutesToHHMM(rem)}`}
                        />
                      )}
                      {/* Bottom: Deep (Purple/Violet) */}
                      {deepPct > 0 && (
                        <div
                          style={{ height: `${(deep / totalMins) * 100}%` }}
                          className="bg-purple-600 transition-all"
                          title={`Profundo: ${formatMinutesToHHMM(deep)}`}
                        />
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* X-Axis Date Labels */}
          <div className="pl-12 pr-4 pt-3 flex justify-between gap-1 text-xs text-slate-600 dark:text-slate-300 overflow-x-auto">
            {chartData.map((m, idx) => {
              const showLabel = idx === 0 || idx === chartData.length - 1;
              if (!showLabel) return null;
              return (
                /* ds-exception: DSX-014 */
                <button
                  type="button"
                  key={m.date_ref || idx}
                  aria-label={`Visualizar sono de ${m.date_ref}`}
                  tabIndex={showLabel ? 0 : -1}
                  className={`text-center font-mono transition-colors cursor-pointer rounded-radius-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-cyan-500 ${
                    activeTooltipData?.date_ref === m.date_ref ? 'text-cyan-800 dark:text-cyan-300 font-bold' : ''
                  }`}
                  onClick={() => setHoveredMetric(m)}
                >
                  {showLabel ? m.date_ref : ''}
                </button>
              );
            })}
          </div>

          {activeTooltipData && <SleepNightDetails night={activeTooltipData} />}
        </div>
      )}
    </div>
  );
};
