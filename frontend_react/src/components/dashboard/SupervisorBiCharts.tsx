import React from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { TrendingUp, PackageX, Gauge } from 'lucide-react';
import { BentoCard } from '../ui/BentoCard';
import { useThemeStore } from '../../store/themeStore';

export interface SerieAcumuladaItem {
  dia: number;
  data: string;
  dentroDia: number;
  totalDia: number;
  dentroAcum: number | null;
  totalAcum: number | null;
  slaAcumulado: number | null;
}

export interface LocalidadePerdaItem {
  localidade: string;
  qtde: number;
  pct: number;
}

export interface PerdasLocalidadeResumo {
  total: number;
  itens: LocalidadePerdaItem[];
}

interface SupervisorBiChartsProps {
  serieAcumuladaDiaria: SerieAcumuladaItem[];
  perdasPorPp: PerdasLocalidadeResumo;
  perdasPorPerformance: PerdasLocalidadeResumo;
}

// Paleta Brilha+ sem roxo: Teal Positivo, Ardósia Grafite, Azul Ciano
const LOCALIDADE_COLORS: Record<string, string> = {
  'Capital': '#64748b',
  'Interior': '#5fa19e',
  'Região Metropolitana': '#0284c7',
};

function getLocalidadeColor(name: string, idx: number): string {
  if (LOCALIDADE_COLORS[name]) return LOCALIDADE_COLORS[name];
  const fallback = ['#5fa19e', '#64748b', '#0284c7', '#f59e0b'];
  return fallback[idx % fallback.length];
}

