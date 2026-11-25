import {
  Activity,
  CircleOff,
  Clock,
  Cpu,
  PenLine,
  Sparkles,
  Stethoscope,
  AlertTriangle,
  ArrowRightCircle,
  LucideIcon,
} from 'lucide-react';

/**
 * dataSemantics.ts
 * Núcleo de governança de semântica de dados, epistemologia clínica e taxonomia de ausência.
 * Implementa as diretrizes do Master UX/UI 2.1.0 (§14, §40-§47, §75-§78, §109-§110, UX_UI_43).
 */

// ---------------------------------------------------------------------------
// 1. Camada Epistemológica (Natureza da Fonte de Dados)
// ---------------------------------------------------------------------------

export type SourceKind =
  | 'observed'    // Medição direta aferida por sensor wearable ou laudo laboratorial
  | 'model'       // Projeção algorítmica matemática validada (ex: Morgan Levine, KDM, VO₂ máx)
  | 'inference'   // Síntese contextual, hipótese ou correlação derivada por Inteligência Artificial
  | 'clinical'    // Faixa ou parâmetro populacional normativo estabelecido por diretrizes médicas
  | 'warning'     // Sinalização de atenção clínica ou desvio relevante
  | 'action'      // Conduta operacional ou recomendação prática orientada
  | 'unrecorded'  // Sem medição registrada na data (ex: noite sem o relógio)
  | 'manual'      // Registro manual inserido pelo usuário
  | 'historical'; // Valor mantido de coleta anterior, não medido nesta data

export interface SourceTagConfig {
  kind: SourceKind;
  label: string;
  shortLabel: string;
  description: string;
  tooltip: string;
  ariaLabel: string;
  icon: LucideIcon;
  badgeClass: string;
  iconClass: string;
}

export const SOURCE_CONFIGS: Record<SourceKind, SourceTagConfig> = {
  observed: {
    kind: 'observed',
    label: 'Dado medido',
    shortLabel: 'Medido',
    description: 'Medição direta obtida por dispositivo conectado ou exame de laboratório.',
    tooltip: 'Dado medido diretamente por dispositivo ou exame físico',
    ariaLabel: 'Natureza do dado: medição direta',
    icon: Activity,
    badgeClass: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25',
    iconClass: 'text-emerald-600 dark:text-emerald-400',
  },
  model: {
    kind: 'model',
    label: 'Modelo Matemático',
    shortLabel: 'Modelo',
    description: 'Estimativa baseada em modelos matemáticos e biomarcadores validados na literatura.',
    tooltip: 'Projeção algorítmica matemática validada (ex: Morgan Levine 2018, Klemera-Doubal)',
    ariaLabel: 'Natureza do dado: Estimativa baseada em Modelo Matemático',
    icon: Cpu,
    badgeClass: 'bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border-cyan-500/25',
    iconClass: 'text-cyan-600 dark:text-cyan-400',
  },
  inference: {
    kind: 'inference',
    label: 'Interpretação por IA',
    shortLabel: 'Interpretação',
    description: 'Análise contextual e sugestões geradas por inteligência artificial.',
    tooltip: 'Análise interpretativa gerada por inteligência artificial',
    ariaLabel: 'Natureza do dado: interpretação gerada por inteligência artificial',
    icon: Sparkles,
    badgeClass: 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border-indigo-500/25',
    iconClass: 'text-indigo-600 dark:text-indigo-400',
  },
  clinical: {
    kind: 'clinical',
    label: 'Faixa de referência',
    shortLabel: 'Referência',
    description: 'Valores de referência e faixas ideais baseadas em literatura científica.',
    tooltip: 'Faixa de referência padronizada por diretrizes de saúde',
    ariaLabel: 'Natureza do dado: faixa de referência',
    icon: Stethoscope,
    badgeClass: 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/25',
    iconClass: 'text-sky-600 dark:text-sky-400',
  },
  warning: {
    kind: 'warning',
    label: 'Atenção',
    shortLabel: 'Atenção',
    description: 'Valor com variação que merece acompanhamento na sua rotina.',
    tooltip: 'Alerta sobre variação fora da faixa habitual',
    ariaLabel: 'Natureza do dado: ponto de atenção',
    icon: AlertTriangle,
    badgeClass: 'bg-amber-500/10 text-amber-800 dark:text-amber-200 border-amber-500/30',
    iconClass: 'text-amber-600 dark:text-amber-400',
  },
  action: {
    kind: 'action',
    label: 'Ação Recomendada',
    shortLabel: 'Ação',
    description: 'Sugestão prática, intervenção comportamental ou conduta operacional recomendada.',
    tooltip: 'Passo prático sugerido para otimização da longevidade',
    ariaLabel: 'Natureza do dado: Ação Prática Recomendada',
    icon: ArrowRightCircle,
    badgeClass: 'bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/25',
    iconClass: 'text-violet-600 dark:text-violet-400',
  },
  unrecorded: {
    kind: 'unrecorded',
    label: 'Não registrado',
    shortLabel: 'Não registrado',
    description: 'Nenhuma leitura capturada pelo sensor ou informada manualmente nesta data.',
    tooltip: 'Sem leitura válida registrada para esta métrica nesta data',
    ariaLabel: 'Natureza do dado: métrica não registrada nesta data',
    icon: CircleOff,
    badgeClass: 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-400/25 dark:border-slate-600/40',
    iconClass: 'text-slate-500 dark:text-slate-400',
  },
  manual: {
    kind: 'manual',
    label: 'Registro manual',
    shortLabel: 'Manual',
    description: 'Medição informada manualmente pelo usuário.',
    tooltip: 'Medição registrada manualmente pelo usuário nesta data',
    ariaLabel: 'Natureza do dado: registro manual informado pelo usuário',
    icon: PenLine,
    badgeClass: 'bg-teal-500/10 text-teal-700 dark:text-teal-300 border-teal-500/25',
    iconClass: 'text-teal-600 dark:text-teal-400',
  },
  historical: {
    kind: 'historical',
    label: 'Registro anterior',
    shortLabel: 'Histórico',
    description: 'Valor obtido em data anterior e mantido até nova medição.',
    tooltip: 'Estimativa de data anterior mantida até nova leitura elegível',
    ariaLabel: 'Natureza do dado: registro mantido de coleta anterior',
    icon: Clock,
    badgeClass: 'bg-amber-500/10 text-amber-800 dark:text-amber-300 border-amber-500/25',
    iconClass: 'text-amber-600 dark:text-amber-400',
  },
};

