import React, { useMemo } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import { ArrowUpRight, CheckCircle2, XCircle, AlertCircle } from 'lucide-react';

export interface ConsumoPecasCardProps {
  totalPecasElegiveis: number;
  percentualConsumo?: number;
  pontosPecas?: number;
  pecasChart: { key?: string; label?: string; nome?: string; qtd: number; pct: number }[];
  onOpenPecasModal: () => void;
  onOpenExplicacaoModal?: () => void;
  className?: string;
  totalComputadores?: number;
  totalAtendimentos?: number;
}

export const ConsumoPecasCard: React.FC<ConsumoPecasCardProps> = ({
  totalPecasElegiveis,
  percentualConsumo,
  pontosPecas,
  pecasChart,
  onOpenPecasModal,
  onOpenExplicacaoModal,
  className = '',
  totalComputadores,
  totalAtendimentos
}) => {
  const maxPecaQtd = useMemo(() => {
    return Math.max(...pecasChart.map((p) => p.qtd), 1);
  }, [pecasChart]);

  // Pontuação oficial conforme regra de negócio:
  // Meta: <= 25.0% de consumo -> 13.5 pts | > 25.0% -> 0.0 pts
  const pontosCalculados = useMemo(() => {
    if (pontosPecas !== undefined && pontosPecas !== null) {
      return Number(pontosPecas);
    }
    if (percentualConsumo !== undefined) {
      return percentualConsumo <= 25.0 ? 13.5 : 0.0;
    }
    return 0.0;
  }, [pontosPecas, percentualConsumo]);

  const statusColorClass = useMemo(() => {
    const pct = percentualConsumo ?? 0;
    if (pct <= 25.0) return 'text-emerald-500 dark:text-emerald-400';
    if (pct <= 30.0) return 'text-amber-500 dark:text-amber-400';
    return 'text-rose-500 dark:text-rose-400';
  }, [percentualConsumo]);

  return (
    <BentoCard
      hoverable
      className={`min-h-auto sm:min-h-[22.5rem] 2xl:min-h-[25rem] flex flex-col justify-between ${className}`}
      title="Detalhamento de consumo de peças da campanha em atendimentos on-site (Tela LCD, SSD, HD e PLM — Máx: 13,5 pts)"
    >
      <div className="flex items-center justify-between gap-[0.375rem] flex-wrap sm:flex-nowrap">
        <div className="flex items-center gap-[0.375rem]">
          <div className="inline-flex items-center px-[0.625rem] py-[0.1875rem] rounded-full bg-light-surface-elevated/90 dark:bg-surface-elevated/80 border border-light-border dark:border-white/10 text-[0.6875rem] sm:text-[0.75rem] font-bold text-light-text-main dark:text-text-main shadow-xs">
            Consumo de peças on-site
          </div>
        </div>

        <div className="flex items-center gap-[0.375rem] shrink-0">
          {onOpenExplicacaoModal && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenExplicacaoModal();
              }}
              className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-amber-500/20 text-light-text-muted dark:text-text-muted hover:text-amber-500 flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border shrink-0"
              title="Detalhamento do indicador"
            >
              <AlertCircle size={15} />
            </button>
          )}

          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onOpenPecasModal();
            }}
            className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-primary/20 text-light-text-muted dark:text-text-muted hover:text-primary flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border shrink-0"
            title="Ver detalhamento de peças da campanha"
          >
            <ArrowUpRight size={15} />
          </button>
        </div>
      </div>

      {/* Métrica em Destaque: Porcentagem Total e Status */}
      <div className="pt-[0.375rem]">
        <div className="flex items-baseline gap-[0.375rem] sm:gap-[0.5rem] flex-wrap">
          <p className={`text-[1.625rem] sm:text-[1.875rem] 2xl:text-[2.25rem] font-black tracking-tight leading-none ${statusColorClass}`}>
            {percentualConsumo !== undefined ? `${percentualConsumo.toFixed(2)}%` : '0.00%'}
          </p>
        </div>
        <p 
          className="text-[0.625rem] sm:text-[0.6875rem] text-light-text-muted dark:text-text-muted font-medium mt-[0.25rem] leading-snug"
          title={totalComputadores && totalAtendimentos && totalAtendimentos > totalComputadores ? `Avaliados ${totalComputadores} computadores (${totalPecasElegiveis} peças trocadas). ${totalAtendimentos - totalComputadores} atendimentos de urnas foram desconsiderados da meta.` : undefined}
        >
          Consumo de peças
        </p>
      </div>

      {/* Histograma Vertical das 4 Peças: Tela LCD, SSD, HD e PLM */}
      <div className="flex items-end justify-between gap-[0.5rem] sm:gap-[0.75rem] h-[7rem] 2xl:h-[8rem] pt-[0.25rem] pb-[0.25rem]">
        {pecasChart.map((peca) => {
          const isHighlight = peca.qtd > 0 && peca.qtd === maxPecaQtd;
          const barHeightPct =
            peca.qtd === 0
              ? 10
              : Math.max(16, Math.min(75, Math.round((peca.qtd / (maxPecaQtd || 1)) * 62) + 12));
          const displayName = peca.label || peca.nome || peca.key || '';

          return (
            <div key={peca.key || displayName} className="flex-1 flex flex-col items-center justify-end h-full group min-w-0">
              <span className="text-[0.625rem] sm:text-[0.6875rem] font-black text-light-text-main dark:text-text-main group-hover:text-primary transition-colors truncate">
                {peca.qtd}
              </span>
              <span 
                className="text-[0.5rem] sm:text-[0.5625rem] text-light-text-muted dark:text-text-muted font-bold mb-[0.1875rem]"
                title={`Mix de distribuição: ${peca.pct}% do total de peças (${peca.qtd}/${totalPecasElegiveis})`}
              >
                {peca.pct}%
              </span>

              {/* Barra com Gradiente */}
              <div className="w-full bg-light-surface-elevated/70 dark:bg-surface-elevated/40 rounded-t-[0.5rem] p-[0.125rem] flex items-end justify-center h-[4.25rem] 2xl:h-[5rem]">
                <div
                  className={`w-full rounded-t-[0.375rem] transition-all duration-700 ease-out ${
                    isHighlight
                      ? 'bg-gradient-to-t from-primary/80 to-primary shadow-glow-primary-sm'
                      : peca.qtd > 0
                      ? 'bg-gradient-to-t from-primary/40 to-primary/70 group-hover:from-primary/60 group-hover:to-primary'
                      : 'bg-light-chart-track dark:bg-chart-track/50'
                  }`}
                  style={{ height: `${barHeightPct}%` }}
                />
              </div>

              <span
                className="text-[0.5625rem] sm:text-[0.625rem] font-bold text-light-text-muted dark:text-text-muted truncate max-w-[3.5rem] sm:max-w-[4rem] text-center mt-[0.25rem]"
                title={displayName}
              >
                {displayName}
              </span>
            </div>
          );
        })}
      </div>

      {/* Rodapé Padronizado: Pílula de Status com Meta + Pontuação */}
      <div className="pt-[0.5rem] border-t border-light-border dark:border-border/60 flex items-center justify-between text-[0.6875rem] sm:text-[0.75rem] gap-[0.5rem]">
        {/* Pílula de Status com Meta Integrada */}
        {pontosCalculados > 0 ? (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-bold text-[0.6875rem] shadow-xs">
            <CheckCircle2 size={12} />
            <span>Meta Atingida (≤ 25.0%)</span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 font-bold text-[0.6875rem] shadow-xs">
            <XCircle size={12} />
            <span>Acima da Meta (≤ 25.0%)</span>
          </span>
        )}

        {/* Pontuação */}
        <span
          className={`font-black shrink-0 ${
            pontosCalculados > 0 ? 'text-primary' : 'text-amber-500 dark:text-amber-400'
          }`}
        >
          {pontosCalculados.toFixed(1)} / 13,5 pts
        </span>
      </div>
    </BentoCard>
  );
};
