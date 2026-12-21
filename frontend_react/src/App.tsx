import { BrowserRouter } from 'react-router-dom';
import { BASENAME } from './utils/caminhos';
import { useEffect } from 'react';
import AppRoutes from './navigation/AppRoutes';
import { useThemeStore } from './store/themeStore';
import { useAuthStore } from './store/authStore';
import { useSessionHeartbeat } from './hooks/useSessionHeartbeat';
import { useInactivityTimeout } from './hooks/useInactivityTimeout';
import { Toaster } from 'react-hot-toast';

export default function App() {
  useSessionHeartbeat();
  useInactivityTimeout();
  const { theme, initializeTheme } = useThemeStore();
  const { hydrate } = useAuthStore();

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  useEffect(() => {
    initializeTheme();
  }, [initializeTheme]);

  useEffect(() => {
    const root = document.documentElement;
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');

    const applyTheme = () => {
      if (theme === 'dark' || (theme === 'system' && mediaQuery.matches)) {
        root.classList.add('dark');
      } else {
        root.classList.remove('dark');
      }
    };

    applyTheme();

    const listener = () => applyTheme();
    mediaQuery.addEventListener('change', listener);
    window.addEventListener('resize', listener);

    return () => {
      mediaQuery.removeEventListener('change', listener);
      window.removeEventListener('resize', listener);
    };
  }, [theme]);

  return (
    <BrowserRouter basename={BASENAME}>
      {/* 
        Aqui no App.tsx ficam apenas os Providers globais da aplicação.
        Ex: BrowserRouter, AuthProvider, QueryClientProvider, ThemeProvider.
      */}
      <Toaster position="bottom-right" />
      <AppRoutes />
    </BrowserRouter>
  );
}
