import React, { useEffect, useState, useMemo, useRef, useCallback } from 'react';
import { 
  Users, 
  UserX, 
  ArrowRight, 
  ArrowLeft,
  Search, 
  X, 
  ChevronDown,
  Sparkles,
  AlertCircle,
  RefreshCw
} from 'lucide-react';
import { useAuthStore, isGerenteUser } from '../store/authStore';
import { api } from '../services/api';
import { TecnicoMetricsUI } from '../components/dashboard/TecnicoMetricsUI';
import { AdminDashboardBento } from '../components/dashboard/AdminDashboardBento';
import { AdminRankingTable } from '../components/dashboard/AdminRankingTable';
import { ModalDetalhesPontuacao } from '../components/dashboard/ModalDetalhesPontuacao';
import ModalChamadosSlaPerdidos from '../components/dashboard/ModalChamadosSlaPerdidos';
import { ModalHistoricoChamados } from '../components/dashboard/ModalHistoricoChamados';
import ModalChamadosPerdas from '../components/dashboard/ModalChamadosPerdas';
import ModalChamadosReincidentes from '../components/dashboard/ModalChamadosReincidentes';
import ModalChamadosPecas from '../components/dashboard/ModalChamadosPecas';
import { ModalChamadosSemTecnico } from '../components/dashboard/ModalChamadosSemTecnico';
import { ModalExplicacaoSla } from '../components/dashboard/ModalExplicacaoSla';
import { useTecnicoMetrics } from '../hooks/useTecnicoMetrics';
import { toTitleCase } from '../utils/stringFormatters';
import { BentoCard } from '../components/ui/BentoCard';
import { SegmentoFilterPill, SegmentoType } from '../components/common/SegmentoFilterPill';
import { useCampanhaStore } from '../store/campanhaStore';
import { useSupervisorScopeStore } from '../store/supervisorScopeStore';
import SupervisorDashboardScreen from './SupervisorDashboardScreen';

