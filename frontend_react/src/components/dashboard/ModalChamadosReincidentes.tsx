import React, { useState, useEffect, useMemo } from 'react';
import { 
  X, 
  RotateCcw, 
  Calendar, 
  User, 
  UserCheck, 
  Layers, 
  AlertTriangle, 
  Cpu, 
  Clock, 
  ArrowRight,
  Filter,
  Search,
  CheckCircle2,
  Building2
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuthStore } from '../../store/authStore';
import { toTitleCase } from '../../utils/stringFormatters';

export interface ChamadoReincidenteDTO {
  chamadoAnterior: string;
  chamadoRrc: string;
  ftAnterior?: string;
  ftRrc?: string;
  diasEntreAtendimentos?: number;
  horasEntreAtendimentos?: number;
  diasEntre?: number;
  horasEntre?: number;
  tecnicoNomeAnterior?: string;
  tecnicoNomeRrc?: string;
  ctAnterior?: string;
  ctRrc?: string;
  projetoAnterior?: string;
  projetoRrc?: string;
  segmentoAnterior?: string;
  segmentoRrc?: string;
  defeitoAnterior?: string;
  ocorrenciaChamadoAnterior?: string;
  textoEncerradoAnterior?: string;
  aplicadoPecaAnterior?: string;
  defeitoRrc?: string;
  ocorrenciaChamadoRrc?: string;
  textoEncerradoRrc?: string;
  aplicadoPecaRrc?: string;
  pecaNomeAnterior?: string;
  pecaNomeRrc?: string;
  subgrupoAnterior?: string;
  subgrupoRrc?: string;
}

interface ModalChamadosReincidentesProps {
  isOpen: boolean;
  onClose: () => void;
  tecnicoId?: number;
  tecnicoNome?: string;
  mesAno?: string;
  selectedMonth?: string;
  taxaReincidencia?: number;
  percentualReincidencia?: number;
  pontosReincidencia?: number;
  idSupervisor?: number;
  equipe?: string;
  mode?: 'individual' | 'equipe';
}

const formatCidadeBase = (cidade?: string, ct?: string): string => {
  if (cidade && cidade.trim() !== '' && cidade.trim() !== '-') {
    const cidTrim = cidade.trim();
    // Se cidade já contiver texto legível com letras (ex: 'Curitiba', 'POSITEC GLOBAL SOLUTIONS LTDA')
    if (/[a-zA-Z]/.test(cidTrim)) {
      return cidTrim;
    }
    // Se for puramente código numérico (ex: 89005090), formata explicitamente como CT
    return `CT ${cidTrim}`;
  }
  if (!ct || ct.trim() === '' || ct.trim() === '-') return 'Base Geral';
  const clean = ct.replace(/^CT\s*-\s*/i, '').trim();
  if (/^\d+$/.test(clean)) {
    return `CT ${clean}`;
  }
  if (clean.length <= 4) return `Base ${clean.toUpperCase()}`;
  return clean;
};

const formatProjeto = (proj?: string): string => {
  if (!proj || proj.trim() === '' || proj.trim() === '-') return 'Corporativo';
  const p = proj.toUpperCase().trim();
  if (p.includes('GOV') || p.includes('GOVERNO') || p.startsWith('H3-')) {
    return 'Governo';
  }
  return 'Corporativo';
};

const formatSegmento = (seg?: string, proj?: string): string => {
  if (seg && seg.trim() !== '' && seg.trim() !== '-') {
    const s = seg.toUpperCase().trim();
    if (s.includes('GOV') || s.includes('GOVERNO')) return 'Governo';
    if (s.includes('CORP') || s.includes('CORPORATIVO')) return 'Corporativo';
    return seg.trim();
  }
  return formatProjeto(proj);
};

