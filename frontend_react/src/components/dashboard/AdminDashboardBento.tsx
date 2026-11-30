import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { api } from '../../services/api';
import { format, parseISO } from 'date-fns';
import { useDashboardCardsData } from '../../hooks/useDashboardCardsData';
import { useCampanhaStore } from '../../store/campanhaStore';
import { SegmentoType } from '../common/SegmentoFilterPill';
import {
  SlaTotalCard,
  CampanhaAtivaCard,
  PerdasFalhaTecnicaCard,
  ReincidenciasCard,
  ConsumoPecasCard,
  TreinamentosCard
} from './cards';
import { ModalExplicacaoPecas } from './ModalExplicacaoPecas';

interface TeamSummary {
  volumeChamados: number;
  reincidenciaQtd: number;
  pecasMedia: number;
  slaMedia: number;
  perdasQtd: number;
  qtd: number;
  pontosMedia: number;
  reincidenciaMedia: number;
  reincidenciaEquipeMedia?: number;
  perdasMedia: number;
}

interface AdminDashboardBentoProps {
  teamSummary: TeamSummary;
  selectedEquipe: string;
  selectedEquipeNome?: string;
  idSupervisor?: number | string;
  selectedMonth: string;
  setSelectedMonth: (month: string) => void;
  selectedSegmento?: SegmentoType;
  setSelectedSegmento?: (seg: SegmentoType) => void;
  reincidenciaMode?: 'individual' | 'equipe';
  onToggleReincidenciaMode?: (mode: 'individual' | 'equipe') => void;
  onOpenDetailsModal: () => void;
  onOpenSlaExplicacaoModal?: () => void;
  onOpenSlaModal: () => void;
  onOpenHistoricoModal: (date?: string) => void;
  onOpenPerdasModal: () => void;
  onOpenReincidentesModal: () => void;
  onOpenPecasModal: () => void;
  onOpenPecasExplicacaoModal?: () => void;
}

