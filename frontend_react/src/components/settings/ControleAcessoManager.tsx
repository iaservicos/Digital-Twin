import React, { useState, useEffect, useRef, useCallback } from 'react';
import { api } from '../../services/api';
import { useAuthStore } from '../../store/authStore';
import {
  Users,
  Activity,
  Clock,
  ShieldCheck,
  Search,
  RefreshCw,
  Laptop,
  Smartphone,
  Tablet,
  ChevronLeft,
  ChevronRight,
  Loader2,
  AlertTriangle,
  ChevronDown,
  FileText,
  SlidersHorizontal,
  RotateCcw,
  X,
} from 'lucide-react';
import { BentoCard } from '../ui/BentoCard';
import { Button } from '../ui/Button';
import ModalRelatorioAcessosTecnicos from './ModalRelatorioAcessosTecnicos';

interface SessaoItem {
  idSessao: string;
  matricula: string;
  nomeCompleto: string;
  cargo: string;
  role: string;
  ipAddress: string;
  dispositivo: string;
  navegador: string;
  loginAt: string | null;
  ultimoPingAt: string | null;
  logoutAt: string | null;
  duracaoSegundos: number;
  status: string;
  statusRaw: string;
}

interface AuditoriaResponse {
  kpis: {
    usuariosOnlineAgora: number;
    totalAcessos: number;
    usuariosUnicos: number;
    tempoMedioSegundos: number;
  };
  cargosDisponiveis?: string[];
  pagination: {
    page: number;
    pageSize: number;
    totalItems: number;
    totalPages: number;
  };
  sessoes: SessaoItem[];
}

type PeriodoFiltro = 'HOJE' | '7DIAS' | 'MES' | 'TODOS' | 'CUSTOM';

const formatLocalYMD = (d: Date): string => {
  const yyyy = d.getFullYear();
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
};

const PERIODO_OPTIONS: { value: PeriodoFiltro; label: string }[] = [
  { value: 'HOJE', label: 'Hoje' },
  { value: '7DIAS', label: '7 Dias' },
  { value: 'MES', label: 'Mês' },
  { value: 'TODOS', label: 'Todos' },
  { value: 'CUSTOM', label: 'Personalizado' },
];

const STATUS_OPTIONS = [
  { value: 'TODOS', label: 'Todos os Status', dot: 'bg-primary' },
  { value: 'ONLINE', label: 'Apenas Online', dot: 'bg-emerald-500' },
  { value: 'ENCERRADA', label: 'Finalizadas', dot: 'bg-slate-400' },
  { value: 'EXPIRADA', label: 'Expiradas / Inativas', dot: 'bg-amber-500' },
];

const PERFIL_OPTIONS = [
  { value: 'TODOS', label: 'Todos os Perfis' },
  { value: 'PADRAO', label: 'Técnico (PADRAO)' },
  { value: 'ADMINISTRADOR', label: 'Supervisor / Admin (ADMINISTRADOR)' },
  { value: 'MODERADOR', label: 'Moderador (MODERADOR)' },
];

