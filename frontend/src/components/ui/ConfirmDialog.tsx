import React, { useRef } from 'react';
import { AlertTriangle } from 'lucide-react';
import { Modal } from './Modal';
import { Button } from './Button';

export interface ConfirmDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  description?: React.ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  isDestructive?: boolean;
  loading?: boolean;
  icon?: React.ReactNode;
  keepActionsVisible?: boolean;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = 'Confirmar',
  cancelLabel = 'Cancelar',
  isDestructive = false,
  loading = false,
  icon,
  keepActionsVisible = false,
}) => {
  const cancelBtnRef = useRef<HTMLButtonElement>(null);

  const defaultIcon = isDestructive ? (
    <div className="h-10 w-10 rounded-xl bg-rose-500/10 text-rose-600 dark:text-rose-400 flex items-center justify-center shrink-0">
      <AlertTriangle className="h-5 w-5" />
    </div>
  ) : (
    <div className="h-10 w-10 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center shrink-0">
      <AlertTriangle className="h-5 w-5 text-amber-500" />
    </div>
  );

  const actions = (
    <div className={`flex flex-wrap items-center justify-end gap-2.5 ${keepActionsVisible ? '' : 'pt-3 border-t border-slate-100 dark:border-slate-800'}`}>
      <Button
        ref={cancelBtnRef}
        variant="outline"
        size="sm"
        onClick={onClose}
        disabled={loading}
      >
        {cancelLabel}
      </Button>
      <Button
        variant={isDestructive ? 'destructive' : 'primary'}
        size="sm"
        onClick={onConfirm}
        loading={loading}
        loadingText={confirmLabel}
      >
        {confirmLabel}
      </Button>
    </div>
  );

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      icon={icon || defaultIcon}
      size="sm"
      role="alertdialog"
      initialFocusRef={cancelBtnRef}
      closeButtonAriaLabel="Fechar diálogo de confirmação"
      footer={keepActionsVisible ? actions : undefined}
      className={keepActionsVisible ? 'max-sm:overflow-hidden' : undefined}
      contentClassName={keepActionsVisible ? 'max-sm:min-h-0 max-sm:shrink max-sm:overflow-y-auto' : undefined}
    >
      <div className="space-y-4">
        {description && (
          <div className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 leading-relaxed whitespace-pre-line">
            {description}
          </div>
        )}

        {!keepActionsVisible && actions}
      </div>
    </Modal>
  );
};
