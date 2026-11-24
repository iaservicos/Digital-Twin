import React, { useMemo } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import { ArrowUpRight, CheckCircle2, XCircle } from 'lucide-react';
import { SegmentoType } from '../../common/SegmentoFilterPill';
import { ThermometerSlaGauge } from '../ThermometerSlaGauge';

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

  // Pontos de SLA calculados conforme a regra oficial da Campanha Brilha+:
  // O SLA é um indicador de Equipe, logo a pontuação oficial atribuída ao técnico
  // é sempre calculada e exibida por Equipe (independente do modo de visualização do toggle).
  const pontosCalculados = useMemo(() => {
    if (pontosSla !== undefined && pontosSla !== null && Number(pontosSla) > 0) {
      return Number(pontosSla);
    }
    const slaReferencia = slaTotal ?? slaExibicao;
    if (slaReferencia >= 100.0) return 35.0;
    if (slaReferencia >= 90.0) return 30.0;
    return 0.0;
  }, [pontosSla, slaTotal, slaExibicao]);

  return (
    <BentoCard
      hoverable
      className={`min-h-auto sm:min-h-[18.5rem] xl:min-h-[19.25rem] 2xl:min-h-[24rem] flex flex-col justify-between ${className}`}
      title="SLA da Operação & Individual"
    >
      {/* Cabeçalho Padronizado: Pílula 'SLA da Operação/Individual' + Seletor Bimodal + Botão Ação ↗ */}
      <div className="flex flex-col gap-[0.375rem]">
        <div className="flex items-center justify-between gap-1.5 flex-wrap 2xl:flex-nowrap">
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

      {/* Visualização de SLA: Termômetro com Porcentagem Dinâmica Integrada (100% Centralizado) */}
      <div className="flex items-center justify-center my-auto py-1 w-full">
        <ThermometerSlaGauge
          value={slaExibicao}
          target={90.0}
          max={100.0}
          label={slaMode === 'equipe' ? 'Taxa da Operação' : 'Taxa Individual'}
        />
      </div>

      {/* Rodapé Padronizado: Pílula de Status com Meta + Pontuação */}
      <div className="pt-[0.5rem] border-t border-light-border dark:border-border/60 flex items-center justify-between flex-wrap 2xl:flex-nowrap text-[0.6875rem] sm:text-[0.75rem] gap-1.5">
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
              : 'text-rose-500 dark:text-rose-400'
          }`}
        >
          {pontosCalculados.toFixed(1)} / 35,0 pts
        </span>
      </div>
    </BentoCard>
  );
};
