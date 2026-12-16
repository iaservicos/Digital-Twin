import { create } from 'zustand';

export type ThemeMode = 'light' | 'dark' | 'system';

const USER_THEME_PREFIX = 'brilhamais_theme_user_';

function isGerenteRole(role?: string, cargo?: string): boolean {
  const roleUp = (role || '').trim().toUpperCase();
  const cargoUp = (cargo || '').trim().toUpperCase();
  return roleUp === 'GERENTE' || roleUp === 'ROLE_GERENTE' || cargoUp === 'GERENTE';
}

interface ThemeState {
  theme: ThemeMode;
  activeUserKey: string | null;
  backgroundDistortion: boolean;
  setTheme: (theme: ThemeMode) => void;
  setBackgroundDistortion: (enabled: boolean) => void;
  toggleBackgroundDistortion: () => void;
  initializeTheme: () => void;
  syncThemeForUser: (user?: { matricula?: string; role?: string; cargo?: string } | null) => void;
}

export const useThemeStore = create<ThemeState>((set, get) => ({
  theme: 'dark', // Valor padrão oficial (tema escuro cyber digital twin)
  activeUserKey: null,
  backgroundDistortion: localStorage.getItem('brilhamais_bg_distortion') !== 'false', // Padrão: true

  setTheme: (theme: ThemeMode) => {
    const activeKey = get().activeUserKey;
    localStorage.setItem('brilhamais_theme', theme);
    if (activeKey) {
      localStorage.setItem(`${USER_THEME_PREFIX}${activeKey}`, theme);
    }
    set({ theme });
  },

  setBackgroundDistortion: (enabled: boolean) => {
    localStorage.setItem('brilhamais_bg_distortion', String(enabled));
    set({ backgroundDistortion: enabled });
  },

  toggleBackgroundDistortion: () => {
    const nextState = !get().backgroundDistortion;
    localStorage.setItem('brilhamais_bg_distortion', String(nextState));
    set({ backgroundDistortion: nextState });
  },

  syncThemeForUser: (user) => {
    if (!user) {
      const fallback = localStorage.getItem('brilhamais_theme') as ThemeMode;
      set({
        activeUserKey: null,
        theme: fallback && ['light', 'dark', 'system'].includes(fallback) ? fallback : 'dark',
      });
      return;
    }

    const mat = (user.matricula || '').trim().toUpperCase();
    const userStorageKey = mat ? `${USER_THEME_PREFIX}${mat}` : null;
    const savedForUser = userStorageKey ? (localStorage.getItem(userStorageKey) as ThemeMode) : null;

    if (savedForUser && ['light', 'dark', 'system'].includes(savedForUser)) {
      set({ theme: savedForUser, activeUserKey: mat || null });
      return;
    }

    if (isGerenteRole(user.role, user.cargo)) {
      // Perfil Gerente inicia por padrão no modo claro, mantendo toggle livre para modo escuro
      set({ theme: 'light', activeUserKey: mat || null });
      return;
    }

    const storedGlobal = localStorage.getItem('brilhamais_theme') as ThemeMode;
    set({
      theme: storedGlobal && ['light', 'dark', 'system'].includes(storedGlobal) ? storedGlobal : 'dark',
      activeUserKey: mat || null,
    });
  },

  initializeTheme: () => {
    const activeKey = get().activeUserKey;
    if (activeKey) {
      const savedForUser = localStorage.getItem(`${USER_THEME_PREFIX}${activeKey}`) as ThemeMode;
      if (savedForUser && ['light', 'dark', 'system'].includes(savedForUser)) {
        set({ theme: savedForUser });
      }
    } else {
      const storedTheme = localStorage.getItem('brilhamais_theme') as ThemeMode;
      if (storedTheme && ['light', 'dark', 'system'].includes(storedTheme)) {
        set({ theme: storedTheme });
      } else {
        set({ theme: 'dark' });
      }
    }

    const storedDistortion = localStorage.getItem('brilhamais_bg_distortion');
    if (storedDistortion !== null) {
      set({ backgroundDistortion: storedDistortion !== 'false' });
    }
  }
}));

