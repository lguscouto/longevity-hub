import { describe, expect, it } from 'vitest';
import { buildPersonalPortalShareUrl, isLoopbackHostname } from './shareUrl';

describe('shareUrl', () => {
  it('prefers explicit publicUrl and preserves https without downgrade', () => {
    expect(buildPersonalPortalShareUrl('https://saude.exemplo.com/')).toBe(
      'https://saude.exemplo.com/#personal'
    );
    expect(buildPersonalPortalShareUrl('http://longevidade.local:8887')).toBe(
      'http://longevidade.local:8887/#personal'
    );
  });

  it('falls back to window.location.origin when publicUrl is omitted or invalid', () => {
    const expectedOrigin = window.location.origin;
    expect(buildPersonalPortalShareUrl(null)).toBe(`${expectedOrigin}#personal`);
    expect(buildPersonalPortalShareUrl('   ')).toBe(`${expectedOrigin}#personal`);
    expect(buildPersonalPortalShareUrl('javascript:alert(1)')).toBe(`${expectedOrigin}#personal`);
  });

  it('detects loopback hostnames reliably', () => {
    expect(isLoopbackHostname('localhost')).toBe(true);
    expect(isLoopbackHostname('127.0.0.1')).toBe(true);
    expect(isLoopbackHostname('::1')).toBe(true);
    expect(isLoopbackHostname('[::1]')).toBe(true);
    expect(isLoopbackHostname('longevidade.local')).toBe(false);
    expect(isLoopbackHostname(null)).toBe(false);
  });
});
