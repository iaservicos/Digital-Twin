import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { api } from '../../services/api';
import { useAuthStore } from '../../store/authStore';
import { resolveEffectiveCampanhaMeta, useCampanhaStore } from '../../store/campanhaStore';
import { toTitleCase, formatLocalEquipe } from '../../utils/stringFormatters';
import { Bell, CheckCircle2, XCircle, HelpCircle } from 'lucide-react';
import { format, parseISO } from 'date-fns';
import { useDashboardCardsData } from '../../hooks/useDashboardCardsData';
import { useAlertStore } from '../../store/alertStore';
import {
  SlaTotalCard,
  CampanhaAtivaCard,
  PerdasFalhaTecnicaCard,
  ReincidenciasCard,
  ConsumoPecasCard,
  TreinamentosCard
} from './cards';
import { ModalExplicacaoPecas } from './ModalExplicacaoPecas';
import { SegmentoFilterPill, SegmentoType } from '../common/SegmentoFilterPill';

interface DashboardBentoDesktopProps {
  metricas: any;
  displayMetricas: any;
  selectedMonth: string;
  setSelectedMonth: (month: string) => void;
  selectedSegmento?: SegmentoType;
  setSelectedSegmento?: (seg: SegmentoType) => void;
  reincidenciaMode?: 'individual' | 'equipe';
  onToggleReincidenciaMode?: (mode: 'individual' | 'equipe') => void;
  onOpenDetailsModal: () => void;
  onOpenSlaExplicacaoModal?: () => void;
  onOpenPecasExplicacaoModal?: () => void;
  onOpenSlaModal: () => void;
  onOpenReincidentesModal: () => void;
  onOpenPecasModal: () => void;
  onOpenPerdasModal: () => void;
  onOpenHistoricoModal: (date?: string) => void;
  onOpenElegivelModal: () => void;
  onOpenInelegivelModal: () => void;
}

