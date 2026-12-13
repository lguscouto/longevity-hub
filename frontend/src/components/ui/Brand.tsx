import React from 'react';

export function PulseMark({ className = 'size-8 sm:size-9' }: { className?: string }) {
  return <img alt="" src="/longevidade-icon.svg" width="36" height="36"
    className={`shrink-0 brand-mark ${className}`} />;
}

export function Brand({ heading = false }: { heading?: boolean }) {
  const Name = heading ? 'h1' : 'div';
  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <PulseMark />
      <Name className="truncate text-base font-extrabold tracking-tight text-content-primary sm:text-lg">
        Longevidade <span className="text-brand">Hub</span>
      </Name>
    </div>
  );
}
