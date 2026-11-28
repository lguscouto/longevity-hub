/**
 * Constrói a URL compartilhável do Portal do Personal Trainer preservando o protocolo
 * real configurado (`LONGEVIDADE_PUBLIC_URL` ou origem atual do navegador).
 */
export function buildPersonalPortalShareUrl(publicUrl?: string | null): string {
  const configured = publicUrl?.trim().replace(/\/+$/, '') ?? '';
  if (configured && /^https?:\/\//i.test(configured)) {
    return `${configured}/#personal`;
  }
  if (typeof window !== 'undefined') {
    const path = window.location.pathname === '/' ? '' : window.location.pathname;
    return `${window.location.origin}${path}#personal`;
  }
  return '#personal';
}

export function isLoopbackHostname(hostname?: string | null): boolean {
  if (!hostname) return false;
  return ['localhost', '127.0.0.1', '[::1]', '::1'].includes(hostname.toLowerCase());
}
