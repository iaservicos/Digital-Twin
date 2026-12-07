import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Users,
  UserCheck,
  Clock,
  Activity,
  TrendingUp,
  TrendingDown,
  MapPin,
  Calendar,
  RefreshCw,
  ShieldCheck,
  Award,
  ArrowUpRight,
  ChevronDown,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  AreaChart,
  Area,
  Legend,
} from 'recharts';
import { api } from '../services/api';
import { BentoCard } from '../components/ui/BentoCard';
import { useThemeStore } from '../store/themeStore';
import { toTitleCase } from '../utils/stringFormatters';

type ModoPeriodo = 'campanha_atual' | 'campanha' | 'hoje' | '7dias' | 'mes' | 'custom';
type OrdemRegiao = 'sessoes' | 'unicos';

interface CampanhaItem {
  idCampanha: number;
  dataInicio: string;
  dataFim: string;
  ativa: boolean;
  duracaoMeses: number;
}

interface UfMetric {
  uf: string;
  totalSessoes: number;
  usuariosUnicos: number;
  totalTecnicos: number;
  taxaAdesao: number;
}

interface RegiaoMetric {
  regiao: string;
  totalSessoes: number;
  usuariosUnicos: number;
  tecnicosAcessaram: number;
  totalTecnicos: number;
  taxaAdesao: number;
  tempoTotalSegundos: number;
  ufs: UfMetric[];
}

interface SupervisorMetric {
  idSupervisor: number;
  matricula: string;
  nomeCompleto: string;
  tecnicosAcessaram: number;
  totalTecnicos: number;
  taxaAdesao: number;
  totalSessoes: number;
  tempoTotalSegundos: number;
  supervisorAcessou: boolean;
  supervisorSessoes: number;
}

interface ResumoAcessos {
  tecnicosAcessaram: number;
  totalTecnicos: number;
  taxaAdesaoTecnicos: number;
  supervisoresAcessaram: number;
  totalSupervisores: number;
  taxaAdesaoSupervisores: number;
  moderadoresAcessaram: number;
  totalSessoes: number;
  totalSessoesTecnicos: number;
  totalSessoesSupervisores: number;
  totalSessoesModeradores: number;
  tempoTotalSegundos: number;
  tempoTotalTecnicosSegundos: number;
  tempoTotalSupervisoresSegundos: number;
  tempoTotalModeradoresSegundos: number;
  tempoMedioSessaoSegundos: number;
  usuariosOnlineAgora?: number;
}

interface EvolucaoItem {
  data: string;
  totalSessoes: number;
  tecnicosUnicos: number;
  supervisoresUnicos: number;
}

interface DashboardAcessosResponse {
  periodo: {
    modo: string;
    label: string;
    dataInicio: string;
    dataFim: string;
    campanhaAtual: (ResumoAcessos & { idCampanha: number; dataInicio: string; dataFim: string }) | null;
    campanhasDisponiveis: CampanhaItem[];
  };
  resumo: ResumoAcessos;
  regioes: RegiaoMetric[];
  destaquesRegioes: {
    maiorPorSessoes: RegiaoMetric | null;
    menorPorSessoes: RegiaoMetric | null;
    maiorPorUnicos: RegiaoMetric | null;
    menorPorUnicos: RegiaoMetric | null;
  };
  supervisores: SupervisorMetric[];
  destaquesSupervisores: {
    maiorEngajamento: SupervisorMetric | null;
    menorEngajamento: SupervisorMetric | null;
  };
  evolucaoDiaria: EvolucaoItem[];
}

const formatDuration = (totalSeconds?: number): string => {
  const sec = Math.max(0, Math.round(totalSeconds || 0));
  if (sec === 0) return '0m';
  const hours = Math.floor(sec / 3600);
  const minutes = Math.floor((sec % 3600) / 60);
  const remSec = sec % 60;
  if (hours > 0) return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  if (minutes > 0) return remSec > 0 && minutes < 10 ? `${minutes}m ${remSec}s` : `${minutes}m`;
  return `${remSec}s`;
};

const formatDateBR = (iso?: string): string => {
  if (!iso) return '-';
  const parts = iso.slice(0, 10).split('-');
  if (parts.length !== 3) return iso;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
};

const formatShortDay = (iso?: string): string => {
  if (!iso) return '';
  const parts = iso.slice(0, 10).split('-');
  if (parts.length !== 3) return iso;
  return `${parts[2]}/${parts[1]}`;
};

const getLocalTodayISO = (): string => {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
};

