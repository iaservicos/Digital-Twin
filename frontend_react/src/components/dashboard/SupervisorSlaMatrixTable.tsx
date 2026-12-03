import React from 'react';
import { Building2, MapPin, ArrowUpRight, Layers, FlaskConical } from 'lucide-react';
import { BentoCard } from '../ui/BentoCard';
import { toTitleCase } from '../../utils/stringFormatters';

export interface SlaMatrixRow {
  ctCodigo: string;
  nomeBase: string;
  torreLabel?: string | null;
  cidadeDestaque?: string | null;
  dentro: number;
  fora: number;
  total: number;
  slaPct: number;
  qtdePp: number;
  pctPp: number;
  qtdePerformance: number;
  pctPerformance: number;
  qtdeTransferencia: number;
  pctTransferencia: number;
  qtdePpPagoBackup: number;
  pctPpPagoBackup: number;
}

export interface SlaMatrixTotal {
  dentro: number;
  fora: number;
  total: number;
  slaPct: number;
  qtdePp: number;
  pctPp: number;
  qtdePerformance: number;
  pctPerformance: number;
  qtdeTransferencia: number;
  pctTransferencia: number;
  qtdePpPagoBackup: number;
  pctPpPagoBackup: number;
}

interface SupervisorSlaMatrixTableProps {
  rows: SlaMatrixRow[];
  total: SlaMatrixTotal;
  isSingleBaseMode: boolean;
  isTeste?: boolean;
  selectedCidade?: string | null;
  onSelectBase?: (ctCodigo: string) => void;
  onSelectCidade?: (cidade: string | null) => void;
}

function getSlaBadgeClasses(slaPct: number): string {
  if (slaPct >= 95) {
    return 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30';
  }
  if (slaPct >= 90) {
    return 'bg-primary/15 text-primary border-primary/35';
  }
  return 'bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30';
}

