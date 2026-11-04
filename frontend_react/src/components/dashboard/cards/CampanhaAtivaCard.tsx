import React, { useState, useMemo, useRef, useEffect } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import {
  Award,
  Users,
  Calendar,
  Clock,
  ArrowUpRight,
  CheckCircle2,
  XCircle,
  Info,
  ChevronLeft,
  ChevronRight,
  TrendingUp,
  Activity,
  Layers
} from 'lucide-react';
import { useAuthStore } from '../../../store/authStore';
import {
  format,
  parseISO,
  startOfMonth,
  endOfMonth,
  eachDayOfInterval,
  getDay,
  addDays,
  subDays
} from 'date-fns';
import { ptBR } from 'date-fns/locale';

export interface CampanhaAtivaCardProps {
  campanhaInfo: {
    nomeCampanha?: string;
    tema?: string;
    totalParticipantes?: number;
    participantesAtivos?: number;
    duracaoDias?: number;
    diasRestantes?: number;
    progressoTempo?: number;
    dataInicio?: string;
    dataFim?: string;
    duracaoMeses?: number;
  } | null;
  campanhaPeriodoFormatado?: string;
  selectedMonth: string;
  onSelectMonth: (month: string) => void;
  historicoMeses?: { mes: string; mesReferencia?: string }[];
  percentualSla: number;
  pontosTotal?: number;
  elegivel?: boolean;
  pontosSla?: number;
  pontosReincidencia?: number;
  pontosReincidenciaEquipe?: number;
  pontosPecas?: number;
  pontosPerdidos?: number;
  pontosTreinamento?: number;
  // Integração do Pickup Roller de Atendimentos
  chamadosData?: {
    ultimoAtendimento: string | null;
    atendimentosPorDia: Record<string, number>;
    totalChamados: number;
  };
  selectedDate?: string;
  onSelectDate?: (date: string) => void;
  onOpenHistoricoModal?: (date?: string) => void;
  // Ações do cabeçalho
  onOpenDetailsModal?: () => void;
  onOpenSlaExplicacaoModal?: () => void;
  onOpenSlaModal?: () => void;
  className?: string;
}

const MESES_NOMES = [
  'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
  'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
];

const DIAS_SEMANA_ABREV = ['DOM', 'SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SÁB'];