export default function ControleAcessoManager() {
  const { user } = useAuthStore();
  const isModerador =
    ['MODERADOR', 'ROLE_MODERADOR'].includes((user?.role || '').toUpperCase()) ||
    user?.cargo === 'Moderador';

  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<AuditoriaResponse | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFiltro, setStatusFiltro] = useState('TODOS');
  const [perfilFiltro, setPerfilFiltro] = useState('TODOS');
  const [cargoFiltro, setCargoFiltro] = useState('TODOS');
  const [periodoFiltro, setPeriodoFiltro] = useState<PeriodoFiltro>('HOJE');
  const [dataInicioCustom, setDataInicioCustom] = useState<string>(() => formatLocalYMD(new Date()));
  const [dataFimCustom, setDataFimCustom] = useState<string>(() => formatLocalYMD(new Date()));

  const [isActionsMenuOpen, setIsActionsMenuOpen] = useState(false);
  const [isFiltersOpen, setIsFiltersOpen] = useState(false);
  const [isRelatorioAcessosOpen, setIsRelatorioAcessosOpen] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);

  const actionsBtnRef = useRef<HTMLButtonElement | null>(null);
  const lastSearchRef = useRef<string>('');
  const PAGE_SIZE = 15;

  useEffect(() => {
    if (!isActionsMenuOpen && !isFiltersOpen) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsActionsMenuOpen(false);
        setIsFiltersOpen(false);
      }
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [isActionsMenuOpen, isFiltersOpen]);

  const computePeriodRange = useCallback((): { dataInicio?: string; dataFim?: string } => {
    const hoje = new Date();
    const hojeYmd = formatLocalYMD(hoje);

    if (periodoFiltro === 'HOJE') {
      return { dataInicio: hojeYmd, dataFim: hojeYmd };
    }
    if (periodoFiltro === '7DIAS') {
      const d7 = new Date(hoje);
      d7.setDate(d7.getDate() - 6);
      return { dataInicio: formatLocalYMD(d7), dataFim: hojeYmd };
    }
    if (periodoFiltro === 'MES') {
      const primeiroDia = new Date(hoje.getFullYear(), hoje.getMonth(), 1);
      return { dataInicio: formatLocalYMD(primeiroDia), dataFim: hojeYmd };
    }
    if (periodoFiltro === 'CUSTOM') {
      return {
        dataInicio: dataInicioCustom || undefined,
        dataFim: dataFimCustom || undefined,
      };
    }
    return {};
  }, [periodoFiltro, dataInicioCustom, dataFimCustom]);

  const fetchAuditoria = useCallback(async () => {
    if (!isModerador) return;
    try {
      setLoading(true);
      const { dataInicio, dataFim } = computePeriodRange();
      const params: Record<string, any> = {
        page: currentPage,
        pageSize: PAGE_SIZE,
        statusFiltro: statusFiltro !== 'TODOS' ? statusFiltro : undefined,
        perfilFiltro: perfilFiltro !== 'TODOS' ? perfilFiltro : undefined,
        cargoFiltro: cargoFiltro !== 'TODOS' ? cargoFiltro : undefined,
        busca: searchTerm.trim() || undefined,
        dataInicio,
        dataFim,
      };
      const response = await api.get('/auditoria/sessoes', { params });
      setData(response.data);
    } catch (err) {
      console.error('Erro ao buscar auditoria de sessões:', err);
    } finally {
      setLoading(false);
    }
  }, [isModerador, currentPage, statusFiltro, perfilFiltro, cargoFiltro, searchTerm, computePeriodRange]);

  useEffect(() => {
    if (!isModerador) return;
    const searchChanged = lastSearchRef.current !== searchTerm;
    lastSearchRef.current = searchTerm;
    const delay = searchChanged ? 300 : 0;
    const timer = setTimeout(() => {
      fetchAuditoria();
    }, delay);
    return () => clearTimeout(timer);
  }, [isModerador, fetchAuditoria, searchTerm]);

  const handleResetFilters = () => {
    const today = formatLocalYMD(new Date());
    setPeriodoFiltro('HOJE');
    setStatusFiltro('TODOS');
    setPerfilFiltro('TODOS');
    setCargoFiltro('TODOS');
    setDataInicioCustom(today);
    setDataFimCustom(today);
    setSearchTerm('');
    setCurrentPage(1);
    setIsFiltersOpen(false);
  };

  const formatSeconds = (totalSec: number) => {
    if (!totalSec || totalSec <= 0) return '0s';
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = totalSec % 60;
    if (h > 0) return `${h}h ${m}m`;
    if (m > 0) return `${m}m ${s}s`;
    return `${s}s`;
  };

  const formatDateTimeBR = (isoStr?: string | null) => {
    if (!isoStr) return '-';
    try {
      const d = new Date(isoStr);
      return d.toLocaleString('pt-BR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
    } catch {
      return isoStr;
    }
  };

  if (!isModerador) {
    return (
      <BentoCard className="p-8 text-center space-y-4">
        <div className="w-12 h-12 rounded-2xl bg-amber-500/10 text-amber-600 dark:text-amber-400 flex items-center justify-center mx-auto border border-amber-500/20">
          <AlertTriangle size={24} />
        </div>
        <h3 className="text-base font-bold text-light-text-main dark:text-text-main">Acesso Restrito</h3>
        <p className="text-xs text-light-text-muted dark:text-text-muted max-w-md mx-auto">
          O painel de auditoria e controle de acessos é reservado exclusivamente para o perfil de Moderador do sistema.
        </p>
      </BentoCard>
    );
  }

  const kpis = data?.kpis || {
    usuariosOnlineAgora: 0,
    totalAcessos: 0,
    usuariosUnicos: 0,
    tempoMedioSegundos: 0,
  };

  const totalPages = data?.pagination?.totalPages || 1;
  const activeFiltersCount =
    (periodoFiltro !== 'HOJE' ? 1 : 0) +
    (statusFiltro !== 'TODOS' ? 1 : 0) +
    (perfilFiltro !== 'TODOS' ? 1 : 0) +
    (cargoFiltro !== 'TODOS' ? 1 : 0);
  const hasCustomFilters = activeFiltersCount > 0 || searchTerm.trim() !== '';

  const periodoChipLabel =
    PERIODO_OPTIONS.find((p) => p.value === periodoFiltro)?.label || 'Hoje';
  const statusChipLabel =
    statusFiltro === 'TODOS'
      ? null
      : STATUS_OPTIONS.find((s) => s.value === statusFiltro)?.label || statusFiltro;
  const perfilChipLabel =
    perfilFiltro === 'TODOS'
      ? null
      : PERFIL_OPTIONS.find((p) => p.value === perfilFiltro)?.label.split(' ')[0] || perfilFiltro;
  const cargoChipLabel = cargoFiltro === 'TODOS' ? null : cargoFiltro;

  return (
    <div className="space-y-6">
      {/* 4 BENTO CARDS DE MÉTRICAS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: Online Agora */}
        <BentoCard className="p-5 flex items-center gap-4 border-emerald-500/20 bg-emerald-500/5">
          <div className="relative p-3 rounded-2xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 shrink-0">
            <span className="absolute -top-1 -right-1 flex h-3 w-3">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
            </span>
            <Activity size={22} />
          </div>
          <div>
            <span className="text-[11px] font-bold text-emerald-700 dark:text-emerald-400 uppercase tracking-wider">
              Online Agora
            </span>
            <div className="text-2xl font-black text-light-text-main dark:text-text-main mt-0.5 tracking-tight">
              {kpis.usuariosOnlineAgora}
            </div>
            <p className="text-[10px] text-light-text-muted dark:text-text-muted">
              Usuários ativos em tempo real
            </p>
          </div>
        </BentoCard>

        {/* Card 2: Acessos no Período (dinâmico conforme filtro) */}
        <BentoCard className="p-5 flex items-center gap-4">
          <div className="p-3 rounded-2xl bg-primary/10 text-primary border border-primary/20 shrink-0">
            <Users size={22} />
          </div>
          <div>
            <span className="text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider">
              Acessos no Período
            </span>
            <div className="text-2xl font-black text-light-text-main dark:text-text-main mt-0.5 tracking-tight">
              {kpis.totalAcessos}
            </div>
            <p className="text-[10px] text-light-text-muted dark:text-text-muted">
              Sessões no recorte ({periodoChipLabel})
            </p>
          </div>
        </BentoCard>

        {/* Card 3: Tempo Médio Conectado (dinâmico conforme filtro) */}
        <BentoCard className="p-5 flex items-center gap-4">
          <div className="p-3 rounded-2xl bg-sky-500/10 text-sky-600 dark:text-sky-400 border border-sky-500/20 shrink-0">
            <Clock size={22} />
          </div>
          <div>
            <span className="text-[11px] font-bold text-sky-700 dark:text-sky-400 uppercase tracking-wider">
              Tempo Médio Conectado
            </span>
            <div className="text-2xl font-black text-light-text-main dark:text-text-main mt-0.5 tracking-tight">
              {formatSeconds(kpis.tempoMedioSegundos)}
            </div>
            <p className="text-[10px] text-light-text-muted dark:text-text-muted">
              Média no recorte selecionado
            </p>
          </div>
        </BentoCard>

        {/* Card 4: Colaboradores Distintos (dinâmico conforme filtro, sem roxo) */}
        <BentoCard className="p-5 flex items-center gap-4">
          <div className="p-3 rounded-2xl bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20 shrink-0">
            <ShieldCheck size={22} />
          </div>
          <div>
            <span className="text-[11px] font-bold text-amber-700 dark:text-amber-400 uppercase tracking-wider">
              Colaboradores Distintos
            </span>
            <div className="text-2xl font-black text-light-text-main dark:text-text-main mt-0.5 tracking-tight">
              {kpis.usuariosUnicos}
            </div>
            <p className="text-[10px] text-light-text-muted dark:text-text-muted">
              Usuários únicos no recorte
            </p>
          </div>
        </BentoCard>
      </div>

      {/* PAINEL PRINCIPAL DE CONTROLE E TABELA */}
      <BentoCard className="p-6 space-y-5">
        {/* Cabeçalho: Apenas título "Controle de acessos" + botão dropdown único "Ações" */}
        <div className="flex items-center justify-between gap-4 pb-4 border-b border-light-border dark:border-border">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-primary/10 border border-primary/20 rounded-xl text-primary shrink-0">
              <ShieldCheck size={22} />
            </div>
            <h3 className="text-lg font-bold text-light-text-main dark:text-text-main tracking-tight">
              Controle de acessos
            </h3>
          </div>

          <div className="relative shrink-0">
            {isActionsMenuOpen && (
              <div
                className="fixed inset-0 z-40"
                onClick={() => setIsActionsMenuOpen(false)}
              />
            )}
            <button
              ref={actionsBtnRef}
              type="button"
              aria-haspopup="menu"
              aria-expanded={isActionsMenuOpen}
              onClick={() => setIsActionsMenuOpen((prev) => !prev)}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-primary text-slate-950 hover:brightness-105 transition-all cursor-pointer shadow-md shadow-primary/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
            >
              <span>Ações</span>
              <ChevronDown
                size={15}
                className={`transition-transform duration-200 ${isActionsMenuOpen ? 'rotate-180' : ''}`}
              />
            </button>

            {isActionsMenuOpen && (
              <div
                role="menu"
                aria-label="Ações de controle de acessos"
                className="absolute right-0 mt-2 z-50 w-52 bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-2xl p-1.5 shadow-2xl animate-in zoom-in-95 slide-in-from-top-2 duration-150 space-y-1"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setIsActionsMenuOpen(false);
                    setIsRelatorioAcessosOpen(true);
                  }}
                  className="w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-left text-xs font-semibold text-light-text-main dark:text-text-main hover:bg-primary/15 hover:text-primary transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                >
                  <FileText size={15} className="text-primary shrink-0" />
                  <span>Relatório de acessos</span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  disabled={loading}
                  onClick={() => {
                    setIsActionsMenuOpen(false);
                    fetchAuditoria();
                  }}
                  className="w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-left text-xs font-semibold text-light-text-main dark:text-text-main hover:bg-primary/15 hover:text-primary transition-colors cursor-pointer disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                >
                  <RefreshCw size={15} className={`text-primary shrink-0 ${loading ? 'animate-spin' : ''}`} />
                  <span>Atualizar sessões</span>
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Barra Compacta de Busca + Popover de Filtros */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[220px]">
            <Search
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none"
              size={15}
            />
            <input
              type="text"
              aria-label="Buscar colaborador por nome, matrícula ou cargo"
              placeholder="Buscar colaborador por nome, matrícula ou cargo..."
              className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs font-semibold rounded-full pl-10 pr-4 py-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 transition-all placeholder:text-light-text-muted dark:placeholder:text-text-muted"
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
            />
          </div>

          <div className="relative shrink-0">
            {isFiltersOpen && (
              <div
                className="fixed inset-0 z-40"
                onClick={() => setIsFiltersOpen(false)}
              />
            )}
            <button
              type="button"
              aria-expanded={isFiltersOpen}
              onClick={() => setIsFiltersOpen((prev) => !prev)}
              className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-xs font-bold border transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                isFiltersOpen || activeFiltersCount > 0
                  ? 'border-primary/60 bg-primary/15 text-light-text-main dark:text-text-main'
                  : 'border-light-borderStrong dark:border-border bg-light-surface-elevated dark:bg-surface-elevated text-light-text-main dark:text-text-main hover:border-primary/50'
              }`}
            >
              <SlidersHorizontal size={14} className="text-primary shrink-0" />
              <span>Filtros</span>
              {activeFiltersCount > 0 && (
                <span className="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full bg-primary text-slate-950 text-[10px] font-black">
                  {activeFiltersCount}
                </span>
              )}
            </button>

            {isFiltersOpen && (
              <div className="absolute right-0 mt-2 z-50 w-80 sm:w-96 bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-2xl p-4 shadow-2xl space-y-4 animate-in zoom-in-95 slide-in-from-top-2 duration-150">
                <div className="flex items-center justify-between border-b border-light-border dark:border-border pb-2">
                  <span className="text-xs font-bold text-light-text-main dark:text-text-main">
                    Filtros de controle de acessos
                  </span>
                  <button
                    type="button"
                    onClick={() => setIsFiltersOpen(false)}
                    aria-label="Fechar filtros"
                    className="p-1 rounded-lg text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main cursor-pointer"
                  >
                    <X size={14} />
                  </button>
                </div>

                {/* Período */}
                <div className="space-y-2">
                  <span className="block text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                    Período
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {PERIODO_OPTIONS.map((opt) => {
                      const active = periodoFiltro === opt.value;
                      return (
                        <button
                          key={opt.value}
                          type="button"
                          onClick={() => {
                            setPeriodoFiltro(opt.value);
                            setCurrentPage(1);
                          }}
                          className={`px-3 py-1.5 rounded-full text-xs font-bold border transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                            active
                              ? 'bg-primary text-slate-950 border-primary'
                              : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50'
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>

                  {periodoFiltro === 'CUSTOM' && (
                    <div className="grid grid-cols-2 gap-2 pt-1">
                      <div className="space-y-1">
                        <label
                          htmlFor="acesso-data-inicio"
                          className="block text-[10px] font-semibold text-light-text-muted dark:text-text-muted"
                        >
                          De
                        </label>
                        <input
                          id="acesso-data-inicio"
                          type="date"
                          value={dataInicioCustom}
                          onChange={(e) => {
                            setDataInicioCustom(e.target.value);
                            setCurrentPage(1);
                          }}
                          className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-2.5 py-1.5 text-xs font-semibold text-light-text-main dark:text-text-main"
                        />
                      </div>
                      <div className="space-y-1">
                        <label
                          htmlFor="acesso-data-fim"
                          className="block text-[10px] font-semibold text-light-text-muted dark:text-text-muted"
                        >
                          Até
                        </label>
                        <input
                          id="acesso-data-fim"
                          type="date"
                          value={dataFimCustom}
                          onChange={(e) => {
                            setDataFimCustom(e.target.value);
                            setCurrentPage(1);
                          }}
                          className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-2.5 py-1.5 text-xs font-semibold text-light-text-main dark:text-text-main"
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* Perfil de Acesso */}
                <div className="space-y-1.5">
                  <label
                    htmlFor="acesso-perfil-select"
                    className="block text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted"
                  >
                    Perfil
                  </label>
                  <select
                    id="acesso-perfil-select"
                    value={perfilFiltro}
                    onChange={(e) => {
                      setPerfilFiltro(e.target.value);
                      setCurrentPage(1);
                    }}
                    className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-3 py-2 text-xs font-semibold text-light-text-main dark:text-text-main cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                  >
                    {PERFIL_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Cargo */}
                <div className="space-y-1.5">
                  <label
                    htmlFor="acesso-cargo-select"
                    className="block text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted"
                  >
                    Cargo
                  </label>
                  <select
                    id="acesso-cargo-select"
                    value={cargoFiltro}
                    onChange={(e) => {
                      setCargoFiltro(e.target.value);
                      setCurrentPage(1);
                    }}
                    className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-3 py-2 text-xs font-semibold text-light-text-main dark:text-text-main cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                  >
                    <option value="TODOS">Todos os Cargos</option>
                    {(data?.cargosDisponiveis || []).map((cargo) => (
                      <option key={cargo} value={cargo}>
                        {cargo}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Status da Sessão */}
                <div className="space-y-1.5">
                  <label
                    htmlFor="acesso-status-select"
                    className="block text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted"
                  >
                    Status da sessão
                  </label>
                  <select
                    id="acesso-status-select"
                    value={statusFiltro}
                    onChange={(e) => {
                      setStatusFiltro(e.target.value);
                      setCurrentPage(1);
                    }}
                    className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-3 py-2 text-xs font-semibold text-light-text-main dark:text-text-main cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                  >
                    {STATUS_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-light-border dark:border-border">
                  <button
                    type="button"
                    onClick={handleResetFilters}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-light-text-muted dark:text-text-muted hover:text-primary transition-colors cursor-pointer"
                  >
                    <RotateCcw size={13} />
                    <span>Restaurar padrão</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setIsFiltersOpen(false)}
                    className="px-3 py-1.5 rounded-lg bg-primary text-slate-950 text-xs font-bold cursor-pointer hover:brightness-105"
                  >
                    Aplicar
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Chip discreto do recorte ativo */}
          <span className="inline-flex items-center gap-1.5 px-3 py-2 rounded-full text-[11px] font-semibold bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-light-text-muted dark:text-text-muted shrink-0">
            <span>{periodoChipLabel}</span>
            {perfilChipLabel && (
              <>
                <span>•</span>
                <span>{perfilChipLabel}</span>
              </>
            )}
            {cargoChipLabel && (
              <>
                <span>•</span>
                <span>{cargoChipLabel}</span>
              </>
            )}
            {statusChipLabel && (
              <>
                <span>•</span>
                <span>{statusChipLabel}</span>
              </>
            )}
            <span>•</span>
            <strong className="text-light-text-main dark:text-text-main">
              {data?.pagination?.totalItems ?? 0} sessões
            </strong>
          </span>

          {hasCustomFilters && (
            <button
              type="button"
              onClick={handleResetFilters}
              className="flex items-center gap-1.5 px-3 py-2 rounded-full text-xs font-semibold border border-light-borderStrong dark:border-border bg-light-surface-elevated dark:bg-surface-elevated text-light-text-muted dark:text-text-muted hover:text-primary hover:border-primary/40 transition-colors cursor-pointer shrink-0"
              title="Restaurar filtros para o padrão (Hoje)"
            >
              <RotateCcw size={13} />
              <span>Limpar</span>
            </button>
          )}
        </div>

        {/* TABELA DE SESSÕES */}
        <div className="overflow-x-auto scrollbar-hide rounded-2xl border border-light-borderStrong dark:border-border">
          <table className="w-full text-left text-xs border-collapse min-w-[900px]">
            <thead className="bg-light-surface-elevated dark:bg-surface-elevated text-light-text-muted dark:text-text-muted text-[11px] uppercase font-semibold border-b border-light-border dark:border-border">
              <tr>
                <th className="px-4 py-3.5">Colaborador</th>
                <th className="px-4 py-3.5">Cargo / Perfil</th>
                <th className="px-4 py-3.5">Início do Acesso</th>
                <th className="px-4 py-3.5">Último Sinal / Saída</th>
                <th className="px-4 py-3.5 text-center">Tempo Conectado</th>
                <th className="px-4 py-3.5">Dispositivo & Rede</th>
                <th className="px-4 py-3.5 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-border dark:divide-border">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-6 py-12 text-center text-light-text-muted dark:text-text-muted">
                    <Loader2 className="animate-spin mx-auto mb-2 text-primary" size={24} />
                    Carregando sessões de acesso...
                  </td>
                </tr>
              ) : !data?.sessoes || data.sessoes.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-12 text-center text-light-text-muted dark:text-text-muted">
                    Nenhum registro de acesso encontrado para os filtros selecionados.
                  </td>
                </tr>
              ) : (
                data.sessoes.map((s) => {
                  const isOnline = s.status === 'Online';
                  const initials = s.nomeCompleto
                    .split(' ')
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join('')
                    .toUpperCase();

                  return (
                    <tr key={s.idSessao} className="hover:bg-primary/5 transition-colors">
                      {/* Colaborador */}
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-primary/15 text-primary flex items-center justify-center font-bold text-xs shrink-0 border border-primary/25">
                            {initials}
                          </div>
                          <div>
                            <div className="font-bold text-light-text-main dark:text-text-main flex items-center gap-1.5">
                              {s.nomeCompleto}
                            </div>
                            <span className="text-[10px] text-light-text-muted dark:text-text-muted font-mono">
                              Matrícula: {s.matricula}
                            </span>
                          </div>
                        </div>
                      </td>

                      {/* Cargo / Perfil */}
                      <td className="px-4 py-3">
                        <div className="font-medium text-light-text-secondary dark:text-text-secondary">
                          {s.cargo}
                        </div>
                        <span
                          className={`inline-block text-[9px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full mt-0.5 border ${
                            s.role === 'MODERADOR'
                              ? 'bg-amber-500/15 text-amber-700 dark:text-amber-400 border-amber-500/30'
                              : s.role === 'ADMINISTRADOR'
                              ? 'bg-sky-500/15 text-sky-700 dark:text-sky-400 border-sky-500/30'
                              : 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/30'
                          }`}
                        >
                          {s.role}
                        </span>
                      </td>

                      {/* Início */}
                      <td className="px-4 py-3 text-light-text-secondary dark:text-text-secondary font-mono text-[11px]">
                        {formatDateTimeBR(s.loginAt)}
                      </td>

                      {/* Fim / Último Sinal */}
                      <td className="px-4 py-3 text-light-text-secondary dark:text-text-secondary font-mono text-[11px]">
                        {s.logoutAt ? formatDateTimeBR(s.logoutAt) : formatDateTimeBR(s.ultimoPingAt)}
                      </td>

                      {/* Tempo Conectado */}
                      <td className="px-4 py-3 text-center">
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-mono font-bold bg-primary/10 text-primary border border-primary/20">
                          <Clock size={12} />
                          {formatSeconds(s.duracaoSegundos)}
                        </span>
                      </td>

                      {/* Dispositivo / Navegador / IP */}
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1.5 text-light-text-main dark:text-text-main font-medium">
                          {s.dispositivo === 'Mobile' ? (
                            <Smartphone size={14} className="text-primary" />
                          ) : s.dispositivo === 'Tablet' ? (
                            <Tablet size={14} className="text-primary" />
                          ) : (
                            <Laptop size={14} className="text-primary" />
                          )}
                          <span>{s.navegador}</span>
                        </div>
                        <span className="text-[10px] text-light-text-muted dark:text-text-muted font-mono block">
                          IP: {s.ipAddress}
                        </span>
                      </td>

                      {/* Status */}
                      <td className="px-4 py-3 text-center">
                        {isOnline ? (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border border-emerald-500/25">
                            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 dark:bg-emerald-400 animate-pulse" />
                            Online
                          </span>
                        ) : s.status === 'Finalizada' ? (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-light-surface-elevated dark:bg-surface-elevated text-light-text-muted dark:text-text-muted border border-light-borderStrong dark:border-border">
                            <span className="w-1.5 h-1.5 rounded-full bg-light-text-muted dark:bg-text-muted" />
                            Finalizada
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-700 dark:text-amber-400 border border-amber-500/25">
                            <span className="w-1.5 h-1.5 rounded-full bg-amber-500 dark:bg-amber-400" />
                            Inativa
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* PAGINAÇÃO */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-light-text-muted dark:text-text-muted">
              Página {currentPage} de {totalPages} ({data?.pagination?.totalItems || 0} registros)
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={currentPage <= 1 || loading}
                icon={<ChevronLeft size={16} />}
              >
                Anterior
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={currentPage >= totalPages || loading}
                icon={<ChevronRight size={16} />}
              >
                Próxima
              </Button>
            </div>
          </div>
        )}
      </BentoCard>

      <ModalRelatorioAcessosTecnicos
        isOpen={isRelatorioAcessosOpen}
        onClose={() => {
          setIsRelatorioAcessosOpen(false);
          setTimeout(() => actionsBtnRef.current?.focus(), 0);
        }}
      />
    </div>
  );
}
