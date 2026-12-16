/**
 * Regras oficiais de pontuação e faixas de premiação do Programa Brilha+
 * Espelho fiel do motor em backend_python/services/calculo_pontuacao.py
 * e das 5 telas explicativas especificadas em wellcome01.excalidraw.
 */

export interface PrizeTier {
  id: string;
  label: string;
  minPointsLabel: string;
  reward: string;
  subtitle: string;
}

export interface KpiRuleSummary {
  id: 'sla' | 'reincidencia-equipe' | 'reincidencia-individual' | 'pecas' | 'perdas';
  title: string;
  scope: 'Equipe' | 'Individual';
  maxPoints: number;
  maxPointsLabel: string;
  targetSummary: string;
  description: string;
  badgeTone: 'emerald' | 'primary' | 'cyan' | 'amber';
}

export const PRIZE_TIERS: PrizeTier[] = [
  {
    id: 'bronze',
    label: '3º Nível',
    minPointsLabel: '70 a 79 pts',
    reward: 'R$ 100,00',
    subtitle: 'Nota de corte de elegibilidade',
  },
  {
    id: 'prata',
    label: '2º Nível',
    minPointsLabel: '80 a 89 pts',
    reward: 'R$ 200,00',
    subtitle: 'Desempenho consistente',
  },
  {
    id: 'ouro',
    label: '1º Nível',
    minPointsLabel: '90+ pts',
    reward: 'R$ 300,00',
    subtitle: 'Excelência operacional máxima',
  },
];

export const SCORE_COMPOSITION_ITEMS = [
  { label: 'SLA', scope: 'Equipe', pointsLabel: '35 pts' },
  { label: 'Reincidência (individual)', scope: 'Individual', pointsLabel: '15 pts' },
  { label: 'Reincidência (equipe)', scope: 'Equipe', pointsLabel: '15 pts' },
  { label: 'Consumo de peças', scope: 'Individual', pointsLabel: '15 pts' },
  { label: 'Perdas por performance', scope: 'Equipe', pointsLabel: '20 pts' },
] as const;

export const ELIGIBLE_PARTS_LIST = ['PLM (Placa-Mãe)', 'SSD', 'HD / HDD', 'Tela LCD'] as const;

export const PERFORMANCE_LOSS_AVOID_ITEMS = [
  'Evite realizar pedidos de peça quando já houver peça em estoque ou com outro técnico.',
  'Valide sempre as datas e os horários de fechamento do chamado.',
  'Alinhe previamente com seu dispatcher ou supervisor possíveis alterações de roteiro ou uso de peças.',
  'Encerre o chamado com a informação mais assertiva possível, preenchendo sempre o checklist e garantindo a classificação correta.',
] as const;

export const OFFICIAL_KPI_RULES: KpiRuleSummary[] = [
  {
    id: 'sla',
    title: 'SLA da Equipe (Modo Co-op)',
    scope: 'Equipe',
    maxPoints: 35,
    maxPointsLabel: '35,0 pts',
    targetSummary: '100% → 35 pts · 90% a 99,9% → 30 pts · < 90% → 0 pts',
    description:
      'Indicador coletivo que sustenta a premiação do time. SLA em 100% garante 35 pts; entre 90% e 99,9% garante 30 pts; abaixo de 90% ninguém pontua neste indicador (impossibilitando atingir os 70 pts mínimos).',
    badgeTone: 'emerald',
  },
  {
    id: 'perdas',
    title: 'Perdas por Falha de Performance',
    scope: 'Equipe',
    maxPoints: 20,
    maxPointsLabel: '20,0 pts',
    targetSummary: '≤ 1% → 20 pts · > 1% até 2% → 15 pts · > 2% → 0 pts',
    description:
      'Trabalho em equipe focado em checklist completo, classificação correta, validação de horários de fechamento e alinhamento prévio de peças/roteiro com dispatcher ou supervisor.',
    badgeTone: 'cyan',
  },
  {
    id: 'reincidencia-equipe',
    title: 'Reincidência da Equipe',
    scope: 'Equipe',
    maxPoints: 15,
    maxPointsLabel: '15,0 pts',
    targetSummary: '≤ 7% → 15 pts · > 7% até 10% → 10 pts · > 10% → 0 pts',
    description:
      'Média de chamados reabertos no mesmo equipamento em até 90 dias na base operacional do técnico. Acima de 10% não pontua.',
    badgeTone: 'primary',
  },
  {
    id: 'reincidencia-individual',
    title: 'Reincidência Individual',
    scope: 'Individual',
    maxPoints: 15,
    maxPointsLabel: '15,0 pts',
    targetSummary: '≤ 7% → 15 pts · > 7% até 10% → 10 pts · > 10% → 0 pts',
    description:
      'Taxa de retorno do equipamento em até 90 dias após o atendimento do técnico. Somando Equipe + Individual, este pilar vale até 30 pts no total.',
    badgeTone: 'primary',
  },
  {
    id: 'pecas',
    title: 'Consumo de Peças (Individual)',
    scope: 'Individual',
    maxPoints: 15,
    maxPointsLabel: '15,0 pts',
    targetSummary: '≤ 25% → 15 pts · > 25% → 0 pts',
    description:
      'Diagnóstico assertivo em notebooks e desktops. Considera somente peças de PLM, SSD, HD/HDD e Tela LCD aplicadas sobre o total de atendimentos.',
    badgeTone: 'amber',
  },
];