export const CampanhaAtivaCard: React.FC<CampanhaAtivaCardProps> = ({
  campanhaInfo,
  campanhaPeriodoFormatado = '',
  selectedMonth,
  onSelectMonth,
  historicoMeses = [],
  percentualSla,
  pontosTotal,
  elegivel,
  pontosSla = 0.0,
  pontosReincidencia = 0.0,
  pontosReincidenciaEquipe = 0.0,
  pontosPecas = 0.0,
  pontosPerdidos = 0.0,
  pontosTreinamento,
  chamadosData = { ultimoAtendimento: null, atendimentosPorDia: {}, totalChamados: 0 },
  selectedDate = '',
  onSelectDate,
  onOpenHistoricoModal,
  onOpenDetailsModal,
  onOpenSlaExplicacaoModal,
  onOpenSlaModal,
  className = ''
}) => {
  const user = useAuthStore((state) => state.user);

  const isCampanhaInteira =
    selectedMonth === 'Campanha Inteira' || selectedMonth === 'Média Final';
  const selLower = (selectedMonth || '').toLowerCase();

  // Lista dinâmica e sanitizada dos meses pertencentes à campanha ativa
  const mesesCampanha = useMemo(() => {
    if (historicoMeses && historicoMeses.length > 0) {
      const limpos = historicoMeses.filter((h) => h.mes && h.mes !== 'Média Final');
      if (campanhaInfo?.dataInicio && campanhaInfo?.dataFim) {
        const dIni = campanhaInfo.dataInicio.substring(0, 7);
        const dFim = campanhaInfo.dataFim.substring(0, 7);
        const filtrados = limpos.filter((h) => {
          if (!h.mesReferencia) return true;
          const ref = h.mesReferencia.substring(0, 7);
          return ref >= dIni && ref <= dFim;
        });
        if (filtrados.length > 0) return filtrados;
      } else {
        return limpos;
      }
    }

    if (campanhaInfo?.dataInicio) {
      try {
        const [anoStr, mesStr] = campanhaInfo.dataInicio.split('-');
        let ano = parseInt(anoStr, 10);
        let mes = parseInt(mesStr, 10);
        const duracao = Math.max(1, campanhaInfo.duracaoMeses || 1);
        const gerados: { mes: string; mesReferencia: string }[] = [];
        for (let i = 0; i < duracao; i++) {
          const nomeMes = MESES_NOMES[mes - 1] || `Mês ${mes}`;
          const mesRefStr = `${ano}-${String(mes).padStart(2, '0')}-01`;
          gerados.push({ mes: nomeMes, mesReferencia: mesRefStr });
          mes++;
          if (mes > 12) {
            mes = 1;
            ano++;
          }
        }
        return gerados;
      } catch {
        // fallback silencioso
      }
    }

    const defaultMes = campanhaInfo?.dataInicio
      ? MESES_NOMES[parseInt(campanhaInfo.dataInicio.split('-')[1], 10) - 1] || 'Outubro'
      : 'Outubro';
    const defaultRef = campanhaInfo?.dataInicio?.substring(0, 7)
      ? `${campanhaInfo.dataInicio.substring(0, 7)}-01`
      : '2026-10-01';
    return [{ mes: defaultMes, mesReferencia: defaultRef }];
  }, [historicoMeses, campanhaInfo]);

  useEffect(() => {
    if (mesesCampanha.length === 1) {
      const unicoMes = mesesCampanha[0].mes;
      if (selectedMonth === 'Campanha Inteira' || selectedMonth === 'Média Final') {
        onSelectMonth(unicoMes);
      }
    }
  }, [mesesCampanha, selectedMonth, onSelectMonth]);

  const apenasUmMes = mesesCampanha.length <= 1;

  const isEncerrada = useMemo(() => {
    if (campanhaInfo?.diasRestantes !== undefined && campanhaInfo.diasRestantes <= 0) {
      return true;
    }
    if (campanhaInfo?.dataFim) {
      try {
        const dataFim = new Date(campanhaInfo.dataFim + 'T23:59:59');
        const hoje = new Date();
        return hoje > dataFim;
      } catch {
        return false;
      }
    }
    return false;
  }, [campanhaInfo]);

  const percentualProgresso = useMemo(() => {
    if (isEncerrada) return 100;
    if (campanhaInfo?.progressoTempo !== undefined) {
      return Math.min(100, Math.max(0, campanhaInfo.progressoTempo));
    }
    return 0;
  }, [isEncerrada, campanhaInfo?.progressoTempo]);

  // Pontuação Total Oficial
  const totalPontosVal = useMemo(() => {
    if (pontosTotal !== undefined && pontosTotal !== null) {
      return Number(pontosTotal);
    }
    return 0;
  }, [pontosTotal]);

  const isElegivelVal = elegivel ?? (totalPontosVal >= 70.0);

  // Calibragem do Medidor Circular SVG de Pontuação AMPLIADO (UI/UX Pro Max)
  const radius = 45;
  const circumference = 2 * Math.PI * radius; // ~282.74
  const gap = 10;
  const usableLength = circumference - gap * 2;
  const maxPts = 100;
  const activeLength = Math.max(
    0,
    Math.min(usableLength, (Math.min(totalPontosVal, maxPts) / maxPts) * usableLength)
  );
  const trackLength = Math.max(0, usableLength - activeLength);

  // 6 KPIs Oficiais do Programa (Conforme apontamento explícito do dash5.excalidraw)
  const kpiPoints = useMemo(() => {
    return [
      {
        key: 'sla',
        label: 'SLA',
        labelShort: 'SLA',
        tipo: 'Equipe',
        pts: Number(pontosSla || 0),
        max: 33.5,
        color: 'from-emerald-500 to-teal-400',
        meta: '≥ 90.0% (Gatilho)'
      },
      {
        key: 'reinc_eq',
        label: 'Reincidência',
        labelShort: 'Reinc.',
        tipo: 'Equipe',
        pts: Number(pontosReincidenciaEquipe || 0),
        max: 16.0,
        color: 'from-cyan-500 to-blue-500',
        meta: '≤ 7.0%'
      },
      {
        key: 'reinc_ind',
        label: 'Reincidência',
        labelShort: 'Reinc.',
        tipo: 'Individual',
        pts: Number(pontosReincidencia || 0),
        max: 16.0,
        color: 'from-sky-400 to-cyan-500',
        meta: '≤ 7.0%'
      },
      {
        key: 'perdas',
        label: 'Perdas',
        labelShort: 'Perdas',
        tipo: 'Equipe',
        pts: Number(pontosPerdidos || 0),
        max: 21.0,
        color: 'from-amber-500 to-yellow-400',
        meta: '≤ 1.0%'
      },
      {
        key: 'pecas',
        label: 'Peças',
        labelShort: 'Peças',
        tipo: 'Individual',
        pts: Number(pontosPecas || 0),
        max: 13.5,
        color: 'from-purple-500 to-indigo-500',
        meta: '≤ 25.0%'
      },
      {
        key: 'treinamentos',
        label: 'Treinamentos',
        labelShort: 'Trein.',
        tipo: 'Individual',
        pts: pontosTreinamento !== undefined && pontosTreinamento !== null ? Number(pontosTreinamento) : 0.0,
        max: 'Fase 2',
        color: 'from-indigo-500 to-violet-600',
        meta: 'Módulo Educacional'
      }
    ];
  }, [pontosSla, pontosReincidenciaEquipe, pontosReincidencia, pontosPerdidos, pontosPecas, pontosTreinamento]);

  // Pickup Roller de Atendimentos
  const currentCalendarMonth = useMemo(() => {
    if (selectedDate) {
      try {
        const d = parseISO(selectedDate);
        if (!isNaN(d.getTime())) return d;
      } catch {
        // fallback
      }
    }
    return new Date();
  }, [selectedDate]);

  const dayPills = useMemo(() => {
    const today = new Date();
    const todayStr = format(today, 'yyyy-MM-dd');
    const activeDateStr = selectedDate || todayStr;

    const start = startOfMonth(currentCalendarMonth);
    const end = endOfMonth(currentCalendarMonth);
    const days = eachDayOfInterval({ start, end });

    return days.map((d) => {
      const dStr = format(d, 'yyyy-MM-dd');
      const diaSemana = DIAS_SEMANA_ABREV[getDay(d)] || 'DIA';
      const diaNum = format(d, 'd');
      const count = chamadosData.atendimentosPorDia[dStr] || 0;
      const isToday = dStr === todayStr;
      const isSelected = dStr === activeDateStr;
      return { dStr, diaSemana, diaNum, count, isSelected, isToday };
    });
  }, [selectedDate, currentCalendarMonth, chamadosData.atendimentosPorDia]);

  const rollerRef = useRef<HTMLDivElement>(null);
  const pillRefs = useRef<Map<string, HTMLButtonElement>>(new Map());

  // Estados e refs para arraste horizontal (Drag-to-Scroll com Mouse e Touch)
  const isMouseDown = useRef(false);
  const startX = useRef(0);
  const scrollLeftStart = useRef(0);
  const hasDragged = useRef(false);
  const [isDragging, setIsDragging] = useState(false);

  const handleMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!rollerRef.current) return;
    isMouseDown.current = true;
    hasDragged.current = false;
    startX.current = e.pageX - rollerRef.current.offsetLeft;
    scrollLeftStart.current = rollerRef.current.scrollLeft;
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!isMouseDown.current || !rollerRef.current) return;
    e.preventDefault();
    const x = e.pageX - rollerRef.current.offsetLeft;
    const walk = (x - startX.current) * 1.35; // sensibilidade calibrada
    if (Math.abs(x - startX.current) > 5) {
      hasDragged.current = true;
      if (!isDragging) setIsDragging(true);
    }
    rollerRef.current.scrollLeft = scrollLeftStart.current - walk;
  };

  const handleMouseUpOrLeave = () => {
    isMouseDown.current = false;
    if (isDragging) {
      setIsDragging(false);
    }
    // Breve janela de debounce para bloquear evento de clique no soltar
    setTimeout(() => {
      hasDragged.current = false;
    }, 60);
  };

  // Suporte ergonômico à roda do mouse (scroll vertical tradicional converte para horizontal)
  const handleWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (!rollerRef.current) return;
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
      rollerRef.current.scrollLeft += e.deltaY * 0.85;
    }
  };

  const scrollToSelectedDate = (smooth = true) => {
    const activeStr = selectedDate || format(new Date(), 'yyyy-MM-dd');
    const el = pillRefs.current.get(activeStr);
    const container = rollerRef.current;
    if (el && container) {
      const containerWidth = container.clientWidth;
      const elLeft = el.offsetLeft;
      const elWidth = el.clientWidth;
      const targetScrollLeft = elLeft - containerWidth / 2 + elWidth / 2;
      container.scrollTo({
        left: Math.max(0, targetScrollLeft),
        behavior: smooth ? 'smooth' : 'auto'
      });
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      scrollToSelectedDate(false);
    }, 60);
    return () => clearTimeout(timer);
  }, [currentCalendarMonth]);

  useEffect(() => {
    scrollToSelectedDate(true);
  }, [selectedDate]);

  const handleStepDay = (delta: number) => {
    if (!onSelectDate) return;
    try {
      const current = selectedDate ? parseISO(selectedDate) : new Date();
      const nextDate = delta > 0 ? addDays(current, 1) : subDays(current, 1);
      onSelectDate(format(nextDate, 'yyyy-MM-dd'));
    } catch {
      // ignore
    }
  };

  const chamadosNoDia = useMemo(() => {
    const dStr = selectedDate || format(new Date(), 'yyyy-MM-dd');
    return chamadosData.atendimentosPorDia[dStr] || 0;
  }, [selectedDate, chamadosData.atendimentosPorDia]);

  const dataExtenso = useMemo(() => {
    try {
      if (!selectedDate) return 'Hoje';
      const d = parseISO(selectedDate);
      return format(d, "EEEE, d 'de' MMMM", { locale: ptBR });
    } catch {
      return selectedDate;
    }
  }, [selectedDate]);

  return (
    <BentoCard
      hoverable
      className={`min-h-auto sm:min-h-[22.5rem] 2xl:min-h-[25rem] flex flex-col justify-between ${className}`}
      title="Painel Executivo da Campanha e Pontuação Oficial do Técnico"
    >
      {/* 1. CABEÇALHO LIMPO E CENTRALIZADO (cardhero.excalidraw: remoção de itens redundantes no topo esquerdo) */}
      <div className="flex items-center justify-between gap-[0.5rem] pb-[0.375rem] border-b border-light-border/70 dark:border-border/50">
        {/* Espaçador invisível à esquerda para garantir alinhamento central perfeitamente equilibrado */}
        <div className="w-[3.5rem] sm:w-[4.25rem] shrink-0 hidden sm:block" />

        {/* CENTRO: TÍTULO DA CAMPANHA CENTRALIZADO COM DESTAQUE MÁXIMO */}
        <div className="flex-1 flex flex-col items-center justify-center text-center px-[0.25rem] sm:px-[0.5rem]">
          <h3 className="text-[0.875rem] sm:text-[1.125rem] font-black text-light-text-main dark:text-text-main tracking-tight leading-none">
            {campanhaInfo?.nomeCampanha || 'Campanha Outubro 2026'}{' '}
            <span className="text-primary font-bold">
              • {campanhaInfo?.tema || 'Conexão Total'}
            </span>
          </h3>
        </div>

        {/* Direita: Ações de Ajuda e Detalhes */}
        <div className="flex items-center gap-[0.375rem] shrink-0 justify-end w-[3.5rem] sm:w-[4.25rem]">
          <button
            type="button"
            onClick={onOpenSlaExplicacaoModal || onOpenDetailsModal}
            className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-primary/20 text-light-text-muted dark:text-text-muted hover:text-primary flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border"
            title="Ver regulamento e explicação dos cálculos de pontuação"
          >
            <Info size={15} />
          </button>

          <button
            type="button"
            onClick={onOpenDetailsModal || onOpenSlaModal}
            className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated hover:bg-primary/20 text-light-text-muted dark:text-text-muted hover:text-primary flex items-center justify-center transition-colors cursor-pointer border border-light-border dark:border-border"
            title="Ver detalhamento da pontuação oficial e elegibilidade"
          >
            <ArrowUpRight size={15} />
          </button>
        </div>
      </div>

      {/* 2. CORPO DO CARD HERO (3 SEÇÕES EQUILIBRADAS: MEDIDOR À ESQUERDA, GRÁFICO EXPANDIDO E CALENDÁRIO) */}
      <div className="flex flex-col md:flex-row items-stretch gap-[0.75rem] xl:gap-[1rem] 2xl:gap-[1.25rem] my-auto py-[0.5rem] flex-1">
        {/* SEÇÃO A: MEDIDOR DE PONTUAÇÃO HEROICO (sem moldura confinante, posicionado à esquerda de forma compacta e harmônica) */}
        <div className="flex items-center justify-center shrink-0 pl-0 sm:pl-1">
          <div className="relative w-[10.5rem] h-[10.5rem] sm:w-[13.5rem] sm:h-[13.5rem] xl:w-[15.75rem] xl:h-[15.75rem] flex items-center justify-center my-auto shrink-0 rounded-full overflow-hidden">
            {/* Brilho interno suave confinado estritamente dentro do círculo (sem vazar para fora do container) */}
            <div
              className="absolute inset-[15%] rounded-full pointer-events-none transition-all duration-1000"
              style={{
                background: isElegivelVal
                  ? 'radial-gradient(circle, rgba(16,185,129,0.18) 0%, rgba(16,185,129,0.05) 50%, transparent 72%)'
                  : 'radial-gradient(circle, rgba(244,63,94,0.18) 0%, rgba(244,63,94,0.05) 50%, transparent 72%)'
              }}
            />

            <svg className="w-full h-full transform -rotate-90 relative z-10" viewBox="0 0 100 100">
              {/* Trilha Inativa */}
              <circle
                cx="50"
                cy="50"
                r={radius}
                className="text-light-chart-track dark:text-chart-track transition-all duration-1000 ease-out"
                strokeWidth="7.5"
                stroke="currentColor"
                fill="transparent"
                strokeLinecap="round"
                strokeDasharray={`${trackLength} ${circumference}`}
                strokeDashoffset={-(activeLength + gap)}
              />
              {/* Arco Ativo de Pontuação com Vetor Nítido (sem drop-shadow externo que vaza para fora) */}
              <circle
                cx="50"
                cy="50"
                r={radius}
                className={`transition-all duration-1000 ease-out ${isElegivelVal ? 'text-emerald-500' : 'text-rose-500'
                  }`}
                strokeWidth="7.5"
                strokeDasharray={`${activeLength} ${circumference}`}
                strokeDashoffset={0}
                strokeLinecap="round"
                stroke="currentColor"
                fill="transparent"
              />
            </svg>

            {/* Número Central com Hierarquia de Cockpit Executivo e Respiro Amplo */}
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center text-center select-none pointer-events-none">
              <div className="flex items-baseline justify-center">
                <span
                  className={`text-[2.5rem] sm:text-[3.25rem] xl:text-[3.875rem] font-black tracking-tight leading-none ${isElegivelVal
                    ? 'text-emerald-500 dark:text-emerald-400'
                    : 'text-rose-500 dark:text-rose-400'
                    }`}
                >
                  {totalPontosVal.toFixed(0)}
                </span>
                <span className="text-[0.875rem] sm:text-[1.125rem] xl:text-[1.25rem] font-extrabold text-light-text-muted/80 dark:text-text-muted/80 ml-1 sm:ml-1.5 uppercase tracking-wide">
                  Pts
                </span>
              </div>
              <span className="text-[0.5625rem] sm:text-[0.6875rem] text-light-text-muted dark:text-text-muted font-bold uppercase tracking-widest mt-[0.1875rem]">
                Pontuação Total
              </span>
            </div>
          </div>
        </div>

        {/* SEÇÃO B: TEMPO RESTANTE & GRÁFICO DE 6 KPIS (aproximado à esquerda e ocupando todo o espaço central) */}
        <div className="flex-1 min-w-0 flex flex-col justify-between space-y-[0.5rem]">
          {/* Subcard TEMPO RESTANTE ISOLADO */}
          <div className="bg-light-surface-elevated/70 dark:bg-surface-elevated/50 border border-light-border dark:border-border/60 rounded-[0.625rem] p-[0.375rem] sm:p-[0.5rem]">
            <div className="flex items-center justify-between text-primary mb-[0.125rem]">
              <div className="flex items-center gap-[0.25rem]">
                <Clock size={12} />
                <span className="text-[0.5625rem] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider">
                  Tempo Restante da Campanha
                </span>
              </div>
              <span className="text-[0.5625rem] font-bold text-light-text-muted dark:text-text-muted">
                {campanhaPeriodoFormatado}
              </span>
            </div>
            <div className="flex items-center justify-between gap-[0.5rem] mt-[0.125rem]">
              <p className="text-[0.75rem] sm:text-[0.8125rem] font-black text-light-text-main dark:text-text-main leading-tight shrink-0">
                {isEncerrada ? (
                  <span className="text-amber-500 dark:text-amber-400 font-bold">Encerrada</span>
                ) : campanhaInfo?.diasRestantes && campanhaInfo.diasRestantes > 0 ? (
                  `${campanhaInfo.diasRestantes} dias restantes`
                ) : (
                  <span className="text-amber-500 dark:text-amber-400 font-bold">Encerrada</span>
                )}
              </p>
              <div className="flex-1 bg-light-chart-track dark:bg-chart-track rounded-full h-[0.25rem] overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${isEncerrada ? 'bg-amber-500 dark:bg-amber-400' : 'bg-primary'
                    }`}
                  style={{ width: `${percentualProgresso}%` }}
                />
              </div>
            </div>
          </div>

          {/* Gráfico de Barras com 6 KPIS MAIS ALTO E OCUPANDO MELHOR O ESPAÇO (cardhero.excalidraw) */}
          <div className="flex-1 flex flex-col justify-between bg-light-surface-elevated/50 dark:bg-surface-elevated/40 border border-light-border dark:border-border/60 rounded-[0.75rem] p-[0.625rem] sm:p-[0.75rem]">
            <div className="flex items-center justify-between text-[0.625rem] font-bold text-light-text-muted dark:text-text-muted mb-[0.25rem]">
              <span className="flex items-center gap-[0.25rem]">
                <TrendingUp size={12} className="text-primary" />
                <span>Pontos por Indicador (6 KPIs)</span>
              </span>
              <span className="text-primary font-black text-[0.6875rem]">
                {totalPontosVal.toFixed(1)} / 100 pts
              </span>
            </div>

            <div className="grid grid-cols-6 gap-[0.25rem] sm:gap-[0.5rem] items-end min-h-[7.5rem] sm:min-h-[8.5rem] xl:min-h-[9.5rem] pt-[0.25rem]">
              {kpiPoints.map((kpi) => {
                const maxEscala = 33.5; // Teto da maior pontuação individual da matriz oficial (SLA = 33.5 pts)
                const ptsNum = typeof kpi.pts === 'number' ? kpi.pts : 0;
                const fillPct = ptsNum <= 0 ? 0 : Math.min(100, Math.round((ptsNum / maxEscala) * 100));

                return (
                  <div key={kpi.key} className="flex flex-col items-center justify-end h-full group min-w-0">
                    <span className="text-[0.625rem] sm:text-[0.6875rem] font-black text-light-text-main dark:text-text-main group-hover:text-primary transition-colors truncate">
                      {ptsNum.toFixed(1)}
                    </span>
                    <div className="w-[80%] bg-light-surface-elevated/80 dark:bg-surface-elevated/50 rounded-t-[0.375rem] p-[0.0625rem] flex items-end justify-center h-[5rem] sm:h-[5.75rem] xl:h-[6.5rem] my-[0.25rem]">
                      {fillPct > 0 ? (
                        <div
                          className={`w-full rounded-t-[0.25rem] bg-gradient-to-t ${kpi.color} transition-all duration-700 ease-out`}
                          style={{ height: `${fillPct}%` }}
                        />
                      ) : (
                        <div className="w-full h-[2px] bg-light-text-muted/20 dark:bg-text-muted/20 rounded-full" />
                      )}
                    </div>
                    <span
                      className="text-[0.5625rem] sm:text-[0.625rem] font-bold text-light-text-main dark:text-text-main truncate text-center max-w-full leading-tight"
                      title={`${kpi.label} (${kpi.tipo}) • Meta: ${kpi.meta}`}
                    >
                      <span className="sm:hidden">{kpi.labelShort || kpi.label}</span>
                      <span className="hidden sm:inline">{kpi.label}</span>
                    </span>
                    <span
                      className={`text-[0.5rem] sm:text-[0.5625rem] font-semibold truncate leading-tight ${kpi.tipo === 'Equipe'
                        ? 'text-cyan-600 dark:text-cyan-400'
                        : 'text-light-text-muted dark:text-text-muted'
                        }`}
                    >
                      ({kpi.tipo === 'Equipe' ? 'Equipe' : 'Individual'})
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* SEÇÃO C: PICKUP ROLLER DE ATENDIMENTOS POR DIA */}
        <div className="w-full md:w-[15.5rem] lg:w-[16.5rem] xl:w-[17.5rem] 2xl:w-[18.5rem] shrink-0 flex flex-col justify-between bg-light-surface-elevated/50 dark:bg-surface-elevated/30 border border-light-border dark:border-border/60 rounded-[0.75rem] p-[0.5rem] space-y-[0.375rem]">
          <div className="flex items-center justify-between">
            <span className="text-[0.625rem] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-[0.25rem]">
              <Calendar size={11} className="text-primary" />
              <span>Atendimentos por dia</span>
            </span>
            <div className="flex items-center gap-[0.125rem]">
              <button
                type="button"
                onClick={() => handleStepDay(-1)}
                className="w-[1.125rem] h-[1.125rem] rounded-full flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary transition-colors cursor-pointer"
                title="Dia anterior"
              >
                <ChevronLeft size={12} />
              </button>
              <button
                type="button"
                onClick={() => handleStepDay(1)}
                className="w-[1.125rem] h-[1.125rem] rounded-full flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary transition-colors cursor-pointer"
                title="Próximo dia"
              >
                <ChevronRight size={12} />
              </button>
            </div>
          </div>

          {/* Roller Horizontal com Pílulas dos Dias (Arrasto com Mouse e Touch / Drag-to-Scroll) */}
          <div className="relative w-full overflow-hidden">
            <div className="absolute left-0 top-0 bottom-0 w-3 bg-gradient-to-r from-light-surface-elevated/90 dark:from-surface-elevated/90 to-transparent z-10 pointer-events-none sm:hidden" />
            <div className="absolute right-0 top-0 bottom-0 w-3 bg-gradient-to-l from-light-surface-elevated/90 dark:from-surface-elevated/90 to-transparent z-10 pointer-events-none sm:hidden" />
            <div
              ref={rollerRef}
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUpOrLeave}
              onMouseLeave={handleMouseUpOrLeave}
              onWheel={handleWheel}
              className={`flex items-center gap-[0.25rem] overflow-x-auto scrollbar-hide py-[0.25rem] px-[0.25rem] select-none ${isDragging ? 'cursor-grabbing scroll-auto' : 'cursor-grab scroll-smooth snap-x'
                }`}
            >
              {dayPills.map((pill) => (
                <button
                  key={pill.dStr}
                  ref={(el) => {
                    if (el) pillRefs.current.set(pill.dStr, el);
                    else pillRefs.current.delete(pill.dStr);
                  }}
                  type="button"
                  onClick={() => {
                    if (hasDragged.current) return;
                    if (onSelectDate) onSelectDate(pill.dStr);
                  }}
                  className={`shrink-0 w-[2.75rem] snap-center flex flex-col items-center justify-center py-[0.25rem] px-[0.125rem] rounded-[0.5rem] border transition-all ${isDragging ? 'pointer-events-none' : 'cursor-pointer'
                    } ${pill.isSelected
                      ? 'bg-primary text-slate-950 font-black shadow-xs border-primary'
                      : pill.isToday
                        ? 'bg-primary/10 border-primary/40 text-primary hover:bg-primary/20'
                        : 'bg-light-surface-elevated dark:bg-surface border-light-border dark:border-border/60 text-light-text-muted dark:text-text-muted hover:border-primary/50'
                    }`}
                  title={pill.isToday ? 'Hoje' : undefined}
                >
                  <span className="text-[0.5rem] uppercase font-bold leading-tight">
                    {pill.diaSemana}
                  </span>
                  <span className="text-[0.75rem] font-black leading-tight mt-[0.0625rem]">
                    {pill.diaNum}
                  </span>
                  {pill.count > 0 ? (
                    <span
                      className={`w-[0.25rem] h-[0.25rem] rounded-full mt-[0.125rem] ${pill.isSelected ? 'bg-slate-950' : 'bg-primary'
                        }`}
                    />
                  ) : (
                    <span className="w-[0.25rem] h-[0.25rem] mt-[0.125rem]" />
                  )}
                </button>
              ))}
            </div>
          </div>

          {/* Resumo do Dia Selecionado + Link Ver Lista */}
          <div
            onClick={() => onOpenHistoricoModal && onOpenHistoricoModal(selectedDate)}
            className="pt-[0.25rem] border-t border-light-border/60 dark:border-border/40 flex items-center justify-between cursor-pointer hover:opacity-90 transition-opacity"
            title="Abrir detalhes dos chamados desta data"
          >
            <div className="min-w-0">
              <div className="flex items-baseline gap-[0.25rem]">
                <span className="text-[1.125rem] font-black text-light-text-main dark:text-text-main leading-none">
                  {chamadosNoDia}
                </span>
                <span className="text-[0.5625rem] font-bold text-light-text-muted dark:text-text-muted truncate">
                  {chamadosNoDia === 1 ? 'chamado' : 'chamados'}
                </span>
              </div>
              <p className="text-[0.5rem] text-light-text-muted dark:text-text-muted truncate mt-[0.0625rem]">
                {dataExtenso}
              </p>
            </div>

            <div className="flex items-center gap-[0.125rem] text-[0.5625rem] font-bold text-primary shrink-0">
              <span>Ver lista</span>
              <ArrowUpRight size={12} />
            </div>
          </div>
        </div>
      </div>

      {/* 3. RODAPÉ DO CARD HERO (cardhero.excalidraw: Elegibilidade substitui Programa Brilha+) */}
      <div className="pt-[0.375rem] border-t border-light-border dark:border-border/60 flex items-center justify-between text-[0.6875rem] sm:text-[0.75rem] gap-[0.5rem] flex-wrap">
        {/* Esquerda: Pílula de Elegibilidade perfeitamente centralizada em relação ao círculo de pontuação */}
        <div className="w-auto sm:w-[14.75rem] xl:w-[15.75rem] pl-0 sm:pl-1 flex items-center justify-center shrink-0">
          <div
            onClick={onOpenDetailsModal || onOpenSlaModal}
            className="cursor-pointer hover:opacity-85 transition-opacity"
            title="Critérios oficiais de elegibilidade e premiação (Nota de corte: ≥ 70,0 pts)"
          >
            {isElegivelVal ? (
              <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-bold text-[0.6875rem] shadow-xs">
                <CheckCircle2 size={14} />
                <span>Elegível</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-[0.3125rem] px-[0.5625rem] py-[0.1875rem] rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 font-bold text-[0.6875rem] shadow-xs">
                <XCircle size={14} />
                <span>Inelegível</span>
              </span>
            )}
          </div>
        </div>

        {/* Direita: Total de Atendimentos na Campanha */}
        <div className="flex items-center gap-[0.25rem] text-light-text-muted dark:text-text-muted text-[0.625rem] font-semibold">
          <Activity size={12} className="text-primary" />
          <span>
            Total na Campanha:{' '}
            <b className="text-light-text-main dark:text-text-main font-bold">
              {chamadosData.totalChamados || 0} chamados atendidos
            </b>
          </span>
        </div>
      </div>
    </BentoCard>
  );
};
