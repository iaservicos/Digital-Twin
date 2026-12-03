import React, { useEffect, useState } from 'react';
import {
  Bell,
  Check,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  Clock,
  UserCheck,
  X,
} from 'lucide-react';
import { useAlertStore } from '../../store/alertStore';
import {
  formatAlertaDataHora,
  formatSenderRole,
  getBadgeCategoria,
  getTopBarAccentClass,
} from './alertFormatters';

export const UnreadAlertModal: React.FC = () => {
  const {
    isUnreadModalOpen,
    unreadQueue,
    unreadQueueIndex,
    closeUnreadModal,
    setUnreadQueueIndex,
    confirmarLeituraAtual,
    marcarTodosComoLidos,
  } = useAlertStore();

  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isUnreadModalOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isSubmitting) {
        closeUnreadModal();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isUnreadModalOpen, isSubmitting, closeUnreadModal]);

  if (!isUnreadModalOpen || unreadQueue.length === 0) return null;

  const total = unreadQueue.length;
  const safeIndex = Math.min(unreadQueueIndex, total - 1);
  const current = unreadQueue[safeIndex];
  if (!current) return null;

  const isMulti = total > 1;
  const isLast = safeIndex >= total - 1;

  const handleConfirm = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    try {
      await confirmarLeituraAtual();
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleMarkAll = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    try {
      await marcarTodosComoLidos();
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[70] flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/75 backdrop-blur-xs animate-fade-in"
      onClick={() => !isSubmitting && closeUnreadModal()}
      role="dialog"
      aria-modal="true"
      aria-labelledby="unread-alert-modal-title"
    >
      <div
        className="w-full sm:max-w-lg max-h-[85vh] bg-light-surface dark:bg-[#17191C] border border-light-borderStrong dark:border-white/10 rounded-t-2xl sm:rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Faixa superior semântica pela categoria */}
        <div className={`h-1.5 w-full shrink-0 ${getTopBarAccentClass(current.categoria)}`} />

        {/* Cabeçalho */}
        <div className="px-5 pt-4 pb-3 border-b border-light-borderStrong dark:border-white/10 bg-light-surface-elevated/80 dark:bg-[#1E2125] flex items-start justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-xl bg-primary/15 text-primary border border-primary/30 flex items-center justify-center shrink-0">
              <Bell size={18} />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                {getBadgeCategoria(current.categoria)}
                {isMulti && (
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-light-surface dark:bg-white/10 text-light-text-secondary dark:text-slate-300 border border-light-borderStrong dark:border-white/10">
                    Notificação {safeIndex + 1} de {total}
                  </span>
                )}
              </div>
              <h2
                id="unread-alert-modal-title"
                className="text-sm sm:text-base font-black text-light-text-main dark:text-white leading-snug mt-1.5 break-words"
              >
                {current.titulo}
              </h2>
            </div>
          </div>

          <button
            type="button"
            onClick={closeUnreadModal}
            disabled={isSubmitting}
            className="p-2 rounded-lg text-light-text-secondary dark:text-slate-300 hover:text-light-text-main dark:hover:text-white hover:bg-light-surface dark:hover:bg-white/10 transition-colors cursor-pointer shrink-0 disabled:opacity-50"
            title="Ler depois"
            aria-label="Fechar e ler depois"
          >
            <X size={17} />
          </button>
        </div>

        {/* Corpo com rolagem em mensagens extensas */}
        <div className="p-5 overflow-y-auto space-y-4 flex-1">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-light-text-secondary dark:text-slate-300/85">
            <span className="flex items-center gap-1.5 font-semibold">
              <UserCheck size={13} className="text-primary shrink-0" />
              <span>
                {current.remetente_nome} · {formatSenderRole(current.remetente_role)}
              </span>
            </span>
            <span className="flex items-center gap-1 text-[11px] text-light-text-muted dark:text-slate-400">
              <Clock size={12} />
              {formatAlertaDataHora(current.criado_em)}
            </span>
          </div>

          <div className="p-4 rounded-xl bg-light-background/80 dark:bg-[#121417] border border-light-borderStrong/80 dark:border-white/10">
            <p className="text-xs sm:text-sm text-light-text-main dark:text-slate-100 leading-relaxed whitespace-pre-line break-words">
              {current.mensagem}
            </p>
          </div>
        </div>

        {/* Rodapé com ações de fila e confirmação */}
        <div className="px-5 py-3.5 border-t border-light-borderStrong dark:border-white/10 bg-light-surface-elevated/70 dark:bg-[#1E2125] flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 shrink-0">
          <div className="flex items-center justify-between sm:justify-start gap-2">
            {isMulti && (
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => setUnreadQueueIndex(safeIndex - 1)}
                  disabled={safeIndex === 0 || isSubmitting}
                  className="p-1.5 rounded-lg border border-light-borderStrong dark:border-white/10 text-light-text-secondary dark:text-slate-300 hover:bg-light-surface dark:hover:bg-white/10 disabled:opacity-35 disabled:cursor-not-allowed cursor-pointer transition-colors"
                  title="Anterior"
                  aria-label="Notificação anterior"
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => setUnreadQueueIndex(safeIndex + 1)}
                  disabled={isLast || isSubmitting}
                  className="p-1.5 rounded-lg border border-light-borderStrong dark:border-white/10 text-light-text-secondary dark:text-slate-300 hover:bg-light-surface dark:hover:bg-white/10 disabled:opacity-35 disabled:cursor-not-allowed cursor-pointer transition-colors"
                  title="Próxima"
                  aria-label="Próxima notificação"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={closeUnreadModal}
              disabled={isSubmitting}
              className="px-3 py-2 rounded-xl text-xs font-semibold text-light-text-secondary dark:text-slate-300 hover:text-light-text-main dark:hover:text-white hover:bg-light-surface dark:hover:bg-white/10 transition-colors cursor-pointer disabled:opacity-50"
            >
              Ler depois
            </button>
          </div>

          <div className="flex items-center justify-end gap-2 flex-wrap">
            {isMulti && (
              <button
                type="button"
                onClick={handleMarkAll}
                disabled={isSubmitting}
                className="px-3 py-2 rounded-xl border border-light-borderStrong dark:border-white/15 bg-light-surface dark:bg-white/5 hover:bg-light-surface-elevated dark:hover:bg-white/10 text-xs font-bold text-light-text-main dark:text-slate-200 flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50"
              >
                <CheckCheck size={14} className="text-primary" />
                <span>Marcar todas ({total})</span>
              </button>
            )}

            <button
              type="button"
              onClick={handleConfirm}
              disabled={isSubmitting}
              className="px-4 py-2 rounded-xl bg-primary hover:brightness-110 active:scale-[0.98] text-slate-950 font-bold text-xs flex items-center gap-1.5 transition-all shadow-md shadow-primary/20 cursor-pointer disabled:opacity-50"
            >
              <Check size={14} />
              <span>{isMulti ? 'Confirmar leitura e próxima' : 'Confirmar leitura'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default UnreadAlertModal;
