import React, { useState, useEffect, useMemo } from 'react';
import { 
  X, 
  Search, 
  Cpu, 
  Package, 
  Layers, 
  Calendar, 
  User, 
  Building2, 
  CheckCircle2, 
  Filter, 
  Clock,
  Wrench,
  FileText
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuthStore } from '../../store/authStore';
import { toTitleCase } from '../../utils/stringFormatters';

export interface PecaAplicadaDTO {
  chamado: string;
  ft: string;
  tipoEquipamento: string;
  acao: string;
  codSolicDesc: string;
  codAplicDesc: string;
  subgrupo?: string;
  grupoMercadoria: string;
  grupoMercadoriaDesc: string;
  tecnicoNome: string;
  projeto: string;
  assistenciaCidade: string;
  ocorrenciaChamado: string;
  textoEncerrado: string;
}

export interface PecaConsolidadaItem {
  key: string;
  nomePeca: string;
  codSolicDesc?: string;
  grupoMercadoriaDesc?: string;
  categoria: string;
  acao: string;
  quantidade: number;
}

export interface ChamadoPecaAgrupado {
  chamado: string;
  ft: string;
  tecnicoNome: string;
  tipoEquipamento: string;
  projeto: string;
  assistenciaCidade: string;
  textoEncerrado: string;
  totalPecas: number;
  pecas: PecaConsolidadaItem[];
}

interface ModalChamadosPecasProps {
  isOpen: boolean;
  onClose: () => void;
  tecnicoId?: number | null;
  tecnicoNome?: string;
  selectedMonth?: string;
  percentualConsumo?: number;
  pontosPecas?: number;
  equipe?: string;
  idSupervisor?: number;
  segmento?: string;
}

// Helper de formatação de data e hora no padrão 'DD/MM/AAAA HH:mm'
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

// Helper de formatação de mês/ano
const formatMesAno = (mesAnoStr?: string | null): string => {
  if (!mesAnoStr) return 'Campanha Completa';
  const str = mesAnoStr.trim();
  if (str === '2026-07' || str.toLowerCase().includes('jul')) return 'Julho / 2026';
  if (str === '2026-08' || str.toLowerCase().includes('ago')) return 'Agosto / 2026';
  if (str === '2026-09' || str.toLowerCase().includes('set')) return 'Setembro / 2026';
  if (str === '2026-10' || str.toLowerCase().includes('out')) return 'Outubro / 2026';
  return str;
};

// Helper de classificação de segmento de projeto: Governo ou Corporativo
const formatProjeto = (proj?: string | null, chamado?: string | null): 'Governo' | 'Corporativo' => {
  const p = (proj || '').toUpperCase().trim();
  const ch = (chamado || '').trim();
  if (
    p.includes('GOV') || 
    p.startsWith('H3-') || 
    p.includes('EDUC') || 
    ch.startsWith('7001') || 
    ch.startsWith('8001') || 
    ch.startsWith('2149') || 
    ch.startsWith('2150') || 
    ch.startsWith('2132') || 
    ch.startsWith('2146') || 
    ch.startsWith('2147') || 
    ch.startsWith('2140') || 
    ch.startsWith('2141') || 
    ch.startsWith('2144')
  ) {
    return 'Governo';
  }
  return 'Corporativo';
};

const isPecaEstruturalOuAcessorio = (desc: string): boolean =>
  /(TAMPA|COVER|MOLDURA|BEZEL|CARCACA|CARCAÇA|PALMREST|GABINETE|TOP CASE|BOTTOM CASE|DOBRADIC|DOBRADIÇ|HINGE|BRACKET|CADDY|GAVETA|TECLAD|BOTAO|BOTÃO|ADESIV|SUPORTE|\bADES|\bCABO\b|\bCABLE\b|\bFLAT\b)/i.test(desc);

