import React, { useEffect, useMemo } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  Trophy,
  Users,
  Settings,
  User,
  Sun,
  Moon,
  LogOut,
  Bell,
  HelpCircle,
  ChevronRight
} from 'lucide-react';
import { useAuthStore, isSupervisorAdminUser } from '../../store/authStore';
import { useThemeStore } from '../../store/themeStore';
import { useAlertStore } from '../../store/alertStore';
import {
  useSupervisorScopeStore,
  buildSupervisorCityOptions,
} from '../../store/supervisorScopeStore';
import { toTitleCase } from '../../utils/stringFormatters';
import { getBrilhaLogoFallbackSrc, getBrilhaLogoSrc, isChristmasSeason } from '../../utils/brandLogo';

export const DesktopSidebar: React.FC = () => {
  const natalAtivo = isChristmasSeason();
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuthStore();
  const { theme, setTheme } = useThemeStore();
  const { openDrawer, openHelpCenter, totalNaoLidos } = useAlertStore();
  const {
    selectedBase,
    selectedCidade,
    contexto,
    loadingContexto,
    isSidebarExpanded,
    fetchContexto,
    setSelectedBase,
    setSidebarExpanded,
    toggleSidebarExpanded,
    resetScope,
  } = useSupervisorScopeStore();

  const isAdmin = user?.cargo === 'Administrador' || user?.cargo === 'Admin' || user?.cargo === 'Super Administrador' || ['ADMINISTRADOR', 'ADMIN'].includes((user?.role || '').toUpperCase());
  const isModerador = ['MODERADOR', 'ROLE_MODERADOR'].includes((user?.role || '').toUpperCase()) || user?.cargo === 'Moderador';
  const isSupervisor = ['SUPERVISOR', 'ROLE_SUPERVISOR'].includes((user?.role || '').toUpperCase()) || user?.cargo === 'Supervisor' || user?.cargo === 'Supervisor de Campo';
  const isSupervisorAdmin = isSupervisorAdminUser(user);
  const isGestor = isAdmin || isModerador || isSupervisor;

  useEffect(() => {
    if (isSupervisorAdmin) {
      fetchContexto();
    }
  }, [isSupervisorAdmin, fetchContexto]);

  const cityOptions = useMemo(
    () => buildSupervisorCityOptions(contexto?.bases || []),
    [contexto?.bases]
  );

  const handleLogout = async () => {
    resetScope();
    await logout();
    navigate('/login');
  };

  return (
    <div className="h-full flex flex-col justify-between min-h-0">
      <div className="flex-1 min-h-0 overflow-y-auto scrollbar-subtle space-y-3 xl:space-y-4 2xl:space-y-6 pr-0.5">

        {/* 1. Logotipo Oficial Brilha+ (V3) com Linha Divisória e Suporte a Temas */}
        <div className="pb-2.5 xl:pb-3 2xl:pb-3.5 border-b border-light-borderStrong dark:border-border">
          <div
            onClick={() => navigate('/dashboard')}
            className="flex items-center justify-center cursor-pointer group select-none px-1 pt-1"
            title="Brilha+ Início"
          >
            <img
              src={getBrilhaLogoSrc(theme)}
              alt="Brilha+"
              className={`w-full h-auto object-contain transition-all duration-300 group-hover:scale-105 select-none drop-shadow-[0_2px_8px_rgba(0,0,0,0.12)] dark:drop-shadow-glow-primary ${
                natalAtivo ? 'max-w-[180px] max-h-[44px]' : 'max-w-[165px] max-h-[35px]'
              }`}
              onError={(e) => {
                e.currentTarget.onerror = null;
                e.currentTarget.src = getBrilhaLogoFallbackSrc(theme);
              }}
            />
          </div>
        </div>

        {/* 2. Card do Usuário Logado */}
        <div className="flex flex-col items-center text-center p-2.5 xl:p-3 2xl:p-3.5 bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border rounded-2xl shadow-sm">
          <div className="w-11 h-11 xl:w-12 xl:h-12 2xl:w-[62px] 2xl:h-[62px] rounded-full bg-light-surface dark:bg-surface border-2 border-primary/40 p-0.5 shadow-md mb-1.5 2xl:mb-2 overflow-hidden flex items-center justify-center">
            {user?.fotoPerfil ? (
              <img src={user.fotoPerfil} alt="Perfil" className="w-full h-full object-cover rounded-full" />
            ) : (
              <div className="w-full h-full rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold text-base">
                {user?.nomeCompleto?.charAt(0) || 'U'}
              </div>
            )}
          </div>
          <h2 className="text-xs font-bold text-light-text-main dark:text-text-main truncate w-full" title={user?.nomeCompleto}>
            {user?.nomeCompleto ? toTitleCase(user.nomeCompleto) : 'Usuário'}
          </h2>
          <span className="mt-1 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-primary/10 text-primary border border-primary/30">
            {isModerador ? 'Moderador' : isSupervisor ? 'Supervisor' : (user?.cargo || 'Técnico de Campo')}
          </span>
          <button
            onClick={() => navigate('/profile')}
            className="mt-1.5 2xl:mt-2 text-[10px] text-light-text-muted dark:text-text-muted hover:text-primary transition-colors font-medium cursor-pointer"
          >
            Ver Perfil
          </button>
        </div>

        {/* 3. Menu de Navegação Vertical */}
        <nav className="space-y-1 2xl:space-y-1.5">
          {/* Dashboard */}
          <div>
            <button
              onClick={() => {
                if (isSupervisorAdmin) {
                  if (location.pathname !== '/dashboard') {
                    setSidebarExpanded(true);
                    navigate('/dashboard');
                  } else {
                    toggleSidebarExpanded();
                  }
                } else {
                  navigate('/dashboard');
                }
              }}
              className={`w-full flex items-center justify-between gap-2 px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${location.pathname === '/dashboard' || location.pathname === '/'
                ? 'bg-primary/15 text-primary border border-primary/30 shadow-sm shadow-primary/10'
                : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover'
                }`}
            >
              <div className="flex items-center gap-3 min-w-0">
                <LayoutDashboard
                  size={18}
                  className={
                    location.pathname === '/dashboard' ||
                      location.pathname === '/' ? 'text-primary shrink-0' : 'text-light-text-muted dark:text-text-muted shrink-0'}
                />
                <span>Dashboard</span>
              </div>
              {isSupervisorAdmin && (
                <ChevronRight
                  size={14}
                  className={`shrink-0 transition-transform duration-150 ${isSidebarExpanded ? 'rotate-90 text-primary' : 'opacity-65'}`}
                />
              )}
            </button>

            {/* Submenu inline simplificado exclusivo para Supervisor (ADMINISTRADOR) */}
            {isSupervisorAdmin && isSidebarExpanded && (
              <div className="mt-1 ml-4 pl-2.5 border-l border-light-borderStrong/70 dark:border-border/70 space-y-0.5">
                {/* Item Visão geral com tooltip ao passar o mouse */}
                <div className="relative group/visao">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedBase(null, null);
                      if (location.pathname !== '/dashboard') {
                        navigate('/dashboard');
                      }
                    }}
                    className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-xs transition-all cursor-pointer text-left ${
                      selectedBase === null && !selectedCidade
                        ? 'bg-primary/15 text-primary font-bold'
                        : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover font-medium'
                    }`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                        selectedBase === null && !selectedCidade ? 'bg-primary' : 'bg-current opacity-45'
                      }`}
                    />
                    <span className="truncate">Visão geral</span>
                  </button>
                  <div
                    role="tooltip"
                    className="pointer-events-none opacity-0 group-hover/visao:opacity-100 transition-opacity duration-150 absolute left-2 top-full mt-1 z-50 px-2.5 py-1 rounded-lg bg-slate-900 dark:bg-slate-800 text-white text-[10px] font-medium whitespace-nowrap shadow-lg border border-white/10"
                  >
                    Consolidação de todas as bases
                  </div>
                </div>

                {/* Lista vertical limpa de Cidades */}
                <div className="max-h-52 overflow-y-auto scrollbar-subtle space-y-0.5 pr-0.5">
                  {loadingContexto && cityOptions.length === 0 ? (
                    <div className="px-2.5 py-1.5 text-[11px] text-light-text-muted dark:text-text-muted">
                      Carregando...
                    </div>
                  ) : (
                    cityOptions.map((item) => {
                      const isItemActive =
                        selectedBase === item.ctCodigo &&
                        ((!item.cidade && !selectedCidade) ||
                          (Boolean(item.cidade) &&
                            selectedCidade?.toUpperCase() === item.cidade?.toUpperCase()));
                      return (
                        <button
                          key={item.key}
                          type="button"
                          onClick={() => {
                            setSelectedBase(item.ctCodigo, item.cidade);
                            if (location.pathname !== '/dashboard') {
                              navigate('/dashboard');
                            }
                          }}
                          className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-xs transition-all cursor-pointer text-left ${
                            isItemActive
                              ? 'bg-primary/15 text-primary font-bold'
                              : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover font-medium'
                          }`}
                        >
                          <span
                            className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                              isItemActive ? 'bg-primary' : 'bg-current opacity-35'
                            }`}
                          />
                          <span className="truncate">{item.displayLabel}</span>
                        </button>
                      );
                    })
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Ranking (Somente Supervisores, Moderadores e Administradores) */}
          {isGestor && (
            <button
              onClick={() => navigate('/ranking')}
              className={`w-full flex items-center gap-3 px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${location.pathname === '/ranking'
                ? 'bg-primary/15 text-primary border border-primary/30 shadow-sm shadow-primary/10'
                : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover'
                }`}
            >
              <Trophy size={18} className={location.pathname === '/ranking' ? 'text-primary' : 'text-light-text-muted dark:text-text-muted'} />
              <span>Ranking</span>
            </button>
          )}

          {/* Supervisão (Preservada integralmente para Moderadores e Coordenadores; unificada no Dashboard para Supervisor ADMINISTRADOR) */}
          {(isAdmin || isModerador || isSupervisor) && !isSupervisorAdmin && (
            <button
              onClick={() => navigate('/supervisao')}
              className={`w-full flex items-center gap-3 px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${location.pathname === '/supervisao'
                ? 'bg-primary/15 text-primary border border-primary/30 shadow-sm shadow-primary/10'
                : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover'
                }`}
            >
              <Users size={18} className={location.pathname === '/supervisao' ? 'text-primary' : 'text-light-text-muted dark:text-text-muted'} />
              <span>Supervisão</span>
            </button>
          )}

          {/* Configurações (se Moderador ou Supervisor) */}
          {(isAdmin || isModerador || isSupervisor) && (
            <button
              onClick={() => navigate('/configuracoes')}
              className={`w-full flex items-center gap-3 px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${location.pathname === '/configuracoes'
                ? 'bg-primary/15 text-primary border border-primary/30 shadow-sm shadow-primary/10'
                : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover'
                }`}
            >
              <Settings size={18} className={location.pathname === '/configuracoes' ? 'text-primary' : 'text-light-text-muted dark:text-text-muted'} />
              <span>Configurações</span>
            </button>
          )}

          {/* Central de Ajuda & Regras */}
          <button
            onClick={() => openHelpCenter('regras')}
            className="w-full flex items-center gap-3 px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover"
            title="Manual de Regras, FAQ e Suporte"
          >
            <HelpCircle size={18} className="text-light-text-muted dark:text-text-muted" />
            <span>Central de Ajuda</span>
          </button>

          {/* Notificações / Alertas */}
          <button
            onClick={openDrawer}
            className="w-full flex items-center justify-between px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover"
            title="Central de Alertas e Notificações"
          >
            <div className="flex items-center gap-3">
              <Bell size={18} className="text-light-text-muted dark:text-text-muted" />
              <span>Notificações</span>
            </div>
            {totalNaoLidos > 0 && (
              <span className="min-w-[18px] h-4 px-1.5 bg-rose-500 text-white text-[9px] font-black rounded-full flex items-center justify-center animate-pulse">
                {totalNaoLidos}
              </span>
            )}
          </button>

          {/* Perfil */}
          <button
            onClick={() => navigate('/profile')}
            className={`w-full flex items-center gap-3 px-3 py-1.5 xl:px-3.5 xl:py-2 2xl:py-2.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${location.pathname === '/profile'
              ? 'bg-primary/15 text-primary border border-primary/30 shadow-sm shadow-primary/10'
              : 'text-light-text-secondary dark:text-text-muted hover:text-primary hover:bg-light-surface-hover dark:hover:bg-surface-hover'
              }`}
          >
            <User size={18} className={location.pathname === '/profile' ? 'text-primary' : 'text-light-text-muted dark:text-text-muted'} />
            <span>Perfil</span>
          </button>
        </nav>
      </div>

      {/* 4. Rodapé da Sidebar: Logo Positivo (acima da linha) + Linha Divisória + Sair e Toggle Tema */}
      <div className="shrink-0 pt-2 space-y-2 2xl:space-y-3">
        {/* Logotipo Positivo Tecnologia Oficial (tamanho aumentado para destaque e nitidez) */}
        <div className="flex items-center justify-center px-2 py-0.5 2xl:py-1.5">
          <img
            src="/Logo/positivo_tecnologia.png"
            alt="Positivo Tecnologia"
            className="h-9 xl:h-11 2xl:h-14 w-auto max-w-[200px] object-contain dark:filter-none filter brightness-0 dark:brightness-100 opacity-95 hover:opacity-100 transition-all select-none"
          />
        </div>

        {/* Linha Divisória e Ações */}
        <div className="pt-2 2xl:pt-3 border-t border-light-borderStrong dark:border-border space-y-1.5 2xl:space-y-2">
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2.5 px-3 py-1.5 2xl:py-2 rounded-xl text-xs font-semibold text-light-text-muted dark:text-text-muted hover:text-red-400 hover:bg-red-500/10 transition-colors cursor-pointer"
          >
            <LogOut size={16} />
            <span>Sair</span>
          </button>

          <div className="flex items-center justify-between px-2 pt-0.5">
            <span className={`text-[10px] font-bold ${theme === 'light' ? 'text-primary font-extrabold' : 'text-light-text-muted dark:text-text-muted'}`}>Light</span>
            <button
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              className="w-11 h-5 bg-slate-200 dark:bg-surface-hover rounded-full p-0.5 border border-light-borderStrong dark:border-border flex items-center transition-colors cursor-pointer relative"
              title="Alternar Tema"
            >
              <div
                className={`w-4 h-4 rounded-full bg-primary flex items-center justify-center text-slate-950 transition-transform duration-300 ${theme === 'dark' ? 'translate-x-5' : 'translate-x-0'
                  }`}
              >
                {theme === 'dark' ? <Moon size={10} /> : <Sun size={10} />}
              </div>
            </button>
            <span className={`text-[10px] font-bold ${theme === 'dark' ? 'text-primary font-extrabold' : 'text-light-text-muted dark:text-text-muted'}`}>Dark</span>
          </div>
        </div>
      </div>
    </div>
  );
};
