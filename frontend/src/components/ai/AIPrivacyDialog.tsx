import React from 'react';
import { ConfirmDialog } from '../ui';
import { TIME_WINDOW_LABELS, normalizePrivacyMode, PRIVACY_HISTORY_DESCRIPTIONS, PRIVACY_MODE_DESCRIPTIONS, PRIVACY_MODE_LABELS } from './types';
import type { PendingAIReview } from './useAIContextReview';

export interface AIPrivacyDialogProps {
  pending: PendingAIReview | null;
  onDecision: (confirmed: boolean) => void;
}

export const AIPrivacyDialog: React.FC<AIPrivacyDialogProps> = ({
  pending,
  onDecision,
}) => {
  const privacyMode = normalizePrivacyMode(pending?.preview.privacy_mode);
  return (
    <ConfirmDialog
      isOpen={Boolean(pending)}
      onClose={() => onDecision(false)}
      onConfirm={() => onDecision(true)}
      title="Enviar dados para a IA?"
      description={
        pending ? (
          <div className="space-y-3 text-xs">
            <p>
              Para gerar esta análise, alguns dos seus dados serão enviados ao serviço de IA escolhido. Confira abaixo o que será compartilhado antes de continuar.
            </p>
            {pending.actionLabel && (
              <p className="text-slate-600 dark:text-slate-400">
                O que você está fazendo: <strong>{pending.actionLabel}</strong>
              </p>
            )}
            <div className="p-3 rounded-radius-sm bg-slate-100 dark:bg-slate-800 space-y-1 font-mono text-xs [overflow-wrap:anywhere]">
              <div>
                <strong>Serviço:</strong> {pending.preview.provider.toUpperCase()}
              </div>
              <div>
                <strong>Modelo:</strong> {pending.preview.model}
              </div>
              <div>
                <strong>Janela do contexto:</strong> {pending.preview.time_window && TIME_WINDOW_LABELS[pending.preview.time_window] || 'Não informada'}
              </div>
              <div>
                <strong>Privacidade:</strong> {PRIVACY_MODE_LABELS[privacyMode]}
              </div>
            </div>
            <p className="text-slate-500 dark:text-slate-400">
              {PRIVACY_MODE_DESCRIPTIONS[privacyMode]} {PRIVACY_HISTORY_DESCRIPTIONS[privacyMode]}
            </p>
            <p>Confira a mensagem que será enviada. Mudanças nos dados ou nas configurações exigem uma nova revisão.</p>
            <pre tabIndex={0} aria-label="Mensagem que será enviada" className="whitespace-pre-wrap break-words max-h-48 overflow-auto p-2 rounded-radius-sm bg-slate-100 dark:bg-slate-900">{pending.preview.user_prompt}</pre>
            <details>
              <summary>Instruções de sistema</summary>
              <pre tabIndex={0} aria-label="Instruções de sistema que serão enviadas" className="whitespace-pre-wrap break-words max-h-32 overflow-auto">{pending.preview.system_prompt}</pre>
            </details>
          </div>
        ) : undefined
      }
      confirmLabel="Enviar e continuar"
      cancelLabel="Cancelar"
    />
  );
};
