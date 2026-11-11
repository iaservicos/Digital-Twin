import React, { useState, useMemo, useEffect } from 'react';
import {
  X,
  Calendar,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Layers,
  Sparkles
} from 'lucide-react';
import {
  format,
  parseISO,
  startOfMonth,
  endOfMonth,
  eachDayOfInterval,
  getDay,
  isToday as checkIsToday,
  addMonths,
  subMonths
} from 'date-fns';
import { ptBR } from 'date-fns/locale';

export interface ModalCalendarioCompletoProps {
  isOpen: boolean;
  onClose: () => void;
  selectedDate: string;
  onSelectDate: (dateStr: string) => void;
  chamadosPorDia: Record<string, number>;
  totalChamadosCampanha?: number;
  dataInicioCampanha?: string;
  dataFimCampanha?: string;
  nomeCampanha?: string;
  onOpenHistoricoModal?: (dateStr?: string) => void;
}

const DIAS_SEMANA_HEADERS = ['DOM', 'SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SÁB'];

export const ModalCalendarioCompleto: React.FC<ModalCalendarioCompletoProps> = ({
  isOpen,
  onClose,
  selectedDate,
  onSelectDate,
  chamadosPorDia = {},
  totalChamadosCampanha = 0,
  dataInicioCampanha,
  dataFimCampanha,
  nomeCampanha = 'Campanha Vigente',
  onOpenHistoricoModal
}) => {
  // Mês em visualização no calendário
  const [currentMonth, setCurrentMonth] = useState<Date>(() => {
    if (selectedDate) {
      try {
        const d = parseISO(selectedDate);
        if (!isNaN(d.getTime())) return d;
      } catch {
        // fallback
      }
    }
    return new Date();
  });

  // Atualiza o mês em exibição quando selectedDate mudar externamente
  useEffect(() => {
    if (selectedDate) {
      try {
        const d = parseISO(selectedDate);
        if (!isNaN(d.getTime())) setCurrentMonth(d);
      } catch {
        // fallback
      }
    }
  }, [selectedDate]);

  // Tecla ESC para fechar
  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  // Cálculos do Grid Mensal
  const { diasNoMes, offsetDias, nomeMesAno, diasComChamadosCount, totalChamadosMes } = useMemo(() => {
    const start = startOfMonth(currentMonth);
    const end = endOfMonth(currentMonth);
    const dias = eachDayOfInterval({ start, end });
    const offset = getDay(start); // 0 = Domingo, 1 = Segunda, etc.
    const mesAno = format(currentMonth, "MMMM 'de' yyyy", { locale: ptBR });

    let chamadosMes = 0;
    let diasComChamados = 0;

    const diasFormatados = dias.map((dia) => {
      const dStr = format(dia, 'yyyy-MM-dd');
      const count = chamadosPorDia[dStr] || 0;
      if (count > 0) {
        chamadosMes += count;
        diasComChamados++;
      }

      // Verifica se está dentro dos limites da campanha
      let foraCampanha = false;
      if (dataInicioCampanha && dStr < dataInicioCampanha) foraCampanha = true;
      if (dataFimCampanha && dStr > dataFimCampanha) foraCampanha = true;

      const isCurrentDay = checkIsToday(dia);
      const isSelected = dStr === selectedDate;

      return {
        dStr,
        diaNum: format(dia, 'd'),
        count,
        isCurrentDay,
        isSelected,
        foraCampanha
      };
    });

    return {
      diasNoMes: diasFormatados,
      offsetDias: offset,
      nomeMesAno: mesAno.charAt(0).toUpperCase() + mesAno.slice(1),
      diasComChamadosCount: diasComChamados,
      totalChamadosMes: chamadosMes
    };
  }, [currentMonth, chamadosPorDia, selectedDate, dataInicioCampanha, dataFimCampanha]);

  const dataSelecionadaExtenso = useMemo(() => {
    if (!selectedDate) return 'Nenhum dia selecionado';
    try {
      const d = parseISO(selectedDate);
      if (isNaN(d.getTime())) return selectedDate;
      const str = format(d, "EEEE, d 'de' MMMM 'de' yyyy", { locale: ptBR });
      return str.charAt(0).toUpperCase() + str.slice(1);
    } catch {
      return selectedDate;
    }
  }, [selectedDate]);

  const chamadosNoDiaSelecionado = selectedDate ? (chamadosPorDia[selectedDate] || 0) : 0;

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-slate-950/75 backdrop-blur-md animate-fadeIn">
      <div 
        className="relative w-full max-w-2xl bg-light-surface dark:bg-surface border border-light-border dark:border-border rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[92vh] animate-scaleUp"
        onClick={(e) => e.stopPropagation()}
      >
        {/* CABEÇALHO */}
        <div className="p-4 sm:p-5 border-b border-light-border dark:border-border/80 flex items-center justify-between bg-light-surface-elevated/40 dark:bg-surface-elevated/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary/10 border border-primary/30 flex items-center justify-center text-primary shrink-0 shadow-xs">
              <Calendar size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base sm:text-lg font-black text-light-text-main dark:text-text-main tracking-tight">
                  Calendário de Atendimentos
                </h3>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-primary/15 text-primary border border-primary/30">
                  {nomeCampanha}
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted mt-0.5">
                Visão completa dos chamados atendidos ao longo do ciclo
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="w-9 h-9 rounded-xl flex items-center justify-center text-light-text-muted hover:text-light-text-main dark:text-text-muted dark:hover:text-text-main bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border/60 hover:bg-rose-500/10 hover:border-rose-500/40 hover:text-rose-500 transition-colors cursor-pointer"
            title="Fechar (Esc)"
          >
            <X size={18} />
          </button>
        </div>

        {/* NAVEGAÇÃO ENTRE MESES E SUMÁRIO */}
        <div className="px-4 sm:px-6 pt-4 pb-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          {/* Seletor do Mês */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setCurrentMonth((prev) => subMonths(prev, 1))}
              className="w-8 h-8 rounded-lg flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border/60 transition-colors cursor-pointer"
              title="Mês anterior"
            >
              <ChevronLeft size={16} />
            </button>
            <span className="text-sm font-black text-light-text-main dark:text-text-main min-w-[140px] text-center">
              {nomeMesAno}
            </span>
            <button
              type="button"
              onClick={() => setCurrentMonth((prev) => addMonths(prev, 1))}
              className="w-8 h-8 rounded-lg flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border/60 transition-colors cursor-pointer"
              title="Próximo mês"
            >
              <ChevronRight size={16} />
            </button>
          </div>

          {/* Cards de Resumo Rápido */}
          <div className="flex items-center gap-2 text-xs">
            <div className="px-2.5 py-1 rounded-lg bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border/60 flex items-center gap-1.5">
              <span className="text-light-text-muted dark:text-text-muted">Total no mês:</span>
              <strong className="text-primary font-black">{totalChamadosMes}</strong>
            </div>
            <div className="px-2.5 py-1 rounded-lg bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border/60 flex items-center gap-1.5">
              <span className="text-light-text-muted dark:text-text-muted">Dias c/ produção:</span>
              <strong className="text-light-text-main dark:text-text-main font-black">{diasComChamadosCount}</strong>
            </div>
          </div>
        </div>

        {/* GRADE DO CALENDÁRIO (7 COLUNAS: DOM a SÁB) */}
        <div className="p-4 sm:p-6 overflow-y-auto">
          {/* Cabeçalho dos dias da semana */}
          <div className="grid grid-cols-7 gap-1.5 sm:gap-2 mb-2 text-center">
            {DIAS_SEMANA_HEADERS.map((dia) => (
              <div 
                key={dia} 
                className="text-[11px] font-black uppercase text-light-text-muted dark:text-text-muted py-1 tracking-wider"
              >
                {dia}
              </div>
            ))}
          </div>

          {/* Células de Dias */}
          <div className="grid grid-cols-7 gap-1.5 sm:gap-2">
            {/* Células vazias para offset antes do dia 1 */}
            {Array.from({ length: offsetDias }).map((_, idx) => (
              <div key={`offset-${idx}`} className="h-16 sm:h-20 rounded-xl bg-transparent opacity-0 pointer-events-none" />
            ))}

            {/* Dias reais do mês */}
            {diasNoMes.map((dia) => {
              const temAtendimento = dia.count > 0;

              return (
                <button
                  key={dia.dStr}
                  type="button"
                  disabled={dia.foraCampanha}
                  onClick={() => onSelectDate(dia.dStr)}
                  className={`relative h-16 sm:h-20 rounded-xl p-1.5 sm:p-2 flex flex-col justify-between items-start transition-all cursor-pointer border text-left select-none group ${
                    dia.foraCampanha
                      ? 'opacity-25 bg-slate-500/5 border-transparent cursor-not-allowed'
                      : dia.isSelected
                        ? 'bg-primary text-slate-950 font-black border-primary shadow-md shadow-primary/25 scale-[1.02]'
                        : dia.isCurrentDay
                          ? 'bg-primary/10 border-primary/70 text-primary shadow-xs hover:border-primary'
                          : temAtendimento
                            ? 'bg-primary/5 hover:bg-primary/15 dark:bg-surface-elevated/70 dark:hover:bg-surface-elevated border-primary/30 dark:border-primary/40 text-light-text-main dark:text-text-main'
                            : 'bg-light-surface-elevated/50 dark:bg-surface-elevated/30 border-light-border dark:border-border/50 text-light-text-muted dark:text-text-muted hover:border-light-borderStrong dark:hover:border-border'
                  }`}
                >
                  {/* Topo da célula: Dia do mês + Badge de Hoje */}
                  <div className="w-full flex items-center justify-between">
                    <span className={`text-xs sm:text-sm font-black ${
                      dia.isSelected ? 'text-slate-950' : dia.isCurrentDay ? 'text-primary' : ''
                    }`}>
                      {dia.diaNum}
                    </span>

                    {dia.isCurrentDay && !dia.isSelected && (
                      <span className="px-1 py-0.2 rounded text-[8px] font-black uppercase tracking-tight bg-primary text-slate-950">
                        Hoje
                      </span>
                    )}
                  </div>

                  {/* Rodapé da célula: Contagem de Atendimentos */}
                  <div className="w-full flex items-center justify-between mt-auto">
                    {temAtendimento ? (
                      <span className={`text-[10px] sm:text-xs font-black px-1.5 py-0.5 rounded-md flex items-center gap-1 ${
                        dia.isSelected 
                          ? 'bg-slate-950/20 text-slate-950' 
                          : 'bg-primary/20 text-primary border border-primary/30'
                      }`}>
                        <span>{dia.count}</span>
                        <span className="hidden sm:inline text-[9px] font-medium opacity-90">
                          {dia.count === 1 ? 'chamado' : 'chamados'}
                        </span>
                      </span>
                    ) : (
                      <span className="text-[10px] opacity-40 font-medium">0</span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* PAINEL INFERIOR: DIA SELECIONADO E AÇÕES */}
        <div className="p-4 sm:p-5 border-t border-light-border dark:border-border/80 bg-light-surface-elevated/60 dark:bg-surface-elevated/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-light-text-muted dark:text-text-muted font-bold">
                Dia selecionado:
              </span>
              <span className="text-xs sm:text-sm font-black text-light-text-main dark:text-text-main">
                {dataSelecionadaExtenso}
              </span>
            </div>
            <p className="text-xs text-primary font-bold mt-0.5">
              {chamadosNoDiaSelecionado === 0 
                ? 'Nenhum atendimento registrado nesta data' 
                : `${chamadosNoDiaSelecionado} ${chamadosNoDiaSelecionado === 1 ? 'atendimento registrado' : 'atendimentos registrados'}`}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {chamadosNoDiaSelecionado > 0 && onOpenHistoricoModal && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenHistoricoModal(selectedDate);
                }}
                className="px-3 py-2 rounded-xl text-xs font-black bg-primary text-slate-950 hover:brightness-110 shadow-xs flex items-center gap-1.5 transition-all cursor-pointer"
              >
                <span>Ver lista do dia</span>
                <ArrowUpRight size={14} />
              </button>
            )}

            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-black bg-light-surface-elevated dark:bg-surface border border-light-border dark:border-border text-light-text-main dark:text-text-main hover:bg-primary/10 hover:border-primary/40 transition-colors cursor-pointer"
            >
              Aplicar no Dashboard
            </button>
          </div>
        </div>

        {/* LEGENDA VISUAL */}
        <div className="px-4 sm:px-6 py-2.5 border-t border-light-border/60 dark:border-border/40 bg-light-surface dark:bg-surface text-[10px] text-light-text-muted dark:text-text-muted flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-primary" />
              <span>Selecionado</span>
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-primary/20 border border-primary/50" />
              <span>Com Chamados</span>
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm border-2 border-primary" />
              <span>Hoje</span>
            </span>
          </div>

          <span>Total na Campanha: <strong className="text-light-text-main dark:text-text-main">{totalChamadosCampanha}</strong></span>
        </div>
      </div>
    </div>
  );
};

export default ModalCalendarioCompleto;

