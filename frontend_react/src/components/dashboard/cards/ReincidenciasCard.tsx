import React, { useMemo } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import CartesianWaveChart from '../CartesianWaveChart';
import { ArrowUpRight, CheckCircle2, AlertCircle, XCircle } from 'lucide-react';

export interface ReincidenciasCardProps {
  percentualReincidencia: number;
  reincidenciaQtd?: number;
  pontosReincidencia?: number;
  pontosReincidenciaEquipe?: number;
  chartData: { label: string; value: number }[];
  canToggleEquipe?: boolean;
  reincidenciaMode?: 'individual' | 'equipe';
  onToggleMode?: (mode: 'individual' | 'equipe') => void;
  onOpenReincidentesModal: () => void;
  className?: string;
}

export const ReincidenciasCard: React.FC<ReincidenciasCardProps> = ({
  percentualReincidencia,
  reincidenciaQtd,
  pontosReincidencia,
  pontosReincidenciaEquipe,
  chartData,
  canToggleEquipe = false,
  reincidenciaMode = 'individual',
  onToggleMode,
  onOpenReincidentesModal,
  className = ''
}) => {
  // Pontuação oficial conforme a regra:
  // Meta: <= 7.0% -> 15.0 pts | 7.01% a 10.0% -> 10.0 pts | > 10.0% -> 0.0 pts
  const pontosAtivos = useMemo(() => {
    if (reincidenciaMode === 'equipe') {
      if (pontosReincidenciaEquipe !== undefined && pontosReincidenciaEquipe !== null) {
        return Number(pontosReincidenciaEquipe);
      }
    } else {
      if (pontosReincidencia !== undefined && pontosReincidencia !== null) {
        return Number(pontosReincidencia);
      }
    }
    if (percentualReincidencia <= 7.0) return 15.0;
    if (percentualReincidencia <= 10.0) return 10.0;
    return 0.0;
  }, [reincidenciaMode, pontosReincidencia, pontosReincidenciaEquipe, percentualReincidencia]);

  const statusColorClass = useMemo(() => {
    if (percentualReincidencia <= 7.0) return 'text-emerald-500 dark:text-emerald-400';
    if (percentualReincidencia <= 10.0) return 'text-amber-500 dark:text-amber-400';
    return 'text-rose-500 dark:text-rose-400';
  }, [percentualReincidencia]);

  return (
    <BentoCard
      hoverable
      className={`min-h-auto sm:min-h-[18.5rem] xl:min-h-[19.25rem] 2xl:min-h-[24rem] flex flex-col justify-between ${className}`}
      title="Análise de reincidências técnicas (Meta: ≤ 7.0% • Máx: 15,0 pts)"
    >
      <div className="flex items-center justify-between gap-1.5 flex-wrap 2xl:flex-nowrap">
        <div className="flex items-center gap-[0.375rem]">
          <div className="inline-flex items-center px-[0.625rem] py-[0.1875rem] rounded-full bg-light-surface-elevated/90 dark:bg-surface-elevated/80 border border-light-border dark:border-white/10 text-[0.6875rem] sm:text-[0.75rem] font-bold text-light-text-main dark:text-text-main shadow-xs">
            Reincidências
          </div>
        </div>

        <div className="flex items-center gap-[0.375rem] shrink-0">
          {canToggleEquipe && onToggleMode && (
            <div
              onClick={(e) => e.stopPropagation()}
              className="flex items-center p-[0.125rem] rounded-[0.5rem] bg-light-surface-elevated dark:bg-surface border border-light-border dark:border-border text-[0.5625rem] sm:text-[0.625rem] font-bold"
            >
              <button
                type="button"
                onClick={() => onToggleMode('individual')}
                className={`px-[0.375rem] sm:px-[0.5rem] py-[0.125rem] rounded-[0.375rem] border transition-all cursor-pointer ${
                  reincidenciaMode === 'individual'
                    ? 'bg-primary text-background border-primary shadow-xs'
                    : 'bg-transparent border-transparent text-light-text-muted dark:text-text-muted hover:text-light-textHover dark:hover:text-textHover'
                }`}
              >
                Individual
              </button>
              <button
                type="button"
                onClick={() => onToggleMode('equipe')}
                className={`px-[0.375rem] sm:px-[0.5rem] py-[0.125rem] rounded-[0.375rem] border transition-all cursor-pointer ${
                  reincidenciaMode === 'equipe'
                    ? 'bg-primary text-background border-primary shadow-xs'
                    : 'bg-transparent border-transparent text-light-text-muted dark:text-text-muted hover:text-light-textHover dark:hover:text-textHover'
                }`}
              >
                Equipe
              </button>
            </div>
          )}
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onOpenReincidentesModal();
            }}
            className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-primary/20 text-light-text-muted dark:text-text-muted hover:text-primary flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border"
            title="Ver análise detalhada de reincidências"
          >
            <ArrowUpRight size={15} />
          </button>
        </div>
      </div>

      <div className="pt-[0.375rem]">
        <div className="flex items-baseline gap-[0.375rem] sm:gap-[0.5rem] flex-wrap">
          <p className={`text-[1.625rem] sm:text-[1.875rem] 2xl:text-[2.25rem] font-black tracking-tight leading-none ${statusColorClass}`}>
            {percentualReincidencia.toFixed(2)}%
          </p>
          {reincidenciaQtd !== undefined && (
            <span className="text-[0.6875rem] sm:text-[0.75rem] text-light-text-muted dark:text-text-muted font-semibold">
              ({reincidenciaQtd} {reincidenciaQtd === 1 ? 'reincidência' : 'reincidências'})
            </span>
          )}
        </div>
        <p className="text-[0.625rem] sm:text-[0.6875rem] text-light-text-muted dark:text-text-muted font-medium mt-[0.25rem] leading-snug">
          {reincidenciaMode === 'equipe'
            ? 'Taxa de Reincidência da Equipe'
            : 'Taxa de Reincidência Individual'}
        </p>
      </div>

      {/* Gráfico Cartesiano com Curva Neon (Altura calibrada em REM) */}
      <div className="w-full pt-[0.375rem] h-[5.75rem] xl:h-[6rem] 2xl:h-[7.125rem]">
        <CartesianWaveChart
          data={chartData}
          gradientId="reincidenciasWaveGrad"
          height="100%"
        />
      </div>

      {/* Rodapé Padronizado: Pílula de Status com Meta + Pontuação */}
      <div className="pt-[0.5rem] border-t border-light-border dark:border-border/60 flex items-center justify-between flex-wrap 2xl:flex-nowrap text-[0.6875rem] sm:text-[0.75rem] gap-1.5">
        {/* Pílula de Status com Meta Integrada */}
        {percentualReincidencia <= 7.0 ? (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-bold text-[0.6875rem] shadow-xs">
            <CheckCircle2 size={12} />
            <span>Meta Atingida (≤ 7.0%)</span>
          </span>
        ) : percentualReincidencia <= 10.0 ? (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-600 dark:text-amber-400 font-bold text-[0.6875rem] shadow-xs">
            <AlertCircle size={12} />
            <span>Faixa Parcial (≤ 10.0%)</span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 font-bold text-[0.6875rem] shadow-xs">
            <XCircle size={12} />
            <span>Acima da Meta (&gt; 10.0%)</span>
          </span>
        )}

        {/* Pontuação */}
        <span
          className={`font-black shrink-0 ${
            pontosAtivos >= 15.0
              ? 'text-primary'
              : pontosAtivos > 0
                ? 'text-amber-500 dark:text-amber-400'
                : 'text-rose-500 dark:text-rose-400'
          }`}
        >
          {pontosAtivos.toFixed(1)} / 15,0 pts
        </span>
      </div>
    </BentoCard>
  );
};
