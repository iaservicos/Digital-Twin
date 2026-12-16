import React from 'react';
import {
  Award,
  Clock,
  Users,
  UserCheck,
  RefreshCw,
  AlertTriangle,
  Package,
  ClipboardCheck,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  XCircle,
  Layers,
} from 'lucide-react';
import {
  PRIZE_TIERS,
  SCORE_COMPOSITION_ITEMS,
  ELIGIBLE_PARTS_LIST,
  PERFORMANCE_LOSS_AVOID_ITEMS,
} from '../../constants/scoringRules';

export type RuleSlideIndex = 0 | 1 | 2 | 3 | 4 | 5;

export interface RuleSlideMeta {
  slideIndex: RuleSlideIndex;
  shortTitle: string;
  title: string;
  subtitle: string;
  badge: string;
  icon: React.ReactNode;
}

export const RULE_SLIDES_META: RuleSlideMeta[] = [
  {
    slideIndex: 0,
    shortTitle: 'Premiação',
    title: 'Suba de Nível e Brilhe Mais',
    subtitle: 'Seu desempenho vira recompensa mensal',
    badge: 'Tela 1 de 6 · Premiação',
    icon: <Award size={28} />,
  },
  {
    slideIndex: 1,
    shortTitle: 'Pontuação Total (100 pts)',
    title: 'Pontuação Total (100 pts)',
    subtitle: 'Como os 100 pontos são compostos',
    badge: 'Tela 2 de 6 · Pontuação · 100 pts',
    icon: <Layers size={28} />,
  },
  {
    slideIndex: 2,
    shortTitle: 'SLA',
    title: 'SLA',
    subtitle: 'O modo "coop" ativado',
    badge: 'Tela 3 de 6 · Equipe · Até 35 pts',
    icon: <Clock size={28} />,
  },
  {
    slideIndex: 3,
    shortTitle: 'Reincidência',
    title: 'Reincidência',
    subtitle: 'Seus pontos dependem de você e do seu time',
    badge: 'Tela 4 de 6 · Equipe + Individual · Até 30 pts',
    icon: <RefreshCw size={28} />,
  },
  {
    slideIndex: 4,
    shortTitle: 'Consumo de peças',
    title: 'Consumo de peças',
    subtitle: 'Aqui só depende de você!',
    badge: 'Tela 5 de 6 · Individual · Até 15 pts',
    icon: <Package size={28} />,
  },
  {
    slideIndex: 5,
    shortTitle: 'Perdas por performance',
    title: 'Perdas por falha de performance',
    subtitle: 'Excelência do início ao fim em equipe',
    badge: 'Tela 6 de 6 · Equipe · Até 20 pts',
    icon: <ClipboardCheck size={28} />,
  },
];

interface ScoringRulesSlidesProps {
  slideIndex: RuleSlideIndex;
  variant?: 'onboarding' | 'help';
  onBack?: () => void;
  onNext?: () => void;
  onSelectSlide?: (idx: RuleSlideIndex) => void;
  mainCardClass?: string;
  subCardClass?: string;
  primaryCtaClass?: string;
}

const DEFAULT_HELP_MAIN_CARD =
  'bg-light-surface-elevated/60 dark:bg-surface-elevated/60 border border-light-border dark:border-border rounded-2xl p-4 sm:p-5 relative';
const DEFAULT_HELP_SUB_CARD =
  'bg-light-surface dark:bg-white/5 border border-light-borderStrong dark:border-white/10 rounded-2xl';
const DEFAULT_PRIMARY_CTA =
  'bg-[#2E6367] hover:bg-[#245256] dark:bg-primary dark:hover:brightness-110 text-white dark:text-slate-950 font-bold active:scale-[0.98] transition-all shadow-md shadow-primary/20 cursor-pointer uppercase tracking-wider';