const formatTempoReincidencia = (
  horas?: number | null, 
  dias?: number | null, 
  ftAnt?: string, 
  ftRrc?: string
): { texto: string; isRapido: boolean } => {
  let h = horas;
  if ((h === null || h === undefined) && ftAnt && ftRrc) {
    try {
      const diffMs = new Date(ftRrc).getTime() - new Date(ftAnt).getTime();
      if (!isNaN(diffMs)) {
        h = Math.round(diffMs / (1000 * 60 * 60));
      }
    } catch {
      // ignore
    }
  }

  if (h !== null && h !== undefined && h >= 0) {
    if (h < 24) {
      return {
        texto: `Reincidiu em ${h} ${h === 1 ? 'hora' : 'horas'}`,
        isRapido: true
      };
    }
    const d = dias ?? Math.floor(h / 24);
    return {
      texto: `Reincidiu em ${d} ${d === 1 ? 'dia' : 'dias'}`,
      isRapido: d <= 7
    };
  }

  if (dias !== null && dias !== undefined) {
    return {
      texto: `Reincidiu em ${dias} ${dias === 1 ? 'dia' : 'dias'}`,
      isRapido: dias <= 7
    };
  }

  return { texto: 'Tempo não calculado', isRapido: false };
};

const formatDateTime = (dateStr?: string | null): string => {
  if (!dateStr) return 'Não informada';
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return 'Não informada';
    const day = String(d.getDate()).padStart(2, '0');
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const year = d.getFullYear();
    const hours = String(d.getHours()).padStart(2, '0');
    const minutes = String(d.getMinutes()).padStart(2, '0');
    return `${day}/${month}/${year} ${hours}:${minutes}`;
  } catch {
    return 'Não informada';
  }
};

const formatMesAno = (mesAnoStr?: string) => {
  if (!mesAnoStr) return 'Campanha Ativa';
  const s = mesAnoStr.toLowerCase().trim();
  if (s.includes('jul') || s.includes('2026-07') || s === '7') return 'Julho';
  if (s.includes('ago') || s.includes('2026-08') || s === '8') return 'Agosto';
  if (s.includes('set') || s.includes('2026-09') || s === '9') return 'Setembro';
  if (s.includes('out') || s.includes('2026-10') || s === '10') return 'Outubro';
  if (s.includes('campanha') || s.includes('media') || s.includes('média')) return 'Campanha Ativa';
  return mesAnoStr.charAt(0).toUpperCase() + mesAnoStr.slice(1);
};