export default function ModeratorAccessDashboardScreen() {
  const navigate = useNavigate();
  const { theme } = useThemeStore();
  const isDark = theme === 'dark';
  const gridStroke = isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(15, 23, 42, 0.08)';
  const axisTickColor = isDark ? '#94a3b8' : '#64748b';

  const [modoPeriodo, setModoPeriodo] = useState<ModoPeriodo>('campanha_atual');
  const [selectedCampanhaId, setSelectedCampanhaId] = useState<number | ''>('');
  const [dataInicio, setDataInicio] = useState<string>(getLocalTodayISO);
  const [dataFim, setDataFim] = useState<string>(getLocalTodayISO);
  const [incluirInativos, setIncluirInativos] = useState<boolean>(false);
  const [ordemRegiao, setOrdemRegiao] = useState<OrdemRegiao>('sessoes');
  const [expandedRegiao, setExpandedRegiao] = useState<string | null>(null);

  const [data, setData] = useState<DashboardAcessosResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string>('');

  const fetchDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const params: Record<string, any> = {
        modoPeriodo,
        incluirInativos,
      };
      if (modoPeriodo === 'campanha' && selectedCampanhaId) {
        params.idCampanha = selectedCampanhaId;
      }
      if (modoPeriodo === 'custom') {
        params.dataInicio = dataInicio;
        params.dataFim = dataFim;
      }
      const res = await api.get<DashboardAcessosResponse>('/auditoria/dashboard-acessos', { params });
      setData(res.data);
      if (!selectedCampanhaId && res.data?.periodo?.campanhaAtual?.idCampanha) {
        setSelectedCampanhaId(res.data.periodo.campanhaAtual.idCampanha);
      }
    } catch (err: any) {
      console.error('Erro ao carregar dashboard de acessos:', err);
      setError(err.response?.data?.detail || 'Não foi possível carregar as métricas de acesso.');
    } finally {
      setLoading(false);
    }
  }, [modoPeriodo, selectedCampanhaId, dataInicio, dataFim, incluirInativos]);

  useEffect(() => {
    if (modoPeriodo === 'custom' && (!dataInicio || !dataFim || dataInicio > dataFim)) {
      return;
    }
    fetchDashboard();
  }, [fetchDashboard, modoPeriodo, dataInicio, dataFim]);

  const regioesOrdenadas = useMemo(() => {
    const list = [...(data?.regioes || [])];
    if (ordemRegiao === 'unicos') {
      list.sort((a, b) => (b.usuariosUnicos - a.usuariosUnicos) || (b.totalSessoes - a.totalSessoes));
    } else {
      list.sort((a, b) => (b.totalSessoes - a.totalSessoes) || (b.usuariosUnicos - a.usuariosUnicos));
    }
    return list;
  }, [data?.regioes, ordemRegiao]);

  const resumo = data?.resumo;
  const campAtual = data?.periodo?.campanhaAtual;
  const isPeriodoDiferenteDaCampanhaAtual = Boolean(
    data && campAtual && (data.periodo.dataInicio !== campAtual.dataInicio || data.periodo.dataFim !== campAtual.dataFim)
  );

  const maiorRegSessoes = data?.destaquesRegioes?.maiorPorSessoes;
  const menorRegSessoes = data?.destaquesRegioes?.menorPorSessoes;
  const maiorRegUnicos = data?.destaquesRegioes?.maiorPorUnicos;
  const menorRegUnicos = data?.destaquesRegioes?.menorPorUnicos;
  const supMaior = data?.destaquesSupervisores?.maiorEngajamento;
  const supMenor = data?.destaquesSupervisores?.menorEngajamento;

  return (
    <div className="space-y-6 pb-8 animate-in fade-in duration-300">
      {/* HEADER + BARRA DE FILTROS */}
      <BentoCard className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-start sm:items-center gap-3.5">
            <div className="p-3 rounded-2xl bg-primary/10 text-primary border border-primary/20 shrink-0">
              <ShieldCheck size={24} />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-lg sm:text-xl font-black text-light-text-main dark:text-text-main tracking-tight">
                  Dashboard de Acessos ao Portal
                </h1>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  {resumo?.usuariosOnlineAgora ?? 0} online agora
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted mt-0.5">
                {data
                  ? `${data.periodo.label}: ${formatDateBR(data.periodo.dataInicio)} até ${formatDateBR(data.periodo.dataFim)}`
                  : 'Monitoramento consolidado de adesão por campanha, período, regiões e supervisões'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => navigate('/configuracoes?tab=ACESSO')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-light-borderStrong dark:border-border bg-light-surface-elevated dark:bg-surface-elevated text-light-text-main dark:text-text-main hover:border-primary/60 hover:text-primary transition-all cursor-pointer"
            >
              <span>Logs & Relatório</span>
              <ArrowUpRight size={14} />
            </button>
            <button
              type="button"
              onClick={fetchDashboard}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-primary text-slate-950 hover:brightness-105 transition-all cursor-pointer disabled:opacity-50 shadow-sm shadow-primary/20"
            >
              <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
              <span>Atualizar</span>
            </button>
          </div>
        </div>

        {/* Filtros de Campanha e Período */}
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3 pt-3 border-t border-light-border dark:border-border">
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                { id: 'campanha_atual', label: 'Campanha Atual' },
                { id: 'hoje', label: 'Hoje' },
                { id: '7dias', label: 'Últimos 7 dias' },
                { id: 'mes', label: 'Mês Atual' },
                { id: 'custom', label: 'Período Escolhido' },
              ] as { id: ModoPeriodo; label: string }[]
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setModoPeriodo(opt.id)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-all cursor-pointer ${
                  modoPeriodo === opt.id
                    ? 'bg-primary text-slate-950 border-primary shadow-sm shadow-primary/20'
                    : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-border dark:border-border text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:border-primary/40'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* Seletor de Campanha Específica */}
            <div className="relative">
              <select
                aria-label="Selecionar campanha"
                value={modoPeriodo === 'campanha' && selectedCampanhaId ? selectedCampanhaId : ''}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  if (val) {
                    setSelectedCampanhaId(val);
                    setModoPeriodo('campanha');
                  }
                }}
                className="appearance-none bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl pl-3 pr-8 py-1.5 text-xs font-semibold text-light-text-main dark:text-text-main focus:outline-none focus:border-primary cursor-pointer"
              >
                <option value="">Selecionar campanha...</option>
                {(data?.periodo?.campanhasDisponiveis || []).map((c) => (
                  <option key={c.idCampanha} value={c.idCampanha}>
                    Campanha #{c.idCampanha} ({formatDateBR(c.dataInicio)} - {formatDateBR(c.dataFim)})
                    {c.ativa ? ' • Atual' : ''}
                  </option>
                ))}
              </select>
              <ChevronDown
                size={14}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none"
              />
            </div>

            {modoPeriodo === 'custom' && (
              <div className="flex flex-wrap items-center gap-2">
                <div className="flex items-center gap-1.5 text-xs text-light-text-muted dark:text-text-muted">
                  <Calendar size={14} className="text-primary" />
                  <input
                    type="date"
                    value={dataInicio}
                    onChange={(e) => setDataInicio(e.target.value)}
                    className="bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-2.5 py-1.5 text-xs font-mono text-light-text-main dark:text-text-main focus:outline-none focus:border-primary"
                  />
                </div>
                <span className="text-xs text-light-text-muted dark:text-text-muted">até</span>
                <input
                  type="date"
                  value={dataFim}
                  onChange={(e) => setDataFim(e.target.value)}
                  className="bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-2.5 py-1.5 text-xs font-mono text-light-text-main dark:text-text-main focus:outline-none focus:border-primary"
                />
              </div>
            )}

            <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-light-border dark:border-border bg-light-surface-elevated dark:bg-surface-elevated text-xs font-semibold text-light-text-muted dark:text-text-muted cursor-pointer select-none">
              <input
                type="checkbox"
                checked={incluirInativos}
                onChange={(e) => setIncluirInativos(e.target.checked)}
                className="rounded accent-primary cursor-pointer"
              />
              <span>Incluir inativos</span>
            </label>
          </div>
        </div>
      </BentoCard>

      {error && (
        <BentoCard className="p-4 border-rose-500/30 bg-rose-500/10 flex items-center gap-3 text-xs text-rose-500 font-semibold">
          <AlertCircle size={18} className="shrink-0" />
          <span>{error}</span>
        </BentoCard>
      )}

      {loading && !data ? (
        <BentoCard className="p-16 text-center space-y-3">
          <Loader2 size={28} className="animate-spin mx-auto text-primary" />
          <p className="text-xs text-light-text-muted dark:text-text-muted font-medium">
            Consolidando métricas de acesso por campanha, região e supervisão...
          </p>
        </BentoCard>
      ) : (
        <>
          {/* LINHA 1: 4 KPI CARDS PRINCIPAIS */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {/* KPI 1: Técnicos que Acessaram */}
            <BentoCard className="p-5 space-y-3 border-emerald-500/20 bg-emerald-500/5">
              <div className="flex items-start justify-between gap-2">
                <div className="p-2.5 rounded-2xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                  <Users size={20} />
                </div>
                <span className="px-2.5 py-1 rounded-full text-[11px] font-black bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20">
                  {resumo?.taxaAdesaoTecnicos ?? 0}% adesão
                </span>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                  Técnicos que Acessaram
                </p>
                <div className="flex items-baseline gap-1.5 mt-1">
                  <span className="text-2xl font-black text-light-text-main dark:text-text-main">
                    {resumo?.tecnicosAcessaram ?? 0}
                  </span>
                  <span className="text-xs font-bold text-light-text-muted dark:text-text-muted">
                    / {resumo?.totalTecnicos ?? 0}
                  </span>
                </div>
                <div className="w-full h-1.5 bg-light-surface dark:bg-surface rounded-full overflow-hidden mt-2">
                  <div
                    className="h-full bg-emerald-500 rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, resumo?.taxaAdesaoTecnicos ?? 0)}%` }}
                  />
                </div>
                {campAtual && (
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-2">
                    {isPeriodoDiferenteDaCampanhaAtual ? (
                      <>
                        Na campanha atual:{' '}
                        <strong className="text-light-text-main dark:text-text-main">
                          {campAtual.tecnicosAcessaram}/{campAtual.totalTecnicos}
                        </strong>{' '}
                        ({campAtual.taxaAdesaoTecnicos}%)
                      </>
                    ) : (
                      <>Recorte referente à Campanha Atual (#{campAtual.idCampanha})</>
                    )}
                  </p>
                )}
              </div>
            </BentoCard>

            {/* KPI 2: Supervisores que Acessaram */}
            <BentoCard className="p-5 space-y-3 border-sky-500/20 bg-sky-500/5">
              <div className="flex items-start justify-between gap-2">
                <div className="p-2.5 rounded-2xl bg-sky-500/15 text-sky-600 dark:text-sky-400 border border-sky-500/20">
                  <UserCheck size={20} />
                </div>
                <span className="px-2.5 py-1 rounded-full text-[11px] font-black bg-sky-500/15 text-sky-700 dark:text-sky-300 border border-sky-500/20">
                  {resumo?.taxaAdesaoSupervisores ?? 0}% adesão
                </span>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                  Supervisores que Acessaram
                </p>
                <div className="flex items-baseline gap-1.5 mt-1">
                  <span className="text-2xl font-black text-light-text-main dark:text-text-main">
                    {resumo?.supervisoresAcessaram ?? 0}
                  </span>
                  <span className="text-xs font-bold text-light-text-muted dark:text-text-muted">
                    / {resumo?.totalSupervisores ?? 0}
                  </span>
                </div>
                <div className="w-full h-1.5 bg-light-surface dark:bg-surface rounded-full overflow-hidden mt-2">
                  <div
                    className="h-full bg-sky-500 rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, resumo?.taxaAdesaoSupervisores ?? 0)}%` }}
                  />
                </div>
                <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-2">
                  {resumo?.totalSessoesSupervisores ?? 0} sessões de supervisores
                  {isPeriodoDiferenteDaCampanhaAtual && campAtual
                    ? ` • Campanha atual: ${campAtual.supervisoresAcessaram}/${campAtual.totalSupervisores}`
                    : ''}
                </p>
              </div>
            </BentoCard>

            {/* KPI 3: Tempo Total de Acesso */}
            <BentoCard className="p-5 space-y-3 border-amber-500/20 bg-amber-500/5">
              <div className="flex items-start justify-between gap-2">
                <div className="p-2.5 rounded-2xl bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/20">
                  <Clock size={20} />
                </div>
                <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-light-surface dark:bg-surface text-light-text-muted dark:text-text-muted border border-light-border dark:border-border">
                  Média {formatDuration(resumo?.tempoMedioSessaoSegundos)}/sessão
                </span>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                  Tempo Total de Acesso
                </p>
                <div className="text-2xl font-black text-light-text-main dark:text-text-main mt-1">
                  {formatDuration(resumo?.tempoTotalSegundos)}
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-light-text-muted dark:text-text-muted mt-2.5">
                  <span>
                    Técnicos: <strong className="text-light-text-main dark:text-text-main">{formatDuration(resumo?.tempoTotalTecnicosSegundos)}</strong>
                  </span>
                  <span>
                    Supervisores: <strong className="text-light-text-main dark:text-text-main">{formatDuration(resumo?.tempoTotalSupervisoresSegundos)}</strong>
                  </span>
                </div>
              </div>
            </BentoCard>

            {/* KPI 4: Volume Total de Acessos */}
            <BentoCard className="p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="p-2.5 rounded-2xl bg-primary/10 text-primary border border-primary/20">
                  <Activity size={20} />
                </div>
                <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                  {resumo?.usuariosOnlineAgora ?? 0} online
                </span>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                  Total de Acessos (Sessões)
                </p>
                <div className="text-2xl font-black text-light-text-main dark:text-text-main mt-1">
                  {resumo?.totalSessoes ?? 0}
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-light-text-muted dark:text-text-muted mt-2.5">
                  <span>
                    Técnicos: <strong className="text-light-text-main dark:text-text-main">{resumo?.totalSessoesTecnicos ?? 0}</strong>
                  </span>
                  <span>
                    Supervisores: <strong className="text-light-text-main dark:text-text-main">{resumo?.totalSessoesSupervisores ?? 0}</strong>
                  </span>
                </div>
              </div>
            </BentoCard>
          </div>

          {/* LINHA 2: REGIÕES (MAIOR E MENOR ACESSO — TOTAL E ÚNICOS) */}
          <BentoCard className="p-5 sm:p-6 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-light-border dark:border-border">
              <div className="flex items-center gap-3">
                <div className="p-2.5 rounded-xl bg-primary/10 text-primary border border-primary/20">
                  <MapPin size={20} />
                </div>
                <div>
                  <h2 className="text-base font-bold text-light-text-main dark:text-text-main">
                    Acessos por Região (Total e Únicos)
                  </h2>
                  <p className="text-xs text-light-text-muted dark:text-text-muted">
                    Comparativo das 5 macro-regiões por volume de sessões e técnicos únicos conectados
                  </p>
                </div>
              </div>

              <div className="inline-flex items-center gap-1 p-1 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border self-start sm:self-auto">
                <button
                  type="button"
                  onClick={() => setOrdemRegiao('sessoes')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                    ordemRegiao === 'sessoes'
                      ? 'bg-primary text-slate-950 shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Ordenar: Total de Acessos
                </button>
                <button
                  type="button"
                  onClick={() => setOrdemRegiao('unicos')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                    ordemRegiao === 'unicos'
                      ? 'bg-primary text-slate-950 shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Ordenar: Acessos Únicos
                </button>
              </div>
            </div>

            {/* Cards de Destaque: Maior vs Menor Região */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Maior Quantidade de Acessos */}
              <div className="p-4 rounded-2xl border border-emerald-500/25 bg-emerald-500/5 space-y-2.5">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                  <TrendingUp size={16} />
                  <span>Região com Maior Quantidade de Acessos</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="p-3 rounded-xl bg-light-surface dark:bg-surface border border-light-border dark:border-border">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                      Por Total de Acessos (Sessões)
                    </span>
                    <div className="text-base font-black text-light-text-main dark:text-text-main mt-0.5">
                      {maiorRegSessoes?.regiao || '-'}
                    </div>
                    <p className="text-xs text-emerald-600 dark:text-emerald-400 font-bold mt-0.5">
                      {maiorRegSessoes?.totalSessoes ?? 0} sessões • {maiorRegSessoes?.usuariosUnicos ?? 0}/{maiorRegSessoes?.totalTecnicos ?? 0} únicos
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-light-surface dark:bg-surface border border-light-border dark:border-border">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                      Por Acessos Únicos (Técnicos)
                    </span>
                    <div className="text-base font-black text-light-text-main dark:text-text-main mt-0.5">
                      {maiorRegUnicos?.regiao || '-'}
                    </div>
                    <p className="text-xs text-emerald-600 dark:text-emerald-400 font-bold mt-0.5">
                      {maiorRegUnicos?.usuariosUnicos ?? 0}/{maiorRegUnicos?.totalTecnicos ?? 0} únicos ({maiorRegUnicos?.taxaAdesao ?? 0}%) • {maiorRegUnicos?.totalSessoes ?? 0} sessões
                    </p>
                  </div>
                </div>
              </div>

              {/* Menor Quantidade de Acessos */}
              <div className="p-4 rounded-2xl border border-amber-500/25 bg-amber-500/5 space-y-2.5">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-amber-700 dark:text-amber-400">
                  <TrendingDown size={16} />
                  <span>Região com Menor Quantidade de Acessos</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="p-3 rounded-xl bg-light-surface dark:bg-surface border border-light-border dark:border-border">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                      Por Total de Acessos (Sessões)
                    </span>
                    <div className="text-base font-black text-light-text-main dark:text-text-main mt-0.5">
                      {menorRegSessoes?.regiao || '-'}
                    </div>
                    <p className="text-xs text-amber-600 dark:text-amber-400 font-bold mt-0.5">
                      {menorRegSessoes?.totalSessoes ?? 0} sessões • {menorRegSessoes?.usuariosUnicos ?? 0}/{menorRegSessoes?.totalTecnicos ?? 0} únicos
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-light-surface dark:bg-surface border border-light-border dark:border-border">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                      Por Acessos Únicos (Técnicos)
                    </span>
                    <div className="text-base font-black text-light-text-main dark:text-text-main mt-0.5">
                      {menorRegUnicos?.regiao || '-'}
                    </div>
                    <p className="text-xs text-amber-600 dark:text-amber-400 font-bold mt-0.5">
                      {menorRegUnicos?.usuariosUnicos ?? 0}/{menorRegUnicos?.totalTecnicos ?? 0} únicos ({menorRegUnicos?.taxaAdesao ?? 0}%) • {menorRegUnicos?.totalSessoes ?? 0} sessões
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Gráfico + Lista Detalhada de Regiões e UFs */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
              <div className="lg:col-span-7 h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={regioesOrdenadas} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
                    <XAxis dataKey="regiao" tick={{ fontSize: 12, fill: axisTickColor }} axisLine={{ stroke: gridStroke }} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: axisTickColor }} axisLine={false} tickLine={false} allowDecimals={false} />
                    <Tooltip
                      cursor={{ fill: isDark ? 'rgba(255, 255, 255, 0.05)' : 'rgba(15, 23, 42, 0.04)', radius: 10 }}
                      content={({ active, payload }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        const row = payload[0]?.payload as RegiaoMetric | undefined;
                        if (!row) return null;
                        return (
                          <div className="bg-light-surface/95 dark:bg-surface/95 backdrop-blur-xl border border-light-borderStrong dark:border-white/15 rounded-xl px-3.5 py-2.5 shadow-2xl text-xs space-y-1.5 min-w-[205px]">
                            <div className="flex items-center justify-between gap-3 border-b border-light-border/70 dark:border-white/10 pb-1.5">
                              <span className="font-black text-light-text-main dark:text-text-main">{row.regiao}</span>
                              <span className="px-1.5 py-0.5 rounded-md text-[10px] font-bold bg-primary/15 text-primary">
                                {row.taxaAdesao}% adesão
                              </span>
                            </div>
                            <div className="flex items-center justify-between gap-4">
                              <span className="inline-flex items-center gap-1.5 text-light-text-muted dark:text-text-muted">
                                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                                Total de Acessos
                              </span>
                              <strong className="text-emerald-600 dark:text-emerald-400 font-black tabular-nums">
                                {row.totalSessoes}
                              </strong>
                            </div>
                            <div className="flex items-center justify-between gap-4">
                              <span className="inline-flex items-center gap-1.5 text-light-text-muted dark:text-text-muted">
                                <span className="w-2 h-2 rounded-full bg-sky-500" />
                                Acessos Únicos
                              </span>
                              <strong className="text-sky-600 dark:text-sky-400 font-black tabular-nums">
                                {row.usuariosUnicos}/{row.totalTecnicos}
                              </strong>
                            </div>
                            <div className="flex items-center justify-between gap-4 pt-1 border-t border-light-border/60 dark:border-white/10 text-[11px]">
                              <span className="text-light-text-muted dark:text-text-muted">Tempo Total</span>
                              <span className="font-mono font-semibold text-light-text-main dark:text-text-main">
                                {formatDuration(row.tempoTotalSegundos)}
                              </span>
                            </div>
                          </div>
                        );
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }} />
                    <Bar dataKey="totalSessoes" name="Total de Acessos (Sessões)" fill="#10b981" radius={[6, 6, 0, 0]} maxBarSize={44} />
                    <Bar dataKey="usuariosUnicos" name="Acessos Únicos (Técnicos)" fill="#0ea5e9" radius={[6, 6, 0, 0]} maxBarSize={44} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="lg:col-span-5 space-y-2">
                {regioesOrdenadas.map((reg, idx) => {
                  const isOpen = expandedRegiao === reg.regiao;
                  return (
                    <div
                      key={reg.regiao}
                      className="rounded-xl border border-light-border dark:border-border bg-light-surface-elevated/60 dark:bg-surface-elevated/60 overflow-hidden"
                    >
                      <button
                        type="button"
                        onClick={() => setExpandedRegiao(isOpen ? null : reg.regiao)}
                        className="w-full px-3.5 py-2.5 flex items-center justify-between gap-2 text-left cursor-pointer hover:bg-primary/5 transition-colors"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <span className="w-5 h-5 rounded-md bg-primary/15 text-primary text-[11px] font-black flex items-center justify-center shrink-0">
                            {idx + 1}
                          </span>
                          <div className="min-w-0">
                            <div className="text-xs font-bold text-light-text-main dark:text-text-main truncate">
                              {reg.regiao}
                            </div>
                            <div className="text-[11px] text-light-text-muted dark:text-text-muted">
                              {reg.usuariosUnicos}/{reg.totalTecnicos} únicos ({reg.taxaAdesao}%) • Tempo: {formatDuration(reg.tempoTotalSegundos)}
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <span className="text-xs font-black text-emerald-600 dark:text-emerald-400">
                            {reg.totalSessoes} acessos
                          </span>
                          <ChevronDown
                            size={14}
                            className={`text-light-text-muted transition-transform ${isOpen ? 'rotate-180' : ''}`}
                          />
                        </div>
                      </button>

                      {isOpen && reg.ufs.length > 0 && (
                        <div className="px-3.5 pb-3 pt-1.5 border-t border-light-border/60 dark:border-border/60 flex flex-wrap gap-1.5">
                          {reg.ufs.map((u) => (
                            <span
                              key={u.uf}
                              className="inline-flex items-center gap-1.5 px-2 py-1 rounded-lg text-[11px] font-semibold bg-light-surface dark:bg-surface border border-light-border dark:border-border text-light-text-main dark:text-text-main"
                            >
                              <strong className="text-primary">{u.uf}</strong>
                              <span>{u.totalSessoes} sess.</span>
                              <span className="text-light-text-muted dark:text-text-muted">
                                ({u.usuariosUnicos}/{u.totalTecnicos})
                              </span>
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </BentoCard>

          {/* LINHA 3: SUPERVISORES COM MAIOR E MENOR QUANTIDADE DE TÉCNICOS ACESSANDO */}
          <BentoCard className="p-5 sm:p-6 space-y-5">
            <div className="flex items-center gap-3 pb-4 border-b border-light-border dark:border-border">
              <div className="p-2.5 rounded-xl bg-primary/10 text-primary border border-primary/20">
                <Award size={20} />
              </div>
              <div>
                <h2 className="text-base font-bold text-light-text-main dark:text-text-main">
                  Engajamento por Supervisão
                </h2>
                <p className="text-xs text-light-text-muted dark:text-text-muted">
                  Supervisores com maior e menor quantidade de técnicos acessando o portal no período
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Maior Engajamento */}
              <div className="p-4 rounded-2xl border border-emerald-500/25 bg-emerald-500/5 flex items-center justify-between gap-4">
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                    <TrendingUp size={15} />
                    <span>Maior Qtd. de Técnicos Acessando</span>
                  </div>
                  <div className="text-base font-black text-light-text-main dark:text-text-main truncate">
                    {supMaior ? toTitleCase(supMaior.nomeCompleto) : '-'}
                  </div>
                  <p className="text-xs text-light-text-muted dark:text-text-muted">
                    {supMaior?.totalSessoes ?? 0} sessões da equipe • Tempo: {formatDuration(supMaior?.tempoTotalSegundos)}
                  </p>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-2xl font-black text-emerald-600 dark:text-emerald-400">
                    {supMaior?.tecnicosAcessaram ?? 0}
                    <span className="text-xs font-bold text-light-text-muted dark:text-text-muted">
                      /{supMaior?.totalTecnicos ?? 0}
                    </span>
                  </div>
                  <span className="text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                    {supMaior?.taxaAdesao ?? 0}% adesão
                  </span>
                </div>
              </div>

              {/* Menor Engajamento */}
              <div className="p-4 rounded-2xl border border-amber-500/25 bg-amber-500/5 flex items-center justify-between gap-4">
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-amber-700 dark:text-amber-400">
                    <TrendingDown size={15} />
                    <span>Menor Qtd. de Técnicos Acessando</span>
                  </div>
                  <div className="text-base font-black text-light-text-main dark:text-text-main truncate">
                    {supMenor ? toTitleCase(supMenor.nomeCompleto) : '-'}
                  </div>
                  <p className="text-xs text-light-text-muted dark:text-text-muted">
                    {supMenor?.totalSessoes ?? 0} sessões da equipe • Tempo: {formatDuration(supMenor?.tempoTotalSegundos)}
                  </p>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-2xl font-black text-amber-600 dark:text-amber-400">
                    {supMenor?.tecnicosAcessaram ?? 0}
                    <span className="text-xs font-bold text-light-text-muted dark:text-text-muted">
                      /{supMenor?.totalTecnicos ?? 0}
                    </span>
                  </div>
                  <span className="text-[11px] font-bold text-amber-700 dark:text-amber-300">
                    {supMenor?.taxaAdesao ?? 0}% adesão
                  </span>
                </div>
              </div>
            </div>

            {/* Ranking Completo dos Supervisores */}
            <div className="overflow-x-auto rounded-2xl border border-light-border dark:border-white/10">
              <table className="w-full text-left text-xs border-collapse min-w-[680px]">
                <thead className="bg-light-surface/60 dark:bg-surface-elevated/40 text-light-text-muted dark:text-text-muted uppercase font-semibold border-b border-light-border dark:border-white/10">
                  <tr>
                    <th className="px-4 py-3">#</th>
                    <th className="px-4 py-3">Supervisor</th>
                    <th className="px-4 py-3">Técnicos Acessando</th>
                    <th className="px-4 py-3 text-center">Adesão</th>
                    <th className="px-4 py-3 text-center">Total Sessões</th>
                    <th className="px-4 py-3 text-center">Tempo Total</th>
                    <th className="px-4 py-3 text-right">Acesso do Supervisor</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-light-border dark:divide-white/5">
                  {(data?.supervisores || []).map((s, idx) => (
                    <tr key={s.idSupervisor} className="hover:bg-primary/5 transition-colors">
                      <td className="px-4 py-3 font-black text-light-text-muted dark:text-text-muted">
                        {idx + 1}
                      </td>
                      <td className="px-4 py-3 font-bold text-light-text-main dark:text-text-main">
                        {toTitleCase(s.nomeCompleto)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2.5 min-w-[160px]">
                          <span className="font-black text-light-text-main dark:text-text-main w-12 shrink-0">
                            {s.tecnicosAcessaram}/{s.totalTecnicos}
                          </span>
                          <div className="flex-1 h-2 bg-light-surface-elevated dark:bg-surface-elevated rounded-full overflow-hidden">
                            <div
                              className={`h-full rounded-full transition-all duration-500 ${
                                s.taxaAdesao >= 60 ? 'bg-emerald-500' : s.taxaAdesao >= 30 ? 'bg-sky-500' : 'bg-amber-500'
                              }`}
                              style={{ width: `${Math.min(100, s.taxaAdesao)}%` }}
                            />
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-center font-bold text-light-text-main dark:text-text-main">
                        {s.taxaAdesao}%
                      </td>
                      <td className="px-4 py-3 text-center font-semibold text-light-text-main dark:text-text-main">
                        {s.totalSessoes}
                      </td>
                      <td className="px-4 py-3 text-center font-mono text-light-text-secondary dark:text-text-muted">
                        {formatDuration(s.tempoTotalSegundos)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        {s.supervisorAcessou ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25">
                            Acessou ({s.supervisorSessoes})
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20">
                            Sem acesso
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </BentoCard>

          {/* LINHA 4: EVOLUÇÃO DIÁRIA DE ACESSOS */}
          <BentoCard className="p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-light-text-main dark:text-text-main">
                  Evolução Diária de Acessos
                </h2>
                <p className="text-xs text-light-text-muted dark:text-text-muted">
                  Acompanhamento diário de sessões totais, técnicos únicos e supervisores únicos no período selecionado
                </p>
              </div>
            </div>

            {data?.evolucaoDiaria && data.evolucaoDiaria.length > 0 ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.evolucaoDiaria} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                    <defs>
                      <linearGradient id="gradSessoes" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                      </linearGradient>
                      <linearGradient id="gradTecnicos" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#0ea5e9" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
                    <XAxis dataKey="data" tickFormatter={formatShortDay} tick={{ fontSize: 11, fill: axisTickColor }} axisLine={{ stroke: gridStroke }} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: axisTickColor }} axisLine={false} tickLine={false} allowDecimals={false} />
                    <Tooltip
                      cursor={{ stroke: isDark ? 'rgba(148, 163, 184, 0.35)' : 'rgba(15, 23, 42, 0.25)', strokeWidth: 1, strokeDasharray: '4 4' }}
                      content={({ active, payload, label }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        return (
                          <div className="bg-light-surface/95 dark:bg-surface/95 backdrop-blur-xl border border-light-borderStrong dark:border-white/15 rounded-xl px-3.5 py-2.5 shadow-2xl text-xs space-y-1.5 min-w-[185px]">
                            <div className="font-black text-light-text-main dark:text-text-main border-b border-light-border/70 dark:border-white/10 pb-1">
                              Dia {formatDateBR(String(label))}
                            </div>
                            {payload.map((entry: any) => (
                              <div key={entry.dataKey} className="flex items-center justify-between gap-4">
                                <span className="inline-flex items-center gap-1.5 text-light-text-muted dark:text-text-muted">
                                  <span className="w-2 h-2 rounded-full" style={{ backgroundColor: entry.color }} />
                                  {entry.name}
                                </span>
                                <strong className="font-black text-light-text-main dark:text-text-main tabular-nums">
                                  {entry.value}
                                </strong>
                              </div>
                            ))}
                          </div>
                        );
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Area
                      type="monotone"
                      dataKey="totalSessoes"
                      name="Total de Sessões"
                      stroke="#10b981"
                      fillOpacity={1}
                      fill="url(#gradSessoes)"
                      strokeWidth={2}
                    />
                    <Area
                      type="monotone"
                      dataKey="tecnicosUnicos"
                      name="Técnicos Únicos"
                      stroke="#0ea5e9"
                      fillOpacity={1}
                      fill="url(#gradTecnicos)"
                      strokeWidth={2}
                    />
                    <Area
                      type="monotone"
                      dataKey="supervisoresUnicos"
                      name="Supervisores Únicos"
                      stroke="#f59e0b"
                      fillOpacity={0.08}
                      fill="#f59e0b"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="py-10 text-center text-xs text-light-text-muted dark:text-text-muted">
                Nenhum login registrado no recorte de datas selecionado.
              </div>
            )}
          </BentoCard>
        </>
      )}
    </div>
  );
}
