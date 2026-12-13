import React, { forwardRef } from 'react';

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  error?: boolean | string;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className = '', error, id, ...props }, ref) => {
    const hasError = Boolean(error);
    const errorId = typeof error === 'string' && id ? `${id}-error` : undefined;

    return (
      <textarea
        ref={ref}
        id={id}
        aria-invalid={hasError ? 'true' : undefined}
        aria-describedby={errorId}
        className={`w-full p-3 rounded-radius-md text-xs sm:text-sm font-medium transition-all resize-y min-h-[80px]
          bg-surface-panel
          text-content-primary
          placeholder:text-content-secondary
          disabled:opacity-60 disabled:cursor-not-allowed
          ${
            hasError
              ? 'border-2 border-rose-500 dark:border-rose-500 focus-visible:ring-2 focus-visible:ring-rose-500/20 focus-visible:outline-none'
              : 'border border-border-strong focus:border-border-focus focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:outline-none'
          }
          ${className}`}
        {...props}
      />
    );
  }
);

Textarea.displayName = 'Textarea';