export const ScoringRulesSlides: React.FC<ScoringRulesSlidesProps> = ({
  slideIndex,
  variant = 'onboarding',
  onBack,
  onNext,
  onSelectSlide,
  mainCardClass = DEFAULT_HELP_MAIN_CARD,
  subCardClass = DEFAULT_HELP_SUB_CARD,
  primaryCtaClass = DEFAULT_PRIMARY_CTA,
}) => {
  const header = RULE_SLIDES_META[slideIndex];
  const isLastSlide = slideIndex === 5;
  const isHelpMode = variant === 'help';

  return (
    <div className={mainCardClass}>
      {/* Barra superior com voltar (no onboarding) e tag do indicador */}
      <div className={`flex flex-wrap items-center gap-2 ${isHelpMode ? 'justify-center mb-3' : 'justify-between mb-5'}`}>
        {!isHelpMode && onBack && (
          <button
            type="button"
            onClick={onBack}
            className="text-light-text-secondary dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main flex items-center gap-1 text-xs font-semibold cursor-pointer transition-colors"
          >
            <ChevronLeft size={16} /> Voltar
          </button>
        )}

        <span className="px-3 py-1 rounded-full text-[11px] font-bold bg-primary/15 text-[#2E6367] dark:text-primary border border-primary/25">
          {header.badge}
        </span>
      </div>

      {/* Cabeçalho visual da tela */}
      <div className={`flex flex-col items-center text-center ${isHelpMode ? 'mb-4' : 'mb-6'}`}>
        <div
          className={`rounded-2xl bg-primary/15 border border-primary/30 flex items-center justify-center text-[#2E6367] dark:text-primary shadow-inner ${
            isHelpMode ? 'w-11 h-11 mb-2' : 'w-14 h-14 mb-3'
          }`}
        >
          {header.icon}
        </div>
        <h2
          className={`font-black text-light-text-main dark:text-text-main leading-tight max-w-lg ${
            isHelpMode ? 'text-lg sm:text-xl' : 'text-xl sm:text-2xl'
          }`}
        >
          {header.title}
        </h2>
        <p
          className={`font-semibold text-[#2E6367] dark:text-primary mt-0.5 max-w-lg ${
            isHelpMode ? 'text-xs sm:text-sm' : 'text-sm sm:text-base mt-1'
          }`}
        >
          {header.subtitle}
        </p>
      </div>

      {/* =================================================================== */}
      {/* TELA 1: SUBA DE NÍVEL E BRILHE MAIS (SOMENTE PREMIAÇÃO)            */}
      {/* =================================================================== */}
      {slideIndex === 0 && (
        <div className={isHelpMode ? 'space-y-3.5 mb-4' : 'space-y-5 mb-7'}>
          <div className={`${subCardClass} p-4 max-w-md mx-auto`}>
            <p className="text-xs sm:text-sm font-bold text-light-text-main dark:text-text-main mb-2.5">
              No <span className="text-[#2E6367] dark:text-primary">Brilha+</span>, seu desempenho vira recompensa:
            </p>
            <ul className="space-y-1.5 text-xs sm:text-sm text-light-text-secondary dark:text-text-muted">
              <li className="flex items-center gap-2">
                <CheckCircle2 size={15} className="text-[#2E6367] dark:text-primary shrink-0" />
                <span>
                  Atinja <strong className="text-light-text-main dark:text-text-main">70 pts</strong> e leve{' '}
                  <strong className="text-light-text-main dark:text-text-main">R$ 100,00</strong>
                </span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 size={15} className="text-[#2E6367] dark:text-primary shrink-0" />
                <span>
                  Atinja <strong className="text-light-text-main dark:text-text-main">80 pts</strong> e ganhe{' '}
                  <strong className="text-light-text-main dark:text-text-main">R$ 200,00</strong>
                </span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 size={15} className="text-emerald-700 dark:text-emerald-400 shrink-0" />
                <span>
                  Supere os <strong className="text-light-text-main dark:text-text-main">90 pts</strong> e receba{' '}
                  <strong className="text-emerald-700 dark:text-emerald-400">R$ 300,00</strong>
                </span>
              </li>
            </ul>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {PRIZE_TIERS.map((tier, idx) => {
              const isTop = idx === PRIZE_TIERS.length - 1;
              return (
                <div
                  key={tier.id}
                  className={`${subCardClass} p-4 flex flex-col items-center text-center gap-1.5 ${
                    isTop ? 'border-emerald-600/40 dark:border-emerald-400/40 ring-1 ring-emerald-500/20' : ''
                  }`}
                >
                  <span
                    className={`text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full ${
                      isTop
                        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                        : 'bg-primary/15 text-[#2E6367] dark:text-primary'
                    }`}
                  >
                    {tier.label}
                  </span>
                  <div className="text-xl sm:text-2xl font-black text-light-text-main dark:text-text-main mt-1 whitespace-nowrap">
                    {tier.reward}
                  </div>
                  <div className="text-xs font-bold text-[#2E6367] dark:text-primary">
                    {tier.minPointsLabel}
                  </div>
                  <p className="text-[11px] text-light-text-secondary dark:text-text-muted leading-snug">
                    {tier.subtitle}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* TELA 2: COMPOSIÇÃO DOS 100 PONTOS                                    */}
      {/* =================================================================== */}
      {slideIndex === 1 && (
        <div className={isHelpMode ? 'space-y-3 mb-4' : 'space-y-4 mb-7'}>
          <div className={`${subCardClass} p-4 sm:p-5 space-y-3`}>
            <p className="text-xs sm:text-sm font-bold text-light-text-main dark:text-text-main">
              Os <span className="text-[#2E6367] dark:text-primary">100 pontos</span> são compostos por:
            </p>

            <ul className="divide-y divide-light-borderStrong/60 dark:divide-white/5">
              {SCORE_COMPOSITION_ITEMS.map((item) => (
                <li
                  key={item.label}
                  className="py-2.5 first:pt-1 last:pb-1 flex items-center justify-between gap-3 text-xs sm:text-sm"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#2E6367] dark:bg-primary shrink-0" />
                    <span className="font-semibold text-light-text-main dark:text-text-main">
                      {item.label}
                    </span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-primary/10 text-[#2E6367] dark:text-primary">
                      {item.scope}
                    </span>
                  </div>
                  <span className="font-black text-[#2E6367] dark:text-primary whitespace-nowrap">
                    {item.pointsLabel}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-600/30 dark:border-emerald-500/30 flex items-center justify-between gap-3 text-xs sm:text-sm">
            <span className="font-bold text-light-text-main dark:text-text-main">
              Total Máximo da Campanha
            </span>
            <span className="font-black text-emerald-700 dark:text-emerald-400 whitespace-nowrap">
              100 pts (Corte: 70 pts)
            </span>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* TELA 3: SLA — O MODO "COOP" ATIVADO                                  */}
      {/* =================================================================== */}
      {slideIndex === 2 && (
        <div className={isHelpMode ? 'space-y-3 mb-4' : 'space-y-4 mb-7'}>
          <div className={`${subCardClass} p-4 flex items-start gap-3`}>
            <div className="w-9 h-9 rounded-xl bg-primary/15 text-[#2E6367] dark:text-primary flex items-center justify-center shrink-0">
              <Users size={18} />
            </div>
            <p className="text-xs sm:text-sm text-light-text-secondary dark:text-text-muted leading-relaxed">
              <strong className="text-light-text-main dark:text-text-main">Aqui ninguém ganha sozinho!</strong>{' '}
              A base da sua premiação depende da força do time no cumprimento dos prazos de atendimento (SLA).
            </p>
          </div>

          <div className="space-y-2.5">
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-600/30 dark:border-emerald-500/30 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <CheckCircle2 size={18} className="text-emerald-700 dark:text-emerald-400 shrink-0" />
                <span className="text-xs sm:text-sm font-bold text-light-text-main dark:text-text-main">
                  SLA da Equipe em 100%
                </span>
              </div>
              <span className="px-2.5 py-1 rounded-lg bg-emerald-600/15 text-emerald-800 dark:text-emerald-300 font-black text-xs whitespace-nowrap">
                35 pontos
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-600/30 dark:border-amber-500/30 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <Clock size={18} className="text-amber-700 dark:text-amber-400 shrink-0" />
                <span className="text-xs sm:text-sm font-bold text-light-text-main dark:text-text-main">
                  SLA de 90% a 99,9%
                </span>
              </div>
              <span className="px-2.5 py-1 rounded-lg bg-amber-600/15 text-amber-800 dark:text-amber-300 font-black text-xs whitespace-nowrap">
                30 pontos
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-600/30 dark:border-rose-500/30 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <XCircle size={18} className="text-rose-700 dark:text-rose-400 shrink-0" />
                <span className="text-xs sm:text-sm font-bold text-light-text-main dark:text-text-main">
                  SLA abaixo de 90%
                </span>
              </div>
              <span className="px-2.5 py-1 rounded-lg bg-rose-600/15 text-rose-800 dark:text-rose-300 font-black text-xs whitespace-nowrap">
                Ninguém pontua (0 pts)
              </span>
            </div>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* TELA 4: REINCIDÊNCIA (EQUIPE + INDIVIDUAL = ATÉ 30 PTS)              */}
      {/* =================================================================== */}
      {slideIndex === 3 && (
        <div className={isHelpMode ? 'space-y-3 mb-4' : 'space-y-4 mb-7'}>
          <p className="text-xs sm:text-sm text-light-text-secondary dark:text-text-muted text-center max-w-lg mx-auto leading-relaxed">
            Siga o procedimento e evite que o equipamento volte a dar defeito em até 90 dias. Assim, você e sua equipe garantem seus pontos.{' '}
            <strong className="text-[#2E6367] dark:text-primary">Somente aqui é possível conquistar até 30 pts!</strong>
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {/* Bloco Equipe */}
            <div className={`${subCardClass} ${isHelpMode ? 'p-3.5 space-y-2' : 'p-4 space-y-2.5'}`}>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-black uppercase tracking-wider text-[#2E6367] dark:text-primary">
                  <Users size={15} /> Equipe
                </span>
                <span className="text-[11px] font-bold text-light-text-secondary dark:text-text-muted">
                  Até 15 pts
                </span>
              </div>
              <div className="space-y-1.5 text-xs">
                <div className="flex justify-between items-center py-1 border-b border-light-borderStrong/60 dark:border-white/5">
                  <span className="text-light-text-main dark:text-text-main font-medium">Até 7% de reincidência</span>
                  <span className="font-black text-emerald-700 dark:text-emerald-400">15 pts</span>
                </div>
                <div className="flex justify-between items-center py-1">
                  <span className="text-light-text-main dark:text-text-main font-medium">Acima de 7% até 10%</span>
                  <span className="font-black text-amber-700 dark:text-amber-400">10 pts</span>
                </div>
              </div>
            </div>

            {/* Bloco Individual */}
            <div className={`${subCardClass} ${isHelpMode ? 'p-3.5 space-y-2' : 'p-4 space-y-2.5'}`}>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-black uppercase tracking-wider text-[#2E6367] dark:text-primary">
                  <UserCheck size={15} /> Individual
                </span>
                <span className="text-[11px] font-bold text-light-text-secondary dark:text-text-muted">
                  Até 15 pts
                </span>
              </div>
              <div className="space-y-1.5 text-xs">
                <div className="flex justify-between items-center py-1 border-b border-light-borderStrong/60 dark:border-white/5">
                  <span className="text-light-text-main dark:text-text-main font-medium">Até 7% de reincidência</span>
                  <span className="font-black text-emerald-700 dark:text-emerald-400">15 pts</span>
                </div>
                <div className="flex justify-between items-center py-1">
                  <span className="text-light-text-main dark:text-text-main font-medium">Acima de 7% até 10%</span>
                  <span className="font-black text-amber-700 dark:text-amber-400">10 pts</span>
                </div>
              </div>
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-600/30 dark:border-rose-500/30 flex items-start gap-2.5">
            <AlertTriangle size={18} className="text-rose-700 dark:text-rose-400 shrink-0 mt-0.5" />
            <p className="text-xs text-rose-900 dark:text-rose-200 leading-relaxed">
              <strong>Atenção!</strong> Se você ou a equipe ficarem <strong>acima de 10%</strong>, não pontua!
            </p>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* TELA 5: CONSUMO DE PEÇAS INDIVIDUAL                                  */}
      {/* =================================================================== */}
      {slideIndex === 4 && (
        <div className={isHelpMode ? 'space-y-3 mb-4' : 'space-y-4 mb-7'}>
          <p className="text-xs sm:text-sm text-light-text-secondary dark:text-text-muted text-center max-w-lg mx-auto leading-relaxed">
            Seja o protagonista do seu atendimento e realize uma{' '}
            <strong className="text-light-text-main dark:text-text-main">análise completa e consciente</strong>. Quanto mais assertivo for o seu diagnóstico, menores as chances de falhar aqui. Garanta o uso adequado de peças — aqui, menos é mais!
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-600/30 dark:border-emerald-500/30 flex flex-col justify-between gap-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-800 dark:text-emerald-300">
                Como pontuar
              </span>
              <div className="text-sm font-black text-light-text-main dark:text-text-main">
                Consumo de peças ≤ 25%
              </div>
              <span className="text-xs font-bold text-emerald-700 dark:text-emerald-400">
                Garante 15 pontos
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-600/30 dark:border-rose-500/30 flex flex-col justify-between gap-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-rose-800 dark:text-rose-300">
                Cuidado!
              </span>
              <div className="text-sm font-black text-light-text-main dark:text-text-main">
                Uso acima de 25%
              </div>
              <span className="text-xs font-bold text-rose-700 dark:text-rose-400">
                Não pontua (0 pts)
              </span>
            </div>
          </div>

          <div className={`${subCardClass} ${isHelpMode ? 'p-3.5 space-y-1.5' : 'p-4 space-y-2'}`}>
            <div className="text-xs font-bold text-light-text-main dark:text-text-main">
              E quais peças entram na apuração?
            </div>
            <div className="flex flex-wrap gap-2">
              {ELIGIBLE_PARTS_LIST.map((part) => (
                <span
                  key={part}
                  className="px-3 py-1 rounded-lg text-xs font-bold bg-primary/15 text-[#2E6367] dark:text-primary border border-primary/25"
                >
                  {part}
                </span>
              ))}
            </div>
            <p className="text-[11px] text-light-text-secondary dark:text-text-muted">
              Válido apenas para atendimentos em desktops e notebooks.
            </p>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* TELA 6: PERDAS POR FALHA DE PERFORMANCE                              */}
      {/* =================================================================== */}
      {slideIndex === 5 && (
        <div className={isHelpMode ? 'space-y-3 mb-4' : 'space-y-4 mb-7'}>
          <p className="text-xs sm:text-sm text-light-text-secondary dark:text-text-muted text-center max-w-lg mx-auto leading-relaxed">
            É sempre importante buscar excelência no atendimento do início ao fim, encerrando os chamados corretamente e dentro do prazo (SLA).{' '}
            <strong className="text-light-text-main dark:text-text-main">Atenção: este também é um trabalho em equipe.</strong>
          </p>

          <div className={`${subCardClass} ${isHelpMode ? 'p-3.5 space-y-2' : 'p-4 space-y-2.5'}`}>
            <h3 className="text-xs font-black uppercase tracking-wider text-[#2E6367] dark:text-primary">
              O que evitar?
            </h3>
            <ul className="space-y-2">
              {PERFORMANCE_LOSS_AVOID_ITEMS.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2 text-xs text-light-text-secondary dark:text-text-muted leading-snug"
                >
                  <AlertTriangle size={14} className="text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-600/30 dark:border-emerald-500/30 text-center">
              <div className="text-xs font-bold text-light-text-main dark:text-text-main">Equipe ≤ 1%</div>
              <div className="text-sm font-black text-emerald-700 dark:text-emerald-400 mt-0.5">20 pontos</div>
            </div>
            <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-600/30 dark:border-amber-500/30 text-center">
              <div className="text-xs font-bold text-light-text-main dark:text-text-main">Acima de 1% até 2%</div>
              <div className="text-sm font-black text-amber-700 dark:text-amber-400 mt-0.5">15 pontos</div>
            </div>
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-600/30 dark:border-rose-500/30 text-center">
              <div className="text-xs font-bold text-light-text-main dark:text-text-main">Acima de 2%</div>
              <div className="text-sm font-black text-rose-700 dark:text-rose-400 mt-0.5">0 pontos</div>
            </div>
          </div>
        </div>
      )}

      {/* Navegação inferior */}
      {isHelpMode ? (
        <div className="flex items-center justify-between gap-3 pt-2 border-t border-light-border/70 dark:border-white/10">
          <button
            type="button"
            disabled={slideIndex === 0}
            onClick={() => onSelectSlide?.(Math.max(0, slideIndex - 1) as RuleSlideIndex)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-light-borderStrong dark:border-white/10 bg-light-surface dark:bg-surface text-light-text-main dark:text-text-main hover:border-primary transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ChevronLeft size={15} />
            <span>Anterior</span>
          </button>

          <span className="text-[11px] font-bold text-light-text-secondary dark:text-text-muted">
            {slideIndex + 1} de 6
          </span>

          <button
            type="button"
            disabled={isLastSlide}
            onClick={() => onSelectSlide?.(Math.min(5, slideIndex + 1) as RuleSlideIndex)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-light-borderStrong dark:border-white/10 bg-light-surface dark:bg-surface text-light-text-main dark:text-text-main hover:border-primary transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <span>Próximo</span>
            <ChevronRight size={15} />
          </button>
        </div>
      ) : (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={onNext}
            className={`w-full sm:w-auto px-8 py-3.5 rounded-xl text-sm flex items-center justify-center gap-2 ${primaryCtaClass}`}
          >
            <span>{isLastSlide ? 'Concluir Regras' : 'Próximo Passo'}</span>
            <ArrowRight size={18} />
          </button>
        </div>
      )}
    </div>
  );
};