// Helper de segmentação por grupo de peça elegível da campanha
const categorizarPeca = (item: PecaAplicadaDTO): string => {
  const sub = (item.subgrupo || '').toUpperCase();
  const desc = (item.codAplicDesc || item.codSolicDesc || '').toUpperCase();
  const grupo = (item.grupoMercadoriaDesc || '').toUpperCase();
  const equip = (item.tipoEquipamento || '').toUpperCase();

  if (desc && isPecaEstruturalOuAcessorio(desc)) return 'OUTROS';

  // 1. Placa Mãe
  if (
    ['PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA', 'PLM DE TABLET'].includes(grupo) ||
    (grupo === 'PLM SMARTPHN P I' && ['SMART2CHIP', 'MESG2CHIP'].includes(equip)) ||
    (['PLACA MÃE', 'PLACA MAE', 'PLM'].includes(sub) && !['TRM1CIELO', 'TRM2CIELO', 'URNA'].includes(equip)) ||
    (desc.startsWith('PLM ') && !['TRM1CIELO', 'TRM2CIELO', 'URNA'].includes(equip))
  ) return 'PLM';

  // 2. SSD
  if (
    grupo === 'SSD' ||
    sub === 'SSD' ||
    (desc.startsWith('SSD ') && !desc.startsWith('SUPORTE'))
  ) return 'SSD';

  // 3. HD
  if (
    grupo === 'HARD DISK' ||
    ((sub === 'HD' || sub === 'HDD') && !desc.includes('LCD') && !desc.includes('DISPLAY')) ||
    desc.startsWith('HDD ')
  ) return 'HD';

  // 4. Tela LCD
  if (
    ['LCD DE NOTEBOOK', 'PAINEL LCD'].includes(grupo) ||
    (grupo === 'COMPONENTES TABLET' && (desc.includes('FRONTAL') || desc.includes('LCD') || desc.includes('TOUCH'))) ||
    (['SMART2CHIP', 'MESG2CHIP'].includes(equip) && (desc.includes('FRONTAL') || desc.includes('LCD'))) ||
    ((sub.includes('TELA') || sub.includes('LCD')) && !['TRM1CIELO', 'TRM2CIELO', 'URNA'].includes(equip) && !desc.startsWith('CABO') && !desc.startsWith('ADES')) ||
    (desc.startsWith('LCD ') && !['TRM1CIELO', 'TRM2CIELO', 'URNA'].includes(equip) && !desc.startsWith('CABO') && !desc.startsWith('ADES')) ||
    (desc.startsWith('DISPLAY ') && !['TRM1CIELO', 'TRM2CIELO', 'URNA'].includes(equip))
  ) return 'TELA';

  // Fallbacks de consistência
  if (sub.includes('SSD') || desc.includes('SSD') || grupo.includes('SSD')) return 'SSD';
  if (grupo.includes('HARD DISK') || sub.includes('HD') || desc.startsWith('HD ')) return 'HD';
  if (grupo.includes('PLACA') || sub.includes('PLACA') || desc.includes('PLACA') || desc.includes('PLM')) return 'PLM';
  if (grupo.includes('LCD') || sub.includes('LCD') || desc.includes('LCD') || desc.includes('FRONTAL') || desc.includes('TELA')) return 'TELA';

  return 'OUTROS';
};