export interface MetricProvenanceEntry {
  source?: string | null;
  observed_at?: string | null;
  sample_count?: number | null;
  coverage_pct?: number | null;
  quality_status?: string | null;
  warnings?: string[] | null;
  method?: string | null;
  device_id?: string | null;
}

export type DailyCardMetricKey =
  | 'steps'
  | 'rhr_bpm'
  | 'hrv_ms'
  | 'sleep_minutes'
  | 'vo2_max'
  | 'calories'
  | 'respiratory_rate_rpm'
  | 'spo2_avg_pct';

export interface ResolveDailyMetricPresentationOptions {
  metricKey: DailyCardMetricKey;
  hasValue: boolean;
  hasAnyDayData: boolean;
  defaultNature: 'observed' | 'model';
  selectedDate: string;
  rowSource?: string | null;
  provenance?: MetricProvenanceEntry | null;
  measuredAtDate?: string | null;
  sleepStart?: string | null;
  sleepEnd?: string | null;
  hrvMethod?: string | null;
}

export interface DailyMetricPresentation {
  sourceKind: SourceKind;
  sourceLabel?: string;
  sourceTooltip?: string;
  absenceSubtitle: string;
}

const NOCTURNAL_METRIC_KEYS = new Set<DailyCardMetricKey>(['sleep_minutes', 'rhr_bpm', 'hrv_ms']);

export function normalizeProviderLabel(raw?: string | null): string | null {
  if (!raw || typeof raw !== 'string') return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const lowered = trimmed.toLowerCase();
  const compact = lowered.replace(/[\s_-]+/g, '');
  if (compact === 'zepp') return 'Zepp';
  if (
    compact === 'googlehealth' ||
    compact === 'googlehealthapi' ||
    compact === 'googlehealthv4'
  ) {
    return 'Google Health';
  }
  if (compact === 'manual') return 'Manual';
  return trimmed;
}

function formatMeasuredIsoParts(isoDate: string): { ddMm: string; ddMmYyyy: string } | null {
  const match = isoDate.slice(0, 10).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!match) return null;
  const [, yyyy, mm, dd] = match;
  return { ddMm: `${dd}/${mm}`, ddMmYyyy: `${dd}/${mm}/${yyyy}` };
}

function formatTimeRangePtBr(startIso?: string | null, endIso?: string | null): string | null {
  if (!startIso || !endIso) return null;
  const start = new Date(startIso);
  const end = new Date(endIso);
  if (isNaN(start.getTime()) || isNaN(end.getTime())) return null;
  const fmt = (dt: Date) => dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  return `Janela ${fmt(start)}–${fmt(end)}`;
}

