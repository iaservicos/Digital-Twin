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
  // Meta: <= 25.0% de consumo -> 15.0 pts | > 25.0% -> 0.0 pts
  const pontosCalculados = useMemo(() => {
    if (pontosPecas !== undefined && pontosPecas !== null) {
      return Number(pontosPecas);
    }
    if (percentualConsumo !== undefined) {
      return percentualConsumo <= 25.0 ? 15.0 : 0.0;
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
      className={`min-h-auto sm:min-h-[18.5rem] xl:min-h-[19.25rem] 2xl:min-h-[24rem] flex flex-col justify-between ${className}`}
      title="Detalhamento de consumo de peças da campanha em atendimentos on-site (Tela LCD, SSD, HD e PLM — Máx: 15,0 pts)"
    >
      <div className="flex items-center justify-between gap-1.5 flex-wrap 2xl:flex-nowrap">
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

      {/* Histograma Vertical de Traços Segmentados 2.5D: Tela LCD, SSD, HD e PLM */}
      <div className="flex items-end justify-between gap-[0.5rem] sm:gap-[0.75rem] h-[7.25rem] xl:h-[7.5rem] 2xl:h-[9.5rem] my-auto pt-[0.25rem] pb-[0.25rem]">
        {pecasChart.map((peca) => {
          const TOTAL_SEGMENTS = 10;
          const isHighlight = peca.qtd > 0 && peca.qtd === maxPecaQtd;

          // Se maxPecaQtd <= TOTAL_SEGMENTS, cada traço iluminado corresponde a exatamente 1 peça usada
          // Caso contrário, escala proporcionalmente respeitando o teto de slots
          const activeSegments =
            peca.qtd <= 0
              ? 0
              : maxPecaQtd <= TOTAL_SEGMENTS
                ? peca.qtd
                : Math.min(TOTAL_SEGMENTS, Math.max(1, Math.round((peca.qtd / maxPecaQtd) * TOTAL_SEGMENTS)));

          const displayName = peca.label || peca.nome || peca.key || '';

          return (
            <div key={peca.key || displayName} className="flex-1 flex flex-col items-center justify-end h-full group min-w-0">
              {/* Quantidade Absoluta no Topo com Espaçamento Confortável */}
              <span className="text-[0.875rem] sm:text-[1rem] 2xl:text-[1.125rem] font-black text-light-text-main dark:text-text-main group-hover:text-primary transition-colors truncate leading-none mb-[0.45rem] 2xl:mb-[0.75rem]">
                {peca.qtd}
              </span>

              {/* Pilar de Traços Segmentados (Estilo Equalizador LED) */}
              <div className="w-full max-w-[2.25rem] sm:max-w-[2.5rem] bg-light-surface-elevated/90 dark:bg-surface-elevated/80 border border-light-border dark:border-white/10 rounded-[0.375rem] p-[0.2rem] 2xl:p-[0.25rem] flex flex-col-reverse gap-[0.125rem] 2xl:gap-[0.1875rem] h-[4rem] xl:h-[4.125rem] 2xl:h-[5.25rem] justify-start shadow-[inset_0_2px_5px_rgba(0,0,0,0.5)] dark:shadow-[inset_0_2px_6px_rgba(0,0,0,0.8)] group-hover:border-primary/50 transition-all">
                {Array.from({ length: TOTAL_SEGMENTS }).map((_, idx) => {
                  const isActive = idx < activeSegments;
                  return (
                    <div
                      key={idx}
                      className={`w-full h-[0.22rem] 2xl:h-[0.28rem] rounded-[1.5px] transition-all duration-500 ${
                        isActive
                          ? isHighlight
                            ? 'bg-gradient-to-r from-primary via-cyan-300 to-primary border-t-[1.5px] border-white/70 border-b-[2px] border-black/60 shadow-[0_0_8px_rgba(95,149,152,0.9),0_2px_3px_rgba(0,0,0,0.5)] opacity-100'
                            : 'bg-gradient-to-r from-primary/90 via-cyan-400/90 to-primary/90 border-t-[1.5px] border-white/50 border-b-[2px] border-black/50 shadow-[0_0_5px_rgba(95,149,152,0.7),0_2px_3px_rgba(0,0,0,0.4)] opacity-95'
                          : 'bg-light-chart-track/20 dark:bg-white/[0.03] border-t border-white/[0.04] border-b border-black/30'
                      }`}
                    />
                  );
                })}
              </div>

              {/* Nome da Categoria de Peça sem Quebra nem Corte */}
              <span
                className="text-[0.625rem] sm:text-[0.6875rem] 2xl:text-[0.75rem] font-bold text-light-text-muted dark:text-text-muted text-center mt-[0.375rem] 2xl:mt-[0.625rem] leading-tight truncate w-full px-0.5"
                title={displayName}
              >
                {displayName}
              </span>
            </div>
          );
        })}
      </div>

      {/* Rodapé Padronizado: Pílula de Status com Meta + Pontuação */}
      <div className="pt-[0.5rem] border-t border-light-border dark:border-border/60 flex items-center justify-between flex-wrap 2xl:flex-nowrap text-[0.6875rem] sm:text-[0.75rem] gap-1.5">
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
          className={`font-black shrink-0 ${pontosCalculados > 0 ? 'text-primary' : 'text-rose-500 dark:text-rose-400'
            }`}
        >
          {pontosCalculados.toFixed(1)} / 15,0 pts
        </span>
      </div>
    </BentoCard>
  );
};
