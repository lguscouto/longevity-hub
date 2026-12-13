import React from 'react';

export type StatusVariant = 'success' | 'warning' | 'error' | 'info' | 'neutral';

export interface StatusBadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: StatusVariant;
  size?: 'sm' | 'md';
  dot?: boolean;
  children: React.ReactNode;
}

const variantStyles: Record<StatusVariant, { badge: string; dot: string }> = {
  success: { badge: 'bg-surface-canvas text-state-favorable border-state-favorable/30', dot: 'bg-state-favorable' },
  warning: { badge: 'bg-surface-canvas text-state-attention border-state-attention/30', dot: 'bg-state-attention' },
  error: { badge: 'bg-surface-canvas text-state-alert border-state-alert/30', dot: 'bg-state-alert' },
  info: { badge: 'bg-surface-canvas text-data-derived border-data-derived/30', dot: 'bg-data-derived' },
  neutral: { badge: 'bg-surface-canvas text-state-missing border-border-default', dot: 'bg-state-missing' },
};

const sizeStyles = {
  sm: 'text-xs px-2.5 py-0.5 rounded-radius-sm',
  md: 'text-xs sm:text-sm px-3 py-1 rounded-radius-sm font-semibold',
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  variant = 'neutral',
  size = 'sm',
  dot = false,
  children,
  className = '',
  ...props
}) => {
  const styles = variantStyles[variant];

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-semibold border select-none ${styles.badge} ${sizeStyles[size]} ${className}`}
      {...props}
    >
      {dot && <span className={`h-1.5 w-1.5 rounded-full ${styles.dot} shrink-0`} aria-hidden="true" />}
      <span>{children}</span>
    </span>
  );
};