export default function ModalChamadosPecas({
  isOpen,
  onClose,
  tecnicoId,
  tecnicoNome = 'Técnico',
  selectedMonth,
  percentualConsumo = 0,
  pontosPecas = 15.0,
  equipe,
  idSupervisor,
  segmento
}: ModalChamadosPecasProps) {
  const user = useAuthStore(state => state.user);
  const role = (user?.role || '').toUpperCase();
  const isSupervisorOrAdmin = ['SUPERVISOR', 'MODERADOR', 'GERENTE', 'ADMIN', 'ROLE_SUPERVISOR', 'ROLE_MODERADOR', 'ROLE_GERENTE', 'ROLE_ADMIN'].includes(role);

  const [pecas, setPecas] = useState<PecaAplicadaDTO[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [categoriaFiltro, setCategoriaFiltro] = useState<'TODAS' | 'TELA' | 'SSD' | 'HD' | 'PLM'>('TODAS');

  const targetId = (tecnicoId !== undefined && tecnicoId !== null)
    ? tecnicoId
    : ((user as any)?.idTecnico || (user as any)?.id || (user as any)?.tecnicoId || 0);

  useEffect(() => {
    if (!isOpen) return;

    const fetchPecas = async () => {
      try {
        setLoading(true);
        const params: Record<string, any> = {};
        if (selectedMonth && selectedMonth !== 'Campanha Inteira' && selectedMonth !== 'Média Final') {
          params.mesAno = selectedMonth;
        }
        if (equipe && equipe !== 'all' && equipe !== 'TODAS') {
          params.equipe = equipe;
        }
        if (idSupervisor !== undefined && idSupervisor !== null && Number(idSupervisor) > 0) {
          params.idSupervisor = Number(idSupervisor);
        }
        if (segmento && segmento !== 'Total') {
          params.segmento = segmento;
        }

        const idParaBuscar = targetId ?? 0;
        const res = await api.get(`/dashboard/tecnico/${idParaBuscar}/pecas`, { params });
        if (Array.isArray(res.data)) {
          setPecas(res.data);
        } else {
          setPecas([]);
        }
      } catch (err) {
        console.error('Erro ao buscar detalhamento de peças aplicadas:', err);
        setPecas([]);
      } finally {
        setLoading(false);
      }
    };

    fetchPecas();
  }, [isOpen, targetId, selectedMonth, equipe, idSupervisor, segmento]);

  // Contadores por categoria elegível
  const contadores = useMemo(() => {
    const counts = { TODAS: pecas.length, TELA: 0, SSD: 0, HD: 0, PLM: 0 };
    pecas.forEach(p => {
      const cat = categorizarPeca(p);
      if (cat in counts) {
        counts[cat as keyof typeof counts]++;
      }
    });
    return counts;
  }, [pecas]);

  // Total de chamados únicos com aplicação de peça
  const totalChamadosUnicos = useMemo(() => {
    return new Set(pecas.map(p => p.chamado)).size;
  }, [pecas]);

  // Filtragem
  const filteredPecas = useMemo(() => {
    return pecas.filter(item => {
      const matchSearch =
        (item.chamado && item.chamado.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.subgrupo && item.subgrupo.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.codAplicDesc && item.codAplicDesc.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.codSolicDesc && item.codSolicDesc.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.tecnicoNome && item.tecnicoNome.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.grupoMercadoriaDesc && item.grupoMercadoriaDesc.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.acao && item.acao.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.projeto && item.projeto.toLowerCase().includes(searchTerm.toLowerCase())) ||
        (item.textoEncerrado && item.textoEncerrado.toLowerCase().includes(searchTerm.toLowerCase()));

      if (!matchSearch) return false;

      if (categoriaFiltro === 'TODAS') return true;
      return categorizarPeca(item) === categoriaFiltro;
    });
  }, [pecas, searchTerm, categoriaFiltro]);

  // Agrupa as peças por chamado único consolidando peças iguais com quantidade aplicada
  const groupedChamados = useMemo<ChamadoPecaAgrupado[]>(() => {
    const mapa = new Map<string, ChamadoPecaAgrupado & { pecasMap: Map<string, PecaConsolidadaItem> }>();

    filteredPecas.forEach((item) => {
      const chamadoKey = item.chamado || 'SEM_CHAMADO';
      const nomePeca = (item.codAplicDesc || item.codSolicDesc || 'Peça aplicada não especificada').trim();
      const acao = (item.acao || '').trim();
      const pecaKey = `${nomePeca.toUpperCase()}__${acao.toUpperCase()}`;

      let grupo = mapa.get(chamadoKey);
      if (!grupo) {
        grupo = {
          chamado: chamadoKey,
          ft: item.ft,
          tecnicoNome: item.tecnicoNome,
          tipoEquipamento: item.tipoEquipamento,
          projeto: item.projeto,
          assistenciaCidade: item.assistenciaCidade,
          textoEncerrado: item.textoEncerrado,
          totalPecas: 0,
          pecas: [],
          pecasMap: new Map<string, PecaConsolidadaItem>(),
        };
        mapa.set(chamadoKey, grupo);
      }

      grupo.totalPecas += 1;
      const existente = grupo.pecasMap.get(pecaKey);
      if (existente) {
        existente.quantidade += 1;
      } else {
        const novoItem: PecaConsolidadaItem = {
          key: pecaKey,
          nomePeca,
          codSolicDesc: item.codSolicDesc,
          grupoMercadoriaDesc: item.grupoMercadoriaDesc,
          categoria: categorizarPeca(item),
          acao,
          quantidade: 1,
        };
        grupo.pecasMap.set(pecaKey, novoItem);
        grupo.pecas.push(novoItem);
      }
    });

    return Array.from(mapa.values()).map(({ pecasMap: _pm, ...rest }) => rest);
  }, [filteredPecas]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 lg:left-64 z-30 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/60 backdrop-blur-md animate-fade-in">
      <div className="glass-bento border-t sm:border border-light-border dark:border-border rounded-t-2xl sm:rounded-2xl w-full max-w-5xl h-[92vh] sm:h-auto sm:max-h-[90vh] flex flex-col shadow-2xl overflow-hidden transition-colors">
        
        {/* HEADER DO MODAL */}
        <div className="p-4 sm:p-6 border-b border-light-border dark:border-border bg-light-background/60 dark:bg-input-bg/60 flex items-start justify-between gap-3">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-primary/10 border border-primary/20 text-primary rounded-xl">
              <Cpu size={24} />
            </div>
            <div>
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold tracking-wide uppercase bg-primary/10 text-primary border border-primary/20">
                  {isSupervisorOrAdmin && !tecnicoNome ? 'VISÃO GERENCIAL' : 'KPI INDIVIDUAL'}
                </span>
                <span className="text-[11px] font-semibold text-light-text-muted dark:text-text-muted">
                  • {formatMesAno(selectedMonth)}
                </span>
                {tecnicoNome && (
                  <span className="text-[11px] font-semibold text-light-text-muted dark:text-text-muted">
                    • {toTitleCase(tecnicoNome)}
                  </span>
                )}
              </div>
              <h2 className="text-xl font-black text-light-text-main dark:text-text-main tracking-tight">
                Detalhamento de Peças Aplicadas
              </h2>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-light-text-muted hover:text-light-text-main dark:text-text-muted dark:hover:text-text-main hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover rounded-xl transition-colors cursor-pointer"
            title="Fechar Modal"
          >
            <X size={20} />
          </button>
        </div>

        {/* BANNER INFORMATIVO DE ELEGIBILIDADE DA CAMPANHA */}
        <div className="bg-primary/10 border-b border-primary/20 px-6 py-2.5 flex items-center justify-between flex-wrap gap-2 text-xs text-primary-dark dark:text-primary-light">
          <div className="flex items-center gap-2">
            <Layers size={15} className="text-primary shrink-0" />
            <span>
              <strong>Peças Elegíveis On-Site:</strong> Exibindo exclusivamente chamados de Atendimento On-Site com aplicação de <strong>Placa Mãe</strong>, <strong>SSD</strong>, <strong>HD/HDD</strong> e <strong>Tela LCD</strong> (meta: ≤ 25.0%).
            </span>
          </div>
        </div>

        {/* CARDS DE RESUMO KPI */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 p-4 sm:p-6 bg-light-background/60 dark:bg-surface-elevated/40 border-b border-light-borderStrong/60 dark:border-border/60">
          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Taxa Consumo On-Site</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className={`text-xl font-black ${percentualConsumo <= 25.0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                {percentualConsumo.toFixed(2)}%
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">Meta: ≤ 25.0%</span>
            </div>
          </div>

          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Total de Peças</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-xl font-black text-light-text-main dark:text-text-main">
                {pecas.length}
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">
                peças aplicadas
              </span>
            </div>
          </div>

          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Chamados com Peça</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-xl font-black text-light-text-main dark:text-text-main">
                {totalChamadosUnicos}
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">atendimentos</span>
            </div>
          </div>

          <div className="bg-light-surface dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border p-3.5 rounded-xl shadow-xs">
            <span className="text-light-text-muted dark:text-text-muted font-medium uppercase text-[10px] block">Pontuação do KPI</span>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-xl font-black text-light-text-main dark:text-text-main">
                {pontosPecas.toFixed(1)}
              </span>
              <span className="text-[10px] text-light-text-muted dark:text-text-muted font-semibold">pts (peso 15.0 pts)</span>
            </div>
          </div>
        </div>

        {/* BARRA DE FILTROS E BUSCA */}
        <div className="p-4 bg-light-background dark:bg-input-bg border-b border-light-borderStrong/60 dark:border-border/60 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="relative w-full sm:w-80">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted" size={15} />
            <input
              type="text"
              placeholder="Buscar por chamado, peça ou texto de encerramento..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full glass-bento border border-light-border/60 dark:border-white/10 rounded-full pl-10 pr-4 py-2.5 text-xs text-light-text-main dark:text-text-main placeholder:text-light-text-muted dark:placeholder:text-text-muted focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/30 transition-all shadow-inner"
            />
          </div>

          <div className="flex items-center gap-1.5 self-end sm:self-auto w-full sm:w-auto overflow-x-auto scrollbar-hide text-xs">
            <span className="text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase flex items-center gap-1 mr-1">
              <Filter size={12} /> Categoria:
            </span>
            <button
              onClick={() => setCategoriaFiltro('TODAS')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                categoriaFiltro === 'TODAS'
                  ? 'bg-primary text-black dark:text-black shadow-sm shadow-primary/20'
                  : 'bg-light-border/40 hover:bg-light-border/60 text-light-text-secondary dark:bg-surface-elevated dark:text-text-muted dark:hover:text-text-main dark:hover:bg-surface-hover'
              }`}
            >
              Todas ({contadores.TODAS})
            </button>
            <button
              onClick={() => setCategoriaFiltro('TELA')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                categoriaFiltro === 'TELA'
                  ? 'bg-primary text-black dark:text-black shadow-sm shadow-primary/20'
                  : 'bg-light-border/40 hover:bg-light-border/60 text-light-text-secondary dark:bg-surface-elevated dark:text-text-muted dark:hover:text-text-main dark:hover:bg-surface-hover'
              }`}
            >
              Tela LCD ({contadores.TELA})
            </button>
            <button
              onClick={() => setCategoriaFiltro('SSD')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                categoriaFiltro === 'SSD'
                  ? 'bg-primary text-black dark:text-black shadow-sm shadow-primary/20'
                  : 'bg-light-border/40 hover:bg-light-border/60 text-light-text-secondary dark:bg-surface-elevated dark:text-text-muted dark:hover:text-text-main dark:hover:bg-surface-hover'
              }`}
            >
              SSD ({contadores.SSD})
            </button>
            <button
              onClick={() => setCategoriaFiltro('HD')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                categoriaFiltro === 'HD'
                  ? 'bg-primary text-black dark:text-black shadow-sm shadow-primary/20'
                  : 'bg-light-border/40 hover:bg-light-border/60 text-light-text-secondary dark:bg-surface-elevated dark:text-text-muted dark:hover:text-text-main dark:hover:bg-surface-hover'
              }`}
            >
              HD ({contadores.HD})
            </button>
            <button
              onClick={() => setCategoriaFiltro('PLM')}
              className={`px-3 py-1.5 rounded-full font-bold transition-all whitespace-nowrap cursor-pointer ${
                categoriaFiltro === 'PLM'
                  ? 'bg-primary text-black dark:text-black shadow-sm shadow-primary/20'
                  : 'bg-light-border/40 hover:bg-light-border/60 text-light-text-secondary dark:bg-surface-elevated dark:text-text-muted dark:hover:text-text-main dark:hover:bg-surface-hover'
              }`}
            >
              PLM ({contadores.PLM})
            </button>
          </div>
        </div>

        {/* CONTEÚDO: LISTA DE PEÇAS APLICADAS */}
        <div className="flex-1 overflow-y-auto scrollbar-hide p-4 sm:p-6 space-y-4">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-16 text-light-text-muted dark:text-text-muted">
              <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-primary mb-3"></div>
              <p className="text-sm font-medium">Carregando peças aplicadas...</p>
            </div>
          ) : groupedChamados.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <div className="w-16 h-16 rounded-full bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-600 dark:text-emerald-400 mb-4">
                <CheckCircle2 size={36} />
              </div>
              <h3 className="text-base font-bold text-light-text-main dark:text-text-main">Nenhuma Peça Encontrada</h3>
              <p className="text-xs text-light-text-muted dark:text-text-muted max-w-md mt-1">
                {searchTerm || categoriaFiltro !== 'TODAS'
                  ? 'Nenhuma peça corresponde aos filtros selecionados. Tente limpar os filtros.'
                  : 'Nenhum registro de aplicação de peça encontrado para o período selecionado.'}
              </p>
            </div>
          ) : (
            groupedChamados.map((item) => {
              const gruposUnicos = Array.from(new Set(item.pecas.map(p => p.grupoMercadoriaDesc).filter(Boolean)));
              const acoesUnicas = Array.from(new Set(item.pecas.map(p => p.acao).filter(Boolean)));

              return (
                <div 
                  key={item.chamado}
                  className="bg-light-surface dark:bg-surface-elevated/50 border border-light-borderStrong/70 dark:border-border/70 hover:border-light-borderStrong dark:hover:border-border rounded-xl p-4 sm:p-5 transition-all shadow-xs flex flex-col gap-3 group"
                >
                  {/* CABEÇALHO DO ITEM: OS, DATA, QTD PEÇAS E GRUPO */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-light-borderStrong/40 dark:border-border/50 pb-3">
                    <div className="flex items-center gap-2 flex-wrap">
                      <div className="flex items-center gap-1.5 bg-light-border/40 dark:bg-input-bg px-3 py-1 rounded-lg border border-light-borderStrong/60 dark:border-border/60">
                        <span className="text-[10px] text-light-text-muted dark:text-text-muted uppercase font-bold">Chamado:</span>
                        <strong className="text-xs font-mono font-bold text-light-text-main dark:text-text-main">{item.chamado || 'N/D'}</strong>
                      </div>

                      <div className="text-xs text-light-text-muted dark:text-text-muted flex items-center gap-1.5">
                        <Clock size={13} className="text-light-text-muted dark:text-text-muted" />
                        <span>Atendimento: {formatDateTime(item.ft)}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/25">
                        {item.totalPecas} {item.totalPecas === 1 ? 'peça aplicada' : 'peças aplicadas'}
                      </span>
                      {gruposUnicos.map((grp) => (
                        <span key={grp} className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-light-border/40 text-light-text-secondary border border-light-borderStrong/60 dark:bg-surface-elevated dark:text-text-muted dark:border-border/60">
                          {grp}
                        </span>
                      ))}
                      {acoesUnicas.length === 1 && (
                        <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-primary/10 text-primary border border-primary/20">
                          {acoesUnicas[0]}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* GRID DE INFORMAÇÕES DETALHADAS */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    
                    {/* COLUNA 1: PEÇAS APLICADAS COM QUANTIDADE */}
                    <div className="bg-light-background/60 dark:bg-input-bg p-3.5 rounded-xl border border-light-borderStrong/60 dark:border-border/50 space-y-2.5 flex flex-col justify-between">
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between text-[11px] text-light-text-muted dark:text-text-muted border-b border-light-borderStrong/40 dark:border-border/40 pb-2">
                          <span className="flex items-center gap-1 font-bold text-light-text-main dark:text-text-main">
                            <Cpu size={13} className="text-primary" />
                            Peças Aplicadas em Campo
                          </span>
                          <span className="text-[10px] font-semibold">Qtd aplicada</span>
                        </div>

                        <div className="space-y-2">
                          {item.pecas.map((peca) => (
                            <div
                              key={peca.key}
                              className="p-2.5 rounded-lg bg-light-surface/70 dark:bg-surface-elevated/40 border border-light-borderStrong/50 dark:border-border/50 space-y-1.5"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <strong className="text-primary-dark dark:text-primary-light font-bold text-xs leading-snug">
                                  {peca.nomePeca}
                                </strong>
                                <span className="shrink-0 inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-black font-mono bg-primary/15 text-primary border border-primary/25">
                                  {peca.quantidade}x {peca.quantidade === 1 ? 'aplicada' : 'aplicadas'}
                                </span>
                              </div>

                              <div className="flex items-center gap-1.5 flex-wrap text-[10px] text-light-text-muted dark:text-text-muted">
                                {peca.acao && (
                                  <span className="px-2 py-0.5 rounded bg-light-border/40 dark:bg-background/60 font-semibold">
                                    {peca.acao}
                                  </span>
                                )}
                                {peca.grupoMercadoriaDesc && (
                                  <span className="px-2 py-0.5 rounded bg-light-border/30 dark:bg-background/40">
                                    {peca.grupoMercadoriaDesc}
                                  </span>
                                )}
                              </div>

                              {peca.codSolicDesc && peca.codSolicDesc !== peca.nomePeca && (
                                <div className="pt-1 border-t border-light-borderStrong/30 dark:border-border/30">
                                  <span className="text-light-text-muted dark:text-text-muted font-medium block text-[10px] uppercase">Solicitada Originalmente</span>
                                  <span className="text-light-text-secondary dark:text-text-muted font-medium flex items-center gap-1 mt-0.5">
                                    <Package size={11} className="text-light-text-muted dark:text-text-muted shrink-0" />
                                    <span className="truncate">{peca.codSolicDesc}</span>
                                  </span>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* TÉCNICO EXECUTOR */}
                      <div className="pt-2 border-t border-light-borderStrong/40 dark:border-border/40">
                        <span className="text-light-text-muted dark:text-text-muted font-medium block text-[10px] uppercase">Técnico Executor</span>
                        <span className="text-light-text-main dark:text-text-main font-semibold flex items-center gap-1 mt-0.5">
                          <User size={13} className="text-light-text-muted dark:text-text-muted shrink-0" />
                          <span className="truncate">{item.tecnicoNome ? toTitleCase(item.tecnicoNome) : 'Não informado'}</span>
                        </span>
                      </div>
                    </div>

                    {/* COLUNA 2: CONTEXTO DO CHAMADO & LAUDO */}
                    <div className="bg-light-background/60 dark:bg-input-bg p-3.5 rounded-xl border border-light-borderStrong/60 dark:border-border/50 space-y-2.5 flex flex-col justify-between">
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between text-[11px] text-light-text-muted dark:text-text-muted border-b border-light-borderStrong/40 dark:border-border/40 pb-2">
                          <span className="flex items-center gap-1 font-bold text-light-text-main dark:text-text-main">
                            <FileText size={13} className="text-light-text-muted dark:text-text-muted" />
                            Contexto do Atendimento
                          </span>
                          {item.assistenciaCidade && (
                            <span className="font-semibold text-light-text-muted dark:text-text-muted flex items-center gap-1 text-[10px]">
                              <Building2 size={11} className="text-light-text-muted dark:text-text-muted" />
                              {item.assistenciaCidade}
                            </span>
                          )}
                        </div>

                        <div className="grid grid-cols-2 gap-2">
                          <div>
                            <span className="text-light-text-muted dark:text-text-muted font-medium block text-[10px] uppercase">Equipamento</span>
                            <span className="text-light-text-main dark:text-text-main font-semibold flex items-center gap-1 mt-0.5">
                              <Wrench size={12} className="text-light-text-muted dark:text-text-muted shrink-0" />
                              <span className="truncate">{item.tipoEquipamento || 'Não especificado'}</span>
                            </span>
                          </div>

                          <div>
                            <span className="text-light-text-muted dark:text-text-muted font-medium block text-[10px] uppercase">Projeto</span>
                            <div className="mt-0.5">
                              {formatProjeto(item.projeto, item.chamado) === 'Governo' ? (
                                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-purple-500/10 text-purple-700 dark:text-purple-400 border border-purple-500/20">
                                  <Layers size={11} className="shrink-0" />
                                  Governo
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-500/10 text-blue-700 dark:text-blue-400 border border-blue-500/20">
                                  <Layers size={11} className="shrink-0" />
                                  Corporativo
                                </span>
                              )}
                            </div>
                          </div>
                        </div>

                        {/* TEXTO DE ENCERRAMENTO */}
                        <div>
                          <span className="text-light-text-muted dark:text-text-muted font-medium block text-[10px] uppercase">Texto de encerramento:</span>
                          {item.textoEncerrado ? (
                            <div className="text-[11px] text-light-text-secondary dark:text-text-main bg-light-border/40 dark:bg-background/80 p-2.5 rounded-lg border border-light-borderStrong/60 dark:border-border mt-1 max-h-28 overflow-y-auto scrollbar-hide pr-1.5 leading-relaxed font-mono select-text whitespace-pre-line">
                              {item.textoEncerrado}
                            </div>
                          ) : (
                            <div className="text-[11px] text-light-text-muted dark:text-text-muted italic bg-light-border/20 dark:bg-background/40 p-2 rounded-lg border border-light-borderStrong/40 dark:border-border/40 mt-1">
                              Texto de encerramento não informado no registro.
                            </div>
                          )}
                        </div>
                      </div>
                    </div>

                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* FOOTER DO MODAL */}
        <div className="p-4 bg-light-background/60 dark:bg-input-bg/60 border-t border-light-border dark:border-border flex items-center justify-between text-xs text-light-text-muted dark:text-text-muted">
          <span>
            Mostrando <strong className="text-light-text-main dark:text-text-main">{groupedChamados.length}</strong> chamados (<strong className="text-light-text-main dark:text-text-main">{filteredPecas.length}</strong> de <strong className="text-light-text-main dark:text-text-main">{pecas.length}</strong> peças aplicadas)
          </span>
          <button
            onClick={onClose}
            className="px-5 py-2 bg-light-buttonBg dark:bg-buttonBg border border-light-border dark:border-white/10 text-light-text-muted dark:text-text-muted hover:border-light-borderStrong dark:hover:border-white/20 hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-text-main dark:hover:text-text-main font-semibold rounded-xl transition-all cursor-pointer"
          >
            Fechar
          </button>
        </div>

      </div>
    </div>
  );
}
