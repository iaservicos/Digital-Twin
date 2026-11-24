import React from 'react';
import { BentoCard } from '../../ui/BentoCard';
import { GraduationCap, Sparkles } from 'lucide-react';

export interface TreinamentosCardProps {
  className?: string;
  onOpenTreinamentos?: () => void;
}

export const TreinamentosCard: React.FC<TreinamentosCardProps> = ({
  className = '',
  onOpenTreinamentos
}) => {
  return (
    <BentoCard
      hoverable
      className={`min-h-auto sm:min-h-[18.5rem] xl:min-h-[19.25rem] 2xl:min-h-[24rem] flex flex-col justify-between ${className}`}
      title="Módulo Educacional e Capacitação Técnica"
    >
      {/* Cabeçalho Padronizado */}
      <div className="flex items-center justify-between gap-1.5 flex-wrap 2xl:flex-nowrap">
        <div className="flex items-center gap-[0.375rem] flex-wrap">
          <div className="inline-flex items-center px-[0.625rem] py-[0.1875rem] rounded-full bg-light-surface-elevated/90 dark:bg-surface-elevated/80 border border-light-border dark:border-white/10 text-[0.6875rem] sm:text-[0.75rem] font-bold text-light-text-main dark:text-text-main shadow-xs">
            Treinamentos
          </div>
          <div className="inline-flex items-center gap-[0.25rem] px-[0.5rem] py-[0.1875rem] rounded-full bg-primary/10 border border-primary/25 text-primary text-[0.6875rem] sm:text-[0.75rem] font-black shadow-xs">
            <Sparkles size={11} />
            <span>Módulo Educacional</span>
          </div>
        </div>

        <div className="w-[1.75rem] h-[1.75rem] sm:w-[2rem] sm:h-[2rem] rounded-full bg-light-surface-elevated dark:bg-surface-elevated text-light-text-muted dark:text-text-muted flex items-center justify-center border border-light-border dark:border-border shrink-0">
          <GraduationCap size={15} />
        </div>
      </div>

      {/* Centro: Mensagem Direcionada aos Técnicos */}
      <div className="flex flex-col items-center justify-center text-center my-auto px-3 2xl:px-[1rem] py-4 2xl:py-[1.5rem]">
        <div className="w-12 h-12 sm:w-14 sm:h-14 2xl:w-[4rem] 2xl:h-[4rem] rounded-[1.25rem] bg-primary/10 border border-primary/20 flex items-center justify-center text-primary shadow-glow-primary-sm mb-3 2xl:mb-[1rem] group-hover:scale-105 transition-transform duration-300">
          <GraduationCap size={28} className="text-primary" />
        </div>

        <h3 className="text-[1.05rem] xl:text-[1.125rem] 2xl:text-[1.375rem] font-black text-light-text-main dark:text-text-main tracking-tight leading-snug">
          Atualize seus Treinamentos
        </h3>
        <p className="text-[0.75rem] sm:text-[0.8125rem] text-light-text-muted dark:text-text-muted font-medium mt-[0.625rem] max-w-[18rem] sm:max-w-[20rem] leading-relaxed">
          Atenção técnicos: mantenham seus treinamentos e certificações em dia no portal de capacitação. Em breve teremos novidades!
        </p>
      </div>
    </BentoCard>
  );
};