/**
 * Garante que sono com sentinela 0h sem intervalos ou estágios não seja tratado como sono medido.
 */
export function isValidSleepRecord(
  metric?: {
    sleep_minutes?: number | null;
    sleep_deep_min?: number | null;
    sleep_light_min?: number | null;
    sleep_rem_min?: number | null;
    sleep_start?: string | null;
    sleep_end?: string | null;
  } | null
): boolean {
  if (!metric || metric.sleep_minutes == null || Number.isNaN(metric.sleep_minutes)) {
    return false;
  }
  if (metric.sleep_minutes > 0) return true;
  const stageSum =
    (metric.sleep_deep_min ?? 0) +
    (metric.sleep_light_min ?? 0) +
    (metric.sleep_rem_min ?? 0);
  return Boolean(metric.sleep_start || metric.sleep_end || stageSum > 0);
}

/**
 * Resolve dinamicamente o badge epistemológico e os textos de ausência/proveniência de cada card diário.
 */
export function resolveDailyMetricPresentation({
  metricKey,
  hasValue,
  hasAnyDayData,
  defaultNature,
  selectedDate,
  rowSource,
  provenance,
  measuredAtDate,
  sleepStart,
  sleepEnd,
  hrvMethod,
}: ResolveDailyMetricPresentationOptions): DailyMetricPresentation {
  if (!hasValue) {
    if (!hasAnyDayData) {
      return {
        sourceKind: 'unrecorded',
        sourceLabel: 'Não registrado',
        sourceTooltip: 'Nenhuma medição sincronizada ou registrada para esta data.',
        absenceSubtitle: 'Sem dados para a data',
      };
    }
    if (NOCTURNAL_METRIC_KEYS.has(metricKey)) {
      return {
        sourceKind: 'unrecorded',
        sourceLabel: 'Não registrado',
        sourceTooltip: 'Há dados do dia, mas nenhuma leitura noturna foi capturada (ex.: noite sem o relógio).',
        absenceSubtitle: 'Sem leitura noturna',
      };
    }
    return {
      sourceKind: 'unrecorded',
      sourceLabel: 'Não registrado',
      sourceTooltip: 'Nenhuma leitura válida foi capturada para esta métrica nesta data.',
      absenceSubtitle: 'Sem leitura nesta data',
    };
  }

  const measuredIso =
    measuredAtDate && /^\d{4}-\d{2}-\d{2}/.test(measuredAtDate) ? measuredAtDate.slice(0, 10) : null;
  if (measuredIso && measuredIso !== selectedDate) {
    const formatted = formatMeasuredIsoParts(measuredIso);
    if (formatted) {
      return {
        sourceKind: 'historical',
        sourceLabel: `Último • ${formatted.ddMm}`,
        sourceTooltip: `Estimativa obtida em ${formatted.ddMmYyyy} e mantida até novo registro elegível.`,
        absenceSubtitle: 'Sem leitura nesta data',
      };
    }
  }

  if (provenance?.quality_status === 'low') {
    const warningsText = provenance.warnings?.filter(Boolean).join(' • ');
    return {
      sourceKind: 'warning',
      sourceLabel: 'Leitura parcial',
      sourceTooltip: warningsText || 'Leitura fora da faixa habitual de plausibilidade.',
      absenceSubtitle: 'Sem leitura nesta data',
    };
  }

  const provider = normalizeProviderLabel(provenance?.source ?? rowSource);
  if (provider === 'Manual') {
    return {
      sourceKind: 'manual',
      sourceLabel: 'Manual',
      sourceTooltip: 'Medição registrada manualmente pelo usuário nesta data.',
      absenceSubtitle: 'Sem leitura nesta data',
    };
  }

  if (defaultNature === 'model') {
    return {
      sourceKind: 'model',
      sourceLabel: provider ? `Estimado • ${provider}` : undefined,
      sourceTooltip: provider ? `Estimativa algorítmica calculada via ${provider} nesta data.` : undefined,
      absenceSubtitle: 'Sem leitura nesta data',
    };
  }

  const tooltipParts: string[] = [];
  if (provider) tooltipParts.push(`Medido pelo sensor ${provider}`);
  if (metricKey === 'sleep_minutes') {
    const windowStr = formatTimeRangePtBr(sleepStart, sleepEnd);
    if (windowStr) tooltipParts.push(windowStr);
  }
  if (provenance?.sample_count && provenance.sample_count > 1) {
    tooltipParts.push(`${provenance.sample_count} amostras no dia`);
  }
  if (metricKey === 'hrv_ms' && hrvMethod === 'RMSSD_mean') {
    tooltipParts.push('RMSSD noturno');
  }

  const sourceLabel =
    provider === 'Zepp'
      ? 'Via Zepp'
      : provider === 'Google Health'
      ? 'Google Health'
      : provider
      ? `Via ${provider}`
      : undefined;

  return {
    sourceKind: 'observed',
    sourceLabel,
    sourceTooltip: tooltipParts.length > 0 ? tooltipParts.join(' • ') : undefined,
    absenceSubtitle: 'Sem leitura nesta data',
  };
}

