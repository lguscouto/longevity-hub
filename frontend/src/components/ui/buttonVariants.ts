export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'destructive';

export const variantClasses: Record<ButtonVariant, string> = {
  primary: 'bg-action-primary text-content-inverse border border-transparent hover:bg-action-hover active:bg-action-pressed',
  secondary: 'bg-surface-muted text-content-primary border border-transparent hover:bg-surface-tint hover:text-action-primary active:border-border-focus',
  outline: 'bg-transparent text-content-primary border border-border-strong hover:bg-surface-tint hover:text-action-primary active:border-border-focus',
  ghost: 'bg-transparent text-content-secondary border border-transparent hover:bg-surface-tint hover:text-action-primary active:bg-surface-muted',
  destructive: 'bg-state-alert text-content-inverse border border-transparent hover:brightness-95 active:brightness-90',
};
