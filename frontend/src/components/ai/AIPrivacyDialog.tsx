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
      keepActionsVisible
      description={
        pending ? (
          <div className="bio-intelligence-theme copilot-review">
            <p>
              Revise os dados que serão compartilhados com o serviço de IA escolhido.
            </p>
            {pending.actionLabel && (
              <p className="text-content-secondary">
                O que você está fazendo: <strong>{pending.actionLabel}</strong>
              </p>
            )}
            <dl className="copilot-review-context">
              <div><dt>Serviço</dt><dd>{pending.preview.provider.toUpperCase()}</dd></div>
              <div><dt>Modelo</dt><dd>{pending.preview.model}</dd></div>
              <div><dt>Janela do contexto</dt><dd>{pending.preview.time_window && TIME_WINDOW_LABELS[pending.preview.time_window] || 'Não informada'}</dd></div>
              <div><dt>Privacidade</dt><dd>{PRIVACY_MODE_LABELS[privacyMode]}</dd></div>
            </dl>
            <p className="text-content-secondary">
              {PRIVACY_MODE_DESCRIPTIONS[privacyMode]} {PRIVACY_HISTORY_DESCRIPTIONS[privacyMode]}
            </p>
            <p>Confira a mensagem que será enviada. Mudanças nos dados ou nas configurações exigem uma nova revisão.</p>
            <pre tabIndex={0} aria-label="Mensagem que será enviada" className="copilot-review-payload">{pending.preview.user_prompt}</pre>
            <details>
              <summary>Instruções de sistema</summary>
              <pre tabIndex={0} aria-label="Instruções de sistema que serão enviadas" className="copilot-review-payload copilot-review-system">{pending.preview.system_prompt}</pre>
            </details>
          </div>
        ) : undefined
      }
      confirmLabel="Enviar e continuar"
      cancelLabel="Cancelar"
    />
  );
};