export function getSourceConfig(kind: SourceKind): SourceTagConfig {
  return SOURCE_CONFIGS[kind] ?? SOURCE_CONFIGS.observed;
}

// ---------------------------------------------------------------------------
// 2. Taxonomia dos 6 Estados de Ausência de Dados
// ---------------------------------------------------------------------------

export type AbsenceKind =
  | 'no_data'        // Sem dados (nenhuma medição no intervalo de tempo selecionado)
  | 'unmonitored'    // Não monitorado (parâmetro não rastreado por sensor ativo ou configuração)
  | 'uncomputable'   // Não calculável (insumos mínimos incompletos para o algoritmo)
  | 'unsynced'       // Não sincronizado (sensor pareado sem upload recente de pacotes)
  | 'stale'          // Desatualizado (medição expirada ou além do horizonte de validade clínica)
  | 'error';         // Erro de leitura (falha técnica na captura, validação ou transmissão)

export interface AbsenceDescription {
  kind: AbsenceKind;
  label: string;
  shortLabel: string;
  description: string;
  actionSuggestion: string;
  badgeClass: string;
}

export const ABSENCE_DESCRIPTIONS: Record<AbsenceKind, AbsenceDescription> = {
  no_data: {
    kind: 'no_data',
    label: 'Sem dados',
    shortLabel: 'Sem dados',
    description: 'Nenhuma medição encontrada para o período selecionado.',
    actionSuggestion: 'Cadastre uma medição manual ou sincronize seus dispositivos.',
    badgeClass: 'bg-slate-500/10 text-slate-700 dark:text-slate-300 border-slate-500/20',
  },
  unmonitored: {
    kind: 'unmonitored',
    label: 'Não monitorado',
    shortLabel: 'Inativo',
    description: 'Esta medição não está ativa nas suas preferências.',
    actionSuggestion: 'Conecte um dispositivo compatível ou ative o acompanhamento no seu perfil.',
    badgeClass: 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-500/20',
  },
  uncomputable: {
    kind: 'uncomputable',
    label: 'Não calculável',
    shortLabel: 'Incompleto',
    description: 'Faltam dados necessários para calcular esta estimativa.',
    actionSuggestion: 'Adicione os exames ou medições que faltam para liberar este cálculo.',
    badgeClass: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  },
  unsynced: {
    kind: 'unsynced',
    label: 'Não sincronizado',
    shortLabel: 'Pendente',
    description: 'Dispositivo conectado, mas sem sincronização recente.',
    actionSuggestion: 'Abra o aplicativo do dispositivo para sincronizar seus dados.',
    badgeClass: 'bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border-cyan-500/25',
  },
  stale: {
    kind: 'stale',
    label: 'Desatualizado',
    shortLabel: 'Antigo',
    description: 'A última medição registrada é antiga para esta análise.',
    actionSuggestion: 'Faça uma nova medição ou adicione seu exame mais recente.',
    badgeClass: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25',
  },
  error: {
    kind: 'error',
    label: 'Erro de leitura',
    shortLabel: 'Falha',
    description: 'Houve uma falha na leitura ou no envio dos dados.',
    actionSuggestion: 'Tente recarregar ou verifique as conexões do dispositivo.',
    badgeClass: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25',
  },
};

export function describeAbsence(kind: AbsenceKind): AbsenceDescription {
  return ABSENCE_DESCRIPTIONS[kind] ?? ABSENCE_DESCRIPTIONS.no_data;
}

// ---------------------------------------------------------------------------
// 3. Semântica Temporal e Frescor do Dado (Master §75)
// ---------------------------------------------------------------------------

export interface DataFreshness {
  text: string;
  isStale: boolean;
  daysDifference: number | null;
  statusTone: 'fresh' | 'moderate' | 'stale';
}

export interface DataFreshnessOptions {
  isHistorical?: boolean;
  staleThresholdHours?: number;
}

/**
 * Retorna a chave de data no fuso horário local no padrão ISO (AAAA-MM-DD).
 * Previne inconsistências de virada de dia causadas por `new Date().toISOString().slice(0, 10)`
 * em fusos com offset negativo (ex: Brasil UTC-3 entre 21h e 23h59).
 */
