import type { ThemeMode } from '../store/themeStore';
import { asset } from './caminhos';

const SAO_PAULO_TIMEZONE = 'America/Sao_Paulo';

export function resolveBrandTheme(theme: ThemeMode = 'dark'): 'dark' | 'light' {
  if (theme === 'light' || theme === 'dark') {
    return theme;
  }
  if (typeof document !== 'undefined' && document.documentElement) {
    return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
  }
  if (typeof window !== 'undefined' && window.matchMedia) {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  return 'dark';
}

/**
 * Returns true exclusively during December (Brasília timezone),
 * ensuring seasonal Christmas branding turns off automatically in January.
 */
export function isChristmasSeason(referenceDate: Date = new Date()): boolean {
  try {
    const monthStr = new Intl.DateTimeFormat('en-US', {
      timeZone: SAO_PAULO_TIMEZONE,
      month: 'numeric',
    }).format(referenceDate);
    return Number(monthStr) === 12;
  } catch {
    return referenceDate.getMonth() === 11;
  }
}

export function getBrilhaLogoSrc(theme: ThemeMode = 'dark', referenceDate?: Date): string {
  const effectiveTheme = resolveBrandTheme(theme);
  if (isChristmasSeason(referenceDate)) {
    return effectiveTheme === 'light'
      ? asset('Logo/brilha-mais-logo-V3-light-natal.png')
      : asset('Logo/brilha-mais-logo-V3-natal.png');
  }
  return effectiveTheme === 'light' ? asset('Logo/brilha-mais-logo-V3-light.svg') : asset('Logo/brilha-mais-logo-V3.svg');
}

export function getBrilhaLogoFallbackSrc(
  theme: ThemeMode = 'dark',
  preferTrimmedDark = false
): string {
  const effectiveTheme = resolveBrandTheme(theme);
  if (effectiveTheme === 'light') {
    return asset('Logo/brilha-mais-logo-V3-light.png');
  }
  return preferTrimmedDark ? asset('Logo/brilha-mais-logo-V3-trimmed.png') : asset('Logo/brilha-mais-logo-V3.png');
}