export const DashboardBentoDesktop: React.FC<DashboardBentoDesktopProps> = ({
  metricas,
  displayMetricas,
  selectedMonth,
  setSelectedMonth,
  selectedSegmento = 'Total',
  setSelectedSegmento,
  reincidenciaMode: controlledReincidenciaMode,
  onToggleReincidenciaMode,
  onOpenDetailsModal,
  onOpenSlaExplicacaoModal,
  onOpenPecasExplicacaoModal,
  onOpenSlaModal,
  onOpenReincidentesModal,
  onOpenPecasModal,
  onOpenPerdasModal,
  onOpenHistoricoModal,
  onOpenElegivelModal,
  onOpenInelegivelModal
}) => {
  const { user } = useAuthStore();
  const canToggleTeamReincidencias =
    user?.cargo === 'Administrador' ||
    user?.cargo === 'Admin' ||
    user?.cargo === 'Super Administrador' ||
    user?.role === 'ADMINISTRADOR' ||
    user?.role === 'SUPERVISOR' ||
    user?.role === 'MODERADOR' ||
    user?.role === 'GERENTE' ||
    user?.role === 'ROLE_GERENTE';

  const isSupervisorOrAdmin = ['SUPERVISOR', 'MODERADOR', 'GERENTE', 'ADMIN', 'ROLE_SUPERVISOR', 'ROLE_MODERADOR', 'ROLE_GERENTE', 'ROLE_ADMIN'].includes((user?.role || '').toUpperCase());

  const { openDrawer, totalNaoLidos, fetchAlertas, openHelpCenter } = useAlertStore();

  useEffect(() => {
    fetchAlertas();
  }, [fetchAlertas]);

  const [slaMode, setSlaMode] = useState<'individual' | 'equipe'>('equipe');
  const [internalReincidenciaMode, setInternalReincidenciaMode] = useState<'individual' | 'equipe'>('individual');
  const reincidenciaMode = controlledReincidenciaMode ?? internalReincidenciaMode;
  const setReincidenciaMode = onToggleReincidenciaMode ?? setInternalReincidenciaMode;
  const [selectedDate, setSelectedDate] = useState<string>(() => format(new Date(), 'yyyy-MM-dd'));
  const userSelectedDateRef = useRef<boolean>(false);

  const handleSelectDate = useCallback((date: string) => {
    userSelectedDateRef.current = true;
    setSelectedDate(date);
  }, []);

  const [isPecasExplicacaoModalOpen, setIsPecasExplicacaoModalOpen] = useState(false);

  const percentualSla = displayMetricas.percentualSla || 0;
  const percentualReincidencia = displayMetricas.percentualReincidencia || 0;
  const percentualReincidenciaFinal =
    reincidenciaMode === 'equipe'
      ? displayMetricas.percentualReincidenciaEquipe !== undefined
        ? displayMetricas.percentualReincidenciaEquipe
        : percentualReincidencia
      : percentualReincidencia;
  const percentualPerdidos = displayMetricas.percentualPerdidos || 0;

  // Informações da campanha ativa do backend
  const [campanhaInfo, setCampanhaInfo] = useState<{
    nomeCampanha: string;
    tema: string;
    totalParticipantes: number;
    participantesAtivos: number;
    duracaoDias: number;
    diasRestantes: number;
    progressoTempo: number;
    dataInicio: string;
    dataFim: string;
  } | null>(null);

  useEffect(() => {
    let isMounted = true;
    api.get('/campanha/ativa')
      .then((res) => {
        if (isMounted && res.data) {
          setCampanhaInfo(res.data);
        }
      })
      .catch(() => {});
    return () => {
      isMounted = false;
    };
  }, []);

  const selectedCampanha = useCampanhaStore((state) => state.selectedCampanha);

  const {
    campanhaId,
    dataInicioCampanha,
    dataFimCampanha,
    campanhaInfoEfetiva,
  } = useMemo(
    () => resolveEffectiveCampanhaMeta(selectedCampanha, campanhaInfo),
    [selectedCampanha, campanhaInfo]
  );

  const campanhaPeriodoFormatado = useMemo(() => {
    if (dataInicioCampanha && dataFimCampanha) {
      try {
        const ini = format(parseISO(dataInicioCampanha), 'dd/MM');
        const fim = format(parseISO(dataFimCampanha), 'dd/MM/yyyy');
        return `${ini} a ${fim}`;
      } catch {
        return '';
      }
    }
    return '';
  }, [dataInicioCampanha, dataFimCampanha]);

  const targetTecnicoId =
    displayMetricas?.idTecnico ?? (metricas as any)?.idTecnico ?? (displayMetricas as any)?.id;

  // Hook unificado para os dados dos 6 cards
  const {
    slaSegmentosData,
    perdasChartData,
    reincidenciasChartData,
    pecasDistribuicao,
    chamadosData
  } = useDashboardCardsData({
    targetTecnicoId,
    selectedMonth,
    dataInicio: dataInicioCampanha,
    dataFim: dataFimCampanha,
    campanhaId,
    segmento: selectedSegmento,
    defaultSla: percentualSla,
    slaMode,
    reincidenciaMode,
    userLocalEquipe: user?.localEquipe
  });

  const operacaoNome = useMemo(() => {
    const op = slaSegmentosData.operacao || slaSegmentosData.equipe?.operacao;
    if (!op) return '';
    if (op.rotuloCompleto) return op.rotuloCompleto;
    const partes = [];
    if (op.codigoAtp || op.ctCodigo) {
      const ufPrefix = op.uf ? `${op.uf} - ` : '';
      partes.push(`${ufPrefix}${op.codigoAtp || op.ctCodigo}`);
    }
    if (op.nomeBase) partes.push(op.nomeBase);
    else if (op.cidade && op.uf) partes.push(`${op.cidade} (${op.uf})`);
    else if (op.uf) partes.push(op.uf);
    return partes.join(' • ');
  }, [slaSegmentosData]);

  // Atualiza data selecionada padrão: prioriza o Dia Atual (Hoje) dentro da campanha vigente
  useEffect(() => {
    const hoje = new Date();
    const hojeStr = format(hoje, 'yyyy-MM-dd');
    const iniCamp = dataInicioCampanha;
    const fimCamp = dataFimCampanha;

    // Se o usuário interagiu manualmente escolhendo uma data:
    if (userSelectedDateRef.current) {
      const isOutside = Boolean(
        selectedDate && iniCamp && fimCamp && (selectedDate < iniCamp || selectedDate > fimCamp)
      );
      if (!isOutside) {
        return;
      }
      userSelectedDateRef.current = false;
    }

    // Lógica prioritária no carregamento inicial / troca de campanha:
    if (iniCamp && fimCamp) {
      // 1. Prioridade máxima: Dia de Hoje dentro da campanha ativa
      if (hojeStr >= iniCamp && hojeStr <= fimCamp) {
        if (selectedDate !== hojeStr) {
          setSelectedDate(hojeStr);
        }
        return;
      }

      // 2. Campanha futura: seleciona o primeiro dia da campanha
      if (hojeStr < iniCamp) {
        if (selectedDate !== iniCamp) {
          setSelectedDate(iniCamp);
        }
        return;
      }

      // 3. Campanha passada: seleciona o último atendimento válido ou último dia da campanha
      if (
        chamadosData.ultimoAtendimento &&
        chamadosData.ultimoAtendimento >= iniCamp &&
        chamadosData.ultimoAtendimento <= fimCamp
      ) {
        if (selectedDate !== chamadosData.ultimoAtendimento) {
          setSelectedDate(chamadosData.ultimoAtendimento);
        }
        return;
      }

      if (selectedDate !== fimCamp) {
        setSelectedDate(fimCamp);
      }
    } else {
      // Enquanto metadados da campanha ainda estão carregando:
      if (!selectedDate) {
        setSelectedDate(hojeStr);
      }
    }
  }, [chamadosData.ultimoAtendimento, selectedDate, campanhaInfo?.dataInicio, campanhaInfo?.dataFim, selectedCampanha?.dataInicio, selectedCampanha?.dataFim]);

  const mesAnoLabel = useMemo(() => {
    try {
      return selectedDate ? format(parseISO(selectedDate), 'MMMM/yyyy') : '';
    } catch {
      return '';
    }
  }, [selectedDate]);

  const perdasChartTotal = useMemo(
    () => perdasChartData.reduce((acc, c) => acc + (c.value || 0), 0),
    [perdasChartData]
  );

  return (
    <div className="w-full space-y-3.5 xl:space-y-4 2xl:space-y-6">
      {/* 1. CABEÇALHO SUPERIOR (Responsivo para Mobile, Tablet e Desktop) */}
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-[0.75rem] md:gap-[1rem]">
        <div>
          <h2 className="text-[1.25rem] sm:text-[1.5rem] font-black text-light-text-main dark:text-text-main tracking-tight leading-tight">
            Dashboard de Performance
          </h2>
          <p className="text-[0.75rem] text-light-text-muted dark:text-text-muted font-medium">
            {toTitleCase(displayMetricas.tecnico) || 'Técnico'}
            {displayMetricas.localEquipe ? ` • ${formatLocalEquipe(displayMetricas.localEquipe)}` : ''}
          </p>
        </div>

        {/* Filtro de Segmento e Ações */}
        <div className="flex flex-wrap items-center gap-[0.5rem] sm:gap-[0.75rem] md:justify-end">

          {/* Segmento Filter Pill no cabeçalho se não for modo gestor (para técnico direto) */}
          {!isSupervisorOrAdmin && setSelectedSegmento && (
            <SegmentoFilterPill
              value={selectedSegmento}
              onChange={setSelectedSegmento}
            />
          )}

          {/* Ações à Direita: Botão de Elegibilidade + Notificações */}
          <div className="flex items-center gap-[0.5rem] sm:gap-[0.75rem] shrink-0">
            {displayMetricas.elegivel ? (
              <button
                onClick={onOpenElegivelModal}
                className="flex items-center gap-[0.5rem] bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/20 px-[0.875rem] sm:px-[1rem] py-[0.5rem] rounded-full font-bold text-[0.75rem] transition-colors cursor-pointer shadow-sm shadow-emerald-500/10 whitespace-nowrap"
              >
                <CheckCircle2 size={15} />
                <span>Elegível para Premiação</span>
              </button>
            ) : (
              <button
                onClick={onOpenInelegivelModal}
                className="flex items-center gap-[0.5rem] bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 hover:bg-red-500/20 px-[0.875rem] sm:px-[1rem] py-[0.5rem] rounded-full font-bold text-[0.75rem] transition-colors cursor-pointer shadow-sm shadow-red-500/10 whitespace-nowrap"
              >
                <XCircle size={15} />
                <span>Não Elegível</span>
              </button>
            )}

            {/* Botão de Central de Ajuda & Regras */}
            <button
              type="button"
              onClick={() => openHelpCenter('regras')}
              className="p-[0.625rem] rounded-full glass-bento border text-light-text-muted dark:text-text-muted hover:text-primary hover:border-primary/50 transition-colors cursor-pointer shrink-0 hidden sm:flex"
              title="Central de Ajuda, Regras e Atendimento"
            >
              <HelpCircle size={18} />
            </button>

            {/* Sino de Notificações com Badge e Lógica */}
            <button
              type="button"
              onClick={openDrawer}
              className="relative p-[0.625rem] rounded-full glass-bento border text-light-text-muted dark:text-text-muted hover:text-primary hover:border-primary/50 transition-colors cursor-pointer shrink-0 hidden sm:flex"
              title="Central de Alertas e Notificações"
            >
              <Bell size={18} />
              {totalNaoLidos > 0 ? (
                <span className="absolute -top-1 -right-1 min-w-[1.125rem] h-[1.125rem] px-1 bg-rose-500 text-white text-[9px] font-black rounded-full flex items-center justify-center shadow-sm animate-pulse">
                  {totalNaoLidos}
                </span>
              ) : (
                <span className="absolute top-[0.375rem] right-[0.375rem] w-[0.5rem] h-[0.5rem] bg-primary/40 rounded-full"></span>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* 2. GRID BENTO 4x2: ESTRUTURA HOMOLOGADA COM 4 COLUNAS E 2 LINHAS */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5 xl:gap-4 2xl:gap-5">
        {/* LINHA 1 - COL-SPAN-3: Card Hero Superior (Pontuação, Campanha, Barras KPI e Atendimentos) */}
        <CampanhaAtivaCard
          className="md:col-span-2 xl:col-span-3"
          campanhaInfo={campanhaInfoEfetiva}
          campanhaPeriodoFormatado={campanhaPeriodoFormatado}
          selectedMonth={selectedMonth}
          onSelectMonth={setSelectedMonth}
          historicoMeses={metricas?.historico}
          percentualSla={percentualSla}
          pontosTotal={displayMetricas?.pontosTotal}
          elegivel={displayMetricas?.elegivel}
          pontosSla={displayMetricas?.pontosSla}
          pontosReincidencia={displayMetricas?.pontosReincidencia}
          pontosReincidenciaEquipe={displayMetricas?.pontosReincidenciaEquipe}
          pontosPecas={displayMetricas?.pontosPecas}
          pontosPerdidos={displayMetricas?.pontosPerdidos}
          pontosTreinamento={displayMetricas?.pontosTreinamento}
          chamadosData={chamadosData}
          selectedDate={selectedDate}
          onSelectDate={handleSelectDate}
          onOpenHistoricoModal={onOpenHistoricoModal}
          onOpenDetailsModal={onOpenDetailsModal}
          onOpenSlaExplicacaoModal={onOpenSlaExplicacaoModal}
          onOpenSlaModal={onOpenSlaModal}
        />

        {/* LINHA 1 - COL-SPAN-1: Card SLA da Operação */}
        <SlaTotalCard
          className="xl:col-span-1"
          slaTotal={slaSegmentosData.equipe?.total?.sla ?? 0}
          slaGov={slaSegmentosData.equipe?.gov?.sla}
          slaCorp={slaSegmentosData.equipe?.corp?.sla}
          pontosSla={displayMetricas?.pontosSla || slaSegmentosData.equipe?.pontos || 0}
          slaIndividualTotal={slaSegmentosData.individual?.total?.sla ?? 0}
          slaIndividualGov={slaSegmentosData.individual?.gov?.sla}
          slaIndividualCorp={slaSegmentosData.individual?.corp?.sla}
          pontosSlaIndividual={
            slaSegmentosData.individual?.pontos ??
            ((slaSegmentosData.individual?.total?.sla ?? 0) >= 100.0 ? 35.0 : (slaSegmentosData.individual?.total?.sla ?? 0) >= 90.0 ? 30.0 : 0.0)
          }
          selectedSegmento={selectedSegmento}
          onSelectSegmento={setSelectedSegmento}
          canToggleMode={true}
          slaMode={slaMode}
          onToggleMode={setSlaMode}
          operacaoNome={operacaoNome}
          onOpenDetailsModal={onOpenSlaExplicacaoModal || onOpenDetailsModal}
        />

        {/* LINHA 2 - CARD 1 (COL-SPAN-1): Perdas - Falha técnica */}
        <PerdasFalhaTecnicaCard
          className="xl:col-span-1"
          percentualPerdidos={percentualPerdidos}
          perdasQtd={selectedSegmento !== 'Total' || perdasChartTotal > 0 ? perdasChartTotal : displayMetricas.perdasQtd}
          pontosPerdidos={displayMetricas?.pontosPerdidos}
          chartData={perdasChartData}
          onOpenPerdasModal={onOpenPerdasModal}
        />

        {/* LINHA 2 - CARD 2 (COL-SPAN-1): Reincidências */}
        <ReincidenciasCard
          className="xl:col-span-1"
          percentualReincidencia={percentualReincidenciaFinal}
          reincidenciaQtd={reincidenciasChartData.reduce((acc, c) => acc + (c.value || 0), 0)}
          pontosReincidencia={displayMetricas?.pontosReincidencia}
          pontosReincidenciaEquipe={displayMetricas?.pontosReincidenciaEquipe}
          chartData={reincidenciasChartData}
          canToggleEquipe={true}
          reincidenciaMode={reincidenciaMode}
          onToggleMode={setReincidenciaMode}
          onOpenReincidentesModal={onOpenReincidentesModal}
        />

        {/* LINHA 2 - CARD 3 (COL-SPAN-1): Consumo de peças */}
        <ConsumoPecasCard
          className="xl:col-span-1"
          totalPecasElegiveis={pecasDistribuicao.totalPecasElegiveis}
          percentualConsumo={pecasDistribuicao.percentualConsumo}
          totalComputadores={pecasDistribuicao.totalComputadores}
          totalAtendimentos={pecasDistribuicao.totalAtendimentos}
          pontosPecas={displayMetricas?.pontosPecas}
          pecasChart={pecasDistribuicao.categorias}
          onOpenPecasModal={onOpenPecasModal}
          onOpenExplicacaoModal={() => setIsPecasExplicacaoModalOpen(true)}
        />

        {/* LINHA 2 - CARD 4 (COL-SPAN-1): Treinamentos */}
        <TreinamentosCard
          className="xl:col-span-1"
        />
      </div>

      {/* MODAL RESUMIDO DE DETALHAMENTO & CÁLCULO DE CONSUMO DE PEÇAS */}
      <ModalExplicacaoPecas
        isOpen={isPecasExplicacaoModalOpen}
        onClose={() => setIsPecasExplicacaoModalOpen(false)}
        percentualConsumo={pecasDistribuicao.percentualConsumo}
        pontosPecas={displayMetricas?.pontosPecas}
        totalPecasElegiveis={pecasDistribuicao.totalPecasElegiveis}
        totalComputadores={pecasDistribuicao.totalComputadores || pecasDistribuicao.totalAtendimentos}
        totalAtendimentos={pecasDistribuicao.totalAtendimentos}
        tecnicoNome={displayMetricas?.tecnico || displayMetricas?.nomeCompleto || user?.nomeCompleto}
        selectedMonth={selectedMonth}
        onOpenListagemPecas={onOpenPecasModal}
      />
    </div>
  );
};
