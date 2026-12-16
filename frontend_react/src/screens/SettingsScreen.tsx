import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import axios from 'axios';
import {
  Users,
  DatabaseZap,
  ShieldCheck,
  RefreshCw,
  Server,
  Cpu,
  Table,
  Calendar,
  Filter,
  Clock,
  AlertTriangle,
  ChevronDown,
  Check,
  CheckCircle,
  AlertCircle,
  Loader2,
  FileSpreadsheet,
  UploadCloud,
  FileText,
  HelpCircle,
  CheckCircle2,
  Layers,
  BarChart3,
  Activity,
  RotateCcw
} from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import { useCampanhaStore } from '../store/campanhaStore';
import TecnicosManager from '../components/settings/TecnicosManager';
import CampaignManager from '../components/settings/CampaignManager';
import ControleAcessoManager from '../components/settings/ControleAcessoManager';
import { useAuthStore, isGerenteUser } from '../store/authStore';
import { useSyncStore, getPythonApiUrl, getPythonHeaders } from '../store/syncStore';
import { BentoCard } from '../components/ui/BentoCard';
import { Button } from '../components/ui/Button';
import { cn } from '../utils/cn';

type TabType = 'UPLOADS' | 'TECNICOS' | 'CAMPANHA' | 'ACESSO';
type IngestMode = 'planilhas' | 'databricks';
type SpreadSheetType = 'BaseDL' | 'Parts' | 'Reincidencia' | 'EncerradosRRC';
type PeriodMode = 'BIMESTRE' | 'CUSTOM';

interface UploadCardState {
  status: 'idle' | 'uploading' | 'success' | 'error';
  progress: number;
  message?: string;
  totalRows?: number;
  error?: string;
}

const formatDateBR = (dateStr?: string | null): string => {
  if (!dateStr) return '';
  const parts = dateStr.split('-');
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return dateStr;
};

