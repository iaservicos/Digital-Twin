import React from 'react';
import { cn } from '../../utils/cn';

export interface BentoCardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  hoverable?: boolean;
  clickable?: boolean;
  className?: string;
}

/**
 * Componente Primitivo de Card Bento (Padrão Oficial Brilha+).
 *
 * Consome o efeito glass centralizado diretamente do tailwind.config.js:
 *   - glass-bento → utilitário oficial (surfaceGlass, borderGlass, blur 16px)
 *   - rounded-bento → borderRadius.bento
 *   - p-6 → espaçamento interno padrão de cartões Bento
 *
 * Para calibrar a transparência, cor do vidro ou intensidade do blur,
 * edite APENAS as variáveis surfaceGlass e borderGlass no tailwind.config.js.
 */
export const BentoCard = React.forwardRef<HTMLDivElement, BentoCardProps>(({
  children,
  hoverable = true,
  clickable,
  className,
  ...props
}, ref) => {
  const isClickable = clickable !== undefined ? clickable : Boolean(props.onClick);

  return (
    <div
      ref={ref}
      className={cn(
        // Efeito Glassmorphism oficial centralizado no tailwind.config.js
        "glass-bento border",
        // Arredondamento padrão
        "rounded-bento",
        // Espaçamento interno padrão
        "p-[1.125rem] sm:p-5 2xl:p-6",
        // Transições e comportamento de hover
        "transition-all duration-300",
        hoverable && "hover:border-primary/40 hover:shadow-card-hover",
        // Indicador de clique
        isClickable ? "cursor-pointer" : "cursor-default",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
});

BentoCard.displayName = 'BentoCard';

export default BentoCard;
