import React, { useEffect, useState, useMemo, useRef, useCallback } from 'react';
import {
  LayoutDashboard,
  Search,
  X,
  RefreshCw,
  ArrowLeft,
  ChevronDown,
  Users,
  CheckCircle2,
  AlertTriangle,
  Activity,
  FlaskConical,
  Eye,
  Building2,
  UserX,
  ArrowRight
} from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import { useAuthStore } from '../store/authStore';
import { useCampanhaStore } from '../store/campanhaStore';
import { useSupervisorScopeStore } from '../store/supervisorScopeStore';
import { useTecnicoMetrics } from '../hooks/useTecnicoMetrics';
import { toTitleCase } from '../utils/stringFormatters';
import { BentoCard } from '../components/ui/BentoCard';
import { SegmentoFilterPill, SegmentoType } from '../components/common/SegmentoFilterPill';
import {
  SupervisorSlaMatrixTable,
  SlaMatrixRow,
  SlaMatrixTotal,
} from '../components/dashboard/SupervisorSlaMatrixTable';
import {
  SupervisorBiCharts,
  SerieAcumuladaItem,
  PerdasLocalidadeResumo,
} from '../components/dashboard/SupervisorBiCharts';
import { AdminRankingTable } from '../components/dashboard/AdminRankingTable';
import { TecnicoMetricsUI } from '../components/dashboard/TecnicoMetricsUI';
import { ModalDetalhesPontuacao } from '../components/dashboard/ModalDetalhesPontuacao';
import ModalChamadosSlaPerdidos from '../components/dashboard/ModalChamadosSlaPerdidos';
import { ModalHistoricoChamados } from '../components/dashboard/ModalHistoricoChamados';
import ModalChamadosPerdas from '../components/dashboard/ModalChamadosPerdas';
import ModalChamadosReincidentes from '../components/dashboard/ModalChamadosReincidentes';
import ModalChamadosPecas from '../components/dashboard/ModalChamadosPecas';
import { ModalExplicacaoSla } from '../components/dashboard/ModalExplicacaoSla';

interface OperacaoBiResponse {
  isTeste: boolean;
  ctFiltro: string | null;
  segmento: string;
  tabela: SlaMatrixRow[];
  total: SlaMatrixTotal;
  serieAcumuladaDiaria: SerieAcumuladaItem[];
  perdasPorPp: PerdasLocalidadeResumo;
  perdasPorPerformance: PerdasLocalidadeResumo;
  cidadesDisponiveis: string[];
}

const EMPTY_TOTAL: SlaMatrixTotal = {
  dentro: 0,
  fora: 0,
  total: 0,
  slaPct: 0,
  qtdePp: 0,
  pctPp: 0,
  qtdePerformance: 0,
  pctPerformance: 0,
  qtdeTransferencia: 0,
  pctTransferencia: 0,
  qtdePpPagoBackup: 0,
  pctPpPagoBackup: 0,
};

export interface SupervisorAuditOption {
  idSupervisor: number;
  matricula?: string;
  nomeCompleto: string;
  role?: string;
}

export interface SupervisorDashboardScreenProps {
  moderadorPanelMode?: boolean;
  showSupervisorSelector?: boolean;
  auditSupervisorId?: number;
  auditSupervisorName?: string;
  auditSupervisoresList?: SupervisorAuditOption[];
  onChangeAuditSupervisor?: (supKeyOrAll: string) => void;
  semTecnicoResumo?: { totalGeral: number; regioesQtd: number } | null;
  onOpenSemTecnicoModal?: () => void;
}

