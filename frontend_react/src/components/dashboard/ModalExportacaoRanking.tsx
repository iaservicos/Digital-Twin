import React, { useState, useEffect, useMemo } from 'react';
import { createPortal } from 'react-dom';
import { 
  X, 
  FileSpreadsheet, 
  FileText, 
  Printer, 
  SlidersHorizontal, 
  CheckCircle2, 
  XCircle, 
  Trophy, 
  Users, 
  MapPin, 
  Building2, 
  Award, 
  Sparkles,
  Download,
  AlertCircle,
  Loader2,
  Calendar,
  ShieldCheck
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuthStore } from '../../store/authStore';
import { toTitleCase, formatLocalEquipe, getPrimeiroNome } from '../../utils/stringFormatters';
import { ModalValidacaoSupervisao } from './ModalValidacaoSupervisao';

interface ModalExportacaoRankingProps {
  isOpen: boolean;
  onClose: () => void;
  rankingData?: any[];
  selectedMonth?: string;
  initialCampanhaId?: number | string;
  initialSupervisorId?: number | string;
  initialBaseAtp?: string;
  initialRegiao?: string;
}

interface CampanhaOption {
  idCampanha: number;
  dataInicio: string;
  dataFim: string;
  ativa: boolean;
  duracaoMeses: number;
}

interface SupervisorOption {
  idSupervisor: number;
  idColaborador?: number;
  matricula?: string;
  nomeCompleto: string;
}