export const SupervisorSlaMatrixTable: React.FC<SupervisorSlaMatrixTableProps> = ({
  rows,
  total,
  isSingleBaseMode,
  isTeste = false,
  selectedCidade,
  onSelectBase,
  onSelectCidade,
}) => {
  const fmtPct = (v: number) => `${v.toFixed(2).replace('.', ',')}%`;

  return (
    <BentoCard className="p-0 overflow-hidden border border-light-borderStrong/80 dark:border-border">
      {/* Cabeçalho da Matriz */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 sm:px-5 py-3.5 border-b border-light-border dark:border-border bg-light-surface-elevated/70 dark:bg-surface-elevated/70">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-primary/15 text-primary flex items-center justify-center shrink-0">
            <Layers size={16} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-extrabold text-light-text-main dark:text-text-main tracking-tight">
                {isSingleBaseMode
                  ? 'SLA por Cidade da Base Selecionada'
                  : 'SLA Geral da Operação por Base ATP'}
              </h2>
              {isTeste && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30">
                  <FlaskConical size={11} /> Sandbox Testes
                </span>
              )}
            </div>
            <p className="text-[11px] text-light-text-muted dark:text-text-muted">
              {isSingleBaseMode
                ? 'Clique em uma cidade para filtrar indicadores, gráficos e ranking.'
                : 'Clique em uma Base ATP para detalhar por cidades e técnicos.'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="px-2.5 py-1 rounded-full bg-light-background dark:bg-background border border-light-borderStrong dark:border-border font-bold text-light-text-secondary dark:text-text-muted">
            {rows.length} {isSingleBaseMode ? 'Cidades' : 'Bases'}
          </span>
        </div>
      </div>

      {/* Tabela Responsiva com Sticky Coluna 1 */}
      <div className="overflow-x-auto scrollbar-subtle">
        <table className="w-full text-left border-collapse min-w-[940px]">
          <thead>
            <tr className="bg-light-background/90 dark:bg-background/80 border-b border-light-borderStrong dark:border-border text-[10px] font-extrabold uppercase tracking-wider text-light-text-muted dark:text-text-muted">
              <th className="py-2.5 px-4 sticky left-0 z-10 bg-light-background dark:bg-background">
                {isSingleBaseMode ? 'Cidade / Localidade' : 'Base ATP / Torre'}
              </th>
              <th className="py-2.5 px-2.5 text-right">Dentro</th>
              <th className="py-2.5 px-2.5 text-right text-rose-500">Fora</th>
              <th className="py-2.5 px-2.5 text-right">Total</th>
              <th className="py-2.5 px-3 text-center">SLA %</th>
              <th className="py-2.5 px-2.5 text-right">Qtde PP</th>
              <th className="py-2.5 px-2.5 text-right">% PP</th>
              <th className="py-2.5 px-2.5 text-right text-rose-500">Qtde Perf.</th>
              <th className="py-2.5 px-2.5 text-right text-rose-500">% Perf.</th>
              <th className="py-2.5 px-2.5 text-right">Qtde Transf.</th>
              <th className="py-2.5 px-2.5 text-right">% Transf.</th>
              <th className="py-2.5 px-2.5 text-right">Qtde PP Bkp</th>
              <th className="py-2.5 px-3 text-right">% PP Bkp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-light-border/70 dark:divide-border/70 text-xs tabular-nums">
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={13}
                  className="py-8 text-center text-xs text-light-text-muted dark:text-text-muted"
                >
                  Nenhum chamado operacional localizado para os filtros selecionados.
                </td>
              </tr>
            ) : (
              rows.map((r, idx) => {
                const isCitySelected =
                  isSingleBaseMode &&
                  selectedCidade &&
                  r.cidadeDestaque &&
                  selectedCidade.toUpperCase() === r.cidadeDestaque.toUpperCase();

                return (
                  <tr
                    key={`${r.ctCodigo}-${r.cidadeDestaque || idx}`}
                    onClick={() => {
                      if (isSingleBaseMode && r.cidadeDestaque && onSelectCidade) {
                        onSelectCidade(isCitySelected ? null : r.cidadeDestaque);
                      } else if (!isSingleBaseMode && onSelectBase) {
                        onSelectBase(r.ctCodigo);
                      }
                    }}
                    className={`group transition-colors cursor-pointer ${
                      isCitySelected
                        ? 'bg-primary/10 dark:bg-primary/15'
                        : 'hover:bg-light-surface-hover/80 dark:hover:bg-surface-hover/70'
                    }`}
                  >
                    <td className="py-2.5 px-4 sticky left-0 z-10 bg-light-surface dark:bg-surface group-hover:bg-light-surface-hover dark:group-hover:bg-surface-hover transition-colors max-w-[260px]">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          {isSingleBaseMode ? (
                            <MapPin size={13} className="text-primary shrink-0" />
                          ) : (
                            <Building2 size={13} className="text-primary shrink-0" />
                          )}
                          <div className="min-w-0">
                            <p className="font-bold text-light-text-main dark:text-text-main truncate">
                              {isSingleBaseMode
                                ? toTitleCase(r.cidadeDestaque || 'Não Informada')
                                : toTitleCase(r.nomeBase)}
                            </p>
                            <div className="flex items-center gap-1.5 mt-0.5">
                              <span className="text-[10px] font-mono text-light-text-muted dark:text-text-muted">
                                {r.ctCodigo}
                              </span>
                              {r.torreLabel && (
                                <span className="text-[9px] font-bold px-1.5 py-0.2 rounded-full bg-primary/10 text-primary border border-primary/25 truncate max-w-[140px]">
                                  {r.torreLabel}
                                </span>
                              )}
                            </div>
                          </div>
                        </div>
                        <ArrowUpRight
                          size={13}
                          className="opacity-0 group-hover:opacity-100 text-primary shrink-0 transition-opacity"
                        />
                      </div>
                    </td>

                    <td className="py-2.5 px-2.5 text-right font-semibold text-light-text-main dark:text-text-main">
                      {r.dentro.toLocaleString('pt-BR')}
                    </td>
                    <td className="py-2.5 px-2.5 text-right font-bold text-rose-500">
                      {r.fora > 0 ? r.fora.toLocaleString('pt-BR') : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right font-extrabold text-light-text-main dark:text-text-main">
                      {r.total.toLocaleString('pt-BR')}
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span
                        className={`inline-block min-w-[66px] px-2 py-0.5 rounded-full text-[11px] font-extrabold border ${getSlaBadgeClasses(
                          r.slaPct
                        )}`}
                      >
                        {fmtPct(r.slaPct)}
                      </span>
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-light-text-secondary dark:text-text-muted">
                      {r.qtdePp > 0 ? r.qtdePp.toLocaleString('pt-BR') : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-light-text-muted dark:text-text-muted">
                      {r.qtdePp > 0 ? fmtPct(r.pctPp) : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right font-semibold text-rose-500">
                      {r.qtdePerformance > 0 ? r.qtdePerformance.toLocaleString('pt-BR') : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-rose-500">
                      {r.qtdePerformance > 0 ? fmtPct(r.pctPerformance) : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-light-text-secondary dark:text-text-muted">
                      {r.qtdeTransferencia > 0 ? r.qtdeTransferencia.toLocaleString('pt-BR') : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-light-text-muted dark:text-text-muted">
                      {r.qtdeTransferencia > 0 ? fmtPct(r.pctTransferencia) : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-light-text-secondary dark:text-text-muted">
                      {r.qtdePpPagoBackup > 0 ? r.qtdePpPagoBackup.toLocaleString('pt-BR') : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-right text-light-text-muted dark:text-text-muted">
                      {r.qtdePpPagoBackup > 0 ? fmtPct(r.pctPpPagoBackup) : '—'}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
          {rows.length > 0 && (
            <tfoot>
              <tr className="bg-light-surface-elevated dark:bg-surface-elevated border-t-2 border-light-borderStrong dark:border-border text-xs font-extrabold tabular-nums text-light-text-main dark:text-text-main">
                <td className="py-3 px-4 sticky left-0 z-10 bg-light-surface-elevated dark:bg-surface-elevated uppercase tracking-wider text-[11px]">
                  Total Geral
                </td>
                <td className="py-3 px-2.5 text-right">{total.dentro.toLocaleString('pt-BR')}</td>
                <td className="py-3 px-2.5 text-right text-rose-500">
                  {total.fora.toLocaleString('pt-BR')}
                </td>
                <td className="py-3 px-2.5 text-right">{total.total.toLocaleString('pt-BR')}</td>
                <td className="py-3 px-3 text-center">
                  <span
                    className={`inline-block min-w-[66px] px-2 py-0.5 rounded-full text-[11px] font-extrabold border ${getSlaBadgeClasses(
                      total.slaPct
                    )}`}
                  >
                    {fmtPct(total.slaPct)}
                  </span>
                </td>
                <td className="py-3 px-2.5 text-right">{total.qtdePp.toLocaleString('pt-BR')}</td>
                <td className="py-3 px-2.5 text-right">{fmtPct(total.pctPp)}</td>
                <td className="py-3 px-2.5 text-right text-rose-500">
                  {total.qtdePerformance.toLocaleString('pt-BR')}
                </td>
                <td className="py-3 px-2.5 text-right text-rose-500">
                  {fmtPct(total.pctPerformance)}
                </td>
                <td className="py-3 px-2.5 text-right">
                  {total.qtdeTransferencia.toLocaleString('pt-BR')}
                </td>
                <td className="py-3 px-2.5 text-right">{fmtPct(total.pctTransferencia)}</td>
                <td className="py-3 px-2.5 text-right">
                  {total.qtdePpPagoBackup.toLocaleString('pt-BR')}
                </td>
                <td className="py-3 px-3 text-right">{fmtPct(total.pctPpPagoBackup)}</td>
              </tr>
            </tfoot>
          )}
        </table>
      </div>
    </BentoCard>
  );
};