export default function SupervisorDashboardScreen({
  moderadorPanelMode = false,
  showSupervisorSelector = true,
  auditSupervisorId,
  auditSupervisorName,
  auditSupervisoresList = [],
  onChangeAuditSupervisor,
  semTecnicoResumo = null,
  onOpenSemTecnicoModal,
}: SupervisorDashboardScreenProps = {}) {
  const isAuditMode = Boolean(auditSupervisorId);
  const showPanelBar = moderadorPanelMode || isAuditMode;
  const { user } = useAuthStore();
  const { selectedCampanha } = useCampanhaStore();
  const {
    selectedBase,
    selectedCidade,
    contexto,
    fetchContexto,
    setSelectedBase,
    setSelectedCidade,
    resetScope,
  } = useSupervisorScopeStore();

  const [operacao, setOperacao] = useState<OperacaoBiResponse | null>(null);
  const [rankingOriginal, setRankingOriginal] = useState<any[]>([]);
  const [todosTecnicos, setTodosTecnicos] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const [selectedSegmento, setSelectedSegmento] = useState<SegmentoType>('Total');
  const [selectedMonth, setSelectedMonth] = useState<string>('Média Final');

  // Busca / Drilldown de Técnico
  const [selectedTecnicoIdentifier, setSelectedTecnicoIdentifier] = useState<string>('all');
  const [searchTecnicoQuery, setSearchTecnicoQuery] = useState<string>('');
  const [isSearchOpen, setIsSearchOpen] = useState<boolean>(false);
  const searchContainerRef = useRef<HTMLDivElement>(null);

  // Modais de Drilldown do Técnico
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [isSlaExplicacaoModalOpen, setIsSlaExplicacaoModalOpen] = useState(false);
  const [isSlaModalOpen, setIsSlaModalOpen] = useState(false);
  const [isHistoricoModalOpen, setIsHistoricoModalOpen] = useState(false);
  const [isPerdasModalOpen, setIsPerdasModalOpen] = useState(false);
  const [isReincidentesModalOpen, setIsReincidentesModalOpen] = useState(false);
  const [isPecasModalOpen, setIsPecasModalOpen] = useState(false);

  useEffect(() => {
    setSelectedTecnicoIdentifier('all');
    setSearchTecnicoQuery('');
    fetchContexto(showPanelBar, auditSupervisorId ?? null);
  }, [fetchContexto, auditSupervisorId, showPanelBar]);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (searchContainerRef.current && !searchContainerRef.current.contains(event.target as Node)) {
        setIsSearchOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const carregarDados = useCallback(async (isSilent = false) => {
    try {
      if (isSilent) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      const activeCamp = useCampanhaStore.getState().selectedCampanha;
      const effectiveAuditSupId = auditSupervisorId ?? null;
      const operacaoParams: Record<string, any> = {
        segmento: selectedSegmento,
      };
      if (effectiveAuditSupId) operacaoParams.idSupervisor = effectiveAuditSupId;
      if (activeCamp?.idCampanha) operacaoParams.campanhaId = activeCamp.idCampanha;
      if (activeCamp?.dataFim) operacaoParams.mesAno = activeCamp.dataFim;
      if (selectedBase) operacaoParams.equipe = selectedBase;
      if (selectedCidade) operacaoParams.cidade = selectedCidade;

      const rankingParams: Record<string, any> = {
        escopoSupervisor: true,
        segmento: selectedSegmento,
      };
      if (effectiveAuditSupId) rankingParams.idSupervisor = effectiveAuditSupId;
      if (activeCamp?.idCampanha) rankingParams.campanhaId = activeCamp.idCampanha;
      if (activeCamp?.dataFim) rankingParams.mesAno = activeCamp.dataFim;
      if (selectedBase) rankingParams.equipe = selectedBase;
      if (selectedCidade) rankingParams.cidade = selectedCidade;

      const supId = effectiveAuditSupId || user?.idSupervisor || contexto?.idSupervisor;

      const [opRes, rkRes, tecRes] = await Promise.allSettled([
        api.get('/dashboard/supervisao/operacao', { params: operacaoParams }),
        api.get('/dashboard/ranking', { params: rankingParams }),
        api.get('/tecnicos', { params: { idSupervisor: effectiveAuditSupId || (!moderadorPanelMode ? supId : undefined) || undefined, apenasValidados: true } }),
      ]);

      if (opRes.status === 'fulfilled' && opRes.value?.data) {
        setOperacao(opRes.value.data);
      } else if (opRes.status === 'rejected') {
        console.warn('Falha ao carregar operação BI:', opRes.reason);
      }

      if (rkRes.status === 'fulfilled' && rkRes.value?.data) {
        setRankingOriginal(rkRes.value.data);
      } else if (rkRes.status === 'rejected') {
        console.warn('Falha ao carregar ranking do supervisor:', rkRes.reason);
      }

      if (tecRes.status === 'fulfilled' && tecRes.value?.data) {
        setTodosTecnicos(tecRes.value.data);
      }
    } catch (err) {
      console.error('Erro ao carregar painel do supervisor:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [auditSupervisorId, selectedSegmento, selectedBase, selectedCidade, selectedCampanha?.idCampanha, user?.idSupervisor, contexto?.idSupervisor]);

  useEffect(() => {
    carregarDados(Boolean(operacao));
  }, [carregarDados]);

  // Técnicos visíveis (no escopo do ranking filtrado pelo servidor, ou sandbox)
  const tecnicosVisiveis = useMemo(() => {
    if (operacao?.isTeste) {
      return rankingOriginal.map((r) => ({
        idTecnico: r.idTecnico,
        matricula: r.matricula,
        nomeCompleto: r.tecnico,
        localEquipe: r.localEquipe,
        ctBases: r.ctBases || ['TESTE-SUP17'],
        codigoBaseAtp: r.ctCodigoBase || 'TESTE-SUP17',
        idSupervisor: r.idSupervisor,
        ativo: true,
        statusColaborador: 'Ativo',
      }));
    }

    const rankingByMat = new Map<string, any>();
    rankingOriginal.forEach((r) => {
      if (r.matricula) rankingByMat.set(String(r.matricula).toUpperCase(), r);
    });

    const ativos = todosTecnicos.filter((t) => {
      const status = (t.statusColaborador || (t.ativo ? 'Ativo' : 'Inativo')).trim().toLowerCase();
      if (status !== 'ativo' && status !== 'emprestado') return false;
      if (t.ativo === false) return false;
      const role = (t.role || '').toUpperCase();
      if (['SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR'].includes(role)) {
        return false;
      }
      const cargo = (t.cargo || '').toUpperCase();
      if (cargo.includes('SUPERVISOR') || cargo.includes('COORDENADOR') || cargo.includes('GERENTE') || cargo.includes('LIDER')) {
        return false;
      }
      const mat = String(t.matricula || '').toUpperCase();
      if (['ADMIN', '72916', '72916-SUP', '72916-TEC'].includes(mat)) return false;

      if (selectedBase) {
        const ctSet = new Set<string>(t.ctBases || []);
        if (t.codigoBaseAtp) ctSet.add(t.codigoBaseAtp);
        if (t.codigoBaseAtpEmprestimo) ctSet.add(t.codigoBaseAtpEmprestimo);
        if (!ctSet.has(selectedBase)) return false;
      }

      if (selectedCidade) {
        const rk = rankingByMat.get(mat);
        if (!rk) return false;
      }

      return true;
    });

    if (ativos.length > 0) return ativos;

    return rankingOriginal.map((r) => ({
      idTecnico: r.idTecnico,
      matricula: r.matricula,
      nomeCompleto: r.tecnico,
      localEquipe: r.localEquipe,
      ctBases: r.ctBases || [],
      codigoBaseAtp: r.ctCodigoBase,
      idSupervisor: r.idSupervisor,
      ativo: true,
      statusColaborador: 'Ativo',
    }));
  }, [operacao?.isTeste, todosTecnicos, rankingOriginal, selectedBase, selectedCidade]);

  const selectedTecnicoObj = useMemo(() => {
    if (selectedTecnicoIdentifier === 'all') return null;
    return (
      tecnicosVisiveis.find(
        (t) =>
          (t.matricula && String(t.matricula) === String(selectedTecnicoIdentifier)) ||
          String(t.idTecnico) === String(selectedTecnicoIdentifier)
      ) || null
    );
  }, [tecnicosVisiveis, selectedTecnicoIdentifier]);

  const filteredTecnicosSearch = useMemo(() => {
    const q = searchTecnicoQuery.trim().toLowerCase();
    if (!q) return tecnicosVisiveis;
    if (selectedTecnicoObj) {
      const selectedLabel = `${toTitleCase(selectedTecnicoObj.nomeCompleto)} (${selectedTecnicoObj.matricula || selectedTecnicoObj.idTecnico})`.toLowerCase();
      if (q === selectedLabel || q === (selectedTecnicoObj.nomeCompleto || '').toLowerCase()) {
        return tecnicosVisiveis;
      }
    }
    return tecnicosVisiveis.filter(
      (t) =>
        (t.nomeCompleto && t.nomeCompleto.toLowerCase().includes(q)) ||
        (t.matricula && String(t.matricula).toLowerCase().includes(q))
    );
  }, [tecnicosVisiveis, searchTecnicoQuery, selectedTecnicoObj]);

  const { metricas, displayMetricas } = useTecnicoMetrics(
    rankingOriginal,
    tecnicosVisiveis,
    selectedTecnicoIdentifier,
    selectedMonth
  );

  const activeBaseMeta = useMemo(() => {
    if (!selectedBase || !contexto?.bases) return null;
    return contexto.bases.find((b) => b.ctCodigo === selectedBase) || null;
  }, [selectedBase, contexto?.bases]);

  const handleSelectTecnico = (t: any) => {
    if (operacao?.isTeste && Number(t?.idTecnico) < 0) {
      toast('Ambiente Sandbox: técnico sintético para validação de layout.', { icon: '🧪' });
    }
    const val = t.matricula || String(t.idTecnico);
    setSelectedTecnicoIdentifier(val);
    setSearchTecnicoQuery(`${toTitleCase(t.nomeCompleto)} (${t.matricula || t.idTecnico})`);
    setIsSearchOpen(false);
  };

  const handleResetTecnico = () => {
    setSelectedTecnicoIdentifier('all');
    setSearchTecnicoQuery('');
    setIsSearchOpen(false);
  };

  const totalResumo = operacao?.total || EMPTY_TOTAL;
  const numericTecnicoId =
    selectedTecnicoObj?.idTecnico && Number(selectedTecnicoObj.idTecnico) > 0
      ? Number(selectedTecnicoObj.idTecnico)
      : 0;

  if (loading && !operacao) {
    return (
      <div className="flex justify-center items-center h-[60vh]">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <div className="w-full space-y-4 sm:space-y-5 pb-8">
      {showPanelBar && (
        <BentoCard
          className={`p-3.5 sm:p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3 ${
            isAuditMode ? 'border-sky-500/30 bg-sky-500/5' : 'border-primary/25 bg-primary/5'
          }`}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <div
              className={`p-2 rounded-xl border shrink-0 ${
                isAuditMode
                  ? 'bg-sky-500/15 text-sky-600 dark:text-sky-400 border-sky-500/25'
                  : 'bg-primary/15 text-primary border-primary/25'
              }`}
            >
              {isAuditMode ? <Eye size={18} /> : <Users size={18} />}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`text-[11px] font-bold uppercase tracking-wider ${
                    isAuditMode ? 'text-sky-700 dark:text-sky-300' : 'text-primary'
                  }`}
                >
                  {isAuditMode
                    ? 'Modo Auditoria • Visão do Supervisor'
                    : 'Painel de Supervisão • Todas as Operações'}
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted truncate">
                {isAuditMode ? (
                  <>
                    Exibindo exatamente o dashboard de{' '}
                    <strong className="text-light-text-main dark:text-text-main">
                      {auditSupervisorName ? toTitleCase(auditSupervisorName) : `Supervisor #${auditSupervisorId}`}
                    </strong>
                  </>
                ) : (
                  'Consolidado global de todas as bases ATP e supervisões (selecione um supervisor para auditar sua visão)'
                )}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {showSupervisorSelector && auditSupervisoresList.length > 0 && onChangeAuditSupervisor && (
              <div className="relative">
                <select
                  aria-label="Selecionar supervisor"
                  value={
                    auditSupervisorId
                      ? auditSupervisoresList.find((s) => s.idSupervisor === auditSupervisorId)?.matricula ||
                        String(auditSupervisorId)
                      : 'all'
                  }
                  onChange={(e) => onChangeAuditSupervisor(e.target.value)}
                  className="appearance-none bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-xl pl-3 pr-8 py-1.5 text-xs font-semibold text-light-text-main dark:text-text-main focus:outline-none focus:border-primary cursor-pointer"
                >
                  <option value="all">Todos os Supervisores (Geral)</option>
                  {auditSupervisoresList
                    .filter((s) => {
                      const roleUp = (s.role || '').toUpperCase();
                      const matUp = String(s.matricula || '').trim().toUpperCase();
                      const nomeUp = String(s.nomeCompleto || '').toUpperCase();
                      if (roleUp === 'MODERADOR' || roleUp === 'GERENTE') return false;
                      if (['72916-SUP', '72916', '72916-TEC', 'ADMIN'].includes(matUp)) return false;
                      if (nomeUp.includes('(SUPERVISOR)') || nomeUp.includes('TESTE')) return false;
                      return true;
                    })
                    .map((s) => (
                      <option key={s.idSupervisor} value={s.matricula || String(s.idSupervisor)}>
                        {toTitleCase(s.nomeCompleto)}
                      </option>
                    ))}
                </select>
                <ChevronDown
                  size={14}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-muted pointer-events-none"
                />
              </div>
            )}

            {(contexto?.bases?.length || 0) > 0 && (
              <div className="relative">
                <Building2
                  size={13}
                  className="absolute left-2.5 top-1/2 -translate-y-1/2 text-primary pointer-events-none"
                />
                <select
                  aria-label="Filtrar base ATP"
                  value={selectedBase || 'all'}
                  onChange={(e) => {
                    const val = e.target.value;
                    setSelectedBase(val === 'all' ? null : val, null);
                  }}
                  className="appearance-none bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-xl pl-8 pr-8 py-1.5 text-xs font-semibold text-light-text-main dark:text-text-main focus:outline-none focus:border-primary cursor-pointer max-w-[230px]"
                >
                  <option value="all">Todas as Bases ({contexto?.bases?.length || 0})</option>
                  {Array.from(new Map((contexto?.bases || []).map((b) => [b.ctCodigo, b])).values()).map((b) => (
                    <option key={b.ctCodigo} value={b.ctCodigo}>
                      {b.ctCodigo} — {toTitleCase(b.nomeBase)}
                    </option>
                  ))}
                </select>
                <ChevronDown
                  size={14}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-muted pointer-events-none"
                />
              </div>
            )}

            {isAuditMode && onChangeAuditSupervisor && (
              <button
                type="button"
                onClick={() => {
                  resetScope();
                  onChangeAuditSupervisor('all');
                }}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50 hover:text-primary transition-all cursor-pointer"
              >
                <ArrowLeft size={14} />
                <span>Voltar à Visão Global</span>
              </button>
            )}
          </div>
        </BentoCard>
      )}

      {showPanelBar && semTecnicoResumo && semTecnicoResumo.totalGeral > 0 && onOpenSemTecnicoModal && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-bento p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start sm:items-center gap-3">
            <div className="p-2 rounded-xl bg-amber-500/20 text-amber-500 border border-amber-500/30 shrink-0">
              <UserX size={18} />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-xs sm:text-sm font-bold text-light-text-main dark:text-slate-100">
                  Atenção Moderação: Chamados Sem Técnico Atribuído
                </h3>
                <span className="px-2 py-0.5 text-[11px] font-black rounded-full bg-amber-500/20 text-amber-600 dark:text-amber-300 border border-amber-500/30">
                  {semTecnicoResumo.totalGeral} {semTecnicoResumo.totalGeral === 1 ? 'chamado' : 'chamados'}
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-slate-400 mt-0.5">
                Atendimentos sem identificação de técnico em {semTecnicoResumo.regioesQtd} regiões/bases operacionais.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onOpenSemTecnicoModal}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold rounded-xl bg-amber-500 hover:brightness-110 text-slate-950 transition-all cursor-pointer shrink-0 self-start sm:self-auto"
          >
            <span>Analisar por Região</span>
            <ArrowRight size={14} />
          </button>
        </div>
      )}

      {/* 1. CABEÇALHO UNIFICADO DA OPERAÇÃO (SOMENTE SEGMENTO + LISTA DE TÉCNICOS; BASES NO MENU DASHBOARD) */}
      <BentoCard className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 p-4 sm:p-5 shadow-xl relative z-30 overflow-visible">
        <div className="min-w-0">
          <div className="flex items-start sm:items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-primary/15 border border-primary/25 text-primary flex items-center justify-center shrink-0">
              <LayoutDashboard size={22} />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-lg sm:text-xl md:text-2xl font-black text-light-text-main dark:text-text-main tracking-tight leading-tight">
                  {activeBaseMeta
                    ? `${activeBaseMeta.ctCodigo} — ${toTitleCase(activeBaseMeta.nomeBase)}`
                    : 'Visão Geral da Operação'}
                </h1>
                {activeBaseMeta?.torreLabel && (
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-extrabold bg-primary/15 text-primary border border-primary/30">
                    {activeBaseMeta.torreLabel}
                  </span>
                )}
                {operacao?.isTeste && (
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-extrabold bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30">
                    <FlaskConical size={12} /> Sandbox
                  </span>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 mt-1">
                <p className="text-xs text-light-text-muted dark:text-text-muted font-medium">
                  {isAuditMode
                    ? `Supervisor • ${auditSupervisorName ? toTitleCase(auditSupervisorName) : `Supervisor #${auditSupervisorId}`}`
                    : moderadorPanelMode
                      ? 'Todas as Operações • Consolidado Geral'
                      : `Supervisor • ${user?.nomeCompleto ? toTitleCase(user.nomeCompleto) : 'Gestão de Campo'}`}
                </p>
                {selectedCidade && (
                  <button
                    type="button"
                    onClick={() => setSelectedCidade(null)}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-primary/10 text-primary hover:bg-primary/20 transition-colors cursor-pointer"
                  >
                    <span>Cidade: {toTitleCase(selectedCidade)}</span>
                    <X size={11} />
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Controles à direita: Segmento | Lista de Técnicos | Atualizar */}
        <div className="flex flex-col sm:flex-row sm:flex-wrap items-stretch sm:items-end gap-2.5 w-full xl:w-auto">
          <div>
            <label className="block text-[10px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider mb-1 ml-0.5">
              Segmento
            </label>
            <div className="h-[2.35rem] flex items-center">
              <SegmentoFilterPill value={selectedSegmento} onChange={setSelectedSegmento} />
            </div>
          </div>

          <div className="w-full sm:w-80 relative" ref={searchContainerRef}>
            <label className="block text-[10px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider mb-1 ml-0.5">
              Lista de Técnicos ({tecnicosVisiveis.length})
            </label>
            <div className="relative">
              <Users
                size={14}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-primary pointer-events-none"
              />
              <input
                type="text"
                placeholder={
                  selectedTecnicoIdentifier === 'all'
                    ? 'Todos os Técnicos (Toda a Operação)'
                    : 'Buscar técnico por nome ou matrícula...'
                }
                value={searchTecnicoQuery}
                onFocus={() => setIsSearchOpen(true)}
                onClick={() => setIsSearchOpen(true)}
                onChange={(e) => {
                  setSearchTecnicoQuery(e.target.value);
                  setIsSearchOpen(true);
                  if (!e.target.value.trim()) {
                    setSelectedTecnicoIdentifier('all');
                  }
                }}
                className="w-full bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs font-semibold rounded-xl py-2 pl-9 pr-12 focus:border-primary outline-none transition-all placeholder:text-light-text-main dark:placeholder:text-text-main/90"
              />
              <div className="absolute right-2.5 top-1/2 -translate-y-1/2 flex items-center gap-1">
                {(searchTecnicoQuery || selectedTecnicoIdentifier !== 'all') && (
                  <button
                    type="button"
                    onClick={handleResetTecnico}
                    className="p-0.5 text-light-text-muted hover:text-rose-500 transition-colors cursor-pointer"
                    aria-label="Voltar para toda a operação"
                    title="Voltar para toda a operação"
                  >
                    <X size={14} />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setIsSearchOpen((prev) => !prev)}
                  className="p-0.5 text-light-text-muted dark:text-text-muted hover:text-primary transition-colors cursor-pointer"
                  aria-label="Abrir lista de técnicos"
                >
                  <ChevronDown
                    size={14}
                    className={`transition-transform duration-150 ${isSearchOpen ? 'rotate-180 text-primary' : ''}`}
                  />
                </button>
              </div>
            </div>

            {isSearchOpen && (
              <div className="absolute left-0 right-0 mt-1.5 max-h-64 overflow-y-auto scrollbar-subtle rounded-xl bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border shadow-2xl z-50 p-1">
                <button
                  type="button"
                  onClick={handleResetTecnico}
                  className={`w-full text-left px-3 py-2 rounded-lg text-xs font-bold transition-colors cursor-pointer flex items-center justify-between gap-2 ${
                    selectedTecnicoIdentifier === 'all'
                      ? 'bg-primary/15 text-primary'
                      : 'text-primary hover:bg-primary/10'
                  }`}
                >
                  <span>Todos os Técnicos (Toda a Operação)</span>
                  <span className="text-[10px] font-extrabold opacity-80">
                    {tecnicosVisiveis.length}
                  </span>
                </button>
                <div className="my-1 border-t border-light-border/70 dark:border-border/70" />
                {filteredTecnicosSearch.length === 0 ? (
                  <div className="px-3 py-3 text-center text-xs text-light-text-muted dark:text-text-muted flex items-center justify-center gap-1.5">
                    <Search size={13} />
                    <span>Nenhum técnico encontrado.</span>
                  </div>
                ) : (
                  filteredTecnicosSearch.map((t) => {
                    const isItemSelected =
                      selectedTecnicoIdentifier !== 'all' &&
                      ((t.matricula && String(t.matricula) === String(selectedTecnicoIdentifier)) ||
                        String(t.idTecnico) === String(selectedTecnicoIdentifier));
                    return (
                      <button
                        key={t.idTecnico || t.matricula}
                        type="button"
                        onClick={() => handleSelectTecnico(t)}
                        className={`w-full text-left px-3 py-2 rounded-lg text-xs transition-colors flex items-center justify-between gap-2 cursor-pointer ${
                          isItemSelected
                            ? 'bg-primary/15 text-primary font-bold'
                            : 'hover:bg-light-surface-hover dark:hover:bg-surface-hover'
                        }`}
                      >
                        <span className="font-semibold text-light-text-main dark:text-text-main truncate">
                          {toTitleCase(t.nomeCompleto)}
                        </span>
                        <span className="text-[10px] font-mono text-light-text-muted dark:text-text-muted shrink-0">
                          {t.matricula}
                        </span>
                      </button>
                    );
                  })
                )}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => carregarDados(true)}
            disabled={refreshing}
            className="h-[2.35rem] px-3.5 rounded-xl bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary hover:text-primary text-xs font-bold flex items-center justify-center gap-1.5 transition-all cursor-pointer disabled:opacity-60"
            title="Atualizar dados operacionais"
          >
            <RefreshCw size={14} className={refreshing ? 'animate-spin text-primary' : ''} />
            <span className="hidden sm:inline">Atualizar</span>
          </button>
        </div>
      </BentoCard>

      {/* 2. DRILLDOWN INDIVIDUAL DE TÉCNICO OU VISÃO BI COMPLETA DA OPERAÇÃO */}
      {selectedTecnicoIdentifier !== 'all' && metricas && displayMetricas ? (
        <div className="space-y-4">
          <BentoCard className="p-3.5 sm:p-4 flex flex-wrap items-center justify-between gap-3 border border-primary/30 bg-primary/5">
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={handleResetTecnico}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-xs font-bold text-light-text-main dark:text-text-main hover:border-primary hover:text-primary transition-colors cursor-pointer"
              >
                <ArrowLeft size={14} />
                <span>Voltar para Visão Operacional BI</span>
              </button>
              <div className="text-xs">
                <span className="font-extrabold text-light-text-main dark:text-text-main">
                  {selectedTecnicoObj?.nomeCompleto ? toTitleCase(selectedTecnicoObj.nomeCompleto) : ''}
                </span>
                <span className="ml-2 text-light-text-muted dark:text-text-muted font-mono">
                  {selectedTecnicoObj?.matricula}
                </span>
              </div>
            </div>
          </BentoCard>

          <TecnicoMetricsUI
            metricas={metricas}
            displayMetricas={displayMetricas}
            selectedMonth={selectedMonth}
            setSelectedMonth={setSelectedMonth}
            selectedSegmento={selectedSegmento}
            setSelectedSegmento={setSelectedSegmento}
          />
        </div>
      ) : (
        <>
          {/* Faixa Rápida de Indicadores Consolidados da Operação */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <BentoCard className="p-3.5 sm:p-4 border border-light-borderStrong/80 dark:border-border">
              <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                <span>Volume Chamados</span>
                <Activity size={14} className="text-primary" />
              </div>
              <p className="text-2xl font-black text-light-text-main dark:text-text-main tabular-nums mt-1.5">
                {totalResumo.total.toLocaleString('pt-BR')}
              </p>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5 tabular-nums">
                {totalResumo.dentro.toLocaleString('pt-BR')} dentro •{' '}
                <span className="text-rose-500 font-semibold">
                  {totalResumo.fora.toLocaleString('pt-BR')} fora
                </span>
              </p>
            </BentoCard>

            <BentoCard className="p-3.5 sm:p-4 border border-light-borderStrong/80 dark:border-border">
              <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                <span>SLA Geral Operação</span>
                <CheckCircle2 size={14} className="text-emerald-500" />
              </div>
              <p className="text-2xl font-black text-primary tabular-nums mt-1.5">
                {totalResumo.slaPct.toFixed(2).replace('.', ',')}%
              </p>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5">
                Segmento: <span className="font-bold">{selectedSegmento}</span>
              </p>
            </BentoCard>

            <BentoCard className="p-3.5 sm:p-4 border border-light-borderStrong/80 dark:border-border">
              <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                <span>Perdas por Pedido de Peça</span>
                <AlertTriangle size={14} className="text-amber-500" />
              </div>
              <p className="text-2xl font-black text-light-text-main dark:text-text-main tabular-nums mt-1.5">
                {totalResumo.qtdePp.toLocaleString('pt-BR')}
              </p>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5 tabular-nums">
                {totalResumo.pctPp.toFixed(2).replace('.', ',')}% sobre o volume total
              </p>
            </BentoCard>

            <BentoCard className="p-3.5 sm:p-4 border border-light-borderStrong/80 dark:border-border">
              <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                <span>Perdas por Performance</span>
                <AlertTriangle size={14} className="text-rose-500" />
              </div>
              <p className="text-2xl font-black text-rose-500 tabular-nums mt-1.5">
                {totalResumo.qtdePerformance.toLocaleString('pt-BR')}
              </p>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5 tabular-nums">
                {totalResumo.pctPerformance.toFixed(2).replace('.', ',')}% +{' '}
                {totalResumo.qtdeTransferencia} transf.
              </p>
            </BentoCard>
          </div>

          {/* Bloco 1: Matriz SLA por Base / Torre / Cidade */}
          <SupervisorSlaMatrixTable
            rows={operacao?.tabela || []}
            total={totalResumo}
            isSingleBaseMode={Boolean(selectedBase)}
            isTeste={Boolean(operacao?.isTeste)}
            selectedCidade={selectedCidade}
            onSelectBase={(ct) => setSelectedBase(ct)}
            onSelectCidade={(cid) => setSelectedCidade(cid)}
          />

          {/* Bloco 2: 3 Gráficos BI (Acumulado Diário + 2 Donuts PP/Performance) */}
          <SupervisorBiCharts
            serieAcumuladaDiaria={operacao?.serieAcumuladaDiaria || []}
            perdasPorPp={operacao?.perdasPorPp || { total: 0, itens: [] }}
            perdasPorPerformance={operacao?.perdasPorPerformance || { total: 0, itens: [] }}
          />

          {/* Bloco 3: Ranking Técnico Filtrado pelo Escopo da Operação */}
          <AdminRankingTable
            tecnicosVisiveis={tecnicosVisiveis}
            rankingOriginal={rankingOriginal}
            basesDisponiveis={(contexto?.bases || []).map((b) => ({
              ctCodigo: b.ctCodigo,
              nomeAtp: b.nomeBase,
            }))}
            supervisoresDisponiveis={moderadorPanelMode && !isAuditMode ? auditSupervisoresList : undefined}
            isModerador={Boolean(moderadorPanelMode && !isAuditMode && showSupervisorSelector)}
            selectedSupervisor="all"
            onSelectSupervisor={
              moderadorPanelMode && !isAuditMode && onChangeAuditSupervisor
                ? onChangeAuditSupervisor
                : undefined
            }
            selectedEquipe={selectedBase || 'all'}
            onSelectEquipe={(eq) => setSelectedBase(eq === 'all' ? null : eq)}
            onSelectTecnico={handleSelectTecnico}
            hideBaseFilter={true}
          />
        </>
      )}

      {/* Modais de Detalhamento quando um Técnico Real está selecionado */}
      {selectedTecnicoIdentifier !== 'all' && metricas && displayMetricas && numericTecnicoId > 0 && (
        <>
          <ModalDetalhesPontuacao
            isOpen={isDetailsModalOpen}
            onClose={() => setIsDetailsModalOpen(false)}
            metricas={displayMetricas}
          />
          <ModalExplicacaoSla
            isOpen={isSlaExplicacaoModalOpen}
            onClose={() => setIsSlaExplicacaoModalOpen(false)}
          />
          <ModalChamadosSlaPerdidos
            isOpen={isSlaModalOpen}
            onClose={() => setIsSlaModalOpen(false)}
            tecnicoId={numericTecnicoId}
            tecnicoNome={selectedTecnicoObj?.nomeCompleto || 'Técnico'}
            selectedMonth={selectedMonth}
            percentualSla={displayMetricas?.percentualSla || 0}
            pontosSla={displayMetricas?.pontosSla || 0}
            initialTipo="individual"
            equipe={selectedBase || undefined}
            idSupervisor={contexto?.idSupervisor || undefined}
          />
          <ModalHistoricoChamados
            isOpen={isHistoricoModalOpen}
            onClose={() => setIsHistoricoModalOpen(false)}
            tecnicoId={numericTecnicoId}
            initialDate=""
            mesAno={selectedMonth}
            campanhaId={selectedCampanha?.idCampanha}
            equipe={selectedBase || undefined}
            idSupervisor={contexto?.idSupervisor || undefined}
            segmento={selectedSegmento !== 'Total' ? selectedSegmento : undefined}
          />
          <ModalChamadosPerdas
            isOpen={isPerdasModalOpen}
            onClose={() => setIsPerdasModalOpen(false)}
            tecnicoId={numericTecnicoId}
            tecnicoNome={selectedTecnicoObj?.nomeCompleto || 'Técnico'}
            selectedMonth={selectedMonth}
            percentualPerdidos={displayMetricas?.percentualPerdidos || 0}
            pontosPerdidos={displayMetricas?.pontosPerdidos || 0}
            equipe={selectedBase || selectedTecnicoObj?.localEquipe || undefined}
          />
          <ModalChamadosReincidentes
            isOpen={isReincidentesModalOpen}
            onClose={() => setIsReincidentesModalOpen(false)}
            tecnicoId={numericTecnicoId}
            tecnicoNome={selectedTecnicoObj?.nomeCompleto || 'Técnico'}
            selectedMonth={selectedMonth}
            percentualReincidencia={displayMetricas?.percentualReincidencia || 0}
            pontosReincidencia={displayMetricas?.pontosReincidencia || 0}
            equipe={selectedBase || undefined}
            idSupervisor={contexto?.idSupervisor || undefined}
            mode="individual"
          />
          <ModalChamadosPecas
            isOpen={isPecasModalOpen}
            onClose={() => setIsPecasModalOpen(false)}
            tecnicoId={numericTecnicoId}
            tecnicoNome={selectedTecnicoObj?.nomeCompleto || 'Técnico'}
            selectedMonth={selectedMonth}
            percentualConsumo={displayMetricas?.percentualEficienciaPecas || 0}
            pontosPecas={displayMetricas?.pontosPecas ?? undefined}
            equipe={selectedBase || undefined}
            idSupervisor={contexto?.idSupervisor || undefined}
            segmento={selectedSegmento}
          />
        </>
      )}
    </div>
  );
}