const formatDuration = (totalSeconds?: number | null): string => {
  if (!totalSeconds || totalSeconds <= 0) return '0s';
  const sec = Math.round(totalSeconds);
  const hours = Math.floor(sec / 3600);
  const minutes = Math.floor((sec % 3600) / 60);
  const seconds = sec % 60;

  if (hours > 0) {
    return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  if (minutes > 0) {
    return seconds > 0 ? `${minutes}m ${seconds}s` : `${minutes}m`;
  }
  return `${seconds}s`;
};

const formatTableName = (tableName?: string | null): string => {
  if (!tableName) return 'Inicializando';
  const map: Record<string, string> = {
    chamados: 'Chamados',
    reincidentes: 'Reincidências',
    pecas: 'Peças'
  };
  return map[tableName.toLowerCase()] || tableName;
};

// =============================================================================
// SUB-COMPONENTE: CARD DE UPLOAD DE PLANILHA INDIVIDUAL
// =============================================================================
// 💡 GUIA DO CARD:
// - Textos, Títulos e Regras de cada planilha: Configurados na lista ~linha 645 deste arquivo
// - Estilos Visuais (Cores, Fundo, Desfoque, Bordas): 100% centralizados no tailwind.config.js e BentoCard.tsx
// =============================================================================
interface UploadCardProps {
  type: SpreadSheetType;
  title: string;
  subtitle: string;
  columnsExpected: string[];
  description: string;
  state: UploadCardState;
  onUpload: (type: SpreadSheetType, file: File) => void;
}

const UploadCard: React.FC<UploadCardProps> = ({
  type,
  title,
  subtitle,
  columnsExpected,
  description,
  state,
  onUpload
}) => {
  const [isDragOver, setIsDragOver] = useState(false);
  const [showColumns, setShowColumns] = useState(false);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      onUpload(type, e.target.files[0]);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      onUpload(type, e.dataTransfer.files[0]);
    }
  };

  const isUploading = state.status === 'uploading';
  const isSuccess = state.status === 'success';
  const isError = state.status === 'error';

  return (
    <BentoCard
      onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
      onDragLeave={() => setIsDragOver(false)}
      onDrop={handleDrop}
      className={cn(
        "flex flex-col justify-between group",
        isDragOver
          ? 'border-accent-teal ring-2 ring-accent-teal/40 bg-accent-teal/5'
          : isSuccess
            ? 'border-emerald-500/40 hover:border-emerald-500/70'
            : isError
              ? 'border-rose-500/40 hover:border-rose-500/70'
              : isUploading
                ? 'border-accent-teal ring-1 ring-accent-teal/30'
                : 'hover:border-accent-teal/40'
      )}
    >
      <div className="space-y-4">
        {/* Header do Card */}
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className={`p-3 rounded-xl shrink-0 ${isSuccess
              ? 'bg-emerald-500/10 text-emerald-400'
              : isUploading
                ? 'bg-primary/10 text-primary'
                : isError
                  ? 'bg-rose-500/10 text-rose-400'
                  : 'bg-light-surface-elevated dark:bg-surface-elevated text-light-text-muted dark:text-text-muted group-hover:text-primary group-hover:bg-primary/10'
              }`}>
              <FileSpreadsheet size={24} />
            </div>
            <div>
              <h3 className="text-base font-bold text-light-text-main dark:text-text-main leading-tight">{title}</h3>
              <p className="text-xs text-primary font-semibold mt-0.5 leading-snug">{subtitle}</p>
            </div>
          </div>

          {isSuccess && <CheckCircle className="text-emerald-400 shrink-0 mt-0.5" size={20} />}
          {isError && <AlertCircle className="text-rose-400 shrink-0 mt-0.5" size={20} />}
          {isUploading && <Loader2 className="text-primary animate-spin shrink-0 mt-0.5" size={20} />}
        </div>

        {/* Descrição Completa e Legível */}
        <p className="text-xs sm:text-sm text-light-text-muted dark:text-text-muted leading-relaxed">
          {description}
        </p>

        {/* Accordion de Colunas Obrigatórias */}
        <div className="pt-1">
          <button
            type="button"
            onClick={() => setShowColumns(!showColumns)}
            className="text-xs text-light-text-muted dark:text-text-muted hover:text-primary flex items-center gap-1.5 font-medium transition-colors cursor-pointer"
          >
            <HelpCircle size={14} />
            {showColumns ? 'Ocultar colunas esperadas' : `Ver ${columnsExpected.length} colunas esperadas`}
          </button>

          {showColumns && (
            <div className="mt-3 p-3.5 bg-light-surface-elevated/40 dark:bg-surface-elevated/40 rounded-xl border border-light-border dark:border-border text-xs space-y-1.5 animate-in fade-in duration-200">
              <span className="font-bold text-primary block text-xs">Colunas esperadas no Excel/CSV:</span>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {columnsExpected.map((col, idx) => (
                  <span key={idx} className="bg-light-surface dark:bg-surface px-2 py-0.5 rounded-md font-mono text-[11px] text-light-text-main dark:text-text-main border border-light-border dark:border-border">
                    {col}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Seção de Ação e Progresso */}
      <div className="pt-5 space-y-3.5">
        {/* Barra de Progresso Durante Upload */}
        {isUploading && (
          <div className="space-y-2 animate-in fade-in duration-200">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span className="text-primary flex items-center gap-1.5 truncate max-w-[240px]" title={state.message}>
                <Loader2 size={13} className="animate-spin shrink-0" />
                {state.message || 'Processando planilha...'}
              </span>
              <span className="text-primary font-mono shrink-0">{state.progress}%</span>
            </div>
            <div className="w-full bg-light-surface dark:bg-surface rounded-full h-2 overflow-hidden border border-primary/20">
              <div
                className="h-full bg-gradient-to-r from-primary to-emerald-400 rounded-full transition-all duration-300"
                style={{ width: `${state.progress}%` }}
              />
            </div>
          </div>
        )}

        {/* Feedback de Sucesso */}
        {isSuccess && state.message && (
          <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 rounded-xl text-xs text-emerald-400 font-medium flex items-start gap-2.5">
            <CheckCircle2 size={16} className="shrink-0 mt-0.5" />
            <span className="text-xs leading-relaxed">{state.message}</span>
          </div>
        )}

        {/* Feedback de Erro */}
        {isError && (state.error || state.message) && (
          <div className="p-3 bg-rose-500/10 border border-rose-500/30 rounded-xl text-xs text-rose-400 font-medium flex items-start gap-2.5">
            <AlertCircle size={16} className="shrink-0 mt-0.5" />
            <span className="text-xs leading-relaxed break-words">{state.error || state.message}</span>
          </div>
        )}

        {/* Botão de Seleção */}
        <div className="relative">
          <input
            type="file"
            accept=".xlsx, .xls, .csv"
            onChange={handleFileChange}
            disabled={isUploading}
            className="absolute inset-0 w-full h-full opacity-0 cursor-pointer disabled:cursor-not-allowed"
            id={`upload-${type}`}
          />
          <label
            htmlFor={`upload-${type}`}
            className={cn(
              "flex items-center justify-center gap-2.5 w-full py-3 px-5 rounded-xl text-xs sm:text-sm font-bold transition-all border cursor-pointer select-none",
              isUploading
                ? 'bg-light-surface-elevated/40 dark:bg-surface-elevated/40 text-light-text-muted dark:text-text-muted border-light-border dark:border-border cursor-not-allowed'
                : isSuccess
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30 hover:bg-emerald-500/20'
                  : 'bg-primary/20 text-primary-light border-2 border-primary/80 font-bold shadow-md shadow-primary/25 hover:bg-primary/30 hover:border-primary hover:shadow-lg hover:shadow-primary/30'
            )}
          >
            <UploadCloud size={18} />
            {isUploading ? 'Processando Lote...' : isSuccess ? 'Substituir Planilha' : 'Selecionar Arquivo'}
          </label>
        </div>
      </div>
    </BentoCard>
  );
};

// =============================================================================
// COMPONENTE PRINCIPAL SETTINGSSCREEN
// =============================================================================
export default function SettingsScreen() {
  const { token, user } = useAuthStore();
  const { 
    tracker, 
    triggerSync, 
    triggerIncrementalCampaignSync, 
    triggerFullCampaignSync 
  } = useSyncStore();
  const [searchParams, setSearchParams] = useSearchParams();

  const isModerador = ['MODERADOR', 'ROLE_MODERADOR'].includes((user?.role || '').toUpperCase()) || user?.cargo === 'Moderador';
  const isGerente = isGerenteUser(user);

  // Estados de Navegação (Databricks é sempre o canal principal de ingestão)
  const defaultTab: TabType = isModerador ? 'UPLOADS' : 'TECNICOS';
  const tabParam = (searchParams.get('tab') as TabType) || defaultTab;
  const modeParam: IngestMode = searchParams.get('mode') === 'planilhas' ? 'planilhas' : 'databricks';

  const [activeTab, setActiveTab] = useState<TabType>(tabParam);
  const [ingestMode, setIngestMode] = useState<IngestMode>(modeParam);
  const [isIngestSelectorOpen, setIsIngestSelectorOpen] = useState(false);
  const [recalculating, setRecalculating] = useState(false);

  // Sincronizar parâmetros de URL com o estado (mantendo Databricks como padrão)
  useEffect(() => {
    const tab = searchParams.get('tab') as TabType;
    const mode = searchParams.get('mode') as IngestMode;
    if (tab && ['UPLOADS', 'TECNICOS', 'CAMPANHA', 'ACESSO'].includes(tab)) {
      if (!isModerador && (tab === 'UPLOADS' || tab === 'CAMPANHA' || tab === 'ACESSO')) {
        setActiveTab('TECNICOS');
      } else {
        setActiveTab(tab);
      }
    } else if (!isModerador) {
      setActiveTab('TECNICOS');
    }
    if (mode === 'planilhas') {
      setIngestMode('planilhas');
    } else {
      setIngestMode('databricks');
    }
  }, [searchParams, isModerador]);

  const handleTabChange = (newTab: TabType) => {
    setActiveTab(newTab);
    setIsIngestSelectorOpen(false);
    setSearchParams(prev => {
      prev.set('tab', newTab);
      // Sempre retorna ao canal principal (Databricks) ao trocar de aba
      prev.delete('mode');
      return prev;
    });
    if (newTab === 'UPLOADS') {
      setIngestMode('databricks');
    }
  };

  const handleModeChange = (newMode: IngestMode) => {
    setIngestMode(newMode);
    setIsIngestSelectorOpen(false);
    setSearchParams(prev => {
      prev.set('tab', 'UPLOADS');
      if (newMode === 'planilhas') {
        prev.set('mode', 'planilhas');
      } else {
        prev.delete('mode');
      }
      return prev;
    });
  };

  // Estados de Upload das 4 Planilhas
  const [uploadStates, setUploadStates] = useState<Record<SpreadSheetType, UploadCardState>>({
    BaseDL: { status: 'idle', progress: 0 },
    Parts: { status: 'idle', progress: 0 },
    Reincidencia: { status: 'idle', progress: 0 },
    EncerradosRRC: { status: 'idle', progress: 0 }
  });

  // Controle Dinâmico do Período Databricks a partir da Campanha Ativa
  const selectedCampanha = useCampanhaStore((state) => state.selectedCampanha);
  const [campanhaAtivaInfo, setCampanhaAtivaInfo] = useState<{
    idCampanha?: number;
    dataInicio?: string;
    dataFim?: string;
    nomeCampanha?: string;
  } | null>(null);

  const [customDataInicio, setCustomDataInicio] = useState(
    selectedCampanha?.dataInicio || '2026-11-01'
  );
  const [customDataFim, setCustomDataFim] = useState(
    selectedCampanha?.dataFim || '2026-11-30'
  );

  // Sincroniza dinamicamente com a campanha ativa oficial ao montar a tela
  useEffect(() => {
    let isMounted = true;
    api.get('/campanha/ativa')
      .then((res) => {
        if (isMounted && res.data) {
          setCampanhaAtivaInfo(res.data);
          if (res.data.dataInicio && res.data.dataFim) {
            setCustomDataInicio(res.data.dataInicio);
            setCustomDataFim(res.data.dataFim);
          }
        }
      })
      .catch((err) => {
        console.warn('Erro ao carregar campanha ativa em SettingsScreen:', err);
      });
    return () => {
      isMounted = false;
    };
  }, []);

  // Sincroniza quando a campanha selecionada for alterada
  useEffect(() => {
    if (selectedCampanha?.dataInicio && selectedCampanha?.dataFim) {
      setCustomDataInicio(selectedCampanha.dataInicio);
      setCustomDataFim(selectedCampanha.dataFim);
    }
  }, [selectedCampanha?.idCampanha, selectedCampanha?.dataInicio, selectedCampanha?.dataFim]);

  const handleRestaurarCampanhaAtiva = () => {
    const ini = campanhaAtivaInfo?.dataInicio || selectedCampanha?.dataInicio;
    const fim = campanhaAtivaInfo?.dataFim || selectedCampanha?.dataFim;
    if (ini && fim) {
      setCustomDataInicio(ini);
      setCustomDataFim(fim);
      toast.success('Datas restauradas para o período da campanha ativa!');
    }
  };

  const activeDates = {
    data_inicio: customDataInicio,
    data_fim: customDataFim,
    label: campanhaAtivaInfo?.nomeCampanha || 'Campanha Ativa',
    period: 'Campaign'
  };

  // Handler de Upload de Planilha Individual
  const handleSpreadsheetUpload = async (type: SpreadSheetType, file: File) => {
    setUploadStates(prev => ({
      ...prev,
      [type]: {
        status: 'uploading',
        progress: 10,
        message: `Enviando ${file.name} para o servidor...`
      }
    }));

    const formData = new FormData();
    formData.append('file', file);

    try {
      const pythonUrl = getPythonApiUrl();
      const headers = getPythonHeaders();

      const response = await axios.post(
        `${pythonUrl}/api/v1/ingestion/upload?type=${type}`,
        formData,
        {
          headers: {
            ...headers,
            'Content-Type': 'multipart/form-data'
          },
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
              const pct = Math.round((progressEvent.loaded * 25) / progressEvent.total);
              setUploadStates(prev => ({
                ...prev,
                [type]: {
                  ...prev[type],
                  progress: Math.max(10, pct),
                  message: `Enviando arquivo (${Math.round((progressEvent.loaded / 1024 / 1024) * 10) / 10} MB)...`
                }
              }));
            }
          }
        }
      );

      const taskId = response.data.task_id;

      // Polling de Progresso
      const intervalId = setInterval(async () => {
        try {
          const pollRes = await axios.get(`${pythonUrl}/api/v1/ingestion/progress/${taskId}`, {
            headers: getPythonHeaders()
          });

          const { status, progress, message, total_rows } = pollRes.data;

          if (status === 'completed') {
            clearInterval(intervalId);
            setUploadStates(prev => ({
              ...prev,
              [type]: {
                status: 'success',
                progress: 100,
                message: message || 'Planilha importada com sucesso!',
                totalRows: total_rows
              }
            }));
            toast.success(`Planilha ${type} importada com sucesso!`);
          } else if (status === 'error') {
            clearInterval(intervalId);
            setUploadStates(prev => ({
              ...prev,
              [type]: {
                status: 'error',
                progress: 0,
                message: message || 'Falha ao processar planilha.',
                error: message
              }
            }));
            toast.error(`Erro ao processar planilha ${type}`);
          } else {
            setUploadStates(prev => ({
              ...prev,
              [type]: {
                status: 'uploading',
                progress: Math.min(98, Math.max(25, progress || 25)),
                message: message || 'Processando linhas...'
              }
            }));
          }
        } catch (pollErr) {
          console.error('Erro no polling da planilha:', pollErr);
          clearInterval(intervalId);
          setUploadStates(prev => ({
            ...prev,
            [type]: {
              status: 'error',
              progress: 0,
              message: 'Erro de comunicação ao checar progresso.'
            }
          }));
        }
      }, 1000);

    } catch (err: any) {
      console.error('Erro no upload da planilha:', err);
      const errDetail = err.response?.data?.detail || err.message || 'Erro de conexão com o servidor de ingestão.';
      setUploadStates(prev => ({
        ...prev,
        [type]: {
          status: 'error',
          progress: 0,
          error: errDetail,
          message: errDetail
        }
      }));
      toast.error(`Falha no upload: ${errDetail}`);
    }
  };

  // Recalcular Campanha Oficial
  const handleRecalcularCampanha = async () => {
    setRecalculating(true);
    try {
      const pythonUrl = getPythonApiUrl();
      const res = await axios.post(
        `${pythonUrl}/api/v1/calculo/campanha`,
        {},
        { headers: getPythonHeaders() }
      );
      if (res.data?.status === 'success') {
        toast.success('Apuração oficial da campanha recalculada com sucesso!');
      }
    } catch (e: any) {
      console.error('Erro ao recalcular campanha:', e);
      toast.error('Erro ao acionar recálculo da campanha.');
    } finally {
      setRecalculating(false);
    }
  };

  // Disparar Sincronização Databricks (Semanal / Completa)
  const handleSincronizarSemanal = async () => {
    try {
      if (customDataInicio && customDataFim) {
        await triggerSync(customDataInicio, customDataFim);
      } else {
        await triggerFullCampaignSync(customDataInicio, customDataFim);
      }
    } catch (e) {
      console.error('Erro ao acionar sincronização semanal:', e);
    }
  };

  // Disparar Atualização Incremental (Diária)
  const handleAtualizarCampanhaDiaria = async () => {
    try {
      await triggerIncrementalCampaignSync(customDataInicio, customDataFim);
    } catch (e) {
      console.error('Erro ao acionar atualização diária:', e);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-16 animate-in fade-in duration-300">

      {/* Header Contextual do Painel */}
      <BentoCard className="p-6 sm:p-8 shadow-xl space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 relative z-10">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-accent-teal/10 border border-accent-teal/30 text-accent-teal text-xs font-semibold">
              {activeTab === 'TECNICOS' ? <Users size={14} /> : <ShieldCheck size={14} />}
              {activeTab === 'TECNICOS'
                ? (isGerente ? 'Visão Global' : 'Gestão de Equipe')
                : isModerador
                  ? 'Painel do Moderador'
                  : 'Painel de Gestão'}
            </div>
            <h1 className="text-2xl sm:text-3xl font-black text-light-text-main dark:text-text-main tracking-tight">
              {activeTab === 'TECNICOS'
                ? 'Gestão de Usuários'
                : activeTab === 'CAMPANHA'
                  ? 'Gestão de Campanha'
                  : activeTab === 'ACESSO'
                    ? 'Controle de Acessos'
                    : 'Gestão Operacional & Ingestão'}
            </h1>
            {activeTab !== 'TECNICOS' && activeTab !== 'ACESSO' && (
              <p className="text-light-text-muted dark:text-text-muted text-xs sm:text-sm max-w-2xl">
                {activeTab === 'CAMPANHA'
                  ? 'Configure ciclos vigentes, metas e regras de elegibilidade da campanha Brilha+.'
                  : 'Sincronize os dados da campanha Brilha+ diretamente pelo Databricks (canal principal) e gerencie atualizações do painel.'}
              </p>
            )}
          </div>
        </div>

        {/* Abas Principais (exibidas apenas quando há múltiplas abas para o perfil) */}
        {isModerador && (
          <div
            role="tablist"
            aria-label="Seções de configuração"
            className="flex items-center gap-2 p-1.5 glass-bento border rounded-2xl w-full sm:w-fit overflow-x-auto scrollbar-subtle flex-nowrap max-w-full"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'UPLOADS'}
              onClick={() => handleTabChange('UPLOADS')}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-xs sm:text-sm border transition-all cursor-pointer shrink-0 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${activeTab === 'UPLOADS'
                ? 'bg-primary text-slate-950 border-primary shadow-md shadow-primary/20'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
                }`}
            >
              <DatabaseZap size={16} />
              Ingestão de Dados
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'TECNICOS'}
              onClick={() => handleTabChange('TECNICOS')}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-xs sm:text-sm border transition-all cursor-pointer shrink-0 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${activeTab === 'TECNICOS'
                ? 'bg-primary text-slate-950 border-primary shadow-md shadow-primary/20'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
                }`}
            >
              <Users size={16} />
              Gestão de Usuários
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'CAMPANHA'}
              onClick={() => handleTabChange('CAMPANHA')}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-xs sm:text-sm border transition-all cursor-pointer shrink-0 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${activeTab === 'CAMPANHA'
                ? 'bg-primary text-slate-950 border-primary shadow-md shadow-primary/20'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
                }`}
            >
              <ShieldCheck size={16} />
              Gestão de Campanha
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'ACESSO'}
              onClick={() => handleTabChange('ACESSO')}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-xs sm:text-sm border transition-all cursor-pointer shrink-0 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${activeTab === 'ACESSO'
                ? 'bg-primary text-slate-950 border-primary shadow-md shadow-primary/20'
                : 'border-transparent text-light-text-muted dark:text-text-muted hover:border-light-borderHover dark:hover:border-borderHover hover:bg-light-buttonBgHover dark:hover:bg-buttonBgHover hover:text-light-textHover dark:hover:text-textHover'
                }`}
            >
              <Activity size={16} />
              Controle de Acessos
            </button>
          </div>
        )}
      </BentoCard>

      {/* Conteúdo das Abas */}
      <div>
        {activeTab === 'UPLOADS' && isModerador && (
          <div className="space-y-5 animate-in fade-in slide-in-from-bottom-3 duration-300">

            {/* Barra Discreta com Seletor de Canal (Databricks Principal vs. Planilhas Contingência) */}
            <div className="flex flex-wrap items-center justify-between gap-3 px-1">
              <div className="flex items-center gap-2 text-xs">
                {ingestMode === 'databricks' ? (
                  <span className="inline-flex items-center gap-2 text-light-text-muted dark:text-text-muted">
                    <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse shrink-0" />
                    <span>
                      Canal Principal ativo: <strong className="text-light-text-main dark:text-text-main">Databricks DataLake</strong>
                    </span>
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-2 text-amber-500 font-semibold">
                    <AlertTriangle size={14} className="shrink-0" />
                    <span>Modo de Contingência ativo: Upload Manual de Planilhas</span>
                  </span>
                )}
              </div>

              {/* Seletor Bento Customizado de Canal de Ingestão */}
              <div className="relative w-full sm:w-auto min-w-[260px]">
                {isIngestSelectorOpen && (
                  <div
                    className="fixed inset-0 z-40"
                    onClick={() => setIsIngestSelectorOpen(false)}
                  />
                )}
                <button
                  type="button"
                  onClick={() => setIsIngestSelectorOpen(!isIngestSelectorOpen)}
                  className="w-full flex items-center justify-between gap-3 glass-bento border border-light-border/60 dark:border-white/10 rounded-full pl-3.5 pr-4 py-2 text-xs text-light-text-main dark:text-text-main focus:outline-none focus:border-primary/60 focus:ring-1 focus:ring-primary/30 transition-all cursor-pointer shadow-sm select-none"
                  title="Alterar canal de ingestão (Contingência)"
                >
                  <div className="flex items-center gap-2 truncate">
                    <Layers size={14} className="text-primary shrink-0" />
                    <span className="text-light-text-muted dark:text-text-muted font-medium">Canal:</span>
                    <span className="font-bold truncate">
                      {ingestMode === 'databricks' ? 'Databricks (Principal)' : 'Planilhas (Contingência)'}
                    </span>
                  </div>
                  <ChevronDown
                    size={14}
                    className={`text-light-text-muted dark:text-text-muted transition-transform duration-200 shrink-0 ${
                      isIngestSelectorOpen ? 'rotate-180 text-primary' : ''
                    }`}
                  />
                </button>

                {isIngestSelectorOpen && (
                  <div className="absolute right-0 mt-2 z-50 w-full min-w-[295px] bg-light-surface/95 dark:bg-surface/95 border border-light-borderStrong dark:border-white/15 rounded-2xl p-1.5 shadow-2xl backdrop-blur-2xl ring-1 ring-black/5 dark:ring-white/10 animate-in zoom-in-95 slide-in-from-top-2 duration-150 space-y-1">
                    <button
                      type="button"
                      onClick={() => handleModeChange('databricks')}
                      className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-left text-xs transition-all cursor-pointer ${
                        ingestMode === 'databricks'
                          ? 'bg-primary/20 text-primary font-bold shadow-xs'
                          : 'text-light-text-main dark:text-text-main hover:bg-light-surface-elevated dark:hover:bg-white/10 hover:text-primary'
                      }`}
                    >
                      <div className="flex items-start gap-2.5 pr-2">
                        <Server size={15} className="text-primary shrink-0 mt-0.5" />
                        <div>
                          <div className="flex items-center gap-1.5">
                            <span>Databricks DataLake</span>
                            <span className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                              Principal
                            </span>
                          </div>
                          <p className="text-[11px] font-normal text-light-text-muted dark:text-text-muted mt-0.5">
                            Sincronização oficial padrão da campanha
                          </p>
                        </div>
                      </div>
                      {ingestMode === 'databricks' && <Check size={14} className="text-primary shrink-0" />}
                    </button>

                    <div className="my-1 border-t border-light-border/50 dark:border-white/10" />

                    <button
                      type="button"
                      onClick={() => handleModeChange('planilhas')}
                      className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-left text-xs transition-all cursor-pointer ${
                        ingestMode === 'planilhas'
                          ? 'bg-amber-500/15 text-amber-400 font-bold shadow-xs'
                          : 'text-light-text-main dark:text-text-main hover:bg-light-surface-elevated dark:hover:bg-white/10 hover:text-amber-400'
                      }`}
                    >
                      <div className="flex items-start gap-2.5 pr-2">
                        <FileSpreadsheet size={15} className="text-amber-400 shrink-0 mt-0.5" />
                        <div>
                          <div className="flex items-center gap-1.5">
                            <span>Planilhas Excel / CSV</span>
                            <span className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400 border border-amber-500/30">
                              Contingência
                            </span>
                          </div>
                          <p className="text-[11px] font-normal text-light-text-muted dark:text-text-muted mt-0.5">
                            Usar apenas se a sincronia Databricks falhar
                          </p>
                        </div>
                      </div>
                      {ingestMode === 'planilhas' && <Check size={14} className="text-amber-400 shrink-0" />}
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* MODO CONTINGÊNCIA (OCULTO POR PADRÃO): INGESTÃO POR PLANILHAS EXCEL / CSV */}
            {ingestMode === 'planilhas' && (
              <div className="space-y-6 animate-in fade-in duration-200">

                {/* Banner de Contingência com Retorno Direto ao Canal Principal */}
                <div className="p-4 bg-amber-500/10 border border-amber-500/30 rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-xs">
                  <div className="flex items-start gap-3 text-light-text-muted dark:text-text-muted">
                    <AlertTriangle size={18} className="text-amber-400 shrink-0 mt-0.5" />
                    <div className="space-y-0.5">
                      <strong className="text-amber-400 font-bold">Modo de Contingência Ativo (Upload Manual):</strong>
                      <p className="opacity-90">
                        Utilize este canal apenas caso a sincronização automática pelo Databricks apresente falha. As planilhas enviadas alimentam os mesmos cálculos oficiais da campanha.
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleModeChange('databricks')}
                    className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold bg-primary text-slate-950 hover:opacity-90 transition-all cursor-pointer shadow-sm shrink-0 self-start sm:self-center"
                  >
                    <Server size={14} />
                    <span>Voltar para Databricks (Principal)</span>
                  </button>
                </div>

                {/* ================================================================= */}
                {/* 📋 [ONDE MEXER NOS 4 CARDS DE PLANILHAS (TÍTULOS, DESCRIÇÕES E COLUNAS)]: */}
                {/* Altere aqui o title, subtitle, description e columnsExpected       */}
                {/* ================================================================= */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
                  {/* 1. SLA */}
                  <UploadCard
                    type="BaseDL"
                    title="SLA"
                    subtitle="Base de chamados atendidos que compõe o SLA"
                    description="Planilha principal para apuração de SLA e atendimentos fechados no período, vinculando técnicos e bases de atendimento."
                    columnsExpected={[
                      'Chamado', 'Projeto', 'FT', 'SLA_status', 'Equipamento',
                      'Material_descricao', 'Comercial', 'Assistencia_centro_trabalho',
                      'Assistencia_nome', 'Tecnico_nome', 'Texto_encerrado', 'Reincidente', 'Classifica_chamado'
                    ]}
                    state={uploadStates.BaseDL}
                    onUpload={handleSpreadsheetUpload}
                  />

                  {/* 2. Consumo de Peças */}
                  <UploadCard
                    type="Parts"
                    title="Consumo de Peças"
                    subtitle="Peças Elegíveis da Campanha"
                    description="Planilha para cálculo de peças utilizadas de acordo com o grupo específico e válido (SSD, HD, HDD, LCD, Placa mãe)."
                    columnsExpected={[
                      'chamado', 'ct', 'atp', 'ft', 'segmento',
                      'projeto', 'equipamento', 'sintoma', 'tecnico_nome', 'subgrupo', 'acao'
                    ]}
                    state={uploadStates.Parts}
                    onUpload={handleSpreadsheetUpload}
                  />

                  {/* 3. Reincidências */}
                  <UploadCard
                    type="Reincidencia"
                    title="Reincidências"
                    subtitle="Chamados com Reincidência Gerada"
                    description="Chamados encerrados e que geraram reincidência (RRC vs. Anterior), relacionando defeitos, laudos e peças aplicadas."
                    columnsExpected={[
                      'chamado_anterior', 'chamado_rrc', 'ft_anterior', 'ft_rrc', 'encerramento_rrc',
                      'classificacao', 'defeito_anterior', 'aplicado_peca_anterior', 'segmento_rrc',
                      'ct_rrc', 'ct_anterior', 'tecnico_nome_anterior', 'tecnico_nome_rrc', 'motivo_class'
                    ]}
                    state={uploadStates.Reincidencia}
                    onUpload={handleSpreadsheetUpload}
                  />

                  {/* 4. Encerrados RRC */}
                  <UploadCard
                    type="EncerradosRRC"
                    title="Encerrados RRC"
                    subtitle="Reincidências encerradas"
                    description="Aqui estão os chamados abertos, atendidos e encerrados por causa da reincidência."
                    columnsExpected={[
                      'chamado', 'segmento', 'projeto', 'assistencia_codigo',
                      'assistencia_nome', 'ft', 'tecnico_nome', 'texto_encerrado'
                    ]}
                    state={uploadStates.EncerradosRRC}
                    onUpload={handleSpreadsheetUpload}
                  />
                </div>
              </div>
            )}

            {/* MODO 2: SINCRONIA DATABRICKS (DATALAKE) */}
            {ingestMode === 'databricks' && (
              <BentoCard className="p-6 sm:p-8 space-y-6 animate-in fade-in duration-200">

                {/* Header Databricks */}
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
                  <div className="space-y-1.5 max-w-2xl">
                    <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary/10 border border-primary/20 text-primary text-xs font-semibold">
                      <Server size={14} />
                      Databricks SQL Warehouse
                    </div>
                    <h2 className="text-xl sm:text-2xl font-black text-light-text-main dark:text-text-main tracking-tight flex items-center gap-2.5">
                      <Cpu className="text-primary shrink-0" size={26} />
                      Sincronização de dados
                    </h2>
                    <p className="text-light-text-muted dark:text-text-muted text-xs sm:text-sm">
                      Extrai dados de chamados, reincidências e peças diretamente do Datalake corporativo e recalcula indicadores.
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 shrink-0">
                    {/* Botão 1: Atualizar Campanha (Diária) */}
                    <Button
                      variant="neon"
                      size="md"
                      onClick={handleAtualizarCampanhaDiaria}
                      disabled={tracker.status === 'processing'}
                      icon={<BarChart3 size={16} className={tracker.status === 'processing' ? 'animate-pulse' : ''} />}
                      className="text-xs sm:text-sm px-5 py-2.5 shadow-lg shadow-primary/20"
                      title="Rotina Diária: Carga incremental rápida dos dados recentes + recálculo de KPIs"
                    >
                      {tracker.status === 'processing' ? 'Processando...' : 'Atualizar Campanha'}
                    </Button>

                    {/* Botão 2: Sincronizar (Semanal / Completa) */}
                    <Button
                      variant="secondary"
                      size="md"
                      onClick={handleSincronizarSemanal}
                      disabled={tracker.status === 'processing'}
                      icon={<RefreshCw size={16} className={tracker.status === 'processing' ? 'animate-spin' : ''} />}
                      className="text-xs sm:text-sm px-5 py-2.5 border border-light-border dark:border-white/10"
                      title="Rotina Semanal: Reingesta a campanha inteira no Postgres e recalcula todas as pontuações"
                    >
                      {tracker.status === 'processing' ? 'Sincronizando...' : 'Sincronizar'}
                    </Button>

                    {/* Botão 3: Recálculo rápido de KPIs (exclusivo da área de ingestão/cálculo) */}
                    <Button
                      variant="secondary"
                      size="md"
                      onClick={handleRecalcularCampanha}
                      disabled={recalculating || tracker.status === 'processing'}
                      icon={<BarChart3 size={16} className={`text-accent-teal ${recalculating ? 'animate-pulse' : ''}`} />}
                      className="text-xs sm:text-sm px-4 py-2.5 border border-light-border dark:border-white/10"
                      title="Executa apenas o recálculo analítico de KPIs da campanha ativa"
                    >
                      {recalculating ? 'Recalculando...' : 'Recalcular KPIs'}
                    </Button>
                  </div>
                </div>

                {/* Filtro de Período por Data */}
                <div className="p-5 bg-light-surface-elevated/40 dark:bg-surface-elevated/40 rounded-2xl border border-light-border dark:border-border space-y-4">
                  <div className="flex items-center justify-between flex-wrap gap-4">
                    <div className="flex items-center gap-2 font-bold text-light-text-main dark:text-text-main text-xs">
                      <Filter className="text-primary" size={16} />
                      Intervalo de Ingestão por Data
                    </div>
                    <div className="text-xs text-primary font-medium flex items-center gap-2 flex-wrap">
                      <span className="text-light-text-muted dark:text-text-muted">Período ativo:</span>
                      <span className="bg-primary/10 border border-primary/30 text-primary px-2.5 py-0.5 rounded-md font-mono font-bold text-xs">
                        {campanhaAtivaInfo?.nomeCampanha ? `${campanhaAtivaInfo.nomeCampanha}: ` : ''}
                        {formatDateBR(customDataInicio)} até {formatDateBR(customDataFim)}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-4 pt-1">
                    <div className="flex items-center gap-2">
                      <label className="text-xs font-semibold text-light-text-muted dark:text-text-muted flex items-center gap-1">
                        <Calendar size={14} className="text-primary" /> Início:
                      </label>
                      <input
                        type="date"
                        value={customDataInicio}
                        onChange={(e) => setCustomDataInicio(e.target.value)}
                        className="px-3 py-1.5 bg-light-surface dark:bg-input-bg border border-light-border dark:border-border rounded-xl text-xs font-semibold text-light-text-main dark:text-text-main outline-none focus:border-primary focus:ring-1 focus:ring-primary/30"
                      />
                    </div>
                    <div className="flex items-center gap-2">
                      <label className="text-xs font-semibold text-light-text-muted dark:text-text-muted flex items-center gap-1">
                        <Calendar size={14} className="text-primary" /> Fim:
                      </label>
                      <input
                        type="date"
                        value={customDataFim}
                        onChange={(e) => setCustomDataFim(e.target.value)}
                        className="px-3 py-1.5 bg-light-surface dark:bg-input-bg border border-light-border dark:border-border rounded-xl text-xs font-semibold text-light-text-main dark:text-text-main outline-none focus:border-primary focus:ring-1 focus:ring-primary/30"
                      />
                    </div>
                    {(campanhaAtivaInfo?.dataInicio || selectedCampanha?.dataInicio) && (
                      <button
                        type="button"
                        onClick={handleRestaurarCampanhaAtiva}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-light-surface dark:bg-surface border border-light-border dark:border-border text-light-text-muted dark:text-text-muted hover:text-primary hover:border-primary/40 transition-colors cursor-pointer"
                        title="Restaurar datas oficiais da campanha ativa"
                      >
                        <RotateCcw size={13} />
                        <span>Restaurar Campanha Ativa</span>
                      </button>
                    )}
                  </div>
                </div>

                {/* Status Global em Processamento */}
                {tracker.status === 'processing' && (
                  <div className="p-4 bg-primary/10 border border-primary/30 rounded-2xl space-y-2.5 animate-in fade-in duration-200">
                    <div className="flex items-center justify-between text-xs sm:text-sm font-bold">
                      <span className="text-primary flex items-center gap-2">
                        <Loader2 className="animate-spin text-primary shrink-0" size={16} />
                        {tracker.step}
                      </span>
                      <span className="text-primary font-mono">{tracker.progress}%</span>
                    </div>
                    <div className="w-full bg-light-surface dark:bg-surface rounded-full h-2 overflow-hidden border border-primary/20">
                      <div
                        className="h-full bg-gradient-to-r from-primary to-emerald-400 rounded-full transition-all duration-300"
                        style={{ width: `${tracker.progress}%` }}
                      />
                    </div>
                    <div className="flex items-center justify-between text-xs text-light-text-muted dark:text-text-muted">
                      <span className="flex items-center gap-1 text-primary">
                        <Clock size={12} />
                        Restante: <strong className="font-mono text-light-text-main dark:text-text-main">{formatDuration(tracker.estimated_seconds_remaining)}</strong>
                      </span>
                      <span>Tabela atual: <strong className="text-light-text-main dark:text-text-main font-mono">{formatTableName(tracker.current_table)}</strong></span>
                    </div>
                  </div>
                )}

                {/* Grid dos 3 Cards de Status das Tabelas */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
                  {/* 1. Chamados */}
                  {(() => {
                    const isDone = tracker.tables?.chamados?.status === 'success';
                    const isProc = tracker.tables?.chamados?.status === 'processing';
                    const rowCount = tracker.tables?.chamados?.rows || 0;
                    return (
                      <div className="p-4 bg-light-surface-elevated/40 dark:bg-surface-elevated/40 rounded-2xl border border-light-border dark:border-border flex items-center justify-between transition-colors">
                        <div className="flex items-center gap-3">
                          <div className={`p-2 rounded-xl ${isDone ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : isProc ? 'bg-primary/10 text-primary border border-primary/20' : 'bg-light-surface dark:bg-surface text-light-text-muted dark:text-text-muted border border-light-border dark:border-border'}`}>
                            <Table size={18} />
                          </div>
                          <div>
                            <h4 className="text-xs font-bold text-light-text-main dark:text-text-main">Chamados</h4>
                            <p className="text-[11px] text-light-text-muted dark:text-text-muted">{isDone ? `${rowCount.toLocaleString('pt-BR')} registros` : 'SLA & Atendimentos'}</p>
                          </div>
                        </div>
                        {isDone && <CheckCircle className="text-emerald-400 shrink-0" size={16} />}
                        {isProc && <Loader2 className="text-primary animate-spin shrink-0" size={16} />}
                      </div>
                    );
                  })()}

                  {/* 2. Reincidências */}
                  {(() => {
                    const isDone = tracker.tables?.reincidentes?.status === 'success';
                    const isProc = tracker.tables?.reincidentes?.status === 'processing';
                    const rowCount = tracker.tables?.reincidentes?.rows || 0;
                    return (
                      <div className="p-4 bg-light-surface-elevated/40 dark:bg-surface-elevated/40 rounded-2xl border border-light-border dark:border-border flex items-center justify-between transition-colors">
                        <div className="flex items-center gap-3">
                          <div className={`p-2 rounded-xl ${isDone ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : isProc ? 'bg-primary/10 text-primary border border-primary/20' : 'bg-light-surface dark:bg-surface text-light-text-muted dark:text-text-muted border border-light-border dark:border-border'}`}>
                            <RefreshCw size={18} />
                          </div>
                          <div>
                            <h4 className="text-xs font-bold text-light-text-main dark:text-text-main">Reincidências</h4>
                            <p className="text-[11px] text-light-text-muted dark:text-text-muted">{isDone ? `${rowCount.toLocaleString('pt-BR')} registros` : 'Voltas RRC'}</p>
                          </div>
                        </div>
                        {isDone && <CheckCircle className="text-emerald-400 shrink-0" size={16} />}
                        {isProc && <Loader2 className="text-primary animate-spin shrink-0" size={16} />}
                      </div>
                    );
                  })()}

                  {/* 3. Peças */}
                  {(() => {
                    const isDone = tracker.tables?.pecas?.status === 'success';
                    const isProc = tracker.tables?.pecas?.status === 'processing';
                    const rowCount = tracker.tables?.pecas?.rows || 0;
                    return (
                      <div className="p-4 bg-light-surface-elevated/40 dark:bg-surface-elevated/40 rounded-2xl border border-light-border dark:border-border flex items-center justify-between transition-colors">
                        <div className="flex items-center gap-3">
                          <div className={`p-2 rounded-xl ${isDone ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : isProc ? 'bg-primary/10 text-primary border border-primary/20' : 'bg-light-surface dark:bg-surface text-light-text-muted dark:text-text-muted border border-light-border dark:border-border'}`}>
                            <DatabaseZap size={18} />
                          </div>
                          <div>
                            <h4 className="text-xs font-bold text-light-text-main dark:text-text-main">Consumo de Peças</h4>
                            <p className="text-[11px] text-light-text-muted dark:text-text-muted">{isDone ? `${rowCount.toLocaleString('pt-BR')} registros` : 'Peças Aplicadas'}</p>
                          </div>
                        </div>
                        {isDone && <CheckCircle className="text-emerald-400 shrink-0" size={16} />}
                        {isProc && <Loader2 className="text-primary animate-spin shrink-0" size={16} />}
                      </div>
                    );
                  })()}
                </div>
              </BentoCard>
            )}
          </div>
        )}

        {activeTab === 'TECNICOS' && (
          <div className="animate-in fade-in slide-in-from-bottom-3 duration-300">
            <TecnicosManager />
          </div>
        )}

        {activeTab === 'CAMPANHA' && isModerador && (
          <div className="animate-in fade-in slide-in-from-bottom-3 duration-300">
            <CampaignManager />
          </div>
        )}

        {activeTab === 'ACESSO' && isModerador && (
          <div className="animate-in fade-in slide-in-from-bottom-3 duration-300">
            <ControleAcessoManager />
          </div>
        )}
      </div>
    </div>
  );
}
