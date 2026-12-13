import React from 'react';
import { LucideIcon, RefreshCw } from 'lucide-react';
import { variantClasses, type ButtonVariant } from './buttonVariants';

export interface IconButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon: LucideIcon;
  'aria-label': string;
  variant?: ButtonVariant;
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
}

const sizeClasses = {
  sm: 'h-8 w-8 min-h-[32px] min-w-[32px] rounded-radius-md p-1.5 after:absolute after:-inset-1.5 md:after:hidden',
  md: 'h-10 w-10 min-h-[40px] min-w-[40px] rounded-radius-md p-2.5 after:absolute after:-inset-0.5 md:after:hidden',
  lg: 'h-12 w-12 min-h-[48px] min-w-[48px] rounded-radius-md p-3',
};

const iconSizes = {
  sm: 'h-4 w-4',
  md: 'h-5 w-5',
  lg: 'h-6 w-6',
};

export const IconButton = React.forwardRef<HTMLButtonElement, IconButtonProps>(
  (
    {
      icon: Icon,
      'aria-label': ariaLabel,
      variant = 'ghost',
      size = 'md',
      loading = false,
      disabled,
      className = '',
      ...props
    },
    ref
  ) => {
    const isDisabled = disabled || loading;

    return (
      <button
        ref={ref}
        type="button"
        aria-label={ariaLabel}
        title={props.title || ariaLabel}
        disabled={isDisabled}
        className={`relative inline-flex font-bold items-center justify-center transition-colors select-none shrink-0 ${
          variantClasses[variant]
        } ${sizeClasses[size]} ${
          isDisabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'
        } focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none focus-visible:ring-offset-2 focus-visible:ring-offset-surface-panel ${className}`}
        {...props}
      >
        {loading ? (
          <RefreshCw className={`${iconSizes[size]} animate-spin`} aria-hidden="true" />
        ) : (
          <Icon className={iconSizes[size]} aria-hidden="true" />
        )}
      </button>
    );
  }
);

IconButton.displayName = 'IconButton';
