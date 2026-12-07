import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  X,
  ShieldCheck,
  Search,
  Calendar,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  Save,
  Sparkles,
} from 'lucide-react';
import { api } from '../../services/api';
import { toTitleCase } from '../../utils/stringFormatters';

export interface ValidacaoItem {
  posicao: number;
  idTecnico: number;
  matricula: string;
  tecnico: string;
  supervisor: string;
  idSupervisor?: number | null;
  idGestor?: number | null;
  regiao: string;
  base: string;
  ctCodigoBase?: string | null;
  statusColaborador: string;
  tipoContrato: string;
  chamados: number;
  pontosTotal: number;
  atingiuNotaCorte: boolean;
  elegivel: boolean;
  faixaPremio: string;
  premioIntegral: number;
  premio: number;
  fatorProporcional: number;
  validacaoParecer: string;
  validacaoLabel: string;
  validacaoManual: boolean;
  pagavel: boolean;
  feriasInicio?: string | null;
  feriasFim?: string | null;
  diasTrabalhados: number;
  diasTotaisCiclo: number;
  justificativaPremio?: string | null;
  observacaoValidacao?: string | null;
  validadoPorNome?: string | null;
}

interface ParecerOption {
  value: string;
  label: string;
}

interface ModalValidacaoSupervisaoProps {
  isOpen: boolean;
  onClose: () => void;
  campanhaId?: number | string;
  mesAno?: string;
  supervisorId?: number | string;
  regiao?: string;
  baseAtp?: string;
  onSaved?: () => void;
}

function calcularPreviaProporcionalClt(
  mesAnoIso: string,
  diasTotaisCiclo: number,
  premioIntegral: number,
  faixaPremio: string,
  atingiuNotaCorte: boolean,
  parecer: string,
  pagavel: boolean,
  feriasInicio?: string | null,
  feriasFim?: string | null
): {
  diasTrabalhados: number;
  premioCalculado: number;
  validacaoLabel: string;
  justificativa: string;
} {
  const diasMes = diasTotaisCiclo > 0 ? diasTotaisCiclo : 30;
  if (parecer === 'FERIAS_PROPORCIONAL') {
    if (feriasInicio && feriasFim && mesAnoIso) {
      const [yStr, mStr] = mesAnoIso.split('-');
      const y = parseInt(yStr, 10);
      const m = parseInt(mStr, 10);
      const mesIni = new Date(Date.UTC(y, m - 1, 1));
      const mesFim = new Date(Date.UTC(y, m - 1, diasMes));
      const ini = new Date(`${feriasInicio.slice(0, 10)}T00:00:00Z`);
      const fim = new Date(`${feriasFim.slice(0, 10)}T00:00:00Z`);

      if (!Number.isNaN(ini.getTime()) && !Number.isNaN(fim.getTime()) && ini <= fim) {
        const ovIni = ini > mesIni ? ini : mesIni;
        const ovFim = fim < mesFim ? fim : mesFim;
        const fmtDm = (d: Date) =>
          `${String(d.getUTCDate()).padStart(2, '0')}/${String(d.getUTCMonth() + 1).padStart(2, '0')}`;
        const fmtDmy = (d: Date) => `${fmtDm(d)}/${d.getUTCFullYear()}`;

        if (ovIni <= ovFim) {
          const diasFerias = Math.round((ovFim.getTime() - ovIni.getTime()) / 86400000) + 1;
          const diasTrab = Math.max(0, diasMes - diasFerias);
          const valor =
            atingiuNotaCorte && pagavel && diasTrab > 0
              ? Math.round(((premioIntegral * diasTrab) / diasMes) * 100) / 100
              : 0;
          const pct = ((diasTrab / diasMes) * 100).toFixed(1);
          const valorFmt = valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
          return {
            diasTrabalhados: diasTrab,
            premioCalculado: valor,
            validacaoLabel: `Férias - ${fmtDm(ovIni)} a ${fmtDm(ovFim)} - Proporcional`,
            justificativa:
              atingiuNotaCorte && pagavel && diasTrab > 0
                ? `Férias ${fmtDmy(ovIni)} a ${fmtDmy(ovFim)} (${diasFerias} dias corridos): ${diasTrab}/${diasMes} dias trabalhados (${pct}%) sobre ${faixaPremio} = ${valorFmt}`
                : `Férias ${fmtDmy(ovIni)} a ${fmtDmy(ovFim)} (${diasFerias}d; ${diasTrab}/${diasMes} dias trabalhados). Sem saldo pagável.`,
          };
        }
      }
    }
    return {
      diasTrabalhados: diasMes,
      premioCalculado: atingiuNotaCorte && pagavel ? premioIntegral : 0,
      validacaoLabel: 'Férias - Proporcional',
      justificativa: 'Informe as datas de início e fim das férias para calcular o valor proporcional.',
    };
  }

  const labelMap: Record<string, string> = {
    OK_DE_ACORDO: 'OK - De acordo',
    INELEGIVEL_TEMPORARIO: 'Inelegível - Temporário',
    INELEGIVEL_DESLIGADO: 'Inelegível - Desligado',
    INELEGIVEL_ADVERTENCIA: 'Inelegível - Advertência',
  };

  const premioCalc = atingiuNotaCorte && pagavel ? premioIntegral : 0;
  let just = '';
  if (!pagavel) {
    if (parecer === 'INELEGIVEL_TEMPORARIO') just = 'Inelegível por vínculo de contrato temporário.';
    else if (parecer === 'INELEGIVEL_DESLIGADO') just = 'Inelegível por desligamento/inativação.';
    else if (parecer === 'INELEGIVEL_ADVERTENCIA') just = 'Inelegível por advertência registrada no ciclo.';
    else just = 'Pontuação ou critérios abaixo da meta.';
  } else if (atingiuNotaCorte) {
    just = `Atingiu ${faixaPremio} integral (${diasMes}/${diasMes} dias ativos no ciclo).`;
  }

  return {
    diasTrabalhados: diasMes,
    premioCalculado: premioCalc,
    validacaoLabel: labelMap[parecer] || parecer,
    justificativa: just,
  };
}

