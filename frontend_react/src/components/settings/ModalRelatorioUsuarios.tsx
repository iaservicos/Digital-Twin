import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Layers,
  Loader2,
  ShieldAlert,
  Users,
  X,
} from 'lucide-react';
import { api } from '../../services/api';

interface SupervisorOption {
  idSupervisor: number;
  matricula?: string;
  nomeCompleto: string;
}

interface BaseAtpOption {
  idBase?: number;
  ctCodigo: string;
  nomeAtp: string;
  cidade?: string;
  uf?: string;
  idSupervisor?: number;
}

interface ModalRelatorioUsuariosProps {
  isOpen: boolean;
  onClose: () => void;
  supervisores: SupervisorOption[];
  basesList: BaseAtpOption[];
  isModerador: boolean;
  returnFocusRef?: React.RefObject<HTMLButtonElement | null>;
}

interface PreviewStats {
  total: number;
  totalAvaliados: number;
  comErro: number;
  completos: number;
  escopoLabel: string;
}

type SituacaoOpt = 'ativos' | 'todos' | 'inativos' | 'ferias' | 'emprestados' | 'afastado';
type AgrupamentoOpt = 'supervisor' | 'base_atp';

const SITUACAO_OPTIONS: { value: SituacaoOpt; label: string; dot: string }[] = [
  { value: 'ativos', label: 'Ativos', dot: 'bg-emerald-500' },
  { value: 'todos', label: 'Todos', dot: 'bg-sky-500' },
  { value: 'inativos', label: 'Inativos', dot: 'bg-rose-500' },
  { value: 'ferias', label: 'Férias', dot: 'bg-amber-500' },
  { value: 'emprestados', label: 'Emprestados', dot: 'bg-teal-500' },
  { value: 'afastado', label: 'Afastados', dot: 'bg-orange-500' },
];

