import React from 'react';
import { HeartHandshake, AlertCircle, X, Award, Target, TrendingUp, HelpCircle } from 'lucide-react';

interface ModalInelegivelProps {
  isOpen: boolean;
  onClose: () => void;
  motivoInelegibilidade: string;
  pontuacaoTotal?: number;
  premioProjetado?: string | { titulo: string; valor: string };
}

export const ModalInelegivel: React.FC<ModalInelegivelProps> = ({
  isOpen,
  onClose,
  motivoInelegibilidade,
  pontuacaoTotal = 0,
  premioProjetado = 'R$ 100,00'
}) => {
  if (!isOpen) return null;

  const ptsAlcancados = Number(pontuacaoTotal || 0);
  const notaDeCorte = 70.0;
  const pontosRestantes = Math.max(0, notaDeCorte - ptsAlcancados);
  const valorPremioStr =
    typeof premioProjetado === 'string'
      ? premioProjetado
      : premioProjetado?.valor || 'R$ 100,00';

  return (
    <div className="fixed inset-0 lg:left-64 z-30 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in">
      <div className="bg-light-surface dark:bg-surface rounded-3xl shadow-2xl w-full max-w-lg overflow-hidden border border-status-danger/30 animate-in zoom-in-95 text-center relative p-6 sm:p-8">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-text-muted hover:text-slate-600 dark:hover:text-slate-300 transition-colors cursor-pointer"
          title="Fechar"
        >
          <X size={22} />
        </button>

        <div className="mx-auto bg-status-danger/10 w-20 h-20 rounded-full flex items-center justify-center mb-4 border border-status-danger/20">
          <HeartHandshake size={42} className="text-status-danger" />
        </div>

        <h2 className="text-2xl sm:text-3xl font-black text-light-text-main dark:text-text-main mb-1 tracking-tight">
          Não desanime!
        </h2>
        <p className="text-light-text-secondary dark:text-text-muted mb-5 text-sm sm:text-base leading-relaxed">
          Infelizmente, você não atingiu os critérios de elegibilidade para premiação nesta apuração. Mas ainda há tempo para virar o jogo!
        </p>

        {/* Quadro Comparativo de Pontuação e Prêmio Projetado */}
        <div className="grid grid-cols-2 gap-3 mb-4 text-left">
          {/* Card Pontuação */}
          <div className="bg-light-surface-elevated/80 dark:bg-surface-elevated/60 rounded-2xl p-4 border border-light-border dark:border-white/10 flex flex-col justify-between">
            <div className="flex items-center gap-1.5 text-text-muted text-xs font-bold uppercase tracking-wider mb-1">
              <Target size={14} className="text-status-danger" />
              <span>Sua Pontuação</span>
            </div>
            <div className="flex items-baseline gap-1">
              <span className="text-2xl sm:text-3xl font-black text-status-danger leading-none">
                {ptsAlcancados.toFixed(1)}
              </span>
              <span className="text-xs font-semibold text-text-muted">/ 100 pts</span>
            </div>
            <p className="text-[0.6875rem] text-text-muted font-medium mt-1">
              Nota de corte: <strong className="text-light-text-main dark:text-text-main">70,0 pts</strong>
              {pontosRestantes > 0 && (
                <span className="block text-status-danger font-bold">
                  ({pontosRestantes.toFixed(1)} pts restantes)
                </span>
              )}
            </p>
          </div>

          {/* Card Prêmio Inicial */}
          <div className="bg-light-surface-elevated/80 dark:bg-surface-elevated/60 rounded-2xl p-4 border border-light-border dark:border-white/10 flex flex-col justify-between">
            <div className="flex items-center gap-1.5 text-text-muted text-xs font-bold uppercase tracking-wider mb-1">
              <Award size={14} className="text-primary" />
              <span>Prêmio Inicial</span>
            </div>
            <span className="text-xl sm:text-2xl font-black text-primary leading-none">
              {valorPremioStr}
            </span>
            <p className="text-[0.6875rem] text-text-muted font-medium mt-1">
              Faixa 3 (70 a 79 pts)
              <span className="block text-emerald-500 font-bold">Até R$ 300 (≥ 90 pts)</span>
            </p>
          </div>
        </div>

        {/* Motivo Técnico / Operacional Detalhado */}
        <div className="bg-red-50 dark:bg-red-950/20 rounded-2xl p-4 border border-red-200 dark:border-red-900/40 text-left mb-6">
          <p className="text-xs font-bold text-status-danger uppercase tracking-wider mb-1.5 flex items-center gap-1.5">
            <AlertCircle size={15} /> Justificativa da Inelegibilidade
          </p>
          <div className="text-sm font-semibold text-light-text-main dark:text-slate-200 leading-snug">
            {motivoInelegibilidade || 'Pontuação mínima ou gatilhos contratuais não alcançados no período apurado.'}
          </div>
          <p className="text-[0.6875rem] text-text-muted mt-2 leading-relaxed">
            * Para se qualificar à premiação financeira, é necessário manter os gatilhos contratuais (SLA operacional e limite de perdas) e atingir ao menos 70 pontos acumulados.
          </p>
        </div>

        <button
          onClick={onClose}
          className="w-full bg-primary hover:bg-primary-hover text-slate-950 py-3.5 rounded-xl font-bold text-base transition-colors shadow-lg shadow-primary/20 cursor-pointer"
        >
          Entendido, vou buscar a meta!
        </button>
      </div>
    </div>
  );
};