export default function AdminDashboardScreen() {
  const { user } = useAuthStore();
  const { selectedCampanha } = useCampanhaStore();
  
  // Identifica se é Moderador ou Gerente (ambos com visão global das operações)
  const isModerador = ['MODERADOR', 'ROLE_MODERADOR'].includes((user?.role || '').toUpperCase()) || user?.cargo === 'Moderador';
  const isGerente = isGerenteUser(user);
  const hasGlobalScope = isModerador || isGerente;

  const [rankingOriginal, setRankingOriginal] = useState<any[]>([]);
  const [todosTecnicos, setTodosTecnicos] = useState<any[]>([]);
  const [todosSupervisores, setTodosSupervisores] = useState<any[]>([]);
  const [todasBases, setTodasBases] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [isProcessing, setIsProcessing] = useState(false);

  // Estados dos Modais Interativos da Operação
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [isSlaExplicacaoModalOpen, setIsSlaExplicacaoModalOpen] = useState(false);
  const [isSlaModalOpen, setIsSlaModalOpen] = useState(false);
  const [isHistoricoModalOpen, setIsHistoricoModalOpen] = useState(false);
  const [historicoInitialDate, setHistoricoInitialDate] = useState<string>('');
  const [isPerdasModalOpen, setIsPerdasModalOpen] = useState(false);
  const [isReincidentesModalOpen, setIsReincidentesModalOpen] = useState(false);
  const [isPecasModalOpen, setIsPecasModalOpen] = useState(false);
  const [isModalSemTecnicoOpen, setIsModalSemTecnicoOpen] = useState(false);
  const [semTecnicoResumo, setSemTecnicoResumo] = useState<{ totalGeral: number; regioesQtd: number } | null>(null);
  
  // Filtros principais
  const [selectedSegmento, setSelectedSegmento] = useState<SegmentoType>('Total');
  const [adminReincidenciaMode, setAdminReincidenciaMode] = useState<'individual' | 'equipe'>('equipe');
  const [selectedSupervisor, setSelectedSupervisor] = useState<string>('all');
  const [selectedEquipe, setSelectedEquipe] = useState<string>('all');
  const [selectedTecnicoIdentifier, setSelectedTecnicoIdentifier] = useState<string>('all');

  // Estado para a Pesquisa de Técnico em Tempo Real no Topo
  const [searchTecnicoQuery, setSearchTecnicoQuery] = useState<string>('');
  const [isSearchOpen, setIsSearchOpen] = useState<boolean>(false);
  const searchContainerRef = useRef<HTMLDivElement>(null);

  // Mês selecionado (para o Drilldown do Técnico)
  const [selectedMonth, setSelectedMonth] = useState<string>('Média Final');

  // Fecha dropdown de pesquisa ao clicar fora
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (searchContainerRef.current && !searchContainerRef.current.contains(event.target as Node)) {
        setIsSearchOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  const fetchData = useCallback(async () => {
    try {
      setLoading(true);
      const rankingParams: Record<string, any> = {};
      const activeCamp = useCampanhaStore.getState().selectedCampanha;
      if (activeCamp?.idCampanha) rankingParams.campanhaId = activeCamp.idCampanha;
      if (activeCamp?.dataFim) rankingParams.mesAno = activeCamp.dataFim;

      const supPromise = api.get('/supervisores');
      let queryIdSupervisor: any = undefined;
      let rankingRes: PromiseSettledResult<any>;
      let tecnicosRes: PromiseSettledResult<any>;
      let basesRes: PromiseSettledResult<any>;

      if (hasGlobalScope) {
        const [supSettled, rk, tec, bs] = await Promise.allSettled([
          supPromise,
          api.get('/dashboard/ranking', { params: rankingParams }),
          api.get('/tecnicos', { params: { apenasValidados: true } }),
          api.get('/bases'),
        ]);
        if (supSettled.status === 'fulfilled') {
          setTodosSupervisores(supSettled.value.data || []);
        } else {
          console.warn('Aviso: Falha ao carregar lista de supervisores:', supSettled.reason);
        }
        rankingRes = rk;
        tecnicosRes = tec;
        basesRes = bs;
      } else {
        let supList: any[] = [];
        try {
          const supResp = await supPromise;
          supList = supResp.data || [];
          setTodosSupervisores(supList);
        } catch (errSup) {
          console.warn('Aviso: Falha ao carregar lista de supervisores:', errSup);
        }

        if (user?.matricula) {
          const logado = supList.find((s: any) =>
            String(s.matricula) === String(user.matricula) ||
            String(s.idSupervisor) === String(user.matricula) ||
            (user.nomeCompleto && s.nomeCompleto?.toLowerCase() === user.nomeCompleto.toLowerCase())
          );
          if (logado) queryIdSupervisor = logado.idSupervisor;
        }

        [rankingRes, tecnicosRes, basesRes] = await Promise.allSettled([
          api.get('/dashboard/ranking', { params: rankingParams }),
          api.get('/tecnicos', { params: { idSupervisor: queryIdSupervisor, apenasValidados: true } }),
          api.get('/bases', { params: { idSupervisor: queryIdSupervisor } })
        ]);
      }
      
      if (rankingRes.status === 'fulfilled' && rankingRes.value?.data) {
        setRankingOriginal(rankingRes.value.data);
      } else if (rankingRes.status === 'rejected') {
        console.warn('Aviso: Falha ao carregar ranking:', rankingRes.reason);
      }

      if (tecnicosRes.status === 'fulfilled' && tecnicosRes.value?.data) {
        setTodosTecnicos(tecnicosRes.value.data);
      } else if (tecnicosRes.status === 'rejected') {
        console.warn('Aviso: Falha ao carregar técnicos:', tecnicosRes.reason);
      }

      if (basesRes.status === 'fulfilled' && basesRes.value?.data) {
        setTodasBases(basesRes.value.data);
      } else if (basesRes.status === 'rejected') {
        console.warn('Aviso: Falha ao carregar bases:', basesRes.reason);
      }
    } catch (error) {
      console.error('Erro ao buscar dados do dashboard:', error);
    } finally {
      setLoading(false);
    }
  }, [hasGlobalScope, user?.matricula, user?.nomeCompleto, selectedCampanha?.idCampanha, selectedCampanha?.dataFim]);

  useEffect(() => {
    useCampanhaStore.getState().fetchCampanhasOnce().catch(() => {});
  }, []);

  useEffect(() => {
    fetchData();
    
    // Configura valor inicial do supervisor se não tiver escopo global
    if (!hasGlobalScope && user?.matricula) {
      setSelectedSupervisor(user.matricula);
    }
  }, [fetchData, hasGlobalScope, user?.matricula]);

  // 1. Lógica de Supervisores
  const listaSupervisores = useMemo(() => {
    return [...todosSupervisores].sort((a, b) => (a.nomeCompleto || '').localeCompare(b.nomeCompleto || ''));
  }, [todosSupervisores]);

  // Identifica o supervisor logado caso seja perfil SUPERVISOR
  const supervisorLogado = useMemo(() => {
    if (hasGlobalScope) return null;
    return listaSupervisores.find(s => 
      String(s.matricula) === String(user?.matricula) || 
      String(s.idSupervisor) === String(user?.matricula) ||
      (user?.nomeCompleto && s.nomeCompleto?.toLowerCase() === user.nomeCompleto.toLowerCase())
    );
  }, [hasGlobalScope, listaSupervisores, user]);

  // Se tiver escopo global (Moderador/Gerente), respeita o filtro do dropdown. Se Supervisor, fixa no logado.
  const supervisorEfetivo = useMemo(() => {
    if (hasGlobalScope) return selectedSupervisor;
    if (supervisorLogado) return supervisorLogado.matricula || String(supervisorLogado.idSupervisor);
    return user?.matricula || 'none';
  }, [hasGlobalScope, selectedSupervisor, supervisorLogado, user?.matricula]);

  // Recupera o ID numérico do supervisor efetivo para filtrar as bases e técnicos
  const supervisorEfetivoId = useMemo(() => {
    if (supervisorEfetivo === 'all') return 'all';
    const sup = listaSupervisores.find(s => 
      String(s.matricula) === String(supervisorEfetivo) || 
      String(s.idSupervisor) === String(supervisorEfetivo)
    );
    return sup ? sup.idSupervisor : 'all';
  }, [supervisorEfetivo, listaSupervisores]);

  // Busca resumo de chamados sem técnico exclusivamente para escopo global (Moderação / Gerência)
  const fetchSemTecnicoResumo = useCallback(async () => {
    if (!hasGlobalScope) {
      setSemTecnicoResumo(null);
      return;
    }
    try {
      const params: Record<string, any> = { resumoOnly: true };
      if (selectedCampanha?.idCampanha) {
        params.campanhaId = selectedCampanha.idCampanha;
      }
      if (selectedMonth && selectedMonth !== 'Campanha Inteira' && selectedMonth !== 'Média Final') {
        params.mesAno = selectedMonth;
      }
      if (supervisorEfetivoId !== 'all') {
        params.idSupervisor = supervisorEfetivoId;
      }
      const resp = await api.get('/dashboard/chamados-sem-tecnico', { params });
      if (resp.data) {
        setSemTecnicoResumo({
          totalGeral: resp.data.totalGeral || 0,
          regioesQtd: resp.data.regioes?.length || 0
        });
      }
    } catch (err) {
      console.error('Erro ao buscar resumo de chamados sem técnico:', err);
    }
  }, [hasGlobalScope, supervisorEfetivoId, selectedCampanha?.idCampanha, selectedMonth]);

  useEffect(() => {
    fetchSemTecnicoResumo();
  }, [fetchSemTecnicoResumo]);

  const handleChamadoSemTecnicoAtualizado = useCallback(() => {
    fetchSemTecnicoResumo();
    fetchData();
  }, [fetchSemTecnicoResumo, fetchData]);

  // 2. Lógica de Equipes (Base ATP)
  const equipesDisponiveis = useMemo(() => {
    let filtradas = todasBases;
    if (supervisorEfetivoId !== 'all') {
      // Coleta todas as bases vinculadas diretamente ao supervisor OU aos técnicos sob sua gestão
      const ctsDoSupervisor = new Set<string>();
      todosTecnicos.forEach(t => {
        if (t.idSupervisor === supervisorEfetivoId || t.idSupervisorEmprestimo === supervisorEfetivoId) {
          if (t.codigoBaseAtp) ctsDoSupervisor.add(t.codigoBaseAtp);
          if (t.ctBases && Array.isArray(t.ctBases)) {
            t.ctBases.forEach((ct: string) => ct && ctsDoSupervisor.add(ct));
          }
        }
      });

      filtradas = todasBases.filter(b => 
        b.idSupervisor === supervisorEfetivoId || (b.ctCodigo && ctsDoSupervisor.has(b.ctCodigo))
      );
    }
    
    // Deduplicar por ctCodigo
    const unicas = Array.from(new Map(filtradas.map(b => [b.ctCodigo, b])).values());

    // Fallback inteligente: apenas quando /bases ainda não retornou bases cadastradas
    if (todasBases.length === 0 && unicas.length === 0 && todosTecnicos.length > 0) {
      const basesMap = new Map<string, any>();
      todosTecnicos.forEach(t => {
        if (supervisorEfetivoId !== 'all' && t.idSupervisor !== supervisorEfetivoId) return;
        if (t.ctBases && Array.isArray(t.ctBases)) {
          t.ctBases.forEach((ct: string) => {
            if (ct && !basesMap.has(ct)) {
              basesMap.set(ct, {
                idBase: ct,
                ctCodigo: ct,
                nomeAtp: `Base ${ct}`,
                idSupervisor: t.idSupervisor
              });
            }
          });
        }
      });
      return Array.from(basesMap.values()).sort((a, b) => (a.nomeAtp || '').localeCompare(b.nomeAtp || ''));
    }

    return unicas.sort((a, b) => (a.nomeAtp || '').localeCompare(b.nomeAtp || ''));
  }, [todasBases, supervisorEfetivoId, todosTecnicos]);

  // Se a base selecionada não estiver na lista (ex: mudou de supervisor), reseta para 'all'
  useEffect(() => {
    if (selectedEquipe !== 'all') {
      const baseAindaVisivel = equipesDisponiveis.find(b => b.ctCodigo === selectedEquipe);
      if (!baseAindaVisivel) {
        setSelectedEquipe('all');
      }
    }
  }, [equipesDisponiveis, selectedEquipe]);

  // 3. Lógica de Técnicos Visíveis (base/supervisor - estritamente operacionais ativos/emprestados)
  const tecnicosVisiveis = useMemo(() => {
    let lista = todosTecnicos.filter(t => {
      // 1. Status do colaborador: estritamente Ativo ou Emprestado
      const status = (t.statusColaborador || (t.ativo ? 'Ativo' : 'Inativo')).trim().toLowerCase();
      if (status !== 'ativo' && status !== 'emprestado') return false;
      if (t.ativo === false) return false;

      // 2. Excluir papéis de gestão
      const r = (t.role || '').toUpperCase();
      if (['SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR'].includes(r)) return false;

      // 3. Excluir cargos de supervisão/coordenação/liderança/gerência
      const cargo = (t.cargo || '').toUpperCase();
      if (cargo.includes('SUPERVISOR') || cargo.includes('COORDENADOR') || cargo.includes('GERENTE') || cargo.includes('LIDER')) return false;

      // 4. Excluir contas de sistema/admin
      const mat = String(t.matricula || '').toUpperCase();
      if (['ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP', '72916', '72916-SUP', '72916-TEC'].includes(mat)) return false;

      return true;
    });
    
    // Filtra pelas bases permitidas (base principal ou polos adicionais autorizados)
    if (selectedEquipe !== 'all') {
      lista = lista.filter(t => t.codigoBaseAtp === selectedEquipe || (t.ctBases && t.ctBases.includes(selectedEquipe)));
    }
    
    // Filtra por supervisor (titular ou empréstimo)
    if (supervisorEfetivoId !== 'all') {
      lista = lista.filter(t => t.idSupervisor === supervisorEfetivoId || t.idSupervisorEmprestimo === supervisorEfetivoId);
    }
    return lista.sort((a, b) => (a.nomeCompleto || '').localeCompare(b.nomeCompleto || ''));
  }, [todosTecnicos, selectedEquipe, supervisorEfetivoId]);

  // 3.1 Colaboradores Participantes Elegíveis da Campanha
  const tecnicosParticipantesAtivos = useMemo(() => {
    return tecnicosVisiveis;
  }, [tecnicosVisiveis]);

  // Técnico selecionado atualmente como objeto
  const selectedTecnicoObj = useMemo(() => {
    if (selectedTecnicoIdentifier === 'all') return null;
    return tecnicosVisiveis.find(t => 
      (t.matricula && String(t.matricula) === String(selectedTecnicoIdentifier)) || 
      String(t.idTecnico) === String(selectedTecnicoIdentifier)
    );
  }, [selectedTecnicoIdentifier, tecnicosVisiveis]);

  // Técnicos filtrados pela pesquisa em tempo real do cabeçalho
  const tecnicosFiltradosBusca = useMemo(() => {
    const q = searchTecnicoQuery.trim().toLowerCase();
    if (!q) return tecnicosVisiveis;

    // Se o texto pesquisado for o técnico atualmente selecionado, exibe toda a lista para permitir troca fácil
    if (selectedTecnicoObj) {
      const labelCompleto = `${toTitleCase(selectedTecnicoObj.nomeCompleto)} (${selectedTecnicoObj.matricula || selectedTecnicoObj.idTecnico})`.toLowerCase();
      if (q === labelCompleto || q === (selectedTecnicoObj.nomeCompleto || '').toLowerCase()) {
        return tecnicosVisiveis;
      }
    }

    return tecnicosVisiveis.filter(t => 
      (t.nomeCompleto && t.nomeCompleto.toLowerCase().includes(q)) ||
      (t.matricula && String(t.matricula).includes(q))
    );
  }, [tecnicosVisiveis, searchTecnicoQuery, selectedTecnicoObj]);

  // Se o técnico selecionado não estiver na lista atual, reseta para visão geral
  useEffect(() => {
    if (selectedTecnicoIdentifier !== 'all') {
      const tecnicoAindaVisivel = tecnicosVisiveis.find(t => 
        (t.matricula && String(t.matricula) === String(selectedTecnicoIdentifier)) || 
        String(t.idTecnico) === String(selectedTecnicoIdentifier)
      );
      if (!tecnicoAindaVisivel) {
        setSelectedTecnicoIdentifier('all');
        setSearchTecnicoQuery('');
      }
    }
  }, [tecnicosVisiveis, selectedTecnicoIdentifier]);

  // Atualiza texto de exibição da pesquisa quando o técnico selecionado mudar externamente
  useEffect(() => {
    if (selectedTecnicoObj) {
      setSearchTecnicoQuery(`${toTitleCase(selectedTecnicoObj.nomeCompleto)} (${selectedTecnicoObj.matricula || selectedTecnicoObj.idTecnico})`);
    } else if (selectedTecnicoIdentifier === 'all' && !isSearchOpen) {
      setSearchTecnicoQuery('');
    }
  }, [selectedTecnicoObj, selectedTecnicoIdentifier, isSearchOpen]);

  const { metricas, displayMetricas } = useTecnicoMetrics(
    rankingOriginal,
    tecnicosVisiveis,
    selectedTecnicoIdentifier,
    selectedMonth
  );

  // Helper para extrair métricas do mês selecionado a partir do histórico do ranking
  const extrairMetricasMes = useCallback((item: any, mesSel: string) => {
    if (!item) return null;
    const sel = (mesSel || '').toLowerCase().trim();
    if (!item.historico || item.historico.length === 0) return item;

    if (sel === 'média final' || sel === 'campanha inteira' || !sel) {
      const hFinal = item.historico.find((h: any) => {
        const m = (h.mes || '').toLowerCase();
        return m.includes('média') || m.includes('final');
      });
      return hFinal ? { ...item, ...hFinal } : item;
    }

    const MESES_MAP: Record<string, { prefix: string; num: string }> = {
      janeiro: { prefix: 'jan', num: '01' },
      fevereiro: { prefix: 'fev', num: '02' },
      março: { prefix: 'mar', num: '03' },
      marco: { prefix: 'mar', num: '03' },
      abril: { prefix: 'abr', num: '04' },
      maio: { prefix: 'mai', num: '05' },
      junho: { prefix: 'jun', num: '06' },
      julho: { prefix: 'jul', num: '07' },
      agosto: { prefix: 'ago', num: '08' },
      setembro: { prefix: 'set', num: '09' },
      outubro: { prefix: 'out', num: '10' },
      novembro: { prefix: 'nov', num: '11' },
      dezembro: { prefix: 'dez', num: '12' },
    };

    const hMes = item.historico.find((h: any) => {
      const m = (h.mes || '').toLowerCase();
      const r = (h.mesReferencia || '').toLowerCase();
      if (m === sel || r === sel || m.includes(sel) || r.includes(sel)) return true;
      for (const [nome, { prefix, num }] of Object.entries(MESES_MAP)) {
        if (sel === nome || sel.includes(prefix) || sel === num || sel === String(parseInt(num, 10))) {
          if (m.includes(prefix) || r.includes(`-${num}-`) || r.endsWith(`-${num}`) || r.includes(`-${num}`)) return true;
        }
      }
      return false;
    });

    return hMes ? { ...item, ...hMes } : item;
  }, []);

  // 4. Resumo da Equipe (Dashboard Operacional Consolidado)
  const teamSummary = useMemo(() => {
    if (tecnicosVisiveis.length === 0) {
      if (rankingOriginal.length > 0 && selectedEquipe === 'all' && selectedSupervisor === 'all') {
        const metricasReais = rankingOriginal.map(r => extrairMetricasMes(r, selectedMonth)).filter(Boolean);
        const somaProd = metricasReais.reduce((acc, t) => acc + (t.quantidadeProdutividade || 0), 0);
        const mediaSla = metricasReais.reduce((acc, t) => acc + (t.percentualSla || 0), 0) / metricasReais.length;
        const mediaPecas = metricasReais.reduce((acc, t) => acc + (t.percentualEficienciaPecas || 0), 0) / metricasReais.length;
        const mediaPontos = metricasReais.reduce((acc, t) => acc + (t.pontosTotal || 0), 0) / metricasReais.length;
        const mediaReincidencia = metricasReais.reduce((acc, t) => acc + (t.percentualReincidencia || 0), 0) / metricasReais.length;
        const mediaReincidenciaEquipe = metricasReais.reduce((acc, t) => acc + (t.percentualReincidenciaEquipe ?? t.percentualReincidencia ?? 0), 0) / metricasReais.length;
        const mediaPerdas = metricasReais.reduce((acc, t) => acc + (t.percentualPerdidos || 0), 0) / metricasReais.length;
        
        const reincidenciaQtd = Math.round(metricasReais.reduce((acc, t) => acc + (t.quantidadeProdutividade || 0) * (t.percentualReincidencia || 0) / 100, 0));
        const perdasQtd = Math.round(metricasReais.reduce((acc, t) => acc + (t.quantidadeProdutividade || 0) * (t.percentualPerdidos || 0) / 100, 0));
        
        return { 
          volumeChamados: somaProd, 
          reincidenciaQtd, 
          pecasMedia: mediaPecas, 
          slaMedia: mediaSla, 
          perdasQtd, 
          qtd: metricasReais.length,
          qtdTotal: metricasReais.length,
          pontosMedia: mediaPontos,
          reincidenciaMedia: mediaReincidencia,
          reincidenciaEquipeMedia: mediaReincidenciaEquipe,
          perdasMedia: mediaPerdas
        };
      }
      return null;
    }
    
    // Pega as métricas reais dos técnicos participantes ativos da campanha no mês selecionado
    const metricasReais = tecnicosParticipantesAtivos.map(t => {
      const r = rankingOriginal.find(item => 
        (item.matricula && String(item.matricula) === String(t.matricula)) || 
        (item.idTecnico && String(item.idTecnico) === String(t.idTecnico)) ||
        (item.tecnico && String(item.tecnico).toUpperCase() === String(t.nomeCompleto).toUpperCase())
      );
      return extrairMetricasMes(r, selectedMonth);
    }).filter(Boolean);
    
    if (metricasReais.length === 0) {
      return { 
        volumeChamados: 0, 
        reincidenciaQtd: 0, 
        pecasMedia: 0, 
        slaMedia: 0, 
        perdasQtd: 0, 
        qtd: tecnicosVisiveis.length,
        pontosMedia: 0,
        reincidenciaMedia: 0,
        reincidenciaEquipeMedia: 0,
        perdasMedia: 0
      };
    }
    
    const somaProd = metricasReais.reduce((acc, t) => acc + (t.quantidadeProdutividade || 0), 0);
    const mediaSla = metricasReais.reduce((acc, t) => acc + (t.percentualSla || 0), 0) / metricasReais.length;
    const mediaPecas = metricasReais.reduce((acc, t) => acc + (t.percentualEficienciaPecas || 0), 0) / metricasReais.length;
    const mediaPontos = metricasReais.reduce((acc, t) => acc + (t.pontosTotal || 0), 0) / metricasReais.length;
    const mediaReincidencia = metricasReais.reduce((acc, t) => acc + (t.percentualReincidencia || 0), 0) / metricasReais.length;
    const mediaReincidenciaEquipe = metricasReais.reduce((acc, t) => acc + (t.percentualReincidenciaEquipe ?? t.percentualReincidencia ?? 0), 0) / metricasReais.length;
    const mediaPerdas = metricasReais.reduce((acc, t) => acc + (t.percentualPerdidos || 0), 0) / metricasReais.length;
    
    // Qtd Reincidência = Prod * (Percentual / 100)
    const reincidenciaQtd = Math.round(metricasReais.reduce((acc, t) => acc + (t.quantidadeProdutividade || 0) * (t.percentualReincidencia || 0) / 100, 0));
    const perdasQtd = Math.round(metricasReais.reduce((acc, t) => acc + (t.quantidadeProdutividade || 0) * (t.percentualPerdidos || 0) / 100, 0));
    
    return { 
      volumeChamados: somaProd, 
      reincidenciaQtd, 
      pecasMedia: mediaPecas, 
      slaMedia: mediaSla, 
      perdasQtd, 
      qtd: tecnicosParticipantesAtivos.length,
      qtdTotal: tecnicosVisiveis.length,
      pontosMedia: mediaPontos,
      reincidenciaMedia: mediaReincidencia,
      reincidenciaEquipeMedia: mediaReincidenciaEquipe,
      perdasMedia: mediaPerdas
    };
  }, [tecnicosVisiveis, tecnicosParticipantesAtivos, rankingOriginal, selectedMonth, extrairMetricasMes]);

  // Metricas agregadas da Operação para abrir o ModalDetalhesPontuacao
  const operationalMetricas = useMemo(() => {
    if (!teamSummary) return null;
    const slaPontos = teamSummary.slaMedia >= 100 ? 35.0 : (teamSummary.slaMedia >= 90 ? 30.0 : 0.0);
    const reincIndPontos = teamSummary.reincidenciaMedia <= 7.0 ? 15.0 : (teamSummary.reincidenciaMedia <= 10.0 ? 10.0 : 0.0);
    const reincEqPct = teamSummary.reincidenciaEquipeMedia ?? teamSummary.reincidenciaMedia;
    const reincEqPontos = reincEqPct <= 7.0 ? 15.0 : (reincEqPct <= 10.0 ? 10.0 : 0.0);
    const perdasPontos = teamSummary.perdasMedia <= 1.0 ? 20.0 : (teamSummary.perdasMedia <= 2.0 ? 15.0 : 0.0);
    const pecasPontos = teamSummary.pecasMedia <= 25.0 ? 15.0 : 0.0;
    const tot = Number((slaPontos + perdasPontos + reincIndPontos + reincEqPontos + pecasPontos).toFixed(1));
    return {
      tecnico: hasGlobalScope ? 'Operação Geral' : (supervisorLogado?.nomeCompleto || 'Equipe de Supervisão'),
      matricula: 'OPERACAO',
      localEquipe: selectedEquipe !== 'all' ? selectedEquipe : 'Todas as Bases',
      pontosTotal: tot,
      percentualSla: teamSummary.slaMedia,
      pontosSla: slaPontos,
      percentualReincidenciaEquipe: reincEqPct,
      pontosReincidenciaEquipe: reincEqPontos,
      percentualReincidencia: teamSummary.reincidenciaMedia,
      pontosReincidencia: reincIndPontos,
      percentualEficienciaPecas: teamSummary.pecasMedia,
      pontosPecas: pecasPontos,
      percentualPerdidos: teamSummary.perdasMedia,
      pontosPerdidos: perdasPontos,
      elegivel: tot >= 70,
      motivoInelegibilidade: ''
    };
  }, [teamSummary, hasGlobalScope, supervisorLogado, selectedEquipe]);

  const handleSelectTecnico = (t: any) => {
    const val = t.matricula || String(t.idTecnico);
    setSelectedTecnicoIdentifier(val);
    setSearchTecnicoQuery(`${toTitleCase(t.nomeCompleto)} (${t.matricula || t.idTecnico})`);
    setIsSearchOpen(false);
  };

  const handleResetToAll = () => {
    setSelectedTecnicoIdentifier('all');
    setSearchTecnicoQuery('');
    setIsSearchOpen(false);
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-[60vh]">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  const escopoNomeOperacao = hasGlobalScope
    ? 'Toda a Operação' 
    : (supervisorLogado?.nomeCompleto || 'Equipe');

  if (hasGlobalScope || (user?.cargo || '').toUpperCase().includes('COORDENADOR')) {
    const isSpecificSupervisor = selectedSupervisor !== 'all' && supervisorEfetivoId !== 'all';
    const auditSupObj = isSpecificSupervisor
      ? listaSupervisores.find((s) => Number(s.idSupervisor) === Number(supervisorEfetivoId))
      : null;

    return (
      <>
        <SupervisorDashboardScreen
          key={isSpecificSupervisor ? String(supervisorEfetivoId) : 'global'}
          moderadorPanelMode={true}
          showSupervisorSelector={hasGlobalScope}
          auditSupervisorId={isSpecificSupervisor ? Number(supervisorEfetivoId) : undefined}
          auditSupervisorName={auditSupObj?.nomeCompleto}
          auditSupervisoresList={listaSupervisores}
          onChangeAuditSupervisor={(val) => {
            useSupervisorScopeStore.getState().resetScope();
            setSelectedEquipe('all');
            setSelectedTecnicoIdentifier('all');
            setSelectedSupervisor(val);
          }}
          semTecnicoResumo={hasGlobalScope ? semTecnicoResumo : null}
          onOpenSemTecnicoModal={() => setIsModalSemTecnicoOpen(true)}
        />
        <ModalChamadosSemTecnico
          isOpen={isModalSemTecnicoOpen}
          onClose={() => setIsModalSemTecnicoOpen(false)}
          selectedMonth={selectedMonth}
          campanhaId={selectedCampanha?.idCampanha}
          idSupervisor={supervisorEfetivoId !== 'all' ? Number(supervisorEfetivoId) : undefined}
          isReadOnly={!isModerador}
          onChamadoAtualizado={handleChamadoSemTecnicoAtualizado}
        />
      </>
    );
  }

  return (
    <div className="w-full space-y-4 sm:space-y-6 pb-8">
      <BentoCard className="flex flex-col 2xl:flex-row 2xl:items-center justify-between gap-3 sm:gap-5 p-3.5 sm:p-5 md:p-6 shadow-xl relative z-30 overflow-visible">
        <div>
          <div className="flex items-center gap-2.5 sm:gap-3">
            <div className="p-2 sm:p-2.5 rounded-xl sm:rounded-2xl bg-primary/10 border border-primary/20 text-primary flex items-center justify-center shadow-inner">
              <Users size={20} className="sm:hidden" />
              <Users size={22} className="hidden sm:block" />
            </div>
            <div>
              <h1 className="text-lg sm:text-xl md:text-2xl font-black text-light-text-main dark:text-text-main tracking-tight leading-tight">
                Painel de Supervisão
              </h1>
              <p className="text-[11px] sm:text-xs text-light-text-muted dark:text-text-muted mt-0.5 font-medium">
                {isModerador 
                  ? 'Visão Global • Moderação da Operação' 
                  : `Gestão de Operação • ${supervisorLogado?.nomeCompleto ? toTitleCase(supervisorLogado.nomeCompleto) : (user?.nomeCompleto || 'Supervisor')}`}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row sm:flex-wrap items-stretch sm:items-end gap-2 sm:gap-3 w-full 2xl:w-auto">
          
          {/* SELETOR GLOBAL DE SEGMENTO [ Total | Gov | Corp ] conforme dashboard5.excalidraw */}
          <div className="w-full sm:w-auto">
            <label className="block text-[10px] sm:text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider mb-1 ml-0.5">
              Segmento
            </label>
            <div className="h-[2.25rem] sm:h-[2.5rem] flex items-center">
              <SegmentoFilterPill
                value={selectedSegmento}
                onChange={setSelectedSegmento}
              />
            </div>
          </div>

          {/* SELETOR DE SUPERVISOR (Exclusivo para Moderadores) */}
          {isModerador && (
            <div className="w-full sm:w-auto">
              <label className="block text-[0.6875rem] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider mb-[0.25rem] ml-[0.25rem]">
                Supervisor
              </label>
              <div className="relative">
                <select
                  value={selectedSupervisor}
                  onChange={(e) => setSelectedSupervisor(e.target.value)}
                  className="w-full sm:w-44 lg:w-48 max-w-full appearance-none glass-bento border border-light-border/60 dark:border-white/10 text-light-text-main dark:text-text-main text-xs font-semibold rounded-full py-2.5 pl-4 pr-9 focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/30 transition-all shadow-inner cursor-pointer [&>option]:bg-light-surface [&>option]:dark:bg-surface [&>option]:text-light-text-main [&>option]:dark:text-text-main"
                >
                  <option value="all">Todos os Supervisores</option>
                  {listaSupervisores
                    .filter(s => {
                      const roleUp = (s.role || '').toUpperCase();
                      const matUp = String(s.matricula || '').trim().toUpperCase();
                      const nomeUp = String(s.nomeCompleto || '').toUpperCase();
                      if (roleUp === 'MODERADOR') return false;
                      if (['72916-SUP', '72916', '72916-TEC', 'ADMIN'].includes(matUp)) return false;
                      if (nomeUp.includes('(SUPERVISOR)') || nomeUp.includes('TESTE')) return false;
                      return true;
                    })
                    .map(s => (
                      <option key={s.idSupervisor} value={s.matricula || s.idSupervisor?.toString()}>
                        {toTitleCase(s.nomeCompleto)}
                      </option>
                    ))}
                </select>
                <ChevronDown size={14} className="absolute right-3.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none" />
              </div>
            </div>
          )}

          {/* SELETOR DE BASE ATP (Disponível para Supervisor e Moderador) */}
          <div className="w-full sm:w-auto">
            <label className="block text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider mb-1 ml-1">
              Base ATP
            </label>
            <div className="relative">
              <select
                value={selectedEquipe}
                onChange={(e) => setSelectedEquipe(e.target.value)}
                className="w-full sm:w-52 lg:w-60 max-w-full appearance-none glass-bento border border-light-border/60 dark:border-white/10 text-light-text-main dark:text-text-main text-xs font-semibold rounded-full py-2.5 pl-4 pr-9 focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/30 transition-all shadow-inner cursor-pointer [&>option]:bg-light-surface [&>option]:dark:bg-surface [&>option]:text-light-text-main [&>option]:dark:text-text-main"
              >
                <option value="all">Todas as Bases ({equipesDisponiveis.length})</option>
                {equipesDisponiveis.map(base => {
                  const eq = base.ctCodigo;
                  const label = base.nomeAtp ? `${eq} - ${toTitleCase(base.nomeAtp)} (${base.uf || ''})` : eq;
                  return <option key={eq} value={eq}>{label}</option>;
                })}
              </select>
              <ChevronDown size={14} className="absolute right-3.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none" />
            </div>
          </div>

          {/* PESQUISA INTELIGENTE DE TÉCNICO (Disponível para Supervisor e Moderador) */}
          <div className="w-full sm:w-auto relative" ref={searchContainerRef}>
            <label className="block text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider mb-1 ml-1 flex items-center justify-between">
              <span>Pesquisar Técnico</span>
              {selectedTecnicoIdentifier !== 'all' && (
                <button 
                  type="button"
                  onClick={handleResetToAll}
                  className="text-primary hover:underline lowercase font-medium tracking-normal cursor-pointer"
                >
                  limpar
                </button>
              )}
            </label>
            <div className="relative">
              <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none" />
              <input
                type="text"
                placeholder="Nome ou matrícula..."
                value={searchTecnicoQuery}
                onChange={(e) => {
                  setSearchTecnicoQuery(e.target.value);
                  setIsSearchOpen(true);
                  if (e.target.value === '' && selectedTecnicoIdentifier !== 'all') {
                    setSelectedTecnicoIdentifier('all');
                  }
                }}
                onFocus={(e) => {
                  setIsSearchOpen(true);
                  e.target.select();
                }}
                onClick={() => setIsSearchOpen(true)}
                className="w-full sm:w-56 lg:w-64 max-w-full glass-bento border border-light-border/60 dark:border-white/10 text-light-text-main dark:text-text-main text-xs font-semibold rounded-full pl-10 pr-9 py-2.5 focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/30 transition-all shadow-inner cursor-pointer placeholder:text-light-text-muted dark:placeholder:text-text-muted/60"
              />
              {searchTecnicoQuery ? (
                <button
                  type="button"
                  onClick={handleResetToAll}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main p-0.5 rounded-full hover:bg-light-surface-elevated dark:hover:bg-surface-elevated transition-colors cursor-pointer"
                  title="Limpar seleção e voltar para a Operação"
                >
                  <X size={14} />
                </button>
              ) : (
                <ChevronDown size={14} className={`absolute right-3.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted pointer-events-none transition-transform duration-200 ${isSearchOpen ? 'rotate-180' : ''}`} />
              )}
            </div>

            {/* Dropdown com Resultados da Pesquisa em Tempo Real */}
            {isSearchOpen && (
              <div className="absolute right-0 w-full sm:w-80 mt-1.5 bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-2xl shadow-2xl z-50 p-2 max-h-72 overflow-y-auto scrollbar-hide backdrop-blur-md animate-in fade-in slide-in-from-top-2 duration-150">
                {/* Opção Rápida: Visão Consolidada */}
                <button
                  type="button"
                  onClick={handleResetToAll}
                  className={`w-full text-left px-3 py-2 rounded-xl text-xs font-bold transition-all flex items-center justify-between cursor-pointer mb-1 ${
                    selectedTecnicoIdentifier === 'all'
                      ? 'bg-primary/20 text-primary border border-primary/40'
                      : 'text-light-text-secondary dark:text-text-muted hover:bg-primary/10 hover:text-primary'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <Sparkles size={14} className="text-primary" />
                    ✨ Visão Geral da Operação (Consolidada)
                  </span>
                  <span className="text-[10px] text-light-text-muted dark:text-text-muted bg-light-surface-elevated dark:bg-surface-elevated px-2 py-0.5 rounded-md font-semibold">
                    {tecnicosVisiveis.length} tec
                  </span>
                </button>

                <div className="border-t border-light-border dark:border-border/60 my-1"></div>

                {tecnicosFiltradosBusca.length === 0 ? (
                  <div className="px-3 py-4 text-center text-xs text-light-text-muted dark:text-text-muted">
                    Nenhum técnico encontrado para esta busca.
                  </div>
                ) : (
                  tecnicosFiltradosBusca.map(t => {
                    const isSelected = (t.matricula && String(t.matricula) === String(selectedTecnicoIdentifier)) || 
                                       String(t.idTecnico) === String(selectedTecnicoIdentifier);
                    return (
                      <button
                        key={t.idTecnico}
                        type="button"
                        onClick={() => handleSelectTecnico(t)}
                        className={`w-full text-left px-3 py-2 rounded-xl text-xs transition-all flex items-center justify-between cursor-pointer ${
                          isSelected
                            ? 'bg-primary/15 text-primary border border-primary/30 font-bold'
                            : 'text-light-text-secondary dark:text-text-muted hover:bg-light-surface-elevated dark:hover:bg-surface-elevated hover:text-light-text-main dark:hover:text-text-main font-medium'
                        }`}
                      >
                        <div className="truncate mr-2">
                          <p className="truncate font-semibold">{toTitleCase(t.nomeCompleto)}</p>
                          <p className="text-[10px] text-light-text-muted dark:text-text-muted">Mat: {t.matricula || 'S/M'}</p>
                        </div>
                        {t.ctBases && t.ctBases.length > 0 && (
                          <span className="shrink-0 text-[10px] bg-light-surface-elevated dark:bg-surface-elevated text-light-text-muted dark:text-text-muted border border-light-border dark:border-border px-1.5 py-0.5 rounded">
                            {t.ctBases[0]}
                          </span>
                        )}
                      </button>
                    );
                  })
                )}
              </div>
            )}
          </div>
        </div>
      </BentoCard>

      {/* ========================================================================= */}
      {/* ALERTA DE CHAMADOS SEM TÉCNICO (Exclusivo para a Moderação)               */}
      {/* ========================================================================= */}
      {isModerador && semTecnicoResumo && semTecnicoResumo.totalGeral > 0 && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-bento p-4 md:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 animate-in fade-in">
          <div className="flex items-start sm:items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-amber-500/20 text-amber-400 shrink-0 mt-0.5 sm:mt-0 border border-amber-500/30">
              <UserX size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-sm font-bold text-light-text-main dark:text-slate-100">
                  Atenção Moderação: Chamados Sem Técnico Atribuído
                </h3>
                <span className="px-2.5 py-0.5 text-[11px] font-black rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/30">
                  {semTecnicoResumo.totalGeral} {semTecnicoResumo.totalGeral === 1 ? 'chamado' : 'chamados'}
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-slate-400 mt-0.5">
                Identificados atendimentos sem identificação de técnico distribuídos em {semTecnicoResumo.regioesQtd} regiões/bases operacionais.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setIsModalSemTecnicoOpen(true)}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 text-xs font-bold rounded-xl bg-amber-600 hover:bg-amber-500 text-white transition-all shadow-md self-start sm:self-auto shrink-0 cursor-pointer"
          >
            Analisar por Região
            <ArrowRight size={14} />
          </button>
        </div>
      )}

      {/* ========================================================================= */}
      {/* CASO 1: VISÃO DA OPERAÇÃO (BENTO GRID 3x2 + RANKING DE PONTOS)            */}
      {/* ========================================================================= */}
      {selectedTecnicoIdentifier === 'all' && teamSummary && (
        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-3 duration-300">
          
          {/* A. DASHBOARD BENTO SUPERIOR (3x2, idêntico aos técnicos com interatividade) */}
          <AdminDashboardBento
            teamSummary={teamSummary}
            selectedEquipe={selectedEquipe}
            selectedEquipeNome={equipesDisponiveis.find(b => b.ctCodigo === selectedEquipe)?.nomeAtp}
            idSupervisor={supervisorEfetivoId !== 'all' ? supervisorEfetivoId : undefined}
            selectedMonth={selectedMonth}
            setSelectedMonth={setSelectedMonth}
            selectedSegmento={selectedSegmento}
            setSelectedSegmento={setSelectedSegmento}
            reincidenciaMode={adminReincidenciaMode}
            onToggleReincidenciaMode={setAdminReincidenciaMode}
            onOpenDetailsModal={() => setIsDetailsModalOpen(true)}
            onOpenSlaExplicacaoModal={() => setIsSlaExplicacaoModalOpen(true)}
            onOpenSlaModal={() => setIsSlaModalOpen(true)}
            onOpenHistoricoModal={(date?: string) => {
              setHistoricoInitialDate(date || '');
              setIsHistoricoModalOpen(true);
            }}
            onOpenPerdasModal={() => setIsPerdasModalOpen(true)}
            onOpenReincidentesModal={() => setIsReincidentesModalOpen(true)}
            onOpenPecasModal={() => setIsPecasModalOpen(true)}
          />

          {/* B. RANKING DE PONTOS DE TODOS OS TÉCNICOS (Substitui quadro inferior) */}
          <AdminRankingTable
            tecnicosVisiveis={tecnicosVisiveis}
            rankingOriginal={rankingOriginal}
            basesDisponiveis={equipesDisponiveis}
            supervisoresDisponiveis={listaSupervisores}
            isModerador={isModerador}
            selectedSupervisor={selectedSupervisor}
            onSelectSupervisor={setSelectedSupervisor}
            selectedEquipe={selectedEquipe}
            onSelectEquipe={setSelectedEquipe}
            onSelectTecnico={handleSelectTecnico}
          />
        </div>
      )}

      {/* ========================================================================= */}
      {/* CASO 1.1: ESTADO DE AVISO / TENTAR NOVAMENTE (Se os cards não carregarem)  */}
      {/* ========================================================================= */}
      {selectedTecnicoIdentifier === 'all' && !teamSummary && (
        <BentoCard className="p-8 text-center flex flex-col items-center justify-center space-y-4 animate-in fade-in duration-300">
          <div className="w-14 h-14 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center shadow-inner">
            <AlertCircle size={28} />
          </div>
          <div className="max-w-md">
            <h3 className="text-base font-bold text-light-text-main dark:text-text-main">
              Nenhum dado operacional disponível
            </h3>
            <p className="text-xs text-light-text-muted dark:text-text-muted mt-1 leading-relaxed">
              Não foram encontrados técnicos ou registros de apuração para os filtros selecionados ou houve uma oscilação na conexão com a base de dados.
            </p>
          </div>
          <button
            type="button"
            onClick={fetchData}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-white hover:bg-primary-hover text-xs font-bold transition-all shadow-md cursor-pointer active:scale-95"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
            Recarregar Dados
          </button>
        </BentoCard>
      )}

      {/* ========================================================================= */}
      {/* CASO 2: DRILL-DOWN DO TÉCNICO SELECIONADO                                 */}
      {/* ========================================================================= */}
      {selectedTecnicoIdentifier !== 'all' && displayMetricas && (
        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-300">
          
          {/* Banner Contextual do Técnico Selecionado */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-4 md:p-5 rounded-bento bg-primary/10 border border-primary/30 shadow-lg">
            <div className="flex items-center gap-3">
              <div className="w-11 h-11 rounded-2xl bg-primary/20 border border-primary/40 flex items-center justify-center text-primary-light font-black text-lg shadow-inner">
                {selectedTecnicoObj?.nomeCompleto ? selectedTecnicoObj.nomeCompleto.charAt(0).toUpperCase() : 'T'}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] uppercase font-bold text-primary bg-primary/20 px-2 py-0.5 rounded-md">
                    Visão Individual do Técnico
                  </span>
                  {selectedTecnicoObj?.ctBases && selectedTecnicoObj.ctBases.length > 0 && (
                    <span className="text-[10px] text-light-text-muted dark:text-text-muted font-medium">
                      Base: {selectedTecnicoObj.ctBases.join(', ')}
                    </span>
                  )}
                </div>
                <h2 className="text-lg md:text-xl font-bold text-light-text-main dark:text-text-main mt-0.5">
                  {toTitleCase(selectedTecnicoObj?.nomeCompleto || displayMetricas.tecnico || 'Técnico')}
                  <span className="text-light-text-muted dark:text-text-muted text-sm font-normal ml-2">
                    (Mat: {selectedTecnicoObj?.matricula || displayMetricas.matricula || selectedTecnicoIdentifier})
                  </span>
                </h2>
              </div>
            </div>

            <button
              type="button"
              onClick={handleResetToAll}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-light-surface dark:bg-surface hover:bg-primary/20 text-light-text-main dark:text-text-main hover:text-primary text-xs font-bold border border-light-borderStrong dark:border-border hover:border-light-borderHover dark:hover:border-borderHover transition-all cursor-pointer shadow-md self-start sm:self-auto shrink-0"
            >
              <ArrowLeft size={15} />
              Voltar para Visão da Operação / Ranking
            </button>
          </div>

          {/* Renderização do Dashboard Detalhado do Técnico */}
          <TecnicoMetricsUI
            metricas={metricas}
            displayMetricas={displayMetricas}
            selectedMonth={selectedMonth}
            setSelectedMonth={setSelectedMonth}
            selectedSegmento={selectedSegmento}
            setSelectedSegmento={setSelectedSegmento}
          />
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAIS INTERATIVOS DA OPERAÇÃO (Acionados pelo Bento Grid da Operação)     */}
      {/* ========================================================================= */}
      {operationalMetricas && (
        <ModalDetalhesPontuacao
          isOpen={isDetailsModalOpen}
          onClose={() => setIsDetailsModalOpen(false)}
          metricas={operationalMetricas}
        />
      )}

      {/* Modal Explicativo de Conceito e Faixas de SLA */}
      <ModalExplicacaoSla
        isOpen={isSlaExplicacaoModalOpen}
        onClose={() => setIsSlaExplicacaoModalOpen(false)}
      />

      <ModalChamadosSlaPerdidos
        isOpen={isSlaModalOpen}
        onClose={() => setIsSlaModalOpen(false)}
        tecnicoId={selectedTecnicoIdentifier !== 'all' ? Number(selectedTecnicoIdentifier) : 0}
        tecnicoNome={escopoNomeOperacao}
        selectedMonth={selectedMonth}
        percentualSla={teamSummary?.slaMedia || 0}
        pontosSla={(teamSummary?.slaMedia || 0) >= 100 ? 35.0 : (teamSummary?.slaMedia || 0) >= 90 ? 30.0 : 0}
        initialTipo={selectedTecnicoIdentifier !== 'all' ? 'individual' : 'equipe'}
        equipe={selectedEquipe !== 'all' ? selectedEquipe : undefined}
        idSupervisor={supervisorEfetivoId !== 'all' ? Number(supervisorEfetivoId) : undefined}
      />

      <ModalHistoricoChamados
        isOpen={isHistoricoModalOpen}
        onClose={() => setIsHistoricoModalOpen(false)}
        tecnicoId={selectedTecnicoIdentifier !== 'all' ? (selectedTecnicoObj?.idTecnico || Number(selectedTecnicoIdentifier)) : 0}
        initialDate={historicoInitialDate}
        mesAno={selectedMonth}
        campanhaId={selectedCampanha?.idCampanha}
        equipe={selectedEquipe !== 'all' ? selectedEquipe : undefined}
        idSupervisor={supervisorEfetivoId !== 'all' ? Number(supervisorEfetivoId) : undefined}
        segmento={selectedSegmento !== 'Total' ? selectedSegmento : undefined}
      />

      <ModalChamadosPerdas
        isOpen={isPerdasModalOpen}
        onClose={() => setIsPerdasModalOpen(false)}
        tecnicoId={selectedTecnicoIdentifier !== 'all' ? Number(selectedTecnicoIdentifier) : 0}
        tecnicoNome={selectedTecnicoIdentifier !== 'all' ? (selectedTecnicoObj?.nomeCompleto || 'Técnico') : escopoNomeOperacao}
        selectedMonth={selectedMonth}
        percentualPerdidos={selectedTecnicoIdentifier !== 'all' ? (displayMetricas?.percentualPerdidos || 0) : (teamSummary?.perdasMedia || 0)}
        pontosPerdidos={selectedTecnicoIdentifier !== 'all' ? (displayMetricas?.pontosPerdidos || 0) : undefined}
        equipe={selectedEquipe !== 'all' ? selectedEquipe : (selectedTecnicoObj?.localEquipe || undefined)}
      />

      <ModalChamadosReincidentes
        isOpen={isReincidentesModalOpen}
        onClose={() => setIsReincidentesModalOpen(false)}
        tecnicoId={selectedTecnicoIdentifier !== 'all' ? Number(selectedTecnicoIdentifier) : 0}
        tecnicoNome={selectedTecnicoIdentifier !== 'all' ? (selectedTecnicoObj?.nomeCompleto || 'Técnico') : escopoNomeOperacao}
        selectedMonth={selectedMonth}
        percentualReincidencia={
          selectedTecnicoIdentifier !== 'all'
            ? (displayMetricas?.percentualReincidencia || 0)
            : (adminReincidenciaMode === 'equipe'
              ? (teamSummary?.reincidenciaEquipeMedia ?? teamSummary?.reincidenciaMedia ?? 0)
              : (teamSummary?.reincidenciaMedia || 0))
        }
        pontosReincidencia={
          selectedTecnicoIdentifier !== 'all'
            ? (displayMetricas?.pontosReincidencia || 0)
            : (adminReincidenciaMode === 'equipe'
              ? (operationalMetricas?.pontosReincidenciaEquipe ?? 0)
              : (operationalMetricas?.pontosReincidencia ?? 0))
        }
        equipe={selectedEquipe !== 'all' ? selectedEquipe : undefined}
        idSupervisor={supervisorEfetivoId !== 'all' ? Number(supervisorEfetivoId) : undefined}
        mode={selectedTecnicoIdentifier !== 'all' ? 'individual' : adminReincidenciaMode}
      />

      <ModalChamadosPecas
        isOpen={isPecasModalOpen}
        onClose={() => setIsPecasModalOpen(false)}
        tecnicoId={selectedTecnicoIdentifier !== 'all' ? Number(selectedTecnicoIdentifier) : 0}
        tecnicoNome={selectedTecnicoIdentifier !== 'all' ? (selectedTecnicoObj?.nomeCompleto || 'Técnico') : escopoNomeOperacao}
        selectedMonth={selectedMonth}
        percentualConsumo={
          selectedTecnicoIdentifier !== 'all' 
            ? (displayMetricas?.percentualEficienciaPecas || 0) 
            : (teamSummary?.pecasMedia || 0)
        }
        pontosPecas={
          selectedTecnicoIdentifier !== 'all'
            ? (displayMetricas?.pontosPecas ?? undefined)
            : undefined
        }
        equipe={selectedEquipe !== 'all' ? selectedEquipe : undefined}
        idSupervisor={supervisorEfetivoId !== 'all' ? Number(supervisorEfetivoId) : undefined}
        segmento={selectedSegmento}
      />

      {/* Modal de Auditoria de Chamados Sem Técnico para Moderação e Gerência */}
      {hasGlobalScope && (
        <ModalChamadosSemTecnico
          isOpen={isModalSemTecnicoOpen}
          onClose={() => setIsModalSemTecnicoOpen(false)}
          selectedMonth={selectedMonth}
          campanhaId={selectedCampanha?.idCampanha}
          idSupervisor={supervisorEfetivoId !== 'all' ? supervisorEfetivoId : undefined}
          isReadOnly={!isModerador}
          onChamadoAtualizado={handleChamadoSemTecnicoAtualizado}
        />
      )}
    </div>
  );
}