export default function ModalRelatorioUsuarios({
  isOpen,
  onClose,
  supervisores,
  basesList,
  isModerador,
  returnFocusRef,
}: ModalRelatorioUsuariosProps) {
  const [somenteIrregulares, setSomenteIrregulares] = useState<boolean>(true);
  const [situacao, setSituacao] = useState<SituacaoOpt>('ativos');
  const [idSupervisor, setIdSupervisor] = useState<string>('');
  const [codigoBaseAtp, setCodigoBaseAtp] = useState<string>('');
  const [agrupamento, setAgrupamento] = useState<AgrupamentoOpt>('supervisor');

  const [preview, setPreview] = useState<PreviewStats | null>(null);
  const [loadingPreview, setLoadingPreview] = useState<boolean>(false);
  const [downloading, setDownloading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string>('');

  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  const basesFiltradas = useMemo(() => {
    if (!idSupervisor || idSupervisor === '-1') return basesList;
    const supNum = Number(idSupervisor);
    if (!Number.isFinite(supNum)) return basesList;
    return basesList.filter((b) => !b.idSupervisor || b.idSupervisor === supNum);
  }, [basesList, idSupervisor]);

  const handleClose = () => {
    onClose();
    setTimeout(() => returnFocusRef?.current?.focus(), 0);
  };

  useEffect(() => {
    if (!isOpen) return;
    setErrorMsg('');
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !downloading) {
        handleClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    setTimeout(() => closeBtnRef.current?.focus(), 40);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, downloading]);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        setLoadingPreview(true);
        const params: Record<string, any> = {
          situacao,
          somenteIrregulares,
          agrupamento,
        };
        if (isModerador && idSupervisor) {
          params.idSupervisor = Number(idSupervisor);
        }
        if (codigoBaseAtp) {
          params.codigoBaseAtp = codigoBaseAtp;
        }
        const res = await api.get<PreviewStats>('/tecnicos/relatorio-cadastros-irregulares/preview', { params });
        if (active) {
          setPreview(res.data);
          setErrorMsg('');
        }
      } catch (err: any) {
        if (active) {
          setPreview(null);
          setErrorMsg(err?.response?.data?.detail || 'Não foi possível calcular a prévia do recorte.');
        }
      } finally {
        if (active) setLoadingPreview(false);
      }
    }, 180);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [isOpen, situacao, somenteIrregulares, idSupervisor, codigoBaseAtp, agrupamento, isModerador]);

  const handleSupervisorChange = (val: string) => {
    setIdSupervisor(val);
    setCodigoBaseAtp('');
  };

  const handleDownloadXlsx = async () => {
    try {
      setDownloading(true);
      setErrorMsg('');
      const params: Record<string, any> = {
        situacao,
        somenteIrregulares,
        agrupamento,
      };
      if (isModerador && idSupervisor) {
        params.idSupervisor = Number(idSupervisor);
      }
      if (codigoBaseAtp) {
        params.codigoBaseAtp = codigoBaseAtp;
      }

      const response = await api.get('/tecnicos/relatorio-cadastros-irregulares/xlsx', {
        params,
        responseType: 'blob',
      });

      const contentDisposition = response.headers?.['content-disposition'] || '';
      const match = contentDisposition.match(/filename="?([^"]+)"?/i);
      const fallbackName = somenteIrregulares
        ? `Relatorio_Cadastros_Irregulares_${new Date().toISOString().slice(0, 10)}.xlsx`
        : `Relatorio_Geral_Cadastros_${new Date().toISOString().slice(0, 10)}.xlsx`;
      const filename = match?.[1] || fallbackName;

      const url = window.URL.createObjectURL(
        new Blob([response.data], {
          type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })
      );
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      let msg = 'Erro ao gerar a planilha Excel. Tente novamente.';
      if (err?.response?.data instanceof Blob) {
        try {
          const text = await err.response.data.text();
          const parsed = JSON.parse(text);
          if (parsed?.detail) msg = parsed.detail;
        } catch {
          // Mantém mensagem padrão
        }
      } else if (err?.response?.data?.detail) {
        msg = err.response.data.detail;
      }
      setErrorMsg(msg);
    } finally {
      setDownloading(false);
    }
  };

  if (!isOpen) return null;

  const totalRecorte = preview?.total ?? 0;
  const disableDownload = downloading || loadingPreview || (preview !== null && totalRecorte === 0);

  return createPortal(
    <div
      className="fixed inset-0 lg:left-64 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-150"
      onClick={() => !downloading && handleClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-relatorio-usuarios-title"
        onClick={(e) => e.stopPropagation()}
        className="w-full sm:max-w-2xl bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-t-2xl sm:rounded-bento shadow-2xl overflow-hidden flex flex-col max-h-[92vh] animate-in zoom-in-95 duration-150"
      >
        {/* Header Fixo */}
        <div className="p-4 sm:p-5 border-b border-light-border dark:border-border bg-light-surface-elevated dark:bg-surface-elevated flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2 rounded-xl bg-primary/15 border border-primary/30 text-primary shrink-0">
              <FileSpreadsheet size={20} />
            </div>
            <div className="min-w-0">
              <h2
                id="modal-relatorio-usuarios-title"
                className="text-base sm:text-lg font-bold text-light-text-main dark:text-text-main truncate"
              >
                Criar relatório de cadastros
              </h2>
              <p className="text-xs text-light-text-muted dark:text-text-muted truncate">
                Defina o escopo de auditoria e a organização das abas no Excel (.xlsx)
              </p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={() => !downloading && handleClose()}
            aria-label="Fechar modal de relatório"
            className="p-2 rounded-xl text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-surface dark:hover:bg-surface border border-transparent hover:border-light-borderStrong dark:hover:border-border transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 shrink-0"
          >
            <X size={18} />
          </button>
        </div>

        {/* Corpo com Rolagem Interna */}
        <div className="flex-1 overflow-y-auto scrollbar-subtle p-4 sm:p-5 space-y-5">
          {/* Bloco 1: Qualidade Cadastral */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
              <ShieldAlert size={14} className="text-primary" />
              <span>1. Qualidade cadastral (O que incluir)</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => setSomenteIrregulares(true)}
                className={`p-3 rounded-xl border text-left transition-colors duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                  somenteIrregulares
                    ? 'bg-primary text-slate-950 border-primary shadow-sm'
                    : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50'
                }`}
              >
                <div className="text-xs font-bold">Apenas com erro / incompleto</div>
                <div
                  className={`text-[11px] mt-0.5 ${
                    somenteIrregulares ? 'text-slate-900/80 font-medium' : 'text-light-text-muted dark:text-text-muted'
                  }`}
                >
                  Foco direto em pendências de matrícula, CPF, e-mail, celular, base ou supervisor.
                </div>
              </button>

              <button
                type="button"
                onClick={() => setSomenteIrregulares(false)}
                className={`p-3 rounded-xl border text-left transition-colors duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                  !somenteIrregulares
                    ? 'bg-primary text-slate-950 border-primary shadow-sm'
                    : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50'
                }`}
              >
                <div className="text-xs font-bold">Todos os cadastros</div>
                <div
                  className={`text-[11px] mt-0.5 ${
                    !somenteIrregulares ? 'text-slate-900/80 font-medium' : 'text-light-text-muted dark:text-text-muted'
                  }`}
                >
                  Inclui cadastros 100% completos e irregulares com indicador individual.
                </div>
              </button>
            </div>
          </section>

          {/* Bloco 2: Situação do Colaborador */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
              <Users size={14} className="text-primary" />
              <span>2. Situação do colaborador</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {SITUACAO_OPTIONS.map((opt) => {
                const active = situacao === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setSituacao(opt.value)}
                    className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-full text-xs font-bold border transition-colors duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                      active
                        ? 'bg-primary text-slate-950 border-primary shadow-xs'
                        : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50'
                    }`}
                  >
                    <span className={`w-2 h-2 rounded-full shrink-0 ${active ? 'bg-slate-950' : opt.dot}`} />
                    <span>{opt.label}</span>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Bloco 3: Recorte Específico */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
              <Building2 size={14} className="text-primary" />
              <span>3. Recorte específico (Opcional)</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label
                  htmlFor="relatorio-filtro-supervisor"
                  className="block text-xs font-semibold text-light-text-main dark:text-text-main"
                >
                  Supervisor
                </label>
                {isModerador ? (
                  <select
                    id="relatorio-filtro-supervisor"
                    value={idSupervisor}
                    onChange={(e) => handleSupervisorChange(e.target.value)}
                    className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-3.5 py-2.5 text-xs font-semibold text-light-text-main dark:text-text-main cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                  >
                    <option value="">Todos os Supervisores</option>
                    {supervisores.map((s) => (
                      <option key={s.idSupervisor} value={String(s.idSupervisor)}>
                        {s.nomeCompleto}
                      </option>
                    ))}
                    <option value="-1">Sem Supervisor vinculado</option>
                  </select>
                ) : (
                  <div
                    id="relatorio-filtro-supervisor"
                    className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-3.5 py-2.5 text-xs font-semibold text-light-text-muted dark:text-text-muted"
                  >
                    Escopo restrito à sua supervisão
                  </div>
                )}
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="relatorio-filtro-base"
                  className="block text-xs font-semibold text-light-text-main dark:text-text-main"
                >
                  Base ATP
                </label>
                <select
                  id="relatorio-filtro-base"
                  value={codigoBaseAtp}
                  onChange={(e) => setCodigoBaseAtp(e.target.value)}
                  className="w-full bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border rounded-xl px-3.5 py-2.5 text-xs font-semibold text-light-text-main dark:text-text-main cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                >
                  <option value="">Todas as Bases ATP</option>
                  {basesFiltradas.map((b) => (
                    <option key={b.ctCodigo} value={b.ctCodigo}>
                      {b.ctCodigo} — {b.nomeAtp}
                    </option>
                  ))}
                  <option value="__SEM_BASE__">Sem Base ATP vinculada</option>
                </select>
              </div>
            </div>
          </section>

          {/* Bloco 4: Organização das Abas no Excel */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
              <Layers size={14} className="text-primary" />
              <span>4. Organização das abas no Excel (.xlsx)</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => setAgrupamento('supervisor')}
                className={`p-3 rounded-xl border text-left transition-colors duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                  agrupamento === 'supervisor'
                    ? 'bg-primary text-slate-950 border-primary shadow-sm'
                    : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50'
                }`}
              >
                <div className="text-xs font-bold">Cadastros por supervisor</div>
                <div
                  className={`text-[11px] mt-0.5 ${
                    agrupamento === 'supervisor' ? 'text-slate-900/80 font-medium' : 'text-light-text-muted dark:text-text-muted'
                  }`}
                >
                  Capa Resumo + Consolidado Geral + 1 aba por Supervisor.
                </div>
              </button>

              <button
                type="button"
                onClick={() => setAgrupamento('base_atp')}
                className={`p-3 rounded-xl border text-left transition-colors duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                  agrupamento === 'base_atp'
                    ? 'bg-primary text-slate-950 border-primary shadow-sm'
                    : 'bg-light-surface-elevated dark:bg-surface-elevated border-light-borderStrong dark:border-border text-light-text-main dark:text-text-main hover:border-primary/50'
                }`}
              >
                <div className="text-xs font-bold">Cadastros por Base ATP</div>
                <div
                  className={`text-[11px] mt-0.5 ${
                    agrupamento === 'base_atp' ? 'text-slate-900/80 font-medium' : 'text-light-text-muted dark:text-text-muted'
                  }`}
                >
                  Capa Resumo + Consolidado Geral + 1 aba por Base ATP.
                </div>
              </button>
            </div>
          </section>

          {/* Prévia do Recorte */}
          <div className="p-3.5 rounded-xl border border-light-borderStrong dark:border-border bg-light-surface-elevated dark:bg-surface-elevated">
            {loadingPreview ? (
              <div className="flex items-center gap-2 text-xs text-light-text-muted dark:text-text-muted">
                <Loader2 size={15} className="animate-spin text-primary" />
                <span>Calculando prévia do recorte...</span>
              </div>
            ) : errorMsg ? (
              <div role="alert" className="flex items-center gap-2 text-xs font-semibold text-rose-700 dark:text-rose-400">
                <AlertCircle size={16} className="shrink-0" />
                <span>{errorMsg}</span>
              </div>
            ) : preview ? (
              preview.total === 0 ? (
                <div className="flex items-center gap-2 text-xs font-semibold text-amber-700 dark:text-amber-400">
                  <AlertCircle size={16} className="shrink-0" />
                  <span>Nenhum técnico encontrado para essa combinação de filtros. Ajuste o recorte acima.</span>
                </div>
              ) : (
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400 font-bold">
                    <CheckCircle2 size={16} className="shrink-0" />
                    <span>{preview.total} registros selecionados para exportação</span>
                  </div>
                  <div className="flex items-center gap-3 text-[11px] text-light-text-muted dark:text-text-muted font-semibold">
                    <span>Com erro: <strong className="text-rose-700 dark:text-rose-400">{preview.comErro}</strong></span>
                    <span>Completos: <strong className="text-emerald-700 dark:text-emerald-400">{preview.completos}</strong></span>
                  </div>
                </div>
              )
            ) : null}
          </div>
        </div>

        {/* Footer Fixo */}
        <div className="p-4 sm:p-5 border-t border-light-border dark:border-border bg-light-surface-elevated dark:bg-surface-elevated flex items-center justify-end gap-3 shrink-0">
          <button
            type="button"
            onClick={() => !downloading && handleClose()}
            disabled={downloading}
            className="px-4 py-2.5 rounded-xl text-xs font-bold border border-light-borderStrong dark:border-border bg-light-surface dark:bg-surface text-light-text-main dark:text-text-main hover:border-primary/50 transition-colors cursor-pointer disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={handleDownloadXlsx}
            disabled={disableDownload}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold bg-primary text-slate-950 hover:brightness-105 transition-all cursor-pointer shadow-md shadow-primary/20 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
          >
            {downloading ? (
              <>
                <Loader2 size={15} className="animate-spin" />
                <span>Gerando Excel (.xlsx)...</span>
              </>
            ) : (
              <>
                <Download size={15} />
                <span>Gerar e Baixar (.xlsx)</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
}
