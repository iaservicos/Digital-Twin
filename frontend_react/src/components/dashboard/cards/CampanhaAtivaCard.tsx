import React, { useState, useMemo, useRef, useEffect, useCallback } from 'react';
import { BentoCard } from '../../ui/BentoCard';
import {
  Award,
  Users,
  Calendar,
  CalendarDays,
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
  subDays,
  addMonths,
  subMonths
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

    const hoje = new Date();
    const mesNum = hoje.getMonth();
    const anoNum = hoje.getFullYear();
    const nomeMes = MESES_NOMES[mesNum] || 'Novembro';
    const refStr = `${anoNum}-${String(mesNum + 1).padStart(2, '0')}-01`;
    return [{ mes: nomeMes, mesReferencia: refStr }];
  }, [historicoMeses, campanhaInfo]);

  useEffect(() => {
    if (!campanhaInfo?.dataInicio || mesesCampanha.length === 0) return;

    if (mesesCampanha.length === 1) {
      const unicoMes = mesesCampanha[0].mes;
      const mesPertence = (selectedMonth || '').trim().toLowerCase() === unicoMes.trim().toLowerCase();
      if (!mesPertence) {
        onSelectMonth(unicoMes);
      }
    } else {
      const mesPertence = mesesCampanha.some(
        (m) => m.mes.trim().toLowerCase() === (selectedMonth || '').trim().toLowerCase()
      );
      if (!mesPertence && selectedMonth !== 'Campanha Inteira' && selectedMonth !== 'Média Final') {
        onSelectMonth(mesesCampanha[0].mes);
      }
    }
  }, [mesesCampanha, selectedMonth, onSelectMonth, campanhaInfo?.dataInicio]);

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
        max: 35.0,
        color: 'from-emerald-500 to-teal-400',
        meta: '≥ 90.0% (Gatilho)'
      },
      {
        key: 'reinc_eq',
        label: 'Reincidência',
        labelShort: 'Reinc.',
        tipo: 'Equipe',
        pts: Number(pontosReincidenciaEquipe || 0),
        max: 15.0,
        color: 'from-cyan-500 to-blue-500',
        meta: '≤ 7.0%'
      },
      {
        key: 'reinc_ind',
        label: 'Reincidência',
        labelShort: 'Reinc.',
        tipo: 'Individual',
        pts: Number(pontosReincidencia || 0),
        max: 15.0,
        color: 'from-sky-400 to-cyan-500',
        meta: '≤ 7.0%'
      },
      {
        key: 'perdas',
        label: 'Perdas',
        labelShort: 'Perdas',
        tipo: 'Equipe',
        pts: Number(pontosPerdidos || 0),
        max: 20.0,
        color: 'from-amber-500 to-yellow-400',
        meta: '≤ 1.0%'
      },
      {
        key: 'pecas',
        label: 'Peças',
        labelShort: 'Peças',
        tipo: 'Individual',
        pts: Number(pontosPecas || 0),
        max: 15.0,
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

  // Data de hoje e resolução segura da data selecionada efetiva
  const todayStr = useMemo(() => format(new Date(), 'yyyy-MM-dd'), []);

  const effectiveSelectedDate = useMemo(() => {
    const ini = campanhaInfo?.dataInicio;
    const fim = campanhaInfo?.dataFim;

    if (selectedDate) {
      if (ini && fim) {
        if (selectedDate >= ini && selectedDate <= fim) {
          return selectedDate;
        }
      } else {
        return selectedDate;
      }
    }

    // Se selectedDate for inválida ou fora da campanha (ex: resíduo de mês anterior):
    if (ini && fim) {
      if (todayStr >= ini && todayStr <= fim) {
        return todayStr;
      }
      if (todayStr < ini) {
        return ini;
      }
      return chamadosData.ultimoAtendimento &&
        chamadosData.ultimoAtendimento >= ini &&
        chamadosData.ultimoAtendimento <= fim
        ? chamadosData.ultimoAtendimento
        : fim;
    }
    return todayStr;
  }, [selectedDate, campanhaInfo?.dataInicio, campanhaInfo?.dataFim, todayStr, chamadosData.ultimoAtendimento]);

  // Se a data efetiva divergir de selectedDate, notifica o componente pai para sincronizar
  useEffect(() => {
    if (onSelectDate && effectiveSelectedDate && effectiveSelectedDate !== selectedDate) {
      onSelectDate(effectiveSelectedDate);
    }
  }, [effectiveSelectedDate, selectedDate, onSelectDate]);

  // Modo de visualização inline: false = Roller Deslizante de Dias, true = Calendário Mensal
  const [showInlineCalendar, setShowInlineCalendar] = useState(false);

  // Mês em exibição no calendário inline
  const [calendarViewMonth, setCalendarViewMonth] = useState<Date>(() => {
    if (effectiveSelectedDate) {
      try {
        const d = parseISO(effectiveSelectedDate);
        if (!isNaN(d.getTime())) return d;
      } catch {
        // fallback
      }
    }
    return new Date();
  });

  // Atualiza calendarViewMonth quando effectiveSelectedDate mudar externamente
  useEffect(() => {
    if (effectiveSelectedDate) {
      try {
        const d = parseISO(effectiveSelectedDate);
        if (!isNaN(d.getTime())) {
          setCalendarViewMonth(d);
        }
      } catch {
        // fallback
      }
    }
  }, [effectiveSelectedDate]);

  // Todos os dias da campanha ativa para o Pickup Roller horizontal
  const campaignDays = useMemo(() => {
    let start = startOfMonth(calendarViewMonth);
    let end = endOfMonth(calendarViewMonth);

    if (campanhaInfo?.dataInicio && campanhaInfo?.dataFim) {
      try {
        const cIni = parseISO(campanhaInfo.dataInicio);
        const cFim = parseISO(campanhaInfo.dataFim);
        if (!isNaN(cIni.getTime()) && !isNaN(cFim.getTime())) {
          start = cIni;
          end = cFim;
        }
      } catch {
        // fallback
      }
    }

    const allDays = eachDayOfInterval({ start, end });
    return allDays.map((d) => {
      const dStr = format(d, 'yyyy-MM-dd');
      return {
        dStr,
        diaSemana: DIAS_SEMANA_ABREV[getDay(d)] || 'DIA',
        diaNum: format(d, 'd'),
        count: chamadosData.atendimentosPorDia[dStr] || 0,
        isToday: dStr === todayStr,
        isSelected: dStr === effectiveSelectedDate
      };
    });
  }, [campanhaInfo, calendarViewMonth, todayStr, effectiveSelectedDate, chamadosData.atendimentosPorDia]);

  // Navegação de dias (avanço / recuo)
  const handleStepDay = (delta: number) => {
    if (!onSelectDate || campaignDays.length === 0) return;
    const curIdx = campaignDays.findIndex((d) => d.dStr === effectiveSelectedDate);
    const targetIdx = Math.max(0, Math.min(campaignDays.length - 1, (curIdx === -1 ? 0 : curIdx) + delta));
    if (campaignDays[targetIdx]) {
      onSelectDate(campaignDays[targetIdx].dStr);
    }
  };

  // Refs e lógica de rolagem suave por clique, arraste (drag) e roda do mouse
  const rollerRef = useRef<HTMLDivElement>(null);
  const pillRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
  const isMouseDown = useRef(false);
  const startX = useRef(0);
  const scrollLeftStart = useRef(0);
  const hasDragged = useRef(false);
  const isInitialMount = useRef(true);

  const scrollToDate = useCallback((targetStr: string, smooth = true) => {
    const el = pillRefs.current.get(targetStr);
    const container = rollerRef.current;
    if (!el || !container) return;

    const containerRect = container.getBoundingClientRect();
    const elRect = el.getBoundingClientRect();
    if (containerRect.width === 0 || elRect.width === 0) return;

    const currentScrollLeft = container.scrollLeft;
    const elRelativeLeft = elRect.left - containerRect.left;
    const targetScrollLeft = currentScrollLeft + elRelativeLeft - (containerRect.width / 2) + (elRect.width / 2);

    container.scrollTo({
      left: Math.max(0, targetScrollLeft),
      behavior: smooth ? 'smooth' : 'auto'
    });
  }, []);

  useEffect(() => {
    if (showInlineCalendar) return;

    let rafId: number;
    let timerId: NodeJS.Timeout;

    const performScroll = (forceInstant = false) => {
      const smooth = forceInstant ? false : !isInitialMount.current;
      scrollToDate(effectiveSelectedDate, smooth);
    };

    // Primeiro passe: frame imediato do navegador
    rafId = requestAnimationFrame(() => {
      performScroll(isInitialMount.current);
    });

    // Segundo passe: após 100ms para acomodar fontes e renderização final da grade Bento
    timerId = setTimeout(() => {
      performScroll(isInitialMount.current);
      if (isInitialMount.current) {
        isInitialMount.current = false;
      }
    }, 100);

    return () => {
      cancelAnimationFrame(rafId);
      clearTimeout(timerId);
    };
  }, [effectiveSelectedDate, showInlineCalendar, campaignDays.length, scrollToDate]);

  const handleMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    isMouseDown.current = true;
    hasDragged.current = false;
    startX.current = e.pageX - (rollerRef.current?.offsetLeft || 0);
    scrollLeftStart.current = rollerRef.current?.scrollLeft || 0;
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!isMouseDown.current || !rollerRef.current) return;
    const x = e.pageX - (rollerRef.current.offsetLeft || 0);
    const walk = (x - startX.current) * 1.5;
    if (Math.abs(walk) > 4) {
      hasDragged.current = true;
    }
    rollerRef.current.scrollLeft = scrollLeftStart.current - walk;
  };

  const handleMouseUp = () => {
    isMouseDown.current = false;
  };

  const handleWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (!rollerRef.current) return;
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
      rollerRef.current.scrollLeft += e.deltaY;
    }
  };

  // Grid mensal de 7 colunas embutido inline no card (sem abrir modal a parte)
  const inlineMonthData = useMemo(() => {
    const start = startOfMonth(calendarViewMonth);
    const end = endOfMonth(calendarViewMonth);
    const dias = eachDayOfInterval({ start, end });
    const offset = getDay(start); // 0 = Domingo
    const mesAno = format(calendarViewMonth, "MMMM 'de' yyyy", { locale: ptBR });

    const cIni = campanhaInfo?.dataInicio;
    const cFim = campanhaInfo?.dataFim;

    const diasFormatados = dias.map((dia) => {
      const dStr = format(dia, 'yyyy-MM-dd');
      const count = chamadosData.atendimentosPorDia[dStr] || 0;
      const isSel = dStr === effectiveSelectedDate;
      const isTod = dStr === todayStr;
      const foraCampanha = Boolean((cIni && dStr < cIni) || (cFim && dStr > cFim));

      return {
        dStr,
        diaNum: format(dia, 'd'),
        count,
        isSel,
        isTod,
        foraCampanha
      };
    });

    return {
      dias: diasFormatados,
      offset,
      monthLabel: mesAno.charAt(0).toUpperCase() + mesAno.slice(1)
    };
  }, [calendarViewMonth, chamadosData.atendimentosPorDia, effectiveSelectedDate, todayStr, campanhaInfo?.dataInicio, campanhaInfo?.dataFim]);

  const chamadosNoDia = useMemo(() => {
    return chamadosData.atendimentosPorDia[effectiveSelectedDate] || 0;
  }, [effectiveSelectedDate, chamadosData.atendimentosPorDia]);

  const dataExtenso = useMemo(() => {
    try {
      if (!effectiveSelectedDate) return 'Hoje';
      const d = parseISO(effectiveSelectedDate);
      return format(d, "EEEE, d 'de' MMMM", { locale: ptBR });
    } catch {
      return effectiveSelectedDate;
    }
  }, [effectiveSelectedDate]);

  return (
    <BentoCard
      hoverable
      className={`min-h-auto sm:min-h-[18.5rem] xl:min-h-[19.25rem] 2xl:min-h-[24rem] flex flex-col justify-between ${className}`}
      title="Painel Executivo da Campanha e Pontuação Oficial do Técnico"
    >
      {/* 1. CABEÇALHO LIMPO E CENTRALIZADO (cardhero.excalidraw: remoção de itens redundantes no topo esquerdo) */}
      <div className="flex items-center justify-between gap-[0.5rem] pb-[0.375rem] border-b border-light-border/70 dark:border-border/50">
        {/* Espaçador invisível à esquerda para garantir alinhamento central perfeitamente equilibrado */}
        <div className="w-[3.5rem] sm:w-[4.25rem] shrink-0 hidden sm:block" />

        {/* CENTRO: TÍTULO DA CAMPANHA CENTRALIZADO COM DESTAQUE MÁXIMO */}
        <div className="flex-1 flex flex-col items-center justify-center text-center px-[0.25rem] sm:px-[0.5rem]">
          <h3 className="text-[0.875rem] sm:text-[1.125rem] font-black text-light-text-main dark:text-text-main tracking-tight leading-none">
            {campanhaInfo?.nomeCampanha || 'Campanha Ativa'}{' '}
            <span className="text-primary font-bold">
              • {campanhaInfo?.tema || 'Brilha+'}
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
      <div className="flex flex-col md:flex-row items-stretch gap-[0.75rem] xl:gap-[0.75rem] 2xl:gap-[1.25rem] my-auto py-[0.375rem] 2xl:py-[0.5rem] flex-1">
        {/* SEÇÃO A: MEDIDOR DE PONTUAÇÃO HEROICO (sem moldura confinante, posicionado à esquerda de forma compacta e harmônica) */}
        <div className="flex items-center justify-center shrink-0 pl-0 sm:pl-1">
          <div className="relative w-[9.5rem] h-[9.5rem] sm:w-[11rem] sm:h-[11rem] xl:w-[11.75rem] xl:h-[11.75rem] 2xl:w-[15rem] 2xl:h-[15rem] flex items-center justify-center my-auto shrink-0 rounded-full overflow-hidden">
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
                  className={`text-[2.25rem] sm:text-[2.75rem] xl:text-[3rem] 2xl:text-[3.875rem] font-black tracking-tight leading-none ${isElegivelVal
                    ? 'text-emerald-500 dark:text-emerald-400'
                    : 'text-rose-500 dark:text-rose-400'
                    }`}
                >
                  {totalPontosVal.toFixed(0)}
                </span>
                <span className="text-[0.8125rem] sm:text-[0.9375rem] xl:text-[1rem] 2xl:text-[1.25rem] font-extrabold text-light-text-muted/80 dark:text-text-muted/80 ml-1 sm:ml-1.5 uppercase tracking-wide">
                  Pts
                </span>
              </div>
              <span className="text-[0.5rem] sm:text-[0.5625rem] xl:text-[0.625rem] 2xl:text-[0.6875rem] text-light-text-muted dark:text-text-muted font-bold uppercase tracking-widest mt-[0.1875rem]">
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
                {!campanhaInfo ? (
                  <span className="text-light-text-secondary dark:text-text-secondary font-semibold">Carregando...</span>
                ) : isEncerrada ? (
                  <span className="text-amber-500 dark:text-amber-400 font-bold">Encerrada</span>
                ) : (campanhaInfo.diasRestantes ?? 0) > 0 ? (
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

            <div className="grid grid-cols-6 gap-[0.25rem] sm:gap-[0.375rem] 2xl:gap-[0.5rem] items-end min-h-[6.25rem] sm:min-h-[6.75rem] xl:min-h-[7.25rem] 2xl:min-h-[9.5rem] pt-[0.25rem]">
              {kpiPoints.map((kpi) => {
                const maxEscala = 35.0; // Teto da maior pontuação individual da matriz oficial (SLA = 35.0 pts)
                const ptsNum = typeof kpi.pts === 'number' ? kpi.pts : 0;
                const fillPct = ptsNum <= 0 ? 0 : Math.min(100, Math.round((ptsNum / maxEscala) * 100));

                return (
                  <div key={kpi.key} className="flex flex-col items-center justify-end h-full group min-w-0">
                    <span className="text-[0.625rem] sm:text-[0.6875rem] font-black text-light-text-main dark:text-text-main group-hover:text-primary transition-colors truncate">
                      {ptsNum.toFixed(1)}
                    </span>
                    <div className="w-[80%] bg-light-surface-elevated/80 dark:bg-surface-elevated/50 rounded-t-[0.375rem] p-[0.0625rem] flex items-end justify-center h-[4rem] sm:h-[4.5rem] xl:h-[4.875rem] 2xl:h-[6.5rem] my-[0.25rem]">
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
                      <span className="2xl:hidden">{kpi.labelShort || kpi.label}</span>
                      <span className="hidden 2xl:inline">{kpi.label}</span>
                    </span>
                    <span
                      className={`text-[0.5rem] sm:text-[0.5625rem] font-semibold truncate leading-tight ${kpi.tipo === 'Equipe'
                        ? 'text-cyan-600 dark:text-cyan-400'
                        : 'text-light-text-muted dark:text-text-muted'
                        }`}
                    >
                      <span className="2xl:hidden">({kpi.tipo === 'Equipe' ? 'Eq.' : 'Ind.'})</span>
                      <span className="hidden 2xl:inline">({kpi.tipo === 'Equipe' ? 'Equipe' : 'Individual'})</span>
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* SEÇÃO C: ATENDIMENTOS POR DIA (CONFORME SOLICITAÇÃO: INLINE NO CARD, SEM ALTERAR DIMENSÕES, DIAS COM ROLAGEM) */}
        <div className="w-full md:w-[14.25rem] xl:w-[15rem] 2xl:w-[19rem] shrink-0 flex flex-col justify-between bg-light-surface-elevated/50 dark:bg-surface-elevated/30 border border-light-border dark:border-border/60 rounded-xl p-2 2xl:p-2.5 space-y-1 transition-all overflow-hidden">
          {/* CABEÇALHO DA SEÇÃO C */}
          <div className="flex items-center justify-between">
            {!showInlineCalendar ? (
              <>
                <span className="text-[0.625rem] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-[0.25rem]">
                  <Calendar size={12} className="text-primary" />
                  <span>Atendimentos por dia</span>
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setShowInlineCalendar(true)}
                    className="h-5 px-1.5 rounded-md text-[0.5625rem] font-black bg-primary/10 text-primary hover:bg-primary/20 border border-primary/30 transition-all flex items-center gap-1 cursor-pointer shadow-xs"
                    title="Alternar para calendário do mês neste espaço"
                  >
                    <CalendarDays size={11} />
                    <span>Mês</span>
                  </button>

                  <div className="flex items-center gap-0.5">
                    <button
                      type="button"
                      onClick={() => handleStepDay(-1)}
                      className="w-5 h-5 rounded-md flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary hover:bg-primary/10 transition-colors cursor-pointer"
                      title="Dia anterior"
                    >
                      <ChevronLeft size={13} />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleStepDay(1)}
                      className="w-5 h-5 rounded-md flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary hover:bg-primary/10 transition-colors cursor-pointer"
                      title="Próximo dia"
                    >
                      <ChevronRight size={13} />
                    </button>
                  </div>
                </div>
              </>
            ) : (
              <>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => setCalendarViewMonth((prev) => subMonths(prev, 1))}
                    className="w-5 h-5 rounded-md flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary hover:bg-primary/10 transition-colors cursor-pointer"
                    title="Mês anterior"
                  >
                    <ChevronLeft size={13} />
                  </button>
                  <span className="text-[0.625rem] font-black text-light-text-main dark:text-text-main truncate max-w-[100px] sm:max-w-[130px]">
                    {inlineMonthData.monthLabel}
                  </span>
                  <button
                    type="button"
                    onClick={() => setCalendarViewMonth((prev) => addMonths(prev, 1))}
                    className="w-5 h-5 rounded-md flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-primary hover:bg-primary/10 transition-colors cursor-pointer"
                    title="Próximo mês"
                  >
                    <ChevronRight size={13} />
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setShowInlineCalendar(false)}
                  className="h-5 px-1.5 rounded-md text-[0.5625rem] font-black bg-primary/15 text-primary hover:bg-primary/25 border border-primary/30 transition-all flex items-center gap-1 cursor-pointer shadow-xs"
                  title="Voltar para a barra deslizante de dias"
                >
                  <Clock size={11} />
                  <span>Dias</span>
                </button>
              </>
            )}
          </div>

          {/* CORPO DA SEÇÃO C: OU ROLLER DESLIZANTE COM RESUMO, OU APENAS O CALENDÁRIO MENSAL */}
          {!showInlineCalendar ? (
            <>
              {/* 1. PICKUP ROLLER COM ROLAGEM HORIZONTAL E QUADRADOS AMPLIADOS */}
              <div
                ref={rollerRef}
                onMouseDown={handleMouseDown}
                onMouseMove={handleMouseMove}
                onMouseUp={handleMouseUp}
                onMouseLeave={handleMouseUp}
                onWheel={handleWheel}
                className="flex items-center gap-1.5 overflow-x-auto scrollbar-hide py-1 snap-x cursor-grab active:cursor-grabbing select-none w-full relative"
              >
                {campaignDays.map((pill) => (
                  <button
                    key={pill.dStr}
                    ref={(el) => {
                      if (el) pillRefs.current.set(pill.dStr, el);
                      else pillRefs.current.delete(pill.dStr);
                    }}
                    type="button"
                    onClick={() => {
                      if (!hasDragged.current && onSelectDate) {
                        onSelectDate(pill.dStr);
                      }
                    }}
                    className={`min-w-[2.95rem] w-[3rem] h-[3.4rem] 2xl:min-w-[3.5rem] 2xl:w-[3.65rem] 2xl:h-[3.85rem] shrink-0 snap-center flex flex-col items-center justify-between py-1.5 px-0.5 rounded-xl border transition-all cursor-pointer select-none relative ${
                      pill.isSelected
                        ? 'bg-primary text-slate-950 font-black shadow-md border-primary ring-2 ring-primary/30 scale-[1.02]'
                        : pill.isToday
                          ? 'bg-primary/10 border-primary/60 text-primary hover:bg-primary/20'
                          : 'bg-light-surface-elevated/70 dark:bg-surface border-light-border dark:border-border/60 text-light-text-muted dark:text-text-muted hover:border-primary/50 hover:bg-primary/5'
                    }`}
                    title={pill.isToday ? 'Dia Atual (Hoje)' : undefined}
                  >
                    <span className={`text-[0.5625rem] uppercase font-black tracking-tight leading-none ${
                      pill.isSelected ? 'text-slate-950' : pill.isToday ? 'text-primary' : 'text-light-text-muted dark:text-text-muted'
                    }`}>
                      {pill.diaSemana}
                    </span>

                    <span className={`text-[1.0625rem] font-black leading-tight my-auto ${
                      pill.isSelected ? 'text-slate-950' : pill.isToday ? 'text-primary' : 'text-light-text-main dark:text-text-main'
                    }`}>
                      {pill.diaNum}
                    </span>

                    {pill.count > 0 ? (
                      <span
                        className={`px-1 py-0.2 rounded-full text-[8px] font-black leading-none flex items-center justify-center ${
                          pill.isSelected
                            ? 'bg-slate-950 text-primary'
                            : 'bg-primary text-slate-950'
                        }`}
                      >
                        {pill.count}
                      </span>
                    ) : (
                      <span className={`w-1 h-1 rounded-full ${
                        pill.isSelected ? 'bg-slate-950/30' : 'bg-transparent'
                      }`} />
                    )}
                  </button>
                ))}
              </div>

              {/* RESUMO DO DIA SELECIONADO + LINK VER LISTA (EXIBIDO APENAS NO MODO ROLLER) */}
              <div
                onClick={() => onOpenHistoricoModal && onOpenHistoricoModal(effectiveSelectedDate)}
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
            </>
          ) : (
            /* 2. CALENDÁRIO MENSAL EMBUTIDO (EXIBE APENAS O CALENDÁRIO, OCULTANDO A LINHA INFERIOR E PRESERVANDO A ALTURA DO CARD) */
            <div className="flex-1 flex flex-col justify-between w-full h-full py-0.5 space-y-1 animate-in fade-in duration-200 overflow-hidden">
              {/* Cabeçalho dos dias da semana */}
              <div className="grid grid-cols-7 gap-1 text-center text-[0.625rem] sm:text-[0.6875rem] font-black text-light-text-muted dark:text-text-muted uppercase py-0.5">
                {['D', 'S', 'T', 'Q', 'Q', 'S', 'S'].map((dia, idx) => (
                  <span key={idx}>{dia}</span>
                ))}
              </div>

              {/* Grid 7 colunas auto-rows-fr que preenche perfeitamente a altura disponível sem alterar a dimensão do card */}
              <div className="flex-1 grid grid-cols-7 auto-rows-fr gap-1 w-full h-full">
                {Array.from({ length: inlineMonthData.offset }).map((_, idx) => (
                  <span key={`pad-${idx}`} className="w-full h-full rounded-lg opacity-0 pointer-events-none" />
                ))}
                {inlineMonthData.dias.map((d) => (
                  <button
                    key={d.dStr}
                    type="button"
                    onClick={() => {
                      if (onSelectDate) onSelectDate(d.dStr);
                      if (onOpenHistoricoModal) onOpenHistoricoModal(d.dStr);
                    }}
                    className={`w-full h-full min-h-[1.5rem] 2xl:min-h-[2rem] max-h-[2.1rem] 2xl:max-h-[2.5rem] rounded-lg sm:rounded-xl flex flex-col items-center justify-center gap-0.5 py-1 px-0.5 border transition-all cursor-pointer select-none relative ${
                      d.isSel
                        ? 'bg-primary text-slate-950 font-black shadow-xs border-primary ring-2 ring-primary/40 scale-[1.03]'
                        : d.isTod
                          ? 'bg-primary/10 border-primary text-primary font-black hover:bg-primary/20'
                          : d.count > 0
                            ? 'bg-light-surface-elevated/90 dark:bg-surface border-primary/40 text-light-text-main dark:text-text-main hover:border-primary hover:bg-primary/10'
                            : d.foraCampanha
                              ? 'bg-light-surface-elevated/20 dark:bg-surface/20 border-transparent text-light-text-muted/30 dark:text-text-muted/30 opacity-40 hover:opacity-75'
                              : 'bg-light-surface-elevated/60 dark:bg-surface border-light-border dark:border-border/50 text-light-text-main dark:text-text-main hover:border-primary/50 hover:bg-primary/5'
                    }`}
                    title={`${d.dStr} • ${d.count} chamado(s) atendido(s) - Clique para abrir o modal de chamados deste dia`}
                  >
                    <span className={`text-[0.75rem] sm:text-[0.8125rem] font-black leading-none ${
                      d.isSel ? 'text-slate-950' : d.isTod ? 'text-primary' : 'text-light-text-main dark:text-text-main'
                    }`}>
                      {d.diaNum}
                    </span>

                    {/* Ponto indicador de atendimento no dia específico */}
                    {d.count > 0 ? (
                      <span
                        className={`w-1.5 h-1.5 rounded-full shrink-0 transition-colors ${
                          d.isSel
                            ? 'bg-slate-950'
                            : 'bg-primary shadow-xs'
                        }`}
                      />
                    ) : (
                      <span className="w-1.5 h-1.5 rounded-full bg-transparent shrink-0" />
                    )}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 3. RODAPÉ DO CARD HERO (cardhero.excalidraw: Elegibilidade substitui Programa Brilha+) */}
      <div className="pt-[0.375rem] border-t border-light-border dark:border-border/60 flex items-center justify-between text-[0.6875rem] sm:text-[0.75rem] gap-[0.5rem] flex-wrap">
        {/* Esquerda: Pílula de Elegibilidade perfeitamente centralizada em relação ao círculo de pontuação */}
        <div className="w-auto sm:w-[11rem] xl:w-[11.75rem] 2xl:w-[15rem] pl-0 sm:pl-1 flex items-center justify-center shrink-0">
          <div
            onClick={onOpenDetailsModal || onOpenSlaModal}
            className="cursor-pointer hover:opacity-85 transition-opacity"
            title="Critérios oficiais de elegibilidade e premiação (Nota de corte: ≥ 70,0 pts)"
          >
            {isElegivelVal ? (
              <span className="inline-flex items-center gap-[0.375rem] px-[0.6875rem] py-[0.25rem] rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-bold text-[0.825rem] shadow-xs">
                <CheckCircle2 size={17} />
                <span>Elegível</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-[0.375rem] px-[0.6875rem] py-[0.25rem] rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 font-bold text-[0.825rem] shadow-xs">
                <XCircle size={17} />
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
