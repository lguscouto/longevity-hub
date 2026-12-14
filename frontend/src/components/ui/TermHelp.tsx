import React, { useState, useRef, useEffect, useId } from 'react';
import { HelpCircle, Info, Sparkles, X } from 'lucide-react';

export interface GlossaryDefinition {
  title: string;
  shortDescription: string;
  whyItMatters: string;
  optimalTarget?: string;
}

export const GLOSSARY_TERMS: Record<string, GlossaryDefinition> = {
  phenoage: {
    title: 'PhenoAge (Idade Fenotípica)',
    shortDescription: 'Estimativa de idade biológica baseada em 9 biomarcadores laboratoriais clínicos e idade cronológica.',
    whyItMatters: 'A diferença para a idade cronológica descreve uma estimativa pontual. Não mede a velocidade individual de envelhecimento.',
    optimalTarget: 'Comparação com a idade cronológica na data de referência',
  },
  kdm: {
    title: 'KDM (Método Klemera-Doubal)',
    shortDescription: 'Modelo que combina biomarcadores para estimar uma idade de referência.',
    whyItMatters: 'Compare apenas avaliações KDM compatíveis. Uma diferença isolada não demonstra efeito de intervenção.',
    optimalTarget: 'Comparação com a idade cronológica na data de referência',
  },
  hrv: {
    title: 'VFC / HRV (Variabilidade da FC)',
    shortDescription: 'Oscilação em milissegundos entre batimentos cardíacos consecutivos regulada pelo sistema nervoso autônomo.',
    whyItMatters: 'Valores mais altos em repouso indicam prontidão, flexibilidade adaptativa e predomínio do tônus parassimpático.',
    optimalTarget: 'Maior é melhor (acima da baseline pessoal)',
  },
  rmssd: {
    title: 'RMSSD (Raiz Quadrada da Média das Diferenças Sucessivas)',
    shortDescription: 'Principal métrica estatística de HRV que quantifica a atividade vagal parassimpática imediata.',
    whyItMatters: 'Padrão-ouro em wearables para monitorar recuperação noturna e resposta ao treino.',
    optimalTarget: 'Maior é melhor (em repouso noturno)',
  },
  rhr: {
    title: 'FC Repouso (Frequência Cardíaca de Repouso)',
    shortDescription: 'Número de batimentos cardíacos por minuto durante repouso completo ou sono profundo.',
    whyItMatters: 'Reflete eficiência miocárdica e baixo estresse fisiológico crônico sustentado.',
    optimalTarget: 'Menor é melhor (faixa ideal: 45 a 60 bpm)',
  },
  vo2max: {
    title: 'VO₂ Máx (Capacidade Cardiorrespiratória)',
    shortDescription: 'Volume máximo de oxigênio (mL/kg/min) metabolizado durante esforço físico máximo.',
    whyItMatters: 'O preditor isolado mais forte de longevidade e sobrevida em estudos epidemiológicos globais.',
    optimalTarget: 'Maior é melhor (percentil superior por idade e sexo)',
  },
  cgm: {
    title: 'CGM (Monitor Contínuo de Glicose)',
    shortDescription: 'Sensor que mede a glicose no líquido intersticial a cada poucos minutos de forma contínua.',
    whyItMatters: 'Revela picos pós-prandiais, variabilidade e hipoglicemias noturnas invisíveis em exames pontuais.',
    optimalTarget: 'Estabilidade glicêmica sustentada',
  },
  tir: {
    title: 'TIR (Time in Range / Tempo na Faixa)',
    shortDescription: 'Porcentagem de tempo em que a glicemia permanece na faixa ótima pré-determinada (ex: 70 a 140 mg/dL).',
    whyItMatters: 'Manter TIR elevado reduz estresse oxidativo e lesões vasculares induzidas por picos.',
    optimalTarget: 'Maior é melhor (referência ótima: > 85%)',
  },
  mean_glucose: {
    title: 'Glicose Média Diária',
    shortDescription: 'Média de todas as leituras de glicemia captadas pelo sensor contínuo ou exames no período.',
    whyItMatters: 'Indica a exposição metabólica basal e correlaciona-se com a hemoglobina glicada estimada.',
    optimalTarget: 'Faixa ideal: 85 a 100 mg/dL',
  },
  apob: {
    title: 'ApoB (Apolipoproteína B)',
    shortDescription: 'Marcador do número total de partículas aterogênicas circulantes (LDL, VLDL, IDL, Lp(a)).',
    whyItMatters: 'É superior ao LDL-colesterol tradicional na avaliação do risco de formação de placas nas artérias.',
    optimalTarget: 'Menor é melhor (referência de longevidade: < 70 mg/dL)',
  },
  hscrp: {
    title: 'PCR-us (Proteína C Reativa Ultrassensível)',
    shortDescription: 'Biomarcador hepático de inflamação sistêmica crônica de baixa intensidade.',
    whyItMatters: 'A inflamação subclínica mantida acelera o envelhecimento cardiovascular, neural e metabólico.',
    optimalTarget: 'Menor é melhor (referência de longevidade: < 0.5 mg/L)',
  },
  hba1c: {
    title: 'Hemoglobina Glicada (HbA1c)',
    shortDescription: 'Percentual de hemoglobina ligada à glicose, refletindo a média glicêmica dos últimos 90 a 120 dias.',
    whyItMatters: 'Mede o grau de glicação de tecidos e formação de AGEs (produtos de glicação avançada).',
    optimalTarget: 'Faixa ideal: 4.8% a 5.4%',
  },
  sleep_efficiency: {
    title: 'Eficiência do Sono',
    shortDescription: 'Proporção entre o tempo real dormindo e o tempo total passado na cama.',
    whyItMatters: 'Eficiência alta indica sono contínuo, adormecimento rápido e ausência de despertares prolongados.',
    optimalTarget: 'Maior é melhor (meta recomendada: > 85%, excelente: > 90%)',
  },
  sleep_deep: {
    title: 'Sono Profundo (Ondas Lentas)',
    shortDescription: 'Estágio restaurador de ondas lentas delta com liberação máxima de GH e relaxamento muscular.',
    whyItMatters: 'Essencial para reparo de tecidos, regeneração física e drenagem glinfática do cérebro.',
    optimalTarget: 'Faixa ideal: 1h a 1h45min por noite (15% a 25%)',
  },
  sleep_rem: {
    title: 'Sono REM (Movimento Ocular Rápido)',
    shortDescription: 'Fase de alta atividade cerebral associada a sonhos, processamento emocional e conexões neurais.',
    whyItMatters: 'Crítico para consolidação da memória, saúde cognitiva e regulação do humor.',
    optimalTarget: 'Faixa ideal: 1h a 2h por noite (20% a 25%)',
  },
  nof1: {
    title: 'Experimento pessoal (N-of-1)',
    shortDescription: 'O Hub compara duas janelas de observações da mesma pessoa.',
    whyItMatters: 'Mostra se uma mudança coincidiu com diferenças nas medições. A comparação é exploratória.',
    optimalTarget: 'Conferir a cobertura e outras mudanças no mesmo período',
  },
  respiratory_rate: {
    title: 'Taxa Respiratória Noturna (rpm)',
    shortDescription: 'Número médio de respirações por minuto durante o descanso noturno.',
    whyItMatters: 'Métrica estável; aumentos súbitos costumam ser sinais precoces de infecção ou fadiga.',
    optimalTarget: 'Estabilidade na baseline (típico: 12 a 16 rpm)',
  },
};

