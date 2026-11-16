import React, { useState, useEffect, useMemo } from 'react';
import { createPortal } from 'react-dom';
import { 
  X, 
  FileSpreadsheet, 
  FileText, 
  Users, 
  UserX, 
  ShieldCheck, 
  Activity, 
  Search, 
  Calendar, 
  Filter, 
  Download, 
  Loader2, 
  ChevronLeft, 
  ChevronRight,
  Sparkles,
  Building2,
  Clock,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import { api } from '../../services/api';
import { BentoCard } from '../ui/BentoCard';
import { Button } from '../ui/Button';

interface CampanhaItem {
  idCampanha: number;
  dataInicio: string;
  dataFim: string;
  ativa: boolean;
  duracaoMeses: number;
}

interface ColaboradorItem {
  idRegistro: number;
  matricula: string;
  nomeCompleto: string;
  perfil: 'Técnico' | 'Supervisor' | 'Moderador';
  cargo: string;
  codigoBaseAtp?: string | null;
  cidadeUf?: string | null;
  cidadeColaborador?: string | null;
  idSupervisor?: number | null;
  nomeSupervisor: string;
  qtdAcessos: number;
  primeiroAcesso?: string | null;
  ultimoAcesso?: string | null;
  duracaoSegundos: number;
  statusAcesso: 'COM_ACESSO' | 'SEM_ACESSO';
  elegibilidade?: string | null;
  elegivel?: boolean | null;
  valorPremio?: number | null;
}

interface RelatorioData {
  periodo: {
    dataInicio: string;
    dataFim: string;
    campanhaNome: string;
    idCampanha?: number | null;
  };
  kpis: {
    totalTecnicosCadastrados: number;
    totalTecnicosAcessaram: number;
    taxaAdesaoTecnicos: number;
    totalTecnicosSemAcesso: number;
    totalSupervisoresCadastrados: number;
    totalSupervisoresAcessaram: number;
    taxaAdesaoSupervisores: number;
    totalSupervisoresSemAcesso: number;
    totalModeradoresCadastrados: number;
    totalModeradoresAcessaram: number;
    taxaAdesaoModeradores: number;
    totalModeradoresSemAcesso: number;
    totalSessoesGeral: number;
    totalSessoesFiltrados: number;
    totalFiltrados: number;
  };
  colaboradores: ColaboradorItem[];
}

interface ModalRelatorioAcessosTecnicosProps {
  isOpen: boolean;
  onClose: () => void;
}

const formatSeconds = (totalSec?: number | null) => {
  if (!totalSec || totalSec <= 0) return '0s';
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${totalSec % 60}s`;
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
      minute: '2-digit'
    });
  } catch {
    return isoStr;
  }
};

const formatDateBR = (isoStr?: string | null) => {
  if (!isoStr) return '';
  const parts = isoStr.split('-');
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return isoStr;
};

const formatBRL = (val?: number | null) => {
  if (val === undefined || val === null || val <= 0) return '-';
  return val.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
};

export default function ModalRelatorioAcessosTecnicos({
  isOpen,
  onClose
}: ModalRelatorioAcessosTecnicosProps) {
  const [campanhasList, setCampanhasList] = useState<CampanhaItem[]>([]);
  const [selectedCampanhaId, setSelectedCampanhaId] = useState<string>('');
  
  // Períodos e datas
  const [periodoPreset, setPeriodoPreset] = useState<'CAMPANHA' | 'HOJE' | '7DIAS' | '15DIAS' | 'MES' | 'CUSTOM'>('CAMPANHA');
  const [dataInicio, setDataInicio] = useState<string>('');
  const [dataFim, setDataFim] = useState<string>('');

  // Filtros
  const [perfilFiltro, setPerfilFiltro] = useState<'TODOS' | 'OPERACAO' | 'TECNICOS' | 'SUPERVISORES' | 'MODERADORES'>('OPERACAO');
  const [statusAcessoFiltro, setStatusAcessoFiltro] = useState<'TODOS' | 'COM_ACESSO' | 'SEM_ACESSO'>('TODOS');
  const [statusColaboradorFiltro, setStatusColaboradorFiltro] = useState<'ATIVOS' | 'INATIVOS' | 'TODOS'>('ATIVOS');
  const [searchTerm, setSearchTerm] = useState('');
  
  // Dados do relatório
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<RelatorioData | null>(null);
  const [loadingExportXlsx, setLoadingExportXlsx] = useState(false);
  const [loadingExportPdf, setLoadingExportPdf] = useState(false);

  // Paginação da listagem
  const [currentPage, setCurrentPage] = useState(1);
  const PAGE_SIZE = 12;

  // 1. Carrega lista de campanhas (ativas e encerradas) ao abrir o modal
  useEffect(() => {
    if (!isOpen) return;

    let isMounted = true;
    api.get('/campanha/todas')
      .then((res) => {
        if (!isMounted) return;
        const list: CampanhaItem[] = Array.isArray(res.data) ? res.data : [];
        setCampanhasList(list);

        // Define a campanha ativa como padrão inicial
        const ativa = list.find((c) => c.ativa);
        if (ativa) {
          setSelectedCampanhaId(String(ativa.idCampanha));
          setDataInicio(ativa.dataInicio ? ativa.dataInicio.split('T')[0] : '');
          setDataFim(ativa.dataFim ? ativa.dataFim.split('T')[0] : '');
        } else if (list.length > 0) {
          setSelectedCampanhaId(String(list[0].idCampanha));
          setDataInicio(list[0].dataInicio ? list[0].dataInicio.split('T')[0] : '');
          setDataFim(list[0].dataFim ? list[0].dataFim.split('T')[0] : '');
        }
      })
      .catch((err) => {
        console.error('Erro ao buscar campanhas:', err);
      });

    return () => {
      isMounted = false;
    };
  }, [isOpen]);

  // 2. Quando seleciona uma campanha no dropdown, sincroniza as datas da campanha correspondente
  const handleSelectCampanha = (idStr: string) => {
    setSelectedCampanhaId(idStr);
    if (!idStr) {
      setPeriodoPreset('MES');
      return;
    }
    const camp = campanhasList.find((c) => String(c.idCampanha) === idStr);
    if (camp) {
      setPeriodoPreset('CAMPANHA');
      setDataInicio(camp.dataInicio ? camp.dataInicio.split('T')[0] : '');
      setDataFim(camp.dataFim ? camp.dataFim.split('T')[0] : '');
    }
  };

  // 3. Aplicação de presets rápidos de datas
  const handleApplyPreset = (preset: 'CAMPANHA' | 'HOJE' | '7DIAS' | '15DIAS' | 'MES' | 'CUSTOM') => {
    setPeriodoPreset(preset);
    const hoje = new Date();
    const hojeStr = hoje.toISOString().split('T')[0];

    if (preset === 'CAMPANHA') {
      if (selectedCampanhaId) {
        const camp = campanhasList.find((c) => String(c.idCampanha) === selectedCampanhaId);
        if (camp) {
          setDataInicio(camp.dataInicio ? camp.dataInicio.split('T')[0] : '');
          setDataFim(camp.dataFim ? camp.dataFim.split('T')[0] : '');
        }
      }
    } else if (preset === 'HOJE') {
      setSelectedCampanhaId('');
      setDataInicio(hojeStr);
      setDataFim(hojeStr);
    } else if (preset === '7DIAS') {
      setSelectedCampanhaId('');
      const d7 = new Date();
      d7.setDate(d7.getDate() - 7);
      setDataInicio(d7.toISOString().split('T')[0]);
      setDataFim(hojeStr);
    } else if (preset === '15DIAS') {
      setSelectedCampanhaId('');
      const d15 = new Date();
      d15.setDate(d15.getDate() - 15);
      setDataInicio(d15.toISOString().split('T')[0]);
      setDataFim(hojeStr);
    } else if (preset === 'MES') {
      setSelectedCampanhaId('');
      const d1 = new Date(hoje.getFullYear(), hoje.getMonth(), 1);
      setDataInicio(d1.toISOString().split('T')[0]);
      setDataFim(hojeStr);
    } else if (preset === 'CUSTOM') {
      setSelectedCampanhaId('');
    }
  };

  // 4. Busca os dados do relatório com base nos filtros
  const fetchRelatorio = async () => {
    if (!isOpen) return;
    try {
      setLoading(true);
      const params: any = {
        dataInicio: dataInicio || undefined,
        dataFim: dataFim || undefined,
        idCampanha: selectedCampanhaId ? Number(selectedCampanhaId) : undefined,
        perfil: perfilFiltro !== 'TODOS' ? perfilFiltro : undefined,
        statusAcesso: statusAcessoFiltro !== 'TODOS' ? statusAcessoFiltro : undefined,
        statusColaborador: statusColaboradorFiltro,
        busca: searchTerm.trim() || undefined
      };

      const response = await api.get('/tecnicos/relatorio-acessos', { params });
      setData(response.data);
      setCurrentPage(1);
    } catch (err) {
      console.error('Erro ao buscar relatório de acessos:', err);
    } finally {
      setLoading(false);
    }
  };

  // Dispara busca quando mudam os filtros de período, perfil ou vínculo
  useEffect(() => {
    if (isOpen && (dataInicio || selectedCampanhaId)) {
      fetchRelatorio();
    }
  }, [isOpen, selectedCampanhaId, dataInicio, dataFim, perfilFiltro, statusAcessoFiltro, statusColaboradorFiltro]);

  // Debounce na busca textual
  useEffect(() => {
    if (!isOpen) return;
    const t = setTimeout(() => {
      fetchRelatorio();
    }, 350);
    return () => clearTimeout(t);
  }, [searchTerm]);

  // 5. Download do Excel (.xlsx) oficial via backend
  const handleDownloadXlsx = async () => {
    try {
      setLoadingExportXlsx(true);
      const params: any = {
        dataInicio: dataInicio || undefined,
        dataFim: dataFim || undefined,
        idCampanha: selectedCampanhaId ? Number(selectedCampanhaId) : undefined,
        perfil: perfilFiltro !== 'TODOS' ? perfilFiltro : undefined,
        statusAcesso: statusAcessoFiltro !== 'TODOS' ? statusAcessoFiltro : undefined,
        statusColaborador: statusColaboradorFiltro,
        busca: searchTerm.trim() || undefined,
        exportar: 'xlsx'
      };

      const response = await api.get('/tecnicos/relatorio-acessos', {
        params,
        responseType: 'blob'
      });

      const blob = new Blob([response.data], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `Relatorio_Acessos_${dataInicio || 'inicio'}_a_${dataFim || 'fim'}.xlsx`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Erro ao exportar Excel:', err);
      alert('Não foi possível gerar a planilha Excel. Tente novamente.');
    } finally {
      setLoadingExportXlsx(false);
    }
  };

  // 6. Geração de Relatório PDF Vetorial A4 Paisagem
  const handleDownloadPdf = async () => {
    if (!data) return;
    try {
      setLoadingExportPdf(true);
      const [{ default: jsPDF }, { default: autoTable }] = await Promise.all([
        import('jspdf'),
        import('jspdf-autotable')
      ]);

      const doc = new jsPDF({
        orientation: 'landscape',
        unit: 'mm',
        format: 'a4'
      });

      const kpis = data.kpis;
      const per = data.periodo;

      // Header Banner
      doc.setFillColor(15, 23, 42); // slate-900
      doc.rect(0, 0, 297, 24, 'F');

      doc.setTextColor(255, 255, 255);
      doc.setFont('helvetica', 'bold');
      doc.setFontSize(14);
      doc.text('RELATÓRIO DE ACESSOS À PLATAFORMA - GESTÃO DE USUÁRIOS', 14, 11);

      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(13, 148, 136); // teal-600
      doc.text(`PROGRAMA BRILHA MAIS POSITIVO • ${per.campanhaNome.toUpperCase()}`, 14, 18);

      doc.setTextColor(203, 213, 225);
      doc.text(`Período: ${formatDateBR(per.dataInicio)} a ${formatDateBR(per.dataFim)} • Emitido em: ${new Date().toLocaleString('pt-BR')}`, 283, 18, { align: 'right' });

      // Bloco de KPIs Executivos
      doc.setFillColor(248, 250, 252);
      doc.roundedRect(14, 28, 269, 22, 2, 2, 'F');
      doc.setDrawColor(226, 232, 240);
      doc.roundedRect(14, 28, 269, 22, 2, 2, 'D');

      // Colunas dos 4 KPIs
      const colWidth = 269 / 4;
      
      // KPI 1
      doc.setFontSize(8);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(100, 116, 139);
      doc.text('TÉCNICOS COM ACESSO', 14 + 6, 35);
      doc.setFontSize(13);
      doc.setTextColor(15, 23, 42);
      doc.text(`${kpis.totalTecnicosAcessaram} de ${kpis.totalTecnicosCadastrados}`, 14 + 6, 42);
      doc.setFontSize(8);
      doc.setTextColor(13, 148, 136);
      doc.text(`Taxa de Adesão: ${kpis.taxaAdesaoTecnicos}%`, 14 + 6, 47);

      // KPI 2
      doc.setFontSize(8);
      doc.setTextColor(100, 116, 139);
      doc.text('NÃO ACESSARAM', 14 + colWidth + 6, 35);
      doc.setFontSize(13);
      doc.setTextColor(180, 83, 9);
      doc.text(`${kpis.totalTecnicosSemAcesso} técnicos`, 14 + colWidth + 6, 42);
      doc.setFontSize(8);
      doc.setTextColor(148, 163, 184);
      doc.text('Sem login no período', 14 + colWidth + 6, 47);

      // KPI 3
      doc.setFontSize(8);
      doc.setTextColor(100, 116, 139);
      doc.text('SUPERVISORES COM ACESSO', 14 + colWidth * 2 + 6, 35);
      doc.setFontSize(13);
      doc.setTextColor(15, 23, 42);
      doc.text(`${kpis.totalSupervisoresAcessaram} de ${kpis.totalSupervisoresCadastrados}`, 14 + colWidth * 2 + 6, 42);
      doc.setFontSize(8);
      doc.setTextColor(99, 102, 241);
      doc.text(`Presença: ${kpis.taxaAdesaoSupervisores}%`, 14 + colWidth * 2 + 6, 47);

      // KPI 4
      doc.setFontSize(8);
      doc.setTextColor(100, 116, 139);
      doc.text('SESSÕES NO RECORTE', 14 + colWidth * 3 + 6, 35);
      doc.setFontSize(13);
      doc.setTextColor(15, 23, 42);
      doc.text(`${kpis.totalSessoesFiltrados} acessos`, 14 + colWidth * 3 + 6, 42);
      doc.setFontSize(8);
      doc.setTextColor(148, 163, 184);
      doc.text(`Filtro: ${perfilFiltro}`, 14 + colWidth * 3 + 6, 47);

      // Tabela de Colaboradores
      const tableData = data.colaboradores.map((c) => [
        c.matricula,
        c.nomeCompleto,
        c.perfil,
        c.nomeSupervisor,
        c.cidadeColaborador || c.cidadeUf || c.codigoBaseAtp || '-',
        c.statusAcesso === 'COM_ACESSO' ? 'Acessou' : 'Não acessou',
        String(c.qtdAcessos),
        formatDateTimeBR(c.ultimoAcesso),
        formatSeconds(c.duracaoSegundos),
        c.elegibilidade || '-',
        c.elegivel && c.valorPremio && c.valorPremio > 0 ? formatBRL(c.valorPremio) : '-'
      ]);

      autoTable(doc, {
        head: [['Matrícula', 'Nome Completo', 'Perfil', 'Supervisor', 'Base ATP', 'Acesso', 'Acessos', 'Último Acesso', 'Permanência', 'Elegibilidade', 'Prêmio']],
        body: tableData,
        startY: 54,
        margin: { left: 14, right: 14, bottom: 15 },
        styles: {
          fontSize: 7.5,
          cellPadding: 2,
          font: 'helvetica',
          textColor: [51, 65, 85]
        },
        headStyles: {
          fillColor: [13, 148, 136],
          textColor: [255, 255, 255],
          fontStyle: 'bold',
          halign: 'center'
        },
        alternateRowStyles: {
          fillColor: [248, 250, 252]
        },
        columnStyles: {
          0: { halign: 'center', cellWidth: 18 },
          1: { cellWidth: 48 },
          2: { halign: 'center', cellWidth: 19 },
          3: { halign: 'center', cellWidth: 24 },
          4: { halign: 'center', cellWidth: 28 },
          5: { halign: 'center', cellWidth: 22 },
          6: { halign: 'center', cellWidth: 14 },
          7: { halign: 'center', cellWidth: 31 },
          8: { halign: 'center', cellWidth: 19 },
          9: { halign: 'center', cellWidth: 24 },
          10: { halign: 'center', cellWidth: 22 }
        },
        didParseCell: (hookData) => {
          if (hookData.section === 'body') {
            const raw = String(hookData.cell.raw);
            if (hookData.column.index === 5) {
              if (raw === 'Acessou') {
                hookData.cell.styles.textColor = [4, 120, 87];
                hookData.cell.styles.fontStyle = 'bold';
              } else {
                hookData.cell.styles.textColor = [180, 83, 9];
                hookData.cell.styles.fontStyle = 'bold';
              }
            }
            if (hookData.column.index === 9) {
              if (raw === 'Elegível') {
                hookData.cell.styles.textColor = [4, 120, 87];
                hookData.cell.styles.fontStyle = 'bold';
              } else if (raw === 'Inelegível') {
                hookData.cell.styles.textColor = [190, 18, 60];
                hookData.cell.styles.fontStyle = 'bold';
              }
            }
            if (hookData.column.index === 10 && raw.startsWith('R$')) {
              hookData.cell.styles.textColor = [4, 120, 87];
              hookData.cell.styles.fontStyle = 'bold';
            }
          }
        }
      });

      doc.save(`Relatorio_Acessos_${per.dataInicio}_a_${per.dataFim}.pdf`);
    } catch (err) {
      console.error('Erro ao gerar PDF:', err);
      alert('Não foi possível gerar o arquivo PDF. Tente novamente.');
    } finally {
      setLoadingExportPdf(false);
    }
  };

  if (!isOpen) return null;

  const kpis = data?.kpis || {
    totalTecnicosCadastrados: 0,
    totalTecnicosAcessaram: 0,
    taxaAdesaoTecnicos: 0,
    totalTecnicosSemAcesso: 0,
    totalSupervisoresCadastrados: 0,
    totalSupervisoresAcessaram: 0,
    taxaAdesaoSupervisores: 0,
    totalSupervisoresSemAcesso: 0,
    totalModeradoresCadastrados: 0,
    totalModeradoresAcessaram: 0,
    taxaAdesaoModeradores: 0,
    totalModeradoresSemAcesso: 0,
    totalSessoesGeral: 0,
    totalSessoesFiltrados: 0,
    totalFiltrados: 0
  };

  const listaFiltrada = data?.colaboradores || [];
  const totalPages = Math.max(1, Math.ceil(listaFiltrada.length / PAGE_SIZE));
  const paginatedList = listaFiltrada.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-5 overflow-y-auto backdrop-blur-md bg-black/75 animate-in fade-in duration-200">
      <div className="relative w-full max-w-6xl max-h-[94vh] flex flex-col bg-light-surface/98 dark:bg-surface/98 border border-light-borderStrong dark:border-white/15 rounded-3xl shadow-2xl overflow-hidden ring-1 ring-black/10 dark:ring-white/10 text-light-text-main dark:text-text-main">
        
        {/* 1. HEADER DO MODAL */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-light-border dark:border-white/10 bg-light-surface-elevated/40 dark:bg-white/[0.02]">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-primary/10 border border-primary/20 text-primary">
              <FileText size={22} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base sm:text-lg font-black tracking-tight text-light-text-main dark:text-text-main">
                  Relatório de Acessos & Adesão à Plataforma
                </h2>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-primary/15 text-primary border border-primary/30">
                  Gestão de Usuários
                </span>
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted mt-0.5">
                Acompanhamento de acessos por período e campanha com filtro dinâmico por perfil de usuário
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-buttonBg dark:hover:bg-white/10 transition-colors cursor-pointer"
            title="Fechar Relatório"
          >
            <X size={20} />
          </button>
        </div>

        {/* 2. BARRA DE CONTROLE: CAMPANHAS & FILTROS DE PERÍODO */}
        <div className="p-6 border-b border-light-border dark:border-white/10 bg-light-surface-elevated/20 dark:bg-white/[0.01] space-y-4">
          
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3.5 items-center">
            {/* Seletor de Campanha (Vigente e Encerradas) */}
            <div className="md:col-span-5 flex flex-col gap-1">
              <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider flex items-center gap-1.5">
                <Calendar size={13} className="text-primary" />
                <span>Campanha (Ativa ou Encerradas)</span>
              </label>
              <div className="relative">
                <select
                  value={selectedCampanhaId}
                  onChange={(e) => handleSelectCampanha(e.target.value)}
                  className="w-full bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main text-xs font-bold rounded-xl px-3.5 py-2 hover:border-primary/60 focus:outline-none focus:ring-1 focus:ring-primary/40 transition-all cursor-pointer shadow-xs appearance-none"
                >
                  <option value="">Personalizar Datas Manualmente...</option>
                  {campanhasList.map((camp) => {
                    const iniFmt = formatDateBR(camp.dataInicio ? camp.dataInicio.split('T')[0] : '');
                    const fimFmt = formatDateBR(camp.dataFim ? camp.dataFim.split('T')[0] : '');
                    const labelStatus = camp.ativa ? '• ATIVA' : '• ENCERRADA';
                    return (
                      <option key={camp.idCampanha} value={camp.idCampanha}>
                        {camp.ativa ? '⭐ ' : '📁 '}
                        Campanha #{camp.idCampanha} ({iniFmt} a {fimFmt}) {labelStatus}
                      </option>
                    );
                  })}
                </select>
                <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-light-text-muted dark:text-text-muted">
                  <Filter size={13} />
                </div>
              </div>
            </div>

            {/* Presets Rápidos de Período */}
            <div className="md:col-span-7 flex flex-col gap-1">
              <label className="text-[11px] font-bold text-light-text-muted dark:text-text-muted uppercase tracking-wider">
                Atalhos Rápidos de Período
              </label>
              <div className="flex flex-wrap items-center gap-1.5 p-1 bg-light-surface/60 dark:bg-surface-elevated/40 rounded-xl border border-light-border dark:border-white/10 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => handleApplyPreset('CAMPANHA')}
                  className={`px-3 py-1.5 rounded-lg transition-all ${
                    periodoPreset === 'CAMPANHA'
                      ? 'bg-primary text-slate-950 font-black shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Campanha
                </button>
                <button
                  type="button"
                  onClick={() => handleApplyPreset('HOJE')}
                  className={`px-3 py-1.5 rounded-lg transition-all ${
                    periodoPreset === 'HOJE'
                      ? 'bg-primary text-slate-950 font-black shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Hoje
                </button>
                <button
                  type="button"
                  onClick={() => handleApplyPreset('7DIAS')}
                  className={`px-3 py-1.5 rounded-lg transition-all ${
                    periodoPreset === '7DIAS'
                      ? 'bg-primary text-slate-950 font-black shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  7 Dias
                </button>
                <button
                  type="button"
                  onClick={() => handleApplyPreset('15DIAS')}
                  className={`px-3 py-1.5 rounded-lg transition-all ${
                    periodoPreset === '15DIAS'
                      ? 'bg-primary text-slate-950 font-black shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  15 Dias
                </button>
                <button
                  type="button"
                  onClick={() => handleApplyPreset('MES')}
                  className={`px-3 py-1.5 rounded-lg transition-all ${
                    periodoPreset === 'MES'
                      ? 'bg-primary text-slate-950 font-black shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Mês Atual
                </button>
                <button
                  type="button"
                  onClick={() => handleApplyPreset('CUSTOM')}
                  className={`px-3 py-1.5 rounded-lg transition-all ${
                    periodoPreset === 'CUSTOM'
                      ? 'bg-primary text-slate-950 font-black shadow-xs'
                      : 'text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main'
                  }`}
                >
                  Livre
                </button>
              </div>
            </div>
          </div>

          {/* Linha com Intervalo de Datas Livres (quando Custom ou visível para ajuste) */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex items-center gap-2.5 text-xs">
              <span className="font-bold text-light-text-muted dark:text-text-muted">Intervalo Efetivo:</span>
              <input
                type="date"
                value={dataInicio}
                onChange={(e) => {
                  setDataInicio(e.target.value);
                  setPeriodoPreset('CUSTOM');
                  setSelectedCampanhaId('');
                }}
                className="bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main text-xs font-bold rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-primary/60 cursor-pointer"
              />
              <span className="text-light-text-muted dark:text-text-muted font-bold">até</span>
              <input
                type="date"
                value={dataFim}
                onChange={(e) => {
                  setDataFim(e.target.value);
                  setPeriodoPreset('CUSTOM');
                  setSelectedCampanhaId('');
                }}
                className="bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main text-xs font-bold rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-primary/60 cursor-pointer"
              />
            </div>

            {/* Filtros de Perfil e Status */}
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={perfilFiltro}
                onChange={(e) => setPerfilFiltro(e.target.value as any)}
                className="bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main text-xs font-bold rounded-lg px-3 py-1.5 focus:outline-none focus:border-primary/60 cursor-pointer"
              >
                <option value="OPERACAO">Operação (Técnicos + Supervisores)</option>
                <option value="TECNICOS">Apenas Técnicos</option>
                <option value="SUPERVISORES">Apenas Supervisores</option>
                <option value="MODERADORES">Apenas Moderadores</option>
                <option value="TODOS">Todos os Perfis</option>
              </select>

              <select
                value={statusAcessoFiltro}
                onChange={(e) => setStatusAcessoFiltro(e.target.value as any)}
                className="bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main text-xs font-bold rounded-lg px-3 py-1.5 focus:outline-none focus:border-primary/60 cursor-pointer"
              >
                <option value="TODOS">Todos os Status</option>
                <option value="COM_ACESSO">Acessou</option>
                <option value="SEM_ACESSO">Não acessou</option>
              </select>

              <select
                value={statusColaboradorFiltro}
                onChange={(e) => setStatusColaboradorFiltro(e.target.value as any)}
                className="bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main text-xs font-bold rounded-lg px-3 py-1.5 focus:outline-none focus:border-primary/60 cursor-pointer"
                title="Filtrar por vínculo do colaborador"
              >
                <option value="ATIVOS">Vínculo: Somente Ativos</option>
                <option value="INATIVOS">Vínculo: Somente Inativos</option>
                <option value="TODOS">Vínculo: Todos</option>
              </select>
            </div>
          </div>
        </div>

        {/* 3. CORPO PRINCIPAL COM SCROLL */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          
          {/* 4 CARDS BENTO DE KPIS EXECUTIVOS */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            
            {/* Card 1: Técnicos com Acesso (KPI Principal solicitado) */}
            <BentoCard className="p-4 border-emerald-500/25 bg-emerald-500/5 relative overflow-hidden flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                    Técnicos que Acessaram
                  </span>
                  <div className="p-1.5 rounded-xl bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
                    <Users size={16} />
                  </div>
                </div>
                <div className="flex items-baseline gap-2 mt-1">
                  <span className="text-2xl font-black text-light-text-main dark:text-text-main tracking-tight">
                    {kpis.totalTecnicosAcessaram}
                  </span>
                  <span className="text-xs font-extrabold text-light-text-muted dark:text-text-muted">
                    de {kpis.totalTecnicosCadastrados} ativos
                  </span>
                </div>
              </div>

              <div className="mt-3 space-y-1">
                <div className="flex items-center justify-between text-[10px] font-bold">
                  <span className="text-emerald-600 dark:text-emerald-400">Adesão da Equipe</span>
                  <span className="text-emerald-600 dark:text-emerald-400 font-black">{kpis.taxaAdesaoTecnicos}%</span>
                </div>
                <div className="w-full bg-light-surface dark:bg-white/10 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-teal-500 to-emerald-400 rounded-full transition-all duration-700"
                    style={{ width: `${Math.min(100, Math.max(0, kpis.taxaAdesaoTecnicos))}%` }}
                  />
                </div>
              </div>
            </BentoCard>

            {/* Card 2: Não acessaram */}
            <BentoCard className="p-4 border-amber-500/25 bg-amber-500/5 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black uppercase tracking-wider text-amber-600 dark:text-amber-400">
                    Não acessaram
                  </span>
                  <div className="p-1.5 rounded-xl bg-amber-500/10 text-amber-500 border border-amber-500/20">
                    <UserX size={16} />
                  </div>
                </div>
                <div className="flex items-baseline gap-2 mt-1">
                  <span className="text-2xl font-black text-light-text-main dark:text-text-main tracking-tight">
                    {kpis.totalTecnicosSemAcesso}
                  </span>
                  <span className="text-xs font-extrabold text-light-text-muted dark:text-text-muted">
                    técnicos
                  </span>
                </div>
              </div>

              <p className="text-[10px] text-amber-600/90 dark:text-amber-400/90 mt-3 font-semibold">
                Técnicos sem login registrado no intervalo selecionado
              </p>
            </BentoCard>

            {/* Card 3: Supervisores que Acessaram */}
            <BentoCard className="p-4 border-indigo-500/25 bg-indigo-500/5 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                    Supervisores com Acesso
                  </span>
                  <div className="p-1.5 rounded-xl bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
                    <ShieldCheck size={16} />
                  </div>
                </div>
                <div className="flex items-baseline gap-2 mt-1">
                  <span className="text-2xl font-black text-light-text-main dark:text-text-main tracking-tight">
                    {kpis.totalSupervisoresAcessaram}
                  </span>
                  <span className="text-xs font-extrabold text-light-text-muted dark:text-text-muted">
                    de {kpis.totalSupervisoresCadastrados}
                  </span>
                </div>
              </div>

              <div className="mt-3 space-y-1">
                <div className="flex items-center justify-between text-[10px] font-bold">
                  <span className="text-indigo-600 dark:text-indigo-400">Presença Supervisão</span>
                  <span className="text-indigo-600 dark:text-indigo-400 font-black">{kpis.taxaAdesaoSupervisores}%</span>
                </div>
                <div className="w-full bg-light-surface dark:bg-white/10 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-blue-500 to-indigo-500 rounded-full transition-all duration-700"
                    style={{ width: `${Math.min(100, Math.max(0, kpis.taxaAdesaoSupervisores))}%` }}
                  />
                </div>
              </div>
            </BentoCard>

            {/* Card 4: Volume Total de Sessões */}
            <BentoCard className="p-4 border-primary/25 bg-primary/5 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black uppercase tracking-wider text-primary">
                    Total de Logins / Sessões
                  </span>
                  <div className="p-1.5 rounded-xl bg-primary/10 text-primary border border-primary/20">
                    <Activity size={16} />
                  </div>
                </div>
                <div className="flex items-baseline gap-2 mt-1">
                  <span className="text-2xl font-black text-light-text-main dark:text-text-main tracking-tight">
                    {kpis.totalSessoesFiltrados}
                  </span>
                  <span className="text-xs font-extrabold text-light-text-muted dark:text-text-muted">
                    acessos no recorte
                  </span>
                </div>
              </div>

              <p className="text-[10px] text-light-text-muted dark:text-text-muted mt-3 font-semibold">
                Total global no período: {kpis.totalSessoesGeral} sessões
              </p>
            </BentoCard>

          </div>

          {/* TABELA DE COLABORADORES */}
          <BentoCard className="p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-black text-light-text-main dark:text-text-main tracking-tight flex items-center gap-2">
                  <span>Listagem Consolidada de Colaboradores</span>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-light-surface-elevated dark:bg-white/10 text-light-text-muted dark:text-text-muted">
                    {listaFiltrada.length} no recorte
                  </span>
                </h3>
                <p className="text-[11px] text-light-text-muted dark:text-text-muted mt-0.5">
                  Visualização detalhada dos usuários filtrados por perfil, quantidade de acessos e última conexão
                </p>
              </div>

              {/* Campo de Busca Rápida */}
              <div className="relative min-w-[240px] max-w-sm">
                <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-light-text-muted dark:text-text-muted" />
                <input
                  type="text"
                  placeholder="Buscar por nome, matrícula, base..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full bg-light-surface/90 dark:bg-surface-elevated/60 border border-light-border dark:border-white/10 text-light-text-main dark:text-text-main text-xs rounded-xl pl-9 pr-3 py-2 focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/40 shadow-xs"
                />
                {searchTerm && (
                  <button
                    onClick={() => setSearchTerm('')}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-muted hover:text-light-text-main dark:hover:text-text-main"
                  >
                    <X size={13} />
                  </button>
                )}
              </div>
            </div>

            {/* TABELA */}
            <div className="overflow-x-auto rounded-2xl border border-light-border dark:border-white/10">
              <table className="w-full text-left text-xs">
                <thead className="bg-light-surface-elevated dark:bg-white/5 border-b border-light-border dark:border-white/10 text-light-text-muted dark:text-text-muted uppercase text-[10px] font-black tracking-wider">
                  <tr>
                    <th className="py-3 px-3.5 text-center">Matrícula</th>
                    <th className="py-3 px-3.5">Colaborador</th>
                    <th className="py-3 px-3.5 text-center">Perfil</th>
                    <th className="py-3 px-3.5 text-center">Supervisor</th>
                    <th className="py-3 px-3.5 text-center">Base ATP</th>
                    <th className="py-3 px-3.5 text-center">Acesso</th>
                    <th className="py-3 px-3.5 text-center">Logins</th>
                    <th className="py-3 px-3.5 text-center">Último Acesso</th>
                    <th className="py-3 px-3.5 text-center">Permanência</th>
                    <th className="py-3 px-3.5 text-center">Elegibilidade</th>
                    <th className="py-3 px-3.5 text-center">Prêmio</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-light-border/60 dark:divide-white/5">
                  {loading ? (
                    <tr>
                      <td colSpan={11} className="py-12 text-center text-light-text-muted dark:text-text-muted">
                        <Loader2 className="animate-spin inline-block mr-2" size={20} />
                        Carregando dados consolidados de acessos...
                      </td>
                    </tr>
                  ) : paginatedList.length === 0 ? (
                    <tr>
                      <td colSpan={11} className="py-12 text-center text-light-text-muted dark:text-text-muted font-medium">
                        Nenhum usuário encontrado para os filtros selecionados.
                      </td>
                    </tr>
                  ) : (
                    paginatedList.map((c) => {
                      const isComAcesso = c.statusAcesso === 'COM_ACESSO';
                      return (
                        <tr
                          key={`${c.perfil}-${c.idRegistro}`}
                          className="hover:bg-light-surface-elevated/50 dark:hover:bg-white/[0.03] transition-colors"
                        >
                          <td className="py-2.5 px-3.5 text-center font-mono font-bold text-light-text-main dark:text-text-main">
                            {c.matricula}
                          </td>
                          <td className="py-2.5 px-3.5">
                            <div className="font-bold text-light-text-main dark:text-text-main leading-tight">
                              {c.nomeCompleto}
                            </div>
                            <span className="text-[10px] text-light-text-muted dark:text-text-muted">
                              {c.cargo}
                            </span>
                          </td>
                          <td className="py-2.5 px-3.5 text-center">
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                                c.perfil === 'Supervisor'
                                  ? 'bg-indigo-500/15 text-indigo-500 border border-indigo-500/30'
                                  : c.perfil === 'Moderador'
                                    ? 'bg-sky-500/15 text-sky-500 border border-sky-500/30'
                                    : 'bg-teal-500/15 text-teal-500 border border-teal-500/30'
                              }`}
                            >
                              {c.perfil}
                            </span>
                          </td>
                          <td className="py-2.5 px-3.5 text-center text-light-text-muted dark:text-text-muted font-semibold">
                            {c.nomeSupervisor}
                          </td>
                          <td className="py-2.5 px-3.5 text-center text-[11px] font-bold text-light-text-main dark:text-text-main">
                            {c.cidadeColaborador || c.cidadeUf || c.codigoBaseAtp || '-'}
                          </td>
                          <td className="py-2.5 px-3.5 text-center">
                            {isComAcesso ? (
                              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30">
                                <CheckCircle2 size={11} />
                                <span>Acessou</span>
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30">
                                <AlertCircle size={11} />
                                <span>Não acessou</span>
                              </span>
                            )}
                          </td>
                          <td className="py-2.5 px-3.5 text-center font-black text-light-text-main dark:text-text-main">
                            {c.qtdAcessos > 0 ? (
                              <span className="px-2 py-0.5 rounded-md bg-primary/10 text-primary border border-primary/20 font-black">
                                {c.qtdAcessos}
                              </span>
                            ) : (
                              <span className="text-light-text-muted/60 dark:text-text-muted/60">0</span>
                            )}
                          </td>
                          <td className="py-2.5 px-3.5 text-center text-light-text-muted dark:text-text-muted font-medium">
                            {formatDateTimeBR(c.ultimoAcesso)}
                          </td>
                          <td className="py-2.5 px-3.5 text-center font-medium text-light-text-muted dark:text-text-muted">
                            {formatSeconds(c.duracaoSegundos)}
                          </td>
                          <td className="py-2.5 px-3.5 text-center">
                            {c.elegibilidade === 'Elegível' ? (
                              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30">
                                Elegível
                              </span>
                            ) : c.elegibilidade === 'Inelegível' ? (
                              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/15 text-rose-500 border border-rose-500/30">
                                Inelegível
                              </span>
                            ) : (
                              <span className="text-light-text-muted/60 dark:text-text-muted/60">-</span>
                            )}
                          </td>
                          <td className="py-2.5 px-3.5 text-center font-black">
                            {c.elegivel && c.valorPremio && c.valorPremio > 0 ? (
                              <span className="text-emerald-600 dark:text-emerald-400 whitespace-nowrap">
                                {formatBRL(c.valorPremio)}
                              </span>
                            ) : (
                              <span className="text-light-text-muted/60 dark:text-text-muted/60 font-medium">-</span>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* CONTROLE DE PAGINAÇÃO */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between pt-2">
                <span className="text-xs text-light-text-muted dark:text-text-muted font-medium">
                  Página {currentPage} de {totalPages} • Total: {listaFiltrada.length} colaboradores
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                    disabled={currentPage === 1}
                    className="p-1.5 rounded-lg border border-light-border dark:border-white/10 text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                  >
                    <ChevronLeft size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                    disabled={currentPage === totalPages}
                    className="p-1.5 rounded-lg border border-light-border dark:border-white/10 text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>
            )}

          </BentoCard>

        </div>

        {/* 4. FOOTER COM BOTÕES DE EXPORTAÇÃO */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-6 py-4 border-t border-light-border dark:border-white/10 bg-light-surface-elevated/40 dark:bg-white/[0.02]">
          <div className="text-xs text-light-text-muted dark:text-text-muted">
            <span className="font-bold text-light-text-main dark:text-text-main">
              {kpis.totalTecnicosAcessaram} de {kpis.totalTecnicosCadastrados} técnicos
            </span>{' '}
            acessaram a plataforma no período selecionado.
          </div>

          <div className="flex items-center gap-3 w-full sm:w-auto">
            {/* BOTÃO EXCEL (.XLSX) */}
            <button
              type="button"
              onClick={handleDownloadXlsx}
              disabled={loadingExportXlsx || !data || data.colaboradores.length === 0}
              className="flex-1 sm:flex-none flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl font-bold text-xs bg-emerald-600 hover:bg-emerald-500 text-white shadow-lg shadow-emerald-600/20 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loadingExportXlsx ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  <span>Gerando Excel...</span>
                </>
              ) : (
                <>
                  <FileSpreadsheet size={16} />
                  <span>Baixar Excel (.xlsx)</span>
                </>
              )}
            </button>

            {/* BOTÃO PDF */}
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={loadingExportPdf || !data || data.colaboradores.length === 0}
              className="flex-1 sm:flex-none flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl font-bold text-xs bg-light-surface dark:bg-surface border border-light-border dark:border-white/15 text-light-text-main dark:text-text-main hover:border-primary/60 hover:text-primary transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed shadow-xs"
            >
              {loadingExportPdf ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  <span>Gerando PDF...</span>
                </>
              ) : (
                <>
                  <Download size={16} />
                  <span>Gerar Relatório (PDF)</span>
                </>
              )}
            </button>
          </div>
        </div>

      </div>
    </div>,
    document.body
  );
}
