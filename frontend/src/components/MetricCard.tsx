import React from 'react';
import { LucideIcon } from 'lucide-react';
import { ExplainChangeButton } from './contextInsights/ExplainChangeButton';
import { formatMetricValue } from '../lib/formatters';
import { SourceKind } from '../lib/dataSemantics';
import { TermHelp } from './ui/TermHelp';
import { SourceTag } from './ui/SourceTag';

export type RangeType = 'target' | 'reference' | 'optimal';

export interface MetricCardProps {
  title: string;
  value: string | number | null | undefined;
  unit?: string;
  recordDate?: string;
  provider?: string | null;
  subtitle?: string;
  rangeType?: RangeType;
  rangeValue?: string;
  termKey?: string;
  sourceKind?: SourceKind;
  sourceLabel?: string;
  sourceTooltip?: string;
  icon: LucideIcon;
  color?: 'emerald' | 'cyan' | 'violet' | 'rose' | 'amber';
  trend?: string;
  onExplainChange?: () => void;
}

export const RANGE_SEMANTICS: Record<
  RangeType,
  {
    label: string;
    shortLabel: string;
    tooltip: string;
    badgeClass: string;
  }
> = {
  target: {
    label: 'Meta Pessoal',
    shortLabel: 'Meta',
    tooltip: 'Meta personalizada definida no seu protocolo de saúde',
    badgeClass: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/20',
  },
  reference: {
    label: 'Referência Clínica',
    shortLabel: 'Ref',
    tooltip: 'Intervalo de referência clínica padrão laboratorial/populacional',
    badgeClass: 'bg-slate-500/10 text-slate-700 dark:text-slate-300 border-slate-500/20',
  },
  optimal: {
    label: 'Referência Ótima',
    shortLabel: 'Ótima',
    tooltip: 'Faixa funcional preconizada para longevidade preventiva',
    badgeClass: 'bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border-cyan-500/20',
  },
};

const iconBgMap = {
  emerald: 'bg-emerald-500/10 dark:bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 border-emerald-500/20 dark:border-emerald-500/30',
  cyan: 'bg-cyan-500/10 dark:bg-cyan-500/20 text-cyan-600 dark:text-cyan-400 border-cyan-500/20 dark:border-cyan-500/30',
  violet: 'bg-violet-500/10 dark:bg-violet-500/20 text-violet-600 dark:text-violet-400 border-violet-500/20 dark:border-violet-500/30',
  rose: 'bg-rose-500/10 dark:bg-rose-500/20 text-rose-600 dark:text-rose-400 border-rose-500/20 dark:border-rose-500/30',
  amber: 'bg-amber-500/10 dark:bg-amber-500/20 text-amber-600 dark:text-amber-400 border-amber-500/20 dark:border-amber-500/30',
};

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  unit,
  recordDate,
  provider,
  subtitle,
  rangeType,
  rangeValue,
  termKey,
  sourceKind,
  sourceLabel,
  sourceTooltip,
  icon: Icon,
  color = 'emerald',
  trend,
  onExplainChange,
}) => {
  const formatted = formatMetricValue(value, unit);
  const sourceInBadge = provider && sourceLabel?.includes(provider);
  const rangeConfig = rangeType ? RANGE_SEMANTICS[rangeType] : null;

  return (
    <div className="p-3 sm:p-5 rounded-radius-lg bg-surface-card border border-border-default hover:border-border-strong transition-colors min-w-0">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-1.5 min-w-0 flex-wrap">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 [overflow-wrap:anywhere]">{title}</span>
          {termKey && <TermHelp termKey={termKey} />}
          {sourceKind && (
            <SourceTag
              kind={sourceKind}
              compact
              className="max-w-full [overflow-wrap:anywhere]"
              labelOverride={sourceLabel}
              tooltip={sourceTooltip}
            />
          )}
        </div>
        <div className={`hidden sm:block p-2 rounded-xl border ${iconBgMap[color]} shrink-0`}>
          <Icon className="h-4 w-4 sm:h-5 sm:w-5" />
        </div>
      </div>
      <div className="flex flex-wrap items-baseline gap-x-1.5 mb-1">
        <span
          className="text-2xl font-bold tabular-nums tracking-tight text-slate-900 dark:text-white"
          aria-label={formatted.accessibleText}
        >
          {formatted.displayValue}
        </span>
        {formatted.displayUnit && (
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            {formatted.displayUnit}
          </span>
        )}
      </div>
      {recordDate && <p className="text-xs text-content-secondary [overflow-wrap:anywhere]">{recordDate}{!sourceInBadge && ` · ${provider || 'Origem não informada'}`}</p>}
      {(subtitle || (rangeConfig && rangeValue) || trend || onExplainChange) && (
        <div className="flex items-center justify-between gap-2 text-xs text-slate-600 dark:text-slate-400 mt-2 pt-2 border-t border-slate-100 dark:border-slate-800/60 min-w-0">
          <div className="flex items-center gap-2 flex-wrap min-w-0 flex-1">
            {rangeConfig && rangeValue ? (
              <span
                className={`inline-flex flex-wrap items-center gap-1 px-1.5 py-0.5 rounded text-xs font-semibold border ${rangeConfig.badgeClass} max-w-full`}
                title={recordDate ? 'Referência fixa do painel, sem personalização.' : rangeConfig.tooltip}
                aria-label={`${recordDate ? 'Referência fixa do painel' : rangeConfig.label}: ${rangeValue}`}
              >
                <span>{recordDate ? 'Ref. fixa do painel' : rangeConfig.label}</span>
                <span className="font-mono">{rangeValue}</span>
              </span>
            ) : subtitle ? (
              <span className="max-w-full break-words">{subtitle}</span>
            ) : null}
            {trend && <span className="font-semibold text-emerald-600 dark:text-emerald-400 shrink-0">{trend}</span>}
          </div>
          {onExplainChange && (
            <ExplainChangeButton onClick={onExplainChange} size="sm" />
          )}
        </div>
      )}
    </div>
  );
};