export function formatLocalDateKey(date: Date = new Date()): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/**
 * Formata o nível de confiança técnica em linguagem canônica em português.
 * Evita exibir termos crus como "high", "medium", "low" (U22-P1-15).
 */
export function formatConfidenceLabel(confidence: string | null | undefined, detailed = false): string {
  switch ((confidence || '').toLowerCase()) {
    case 'high':
      return detailed ? 'Alta confiança' : 'Alta';
    case 'medium':
      return detailed ? 'Média confiança' : 'Média';
    case 'low':
      return detailed ? 'Baixa confiança' : 'Baixa';
    case 'unavailable':
    default:
      return detailed ? 'Dados insuficientes' : 'Indisponível';
  }
}

/**
 * Limiares canônicos de estagnação de dados (U22-P1-56).
 */
export const STALE_THRESHOLDS = {
  WEARABLE_HOURS: 24, // Sincronização contínua de wearables (>24h sem dados é stale)
  CLINICAL_DAYS: 7,   // Check-in e métricas clínicas longitudinais (>=7 dias é stale)
} as const;

/**
 * Avalia se uma sincronização está desatualizada com base no limiar especificado.
 */
export function evaluateSyncStale(
  lastSyncDate: string | Date | null | undefined,
  thresholdHours: number = STALE_THRESHOLDS.WEARABLE_HOURS
): boolean {
  if (!lastSyncDate) return false;
  const syncTime = typeof lastSyncDate === 'string' ? new Date(lastSyncDate).getTime() : lastSyncDate.getTime();
  if (isNaN(syncTime)) return false;
  const diffHours = (Date.now() - syncTime) / (1000 * 60 * 60);
  return diffHours > thresholdHours;
}

/**
 * Avalia o frescor de uma data de registro e retorna rótulo padronizado.
 * - Hoje: "Atualizado hoje" (fresh)
 * - Ontem: "Atualizado ontem" (fresh)
 * - 2 a 6 dias: "Atualizado há X dias" (moderate)
 * - >= 7 dias: "Dados desatualizados (há X dias)" (stale)
 * - Histórico: se explicitamente marcado como histórico, não rotula como desatualizado.
 */
export function formatDataFreshness(
  dateInput: string | Date | null | undefined,
  options?: DataFreshnessOptions
): DataFreshness {
  if (!dateInput) {
    return {
      text: 'Sem registro de atualização',
      isStale: false,
      daysDifference: null,
      statusTone: 'fresh',
    };
  }

  try {
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());

    let eventDay: Date;
    if (typeof dateInput === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dateInput)) {
      const [year, month, day] = dateInput.split('-').map(Number);
      eventDay = new Date(year, month - 1, day);
    } else {
      const targetDate = typeof dateInput === 'string' ? new Date(dateInput) : dateInput;
      if (isNaN(targetDate.getTime())) {
        return {
          text: 'Data inválida',
          isStale: false,
          daysDifference: null,
          statusTone: 'fresh',
        };
      }
      eventDay = new Date(targetDate.getFullYear(), targetDate.getMonth(), targetDate.getDate());
    }

    const diffMs = today.getTime() - eventDay.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (options?.isHistorical && diffDays > 0) {
      return {
        text: 'Registro histórico',
        isStale: false,
        daysDifference: diffDays,
        statusTone: 'fresh',
      };
    }

    if (diffDays <= 0) {
      return {
        text: 'Atualizado hoje',
        isStale: false,
        daysDifference: 0,
        statusTone: 'fresh',
      };
    }

    if (diffDays === 1) {
      return {
        text: 'Atualizado ontem',
        isStale: false,
        daysDifference: 1,
        statusTone: 'fresh',
      };
    }

    const isStaleByHours =
      options?.staleThresholdHours !== undefined &&
      diffMs / (1000 * 60 * 60) >= options.staleThresholdHours;

    if (isStaleByHours || diffDays >= 7) {
      return {
        text: `Dados desatualizados (há ${diffDays} dias)`,
        isStale: true,
        daysDifference: diffDays,
        statusTone: 'stale',
      };
    }

    if (diffDays < 7) {
      return {
        text: `Atualizado há ${diffDays} dias`,
        isStale: false,
        daysDifference: diffDays,
        statusTone: 'moderate',
      };
    }

    return {
      text: `Dados desatualizados (há ${diffDays} dias)`,
      isStale: true,
      daysDifference: diffDays,
      statusTone: 'stale',
    };
  } catch {
    return {
      text: 'Sem registro de atualização',
      isStale: false,
      daysDifference: null,
      statusTone: 'fresh',
    };
  }
}
