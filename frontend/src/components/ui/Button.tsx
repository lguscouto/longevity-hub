import React from 'react';
import { LucideIcon, RefreshCw } from 'lucide-react';

import { variantClasses, type ButtonVariant } from './buttonVariants';
export type { ButtonVariant } from './buttonVariants';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  loadingText?: string;
  leftIcon?: React.ComponentType<{ className?: string }> | LucideIcon;
  rightIcon?: React.ComponentType<{ className?: string }> | LucideIcon;
}

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'px-3 py-1.5 text-xs min-h-[36px] rounded-radius-md gap-1.5 after:absolute after:-inset-y-1 md:after:hidden',
  md: 'px-4 py-2 text-xs sm:text-sm min-h-[40px] rounded-radius-md gap-2 after:absolute after:-inset-y-0.5 md:after:hidden',
  lg: 'px-5 py-2.5 text-sm sm:text-base min-h-[48px] rounded-radius-md gap-2.5',
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      children,
      variant = 'secondary',
      size = 'md',
      loading = false,
      loadingText,
      leftIcon: LeftIcon,
      rightIcon: RightIcon,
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
        disabled={isDisabled}
        className={`relative inline-flex font-bold items-center justify-center transition-colors select-none shrink-0 ${
          variantClasses[variant]
        } ${sizeClasses[size]} ${
          isDisabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'
        } focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none focus-visible:ring-offset-2 focus-visible:ring-offset-surface-panel ${className}`}
        {...props}
      >
        {loading ? (
          <RefreshCw className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
        ) : (
          LeftIcon && <LeftIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
        )}
        <span>{loading && loadingText ? loadingText : children}</span>
        {!loading && RightIcon && <RightIcon className="h-4 w-4 shrink-0" aria-hidden="true" />}
      </button>
    );
  }
);

Button.displayName = 'Button';
