import React, { useEffect, useState } from 'react';
import { 
  X, 
  Bell, 
  Check,
  CheckCheck, 
  PlusCircle, 
  Radio, 
  AlertTriangle, 
  Sparkles, 
  Building2, 
  HelpCircle,
  Clock,
  UserCheck
} from 'lucide-react';
import { useAlertStore } from '../../store/alertStore';
import { useAuthStore } from '../../store/authStore';

export const NotificationDrawer: React.FC = () => {
  const { 
    isDrawerOpen, 
    closeDrawer, 
    alertas, 
    totalNaoLidos, 
    marcarComoLido, 
    marcarTodosComoLidos,
    openNovoAlertaModal,
    openHelpCenter
  } = useAlertStore();

  const { user } = useAuthStore();
  const userRole = (user?.role || 'PADRAO').toUpperCase();
  const podeCriarAlerta = userRole === 'ADMINISTRADOR' || userRole === 'MODERADOR' || userRole === 'ROLE_MODERADOR';

  const [activeFilter, setActiveFilter] = useState<'TODOS' | 'NAO_LIDOS' | 'COMUNICADOS' | 'URGENTES'>('TODOS');

  useEffect(() => {
    if (!isDrawerOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeDrawer();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isDrawerOpen, closeDrawer]);

  if (!isDrawerOpen) return null;

  const alertasFiltrados = alertas.filter((a) => {
    if (activeFilter === 'NAO_LIDOS') return !a.lido;
    if (activeFilter === 'COMUNICADOS') return a.categoria === 'COMUNICADO' || a.categoria === 'PREMIACAO';
    if (activeFilter === 'URGENTES') return a.categoria === 'URGENTE' || a.categoria === 'OPERACIONAL';
    return true;
  });

  const getBadgeCategoria = (categoria: string) => {
    switch (categoria) {
      case 'URGENTE':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-600 dark:text-rose-300 border border-rose-500/35">
            <AlertTriangle size={11} /> Urgente
          </span>
        );
      case 'OPERACIONAL':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-500/35">
            <Building2 size={11} /> Operacional
          </span>
        );
      case 'PREMIACAO':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/35">
            <Sparkles size={11} /> Premiação
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-sky-500/20 text-sky-700 dark:text-sky-300 border border-sky-500/35">
            <Radio size={11} /> Comunicado
          </span>
        );
    }
  };

  const getUnreadAccentClass = (categoria: string) => {
    switch (categoria) {
      case 'URGENTE':
        return 'border-l-rose-500';
      case 'OPERACIONAL':
        return 'border-l-emerald-500';
      case 'PREMIACAO':
        return 'border-l-amber-500';
      default:
        return 'border-l-primary';
    }
  };

  const formatSenderRole = (role?: string) => {
    const r = (role || '').toUpperCase();
    if (r === 'MODERADOR' || r === 'ROLE_MODERADOR') return 'Moderação';
    if (r === 'ADMINISTRADOR' || r === 'SUPERVISOR' || r === 'ADMIN') return 'Gestão';
    return role || 'Sistema';
  };

  const formatDataHora = (dataStr: string) => {
    try {
      const d = new Date(dataStr);
      return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
    } catch {
      return dataStr;
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/65 backdrop-blur-xs animate-fade-in"
      onClick={closeDrawer}
      role="dialog"
      aria-modal="true"
      aria-label="Central de Alertas"
    >
      <div 
        className="w-full sm:w-[27rem] h-full bg-light-surface dark:bg-[#17191C] border-l border-light-borderStrong dark:border-white/10 shadow-2xl flex flex-col justify-between"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho */}
        <div className="p-4 border-b border-light-borderStrong dark:border-white/10 bg-light-surface-elevated/80 dark:bg-[#1E2125]">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-primary/20 text-primary border border-primary/30 flex items-center justify-center">
                <Bell size={17} />
              </div>
              <div>
                <h3 className="text-sm font-black text-light-text-main dark:text-white flex items-center gap-2">
                  Central de Alertas
                  {totalNaoLidos > 0 && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-black bg-rose-500 text-white">
                      {totalNaoLidos}
                    </span>
                  )}
                </h3>
                <p className="text-[11px] text-light-text-secondary dark:text-slate-300/80">
                  Notificações, avisos da gestão e metas
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1">
              {totalNaoLidos > 0 && (
                <button
                  type="button"
                  onClick={marcarTodosComoLidos}
                  className="p-2 rounded-lg text-light-text-secondary dark:text-slate-300 hover:text-primary hover:bg-light-surface dark:hover:bg-white/10 transition-colors cursor-pointer"
                  title="Marcar todas como lidas"
                  aria-label="Marcar todas como lidas"
                >
                  <CheckCheck size={16} />
                </button>
              )}
              <button
                type="button"
                onClick={closeDrawer}
                className="p-2 rounded-lg text-light-text-secondary dark:text-slate-300 hover:text-light-text-main dark:hover:text-white hover:bg-light-surface dark:hover:bg-white/10 transition-colors cursor-pointer"
                aria-label="Fechar Central de Alertas"
              >
                <X size={16} />
              </button>
            </div>
          </div>

          {/* Botão de Disparo para Gestão / Moderador */}
          {podeCriarAlerta && (
            <div className="mt-3">
              <button
                type="button"
                onClick={() => {
                  closeDrawer();
                  openNovoAlertaModal();
                }}
                className="w-full py-2 px-3 rounded-xl bg-primary/15 border border-primary/40 text-primary dark:text-[#7FD1D4] hover:bg-primary/25 font-bold text-xs flex items-center justify-center gap-2 transition-colors duration-200 cursor-pointer shadow-xs"
              >
                <PlusCircle size={14} />
                <span>Novo Comunicado / Alerta Direcionado</span>
              </button>
            </div>
          )}

          {/* Abas de Filtro */}
          <div className="mt-3 grid grid-cols-4 gap-1 p-1 rounded-xl bg-light-surface-elevated dark:bg-[#141619] border border-light-borderStrong dark:border-white/10 text-[11px] font-bold">
            <button
              type="button"
              onClick={() => setActiveFilter('TODOS')}
              className={`py-1.5 px-1 rounded-lg transition-colors duration-150 cursor-pointer text-center truncate ${
                activeFilter === 'TODOS'
                  ? 'bg-white dark:bg-[#262A2E] text-light-text-main dark:text-white shadow-xs'
                  : 'text-light-text-secondary dark:text-slate-300/75 hover:text-light-text-main dark:hover:text-white'
              }`}
            >
              Todos ({alertas.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveFilter('NAO_LIDOS')}
              className={`py-1.5 px-1 rounded-lg transition-colors duration-150 cursor-pointer text-center truncate ${
                activeFilter === 'NAO_LIDOS'
                  ? 'bg-white dark:bg-[#262A2E] text-light-text-main dark:text-white shadow-xs'
                  : 'text-light-text-secondary dark:text-slate-300/75 hover:text-light-text-main dark:hover:text-white'
              }`}
            >
              Não lidos ({totalNaoLidos})
            </button>
            <button
              type="button"
              onClick={() => setActiveFilter('COMUNICADOS')}
              className={`py-1.5 px-1 rounded-lg transition-colors duration-150 cursor-pointer text-center truncate ${
                activeFilter === 'COMUNICADOS'
                  ? 'bg-white dark:bg-[#262A2E] text-light-text-main dark:text-white shadow-xs'
                  : 'text-light-text-secondary dark:text-slate-300/75 hover:text-light-text-main dark:hover:text-white'
              }`}
            >
              Avisos
            </button>
            <button
              type="button"
              onClick={() => setActiveFilter('URGENTES')}
              className={`py-1.5 px-1 rounded-lg transition-colors duration-150 cursor-pointer text-center truncate ${
                activeFilter === 'URGENTES'
                  ? 'bg-white dark:bg-[#262A2E] text-light-text-main dark:text-white shadow-xs'
                  : 'text-light-text-secondary dark:text-slate-300/75 hover:text-light-text-main dark:hover:text-white'
              }`}
            >
              Operação
            </button>
          </div>
        </div>

        {/* Lista de Alertas */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {alertasFiltrados.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-2 text-light-text-secondary dark:text-slate-300">
              <Bell size={32} className="opacity-40" />
              <p className="text-xs font-bold">
                {activeFilter === 'NAO_LIDOS' ? 'Nenhum alerta pendente de leitura' : 'Nenhum alerta nesta categoria'}
              </p>
              <p className="text-[11px] text-light-text-muted dark:text-slate-400">
                Você será notificado assim que novos comunicados forem publicados.
              </p>
            </div>
          ) : (
            alertasFiltrados.map((item) => (
              <div
                key={item.id_alerta}
                onClick={() => !item.lido && marcarComoLido(item.id_alerta)}
                className={`p-4 rounded-xl border transition-colors duration-200 relative ${
                  item.lido
                    ? 'bg-light-surface-elevated/70 dark:bg-[#1D2024] border-light-borderStrong dark:border-white/10 hover:border-primary/35'
                    : `bg-white dark:bg-[#252A30] border-light-borderStrong dark:border-white/15 border-l-[3px] ${getUnreadAccentClass(item.categoria)} shadow-sm hover:border-primary/50 cursor-pointer`
                }`}
              >
                {!item.lido && (
                  <span
                    className="absolute top-3.5 right-3.5 w-2.5 h-2.5 rounded-full bg-primary ring-4 ring-primary/15"
                    title="Não lido"
                  />
                )}

                <div className="flex items-center gap-2 mb-2 flex-wrap pr-5">
                  {getBadgeCategoria(item.categoria)}
                  <span className="text-[11px] font-medium text-light-text-muted dark:text-slate-300/80 flex items-center gap-1">
                    <Clock size={11} />
                    {formatDataHora(item.criado_em)}
                  </span>
                </div>

                <h4 className="text-[13px] font-bold text-light-text-main dark:text-white leading-snug mb-1.5">
                  {item.titulo}
                </h4>

                <p className="text-xs text-light-text-secondary dark:text-text-secondary leading-relaxed whitespace-pre-line">
                  {item.mensagem}
                </p>

                <div className="mt-3 pt-2.5 border-t border-light-borderStrong/60 dark:border-white/10 flex items-center justify-between gap-2 text-[11px]">
                  <span className="flex items-center gap-1.5 font-semibold text-light-text-secondary dark:text-slate-300 truncate">
                    <UserCheck size={12} className="text-primary shrink-0" />
                    <span className="truncate">
                      {item.remetente_nome} · {formatSenderRole(item.remetente_role)}
                    </span>
                  </span>
                  {!item.lido ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-primary/15 text-primary dark:text-[#7FD1D4] font-bold shrink-0">
                      <CheckCheck size={11} />
                      Marcar lido
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400/80 font-medium shrink-0">
                      <Check size={11} />
                      Lido
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Rodapé com Atalho para Centro de Ajuda */}
        <div className="p-3.5 border-t border-light-borderStrong dark:border-white/10 bg-light-surface-elevated/70 dark:bg-[#1E2125] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <HelpCircle size={15} className="text-primary shrink-0" />
            <span className="text-[11px] text-light-text-secondary dark:text-slate-300">
              Dúvidas sobre metas ou indicadores?
            </span>
          </div>

          <button
            type="button"
            onClick={() => {
              closeDrawer();
              openHelpCenter('contato');
            }}
            className="text-xs font-bold text-primary dark:text-[#7FD1D4] hover:underline cursor-pointer"
          >
            Fale Conosco
          </button>
        </div>
      </div>
    </div>
  );
};

export default NotificationDrawer;