export const AdminDashboardBento: React.FC<AdminDashboardBentoProps> = ({
  teamSummary,
  selectedEquipe,
  idSupervisor,
  selectedMonth,
  setSelectedMonth,
  selectedSegmento = 'Total',
  setSelectedSegmento,
  reincidenciaMode: controlledReincidenciaMode,
  onToggleReincidenciaMode,
  onOpenDetailsModal,
  onOpenSlaExplicacaoModal,
  onOpenSlaModal,
  onOpenHistoricoModal,
  onOpenPerdasModal,
  onOpenReincidentesModal,
  onOpenPecasModal,
  onOpenPecasExplicacaoModal
}) => {
  const percentualSla = teamSummary.slaMedia;
  const percentualReincidencia = teamSummary.reincidenciaMedia;
  const percentualPerdidos = teamSummary.perdasMedia;

  const [slaMode, setSlaMode] = useState<'individual' | 'equipe'>('equipe');
  const [internalReincidenciaMode, setInternalReincidenciaMode] = useState<'individual' | 'equipe'>('equipe');
  const reincidenciaMode = controlledReincidenciaMode ?? internalReincidenciaMode;
  const setReincidenciaMode = onToggleReincidenciaMode ?? setInternalReincidenciaMode;
  const [selectedDate, setSelectedDate] = useState<string>(() => format(new Date(), 'yyyy-MM-dd'));
  const userSelectedDateRef = useRef<boolean>(false);

  const handleSelectDate = useCallback((date: string) => {
    userSelectedDateRef.current = true;
    setSelectedDate(date);
  }, []);

  const [isPecasExplicacaoModalOpen, setIsPecasExplicacaoModalOpen] = useState(false);

  // Metadados reais da campanha ativa do backend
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

  const campanhaPeriodoFormatado = useMemo(() => {
    if (campanhaInfo?.dataInicio && campanhaInfo?.dataFim) {
      try {
        const ini = format(parseISO(campanhaInfo.dataInicio), 'dd/MM');
        const fim = format(parseISO(campanhaInfo.dataFim), 'dd/MM');
        return `${ini} a ${fim}`;
      } catch {
        return '';
      }
    }
    return '';
  }, [campanhaInfo]);

  const selectedCampanha = useCampanhaStore((state) => state.selectedCampanha);
  const dataInicioCampanha = campanhaInfo?.dataInicio || selectedCampanha?.dataInicio;
  const dataFimCampanha = campanhaInfo?.dataFim || selectedCampanha?.dataFim;
  const campanhaId = (campanhaInfo as any)?.idCampanha || selectedCampanha?.idCampanha;

  // Hook unificado para os dados dos cards da Supervisão
  const {
    slaSegmentosData,
    perdasChartData,
    reincidenciasChartData,
    pecasDistribuicao,
    chamadosData
  } = useDashboardCardsData({
    idSupervisor: idSupervisor ? Number(idSupervisor) : 0,
    equipe: selectedEquipe !== 'all' ? selectedEquipe : undefined,
    selectedMonth,
    dataInicio: dataInicioCampanha,
    dataFim: dataFimCampanha,
    campanhaId,
    segmento: selectedSegmento,
    defaultSla: percentualSla,
    slaMode,
    reincidenciaMode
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
    const iniCamp = campanhaInfo?.dataInicio || selectedCampanha?.dataInicio;
    const fimCamp = campanhaInfo?.dataFim || selectedCampanha?.dataFim;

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

  const perdasChartTotal = useMemo(
    () => perdasChartData.reduce((acc, c) => acc + (c.value || 0), 0),
    [perdasChartData]
  );

  // Pontuação e elegibilidade da Operação / Equipe para a matriz de 5 KPIs oficiais
  const slaLiveTotal = slaSegmentosData.equipe?.total?.totalChamados ?? 0;
  const slaEfetivo = slaLiveTotal > 0 ? (slaSegmentosData.equipe?.total?.sla ?? percentualSla) : percentualSla;
  const pontosSla = slaEfetivo >= 100 ? 35.0 : slaEfetivo >= 90 ? 30.0 : 0.0;

  const percReincEquipe = teamSummary.reincidenciaEquipeMedia ?? percentualReincidencia;
  const pontosReincidenciaEquipe = percReincEquipe <= 7.0 ? 15.0 : percReincEquipe <= 10.0 ? 10.0 : 0.0;
  const pontosReincidencia = percentualReincidencia <= 7.0 ? 15.0 : percentualReincidencia <= 10.0 ? 10.0 : 0.0;
  const pontosPerdidos = percentualPerdidos <= 1.0 ? 20.0 : percentualPerdidos <= 2.0 ? 15.0 : 0.0;
  const percPecasEfetivo = pecasDistribuicao.totalAtendimentos > 0 ? pecasDistribuicao.percentualConsumo : teamSummary.pecasMedia;
  const pontosPecas = percPecasEfetivo <= 25.0 ? 15.0 : 0.0;
  const pontosTreinamento = undefined; // Fase 2
  const somaPontos = Number((pontosSla + pontosReincidenciaEquipe + pontosReincidencia + pontosPerdidos + pontosPecas).toFixed(1));
  const pontosTotal = somaPontos;
  const isElegivel = pontosTotal >= 70;

  return (
    <div className="w-full space-y-3.5 xl:space-y-4 2xl:space-y-6">
      {/* GRID BENTO: NOVO FORMATO 4x2 SEGUNDO dash4.excalidraw e dash5.excalidraw */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5 xl:gap-4 2xl:gap-5">
        {/* LINHA 1 - COL-SPAN-3: Card Hero Campanha Ativa */}
        <CampanhaAtivaCard
          className="md:col-span-2 xl:col-span-3"
          campanhaInfo={campanhaInfo}
          campanhaPeriodoFormatado={campanhaPeriodoFormatado}
          selectedMonth={selectedMonth}
          onSelectMonth={setSelectedMonth}
          percentualSla={slaEfetivo}
          pontosTotal={pontosTotal}
          elegivel={isElegivel}
          pontosSla={pontosSla}
          pontosReincidencia={pontosReincidencia}
          pontosReincidenciaEquipe={pontosReincidenciaEquipe}
          pontosPecas={pontosPecas}
          pontosPerdidos={pontosPerdidos}
          pontosTreinamento={pontosTreinamento}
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
          slaTotal={slaSegmentosData.equipe?.total?.sla ?? slaSegmentosData.total?.sla ?? 0}
          slaGov={slaSegmentosData.equipe?.gov?.sla ?? slaSegmentosData.gov?.sla}
          slaCorp={slaSegmentosData.equipe?.corp?.sla ?? slaSegmentosData.corp?.sla}
          pontosSla={pontosSla}
          selectedSegmento={selectedSegmento}
          onSelectSegmento={setSelectedSegmento}
          canToggleMode={false}
          slaMode="equipe"
          operacaoNome={operacaoNome}
          onOpenDetailsModal={onOpenSlaExplicacaoModal || onOpenDetailsModal}
        />

        {/* LINHA 2 - CARD 1 (COL-SPAN-1): Perdas - Falha técnica */}
        <PerdasFalhaTecnicaCard
          className="xl:col-span-1"
          percentualPerdidos={percentualPerdidos}
          perdasQtd={selectedSegmento !== 'Total' || perdasChartTotal > 0 ? perdasChartTotal : teamSummary.perdasQtd}
          pontosPerdidos={pontosPerdidos}
          chartData={perdasChartData}
          onOpenPerdasModal={onOpenPerdasModal}
        />

        {/* LINHA 2 - CARD 2 (COL-SPAN-1): Reincidências */}
        <ReincidenciasCard
          className="xl:col-span-1"
          percentualReincidencia={reincidenciaMode === 'equipe' ? percReincEquipe : percentualReincidencia}
          reincidenciaQtd={reincidenciasChartData.reduce((acc, c) => acc + (c.value || 0), 0)}
          pontosReincidencia={pontosReincidencia}
          pontosReincidenciaEquipe={pontosReincidenciaEquipe}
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
          pontosPecas={pontosPecas}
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
        pontosPecas={pontosPecas}
        totalPecasElegiveis={pecasDistribuicao.totalPecasElegiveis}
        totalComputadores={pecasDistribuicao.totalComputadores || pecasDistribuicao.totalAtendimentos}
        totalAtendimentos={pecasDistribuicao.totalAtendimentos}
        tecnicoNome={operacaoNome || (selectedEquipe !== 'all' ? selectedEquipe : 'Operação')}
        selectedMonth={selectedMonth}
        onOpenListagemPecas={onOpenPecasModal}
      />
    </div>
  );
};
