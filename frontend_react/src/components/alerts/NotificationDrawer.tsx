import React, { useState } from 'react';
import { 
  X, 
  Bell, 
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
import { useAlertStore, AlertaItem } from '../../store/alertStore';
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
  const podeCriarAlerta = userRole === 'SUPERVISOR' || userRole === 'MODERADOR' || userRole === 'ADMIN';

  const [activeFilter, setActiveFilter] = useState<'TODOS' | 'COMUNICADOS' | 'URGENTES'>('TODOS');

  if (!isDrawerOpen) return null;

  const alertasFiltrados = alertas.filter((a) => {
    if (activeFilter === 'COMUNICADOS') return a.categoria === 'COMUNICADO' || a.categoria === 'PREMIACAO';
    if (activeFilter === 'URGENTES') return a.categoria === 'URGENTE' || a.categoria === 'OPERACIONAL';
    return true;
  });

  const getBadgeCategoria = (categoria: string) => {
    switch (categoria) {
      case 'URGENTE':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/15 text-rose-500 border border-rose-500/30">
            <AlertTriangle size={10} /> Urgente
          </span>
        );
      case 'OPERACIONAL':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-500 border border-emerald-500/30">
            <Building2 size={10} /> Operacional
          </span>
        );
      case 'PREMIACAO':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-500 border border-amber-500/30">
            <Sparkles size={10} /> Premiação
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-500/15 text-blue-500 border border-blue-500/30">
            <Radio size={10} /> Comunicado
          </span>
        );
    }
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
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-xs animate-fade-in">
      <div 
        className="w-full sm:w-[26rem] h-full bg-light-surface dark:bg-surface border-l border-light-border dark:border-border shadow-2xl flex flex-col justify-between"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho */}
        <div className="p-4 border-b border-light-border dark:border-border bg-light-surface-elevated/70 dark:bg-surface-elevated/70">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-full bg-primary/15 text-primary flex items-center justify-center">
                <Bell size={16} />
              </div>
              <div>
                <h3 className="text-sm font-black text-light-text-main dark:text-text-main flex items-center gap-2">
                  Central de Alertas
                  {totalNaoLidos > 0 && (
                    <span className="px-1.5 py-0.2 rounded-full text-[10px] font-black bg-rose-500 text-white">
                      {totalNaoLidos}
                    </span>
                  )}
                </h3>
                <p className="text-[10px] text-light-text-muted dark:text-text-muted">
                  Notificações, avisos da gestão e metas
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1">
              {totalNaoLidos > 0 && (
                <button
                  type="button"
                  onClick={marcarTodosComoLidos}
                  className="p-1.5 rounded-lg text-light-text-muted dark:text-text-muted hover:text-primary hover:bg-light-surface dark:hover:bg-surface transition-colors cursor-pointer"
                  title="Marcar todas como lidas"
                >
                  <CheckCheck size={16} />
                </button>
              )}
              <button
                type="button"
                onClick={closeDrawer}
                className="p-1.5 rounded-lg text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-surface dark:hover:bg-surface transition-colors cursor-pointer"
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
                className="w-full py-2 px-3 rounded-xl bg-primary/15 border border-primary/30 text-primary hover:bg-primary/25 font-bold text-xs flex items-center justify-center gap-2 transition-all cursor-pointer shadow-xs"
              >
                <PlusCircle size={14} />
                <span>+ Novo Comunicado / Alerta Direcionado</span>
              </button>
            </div>
          )}

          {/* Abas de Filtro */}
          <div className="mt-3 flex items-center gap-1 p-0.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-[11px] font-bold">
            <button
              type="button"
              onClick={() => setActiveFilter('TODOS')}
              className={`flex-1 py-1 rounded-lg transition-all cursor-pointer text-center ${
                activeFilter === 'TODOS'
                  ? 'bg-light-surface dark:bg-surface text-light-text-main dark:text-text-main shadow-xs'
                  : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
              }`}
            >
              Todos ({alertas.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveFilter('COMUNICADOS')}
              className={`flex-1 py-1 rounded-lg transition-all cursor-pointer text-center ${
                activeFilter === 'COMUNICADOS'
                  ? 'bg-light-surface dark:bg-surface text-light-text-main dark:text-text-main shadow-xs'
                  : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
              }`}
            >
              Comunicados
            </button>
            <button
              type="button"
              onClick={() => setActiveFilter('URGENTES')}
              className={`flex-1 py-1 rounded-lg transition-all cursor-pointer text-center ${
                activeFilter === 'URGENTES'
                  ? 'bg-light-surface dark:bg-surface text-light-text-main dark:text-text-main shadow-xs'
                  : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
              }`}
            >
              Operacional
            </button>
          </div>
        </div>

        {/* Lista de Alertas */}
        <div className="flex-1 overflow-y-auto p-4 space-y-2.5">
          {alertasFiltrados.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-2 text-light-text-muted dark:text-text-muted">
              <Bell size={32} className="opacity-30" />
              <p className="text-xs font-bold">Nenhum alerta nesta categoria</p>
              <p className="text-[11px] opacity-75">
                Você será notificado assim que novos comunicados forem publicados.
              </p>
            </div>
          ) : (
            alertasFiltrados.map((item) => (
              <div
                key={item.id_alerta}
                onClick={() => !item.lido && marcarComoLido(item.id_alerta)}
                className={`p-3.5 rounded-xl border transition-all cursor-pointer relative ${
                  item.lido
                    ? 'bg-light-surface-elevated/40 dark:bg-surface-elevated/40 border-light-border/60 dark:border-border/60 opacity-80'
                    : 'bg-light-surface-elevated dark:bg-surface-elevated border-primary/40 shadow-xs'
                }`}
              >
                {!item.lido && (
                  <span className="absolute top-3 right-3 w-2 h-2 rounded-full bg-primary shadow-glow-primary-sm" />
                )}

                <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                  {getBadgeCategoria(item.categoria)}
                  <span className="text-[10px] text-light-text-muted dark:text-text-muted flex items-center gap-1">
                    <Clock size={10} />
                    {formatDataHora(item.criado_em)}
                  </span>
                </div>

                <h4 className="text-xs font-bold text-light-text-main dark:text-text-main mb-1">
                  {item.titulo}
                </h4>

                <p className="text-[11px] text-light-text-secondary dark:text-text-secondary leading-relaxed whitespace-pre-line">
                  {item.mensagem}
                </p>

                <div className="mt-2.5 pt-2 border-t border-light-border/60 dark:border-border/40 flex items-center justify-between text-[10px] text-light-text-muted dark:text-text-muted">
                  <span className="flex items-center gap-1 font-semibold">
                    <UserCheck size={11} className="text-primary" />
                    {item.remetente_nome} ({item.remetente_role})
                  </span>
                  {!item.lido && (
                    <span className="text-primary font-bold">Toque para marcar lido</span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Rodapé com Atalho para Centro de Ajuda */}
        <div className="p-3.5 border-t border-light-border dark:border-border bg-light-surface-elevated/50 dark:bg-surface-elevated/50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <HelpCircle size={15} className="text-primary" />
            <span className="text-[11px] text-light-text-muted dark:text-text-muted">
              Dúvidas sobre metas ou indicadores?
            </span>
          </div>

          <button
            type="button"
            onClick={() => {
              closeDrawer();
              openHelpCenter('contato');
            }}
            className="text-[11px] font-bold text-primary hover:underline cursor-pointer"
          >
            Fale Conosco
          </button>
        </div>
      </div>
    </div>
  );
};

export default NotificationDrawer;