export interface TermHelpProps {
  termKey?: string;
  customTitle?: string;
  customDescription?: string;
  customWhyItMatters?: string;
  customTarget?: string;
  children?: React.ReactNode;
  showIcon?: boolean;
  placement?: 'top' | 'bottom';
  className?: string;
}

export const TermHelp: React.FC<TermHelpProps> = ({
  termKey,
  customTitle,
  customDescription,
  customWhyItMatters,
  customTarget,
  children,
  showIcon = true,
  placement = 'top',
  className = '',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const pinned = useRef(false);
  const close = () => {
    pinned.current = false;
    setIsOpen(false);
  };
  const toggle = () => {
    pinned.current = !pinned.current;
    setIsOpen(pinned.current);
  };
  const containerRef = useRef<HTMLSpanElement>(null);
  const tooltipId = useId();

  // Resolve definition from dictionary or custom overrides
  const resolvedDef = termKey ? GLOSSARY_TERMS[termKey.toLowerCase()] : undefined;
  const title = customTitle || resolvedDef?.title || termKey || 'Conceito Clínico';
  const description = customDescription || resolvedDef?.shortDescription || 'Informações clínicas contextuais.';
  const whyItMatters = customWhyItMatters || resolvedDef?.whyItMatters;
  const optimalTarget = customTarget || resolvedDef?.optimalTarget;

  React.useLayoutEffect(() => {
    if (!isOpen) return;
    const tip = document.getElementById(tooltipId);
    if (!tip) return;
    const fit = () => {
      const viewport = window.visualViewport;
      const left = viewport?.offsetLeft ?? 0;
      const width = Math.min(document.documentElement.clientWidth || window.innerWidth, viewport?.width ?? window.innerWidth);
      tip.style.maxWidth = Math.max(0, width - 32) + 'px';
      tip.style.marginLeft = '0px';
      tip.style.top = '';
      tip.style.bottom = '';
      tip.style.maxHeight = '';
      const box = tip.getBoundingClientRect();
      tip.style.marginLeft = `${Math.max(left + 12 - box.left, Math.min(0, left + width - box.right - 12))}px`;
      const trigger = containerRef.current?.getBoundingClientRect();
      if (!trigger) return;
      const top = viewport?.offsetTop ?? 0;
      const above = trigger.top - top - 20;
      const below = top + (viewport?.height ?? window.innerHeight) - trigger.bottom - 20;
      const up = placement === 'top' ? above >= box.height || above >= below : below < box.height && above > below;
      tip.style.top = up ? 'auto' : 'calc(100% + 4px)';
      tip.style.bottom = up ? 'calc(100% + 4px)' : 'auto';
      tip.style.maxHeight = Math.max(80, up ? above : below) + 'px';
    };
    fit();
    const viewport = window.visualViewport;
    window.addEventListener('resize', fit);
    viewport?.addEventListener('resize', fit);
    viewport?.addEventListener('scroll', fit);
    return () => {
      window.removeEventListener('resize', fit);
      viewport?.removeEventListener('resize', fit);
      viewport?.removeEventListener('scroll', fit);
    };
  }, [isOpen, tooltipId, placement]);

  // Fechar com tecla Escape
  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        containerRef.current?.querySelector<HTMLElement>('[aria-expanded]')?.focus();
        close();
      }
    };
    window.addEventListener('keydown', handleKeyDown, true);
    return () => window.removeEventListener('keydown', handleKeyDown, true);
  }, [isOpen]);

  // Fechar ao clicar fora
  useEffect(() => {
    if (!isOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        close();
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isOpen]);

  return (
    <span
      ref={containerRef}
      className={`relative inline-flex items-center gap-1 align-baseline ${className}`}
      onMouseEnter={() => setIsOpen(true)}
      onMouseLeave={() => { if (!pinned.current && !containerRef.current?.matches(':focus-within')) close(); }}
      onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) close(); }}
    >
      {/* Trigger */}
      {children ? (
        <span
          className="inline-flex max-md:min-h-11 max-md:min-w-11 items-center gap-1 border-b border-dotted border-slate-400 dark:border-slate-500 cursor-help"
          tabIndex={0}
          role="button"
          aria-haspopup="true"
          aria-expanded={isOpen}
          aria-describedby={isOpen ? tooltipId : undefined}
          onFocus={() => setIsOpen(true)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              e.stopPropagation();
              toggle();
            }
          }}
          onClick={(e) => {
            e.stopPropagation();
            toggle();
          }}
        >
          {children}
          {showIcon && (
            <HelpCircle className="h-3 w-3 text-content-secondary hover:text-action-primary shrink-0 transition-colors" />
          )}
        </span>
      ) : (
        <button
          type="button"
          aria-haspopup="true"
          aria-expanded={isOpen}
          aria-describedby={isOpen ? tooltipId : undefined}
          aria-label={`Entender ${title}`}
          onClick={(e) => {
            e.stopPropagation();
            toggle();
          }}
          onFocus={() => setIsOpen(true)}
          className="inline-flex items-center justify-center max-md:min-h-11 max-md:min-w-11 p-0.5 rounded-full text-content-secondary hover:text-action-primary hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-help focus-visible:ring-2 focus-visible:ring-cyan-500"
        >
          <HelpCircle className="h-3.5 w-3.5" />
        </button>
      )}

      {/* Popover / Tooltip */}
      {isOpen && (
        <div
          id={tooltipId}
          role="tooltip"
          className={`absolute z-50 w-72 max-h-[60dvh] transition-none overflow-y-auto max-w-[calc(100vw-32px)] p-3.5 rounded-radius-lg shadow-dialog border border-border-default bg-surface-elevated text-left text-xs pointer-events-auto ${
            placement === 'top'
              ? 'bottom-full mb-2 left-1/2 -translate-x-1/2'
              : 'top-full mt-2 left-1/2 -translate-x-1/2'
          }`}
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-2 pb-2 mb-2 border-b border-slate-100 dark:border-slate-800">
            <div className="flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
              <Sparkles className="h-3.5 w-3.5 text-cyan-500 shrink-0" />
              <span>{title}</span>
            </div>
            <button
              type="button"
              onClick={() => {
                containerRef.current?.querySelector<HTMLElement>('[aria-expanded]')?.focus();
                close();
              }}
              className="max-md:min-h-11 max-md:min-w-11 inline-flex items-center justify-center text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-0.5 rounded-radius-sm"
              aria-label="Fechar ajuda"
            >
              <X className="h-3 w-3" />
            </button>
          </div>

          {/* Description ("O que é?") */}
          <div className="space-y-2 text-slate-600 dark:text-slate-300">
            <div>
              <span className="font-semibold text-slate-900 dark:text-slate-100 block text-xs uppercase tracking-wider mb-0.5">
                O que é:
              </span>
              <p className="text-xs leading-relaxed">{description}</p>
            </div>

            {/* Why It Matters ("Por que importa?") */}
            {whyItMatters && (
              <div>
                <span className="font-semibold text-cyan-800 dark:text-cyan-300 block text-xs uppercase tracking-wider mb-0.5">
                  Importância para a longevidade:
                </span>
                <p className="text-xs leading-relaxed">{whyItMatters}</p>
              </div>
            )}

            {/* Optimal Direction ("Direção Ótima") */}
            {optimalTarget && (
              <div className="pt-1.5 border-t border-slate-100 dark:border-slate-800/80 flex items-center justify-between text-xs">
                <span className="text-slate-500 dark:text-slate-400 font-medium">Referência / Direção:</span>
                <span className="font-semibold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-md">
                  {optimalTarget}
                </span>
              </div>
            )}
          </div>
        </div>
      )}
    </span>
  );
};