export const ModalValidacaoSupervisao: React.FC<ModalValidacaoSupervisaoProps> = ({
  isOpen,
  onClose,
  campanhaId,
  mesAno,
  supervisorId,
  regiao,
  baseAtp,
  onSaved,
}) => {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [somenteAcimaCorte, setSomenteAcimaCorte] = useState(true);

  const [periodoLabel, setPeriodoLabel] = useState('');
  const [resolvedMesAno, setResolvedMesAno] = useState('');
  const [diasCiclo, setDiasCiclo] = useState(30);
  const [pareceres, setPareceres] = useState<ParecerOption[]>([
    { value: 'OK_DE_ACORDO', label: 'OK - De acordo' },
    { value: 'FERIAS_PROPORCIONAL', label: 'Férias - Proporcional' },
    { value: 'INELEGIVEL_TEMPORARIO', label: 'Inelegível - Temporário' },
    { value: 'INELEGIVEL_DESLIGADO', label: 'Inelegível - Desligado' },
    { value: 'INELEGIVEL_ADVERTENCIA', label: 'Inelegível - Advertência' },
  ]);

  const [itens, setItens] = useState<ValidacaoItem[]>([]);
  const [dirtyIds, setDirtyIds] = useState<Set<number>>(new Set());

  const fetchValidacoes = async () => {
    setLoading(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const params: Record<string, any> = { apenasAcimaCorte: false };
      if (campanhaId) params.campanhaId = Number(campanhaId);
      if (mesAno && mesAno.includes('-')) params.mesAno = mesAno;
      if (supervisorId && supervisorId !== 'TODOS' && supervisorId !== 'all') {
        const sNum = Number(supervisorId);
        if (!Number.isNaN(sNum) && sNum > 0) params.supervisorId = sNum;
      }
      if (regiao && regiao !== 'Todas') params.regiao = regiao;
      if (baseAtp && baseAtp !== 'TODAS' && baseAtp !== 'all') params.baseAtp = baseAtp;

      const res = await api.get('/dashboard/ranking/validacao', { params });
      const data = res.data || {};
      setPeriodoLabel(data.periodoLabel || '');
      setResolvedMesAno(data.mesAno || '');
      setDiasCiclo(Number(data.diasTotaisCiclo || 30));
      if (Array.isArray(data.pareceresDisponiveis) && data.pareceresDisponiveis.length > 0) {
        setPareceres(data.pareceresDisponiveis);
      }
      setItens(Array.isArray(data.itens) ? data.itens : []);
      setDirtyIds(new Set());
    } catch (err: any) {
      setErrorMsg(
        err?.response?.data?.detail ||
          'Não foi possível carregar os dados para validação da supervisão.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchValidacoes();
    }
  }, [isOpen, campanhaId, mesAno, supervisorId, regiao, baseAtp]);

  const updateItem = (
    idTecnico: number,
    patch: Partial<Pick<ValidacaoItem, 'validacaoParecer' | 'pagavel' | 'feriasInicio' | 'feriasFim' | 'observacaoValidacao'>>
  ) => {
    setSuccessMsg('');
    setItens((prev) =>
      prev.map((item) => {
        if (item.idTecnico !== idTecnico) return item;
        const nextParecer = patch.validacaoParecer ?? item.validacaoParecer;
        let nextPagavel = patch.pagavel !== undefined ? patch.pagavel : item.pagavel;
        if (patch.validacaoParecer !== undefined && patch.pagavel === undefined) {
          nextPagavel =
            nextParecer === 'OK_DE_ACORDO' || nextParecer === 'FERIAS_PROPORCIONAL'
              ? item.atingiuNotaCorte
              : false;
        }
        const nextIni = patch.feriasInicio !== undefined ? patch.feriasInicio : item.feriasInicio;
        const nextFim = patch.feriasFim !== undefined ? patch.feriasFim : item.feriasFim;

        const preview = calcularPreviaProporcionalClt(
          resolvedMesAno,
          item.diasTotaisCiclo || diasCiclo,
          item.premioIntegral,
          item.faixaPremio,
          item.atingiuNotaCorte,
          nextParecer,
          nextPagavel,
          nextIni,
          nextFim
        );

        return {
          ...item,
          ...patch,
          validacaoParecer: nextParecer,
          pagavel: nextPagavel,
          feriasInicio: nextIni,
          feriasFim: nextFim,
          validacaoLabel: preview.validacaoLabel,
          premio: preview.premioCalculado,
          diasTrabalhados: preview.diasTrabalhados,
          justificativaPremio: preview.justificativa,
          elegivel: Boolean(item.atingiuNotaCorte && nextPagavel && preview.premioCalculado > 0),
        };
      })
    );
    setDirtyIds((prev) => new Set(prev).add(idTecnico));
  };

  const visibleItens = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return itens.filter((item) => {
      if (somenteAcimaCorte && !item.atingiuNotaCorte) return false;
      if (q) {
        const hay = `${item.tecnico} ${item.matricula} ${item.base} ${item.supervisor}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [itens, somenteAcimaCorte, searchTerm]);

  const resumo = useMemo(() => {
    const elegiveis = visibleItens.filter((i) => i.elegivel);
    const ferias = visibleItens.filter((i) => i.validacaoParecer === 'FERIAS_PROPORCIONAL');
    const bloqueios = visibleItens.filter((i) => i.validacaoParecer.startsWith('INELEGIVEL_'));
    const totalValor = visibleItens.reduce((acc, i) => acc + (i.premio || 0), 0);
    return {
      total: visibleItens.length,
      elegiveis: elegiveis.length,
      ferias: ferias.length,
      bloqueios: bloqueios.length,
      totalValor,
    };
  }, [visibleItens]);

  const handleSalvar = async () => {
    const idsToSave = Array.from(dirtyIds);
    if (idsToSave.length === 0) return;

    const payloadItens = itens
      .filter((i) => dirtyIds.has(i.idTecnico))
      .map((i) => ({
        idTecnico: i.idTecnico,
        parecer: i.validacaoParecer,
        pagavel: i.pagavel,
        feriasInicio: i.validacaoParecer === 'FERIAS_PROPORCIONAL' ? i.feriasInicio || null : null,
        feriasFim: i.validacaoParecer === 'FERIAS_PROPORCIONAL' ? i.feriasFim || null : null,
        observacao: i.observacaoValidacao?.trim() || null,
      }));

    for (const p of payloadItens) {
      if (p.parecer === 'FERIAS_PROPORCIONAL' && (!p.feriasInicio || !p.feriasFim)) {
        const tec = itens.find((i) => i.idTecnico === p.idTecnico);
        setErrorMsg(
          `Informe a data início e data fim das férias para ${tec?.tecnico || 'o técnico selecionado'}.`
        );
        return;
      }
      if (p.feriasInicio && p.feriasFim && p.feriasInicio > p.feriasFim) {
        const tec = itens.find((i) => i.idTecnico === p.idTecnico);
        setErrorMsg(
          `Data início de férias maior que data fim para ${tec?.tecnico || 'o técnico selecionado'}.`
        );
        return;
      }
    }

    setSaving(true);
    setErrorMsg('');
    try {
      const res = await api.put('/dashboard/ranking/validacao', {
        campanhaId: campanhaId ? Number(campanhaId) : undefined,
        mesAno: resolvedMesAno || undefined,
        itens: payloadItens,
      });
      setSuccessMsg(
        `Validação salva com sucesso (${res.data?.atualizados || payloadItens.length} colaborador(es) atualizado(s)).`
      );
      setDirtyIds(new Set());
      onSaved?.();
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || 'Erro ao salvar validações da supervisão.');
    } finally {
      setSaving(false);
    }
  };

  if (!isOpen) return null;

  return createPortal(
    <div
      className="fixed inset-0 lg:left-64 z-[60] flex items-center justify-center p-3 sm:p-5 bg-black/70 backdrop-blur-md animate-fade-in"
      onClick={onClose}
    >
      <div
        className="glass-bento border border-light-border dark:border-border rounded-2xl w-full max-w-6xl flex flex-col shadow-2xl overflow-hidden max-h-[92vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-4 border-b border-light-border dark:border-border bg-light-background/85 dark:bg-input-bg/80 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-amber-500">
              <ShieldCheck size={22} />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base sm:text-lg font-black text-light-text-main dark:text-text-main">
                  Validação da Supervisão &amp; Férias Proporcionais
                </h3>
                {periodoLabel && (
                  <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-primary/15 text-primary border border-primary/25">
                    {periodoLabel} ({diasCiclo} dias corridos)
                  </span>
                )}
              </div>
              <p className="text-xs text-light-text-muted dark:text-text-muted mt-0.5">
                Valide contratos temporários, desligados, advertências e períodos de férias CLT para fechar a folha da campanha.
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

        {/* Barra de Controles & Resumo */}
        <div className="px-5 py-3 border-b border-light-border dark:border-border bg-light-surface/60 dark:bg-surface/60 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search size={14} className="absolute left-3 top-2.5 text-light-text-muted dark:text-text-muted" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Buscar nome, matrícula ou base..."
                className="pl-8 pr-3 py-1.5 w-60 bg-light-background dark:bg-input-bg border border-light-borderStrong dark:border-border rounded-xl text-xs text-light-text-main dark:text-text-main focus:outline-none focus:border-primary"
              />
            </div>

            <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-light-background dark:bg-input-bg border border-light-borderStrong dark:border-border text-xs font-semibold text-light-text-main dark:text-text-main cursor-pointer select-none">
              <input
                type="checkbox"
                checked={somenteAcimaCorte}
                onChange={(e) => setSomenteAcimaCorte(e.target.checked)}
                className="accent-primary rounded"
              />
              Somente nota ≥ 70 pts
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="px-2.5 py-1 rounded-lg bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border font-semibold">
              Listados: <strong>{resumo.total}</strong>
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25 font-semibold">
              Pagáveis: <strong>{resumo.elegiveis}</strong>
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/25 font-semibold">
              Férias Prop.: <strong>{resumo.ferias}</strong>
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/25 font-semibold">
              Bloqueios: <strong>{resumo.bloqueios}</strong>
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-primary/10 text-primary border border-primary/25 font-black">
              Total Folha: {resumo.totalValor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })}
            </span>
          </div>
        </div>

        {/* Alertas */}
        {errorMsg && (
          <div className="mx-5 mt-3 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-300 text-xs flex items-center gap-2">
            <AlertTriangle size={16} className="shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}
        {successMsg && (
          <div className="mx-5 mt-3 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-300 text-xs flex items-center gap-2">
            <CheckCircle2 size={16} className="shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Lista / Tabela Editável */}
        <div className="flex-1 overflow-auto p-5 scrollbar-hide">
          {loading ? (
            <div className="py-16 flex flex-col items-center justify-center gap-3 text-xs text-light-text-muted dark:text-text-muted">
              <Loader2 size={26} className="animate-spin text-primary" />
              <span>Carregando colaboradores e pareceres da campanha...</span>
            </div>
          ) : visibleItens.length === 0 ? (
            <div className="py-14 text-center text-xs text-light-text-muted dark:text-text-muted">
              Nenhum técnico encontrado com os filtros aplicados.
            </div>
          ) : (
            <div className="space-y-2.5">
              {visibleItens.map((item) => {
                const isDirty = dirtyIds.has(item.idTecnico);
                const isFerias = item.validacaoParecer === 'FERIAS_PROPORCIONAL';
                const isIneleg = item.validacaoParecer.startsWith('INELEGIVEL_');
                return (
                  <div
                    key={item.idTecnico}
                    className={`rounded-2xl border p-3.5 transition-all ${
                      isDirty
                        ? 'border-primary/60 bg-primary/5'
                        : isFerias
                          ? 'border-amber-500/35 bg-amber-500/5'
                          : isIneleg
                            ? 'border-rose-500/30 bg-rose-500/5'
                            : 'border-light-border dark:border-border bg-light-surface/50 dark:bg-surface/50'
                    }`}
                  >
                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 items-center">
                      {/* Identificação */}
                      <div className="lg:col-span-4 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-light-surface-elevated dark:bg-surface-elevated border border-light-border dark:border-border text-light-text-muted dark:text-text-muted">
                            {item.matricula}
                          </span>
                          <span className="text-xs font-black text-light-text-main dark:text-text-main">
                            {toTitleCase(item.tecnico)}
                          </span>
                          {item.statusColaborador === 'Emprestado' && (
                            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-600 dark:text-sky-300 border border-sky-500/30">
                              Emprestado
                            </span>
                          )}
                          {item.tipoContrato === 'temporario' && (
                            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-600 dark:text-rose-300 border border-rose-500/30">
                              Temporário
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-light-text-muted dark:text-text-muted flex flex-wrap items-center gap-2">
                          <span>{item.base}</span>
                          <span>•</span>
                          <span>Sup.: {toTitleCase(item.supervisor)}</span>
                          <span>•</span>
                          <span className="font-bold text-light-text-main dark:text-text-main">
                            {item.pontosTotal.toFixed(1)} pts ({item.faixaPremio})
                          </span>
                        </div>
                      </div>

                      {/* Parecer + Pagável */}
                      <div className="lg:col-span-4 flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
                        <select
                          value={item.validacaoParecer}
                          onChange={(e) =>
                            updateItem(item.idTecnico, { validacaoParecer: e.target.value })
                          }
                          className="flex-1 bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border rounded-xl px-3 py-2 text-xs font-semibold text-light-text-main dark:text-text-main focus:outline-none focus:border-primary"
                        >
                          {pareceres.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>

                        <label
                          className="inline-flex items-center gap-1.5 px-2.5 py-2 rounded-xl bg-light-surface dark:bg-surface border border-light-borderStrong dark:border-border text-[11px] font-bold cursor-pointer select-none whitespace-nowrap"
                          title="Permite ao Supervisor/Moderador liberar ou zerar o pagamento financeiro deste registro"
                        >
                          <input
                            type="checkbox"
                            checked={item.pagavel}
                            onChange={(e) =>
                              updateItem(item.idTecnico, { pagavel: e.target.checked })
                            }
                            className="accent-emerald-500"
                          />
                          Pagável
                        </label>
                      </div>

                      {/* Datas de férias ou Observação + Valor Calculado */}
                      <div className="lg:col-span-4 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-2">
                        <div className="flex-1 space-y-1.5">
                          {isFerias && (
                            <div className="grid grid-cols-2 gap-1.5">
                              <div className="relative">
                                <Calendar size={11} className="absolute left-2 top-2.5 text-amber-500 pointer-events-none" />
                                <input
                                  type="date"
                                  value={(item.feriasInicio || '').slice(0, 10)}
                                  onChange={(e) =>
                                    updateItem(item.idTecnico, { feriasInicio: e.target.value })
                                  }
                                  className="w-full pl-6 pr-1.5 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-amber-500/40 text-[11px] font-mono text-light-text-main dark:text-text-main focus:outline-none focus:border-amber-500"
                                  title="Início das Férias"
                                />
                              </div>
                              <div className="relative">
                                <Calendar size={11} className="absolute left-2 top-2.5 text-amber-500 pointer-events-none" />
                                <input
                                  type="date"
                                  value={(item.feriasFim || '').slice(0, 10)}
                                  onChange={(e) =>
                                    updateItem(item.idTecnico, { feriasFim: e.target.value })
                                  }
                                  className="w-full pl-6 pr-1.5 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-amber-500/40 text-[11px] font-mono text-light-text-main dark:text-text-main focus:outline-none focus:border-amber-500"
                                  title="Fim das Férias"
                                />
                              </div>
                            </div>
                          )}
                          <input
                            type="text"
                            value={item.observacaoValidacao || ''}
                            onChange={(e) =>
                              updateItem(item.idTecnico, { observacaoValidacao: e.target.value })
                            }
                            placeholder="Observação da supervisão (opcional)"
                            className="w-full px-2.5 py-1.5 rounded-lg bg-light-surface dark:bg-surface border border-light-border dark:border-border text-[11px] text-light-text-main dark:text-text-main focus:outline-none focus:border-primary"
                          />
                        </div>

                        <div className="text-right min-w-[100px] shrink-0">
                          <div
                            className={`text-sm font-black ${
                              item.premio > 0
                                ? 'text-emerald-600 dark:text-emerald-400'
                                : 'text-rose-500'
                            }`}
                          >
                            {item.premio.toLocaleString('pt-BR', {
                              style: 'currency',
                              currency: 'BRL',
                            })}
                          </div>
                          <div className="text-[10px] text-light-text-muted dark:text-text-muted">
                            {isFerias
                              ? `${item.diasTrabalhados}/${item.diasTotaisCiclo} dias`
                              : item.pagavel
                                ? 'Valor integral'
                                : 'Zerado'}
                          </div>
                        </div>
                      </div>
                    </div>

                    {item.justificativaPremio && (
                      <div className="mt-2 pt-2 border-t border-light-border/60 dark:border-border/50 text-[11px] text-light-text-secondary dark:text-text-muted flex items-center gap-1.5">
                        <Sparkles size={12} className="text-primary shrink-0" />
                        <span>{item.justificativaPremio}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3.5 border-t border-light-border dark:border-border bg-light-background/85 dark:bg-input-bg/80 flex flex-col sm:flex-row items-center justify-between gap-3">
          <span className="text-xs text-light-text-muted dark:text-text-muted">
            {dirtyIds.size > 0
              ? `${dirtyIds.size} alteração(ões) pendente(s) de gravação.`
              : 'Todas as validações exibidas estão sincronizadas com a campanha.'}
          </span>

          <div className="flex items-center gap-2.5 w-full sm:w-auto justify-end">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-bold rounded-xl bg-light-surface-elevated dark:bg-surface-elevated border border-light-borderStrong dark:border-border text-light-text-secondary dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main cursor-pointer"
            >
              Fechar
            </button>
            <button
              type="button"
              onClick={handleSalvar}
              disabled={saving || dirtyIds.size === 0}
              className="px-5 py-2 text-xs font-black rounded-xl bg-primary hover:bg-primary/90 text-slate-950 shadow-md shadow-primary/20 flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
              <span>
                {saving
                  ? 'Salvando...'
                  : `Salvar Validações${dirtyIds.size > 0 ? ` (${dirtyIds.size})` : ''}`}
              </span>
            </button>
          </div>
        </div>
      </div>
    </div>,
    document.body
  );
};
