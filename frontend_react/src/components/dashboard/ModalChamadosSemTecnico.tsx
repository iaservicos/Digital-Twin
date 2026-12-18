import React, { useEffect, useState, useMemo, useCallback } from 'react';
import axios from 'axios';
import toast from 'react-hot-toast';
import {
  X,
  Search,
  UserX,
  MapPin,
  ArrowRight,
  ArrowLeft,
  ShieldAlert,
  Wrench,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Trash2,
  Save,
  Info,
  Eye,
} from 'lucide-react';
import { api } from '../../services/api';
import { getPythonApiUrl, getPythonHeaders } from '../../store/syncStore';

export interface RegiaoSemTecnico {
  uf: string;
  atpNome: string;
  ctCodigo: string;
  totalChamados: number;
  dentroSla: number;
  foraSla: number;
  percSla: number;
}

export interface ChamadoSemTecnicoItem {
  chamado: string;
  dataFt: string | null;
  encerramento?: string | null;
  idTecnico?: number | null;
  tecnicoNome: string;
  ctCodigo: string;
  atpNome?: string;
  assistenciaNome: string;
  uf?: string;
  cidade?: string;
  bairro?: string;
  equipamento: string;
  projeto: string;
  serie?: string;
  segmento?: string;
  materialDescricao?: string;
  slaStatus: string;
  classificaChamado?: string;
  causaPerda: string;
  encdesc?: string;
  ocorrenciaChamado?: string;
  textoEncerramento: string;
  ajusteManual?: boolean;
  motivoAjuste?: string;
  camposFaltantes?: string[];
}

export interface TecnicoCatalogoItem {
  idTecnico: number;
  nomeCompleto: string;
  matricula: string;
  ctCodigo: string;
  atpNome: string;
  uf: string;
  ctBases: string[];
}

export interface BaseCatalogoItem {
  ctCodigo: string;
  nomeAtp: string;
  atpResumidas: string;
  uf: string;
  cidade: string;
}

interface ChamadosSemTecnicoData {
  totalGeral: number;
  totalBasesAfetadas: number;
  regioes: RegiaoSemTecnico[];
  chamados: ChamadoSemTecnicoItem[];
  tecnicosDisponiveis?: TecnicoCatalogoItem[];
  basesDisponiveis?: BaseCatalogoItem[];
}

interface ModalChamadosSemTecnicoProps {
  isOpen: boolean;
  onClose: () => void;
  selectedMonth?: string;
  campanhaId?: number;
  idSupervisor?: number | string;
  isReadOnly?: boolean;
  onChamadoAtualizado?: () => void;
}

const CAMPO_LABELS: Record<string, string> = {
  tecnico: 'Sem Técnico',
  base: 'Base / CT',
  equipamento: 'Equipamento',
  projeto: 'Projeto',
  slaStatus: 'SLA',
  textoEncerramento: 'Texto Encerramento',
  uf: 'UF',
  cidade: 'Cidade',
};

const EQUIPAMENTOS_SUGESTAO = [
  'NOTEBOOK',
  'DESKTOP',
  'MINIPRO',
  'AIO',
  'SMARTPHONE',
  'TABLET',
  'IMPRESSORA',
  'MONITOR',
  'SERVIDOR',
  'TOTEM',
];

const CLASSIFICACOES_SUGESTAO = [
  'DENTRO DO SLA',
  'PERFORMANCE FALHA GESTAO',
  'PEDIDO DE PEÇA',
  'TRANSFERENCIA ENTRE BASES',
  'PP PAGO COM BACKUP',
  'FORA DO SLA (SERVIDOR)',
];

const isPlaceholderValue = (val?: string | null): boolean => {
  if (!val) return true;
  const up = val.trim().toUpperCase();
  return ['', '-', 'NÃO DEFINIDO', 'NAO DEFINIDO', 'SEM TECNICO', 'SEM TÉCNICO', 'PENDENTE'].includes(up);
};

const formatDateTime = (dateStr?: string | null): string => {
  if (!dateStr) return 'Data não informada';
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    const dia = String(d.getDate()).padStart(2, '0');
    const mes = String(d.getMonth() + 1).padStart(2, '0');
    const ano = d.getFullYear();
    const horas = String(d.getHours()).padStart(2, '0');
    const minutos = String(d.getMinutes()).padStart(2, '0');
    return `${dia}/${mes}/${ano} ${horas}:${minutos}`;
  } catch {
    return dateStr;
  }
};

