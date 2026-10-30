import React, { useMemo } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import { ArrowUpRight, CheckCircle2, XCircle } from 'lucide-react';
import { SegmentoType } from '../../common/SegmentoFilterPill';

export interface SlaTotalCardProps {
  slaTotal: number;
  slaGov?: number;
  slaCorp?: number;
  pontosSla?: number;
  selectedSegmento?: SegmentoType;
  onSelectSegmento?: (seg: SegmentoType) => void;
  // Propriedades Bimodais (Individual vs. Equipe)
  canToggleMode?: boolean;
  slaMode?: 'individual' | 'equipe';
  onToggleMode?: (mode: 'individual' | 'equipe') => void;
  operacaoNome?: string;
  slaIndividualTotal?: number;
  slaIndividualGov?: number;
  slaIndividualCorp?: number;
  pontosSlaIndividual?: number;
  onOpenDetailsModal: () => void;
  className?: string;
}

export const SlaTotalCard: React.FC<SlaTotalCardProps> = ({
  slaTotal,
  slaGov,
  slaCorp,
  pontosSla,
  selectedSegmento = 'Total',
  canToggleMode = true,
  slaMode = 'equipe',
  onToggleMode,
  operacaoNome,
  slaIndividualTotal,
  slaIndividualGov,
  slaIndividualCorp,
  pontosSlaIndividual,
  onOpenDetailsModal,
  className = ''
}) => {
  const slaExibicao = useMemo(() => {
    const isIndiv = slaMode === 'individual';
    if (isIndiv) {
      if (selectedSegmento === 'Gov') return slaIndividualGov ?? slaIndividualTotal ?? 0;
      if (selectedSegmento === 'Corp') return slaIndividualCorp ?? slaIndividualTotal ?? 0;
      return slaIndividualTotal ?? 0;
    } else {
      if (selectedSegmento === 'Gov') return slaGov ?? slaTotal ?? 0;
      if (selectedSegmento === 'Corp') return slaCorp ?? slaTotal ?? 0;
      return slaTotal ?? 0;
    }
  }, [slaMode, selectedSegmento, slaTotal, slaGov, slaCorp, slaIndividualTotal, slaIndividualGov, slaIndividualCorp]);

  // Pontos de SLA calculados conforme a regra oficial:
  // Meta: >= 90% (Gatilho da Equipe)
  // >= 100%: 33.5 pts
  // 90% a 99.99%: 29.0 pts
  // < 90%: 0.0 pts
  const pontosCalculados = useMemo(() => {
    if (slaMode === 'equipe') {
      if (pontosSla !== undefined && pontosSla !== null) {
        return Number(pontosSla);
      }
    } else {
      if (pontosSlaIndividual !== undefined && pontosSlaIndividual !== null) {
        return Number(pontosSlaIndividual);
      }
    }
    if (slaExibicao >= 100.0) return 33.5;
    if (slaExibicao >= 90.0) return 29.0;
    return 0.0;
  }, [slaMode, pontosSla, pontosSlaIndividual, slaExibicao]);

  // Gauge circular radial calibrado em proporção harmônica e respiro interno (em REM)
  const radius = 40;
  const circumference = 2 * Math.PI * radius; // ~251.33
  const gap = 10; // Respiro visual entre as pontas arredondadas dos arcos
  const usableLength = circumference - gap * 2;
  const activeLength = Math.max(0, Math.min(usableLength, (Math.min(slaExibicao, 100) / 100) * usableLength));
  const trackLength = Math.max(0, usableLength - activeLength);

  return (
    <BentoCard
      hoverable
      className={`min-h-[19.5rem] sm:min-h-[22.5rem] 2xl:min-h-[25rem] flex flex-col justify-between ${className}`}
      title="SLA da Operação & Individual"
    >
      {/* Cabeçalho Padronizado: Pílula 'SLA da Operação/Individual' + Seletor Bimodal + Botão Ação ↗ */}
      <div className="flex flex-col gap-[0.375rem]">
        <div className="flex items-center justify-between gap-[0.375rem] flex-wrap sm:flex-nowrap">
          <div className="flex items-center gap-[0.375rem]">
            <div className="inline-flex items-center px-[0.625rem] py-[0.1875rem] rounded-full bg-light-surface-elevated/90 dark:bg-surface-elevated/80 border border-light-border dark:border-white/10 text-[0.6875rem] sm:text-[0.75rem] font-bold text-light-text-main dark:text-text-main shadow-xs">
              {slaMode === 'equipe' ? 'SLA da Operação' : 'SLA Individual'}
            </div>
            {selectedSegmento !== 'Total' && (
              <span className="text-[0.5625rem] font-black uppercase tracking-wider px-[0.375rem] py-[0.0625rem] rounded-full bg-primary/15 text-primary border border-primary/30">
                {selectedSegmento}
              </span>
            )}
          </div>

          <div className="flex items-center gap-[0.375rem] shrink-0">
            {/* Seletor Bimodal Individual | Equipe idêntico ao Card 5 */}
            {canToggleMode && onToggleMode && (
              <div
                onClick={(e) => e.stopPropagation()}
                className="flex items-center p-[0.125rem] rounded-[0.5rem] bg-light-surface-elevated dark:bg-surface border border-light-border dark:border-border text-[0.5625rem] sm:text-[0.625rem] font-bold"
              >
                <button
                  type="button"
                  onClick={() => onToggleMode('individual')}
                  className={`px-[0.375rem] sm:px-[0.5rem] py-[0.125rem] rounded-[0.375rem] border transition-all cursor-pointer ${
                    slaMode === 'individual'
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
                    slaMode === 'equipe'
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
                onOpenDetailsModal();
              }}
              className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-primary/20 text-light-text-muted dark:text-text-muted hover:text-primary flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border"
              title="Ver explicação conceitual e faixas de pontuação do SLA"
            >
              <ArrowUpRight size={15} />
            </button>
          </div>
        </div>
      </div>

      {/* Gauge Circular Central Calibrado em REM com Porcentagem e Status */}
      <div className="flex flex-col items-center justify-center my-auto py-[0.375rem]">
        <div className="relative w-[9rem] h-[9rem] sm:w-[10.5rem] sm:h-[10.5rem] xl:w-[11.5rem] xl:h-[11.5rem] 2xl:w-[12.5rem] 2xl:h-[12.5rem] flex items-center justify-center">
          <svg className="w-full h-full transform -rotate-90" viewBox="0 0 100 100">
            {/* Trilha Inativa (Restante com gap nas pontas) */}
            <circle
              cx="50"
              cy="50"
              r={radius}
              className="text-light-chart-track dark:text-chart-track transition-all duration-1000 ease-out"
              strokeWidth="8"
              stroke="currentColor"
              fill="transparent"
              strokeLinecap="round"
              strokeDasharray={`${trackLength} ${circumference}`}
              strokeDashoffset={-(activeLength + gap)}
            />
            {/* Arco Ativo de SLA (Progresso com gap e pontas arredondadas) */}
            <circle
              cx="50"
              cy="50"
              r={radius}
              className={`transition-all duration-1000 ease-out ${
                slaExibicao >= 90.0
                  ? 'text-primary drop-shadow-glow-primary'
                  : 'text-amber-400 drop-shadow-[0_0_8px_rgba(251,191,36,0.5)]'
              }`}
              strokeWidth="8"
              strokeDasharray={`${activeLength} ${circumference}`}
              strokeDashoffset={0}
              strokeLinecap="round"
              stroke="currentColor"
              fill="transparent"
            />
          </svg>
          <div className="absolute inset-0 flex items-center justify-center text-center select-none pointer-events-none">
            <span className={`text-[1.75rem] sm:text-[2rem] 2xl:text-[2.25rem] font-black tracking-tight leading-none ${
              slaExibicao >= 90.0 ? 'text-emerald-500 dark:text-emerald-400' : 'text-rose-500 dark:text-rose-400'
            }`}>
              {slaExibicao.toFixed(2)}%
            </span>
          </div>
        </div>
      </div>

      {/* Rodapé Padronizado: Pílula de Status com Meta + Pontuação */}
      <div className="pt-[0.5rem] border-t border-light-border dark:border-border/60 flex items-center justify-between text-[0.6875rem] sm:text-[0.75rem] gap-[0.5rem]">
        {/* Pílula de Status com Meta Integrada */}
        {slaExibicao >= 90.0 ? (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-bold text-[0.6875rem] shadow-xs">
            <CheckCircle2 size={12} />
            <span>Meta Atingida (≥ 90.0%)</span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 font-bold text-[0.6875rem] shadow-xs">
            <XCircle size={12} />
            <span>Abaixo da Meta (≥ 90.0%)</span>
          </span>
        )}

        {/* Pontuação */}
        <span
          className={`font-black shrink-0 ${
            pontosCalculados > 0
              ? 'text-primary'
              : 'text-amber-500 dark:text-amber-400'
          }`}
        >
          {pontosCalculados.toFixed(1)} / 33,5 pts
        </span>
      </div>
    </BentoCard>
  );
};
