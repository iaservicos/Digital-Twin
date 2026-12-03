import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import {
  useSupervisorScopeStore,
  buildSupervisorCityOptions,
} from '../../store/supervisorScopeStore';
import { useAuthStore, isSupervisorAdminUser } from '../../store/authStore';

export const BaseAtpSelectorPopover: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const isSupervisorAdmin = isSupervisorAdminUser(user);

  const {
    contexto,
    loadingContexto,
    selectedBase,
    selectedCidade,
    isBaseMenuOpen,
    fetchContexto,
    setSelectedBase,
    closeBaseMenu,
  } = useSupervisorScopeStore();

  const [cityFilter, setCityFilter] = useState('');
  const sheetRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isSupervisorAdmin && isBaseMenuOpen && !contexto) {
      fetchContexto();
    }
    if (!isBaseMenuOpen) {
      setCityFilter('');
    }
  }, [isSupervisorAdmin, isBaseMenuOpen, contexto, fetchContexto]);

  useEffect(() => {
    if (!isBaseMenuOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        closeBaseMenu();
      }
    };
    const handlePointerDown = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (sheetRef.current?.contains(target)) return;
      if (target.closest('[data-supervisor-dashboard-trigger="true"]')) return;
      closeBaseMenu();
    };

    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handlePointerDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handlePointerDown);
    };
  }, [isBaseMenuOpen, closeBaseMenu]);

  const cityOptions = useMemo(
    () => buildSupervisorCityOptions(contexto?.bases || []),
    [contexto?.bases]
  );

  if (!isSupervisorAdmin || !isBaseMenuOpen || typeof document === 'undefined') {
    return null;
  }

  const handleSelect = (ctCodigo: string | null, cidade: string | null = null) => {
    setSelectedBase(ctCodigo, cidade);
    closeBaseMenu();
    navigate('/dashboard');
  };

  const q = cityFilter.trim().toLowerCase();
  const filteredCities = q
    ? cityOptions.filter((c) => c.displayLabel.toLowerCase().includes(q))
    : cityOptions;

  // Exibido exclusivamente em viewport mobile (< lg); no desktop o submenu fica inline na DesktopSidebar
  return createPortal(
    <div className="fixed inset-0 z-[90] lg:hidden pointer-events-none">
      <div
        className="fixed inset-0 bg-black/45 backdrop-blur-[2px] pointer-events-auto animate-in fade-in duration-150"
        onClick={closeBaseMenu}
      />

      <div
        ref={sheetRef}
        className="pointer-events-auto fixed left-3 right-3 bottom-20 max-h-[64vh] flex flex-col overflow-hidden rounded-2xl bg-light-surface/95 dark:bg-surface/95 backdrop-blur-xl border border-light-borderStrong/80 dark:border-border shadow-2xl animate-in fade-in slide-in-from-bottom-4"
      >
        {cityOptions.length > 8 && (
          <div className="p-2.5 border-b border-light-border/70 dark:border-border/70">
            <div className="relative">
              <Search
                size={13}
                className="absolute left-2.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none"
              />
              <input
                type="text"
                value={cityFilter}
                onChange={(e) => setCityFilter(e.target.value)}
                placeholder="Filtrar cidade..."
                className="w-full bg-light-background/80 dark:bg-background/70 border border-light-borderStrong/70 dark:border-border text-xs font-semibold rounded-xl py-1.5 pl-8 pr-3 text-light-text-main dark:text-text-main focus:border-primary outline-none"
              />
            </div>
          </div>
        )}

        <div className="overflow-y-auto scrollbar-subtle p-2 space-y-0.5">
          <button
            type="button"
            title="Consolidação de todas as bases"
            onClick={() => handleSelect(null, null)}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-left text-xs transition-all cursor-pointer ${
              selectedBase === null && !selectedCidade
                ? 'bg-primary/15 text-primary font-bold'
                : 'text-light-text-main dark:text-text-main hover:bg-light-surface-hover dark:hover:bg-surface-hover font-medium'
            }`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                selectedBase === null && !selectedCidade ? 'bg-primary' : 'bg-current opacity-45'
              }`}
            />
            <span className="truncate">Visão geral</span>
          </button>

          {loadingContexto && cityOptions.length === 0 ? (
            <div className="px-3 py-3 text-xs text-light-text-muted dark:text-text-muted">
              Carregando...
            </div>
          ) : (
            filteredCities.map((item) => {
              const isItemActive =
                selectedBase === item.ctCodigo &&
                ((!item.cidade && !selectedCidade) ||
                  (Boolean(item.cidade) &&
                    selectedCidade?.toUpperCase() === item.cidade?.toUpperCase()));
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => handleSelect(item.ctCodigo, item.cidade)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-left text-xs transition-all cursor-pointer ${
                    isItemActive
                      ? 'bg-primary/15 text-primary font-bold'
                      : 'text-light-text-main dark:text-text-main hover:bg-light-surface-hover dark:hover:bg-surface-hover font-medium'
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
    </div>,
    document.body
  );
};
