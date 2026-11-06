import React from 'react';
import { 
  X, 
  ArrowRight, 
  ArrowLeft, 
  CheckCircle2, 
  Sparkles, 
  Compass, 
  Award, 
  Activity, 
  Bell, 
  HelpCircle 
} from 'lucide-react';
import { useAlertStore } from '../../store/alertStore';

export const GuidedTour: React.FC = () => {
  const { isTourActive, tourStep, nextTourStep, prevTourStep, endTour } = useAlertStore();

  if (!isTourActive) return null;

  const steps = [
    {
      step: 1,
      title: 'Pontuação Oficial & Elegibilidade',
      desc: 'Este é o coração do seu Cockpit. Aqui você acompanha seu total de pontos acumulados (até 100 pts) e a nota de corte para premiação (mínimo de 70,0 pts).',
      icon: <Award size={20} className="text-emerald-500" />
    },
    {
      step: 2,
      title: 'SLA da Operação & Tubo Cilíndrico 3D',
      desc: 'O SLA mede a pontualidade dos atendimentos. O nível mínimo exigido é de 90.0% como gatilho eliminatório. Acompanhe o fluido em tempo real no novo instrumento 3D.',
      icon: <Activity size={20} className="text-cyan-500" />
    },
    {
      step: 3,
      title: 'Reincidências & Perdas de Peças',
      desc: 'Alterne facilmente entre a sua visão Individual e a visão da sua Equipe. A qualidade nos primeiros 30 dias e a devolução de peças em até 72h garantem pontuação máxima.',
      icon: <Sparkles size={20} className="text-amber-500" />
    },
    {
      step: 4,
      title: 'Central de Alertas & Mensageria',
      desc: 'O sino no topo agora recebe comunicados oficiais e avisos operacionais do seu supervisor e da coordenação, além de alertas automáticos quando seus indicadores mudarem.',
      icon: <Bell size={20} className="text-primary" />
    },
    {
      step: 5,
      title: 'Centro de Ajuda & Fale Conosco',
      desc: 'Ficou com alguma dúvida sobre uma nota ou quer contestar um chamado? Abra a Central de Ajuda para falar diretamente com o supervisor ou suporte técnico!',
      icon: <HelpCircle size={20} className="text-emerald-400" />
    }
  ];

  const currentStepData = steps[tourStep - 1] || steps[0];

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in select-none">
      <div 
        className="w-full max-w-md rounded-2xl bg-light-surface dark:bg-surface border-2 border-primary/40 shadow-2xl overflow-hidden p-6 relative flex flex-col space-y-4"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Botão de Fechar no Topo */}
        <button
          type="button"
          onClick={endTour}
          className="absolute top-4 right-4 w-7 h-7 rounded-full flex items-center justify-center text-light-text-muted dark:text-text-muted hover:text-light-text-main dark:hover:text-text-main hover:bg-light-surface-elevated dark:hover:bg-surface-elevated transition-colors cursor-pointer"
          title="Pular tour"
        >
          <X size={16} />
        </button>

        {/* Cabeçalho do Card */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary/15 text-primary flex items-center justify-center shrink-0">
            {currentStepData.icon}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full bg-primary/20 text-primary border border-primary/30">
                Acesso Guiado • Passo {tourStep} de {steps.length}
              </span>
            </div>
            <h3 className="text-sm sm:text-base font-black text-light-text-main dark:text-text-main mt-1">
              {currentStepData.title}
            </h3>
          </div>
        </div>

        {/* Conteúdo Explicativo */}
        <p className="text-xs sm:text-sm text-light-text-secondary dark:text-text-secondary leading-relaxed">
          {currentStepData.desc}
        </p>

        {/* Indicadores de Passos (Dots) */}
        <div className="flex items-center justify-center gap-1.5 pt-2">
          {steps.map((s) => (
            <span
              key={s.step}
              className={`h-1.5 rounded-full transition-all ${
                s.step === tourStep
                  ? 'w-6 bg-primary shadow-glow-primary-sm'
                  : s.step < tourStep
                  ? 'w-2 bg-primary/50'
                  : 'w-2 bg-light-border dark:bg-border'
              }`}
            />
          ))}
        </div>

        {/* Rodapé com Botões de Navegação */}
        <div className="pt-2 border-t border-light-border dark:border-border flex items-center justify-between">
          <button
            type="button"
            onClick={endTour}
            className="text-xs font-semibold text-light-text-muted dark:text-text-muted hover:underline cursor-pointer"
          >
            Pular Tour
          </button>

          <div className="flex items-center gap-2">
            {tourStep > 1 && (
              <button
                type="button"
                onClick={prevTourStep}
                className="px-3 py-1.5 rounded-xl border border-light-border dark:border-border text-xs font-bold text-light-text-main dark:text-text-main hover:bg-light-surface-elevated dark:hover:bg-surface-elevated flex items-center gap-1 transition-all cursor-pointer"
              >
                <ArrowLeft size={13} />
                <span>Voltar</span>
              </button>
            )}

            <button
              type="button"
              onClick={nextTourStep}
              className="px-4 py-1.5 rounded-xl text-xs font-bold bg-primary text-background hover:opacity-90 flex items-center gap-1.5 transition-all cursor-pointer shadow-xs"
            >
              <span>{tourStep === steps.length ? 'Concluir' : 'Próximo'}</span>
              {tourStep === steps.length ? <CheckCircle2 size={13} /> : <ArrowRight size={13} />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default GuidedTour;

