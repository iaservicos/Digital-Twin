import React from 'react';
import { Trophy, X, Award, CheckCircle2, Sparkles } from 'lucide-react';

interface ModalElegivelProps {
  isOpen: boolean;
  onClose: () => void;
  premioAtual: { titulo: string; valor: string } | null;
  pontuacaoTotal: number;
  justificativaPremio?: string | null;
  validacaoSupervisao?: string | null;
  premioIntegral?: number | null;
}

export const ModalElegivel: React.FC<ModalElegivelProps> = ({
  isOpen,
  onClose,
  premioAtual,
  pontuacaoTotal,
  justificativaPremio,
  validacaoSupervisao,
  premioIntegral,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 lg:left-64 z-30 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in">
      <div className="bg-light-surface dark:bg-surface rounded-3xl shadow-2xl w-full max-w-lg overflow-hidden border border-emerald-500/30 animate-in zoom-in-95 text-center relative p-6 sm:p-8">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-text-muted hover:text-slate-600 dark:hover:text-slate-300 transition-colors cursor-pointer"
          title="Fechar"
        >
          <X size={22} />
        </button>

        <div className="mx-auto bg-emerald-500/10 w-20 h-20 rounded-full flex items-center justify-center mb-4 border border-emerald-500/20 shadow-glow-primary-sm">
          <Trophy size={42} className="text-emerald-500" />
        </div>

        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-500 border border-emerald-500/30 font-bold text-xs mb-2">
          <CheckCircle2 size={13} />
          <span>Elegível para Premiação</span>
        </div>

        <h2 className="text-2xl sm:text-3xl font-black text-light-text-main dark:text-text-main mb-1 tracking-tight">
          {premioAtual ? 'Parabéns, Meta Atingida!' : 'Quase lá!'}
        </h2>
        <p className="text-light-text-secondary dark:text-text-muted mb-5 text-sm sm:text-base leading-relaxed">
          {premioAtual
            ? 'Você atingiu todos os gatilhos contratuais e está qualificado para a premiação financeira deste período!'
            : 'Você manteve seus indicadores dentro da meta de elegibilidade, mas a sua pontuação total ainda não atingiu a faixa de corte de 70 pontos.'}
        </p>

        {/* Quadro de Premiação Projetada e Pontos */}
        <div className="bg-light-surface-elevated/80 dark:bg-surface-elevated/60 rounded-2xl p-5 border border-light-border dark:border-white/10 mb-6 text-left">
          <div className="flex items-center justify-between text-xs font-bold text-text-muted uppercase tracking-wider mb-2">
            <span className="flex items-center gap-1.5">
              <Award size={14} className="text-primary" />
              <span>Prêmio Projetado</span>
            </span>
            <span className="text-emerald-500 font-black">
              {pontuacaoTotal.toFixed(1)} Pontos
            </span>
          </div>

          {premioAtual ? (
            <div className="space-y-3 mt-2">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <div className="text-sm font-bold text-emerald-500 uppercase tracking-wide">
                    {premioAtual.titulo}
                  </div>
                  <div className="text-3xl sm:text-4xl font-black text-light-text-main dark:text-text-main mt-0.5">
                    {premioAtual.valor}
                  </div>
                </div>
                <div className="text-right text-xs text-text-muted">
                  <span className="inline-flex items-center gap-1 text-primary font-bold">
                    <Sparkles size={13} />
                    <span>Resultado Oficial</span>
                  </span>
                  <p className="mt-1">
                    {validacaoSupervisao || 'Apuração consolidada'}
                  </p>
                  {typeof premioIntegral === 'number' && premioIntegral > 0 && (
                    <p className="text-[11px] opacity-80">
                      Integral da faixa: {premioIntegral.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })}
                    </p>
                  )}
                </div>
              </div>
              {justificativaPremio && (
                <div className="rounded-xl bg-light-surface dark:bg-surface border border-light-border dark:border-white/10 p-3 text-xs text-light-text-secondary dark:text-text-muted leading-relaxed">
                  <span className="font-bold text-light-text-main dark:text-text-main">Memória do cálculo: </span>
                  {justificativaPremio}
                </div>
              )}
            </div>
          ) : (
            <div className="mt-1">
              <div className="text-2xl font-black text-light-text-main dark:text-text-main">
                {pontuacaoTotal.toFixed(1)} pontos acumulados
              </div>
              <p className="text-xs text-text-muted mt-2 leading-relaxed">
                Continue acelerando! A primeira faixa de premiação começa a partir de <strong>70,0 pontos</strong> (R$ 100,00).
              </p>
            </div>
          )}
        </div>

        <button
          onClick={onClose}
          className="w-full bg-emerald-500 hover:bg-emerald-600 text-slate-950 py-3.5 rounded-xl font-bold text-base transition-colors shadow-lg shadow-emerald-500/20 cursor-pointer"
        >
          {premioAtual ? 'Excelente, Continuar!' : 'Vou buscar os 70 pontos!'}
        </button>
      </div>
    </div>
  );
};
