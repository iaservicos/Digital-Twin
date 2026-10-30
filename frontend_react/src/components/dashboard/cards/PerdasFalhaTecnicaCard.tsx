import React, { useMemo } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import CartesianWaveChart from '../CartesianWaveChart';
import { ArrowUpRight, CheckCircle2, XCircle, AlertTriangle } from 'lucide-react';

export interface PerdasFalhaTecnicaCardProps {
  percentualPerdidos: number;
  perdasQtd?: number;
  pontosPerdidos?: number;
  chartData: { label: string; value: number }[];
  onOpenPerdasModal: () => void;
  className?: string;
}

export const PerdasFalhaTecnicaCard: React.FC<PerdasFalhaTecnicaCardProps> = ({
  percentualPerdidos,
  perdasQtd,
  pontosPerdidos,
  chartData,
  onOpenPerdasModal,
  className = ''
}) => {
  // Pontuação oficial conforme a regra:
  // Meta: <= 1.0% -> 21.0 pts | 1.1% a 2.0% -> 16.0 pts | > 2.0% -> 0.0 pts
  const pontosCalculados = useMemo(() => {
    if (pontosPerdidos !== undefined && pontosPerdidos !== null) {
      return Number(pontosPerdidos);
    }
    if (percentualPerdidos <= 1.0) return 21.0;
    if (percentualPerdidos <= 2.0) return 16.0;
    return 0.0;
  }, [pontosPerdidos, percentualPerdidos]);

  const statusColorClass = useMemo(() => {
    if (percentualPerdidos <= 1.0) return 'text-emerald-500 dark:text-emerald-400';
    if (percentualPerdidos <= 2.0) return 'text-amber-500 dark:text-amber-400';
    return 'text-rose-500 dark:text-rose-400';
  }, [percentualPerdidos]);

  return (
    <BentoCard
      hoverable
      className={`min-h-[19.5rem] sm:min-h-[22.5rem] 2xl:min-h-[25rem] flex flex-col justify-between hover:border-amber-500/50 hover:shadow-amber-500/10 ${className}`}
      title="Chamados com erro de gestão ou transferência que geraram perda de SLA (Máx: 21,0 pts)"
    >
      <div className="flex items-center justify-between gap-[0.375rem] flex-wrap sm:flex-nowrap">
        <div className="flex items-center gap-[0.375rem]">
          <div className="inline-flex items-center px-[0.625rem] py-[0.1875rem] rounded-full bg-light-surface-elevated/90 dark:bg-surface-elevated/80 border border-light-border dark:border-white/10 text-[0.6875rem] sm:text-[0.75rem] font-bold text-light-text-main dark:text-text-main shadow-xs">
            Perdas - Falha técnica
          </div>
        </div>

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onOpenPerdasModal();
          }}
          className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-amber-500/20 text-light-text-muted dark:text-text-muted hover:text-amber-400 flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border shrink-0"
          title="Ver chamados com perda de SLA"
        >
          <ArrowUpRight size={15} />
        </button>
      </div>

      <div className="pt-[0.375rem]">
        <div className="flex items-baseline gap-[0.375rem] sm:gap-[0.5rem] flex-wrap">
          <p className={`text-[1.625rem] sm:text-[1.875rem] 2xl:text-[2.25rem] font-black tracking-tight leading-none ${statusColorClass}`}>
            {percentualPerdidos < 1 && percentualPerdidos > 0 
              ? percentualPerdidos.toFixed(2) 
              : percentualPerdidos.toFixed(1)}%
          </p>
          {perdasQtd !== undefined && (
            <span className="text-[0.6875rem] sm:text-[0.75rem] text-light-text-muted dark:text-text-muted font-semibold">
              ({perdasQtd} {perdasQtd === 1 ? 'ocorrência' : 'ocorrências'})
            </span>
          )}
        </div>
        <p className="text-[0.625rem] sm:text-[0.6875rem] text-light-text-muted dark:text-text-muted font-medium mt-[0.25rem] leading-snug">
          Falhas de Gestão & Transferência
        </p>
      </div>

      {/* Gráfico Cartesiano com Curva Neon (Altura calibrada em REM) */}
      <div className="w-full pt-[0.375rem]">
        <CartesianWaveChart
          data={chartData}
          gradientId="perdasWaveGrad"
          height="6.75rem"
        />
      </div>

      {/* Rodapé Padronizado: Pílula de Status com Meta + Pontuação */}
      <div className="pt-[0.5rem] border-t border-light-border dark:border-border/60 flex items-center justify-between text-[0.6875rem] sm:text-[0.75rem] gap-[0.5rem]">
        {/* Pílula de Status com Meta Integrada */}
        {percentualPerdidos <= 1.0 ? (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-bold text-[0.6875rem] shadow-xs">
            <CheckCircle2 size={12} />
            <span>{percentualPerdidos === 0 ? 'Zero Perdas (Meta ≤ 1.0%)' : 'Meta Atingida (≤ 1.0%)'}</span>
          </span>
        ) : percentualPerdidos <= 2.0 ? (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-600 dark:text-amber-400 font-bold text-[0.6875rem] shadow-xs">
            <AlertTriangle size={12} />
            <span>Faixa Tolerada (≤ 2.0%)</span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 font-bold text-[0.6875rem] shadow-xs">
            <XCircle size={12} />
            <span>Acima do Limite (Meta ≤ 1.0%)</span>
          </span>
        )}

        {/* Pontuação */}
        <span
          className={`font-black shrink-0 ${
            pontosCalculados >= 21.0
              ? 'text-primary'
              : pontosCalculados > 0
              ? 'text-amber-500 dark:text-amber-400'
              : 'text-rose-500 dark:text-rose-400'
          }`}
        >
          {pontosCalculados.toFixed(1)} / 21,0 pts
        </span>
      </div>
    </BentoCard>
  );
};