const normalizeCompare = (val?: string) =>
  (val || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();

interface BaseOption {
  ctCodigo: string;
  nomeAtp: string;
  cidade: string;
  uf: string;
  regiao?: string;
}

// Mapa Macro-Regiões
const MAPA_UF_REGIAO: Record<string, string> = {
  PR: 'Sul', SC: 'Sul', RS: 'Sul',
  SP: 'Sudeste', RJ: 'Sudeste', MG: 'Sudeste', ES: 'Sudeste',
  BA: 'Nordeste', PE: 'Nordeste', CE: 'Nordeste', RN: 'Nordeste',
  PB: 'Nordeste', AL: 'Nordeste', SE: 'Nordeste', MA: 'Nordeste', PI: 'Nordeste',
  GO: 'Centro-Oeste', MT: 'Centro-Oeste', MS: 'Centro-Oeste', DF: 'Centro-Oeste',
  AM: 'Norte', PA: 'Norte', RO: 'Norte', AC: 'Norte', TO: 'Norte', AP: 'Norte', RR: 'Norte'
};

const REGIOES_BRASIL = ['Todas', 'Sul', 'Sudeste', 'Nordeste', 'Centro-Oeste', 'Norte'];

export default function ModalExportacaoRanking({
  isOpen,
  onClose,
  rankingData = [],
  selectedMonth,
  initialCampanhaId,
  initialSupervisorId,
  initialBaseAtp,
  initialRegiao
}: ModalExportacaoRankingProps) {
  // Lista e seleção de Campanhas
  const { user } = useAuthStore();
  const canValidate = useMemo(() => {
    const r = (user?.role || '').toUpperCase();
    const c = (user?.cargo || '').toLowerCase();
    return (
      ['MODERADOR', 'ROLE_MODERADOR', 'ADMINISTRADOR', 'ROLE_ADMIN', 'ADMIN'].includes(r) ||
      c.includes('supervisor') ||
      c.includes('moderador') ||
      c.includes('coordenador')
    );
  }, [user?.role, user?.cargo]);
  const [isValidacaoModalOpen, setIsValidacaoModalOpen] = useState(false);

  const [campanhasList, setCampanhasList] = useState<CampanhaOption[]>([]);
  const [selectedCampanhaId, setSelectedCampanhaId] = useState<string>(initialCampanhaId ? String(initialCampanhaId) : '');
  const [activeRankingData, setActiveRankingData] = useState<any[]>(rankingData);
  const [loadingCampanhaData, setLoadingCampanhaData] = useState(false);

  const refreshRankingData = async (campId?: string) => {
    const targetId = campId ?? selectedCampanhaId;
    if (!targetId) return;
    setLoadingCampanhaData(true);
    try {
      const res = await api.get('/dashboard/ranking', {
        params: { campanhaId: Number(targetId) }
      });
      if (Array.isArray(res.data)) {
        setActiveRankingData(res.data);
      }
    } catch (err) {
      console.error('Erro ao atualizar dados da campanha:', err);
    } finally {
      setLoadingCampanhaData(false);
    }
  };

  // Filtros de seleção
  const [selectedSupervisor, setSelectedSupervisor] = useState<string>(initialSupervisorId ? String(initialSupervisorId) : 'TODOS');
  const [selectedRegiao, setSelectedRegiao] = useState<string>(initialRegiao || 'Todas');
  const [selectedBase, setSelectedBase] = useState<string>(initialBaseAtp || 'TODAS');
  const [selectedElegibilidade, setSelectedElegibilidade] = useState<'TODOS' | 'ELEGIVEIS' | 'INELEGIVEIS'>('TODOS');

  // Listas de opções
  const [supervisoresList, setSupervisoresList] = useState<SupervisorOption[]>([]);
  const [basesList, setBasesList] = useState<BaseOption[]>([]);
  const [loadingExportXlsx, setLoadingExportXlsx] = useState(false);
  const [loadingExportPdf, setLoadingExportPdf] = useState(false);

  // Sincroniza initialCampanhaId se fornecido externamente
  useEffect(() => {
    if (initialCampanhaId) {
      setSelectedCampanhaId(String(initialCampanhaId));
    }
  }, [initialCampanhaId, isOpen]);

  // Sincroniza dados do ranking recebidos via props se nenhuma campanha específica foi selecionada
  useEffect(() => {
    if (!selectedCampanhaId && Array.isArray(rankingData) && rankingData.length > 0) {
      setActiveRankingData(rankingData);
    }
  }, [rankingData, selectedCampanhaId]);

  // Carrega todas as campanhas cadastradas (ativas e encerradas)
  useEffect(() => {
    if (!isOpen) return;

    const loadCampanhas = async () => {
      try {
        const res = await api.get('/campanha/todas');
        if (Array.isArray(res.data) && res.data.length > 0) {
          setCampanhasList(res.data);
          const ativa = res.data.find((c: CampanhaOption) => c.ativa);
          const target = initialCampanhaId 
            ? res.data.find((c: CampanhaOption) => String(c.idCampanha) === String(initialCampanhaId)) || ativa || res.data[0]
            : ativa || res.data[0];

          if (target && !selectedCampanhaId) {
            setSelectedCampanhaId(String(target.idCampanha));
          }
        }
      } catch (err) {
        console.warn('Erro ao carregar lista de campanhas:', err);
      }
    };
    loadCampanhas();
  }, [isOpen, initialCampanhaId, selectedCampanhaId]);

  // Busca ranking e apurações reativamente sempre que a campanha selecionada mudar ou for inicializada
  useEffect(() => {
    if (!isOpen || !selectedCampanhaId) return;

    let isMounted = true;
    const fetchRankingPorCampanha = async () => {
      setLoadingCampanhaData(true);
      try {
        const res = await api.get('/dashboard/ranking', {
          params: { campanhaId: Number(selectedCampanhaId) }
        });
        if (isMounted && Array.isArray(res.data)) {
          setActiveRankingData(res.data);
        }
      } catch (err) {
        console.error('Erro ao buscar dados da campanha selecionada:', err);
      } finally {
        if (isMounted) {
          setLoadingCampanhaData(false);
        }
      }
    };

    fetchRankingPorCampanha();

    return () => {
      isMounted = false;
    };
  }, [isOpen, selectedCampanhaId]);

  // Troca de campanha: atualiza o ID selecionado (o useEffect reativo executa a busca imediatamente)
  const handleCampanhaChange = (campId: string) => {
    setSelectedCampanhaId(campId);
  };

  // Helper de formatação de rótulo de campanha
  const formatCampanhaLabel = (c: CampanhaOption) => {
    try {
      if (c.dataInicio) {
        const [y, m] = c.dataInicio.split('-');
        const meses = [
          'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
          'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
        ];
        const mesNome = meses[parseInt(m, 10) - 1] || m;
        return `Campanha ${mesNome} ${y}`;
      }
    } catch {
      // fallback
    }
    return `Campanha #${c.idCampanha}`;
  };

  const selectedCampanhaObj = useMemo(() => {
    return campanhasList.find(c => String(c.idCampanha) === String(selectedCampanhaId)) || null;
  }, [campanhasList, selectedCampanhaId]);

  const campanhaPeriodoFormatado = useMemo(() => {
    if (selectedCampanhaObj?.dataInicio && selectedCampanhaObj?.dataFim) {
      try {
        const [yIni, mIni, dIni] = selectedCampanhaObj.dataInicio.split('-');
        const [yFim, mFim, dFim] = selectedCampanhaObj.dataFim.split('-');
        return `${dIni}/${mIni}/${yIni} a ${dFim}/${mFim}/${yFim}`;
      } catch {
        return selectedMonth || 'Outubro 2026';
      }
    }
    return selectedMonth || 'Outubro 2026';
  }, [selectedCampanhaObj, selectedMonth]);

  // Sincroniza props iniciais quando o modal abre (suportando idSupervisor, idColaborador ou matrícula)
  useEffect(() => {
    if (isOpen) {
      if (initialSupervisorId && initialSupervisorId !== 'all' && initialSupervisorId !== 'TODOS') {
        const rawSup = String(initialSupervisorId).trim();
        const matchSup = supervisoresList.find(
          s =>
            String(s.idSupervisor) === rawSup ||
            (s.idColaborador !== undefined && String(s.idColaborador) === rawSup) ||
            (s.matricula !== undefined && String(s.matricula).toUpperCase() === rawSup.toUpperCase())
        );
        setSelectedSupervisor(matchSup ? String(matchSup.idSupervisor) : rawSup);
      } else {
        setSelectedSupervisor('TODOS');
      }
      if (initialBaseAtp && initialBaseAtp !== 'all') {
        setSelectedBase(initialBaseAtp);
      } else {
        setSelectedBase('TODAS');
      }
      if (initialRegiao && initialRegiao !== 'Todas') {
        setSelectedRegiao(initialRegiao);
      } else {
        setSelectedRegiao('Todas');
      }
    }
  }, [isOpen, initialSupervisorId, initialBaseAtp, initialRegiao, supervisoresList]);

  // Carrega lista de supervisores e bases cadastrados
  useEffect(() => {
    if (!isOpen) return;

    const loadOptions = async () => {
      try {
        const [resSup, resBases] = await Promise.all([
          api.get('/supervisores').catch(() => ({ data: [] })),
          api.get('/bases').catch(() => ({ data: [] }))
        ]);

        if (Array.isArray(resSup.data)) {
          setSupervisoresList(
            resSup.data.filter((s: any) => {
              const matUp = String(s?.matricula || '').trim().toUpperCase();
              const nomeUp = String(s?.nomeCompleto || '').toUpperCase();
              return !['72916-SUP', '72916', '72916-TEC', 'ADMIN'].includes(matUp) && !nomeUp.includes('(SUPERVISOR)') && !nomeUp.includes('TESTE');
            })
          );
        }
        if (Array.isArray(resBases.data)) {
          setBasesList(resBases.data);
        }
      } catch (err) {
        console.warn('Erro ao carregar opções de filtros:', err);
      }
    };

    loadOptions();
  }, [isOpen]);

  // Normalização e extração de dados enriquecidos do ranking recebido
  const enrichedRanking = useMemo(() => {
    return activeRankingData
      .filter(item => {
        // Estritamente técnicos válidos (Ativo e Emprestado) - outros status ficam de fora
        const raw = item.rawDto || item.rawObj || item;
        const status = raw.statusColaborador || raw.status_colaborador || item.statusColaborador || item.status_colaborador;
        if (status) {
          const s = String(status).trim().toLowerCase();
          return s === 'ativo' || s === 'emprestado';
        }
        return true;
      })
      .map((item, idx) => {
        const raw = item.rawDto || item.rawObj || item;
        const score = Number(item.score ?? item.pontosTotal ?? 0);
        const elegivel = Boolean(item.elegivel);
        const ctCode = raw.ctCodigoBase || (raw.ctBases && raw.ctBases[0]) || '';
        const baseLabel = item.base || raw.localEquipe || 'Base Operacional';
        
        // Resolução de Região
        let reg = raw.regiao || item.regiao || raw.base_regiao || '';
        if (!reg && raw.base_uf) {
          reg = MAPA_UF_REGIAO[raw.base_uf.toUpperCase()] || '';
        }
        if (!reg && raw.uf) {
          reg = MAPA_UF_REGIAO[raw.uf.toUpperCase()] || '';
        }
        if (!reg) reg = 'Sudeste'; // Fallback conservador

        // Supervisor
        const supervisorNome = raw.nomeGestor || raw.supervisor || raw.nomeSupervisor || item.supervisor || item.nomeGestor || 'Supervisão Geral';
        const idGestor = raw.idGestor || item.idGestor || 0;
        const idSupervisor = raw.idSupervisor || item.idSupervisor || 0;
        const ctBasesList: string[] = Array.isArray(raw.ctBases)
          ? raw.ctBases
          : Array.isArray(item.ctBases)
            ? item.ctBases
            : (ctCode ? [String(ctCode)] : []);

      // Premiação (prioriza valores oficiais proporcionais/auditados vindos do backend)
      const atingiuNotaCorte = raw.atingiuNotaCorte !== undefined ? Boolean(raw.atingiuNotaCorte) : score >= 70.0;
      let fallbackPremio = 0;
      let fallbackFaixa = 'Inelegível';
      if (atingiuNotaCorte) {
        if (score >= 90.0) {
          fallbackPremio = 300;
          fallbackFaixa = '1º Prêmio (R$ 300)';
        } else if (score >= 80.0) {
          fallbackPremio = 200;
          fallbackFaixa = '2º Prêmio (R$ 200)';
        } else if (score >= 70.0) {
          fallbackPremio = 100;
          fallbackFaixa = '3º Prêmio (R$ 100)';
        }
      }
      const premioRaw = raw.premioCalculado ?? item.premioCalculado;
      const premio = typeof premioRaw === 'number' ? premioRaw : (elegivel ? fallbackPremio : 0);
      const faixaPremio = raw.faixaPremio ?? item.faixaPremio ?? fallbackFaixa;
      const validacaoSupervisao =
        raw.validacaoSupervisao ?? item.validacaoSupervisao ?? (elegivel ? 'OK - De acordo' : 'Inelegível');
      const justificativaPremio = raw.justificativaPremio ?? item.justificativaPremio ?? '';

      return {
        posicao: item.posicaoRanking || idx + 1,
        idTecnico: item.idTecnico || raw.id_tecnico,
        matricula: item.matricula || raw.matricula || '-',
        name: item.name || raw.tecnico || raw.nomeCompleto || 'Técnico',
        regiao: reg,
        base: baseLabel,
        ctCode: String(ctCode),
        ctBases: ctBasesList.map(String),
        supervisor: supervisorNome,
        idGestor: Number(idGestor),
        idSupervisor: Number(idSupervisor),
        score: score,
        slaPct: Number(item.slaPct ?? item.percentualSla ?? raw.percentualSla ?? 0),
        slaPts: Number(item.slaPts ?? raw.pontosSla ?? 0),
        reincEqPct: Number(item.reincEqPct ?? raw.reincEqPct ?? raw.percentualReincidenciaEquipe ?? 0),
        reincEqPts: Number(item.reincEqPts ?? raw.reincEqPts ?? raw.pontosReincidenciaEquipe ?? 0),
        reincIndPct: Number(item.reincIndPct ?? item.percentualReincidencia ?? raw.percentualReincidencia ?? 0),
        reincIndPts: Number(item.reincIndPts ?? raw.reincIndPts ?? raw.pontosReincidencia ?? 0),
        perdasPct: Number(item.perdasPct ?? item.percentualPerdidos ?? raw.percentualPerdidos ?? 0),
        perdasPts: Number(item.perdasPts ?? raw.perdasPts ?? raw.pontosPerdidos ?? 0),
        pecasPct: Number(item.pecasPct ?? item.percentualEficienciaPecas ?? raw.percentualEficienciaPecas ?? 0),
        pecasPts: Number(item.pecasPts ?? raw.pecasPts ?? raw.pontosPecas ?? 0),
        chamados: Number(item.chamados ?? raw.chamados ?? raw.quantidadeProdutividade ?? raw.total_chamados ?? 0),
        elegivel: elegivel,
        atingiuNotaCorte,
        status: elegivel ? 'ELEGÍVEL' : 'INELEGÍVEL',
        premio: premio,
        faixaPremio: faixaPremio,
        validacaoSupervisao,
        justificativaPremio,
        motivo: raw.motivoInelegibilidade || (!elegivel ? (justificativaPremio || 'Nota < 70,0 pts') : 'Requisitos atingidos')
      };
    });
  }, [activeRankingData]);

  // Aplicação dos 4 seletores sobre o ranking enriquecido
  const filteredData = useMemo(() => {
    const selectedSupObj =
      selectedSupervisor !== 'TODOS'
        ? supervisoresList.find(
            s =>
              String(s.idSupervisor) === selectedSupervisor ||
              (s.idColaborador !== undefined && String(s.idColaborador) === selectedSupervisor) ||
              (s.matricula !== undefined && String(s.matricula).toUpperCase() === selectedSupervisor.toUpperCase())
          )
        : undefined;

    return enrichedRanking.filter(t => {
      // 1. Filtro de Gestão (Supervisor: idSupervisor, idGestor/idColaborador ou nome normalizado)
      if (selectedSupervisor !== 'TODOS') {
        const supIdNum = Number(selectedSupervisor);
        const matchSupId = t.idSupervisor > 0 && selectedSupObj?.idSupervisor && t.idSupervisor === Number(selectedSupObj.idSupervisor);
        const matchColabId = selectedSupObj?.idColaborador && t.idGestor === Number(selectedSupObj.idColaborador);
        const matchDirectId = !Number.isNaN(supIdNum) && supIdNum > 0 && (t.idSupervisor === supIdNum || t.idGestor === supIdNum);
        const matchSupName =
          selectedSupObj?.nomeCompleto && normalizeCompare(t.supervisor) === normalizeCompare(selectedSupObj.nomeCompleto);
        const matchRawText = normalizeCompare(t.supervisor).includes(normalizeCompare(selectedSupervisor));

        if (!matchSupId && !matchColabId && !matchDirectId && !matchSupName && !matchRawText) {
          return false;
        }
      }

      // 2. Filtro de Região
      if (selectedRegiao !== 'Todas') {
        if (t.regiao.toLowerCase() !== selectedRegiao.toLowerCase()) {
          return false;
        }
      }

      // 3. Filtro de Base ATP
      if (selectedBase !== 'TODAS') {
        const matchBase = 
          t.ctCode === selectedBase ||
          t.ctBases.includes(selectedBase) ||
          t.base.toLowerCase().includes(selectedBase.toLowerCase()) ||
          selectedBase.toLowerCase().includes(t.base.toLowerCase());
        if (!matchBase) return false;
      }

      // 4. Filtro de Elegibilidade
      if (selectedElegibilidade === 'ELEGIVEIS' && !t.elegivel) return false;
      if (selectedElegibilidade === 'INELEGIVEIS' && t.elegivel) return false;

      return true;
    });
  }, [enrichedRanking, selectedSupervisor, selectedRegiao, selectedBase, selectedElegibilidade, supervisoresList]);

  // Estatísticas do recorte selecionado
  const stats = useMemo(() => {
    const total = filteredData.length;
    const elegiveis = filteredData.filter(t => t.elegivel);
    const totalElegiveis = elegiveis.length;
    const pctElegiveis = total > 0 ? (totalElegiveis / total) * 100 : 0;
    const totalPremio = elegiveis.reduce((acc, t) => acc + t.premio, 0);
    const mediaElegiveis = totalElegiveis > 0 
      ? elegiveis.reduce((acc, t) => acc + t.score, 0) / totalElegiveis 
      : 0;

    const isGlobal = 
      selectedSupervisor === 'TODOS' && 
      selectedRegiao === 'Todas' && 
      selectedBase === 'TODAS' && 
      selectedElegibilidade === 'TODOS';

    return {
      total,
      totalElegiveis,
      pctElegiveis,
      totalPremio,
      mediaElegiveis,
      isGlobal
    };
  }, [filteredData, selectedSupervisor, selectedRegiao, selectedBase, selectedElegibilidade]);

  // Handler: Download XLSX via Backend
  const handleDownloadXlsx = async () => {
    setLoadingExportXlsx(true);
    try {
      const params: Record<string, string> = {};
      if (selectedCampanhaId) {
        params.campanhaId = selectedCampanhaId;
      }
      if (!selectedCampanhaId && selectedMonth && selectedMonth !== 'Média Final') {
        params.mesAno = selectedMonth;
      }
      if (selectedSupervisor !== 'TODOS') {
        params.supervisorId = selectedSupervisor;
      }
      if (selectedRegiao !== 'Todas') {
        params.regiao = selectedRegiao;
      }
      if (selectedBase !== 'TODAS') {
        params.baseAtp = selectedBase;
      }
      if (selectedElegibilidade !== 'TODOS') {
        params.elegibilidade = selectedElegibilidade;
      }

      const response = await api.get('/dashboard/export/ranking/xlsx', {
        params,
        responseType: 'blob'
      });

      // Dispara download no navegador
      const blob = new Blob([response.data], { 
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' 
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      
      const campSlug = selectedCampanhaObj ? formatCampanhaLabel(selectedCampanhaObj).replace(/\s+/g, '_') : 'BrilhaMais';
      const slug = stats.isGlobal ? 'Geral' : 'Recorte';
      link.download = `Resultado_${campSlug}_${slug}.xlsx`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Erro ao baixar planilha Excel:', err);
      alert('Não foi possível gerar a planilha Excel. Tente novamente.');
    } finally {
      setLoadingExportXlsx(false);
    }
  };

  // Helper: Geração do Dossiê PDF Vetorial A4 Paisagem (com Dynamic Import)
  const generatePdfDocument = async () => {
    const [{ default: jsPDF }, { default: autoTable }] = await Promise.all([
      import('jspdf'),
      import('jspdf-autotable')
    ]);

    const doc = new jsPDF({
      orientation: 'landscape',
      unit: 'mm',
      format: 'a4'
    });

    const campNome = selectedCampanhaObj ? formatCampanhaLabel(selectedCampanhaObj) : 'Programa Brilha+';
    const mesLabel = campanhaPeriodoFormatado;
    const dataEmissao = new Date().toLocaleString('pt-BR');

    // 1. Cabeçalho Corporativo Positivo
    doc.setFillColor(11, 25, 44); // #0B192C
    doc.rect(0, 0, 297, 24, 'F');

    // Faixa Ciano de Acento
    doc.setFillColor(0, 229, 255); // #00E5FF
    doc.rect(0, 24, 297, 1.5, 'F');

    // Título Principal
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(13);
    doc.setTextColor(255, 255, 255);
    doc.text(`PROGRAMA BRILHA+ • ${campNome.toUpperCase()} • RELATÓRIO OFICIAL`, 12, 10.5);

    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8.5);
    doc.setTextColor(224, 242, 254);
    doc.text(`Ciclo: ${mesLabel}  |  Emissão: ${dataEmissao}  |  Auditoria Oficial Digital Twin Positivo`, 12, 17.5);

    // Badge de Abrangência
    const textoFiltros = stats.isGlobal
      ? 'Abrangência: Nacional Completa (100% da Operação)'
      : `Filtros: Gestão: ${selectedSupervisor === 'TODOS' ? 'Todas' : 'Filtrada'} • Região: ${selectedRegiao} • Base: ${selectedBase === 'TODAS' ? 'Todas' : selectedBase} • Status: ${selectedElegibilidade}`;
    
    doc.setFontSize(8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(0, 229, 255);
    doc.text(textoFiltros, 285, 14, { align: 'right' });

    // 2. Quadro Resumo Executivo (Cards Perfeitamente Alinhados de 12mm a 285mm - Total 273mm)
    const cardY = 29;
    const cardH = 14;
    const gap = 4;
    const startX = 12;

    // Card 1: Técnicos Avaliados (Largura: 51mm)
    const c1W = 51;
    doc.setFillColor(248, 250, 252);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(startX, cardY, c1W, cardH, 2, 2, 'FD');
    doc.setFontSize(6.8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(100, 116, 139);
    doc.text('TOTAL AVALIADOS NO RECORTE', startX + 3.5, cardY + 4.8);
    doc.setFontSize(10.5);
    doc.setTextColor(15, 23, 42);
    doc.text(`${stats.total} técnicos`, startX + 3.5, cardY + 11.2);

    // Card 2: Técnicos Elegíveis (Largura: 55mm)
    const c2X = startX + c1W + gap;
    const c2W = 55;
    doc.setFillColor(248, 250, 252);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(c2X, cardY, c2W, cardH, 2, 2, 'FD');
    doc.setFontSize(6.8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(100, 116, 139);
    doc.text('TÉCNICOS ELEGÍVEIS (>= 70 PTS)', c2X + 3.5, cardY + 4.8);
    doc.setFontSize(10.5);
    doc.setTextColor(15, 23, 42);
    doc.text(`${stats.totalElegiveis} (${stats.pctElegiveis.toFixed(2).replace('.', ',')}%)`, c2X + 3.5, cardY + 11.2);

    // Card 3: Premiação Total Estimada (Largura: 55mm)
    const c3X = c2X + c2W + gap;
    const c3W = 55;
    doc.setFillColor(248, 250, 252);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(c3X, cardY, c3W, cardH, 2, 2, 'FD');
    doc.setFontSize(6.8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(100, 116, 139);
    doc.text('PREMIAÇÃO ESTIMADA TOTAL', c3X + 3.5, cardY + 4.8);
    doc.setFontSize(10.5);
    doc.setTextColor(15, 23, 42);
    doc.text(`R$ ${stats.totalPremio.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`, c3X + 3.5, cardY + 11.2);

    // Card 4: Média dos Elegíveis (Largura: 48mm)
    const c4X = c3X + c3W + gap;
    const c4W = 48;
    doc.setFillColor(248, 250, 252);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(c4X, cardY, c4W, cardH, 2, 2, 'FD');
    doc.setFontSize(6.8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(100, 116, 139);
    doc.text('MÉDIA DOS ELEGÍVEIS', c4X + 3.5, cardY + 4.8);
    doc.setFontSize(10.5);
    doc.setTextColor(15, 23, 42);
    doc.text(`${stats.mediaElegiveis.toFixed(1).replace('.', ',')} pts`, c4X + 3.5, cardY + 11.2);

    // Card 5: Maior Nota (Largura: 48mm)
    const c5X = c4X + c4W + gap;
    const c5W = 48;
    const topScore = filteredData.length > 0 ? filteredData[0].score : 0;
    doc.setFillColor(248, 250, 252);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(c5X, cardY, c5W, cardH, 2, 2, 'FD');
    doc.setFontSize(6.8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(100, 116, 139);
    doc.text('MAIOR PONTUAÇÃO', c5X + 3.5, cardY + 4.8);
    doc.setFontSize(10.5);
    doc.setTextColor(15, 23, 42);
    doc.text(`${topScore.toFixed(1).replace('.', ',')} pts`, c5X + 3.5, cardY + 11.2);

    // 3. Tabela Formatada de Resultados (16 Colunas Oficiais Brilha+ - Largura total: 273mm alinhada com as margens 12mm - 285mm)
    const tableColumns = [
      { header: '#', dataKey: 'posicao' },
      { header: 'Matrícula', dataKey: 'matricula' },
      { header: 'Nome do Técnico', dataKey: 'name' },
      { header: 'Base ATP', dataKey: 'base' },
      { header: 'Supervisor', dataKey: 'supervisor' },
      { header: 'Cham.', dataKey: 'chamados' },
      { header: 'SLA (%)', dataKey: 'slaPct' },
      { header: 'Reinc. Eq.', dataKey: 'reincEqPct' },
      { header: 'Reinc. Ind.', dataKey: 'reincIndPct' },
      { header: 'Perdas', dataKey: 'perdasPct' },
      { header: 'Peças', dataKey: 'pecasPct' },
      { header: 'Total', dataKey: 'score' },
      { header: 'Faixa de Premiação', dataKey: 'faixaPremio' },
      { header: 'Validação da Supervisão', dataKey: 'validacaoSupervisao' },
      { header: 'Status', dataKey: 'status' },
      { header: 'Premiação (R$)', dataKey: 'premio' }
    ];

    const tableRows = filteredData.map(t => ({
      posicao: String(t.posicao),
      matricula: t.matricula,
      name: toTitleCase(t.name),
      base: formatLocalEquipe(t.base),
      supervisor: getPrimeiroNome(t.supervisor),
      chamados: String(t.chamados || 0),
      slaPct: `${t.slaPct.toFixed(2).replace('.', ',')}%`,
      reincEqPct: `${t.reincEqPct.toFixed(2).replace('.', ',')}%`,
      reincIndPct: `${t.reincIndPct.toFixed(2).replace('.', ',')}%`,
      perdasPct: `${t.perdasPct.toFixed(2).replace('.', ',')}%`,
      pecasPct: `${t.pecasPct.toFixed(2).replace('.', ',')}%`,
      score: t.score.toFixed(1).replace('.', ','),
      faixaPremio: t.faixaPremio || '-',
      validacaoSupervisao: t.validacaoSupervisao || '-',
      status: t.status,
      premio: t.premio > 0 ? `R$ ${t.premio.toFixed(2).replace('.', ',')}` : '-'
    }));

    autoTable(doc, {
      startY: cardY + cardH + 5,
      margin: { top: 28, left: 12, right: 12, bottom: 12 },
      columns: tableColumns,
      body: tableRows,
      theme: 'grid',
      styles: {
        fontSize: 6.4,
        cellPadding: 1.2,
        textColor: [15, 23, 42],
        lineColor: [226, 232, 240],
        lineWidth: 0.1
      },
      headStyles: {
        fillColor: [11, 25, 44],
        textColor: [255, 255, 255],
        fontStyle: 'bold',
        fontSize: 6.1,
        cellPadding: [1.5, 0.5],
        halign: 'center',
        valign: 'middle'
      },
      columnStyles: {
        posicao: { halign: 'center', cellWidth: 7, fontStyle: 'bold' },
        matricula: { halign: 'center', cellWidth: 13 },
        name: { halign: 'left', cellWidth: 35, fontStyle: 'bold' },
        base: { halign: 'left', cellWidth: 22 },
        supervisor: { halign: 'left', cellWidth: 14 },
        chamados: { halign: 'center', cellWidth: 12 },
        slaPct: { halign: 'right', cellWidth: 13 },
        reincEqPct: { halign: 'right', cellWidth: 15 },
        reincIndPct: { halign: 'right', cellWidth: 15 },
        perdasPct: { halign: 'right', cellWidth: 13 },
        pecasPct: { halign: 'right', cellWidth: 13 },
        score: { halign: 'right', cellWidth: 12, fontStyle: 'bold' },
        faixaPremio: { halign: 'center', cellWidth: 22 },
        validacaoSupervisao: { halign: 'left', cellWidth: 31, fontStyle: 'bold', fontSize: 6.1 },
        status: { halign: 'center', cellWidth: 18, fontStyle: 'bold', fontSize: 6.3 },
        premio: { halign: 'right', cellWidth: 18, fontStyle: 'bold' }
      },
      alternateRowStyles: {
        fillColor: [248, 250, 252]
      },
      didParseCell: (data) => {
        // Alinhamento dos cabeçalhos 100% centralizado e sem quebra de linha
        if (data.section === 'head') {
          data.cell.styles.cellPadding = [1.5, 0.5];
          data.cell.styles.valign = 'middle';
          data.cell.styles.halign = 'center';
        }
        if (data.section === 'body') {
          // Destaque para Status Elegível / Inelegível
          if (data.column.dataKey === 'status') {
            data.cell.styles.cellPadding = 1.0;
            if (data.cell.raw === 'ELEGÍVEL') {
              data.cell.styles.textColor = [5, 150, 105]; // verde
            } else {
              data.cell.styles.textColor = [225, 29, 72]; // vermelho
            }
          }
          // Destaque para Validação da Supervisão
          if (data.column.dataKey === 'validacaoSupervisao') {
            const rawVal = String(data.cell.raw || '');
            if (rawVal.startsWith('Férias')) {
              data.cell.styles.textColor = [180, 83, 9]; // âmbar
            } else if (rawVal.startsWith('Inelegível')) {
              data.cell.styles.textColor = [225, 29, 72]; // vermelho
            } else if (rawVal === 'OK - De acordo') {
              data.cell.styles.textColor = [5, 150, 105]; // verde
            }
          }
          // Destaque para Pontuação Total
          if (data.column.dataKey === 'score') {
            data.cell.styles.textColor = [15, 23, 42];
          }
          // Destaque para Premiação
          if (data.column.dataKey === 'premio' && data.cell.raw !== '-') {
            data.cell.styles.textColor = [4, 120, 87];
          }
        }
      },
      didDrawPage: (data) => {
        // Rodapé em todas as páginas alinhado a 12mm
        const pageCount = (doc as any).internal.getNumberOfPages();
        doc.setFontSize(7);
        doc.setFont('helvetica', 'normal');
        doc.setTextColor(148, 163, 184);
        doc.text(
          `Página ${data.pageNumber} de ${pageCount}  •  Programa Brilha+  •  Positivo Tecnologia  •  Documento gerado em ${dataEmissao}`,
          12,
          204
        );
      }
    });

    // Bloco opcional com Memória de Cálculo & Justificativas (Férias Proporcionais / Bloqueios de Supervisão)
    const notasAuditoria = filteredData.filter(
      (t) =>
        t.justificativaPremio &&
        (String(t.validacaoSupervisao || '').startsWith('Férias') ||
          String(t.validacaoSupervisao || '').startsWith('Inelegível -'))
    );
    if (notasAuditoria.length > 0) {
      const startNotasY = ((doc as any).lastAutoTable?.finalY || 180) + 5;
      autoTable(doc, {
        startY: startNotasY,
        margin: { top: 28, left: 12, right: 12, bottom: 12 },
        columns: [
          { header: 'Matrícula', dataKey: 'matricula' },
          { header: 'Técnico', dataKey: 'name' },
          { header: 'Validação da Supervisão', dataKey: 'validacaoSupervisao' },
          { header: 'Justificativa / Memória do Cálculo', dataKey: 'justificativaPremio' },
          { header: 'Valor Calculado', dataKey: 'premio' }
        ],
        body: notasAuditoria.map((t) => ({
          matricula: t.matricula,
          name: toTitleCase(t.name),
          validacaoSupervisao: t.validacaoSupervisao,
          justificativaPremio: t.justificativaPremio,
          premio: t.premio > 0 ? `R$ ${t.premio.toFixed(2).replace('.', ',')}` : 'R$ 0,00'
        })),
        theme: 'grid',
        styles: {
          fontSize: 6.5,
          cellPadding: 1.4,
          textColor: [30, 41, 59],
          lineColor: [226, 232, 240],
          lineWidth: 0.1
        },
        headStyles: {
          fillColor: [30, 41, 59],
          textColor: [255, 255, 255],
          fontStyle: 'bold',
          fontSize: 6.5
        },
        columnStyles: {
          matricula: { cellWidth: 22, halign: 'center' },
          name: { cellWidth: 52, fontStyle: 'bold' },
          validacaoSupervisao: { cellWidth: 46 },
          justificativaPremio: { cellWidth: 128 },
          premio: { cellWidth: 25, halign: 'right', fontStyle: 'bold' }
        }
      });
    }

    return doc;
  };

  // Handler: Download PDF Direto
  const handleDownloadPdf = async () => {
    setLoadingExportPdf(true);
    try {
      const doc = await generatePdfDocument();
      const campSlug = selectedCampanhaObj ? formatCampanhaLabel(selectedCampanhaObj).replace(/\s+/g, '_') : 'BrilhaMais';
      const slug = stats.isGlobal ? 'Geral' : 'Recorte';
      doc.save(`Resultado_${campSlug}_${slug}.pdf`);
    } catch (err) {
      console.error('Erro ao gerar PDF:', err);
      alert('Não foi possível gerar o arquivo PDF. Tente novamente.');
    } finally {
      setLoadingExportPdf(false);
    }
  };

  // Handler: Visualizar / Imprimir PDF
  const handlePrintPdf = async () => {
    try {
      const doc = await generatePdfDocument();
      const blobUrl = doc.output('bloburl');
      window.open(blobUrl, '_blank');
    } catch (err) {
      console.error('Erro ao abrir visualização de impressão:', err);
      alert('Não foi possível abrir a impressão. Tente o download direto em PDF.');
    }
  };

  // Reseta todos os seletores para o padrão "extrair tudo"
  const handleLimparFiltros = () => {
    setSelectedSupervisor('TODOS');
    setSelectedRegiao('Todas');
    setSelectedBase('TODAS');
    setSelectedElegibilidade('TODOS');
  };

  if (!isOpen) return null;

  return createPortal(
    <div 
      className="fixed inset-0 lg:left-64 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/65 backdrop-blur-md animate-fade-in"
      onClick={onClose}
    >
      <div 
        className="glass-bento border border-light-border dark:border-border rounded-2xl w-full max-w-3xl flex flex-col shadow-2xl overflow-hidden transition-all max-h-[92vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* CABEÇALHO DO MODAL */}
        <div className="px-5 py-4 border-b border-light-border dark:border-border bg-light-background/80 dark:bg-input-bg/70 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-primary/10 border border-primary/25 text-primary flex items-center justify-center shadow-xs">
              <FileSpreadsheet size={22} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base sm:text-lg font-black text-light-text-main dark:text-text-main tracking-tight">
                  Extrair Resultados da Campanha
                </h3>
                <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
                  PDF & XLSX
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted mt-0.5">
                Saída oficial de encerramento, pontuação por KPI e premiação para RH, auditoria e gestão.
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 text-light-text-muted hover:text-light-text-main dark:text-text-muted dark:hover:text-text-main hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover rounded-xl transition-colors cursor-pointer"
            title="Fechar"
          >
            <X size={20} />
          </button>
        </div>

        {/* CORPO DO MODAL: FILTROS + RESUMO */}
        <div className="p-5 space-y-4 max-h-[75vh] overflow-y-auto scrollbar-hide">
          
          {/* BARRA DE FILTROS PARAMETRIZADOS (4 SELETORES) */}
          <div className="bg-light-background dark:bg-input-bg/50 border border-light-borderStrong/60 dark:border-border/60 rounded-2xl p-4 space-y-3">
            <div className="flex items-center justify-between pb-2 border-b border-light-borderStrong/40 dark:border-border/40">
              <span className="text-xs font-bold text-light-text-main dark:text-text-main flex items-center gap-2">
                <SlidersHorizontal size={14} className="text-primary" />
                Seletores de Extração (Filtros Opcionais)
              </span>
              {!stats.isGlobal && (
                <button
                  onClick={handleLimparFiltros}
                  className="text-[11px] font-bold text-primary hover:underline cursor-pointer"
                >
                  Limpar Seleção (Extrair Tudo)
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              
              {/* 0. SELETOR DE CAMPANHA / CICLO */}
              <div className="space-y-1 sm:col-span-2">
                <div className="flex items-center justify-between">
                  <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-1.5">
                    <Calendar size={12} className="text-primary" />
                    Ciclo da Campanha (Ativas ou Concluídas)
                  </label>
                  {selectedCampanhaObj && (
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                      selectedCampanhaObj.ativa 
                        ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30' 
                        : 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30'
                    }`}>
                      {selectedCampanhaObj.ativa ? '● Campanha Ativa' : '✓ Campanha Encerrada'}
                    </span>
                  )}
                </div>
                <div className="relative">
                  <select
                    value={selectedCampanhaId}
                    onChange={(e) => handleCampanhaChange(e.target.value)}
                    disabled={loadingCampanhaData}
                    className="w-full bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main rounded-xl p-2.5 text-xs font-semibold focus:border-primary outline-none transition-all cursor-pointer disabled:opacity-60"
                  >
                    {campanhasList.map(c => {
                      const statusTag = c.ativa ? '(Ativa)' : '(Encerrada)';
                      return (
                        <option key={c.idCampanha} value={String(c.idCampanha)}>
                          {formatCampanhaLabel(c)} {statusTag}
                        </option>
                      );
                    })}
                  </select>
                  {loadingCampanhaData && (
                    <div className="absolute right-3 top-2.5 flex items-center gap-1.5 text-[11px] text-primary font-bold">
                      <Loader2 size={13} className="animate-spin" />
                      <span>Carregando dados...</span>
                    </div>
                  )}
                </div>
              </div>

              {/* 1. SELETOR DE GESTÃO (SUPERVISOR) */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-1.5">
                  <Users size={12} className="text-primary" />
                  Gestão (Supervisor)
                </label>
                <select
                  value={selectedSupervisor}
                  onChange={(e) => setSelectedSupervisor(e.target.value)}
                  className="w-full bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main rounded-xl p-2 text-xs font-semibold focus:border-primary outline-none transition-all cursor-pointer"
                >
                  <option value="TODOS">Todos os Supervisores (Nacional)</option>
                  {supervisoresList.map(s => (
                    <option key={s.idSupervisor} value={String(s.idSupervisor)}>
                      {toTitleCase(s.nomeCompleto)}
                    </option>
                  ))}
                </select>
              </div>

              {/* 2. SELETOR DE REGIÃO */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-1.5">
                  <MapPin size={12} className="text-primary" />
                  Região Geográfica
                </label>
                <select
                  value={selectedRegiao}
                  onChange={(e) => setSelectedRegiao(e.target.value)}
                  className="w-full bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main rounded-xl p-2 text-xs font-semibold focus:border-primary outline-none transition-all cursor-pointer"
                >
                  {REGIOES_BRASIL.map(r => (
                    <option key={r} value={r}>
                      {r === 'Todas' ? 'Todas as Regiões' : `Região ${r}`}
                    </option>
                  ))}
                </select>
              </div>

              {/* 3. SELETOR DE BASE ATP */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-1.5">
                  <Building2 size={12} className="text-primary" />
                  Base Operacional (ATP)
                </label>
                <select
                  value={selectedBase}
                  onChange={(e) => setSelectedBase(e.target.value)}
                  className="w-full bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main rounded-xl p-2 text-xs font-semibold focus:border-primary outline-none transition-all cursor-pointer"
                >
                  <option value="TODAS">Todas as Bases Operacionais</option>
                  {basesList.map(b => (
                    <option key={b.ctCodigo} value={b.ctCodigo}>
                      {formatLocalEquipe(b.cidade || b.nomeAtp)} ({b.uf})
                    </option>
                  ))}
                </select>
              </div>

              {/* 4. SELETOR DE ELEGIBILIDADE */}
              <div className="space-y-1">
                <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted flex items-center gap-1.5">
                  <Award size={12} className="text-primary" />
                  Elegibilidade da Campanha
                </label>
                <select
                  value={selectedElegibilidade}
                  onChange={(e) => setSelectedElegibilidade(e.target.value as any)}
                  className="w-full bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main rounded-xl p-2 text-xs font-semibold focus:border-primary outline-none transition-all cursor-pointer"
                >
                  <option value="TODOS">Todos os Colaboradores (Base Completa)</option>
                  <option value="ELEGIVEIS">🏆 Apenas Técnicos Elegíveis (≥ 70 pts)</option>
                  <option value="INELEGIVEIS">✕ Apenas Inelegíveis / Não Pontuados</option>
                </select>
              </div>

            </div>
          </div>

          {/* PAINEL DE METRICAS EM TEMPO REAL DO RECORTE */}
          <div className="p-4 rounded-2xl bg-gradient-to-br from-primary/10 via-light-surface to-light-surface dark:from-primary/10 dark:via-surface dark:to-surface border border-primary/20 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-black text-light-text-main dark:text-text-main uppercase tracking-wider">
                  Prévia do Recorte Selecionado
                </span>
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                  stats.isGlobal 
                    ? 'bg-primary/20 text-primary border border-primary/30' 
                    : 'bg-amber-500/20 text-amber-500 border border-amber-500/30'
                }`}>
                  {stats.isGlobal ? 'Extração Global (100% da Base)' : 'Recorte com Filtros'}
                </span>
              </div>
              <span className="text-[11px] text-light-text-muted dark:text-text-muted">
                Ciclo: <strong>{selectedCampanhaObj ? `${formatCampanhaLabel(selectedCampanhaObj)} (${campanhaPeriodoFormatado})` : (selectedMonth || 'Outubro 2026')}</strong>
              </span>
            </div>

            {/* CARDS DE IMPACTO */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <div className="p-2.5 rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong/60 dark:border-border">
                <span className="text-[10px] uppercase font-bold text-light-text-muted dark:text-text-muted block">
                  Técnicos no Filtro
                </span>
                <span className="text-lg font-black text-light-text-main dark:text-text-main mt-0.5 flex items-center gap-1.5">
                  {loadingCampanhaData ? <Loader2 size={16} className="animate-spin text-primary" /> : stats.total}
                </span>
              </div>

              <div className="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/25">
                <span className="text-[10px] uppercase font-bold text-emerald-600 dark:text-emerald-400 block">
                  Elegíveis (≥ 70 pts)
                </span>
                <span className="text-lg font-black text-emerald-600 dark:text-emerald-400 mt-0.5 flex items-center gap-1.5">
                  {loadingCampanhaData ? (
                    <Loader2 size={16} className="animate-spin text-emerald-500" />
                  ) : (
                    <>
                      {stats.totalElegiveis} <span className="text-xs font-normal">({stats.pctElegiveis.toFixed(2)}%)</span>
                    </>
                  )}
                </span>
              </div>

              <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25">
                <span className="text-[10px] uppercase font-bold text-amber-600 dark:text-amber-400 block">
                  Premiação Estimada
                </span>
                <span className="text-lg font-black text-amber-600 dark:text-amber-400 mt-0.5 flex items-center gap-1.5">
                  {loadingCampanhaData ? (
                    <Loader2 size={16} className="animate-spin text-amber-500" />
                  ) : (
                    `R$ ${stats.totalPremio.toLocaleString('pt-BR', { minimumFractionDigits: Number.isInteger(stats.totalPremio) ? 0 : 2, maximumFractionDigits: 2 })}`
                  )}
                </span>
              </div>

              <div className="p-2.5 rounded-xl bg-primary/10 border border-primary/25">
                <span className="text-[10px] uppercase font-bold text-primary block">
                  Média dos Elegíveis
                </span>
                <span className="text-lg font-black text-primary mt-0.5 flex items-center gap-1.5">
                  {loadingCampanhaData ? (
                    <Loader2 size={16} className="animate-spin text-primary" />
                  ) : (
                    <>
                      {stats.mediaElegiveis.toFixed(1)} <span className="text-xs font-normal">pts</span>
                    </>
                  )}
                </span>
              </div>
            </div>

            {loadingCampanhaData ? (
              <div className="p-3 rounded-xl bg-primary/10 border border-primary/20 text-primary text-xs flex items-center justify-center gap-2">
                <Loader2 size={16} className="animate-spin text-primary" />
                <span>Carregando dados oficiais da campanha selecionada...</span>
              </div>
            ) : stats.total === 0 ? (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-500 text-xs flex items-center gap-2">
                <AlertCircle size={16} />
                <span>Nenhum técnico encontrado para a combinação de filtros selecionada.</span>
              </div>
            ) : null}
          </div>

        </div>

        {/* RODAPÉ DO MODAL: BOTÕES DE AÇÃO */}
        <div className="px-5 py-3.5 border-t border-light-border dark:border-border bg-light-background/80 dark:bg-input-bg/70 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            {canValidate && (
              <button
                type="button"
                onClick={() => setIsValidacaoModalOpen(true)}
                disabled={loadingCampanhaData}
                className="flex-1 sm:flex-initial px-4 py-2 text-xs font-bold rounded-xl bg-amber-500/15 hover:bg-amber-500/25 text-amber-600 dark:text-amber-300 border border-amber-500/35 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50"
                title="Validar elegibilidade, advertências, desligamentos, contratos temporários e férias proporcionais"
              >
                <ShieldCheck size={15} />
                <span>Validar Supervisão</span>
              </button>
            )}

            <button
              onClick={handlePrintPdf}
              disabled={loadingCampanhaData || stats.total === 0}
              className="flex-1 sm:flex-initial px-4 py-2 text-xs font-bold rounded-xl bg-light-surface-elevated hover:bg-light-buttonBgHover text-light-text-secondary dark:bg-surface-elevated dark:text-text-muted dark:hover:text-text-main border border-light-borderStrong dark:border-border flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50"
              title="Visualizar documento em tela cheia e imprimir"
            >
              <Printer size={15} />
              <span>Visualizar / Imprimir</span>
            </button>
          </div>

          <div className="flex items-center gap-2.5 w-full sm:w-auto">
            {/* BOTÃO EXCEL (.XLSX) */}
            <button
              onClick={handleDownloadXlsx}
              disabled={loadingExportXlsx || loadingCampanhaData || stats.total === 0}
              className="flex-1 sm:flex-initial px-4 py-2.5 text-xs font-black rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white shadow-md shadow-emerald-600/20 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50"
            >
              {loadingExportXlsx ? (
                <>
                  <Loader2 size={15} className="animate-spin" />
                  <span>Gerando Excel...</span>
                </>
              ) : (
                <>
                  <FileSpreadsheet size={15} />
                  <span>Baixar Excel (.xlsx)</span>
                </>
              )}
            </button>

            {/* BOTÃO PDF (.PDF) */}
            <button
              onClick={handleDownloadPdf}
              disabled={loadingExportPdf || loadingCampanhaData || stats.total === 0}
              className="flex-1 sm:flex-initial px-4 py-2.5 text-xs font-black rounded-xl bg-primary hover:bg-primary/90 text-slate-950 shadow-md shadow-primary/20 flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50"
            >
              {loadingExportPdf ? (
                <>
                  <Loader2 size={15} className="animate-spin" />
                  <span>Gerando PDF...</span>
                </>
              ) : (
                <>
                  <FileText size={15} />
                  <span>Baixar Relatório PDF</span>
                </>
              )}
            </button>
          </div>
        </div>

        <ModalValidacaoSupervisao
          isOpen={isValidacaoModalOpen}
          onClose={() => setIsValidacaoModalOpen(false)}
          campanhaId={selectedCampanhaId}
          mesAno={!selectedCampanhaId ? selectedMonth : undefined}
          supervisorId={selectedSupervisor}
          regiao={selectedRegiao}
          baseAtp={selectedBase}
          onSaved={() => refreshRankingData(selectedCampanhaId)}
        />

      </div>
    </div>,
    document.body
  );
}