export const ModalChamadosSemTecnico: React.FC<ModalChamadosSemTecnicoProps> = ({
  isOpen,
  onClose,
  selectedMonth,
  campanhaId,
  idSupervisor,
  isReadOnly = false,
  onChamadoAtualizado,
}) => {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [recalculating, setRecalculating] = useState(false);
  const [data, setData] = useState<ChamadosSemTecnicoData | null>(null);
  const [activeTab, setActiveTab] = useState<'regioes' | 'extrato'>('regioes');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedUf, setSelectedUf] = useState<string>('all');
  const [currentPage, setCurrentPage] = useState(1);
  const [editingChamado, setEditingChamado] = useState<ChamadoSemTecnicoItem | null>(null);
  const [confirmDesconsiderar, setConfirmDesconsiderar] = useState(false);
  const [houveAlteracaoSessao, setHouveAlteracaoSessao] = useState(false);

  // Estado do formulário de ajuste
  const [tecSearch, setTecSearch] = useState('');
  const [formIdTecnico, setFormIdTecnico] = useState<string>('');
  const [formCtCodigo, setFormCtCodigo] = useState<string>('');
  const [formEquipamento, setFormEquipamento] = useState<string>('');
  const [formProjeto, setFormProjeto] = useState<string>('');
  const [formSlaStatus, setFormSlaStatus] = useState<string>('');
  const [formClassifica, setFormClassifica] = useState<string>('');
  const [formUf, setFormUf] = useState<string>('');
  const [formCidade, setFormCidade] = useState<string>('');
  const [formTextoEncerrado, setFormTextoEncerrado] = useState<string>('');
  const [formMotivoAjuste, setFormMotivoAjuste] = useState<string>('');
  const [recalcularAoSalvar, setRecalcularAoSalvar] = useState<boolean>(false);

  const itemsPerPage = 12;

  const fetchAuditData = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { includeCatalogs: true };
      if (campanhaId) {
        params.campanhaId = campanhaId;
      }
      if (selectedMonth && selectedMonth !== 'Campanha Inteira' && selectedMonth !== 'Média Final') {
        params.mesAno = selectedMonth;
      }
      if (idSupervisor && idSupervisor !== 'all') {
        params.idSupervisor = idSupervisor;
      }
      const resp = await api.get('/dashboard/chamados-sem-tecnico', { params });
      if (resp.data) {
        setData(resp.data);
      }
    } catch (err) {
      console.error('Erro ao buscar chamados sem técnico:', err);
      toast.error('Erro ao carregar auditoria de chamados.');
    } finally {
      setLoading(false);
    }
  }, [campanhaId, selectedMonth, idSupervisor]);

  useEffect(() => {
    if (!isOpen) {
      setEditingChamado(null);
      setConfirmDesconsiderar(false);
      setHouveAlteracaoSessao(false);
      return;
    }
    fetchAuditData();
  }, [isOpen, fetchAuditData]);

  const abrirDetalhesChamado = (item: ChamadoSemTecnicoItem) => {
    setEditingChamado(item);
    setConfirmDesconsiderar(false);
    setTecSearch('');
    setFormIdTecnico(item.idTecnico ? String(item.idTecnico) : '');
    setFormCtCodigo(item.ctCodigo || '');
    setFormEquipamento(isPlaceholderValue(item.equipamento) ? '' : item.equipamento);
    setFormProjeto(isPlaceholderValue(item.projeto) ? '' : item.projeto);
    setFormSlaStatus((item.slaStatus || '').toUpperCase());
    setFormClassifica(isPlaceholderValue(item.classificaChamado || item.causaPerda) ? '' : (item.classificaChamado || item.causaPerda));
    setFormUf(isPlaceholderValue(item.uf) ? '' : (item.uf || ''));
    setFormCidade(isPlaceholderValue(item.cidade) ? '' : (item.cidade || ''));
    setFormTextoEncerrado(isPlaceholderValue(item.textoEncerramento) ? '' : item.textoEncerramento);
    setFormMotivoAjuste(item.motivoAjuste || '');
  };

  const handleRecalcularCampanha = async (silentOnUnavailable = false) => {
    setRecalculating(true);
    try {
      const pythonUrl = getPythonApiUrl();
      const res = await axios.post(
        `${pythonUrl}/api/v1/calculo/campanha`,
        {},
        { headers: getPythonHeaders() }
      );
      if (res.data?.status === 'success') {
        toast.success('Pontuação da campanha recalculada com sucesso!');
        onChamadoAtualizado?.();
      }
    } catch (err) {
      console.error('Erro ao recalcular campanha:', err);
      if (!silentOnUnavailable) {
        toast.error('Ajuste salvo no banco, mas o serviço DataIngest não respondeu ao recálculo.');
      }
    } finally {
      setRecalculating(false);
    }
  };

  const handleSalvarAjuste = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingChamado || isReadOnly) return;

    const payload: Record<string, any> = {};
    if (formIdTecnico) payload.idTecnico = Number(formIdTecnico);
    if (formCtCodigo && formCtCodigo !== editingChamado.ctCodigo) payload.ctCodigo = formCtCodigo;
    if (formEquipamento.trim()) payload.equipamento = formEquipamento.trim();
    if (formProjeto.trim()) payload.projeto = formProjeto.trim();
    if (formSlaStatus === 'DENTRO' || formSlaStatus === 'FORA') payload.slaStatus = formSlaStatus;
    if (formClassifica.trim()) payload.classificaChamado = formClassifica.trim();
    if (formUf.trim()) payload.uf = formUf.trim();
    if (formCidade.trim()) payload.cidade = formCidade.trim();
    if (formTextoEncerrado.trim()) payload.textoEncerrado = formTextoEncerrado.trim();
    if (formMotivoAjuste.trim()) payload.motivoAjuste = formMotivoAjuste.trim();

    if (
      !payload.idTecnico &&
      !payload.ctCodigo &&
      !payload.equipamento &&
      !payload.projeto &&
      !payload.slaStatus &&
      !payload.classificaChamado &&
      !payload.uf &&
      !payload.cidade &&
      !payload.textoEncerrado
    ) {
      toast.error('Selecione o técnico ou altere ao menos um campo antes de salvar.');
      return;
    }

    setSaving(true);
    try {
      await api.patch(`/dashboard/chamados-sem-tecnico/${editingChamado.chamado}`, payload);
      toast.success(`Chamado ${editingChamado.chamado} atualizado com sucesso.`);
      setHouveAlteracaoSessao(true);
      setEditingChamado(null);
      await fetchAuditData();
      onChamadoAtualizado?.();

      if (recalcularAoSalvar) {
        await handleRecalcularCampanha(true);
      }
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'Falha ao salvar ajuste do chamado.';
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  const handleDesconsiderarChamado = async () => {
    if (!editingChamado || isReadOnly) return;
    setSaving(true);
    try {
      await api.patch(`/dashboard/chamados-sem-tecnico/${editingChamado.chamado}`, {
        desconsiderarAuditoria: true,
        motivoAjuste: formMotivoAjuste.trim() || 'Baixa administrativa desconsiderada pela Moderação',
      });
      toast.success(`Chamado ${editingChamado.chamado} desconsiderado da auditoria.`);
      setHouveAlteracaoSessao(true);
      setEditingChamado(null);
      setConfirmDesconsiderar(false);
      await fetchAuditData();
      onChamadoAtualizado?.();

      if (recalcularAoSalvar) {
        await handleRecalcularCampanha(true);
      }
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'Erro ao desconsiderar chamado.';
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  // Lista de UFs únicas para o filtro
  const ufsDisponiveis = useMemo(() => {
    const set = new Set<string>();
    data?.regioes?.forEach(r => r.uf && set.add(r.uf));
    data?.chamados?.forEach(c => c.uf && set.add(c.uf));
    return Array.from(set).sort();
  }, [data?.regioes, data?.chamados]);

  // Regiões filtradas
  const regioesFiltradas = useMemo(() => {
    if (!data?.regioes) return [];
    const q = searchTerm.trim().toLowerCase();
    return data.regioes.filter(r => {
      const matchUf = selectedUf === 'all' || r.uf === selectedUf;
      const matchSearch =
        !q ||
        r.atpNome.toLowerCase().includes(q) ||
        r.ctCodigo.toLowerCase().includes(q) ||
        r.uf.toLowerCase().includes(q);
      return matchUf && matchSearch;
    });
  }, [data?.regioes, selectedUf, searchTerm]);

  // Chamados individuais filtrados
  const chamadosFiltrados = useMemo(() => {
    if (!data?.chamados) return [];
    const q = searchTerm.trim().toLowerCase();
    return data.chamados.filter(c => {
      const ufChamado = c.uf || data.regioes.find(r => r.ctCodigo === c.ctCodigo)?.uf || '';
      const matchUf = selectedUf === 'all' || ufChamado === selectedUf;
      const matchSearch =
        !q ||
        c.chamado.toLowerCase().includes(q) ||
        (c.equipamento && c.equipamento.toLowerCase().includes(q)) ||
        (c.projeto && c.projeto.toLowerCase().includes(q)) ||
        (c.atpNome && c.atpNome.toLowerCase().includes(q)) ||
        (c.assistenciaNome && c.assistenciaNome.toLowerCase().includes(q)) ||
        (c.ctCodigo && c.ctCodigo.toLowerCase().includes(q)) ||
        (c.cidade && c.cidade.toLowerCase().includes(q)) ||
        (c.encdesc && c.encdesc.toLowerCase().includes(q));
      return matchUf && matchSearch;
    });
  }, [data?.chamados, data?.regioes, selectedUf, searchTerm]);

  // Paginação
  const totalPages = Math.max(1, Math.ceil(chamadosFiltrados.length / itemsPerPage));
  const chamadosPaginados = useMemo(() => {
    const start = (currentPage - 1) * itemsPerPage;
    return chamadosFiltrados.slice(start, start + itemsPerPage);
  }, [chamadosFiltrados, currentPage]);

  // Técnicos ordenados para o chamado em edição (técnicos da base primeiro)
  const tecnicosSeparados = useMemo(() => {
    const todos = data?.tecnicosDisponiveis || [];
    const q = tecSearch.trim().toLowerCase();
    const ctAlvo = (formCtCodigo || editingChamado?.ctCodigo || '').trim();

    const filtrados = todos.filter(t => {
      if (!q) return true;
      return (
        t.nomeCompleto.toLowerCase().includes(q) ||
        t.matricula.toLowerCase().includes(q) ||
        t.ctCodigo.toLowerCase().includes(q) ||
        t.atpNome.toLowerCase().includes(q)
      );
    });

    const daBase: TecnicoCatalogoItem[] = [];
    const outrasBases: TecnicoCatalogoItem[] = [];
    filtrados.forEach(t => {
      const pertenceBase = Boolean(
        ctAlvo && (t.ctCodigo === ctAlvo || (Array.isArray(t.ctBases) && t.ctBases.includes(ctAlvo)))
      );
      if (pertenceBase) daBase.push(t);
      else outrasBases.push(t);
    });

    return { daBase, outrasBases };
  }, [data?.tecnicosDisponiveis, tecSearch, formCtCodigo, editingChamado?.ctCodigo]);

  if (!isOpen) return null;

  const missingSet = new Set(editingChamado?.camposFaltantes || []);

  return (
    <div className="fixed inset-0 lg:left-64 z-30 flex items-end sm:items-center justify-center bg-black/60 backdrop-blur-md p-0 sm:p-4 overflow-y-auto scrollbar-hide animate-in fade-in duration-200">
      <div className="relative w-full max-w-6xl glass-bento border border-light-borderStrong dark:border-border rounded-t-2xl sm:rounded-2xl shadow-2xl overflow-hidden flex flex-col h-[92vh] sm:h-auto sm:max-h-[90vh]">

        {/* Header do Modal */}
        <div className="flex items-center justify-between p-4 sm:p-6 border-b border-light-border dark:border-border bg-light-surface dark:bg-input-bg/80">
          <div className="flex items-center space-x-3 min-w-0">
            <div className="p-2.5 rounded-xl bg-amber-500/15 text-amber-500 border border-amber-500/30 shrink-0">
              <UserX size={22} />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-base sm:text-xl font-bold text-light-text-main dark:text-text-main truncate">
                  {editingChamado ? `Ajuste de Chamado #${editingChamado.chamado}` : 'Chamados sem Técnico Atribuído'}
                </h2>
                <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30">
                  Auditoria Operacional
                </span>
                {isReadOnly && (
                  <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-primary/15 text-primary border border-primary/30 inline-flex items-center gap-1">
                    <Eye size={10} /> Somente Consulta
                  </span>
                )}
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted mt-0.5">
                {editingChamado
                  ? 'Analise os dados de origem e preencha ou corrija as informações ausentes.'
                  : 'Atendimentos concluídos na base sem técnico executor vinculado (nulos ou NÃO DEFINIDO).'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl bg-light-buttonBg dark:bg-buttonBg border border-light-borderStrong dark:border-border text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover transition-all cursor-pointer shrink-0"
            title="Fechar Modal"
          >
            <X size={20} />
          </button>
        </div>

        {/* MODO 1: RESUMO + LISTAGEM */}
        {!editingChamado ? (
          <>
            {/* Resumo de Cards */}
            {data && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 p-4 sm:p-6 sm:pb-2">
                <div className="bg-light-surface-elevated dark:bg-input-bg p-3.5 rounded-xl border border-light-borderStrong dark:border-border">
                  <p className="text-xs font-medium text-light-text-muted dark:text-text-muted">Total sem Técnico</p>
                  <p className="text-2xl font-bold text-light-text-main dark:text-text-main mt-0.5">
                    {data.totalGeral}
                  </p>
                </div>
                <div className="bg-light-surface-elevated dark:bg-input-bg p-3.5 rounded-xl border border-light-borderStrong dark:border-border">
                  <p className="text-xs font-medium text-light-text-muted dark:text-text-muted">Bases Impactadas</p>
                  <p className="text-2xl font-bold text-primary mt-0.5">
                    {data.totalBasesAfetadas}
                  </p>
                </div>
                <div className="bg-light-surface-elevated dark:bg-input-bg p-3.5 rounded-xl border border-light-borderStrong dark:border-border">
                  <p className="text-xs font-medium text-light-text-muted dark:text-text-muted">Dentro do SLA</p>
                  <p className="text-2xl font-bold text-status-success mt-0.5">
                    {data.regioes.reduce((acc, r) => acc + r.dentroSla, 0)}
                  </p>
                </div>
                <div className="bg-light-surface-elevated dark:bg-input-bg p-3.5 rounded-xl border border-light-borderStrong dark:border-border">
                  <p className="text-xs font-medium text-light-text-muted dark:text-text-muted">Fora do SLA</p>
                  <p className="text-2xl font-bold text-status-danger mt-0.5">
                    {data.regioes.reduce((acc, r) => acc + r.foraSla, 0)}
                  </p>
                </div>
              </div>
            )}

            {/* Barra de Filtros e Abas */}
            <div className="px-4 sm:px-6 pt-3 pb-4 flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-light-border dark:border-border">
              <div className="inline-flex bg-light-surface-elevated dark:bg-input-bg p-1 rounded-xl border border-light-borderStrong dark:border-border self-start">
                <button
                  type="button"
                  onClick={() => { setActiveTab('regioes'); setCurrentPage(1); }}
                  className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                    activeTab === 'regioes'
                      ? 'bg-primary text-white dark:text-slate-950 shadow-sm'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Visão por Região / Base ({regioesFiltradas.length})
                </button>
                <button
                  type="button"
                  onClick={() => { setActiveTab('extrato'); setCurrentPage(1); }}
                  className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                    activeTab === 'extrato'
                      ? 'bg-primary text-white dark:text-slate-950 shadow-sm'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Extrato Geral ({chamadosFiltrados.length})
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={selectedUf}
                  onChange={(e) => { setSelectedUf(e.target.value); setCurrentPage(1); }}
                  className="bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all cursor-pointer"
                >
                  <option value="all">Todas as Regiões (UFs)</option>
                  {ufsDisponiveis.map(uf => (
                    <option key={uf} value={uf}>{uf}</option>
                  ))}
                </select>

                <div className="relative flex-1 sm:w-64">
                  <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-light-text-muted dark:text-text-muted" />
                  <input
                    type="text"
                    placeholder="Buscar chamado, base, CT, cidade..."
                    value={searchTerm}
                    onChange={(e) => { setSearchTerm(e.target.value); setCurrentPage(1); }}
                    className="w-full pl-8 pr-3 py-1.5 bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-full focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30 transition-all placeholder:text-light-text-muted dark:placeholder:text-text-muted/60"
                  />
                </div>
              </div>
            </div>

            {/* Conteúdo Principal */}
            <div className="flex-1 overflow-y-auto scrollbar-hide p-4 sm:p-6 pt-3">
              {loading ? (
                <div className="flex flex-col items-center justify-center py-16 text-light-text-muted dark:text-text-muted">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mb-3" />
                  <p className="text-sm">Carregando auditoria de chamados sem técnico...</p>
                </div>
              ) : activeTab === 'regioes' ? (
                <div className="overflow-x-auto scrollbar-hide border border-light-borderStrong dark:border-border rounded-xl">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="bg-light-surface-elevated dark:bg-background/70 border-b border-light-borderStrong dark:border-border/60 text-light-text-muted dark:text-text-muted uppercase text-[10px] tracking-wider">
                        <th className="py-3 px-4">UF / Região</th>
                        <th className="py-3 px-4">Base ATP</th>
                        <th className="py-3 px-4">Código CT</th>
                        <th className="py-3 px-4 text-center">Volume Total</th>
                        <th className="py-3 px-4 text-center">Dentro SLA</th>
                        <th className="py-3 px-4 text-center">Fora SLA</th>
                        <th className="py-3 px-4 text-center">Taxa SLA</th>
                        <th className="py-3 px-4 text-right">Ação</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-light-border dark:divide-border/40 text-light-text-main dark:text-text-main">
                      {regioesFiltradas.length === 0 ? (
                        <tr>
                          <td colSpan={8} className="text-center py-10 text-light-text-muted dark:text-text-muted">
                            Nenhum chamado pendente sem técnico encontrado para este filtro.
                          </td>
                        </tr>
                      ) : (
                        regioesFiltradas.map((r, idx) => (
                          <tr key={`${r.ctCodigo}-${r.uf}-${idx}`} className="hover:bg-light-surface-hover dark:hover:bg-surface-hover transition-colors">
                            <td className="py-3 px-4 font-bold">
                              <span className="inline-flex items-center gap-1.5">
                                <MapPin size={13} className="text-primary" />
                                <span>{r.uf}</span>
                              </span>
                            </td>
                            <td className="py-3 px-4 font-medium">{r.atpNome}</td>
                            <td className="py-3 px-4 font-mono text-light-text-muted dark:text-text-muted">{r.ctCodigo}</td>
                            <td className="py-3 px-4 text-center font-bold">{r.totalChamados}</td>
                            <td className="py-3 px-4 text-center text-status-success font-semibold">{r.dentroSla}</td>
                            <td className="py-3 px-4 text-center text-status-danger font-semibold">{r.foraSla}</td>
                            <td className="py-3 px-4 text-center">
                              <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                                r.percSla >= 90
                                  ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30'
                                  : 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border border-rose-500/30'
                              }`}>
                                {r.percSla !== undefined ? `${r.percSla.toFixed(2)}%` : '0.00%'}
                              </span>
                            </td>
                            <td className="py-3 px-4 text-right">
                              <button
                                type="button"
                                onClick={() => {
                                  setSelectedUf(r.uf);
                                  setSearchTerm(r.ctCodigo);
                                  setActiveTab('extrato');
                                  setCurrentPage(1);
                                }}
                                className="inline-flex items-center gap-1 text-[11px] text-primary font-semibold hover:underline cursor-pointer"
                              >
                                <span>Ver Extrato</span>
                                <ArrowRight size={12} />
                              </button>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="overflow-x-auto scrollbar-hide border border-light-borderStrong dark:border-border rounded-xl">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="bg-light-surface-elevated dark:bg-background/70 border-b border-light-borderStrong dark:border-border/60 text-light-text-muted dark:text-text-muted uppercase text-[10px] tracking-wider">
                          <th className="py-3 px-3">Chamado</th>
                          <th className="py-3 px-3">Data / Hora FT</th>
                          <th className="py-3 px-3">Base / Localidade</th>
                          <th className="py-3 px-3">Equipamento / Material</th>
                          <th className="py-3 px-3 text-center">SLA</th>
                          <th className="py-3 px-3">Origem &amp; Pendências</th>
                          <th className="py-3 px-3 text-right">Ação</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-light-border dark:divide-border/40 text-light-text-main dark:text-text-main">
                        {chamadosPaginados.length === 0 ? (
                          <tr>
                            <td colSpan={7} className="text-center py-10 text-light-text-muted dark:text-text-muted">
                              Nenhum chamado encontrado com os critérios de busca.
                            </td>
                          </tr>
                        ) : (
                          chamadosPaginados.map((c) => {
                            const faltantes = c.camposFaltantes || [];
                            return (
                              <tr key={c.chamado} className="hover:bg-light-surface-hover dark:hover:bg-surface-hover transition-colors align-top">
                                <td className="py-3 px-3 whitespace-nowrap">
                                  <span className="font-mono font-bold text-light-text-main dark:text-text-main block">
                                    {c.chamado}
                                  </span>
                                  {c.projeto && (
                                    <span className="text-[10px] text-light-text-muted dark:text-text-muted font-mono">
                                      {c.projeto}
                                    </span>
                                  )}
                                </td>
                                <td className="py-3 px-3 text-light-text-muted dark:text-text-muted whitespace-nowrap">
                                  {formatDateTime(c.dataFt)}
                                </td>
                                <td className="py-3 px-3">
                                  <span className="font-semibold block">{c.atpNome || c.assistenciaNome}</span>
                                  <span className="text-[10px] text-light-text-muted dark:text-text-muted font-mono">
                                    CT {c.ctCodigo} · {[c.cidade, c.uf].filter(Boolean).join(' / ')}
                                  </span>
                                </td>
                                <td className="py-3 px-3 max-w-[220px]">
                                  <span className="font-semibold block">{c.equipamento || 'NÃO DEFINIDO'}</span>
                                  {c.materialDescricao && (
                                    <span className="text-[10px] text-light-text-muted dark:text-text-muted line-clamp-2" title={c.materialDescricao}>
                                      {c.materialDescricao}
                                    </span>
                                  )}
                                </td>
                                <td className="py-3 px-3 text-center whitespace-nowrap">
                                  <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] uppercase ${
                                    (c.slaStatus || '').toLowerCase() === 'dentro'
                                      ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30'
                                      : 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border border-rose-500/30'
                                  }`}>
                                    {c.slaStatus || 'NÃO DEFINIDO'}
                                  </span>
                                </td>
                                <td className="py-3 px-3 max-w-[240px]">
                                  {c.encdesc && (
                                    <span className="inline-block text-[10px] font-semibold px-2 py-0.5 rounded-md bg-light-surface-elevated dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-secondary dark:text-text-secondary mb-1">
                                      {c.encdesc}
                                    </span>
                                  )}
                                  <div className="flex flex-wrap gap-1">
                                    {faltantes.map(f => (
                                      <span
                                        key={f}
                                        className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30"
                                      >
                                        {CAMPO_LABELS[f] || f}
                                      </span>
                                    ))}
                                  </div>
                                </td>
                                <td className="py-3 px-3 text-right whitespace-nowrap">
                                  <button
                                    type="button"
                                    onClick={() => abrirDetalhesChamado(c)}
                                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-bold bg-primary/15 text-primary border border-primary/30 hover:bg-primary hover:text-white dark:hover:text-slate-950 transition-all cursor-pointer"
                                  >
                                    <Wrench size={12} />
                                    <span>{isReadOnly ? 'Ver Detalhes' : 'Ver e Ajustar'}</span>
                                  </button>
                                </td>
                              </tr>
                            );
                          })
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* Paginação */}
                  {totalPages > 1 && (
                    <div className="flex items-center justify-between pt-2">
                      <span className="text-xs text-light-text-muted dark:text-text-muted">
                        Página {currentPage} de {totalPages} ({chamadosFiltrados.length} chamados)
                      </span>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                          disabled={currentPage === 1}
                          className="px-3 py-1 bg-light-buttonBg dark:bg-buttonBg border border-light-borderStrong dark:border-border rounded-xl text-xs text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main disabled:opacity-40 disabled:cursor-not-allowed transition-all cursor-pointer"
                        >
                          Anterior
                        </button>
                        <button
                          type="button"
                          onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                          disabled={currentPage === totalPages}
                          className="px-3 py-1 bg-light-buttonBg dark:bg-buttonBg border border-light-borderStrong dark:border-border rounded-xl text-xs text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main disabled:opacity-40 disabled:cursor-not-allowed transition-all cursor-pointer"
                        >
                          Próxima
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        ) : (
          /* MODO 2: VISUALIZAÇÃO DETALHADA E FORMULÁRIO DE AJUSTE */
          <form onSubmit={handleSalvarAjuste} className="flex-1 overflow-y-auto scrollbar-hide p-4 sm:p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={() => { setEditingChamado(null); setConfirmDesconsiderar(false); }}
                className="inline-flex items-center gap-1.5 text-xs font-bold text-primary hover:underline cursor-pointer"
              >
                <ArrowLeft size={14} />
                <span>Voltar ao Extrato</span>
              </button>

              <div className="flex flex-wrap items-center gap-1.5">
                {editingChamado.encdesc && (
                  <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-light-surface-elevated dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-secondary dark:text-text-secondary">
                    {editingChamado.encdesc}
                  </span>
                )}
                {(editingChamado.camposFaltantes || []).map(f => (
                  <span
                    key={f}
                    className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30 inline-flex items-center gap-1"
                  >
                    <AlertTriangle size={11} />
                    Falta: {CAMPO_LABELS[f] || f}
                  </span>
                ))}
              </div>
            </div>

            {/* Bloco 1: Contexto de Origem (Somente Leitura) */}
            <div className="bg-light-surface-elevated dark:bg-input-bg/70 border border-light-borderStrong dark:border-border rounded-xl p-4 space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
                <Info size={14} className="text-primary" />
                <span>Dados Registrados na Origem (Databricks / Base DL)</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div>
                  <span className="text-light-text-muted dark:text-text-muted block">Data / Hora FT</span>
                  <span className="font-semibold text-light-text-main dark:text-text-main">
                    {formatDateTime(editingChamado.dataFt)}
                  </span>
                </div>
                <div>
                  <span className="text-light-text-muted dark:text-text-muted block">Segmento / Série</span>
                  <span className="font-semibold text-light-text-main dark:text-text-main font-mono">
                    {[editingChamado.segmento, editingChamado.serie].filter(Boolean).join(' · ') || '-'}
                  </span>
                </div>
                <div className="sm:col-span-2">
                  <span className="text-light-text-muted dark:text-text-muted block">Material / Descrição</span>
                  <span className="font-semibold text-light-text-main dark:text-text-main">
                    {editingChamado.materialDescricao || '-'}
                  </span>
                </div>
                <div className="sm:col-span-2">
                  <span className="text-light-text-muted dark:text-text-muted block">Assistência Técnica na Origem</span>
                  <span className="font-semibold text-light-text-main dark:text-text-main">
                    {editingChamado.assistenciaNome} (CT {editingChamado.ctCodigo})
                  </span>
                </div>
                <div className="sm:col-span-2">
                  <span className="text-light-text-muted dark:text-text-muted block">Ocorrência / Localidade</span>
                  <span className="font-semibold text-light-text-main dark:text-text-main">
                    {editingChamado.ocorrenciaChamado || 'NÃO DEFINIDO'} · {[editingChamado.bairro, editingChamado.cidade, editingChamado.uf].filter(Boolean).join(', ')}
                  </span>
                </div>
              </div>
            </div>

            {/* Bloco 2: Campos Ajustáveis */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Seleção de Técnico */}
              <div className={`md:col-span-2 p-4 rounded-xl border ${
                missingSet.has('tecnico')
                  ? 'border-amber-500/40 bg-amber-500/5'
                  : 'border-light-borderStrong dark:border-border bg-light-surface-elevated/50 dark:bg-input-bg/40'
              }`}>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2">
                  <label className="text-xs font-bold text-light-text-main dark:text-text-main flex items-center gap-2">
                    <span>Técnico Executor Atribuído</span>
                    {missingSet.has('tecnico') && (
                      <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                        Obrigatório corrigir ({editingChamado.tecnicoNome || 'Nulo'})
                      </span>
                    )}
                  </label>
                  <div className="relative sm:w-64">
                    <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-light-text-muted dark:text-text-muted" />
                    <input
                      type="text"
                      disabled={isReadOnly}
                      placeholder="Filtrar técnico por nome ou matrícula..."
                      value={tecSearch}
                      onChange={(e) => setTecSearch(e.target.value)}
                      className="w-full pl-8 pr-3 py-1.5 bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-lg focus:outline-none focus:border-primary"
                    />
                  </div>
                </div>
                <select
                  disabled={isReadOnly}
                  value={formIdTecnico}
                  onChange={(e) => setFormIdTecnico(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2.5 outline-none focus:border-primary focus:ring-1 focus:ring-primary cursor-pointer disabled:opacity-60"
                >
                  <option value="">— Selecione o técnico responsável —</option>
                  {tecnicosSeparados.daBase.length > 0 && (
                    <optgroup label={`Técnicos ativos desta base (CT ${formCtCodigo || editingChamado.ctCodigo})`}>
                      {tecnicosSeparados.daBase.map(t => (
                        <option key={t.idTecnico} value={t.idTecnico}>
                          {t.nomeCompleto} ({t.matricula || 'S/Mat'}) — {t.ctCodigo}
                        </option>
                      ))}
                    </optgroup>
                  )}
                  {tecnicosSeparados.outrasBases.length > 0 && (
                    <optgroup label="Outros técnicos ativos da operação">
                      {tecnicosSeparados.outrasBases.map(t => (
                        <option key={t.idTecnico} value={t.idTecnico}>
                          {t.nomeCompleto} ({t.matricula || 'S/Mat'}) — {t.ctCodigo} {t.uf ? `(${t.uf})` : ''}
                        </option>
                      ))}
                    </optgroup>
                  )}
                </select>
              </div>

              {/* Base ATP / CT */}
              <div className={missingSet.has('base') ? 'p-3 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}>
                <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">
                  Base ATP / Código CT
                </label>
                <select
                  disabled={isReadOnly}
                  value={formCtCodigo}
                  onChange={(e) => setFormCtCodigo(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60"
                >
                  {!formCtCodigo && <option value="">— Selecione a Base ATP —</option>}
                  {(data?.basesDisponiveis || []).map(b => (
                    <option key={b.ctCodigo} value={b.ctCodigo}>
                      {b.ctCodigo} · {b.nomeAtp || b.atpResumidas} ({b.uf})
                    </option>
                  ))}
                </select>
              </div>

              {/* Status SLA */}
              <div className={missingSet.has('slaStatus') ? 'p-3 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}>
                <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">
                  Status SLA
                </label>
                <select
                  disabled={isReadOnly}
                  value={formSlaStatus}
                  onChange={(e) => setFormSlaStatus(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60"
                >
                  <option value="">— Não definido —</option>
                  <option value="DENTRO">DENTRO</option>
                  <option value="FORA">FORA</option>
                </select>
              </div>

              {/* Equipamento */}
              <div className={missingSet.has('equipamento') ? 'p-3 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}>
                <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">
                  Equipamento
                </label>
                <input
                  type="text"
                  disabled={isReadOnly}
                  list="equipamentos-auditoria-list"
                  placeholder="Ex: SMARTPHONE, NOTEBOOK, DESKTOP..."
                  value={formEquipamento}
                  onChange={(e) => setFormEquipamento(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60"
                />
                <datalist id="equipamentos-auditoria-list">
                  {EQUIPAMENTOS_SUGESTAO.map(eq => (
                    <option key={eq} value={eq} />
                  ))}
                </datalist>
              </div>

              {/* Projeto */}
              <div className={missingSet.has('projeto') ? 'p-3 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}>
                <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">
                  Projeto
                </label>
                <input
                  type="text"
                  disabled={isReadOnly}
                  placeholder="Ex: H3-04207"
                  value={formProjeto}
                  onChange={(e) => setFormProjeto(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60 font-mono"
                />
              </div>

              {/* Classificação / Causa */}
              <div>
                <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">
                  Classificação / Causa de Perda
                </label>
                <input
                  type="text"
                  disabled={isReadOnly}
                  list="classificacao-auditoria-list"
                  placeholder="Ex: DENTRO DO SLA, PERFORMANCE FALHA GESTAO..."
                  value={formClassifica}
                  onChange={(e) => setFormClassifica(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60"
                />
                <datalist id="classificacao-auditoria-list">
                  {CLASSIFICACOES_SUGESTAO.map(cl => (
                    <option key={cl} value={cl} />
                  ))}
                </datalist>
              </div>

              {/* UF e Cidade */}
              <div className="grid grid-cols-3 gap-2">
                <div className={missingSet.has('uf') ? 'p-1.5 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}>
                  <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">UF</label>
                  <input
                    type="text"
                    maxLength={2}
                    disabled={isReadOnly}
                    placeholder="SC"
                    value={formUf}
                    onChange={(e) => setFormUf(e.target.value.toUpperCase())}
                    className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60 uppercase font-mono"
                  />
                </div>
                <div className={`col-span-2 ${missingSet.has('cidade') ? 'p-1.5 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}`}>
                  <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">Município</label>
                  <input
                    type="text"
                    disabled={isReadOnly}
                    placeholder="Ex: SÃO JOSÉ"
                    value={formCidade}
                    onChange={(e) => setFormCidade(e.target.value)}
                    className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60"
                  />
                </div>
              </div>

              {/* Texto de Encerramento */}
              <div className={`md:col-span-2 ${missingSet.has('textoEncerramento') ? 'p-3 rounded-xl border border-amber-500/40 bg-amber-500/5' : ''}`}>
                <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5 flex items-center gap-2">
                  <span>Texto de Encerramento</span>
                  {missingSet.has('textoEncerramento') && (
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                      Ausente / NÃO DEFINIDO na origem
                    </span>
                  )}
                </label>
                <textarea
                  rows={3}
                  disabled={isReadOnly}
                  placeholder="Descreva o atendimento / solução executada..."
                  value={formTextoEncerrado}
                  onChange={(e) => setFormTextoEncerrado(e.target.value)}
                  className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary disabled:opacity-60"
                />
              </div>

              {/* Motivo de Auditoria */}
              {!isReadOnly && (
                <div className="md:col-span-2">
                  <label className="block text-xs font-bold text-light-text-main dark:text-text-main mb-1.5">
                    Motivo / Observação da Auditoria (opcional — registrado no histórico)
                  </label>
                  <input
                    type="text"
                    placeholder="Ex: Confirmado com supervisor que o atendimento backup foi realizado pelo técnico..."
                    value={formMotivoAjuste}
                    onChange={(e) => setFormMotivoAjuste(e.target.value)}
                    className="w-full bg-white dark:bg-input-bg border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main text-xs rounded-xl px-3 py-2 outline-none focus:border-primary"
                  />
                </div>
              )}
            </div>

            {/* Rodapé de Ações do Formulário */}
            {!isReadOnly && (
              <div className="pt-3 border-t border-light-border dark:border-border flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-2">
                  <label className="inline-flex items-center gap-2 text-xs text-light-text-secondary dark:text-text-secondary cursor-pointer select-none">
                    <input
                      type="checkbox"
                      checked={recalcularAoSalvar}
                      onChange={(e) => setRecalcularAoSalvar(e.target.checked)}
                      className="rounded border-light-borderStrong dark:border-border text-primary focus:ring-primary cursor-pointer"
                    />
                    <span>Recalcular pontuação da campanha automaticamente após salvar</span>
                  </label>
                  <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                    Os ajustes ficam protegidos em auditoria para que futuras cargas do Databricks não os sobrescrevam.
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-end gap-2">
                  {!confirmDesconsiderar ? (
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => setConfirmDesconsiderar(true)}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 transition-all cursor-pointer disabled:opacity-50"
                    >
                      <Trash2 size={13} />
                      <span>Desconsiderar da Auditoria</span>
                    </button>
                  ) : (
                    <div className="inline-flex items-center gap-1.5 bg-rose-500/10 border border-rose-500/40 rounded-xl px-2.5 py-1">
                      <span className="text-[11px] font-bold text-rose-600 dark:text-rose-300">Confirmar expurgo?</span>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={handleDesconsiderarChamado}
                        className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-rose-600 text-white hover:bg-rose-500 cursor-pointer disabled:opacity-50"
                      >
                        Sim, expurgar
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => setConfirmDesconsiderar(false)}
                        className="px-2 py-1 rounded-lg text-[11px] font-semibold text-light-text-muted dark:text-text-muted hover:underline cursor-pointer"
                      >
                        Não
                      </button>
                    </div>
                  )}

                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => { setEditingChamado(null); setConfirmDesconsiderar(false); }}
                    className="px-4 py-2 rounded-xl bg-light-buttonBg dark:bg-buttonBg border border-light-borderStrong dark:border-border text-xs font-semibold text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main cursor-pointer"
                  >
                    Cancelar
                  </button>

                  <button
                    type="submit"
                    disabled={saving || recalculating}
                    className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl bg-primary text-white dark:text-slate-950 text-xs font-bold hover:brightness-110 transition-all cursor-pointer disabled:opacity-50"
                  >
                    <Save size={14} />
                    <span>{saving ? 'Salvando...' : 'Salvar Ajuste'}</span>
                  </button>
                </div>
              </div>
            )}
          </form>
        )}

        {/* Footer Principal */}
        <div className="p-4 bg-light-surface dark:bg-input-bg/80 border-t border-light-border dark:border-border flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-light-text-muted dark:text-text-muted">
          <div className="flex items-center gap-1.5">
            <ShieldAlert size={14} className="text-amber-500 shrink-0" />
            <span>
              Estes chamados impactam o SLA da Base coletiva, mas não pontuam individualmente para nenhum técnico até serem atribuídos.
            </span>
          </div>
          <div className="flex items-center gap-2 self-end sm:self-auto">
            {!isReadOnly && houveAlteracaoSessao && !editingChamado && (
              <button
                type="button"
                disabled={recalculating}
                onClick={() => handleRecalcularCampanha(false)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary/15 text-primary border border-primary/30 hover:bg-primary hover:text-white dark:hover:text-slate-950 font-bold transition-all cursor-pointer disabled:opacity-50"
              >
                <RefreshCw size={13} className={recalculating ? 'animate-spin' : ''} />
                <span>{recalculating ? 'Recalculando...' : 'Recalcular Campanha'}</span>
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="px-5 py-2 rounded-xl bg-light-buttonBg dark:bg-buttonBg border border-light-borderStrong dark:border-white/10 text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-white/20 hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-text-main dark:hover:text-text-main font-semibold transition-all cursor-pointer"
            >
              Fechar
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