export const SupervisorBiCharts: React.FC<SupervisorBiChartsProps> = ({
  serieAcumuladaDiaria,
  perdasPorPp,
  perdasPorPerformance,
}) => {
  const { theme } = useThemeStore();
  const isDark = theme === 'dark';

  const gridStroke = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(15,23,42,0.08)';
  const axisTickColor = isDark ? '#94a3b8' : '#64748b';
  const lineStroke = isDark ? '#6ec4bf' : '#3d7c79';

  const formatPct = (v: number) => `${v.toFixed(2).replace('.', ',')}%`;

  const ultimoPontoValido = React.useMemo(() => {
    for (let i = serieAcumuladaDiaria.length - 1; i >= 0; i--) {
      if (serieAcumuladaDiaria[i]?.slaAcumulado !== null && serieAcumuladaDiaria[i]?.slaAcumulado !== undefined) {
        return serieAcumuladaDiaria[i];
      }
    }
    return null;
  }, [serieAcumuladaDiaria]);

  const renderDonutCard = (
    title: string,
    icon: React.ReactNode,
    resumo: PerdasLocalidadeResumo,
    accentLabel: string
  ) => {
    const itens = resumo?.itens || [];
    const total = resumo?.total || 0;

    return (
      <BentoCard className="p-4 sm:p-5 flex flex-col justify-between border border-light-borderStrong/80 dark:border-border">
        <div className="flex items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-xl bg-primary/15 text-primary flex items-center justify-center shrink-0">
              {icon}
            </div>
            <div>
              <h3 className="text-sm font-extrabold text-light-text-main dark:text-text-main tracking-tight">
                {title}
              </h3>
              <p className="text-[10px] text-light-text-muted dark:text-text-muted">
                Distribuição por {accentLabel}
              </p>
            </div>
          </div>
          <span className="text-xs font-extrabold px-2.5 py-0.5 rounded-full bg-light-background dark:bg-background border border-light-borderStrong dark:border-border tabular-nums">
            {total.toLocaleString('pt-BR')}
          </span>
        </div>

        {total === 0 || itens.length === 0 ? (
          <div className="h-[210px] flex items-center justify-center text-xs text-light-text-muted dark:text-text-muted">
            Sem perdas registradas neste período.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-12 items-center gap-3 min-h-[210px]">
            <div className="sm:col-span-6 h-[200px] relative">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={itens}
                    dataKey="qtde"
                    nameKey="localidade"
                    cx="50%"
                    cy="50%"
                    innerRadius={54}
                    outerRadius={78}
                    paddingAngle={3}
                    stroke={isDark ? '#1e293b' : '#ffffff'}
                    strokeWidth={2}
                  >
                    {itens.map((entry, idx) => (
                      <Cell
                        key={`cell-${entry.localidade}-${idx}`}
                        fill={getLocalidadeColor(entry.localidade, idx)}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(value: any, name: any) => [
                      `${value} (${formatPct(
                        total > 0 ? (Number(value) / total) * 100 : 0
                      )})`,
                      name,
                    ]}
                    contentStyle={{
                      backgroundColor: isDark ? '#0f172a' : '#ffffff',
                      borderColor: isDark ? '#334155' : '#e2e8f0',
                      borderRadius: '12px',
                      fontSize: '12px',
                      color: isDark ? '#f8fafc' : '#0f172a',
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                <span className="text-2xl font-black text-light-text-main dark:text-text-main tabular-nums leading-none">
                  {total}
                </span>
                <span className="text-[10px] font-semibold uppercase tracking-wider text-light-text-muted dark:text-text-muted mt-1">
                  Ocorrências
                </span>
              </div>
            </div>

            <div className="sm:col-span-6 space-y-2">
              {itens.map((item, idx) => (
                <div
                  key={item.localidade}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-light-background/70 dark:bg-background/60 border border-light-border/70 dark:border-border/70 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: getLocalidadeColor(item.localidade, idx) }}
                    />
                    <span className="font-semibold text-light-text-main dark:text-text-main truncate">
                      {item.localidade}
                    </span>
                  </div>
                  <div className="text-right tabular-nums shrink-0">
                    <span className="font-extrabold text-light-text-main dark:text-text-main">
                      {item.qtde}
                    </span>
                    <span className="text-[11px] text-light-text-muted dark:text-text-muted ml-1">
                      ({formatPct(item.pct)})
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </BentoCard>
    );
  };

  return (
    <div className="space-y-4">
      {/* Gráfico 1: Percentual Acumulado por Dia (Full Width) */}
      <BentoCard className="p-4 sm:p-5 border border-light-borderStrong/80 dark:border-border">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-primary/15 text-primary flex items-center justify-center shrink-0">
              <TrendingUp size={16} />
            </div>
            <div>
              <h3 className="text-sm font-extrabold text-light-text-main dark:text-text-main tracking-tight">
                Percentual Acumulado por Dia
              </h3>
              <p className="text-[11px] text-light-text-muted dark:text-text-muted">
                Evolução cumulativa de atingimento de SLA ao longo dos dias do período
              </p>
            </div>
          </div>
          {ultimoPontoValido && ultimoPontoValido.slaAcumulado !== null && (
            <span className="px-2.5 py-1 rounded-full bg-primary/15 text-primary border border-primary/30 text-xs font-extrabold tabular-nums">
              Atual (Dia {ultimoPontoValido.dia}): {formatPct(ultimoPontoValido.slaAcumulado)}
            </span>
          )}
        </div>

        {serieAcumuladaDiaria.length === 0 || !ultimoPontoValido ? (
          <div className="h-[220px] flex items-center justify-center text-xs text-light-text-muted dark:text-text-muted">
            Sem dados diários disponíveis para plotagem neste período.
          </div>
        ) : (
          <div className="h-[240px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={serieAcumuladaDiaria}
                margin={{ top: 14, right: 18, left: 0, bottom: 6 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
                <XAxis
                  dataKey="dia"
                  interval={0}
                  tick={{ fill: axisTickColor, fontSize: 10, fontWeight: 600 }}
                  axisLine={{ stroke: gridStroke }}
                  tickLine={false}
                />
                <YAxis
                  domain={['auto', 100]}
                  tickFormatter={(v) => `${v}%`}
                  tick={{ fill: axisTickColor, fontSize: 11, fontWeight: 600 }}
                  axisLine={false}
                  tickLine={false}
                  width={44}
                />
                <Tooltip
                  labelFormatter={(_, payload) => {
                    const p = payload?.[0]?.payload as SerieAcumuladaItem | undefined;
                    return p ? `Dia ${p.dia} (${p.data})` : '';
                  }}
                  formatter={(value: any, _, props) => {
                    const p = props?.payload as SerieAcumuladaItem | undefined;
                    if (value === null || value === undefined || p?.slaAcumulado === null) {
                      return ['Sem movimento registrado', 'SLA Acumulado'];
                    }
                    return [
                      `${formatPct(Number(value))} (${p?.dentroAcum}/${p?.totalAcum} acum. | dia: ${p?.dentroDia}/${p?.totalDia})`,
                      'SLA Acumulado',
                    ];
                  }}
                  contentStyle={{
                    backgroundColor: isDark ? '#0f172a' : '#ffffff',
                    borderColor: isDark ? '#334155' : '#e2e8f0',
                    borderRadius: '12px',
                    fontSize: '12px',
                    color: isDark ? '#f8fafc' : '#0f172a',
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="slaAcumulado"
                  connectNulls={false}
                  stroke={lineStroke}
                  strokeWidth={3}
                  strokeDasharray="6 4"
                  dot={{ r: 3.5, fill: lineStroke, strokeWidth: 0 }}
                  activeDot={{ r: 6, fill: lineStroke, stroke: '#ffffff', strokeWidth: 2 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </BentoCard>

      {/* Gráficos 2 & 3: Donuts de Perdas SLA por Pedido de Peça & Performance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {renderDonutCard(
          'Perdas SLA por Pedido de Peça',
          <PackageX size={15} />,
          perdasPorPp,
          'Localidade'
        )}
        {renderDonutCard(
          'Perdas SLA por Performance',
          <Gauge size={15} />,
          perdasPorPerformance,
          'Localidade'
        )}
      </div>
    </div>
  );
};
