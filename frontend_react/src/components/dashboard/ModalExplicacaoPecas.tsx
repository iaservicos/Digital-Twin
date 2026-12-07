import React, { useMemo } from 'react';
import {
  Calculator,
  Target,
  CheckCircle2,
  AlertTriangle,
  X,
  ArrowUpRight,
  ShieldCheck,
  Laptop,
  Cpu
} from 'lucide-react';
import { toTitleCase } from '../../utils/stringFormatters';

export interface ModalExplicacaoPecasProps {
  isOpen: boolean;
  onClose: () => void;
  percentualConsumo: number;
  pontosPecas?: number;
  totalPecasElegiveis: number;
  totalComputadores: number;
  totalAtendimentos?: number;
  tecnicoNome?: string;
  selectedMonth?: string;
  onOpenListagemPecas?: () => void;
}

export const ModalExplicacaoPecas: React.FC<ModalExplicacaoPecasProps> = ({
  isOpen,
  onClose,
  percentualConsumo,
  pontosPecas,
  totalPecasElegiveis,
  totalComputadores,
  totalAtendimentos,
  tecnicoNome,
  selectedMonth,
  onOpenListagemPecas
}) => {
  if (!isOpen) return null;

  const metaPercentual = 25.0;
  const pesoMaximo = 15.0;

  // Chamados avaliados (computadores e notebooks, fallback para totalAtendimentos)
  const chamadosAvaliados = totalComputadores > 0 ? totalComputadores : (totalAtendimentos || 0);
  const pecasEfetivas = totalPecasElegiveis || 0;

  // Taxa calculada dinamicamente a partir dos números reais
  const taxaEfetiva = useMemo(() => {
    if (percentualConsumo !== undefined && percentualConsumo !== null && percentualConsumo > 0) {
      return Number(percentualConsumo);
    }
    if (chamadosAvaliados > 0) {
      return Number(((pecasEfetivas / chamadosAvaliados) * 100).toFixed(1));
    }
    return 0.0;
  }, [percentualConsumo, pecasEfetivas, chamadosAvaliados]);

  // Nota obtida: se já vier pontosPecas definido, utiliza; caso contrário aplica a regra oficial
  const notaObtida = useMemo(() => {
    if (pontosPecas !== undefined && pontosPecas !== null) {
      return Number(pontosPecas);
    }
    return taxaEfetiva <= metaPercentual ? pesoMaximo : 0.0;
  }, [pontosPecas, taxaEfetiva]);

  const atingiuMeta = taxaEfetiva <= metaPercentual;
  const taxaFormatada = taxaEfetiva.toFixed(1).replace('.', ',');
  const notaFormatada = notaObtida.toFixed(1).replace('.', ',');

  return (
    <div className="fixed inset-0 lg:left-64 z-50 flex items-center justify-center p-3 sm:p-5 bg-black/60 backdrop-blur-md animate-fade-in">
      <div className="glass-bento border border-light-border dark:border-border rounded-2xl w-full max-w-2xl max-h-[92vh] flex flex-col shadow-2xl overflow-hidden text-light-text-main dark:text-text-main relative animate-in zoom-in-95">
        
        {/* HEADER */}
        <div className="p-4 sm:p-5 border-b border-light-border dark:border-border flex justify-between items-center bg-light-background/70 dark:bg-input-bg/70">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary shadow-xs shrink-0">
              <Calculator size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-[0.625rem] font-bold tracking-wide uppercase px-2 py-0.5 rounded-full bg-primary/10 text-primary border border-primary/20 flex items-center gap-1">
                  <Target size={11} /> Consumo de Peças
                </span>
                {selectedMonth && (
                  <span className="text-xs text-light-text-muted dark:text-text-muted font-medium capitalize">
                    • {selectedMonth}
                  </span>
                )}
                <span className="text-xs text-light-text-muted dark:text-text-muted font-medium">
                  • Peso: 15,0 pts
                </span>
              </div>
              <h2 className="text-base sm:text-lg font-bold text-light-text-main dark:text-text-main leading-tight mt-0.5">
                {tecnicoNome ? `Situação: ${toTitleCase(tecnicoNome)}` : 'Detalhamento do Indicador'}
              </h2>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-white/10 text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover transition-colors cursor-pointer"
            title="Fechar"
          >
            <X size={18} />
          </button>
        </div>

        {/* BODY */}
        <div className="p-4 sm:p-5 overflow-y-auto space-y-4 text-xs sm:text-sm">
          
          {/* GRID COM OS 4 INDICADORES RESUMIDOS (DINÂMICOS) */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 sm:gap-3">
            
            {/* Taxa */}
            <div className="p-3 rounded-xl bg-light-surface/60 dark:bg-surface-elevated/40 border border-light-border dark:border-border/60 flex flex-col justify-between">
              <span className="text-[0.6875rem] uppercase font-bold text-light-text-muted dark:text-text-muted">
                Taxa
              </span>
              <div className="my-1">
                <span className={`text-xl sm:text-2xl font-black ${atingiuMeta ? 'text-emerald-500 dark:text-emerald-400' : 'text-rose-500 dark:text-rose-400'}`}>
                  {taxaFormatada}%
                </span>
              </div>
              <span className="text-[0.6875rem] text-light-text-muted dark:text-text-muted">
                Meta: ≤ 25,0%
              </span>
            </div>

            {/* Chamados */}
            <div className="p-3 rounded-xl bg-light-surface/60 dark:bg-surface-elevated/40 border border-light-border dark:border-border/60 flex flex-col justify-between">
              <span className="text-[0.6875rem] uppercase font-bold text-light-text-muted dark:text-text-muted">
                Chamados
              </span>
              <div className="my-1">
                <span className="text-xl sm:text-2xl font-black text-light-text-main dark:text-text-main">
                  {chamadosAvaliados}
                </span>
              </div>
              <span className="text-[0.6875rem] text-light-text-muted dark:text-text-muted">
                Computadores
              </span>
            </div>

            {/* Peças Efetivas */}
            <div className="p-3 rounded-xl bg-light-surface/60 dark:bg-surface-elevated/40 border border-light-border dark:border-border/60 flex flex-col justify-between">
              <span className="text-[0.6875rem] uppercase font-bold text-light-text-muted dark:text-text-muted">
                Peças Efetivas
              </span>
              <div className="my-1">
                <span className="text-xl sm:text-2xl font-black text-light-text-main dark:text-text-main">
                  {pecasEfetivas}
                </span>
              </div>
              <span className="text-[0.6875rem] text-light-text-muted dark:text-text-muted">
                PLM, SSD, HD, Tela
              </span>
            </div>

            {/* Nota */}
            <div className="p-3 rounded-xl bg-light-surface/60 dark:bg-surface-elevated/40 border border-light-border dark:border-border/60 flex flex-col justify-between">
              <span className="text-[0.6875rem] uppercase font-bold text-light-text-muted dark:text-text-muted">
                Nota
              </span>
              <div className="my-1">
                <span className={`text-xl sm:text-2xl font-black ${atingiuMeta ? 'text-emerald-500 dark:text-emerald-400' : 'text-rose-500 dark:text-rose-400'}`}>
                  {notaFormatada}
                </span>
                <span className="text-xs text-light-text-muted dark:text-text-muted font-bold ml-1">
                  / 15,0
                </span>
              </div>
              <span className={`text-[0.6875rem] font-semibold ${atingiuMeta ? 'text-emerald-500 dark:text-emerald-400' : 'text-rose-500 dark:text-rose-400'}`}>
                {atingiuMeta ? 'Meta atingida' : 'Zerado (> 25%)'}
              </span>
            </div>

          </div>

          {/* MEMÓRIA DE CÁLCULO DINÂMICA */}
          <div className="p-3.5 sm:p-4 rounded-xl bg-light-surface/70 dark:bg-surface-elevated/50 border border-light-border dark:border-border/70 space-y-2.5">
            <div className="flex items-center justify-between text-xs font-bold text-light-text-main dark:text-text-main">
              <span className="flex items-center gap-1.5 text-primary">
                <Cpu size={14} /> Memória de Cálculo Dinâmica
              </span>
              <span className="font-mono text-[0.6875rem] px-2 py-0.5 rounded bg-primary/10 text-primary">
                Fórmula Oficial
              </span>
            </div>

            <div className="p-2.5 rounded-lg bg-light-background/80 dark:bg-background/60 font-mono text-xs sm:text-[0.8125rem] text-light-text-main dark:text-text-main flex flex-col gap-1 border border-light-border/60 dark:border-white/5">
              <div className="text-light-text-muted dark:text-text-muted text-[0.6875rem]">
                Taxa (%) = (Peças Efetivas ÷ Chamados Avaliados) × 100
              </div>
              <div className="font-bold flex items-center gap-2">
                <span>Taxa = ({pecasEfetivas} ÷ {chamadosAvaliados}) × 100</span>
                <span className="text-primary">= {taxaFormatada}%</span>
              </div>
            </div>

            {/* Veredito Dinâmico */}
            <div className={`p-2.5 rounded-lg flex items-start gap-2 text-xs ${
              atingiuMeta 
                ? 'bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-300' 
                : 'bg-rose-500/10 border border-rose-500/20 text-rose-700 dark:text-rose-300'
            }`}>
              {atingiuMeta ? (
                <CheckCircle2 size={16} className="text-emerald-500 shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle size={16} className="text-rose-500 shrink-0 mt-0.5" />
              )}
              <div className="leading-relaxed">
                {atingiuMeta ? (
                  <span>
                    <strong>Dentro da Meta:</strong> A taxa de <strong>{taxaFormatada}%</strong> respeitou o teto máximo estipulado (≤ 25,0%). Pontuação atribuída: <strong>15,0 pontos</strong>.
                  </span>
                ) : (
                  <span>
                    <strong>Acima do Teto:</strong> A taxa de <strong>{taxaFormatada}%</strong> superou o teto estipulado de 25,0%. Pelo regulamento, quando o consumo de peças ultrapassa 25,0%, o indicador zera: <strong>0,0 pontos</strong>.
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* REGRAS OFICIAIS RESUMIDAS */}
          <div className="p-3.5 sm:p-4 rounded-xl bg-light-surface/40 dark:bg-surface-elevated/30 border border-light-border dark:border-border/50 space-y-2">
            <span className="text-xs font-bold text-light-text-main dark:text-text-main flex items-center gap-1.5">
              <ShieldCheck size={14} className="text-primary" /> Regras Oficiais do Indicador
            </span>
            <ul className="space-y-1.5 text-xs text-light-text-secondary dark:text-text-muted leading-relaxed">
              <li className="flex items-start gap-2">
                <span className="text-primary font-bold">•</span>
                <span>
                  <strong>Meta Binária:</strong> Taxa de consumo <strong>≤ 25,0%</strong> garante <strong>15,0 pontos</strong> (nota total). Acima de <strong>25,0%</strong> zera a pontuação (<strong>0,0 pontos</strong>).
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary font-bold">•</span>
                <span>
                  <strong>4 Categorias Elegíveis:</strong> Apenas trocas de <strong>Placa-Mãe (PLM), SSD, HD e Tela LCD</strong> em Desktops e Notebooks entram no numerador.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary font-bold">•</span>
                <span>
                  <strong>Critérios de Expurgo:</strong> Peças com defeito de fabricação (<strong>RMDF - A028</strong>) e chamados de <strong>Urnas TSE</strong> são 100% desconsiderados do cálculo.
                </span>
              </li>
            </ul>
          </div>

        </div>

        {/* FOOTER */}
        <div className="p-3.5 sm:p-4 border-t border-light-border dark:border-border flex items-center justify-between gap-3 bg-light-background/60 dark:bg-input-bg/60">
          {onOpenListagemPecas ? (
            <button
              onClick={() => {
                onClose();
                onOpenListagemPecas();
              }}
              className="text-xs font-semibold text-primary hover:underline flex items-center gap-1 cursor-pointer"
            >
              Ver Lista de Chamados Analíticos <ArrowUpRight size={13} />
            </button>
          ) : (
            <div />
          )}

          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-xl bg-primary text-white font-bold text-xs hover:bg-primary/90 transition-all cursor-pointer shadow-xs"
          >
            Entendido
          </button>
        </div>

      </div>
    </div>
  );
};