export default function ModalChamadosReincidentes({
  isOpen,
  onClose,
  tecnicoId,
  tecnicoNome,
  mesAno,
  selectedMonth,
  taxaReincidencia,
  percentualReincidencia,
  pontosReincidencia = 0,
  idSupervisor,
  equipe,
  mode
}: ModalChamadosReincidentesProps) {
  const user = useAuthStore(state => state.user);
  const role = (user?.role || '').toUpperCase();
  const isSupervisorOrAdmin = ['SUPERVISOR', 'MODERADOR', 'ADMIN', 'ROLE_SUPERVISOR', 'ROLE_MODERADOR', 'ROLE_ADMIN'].includes(role);

  const mesFiltroAtivo = mesAno || selectedMonth;
  const taxaFinal = taxaReincidencia ?? percentualReincidencia ?? 0;

  const [reincidentes, setReincidentes] = useState<ChamadoReincidenteDTO[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [filtroPeca, setFiltroPeca] = useState<'TODOS' | 'COM_PECA' | 'SEM_PECA'>('TODOS');

  const targetId = tecnicoId !== undefined && tecnicoId !== null
    ? Number(tecnicoId)
    : ((user as any)?.idTecnico || (user as any)?.id || (user as any)?.tecnicoId || 0);

  useEffect(() => {
    if (!isOpen) return;

    let isMounted = true;
    const fetchReincidentes = async () => {
      try {
        setLoading(true);
        const params: Record<string, string | number> = {};
        if (mesFiltroAtivo) params.mesAno = mesFiltroAtivo;
        if (equipe && equipe !== 'all' && equipe !== 'TODAS') params.equipe = equipe;
        if (idSupervisor && Number(idSupervisor) > 0) params.idSupervisor = Number(idSupervisor);
        if (mode) params.mode = mode;

        const res = await api.get(`/dashboard/tecnico/${targetId}/reincidentes`, { params });
        if (isMounted) {
          if (Array.isArray(res.data)) {
            setReincidentes(res.data);
          } else {
            setReincidentes([]);
          }
        }
      } catch (err) {
        console.error('Erro ao buscar chamados reincidentes:', err);
        if (isMounted) setReincidentes([]);
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    fetchReincidentes();

    return () => {
      isMounted = false;
    };
  }, [isOpen, targetId, mesFiltroAtivo, equipe, idSupervisor, mode]);

  // Filtros de busca e tipo de peça
  const filteredList = useMemo(() => {
    return reincidentes.filter(item => {
      const matchSearch = 
        (item.chamadoAnterior && item.chamadoAnterior.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.chamadoRrc && item.chamadoRrc.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.tecnicoNomeAnterior && item.tecnicoNomeAnterior.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.tecnicoNomeRrc && item.tecnicoNomeRrc.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.defeitoAnterior && item.defeitoAnterior.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.ocorrenciaChamadoAnterior && item.ocorrenciaChamadoAnterior.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.defeitoRrc && item.defeitoRrc.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.ocorrenciaChamadoRrc && item.ocorrenciaChamadoRrc.toLowerCase().includes(searchTerm.toLowerCase()));

      if (!matchSearch) return false;

      if (filtroPeca === 'COM_PECA') {
        const pecaAnt = (item.aplicadoPecaAnterior || '').toUpperCase();
        const pecaRrc = (item.aplicadoPecaRrc || '').toUpperCase();
        return pecaAnt.includes('SIM') || pecaAnt.includes('S') || pecaAnt.includes('TROCA') ||
               pecaRrc.includes('SIM') || pecaRrc.includes('S') || pecaRrc.includes('TROCA');
      }
      if (filtroPeca === 'SEM_PECA') {
        const pecaAnt = (item.aplicadoPecaAnterior || '').toUpperCase();
        const pecaRrc = (item.aplicadoPecaRrc || '').toUpperCase();
        const temPecaAnt = pecaAnt.includes('SIM') || pecaAnt.includes('S') || pecaAnt.includes('TROCA');
        const temPecaRrc = pecaRrc.includes('SIM') || pecaRrc.includes('S') || pecaRrc.includes('TROCA');
        return !temPecaAnt && !temPecaRrc;
      }

      return true;
    });
  }, [reincidentes, searchTerm, filtroPeca]);

  // Contagens para os botões de filtro
  const totalComPeca = useMemo(() => {
    return reincidentes.filter(item => {
      const pecaAnt = (item.aplicadoPecaAnterior || '').toUpperCase();
      const pecaRrc = (item.aplicadoPecaRrc || '').toUpperCase();
      return pecaAnt.includes('SIM') || pecaAnt.includes('S') || pecaAnt.includes('TROCA') ||
             pecaRrc.includes('SIM') || pecaRrc.includes('S') || pecaRrc.includes('TROCA');
    }).length;
  }, [reincidentes]);

  const totalSemPeca = reincidentes.length - totalComPeca;

  // Tempo médio de retorno até reabertura
  const tempoMedioDias = useMemo(() => {
    if (reincidentes.length === 0) return null;
    const soma = reincidentes.reduce((acc, r) => acc + (r.diasEntreAtendimentos ?? r.diasEntre ?? 0), 0);
    return Math.round(soma / reincidentes.length);
  }, [reincidentes]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 lg:left-64 z-30 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/60 backdrop-blur-md animate-fade-in">
      <div className="glass-bento border-t sm:border border-light-border dark:border-border rounded-t-2xl sm:rounded-2xl w-full max-w-5xl h-[92vh] sm:h-auto sm:max-h-[90vh] flex flex-col shadow-2xl overflow-hidden transition-colors">
        
        {/* HEADER DO MODAL */}
        <div className="p-4 sm:p-6 border-b border-light-border dark:border-border bg-light-background/60 dark:bg-input-bg/60 flex items-start justify-between gap-3">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-primary/10 border border-primary/20 text-primary rounded-xl">
              <RotateCcw size={24} />
            </div>
            <div>
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold tracking-wide uppercase bg-primary/10 text-primary border border-primary/20">
                  {isSupervisorOrAdmin ? 'VISÃO GERENCIAL' : 'KPI INDIVIDUAL'}
                </span>
                {mesFiltroAtivo && (
                  <span className="text-[11px] font-semibold text-light-text-muted dark:text-text-muted">
                    • {formatMesAno(mesFiltroAtivo)}
                  </span>
                )}
                {tecnicoNome && (
                  <span className="text-[11px] font-semibold text-light-text-muted dark:text-text-muted">
                    • {toTitleCase(tecnicoNome)}
                  </span>
                )}
              </div>
              <h2 className="text-xl font-black text-light-text-main dark:text-text-main tracking-tight">
                Detalhamento de Chamados Reincidentes
              </h2>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-border text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover transition-all cursor-pointer"
            title="Fechar Modal"
          >
            <X size={20} />
          </button>
        </div>

        {/* CARDS DE RESUMO KPI */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 p-4 sm:p-6 bg-light-background/60 dark:bg-surface-elevated/40 border-b border-light-borderStrong/60 dark:border-border/60">
          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Taxa Reincidência</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className={`text-xl font-black ${taxaFinal <= 7.0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                {taxaFinal.toFixed(2)}%
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">Meta: ≤ 7.0%</span>
            </div>
          </div>

          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Total Reincidentes</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-xl font-black text-light-text-main dark:text-text-main">
                {reincidentes.length}
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">chamados</span>
            </div>
          </div>

          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Pontuação</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-xl font-black text-light-text-main dark:text-text-main">
                {pontosReincidencia.toFixed(1)}
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">pts (peso 30%)</span>
            </div>
          </div>

          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Tempo Médio</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-xl font-black text-light-text-main dark:text-text-main">
                {tempoMedioDias !== null ? `${tempoMedioDias} dias` : '—'}
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">até reincidência</span>
            </div>
          </div>
        </div>

        {/* BARRA DE FILTROS E BUSCA */}
        <div className="p-4 bg-light-background/60 dark:bg-input-bg/60 border-b border-light-border dark:border-border flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="relative w-full sm:w-80">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted" size={15} />
            <input
              type="text"
              placeholder="Buscar por chamado, técnico ou defeito..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full glass-bento border border-light-border/60 dark:border-white/10 rounded-full pl-10 pr-4 py-2.5 text-xs text-light-text-main dark:text-text-main placeholder:text-light-text-muted dark:placeholder:text-text-muted focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/30 transition-all shadow-inner"
            />
          </div>

          <div className="flex items-center gap-1.5 self-end sm:self-auto w-full sm:w-auto overflow-x-auto scrollbar-hide text-xs">
            <span className="text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase flex items-center gap-1 mr-1">
              <Filter size={12} />
              Peça:
            </span>
            <button
              onClick={() => setFiltroPeca('TODOS')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                filtroPeca === 'TODOS'
                  ? 'bg-primary text-slate-950 shadow-glow-primary-sm'
                  : 'bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-border text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
              }`}
            >
              Todos ({reincidentes.length})
            </button>
            <button
              onClick={() => setFiltroPeca('COM_PECA')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                filtroPeca === 'COM_PECA'
                  ? 'bg-primary text-slate-950 shadow-glow-primary-sm'
                  : 'bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-border text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
              }`}
            >
              Com Peça ({totalComPeca})
            </button>
            <button
              onClick={() => setFiltroPeca('SEM_PECA')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                filtroPeca === 'SEM_PECA'
                  ? 'bg-primary text-slate-950 shadow-glow-primary-sm'
                  : 'bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-border text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
              }`}
            >
              Sem Peça ({totalSemPeca})
            </button>
          </div>
        </div>

        {/* CONTEÚDO: LISTA DE CHAMADOS REINCIDENTES */}
        <div className="flex-1 overflow-y-auto scrollbar-hide p-4 sm:p-6 space-y-4">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-16 text-light-text-muted dark:text-text-muted">
              <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-primary mb-3"></div>
              <p className="text-sm font-medium">Carregando chamados reincidentes...</p>
            </div>
          ) : filteredList.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <div className="w-16 h-16 rounded-full bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-600 dark:text-emerald-400 mb-4">
                <CheckCircle2 size={36} />
              </div>
              <h3 className="text-base font-bold text-light-text-main dark:text-text-main">Nenhuma Reincidência Encontrada</h3>
              <p className="text-xs text-light-text-muted dark:text-text-muted max-w-md mt-1">
                {searchTerm || filtroPeca !== 'TODOS'
                  ? 'Nenhum chamado reincidente corresponde aos filtros selecionados. Tente limpar os filtros.'
                  : isSupervisorOrAdmin
                    ? 'Nenhuma reincidência foi registrada para esta base/equipe no período selecionado.'
                    : 'Excelente performance! Você não possui chamados reincidentes registrados sob sua responsabilidade neste período.'}
              </p>
            </div>
          ) : (
            filteredList.map((item, idx) => {
              const badgeTempo = formatTempoReincidencia(
                item.horasEntreAtendimentos ?? item.horasEntre,
                item.diasEntreAtendimentos ?? item.diasEntre,
                item.ftAnterior,
                item.ftRrc
              );
              const segAnterior = formatSegmento(item.segmentoAnterior, item.projetoAnterior);
              const segRrc = formatSegmento(item.segmentoRrc, item.projetoRrc || item.projetoAnterior);

              return (
                <div 
                  key={`${item.chamadoAnterior}-${item.chamadoRrc}-${idx}`}
                  className="bg-light-surface dark:bg-surface-elevated/50 border border-light-borderStrong/70 dark:border-border/70 hover:border-light-borderStrong dark:hover:border-border rounded-xl p-4 sm:p-5 transition-all shadow-xs flex flex-col gap-3 group"
                >
                  {/* CARD HEADER: COMPARATIVO DE NÚMERO DE CHAMADOS */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-light-borderStrong/40 dark:border-border/50 pb-3">
                    <div className="flex items-center gap-2 flex-wrap">
                      <div className="flex items-center gap-1.5 bg-slate-100 dark:bg-input-bg px-3 py-1 rounded-lg border border-light-borderStrong/60 dark:border-border/60">
                        <span className="text-[10px] text-light-text-muted dark:text-text-muted uppercase font-bold">1º Atendimento:</span>
                        <strong className="text-xs font-mono font-bold text-light-text-main dark:text-text-main">{item.chamadoAnterior || 'N/D'}</strong>
                      </div>

                      <ArrowRight size={14} className="text-light-text-muted dark:text-text-muted hidden sm:block" />

                      <div className="flex items-center gap-1.5 bg-slate-100 dark:bg-input-bg px-3 py-1 rounded-lg border border-light-borderStrong/60 dark:border-border/60">
                        <span className="text-[10px] text-light-text-muted dark:text-text-muted uppercase font-bold">Reincidência:</span>
                        <strong className="text-xs font-mono font-bold text-light-text-main dark:text-text-main">{item.chamadoRrc || 'N/D'}</strong>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {badgeTempo.texto !== 'Tempo não calculado' && (
                        <span className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full flex items-center gap-1 border ${
                          badgeTempo.isRapido 
                            ? 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/20' 
                            : 'bg-slate-100 text-light-text-secondary border-light-borderStrong/60 dark:bg-surface-elevated dark:text-text-muted dark:border-border/60'
                        }`}>
                          <Clock size={12} className={badgeTempo.isRapido ? "text-rose-500 dark:text-rose-400" : "text-light-text-muted dark:text-text-muted"} />
                          {badgeTempo.texto}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* CONTAINER COMPARATIVO SINCRONIZADO: LINHA-A-LINHA */}
                  <div className="rounded-xl border border-light-borderStrong/60 dark:border-border/60 overflow-hidden bg-slate-50/40 dark:bg-input-bg/30 divide-y divide-light-borderStrong/40 dark:divide-border/40 text-xs shadow-xs">
                    
                    {/* LINHA 1: CABEÇALHOS (DATA/HORA E BASE) */}
                    <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-light-borderStrong/40 dark:divide-border/40 bg-slate-100/70 dark:bg-surface-elevated/40">
                      {/* 1º Atendimento Header */}
                      <div className="p-3 flex items-center justify-between text-[11px] text-light-text-muted dark:text-text-muted">
                        <span className="flex items-center gap-1.5 font-bold text-light-text-main dark:text-text-main">
                          <Calendar size={13} className="text-primary shrink-0" />
                          1º Atendimento: {formatDateTime(item.ftAnterior)}
                        </span>
                        {item.ctAnterior && (
                          <span 
                            className="font-semibold text-light-text-muted dark:text-text-muted flex items-center gap-1 text-[10px]"
                            title={`Centro de Trabalho / Base: ${item.ctAnterior}`}
                          >
                            <Building2 size={11} className="text-light-text-muted dark:text-text-muted shrink-0" />
                            <span className="truncate max-w-[130px] sm:max-w-[200px]">
                              {formatCidadeBase(item.ctAnterior, item.ctAnterior)}
                            </span>
                          </span>
                        )}
                      </div>

                      {/* Reincidência Header */}
                      <div className="p-3 flex items-center justify-between text-[11px] text-light-text-muted dark:text-text-muted">
                        <span className="flex items-center gap-1.5 font-bold text-light-text-main dark:text-text-main">
                          <Calendar size={13} className="text-rose-500 shrink-0" />
                          Reincidência: {formatDateTime(item.ftRrc)}
                        </span>
                        {item.ctRrc && (
                          <span 
                            className="font-semibold text-light-text-muted dark:text-text-muted flex items-center gap-1 text-[10px]"
                            title={`Centro de Trabalho / Base: ${item.ctRrc}`}
                          >
                            <Building2 size={11} className="text-light-text-muted dark:text-text-muted shrink-0" />
                            <span className="truncate max-w-[130px] sm:max-w-[200px]">
                              {formatCidadeBase(item.ctRrc, item.ctRrc)}
                            </span>
                          </span>
                        )}
                      </div>
                    </div>

                    {/* LINHA 2: TÉCNICO RESPONSÁVEL */}
                    <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-light-borderStrong/40 dark:divide-border/40">
                      <div className="p-3 flex flex-col justify-center">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Técnico (1º Atendimento)</span>
                        <span className="text-light-text-main dark:text-text-main font-semibold flex items-center gap-1.5 mt-0.5">
                          <User size={13} className="text-light-text-muted dark:text-text-muted shrink-0" />
                          <span className="truncate">{item.tecnicoNomeAnterior ? toTitleCase(item.tecnicoNomeAnterior) : 'Não informado'}</span>
                        </span>
                      </div>
                      <div className="p-3 flex flex-col justify-center">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Técnico (Reincidência)</span>
                        <span className="font-semibold text-light-text-main dark:text-text-main flex items-center gap-1.5 mt-0.5">
                          <UserCheck size={13} className="text-light-text-muted dark:text-text-muted shrink-0" />
                          <span className="truncate">{item.tecnicoNomeRrc ? toTitleCase(item.tecnicoNomeRrc) : 'Não informado'}</span>
                        </span>
                      </div>
                    </div>

                    {/* LINHA 3: SEGMENTO E PROJETO */}
                    <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-light-borderStrong/40 dark:divide-border/40">
                      <div className="p-3 flex flex-col justify-center">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Segmento</span>
                        <div className="flex items-center gap-1.5 mt-0.5">
                          <Layers size={13} className="text-light-text-muted shrink-0" />
                          <span className={`text-xs font-bold px-2 py-0.5 rounded-md border ${
                            segAnterior === 'Governo'
                              ? 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/30'
                              : 'bg-primary/10 text-primary border border-primary/30'
                          }`}>
                            {segAnterior}
                          </span>
                          {item.projetoAnterior && (
                            <span className="text-[10px] text-light-text-muted dark:text-text-muted font-mono">
                              ({item.projetoAnterior})
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="p-3 flex flex-col justify-center">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Segmento</span>
                        <div className="flex items-center gap-1.5 mt-0.5">
                          <Layers size={13} className="text-light-text-muted shrink-0" />
                          <span className={`text-xs font-bold px-2 py-0.5 rounded-md border ${
                            segRrc === 'Governo'
                              ? 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/30'
                              : 'bg-primary/10 text-primary border border-primary/30'
                          }`}>
                            {segRrc}
                          </span>
                          {item.projetoRrc && item.projetoRrc !== item.projetoAnterior && (
                            <span className="text-[10px] text-light-text-muted dark:text-text-muted font-mono">
                              ({item.projetoRrc})
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* LINHA 4: FALHA / DEFEITO APONTADO */}
                    <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-light-borderStrong/40 dark:divide-border/40">
                      <div className="p-3 flex flex-col justify-start">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Falha / Defeito Apontado</span>
                        <div className="flex items-start gap-1.5 mt-1">
                          <AlertTriangle size={13} className="text-amber-500 shrink-0 mt-0.5" />
                          <span className="font-semibold text-light-text-main dark:text-text-main leading-relaxed">
                            {item.defeitoAnterior || item.ocorrenciaChamadoAnterior || 'Defeito não detalhado'}
                          </span>
                        </div>
                      </div>
                      <div className="p-3 flex flex-col justify-start">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Falha / Defeito Apontado (Reincidência)</span>
                        <div className="flex items-start gap-1.5 mt-1">
                          <AlertTriangle size={13} className="text-amber-500 shrink-0 mt-0.5" />
                          <span className="font-semibold text-light-text-main dark:text-text-main leading-relaxed">
                            {item.defeitoRrc || item.ocorrenciaChamadoRrc || 'Defeito não detalhado'}
                          </span>
                        </div>
                      </div>
                    </div>

                    {/* LINHA 5: ENCERRAMENTO (COM ALTURA SINCRONIZADA E SCROLL) */}
                    <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-light-borderStrong/40 dark:divide-border/40">
                      <div className="p-3 flex flex-col justify-start">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Encerramento (1º Atendimento)</span>
                        {item.textoEncerradoAnterior ? (
                          <div className="text-[11px] text-light-text-secondary dark:text-text-main bg-light-surface-elevated/80 dark:bg-background/80 p-2.5 rounded-lg border border-light-borderStrong/60 dark:border-border mt-1 h-24 overflow-y-auto scrollbar-hide pr-1.5 leading-relaxed font-mono select-text">
                            {item.textoEncerradoAnterior}
                          </div>
                        ) : (
                          <div className="text-[11px] text-light-text-muted dark:text-text-muted italic bg-light-surface-elevated/50 dark:bg-background/40 p-2.5 rounded-lg border border-light-borderStrong/40 dark:border-border/40 mt-1 h-24 flex items-center">
                            Texto de encerramento não registrado.
                          </div>
                        )}
                      </div>
                      <div className="p-3 flex flex-col justify-start">
                        <span className="text-light-text-muted dark:text-text-muted font-medium text-[10px] uppercase">Encerramento (Reincidência)</span>
                        {item.textoEncerradoRrc ? (
                          <div className="text-[11px] text-light-text-secondary dark:text-text-main bg-light-surface-elevated/80 dark:bg-background/80 p-2.5 rounded-lg border border-light-borderStrong/60 dark:border-border mt-1 h-24 overflow-y-auto scrollbar-hide pr-1.5 leading-relaxed font-mono select-text">
                            {item.textoEncerradoRrc}
                          </div>
                        ) : (
                          <div className="text-[11px] text-light-text-muted dark:text-text-muted italic bg-light-surface-elevated/50 dark:bg-background/40 p-2.5 rounded-lg border border-light-borderStrong/40 dark:border-border/40 mt-1 h-24 flex items-center">
                            Texto de encerramento não registrado.
                          </div>
                        )}
                      </div>
                    </div>

                    {/* LINHA 6: PEÇA APLICADA */}
                    {(() => {
                      const temPecaAnt = Boolean(item.subgrupoAnterior || item.pecaNomeAnterior || item.aplicadoPecaAnterior === 'Sim');
                      const temPecaRrc = Boolean(item.subgrupoRrc || item.pecaNomeRrc || item.aplicadoPecaRrc === 'Sim');
                      return (
                        <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-light-borderStrong/40 dark:divide-border/40 bg-white/40 dark:bg-surface-elevated/20">
                          <div className="p-3 flex items-start gap-1.5 text-[11px]">
                            <Cpu size={14} className={temPecaAnt ? "text-primary mt-0.5 shrink-0" : "text-light-text-muted dark:text-text-muted mt-0.5 shrink-0"} />
                            <div className="flex flex-col gap-1 w-full">
                              <span className="text-light-text-muted dark:text-text-muted text-[10px] uppercase font-bold">Peça Aplicada (1º Atendimento):</span>
                              {item.subgrupoAnterior && (
                                <div className="flex items-center gap-1">
                                  <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wide bg-primary/10 text-primary border border-primary/20">
                                    Subgrupo: {item.subgrupoAnterior}
                                  </span>
                                </div>
                              )}
                              <strong className={temPecaAnt ? "text-light-text-main dark:text-text-main font-semibold leading-tight text-xs" : "text-light-text-muted dark:text-text-muted font-normal text-xs"}>
                                {item.pecaNomeAnterior || (item.subgrupoAnterior ? item.subgrupoAnterior : (item.aplicadoPecaAnterior === 'Sim' ? 'Sim (Peça Aplicada)' : 'Nenhuma peça aplicada'))}
                              </strong>
                            </div>
                          </div>

                          <div className="p-3 flex items-start gap-1.5 text-[11px]">
                            <Cpu size={14} className={temPecaRrc ? "text-primary mt-0.5 shrink-0" : "text-light-text-muted dark:text-text-muted mt-0.5 shrink-0"} />
                            <div className="flex flex-col gap-1 w-full">
                              <span className="text-light-text-muted dark:text-text-muted text-[10px] uppercase font-bold">Peça Aplicada (Reincidência):</span>
                              {item.subgrupoRrc && (
                                <div className="flex items-center gap-1">
                                  <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wide bg-primary/10 text-primary border border-primary/20">
                                    Subgrupo: {item.subgrupoRrc}
                                  </span>
                                </div>
                              )}
                              <strong className={temPecaRrc ? "text-light-text-main dark:text-text-main font-semibold leading-tight text-xs" : "text-light-text-muted dark:text-text-muted font-normal text-xs"}>
                                {item.pecaNomeRrc || (item.subgrupoRrc ? item.subgrupoRrc : (item.aplicadoPecaRrc === 'Sim' ? 'Sim (Peça Aplicada)' : 'Nenhuma peça aplicada'))}
                              </strong>
                            </div>
                          </div>
                        </div>
                      );
                    })()}

                  </div>

                  {/* BOX DE ANÁLISE DE REINCIDÊNCIA */}
                  <div className="bg-amber-500/10 border border-amber-500/20 p-3 rounded-xl text-[11px] text-amber-700 dark:text-amber-300 leading-relaxed shadow-xs">
                    💡 <strong className="text-light-text-main dark:text-text-main">Análise de Reincidência:</strong> Falha reincidente dentro do intervalo de 30 dias. Revisar diagnósticos e conferência de testes pós-reparo para assegurar a resolução definitiva na primeira visita.
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* FOOTER */}
        <div className="p-4 bg-light-background/60 dark:bg-input-bg/60 border-t border-light-border dark:border-border flex items-center justify-between text-xs text-light-text-muted dark:text-text-muted">
          <span>
            Mostrando <strong className="text-light-text-main dark:text-text-main">{filteredList.length}</strong> de <strong className="text-light-text-main dark:text-text-main">{reincidentes.length}</strong> chamados reincidentes
          </span>
          <button
            onClick={onClose}
            className="px-5 py-2 rounded-xl bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-white/10 text-light-text-muted dark:text-text-muted hover:border-light-borderStrong dark:hover:border-white/20 hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-text-main dark:hover:text-text-main font-semibold transition-all cursor-pointer"
          >
            Fechar
          </button>
        </div>

      </div>
    </div>
  );
}
