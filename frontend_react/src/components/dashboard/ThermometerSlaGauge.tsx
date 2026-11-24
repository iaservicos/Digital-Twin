import React, { useMemo } from 'react';
import { useThemeStore } from '../../store/themeStore';
import { THEME_COLORS } from '../../constants/theme';

export interface ThermometerSlaGaugeProps {
  value: number; // Ex: 93.97
  target?: number; // Padrão: 90.0
  max?: number; // Padrão: 100.0
  className?: string;
  height?: string | number;
  label?: string; // Ex: "Taxa da Operação" | "Taxa Individual"
}

export const ThermometerSlaGauge: React.FC<ThermometerSlaGaugeProps> = ({
  value,
  target = 90.0,
  max = 100.0,
  className = '',
  height,
  label = 'Taxa da Operação',
}) => {
  const { theme } = useThemeStore();
  const themeTokens = theme === 'light' ? THEME_COLORS.light : THEME_COLORS.dark;

  // Valor seguro clampado entre 0 e max
  const clampedValue = Math.max(0, Math.min(max, Number(value) || 0));
  const isTargetAchieved = clampedValue >= target;
  const isMaxAchieved = clampedValue >= max;

  // Geometria Integrada: Tubo Cilíndrico 3D + Porcentagem ao Lado (ViewBox 0 0 210 230)
  // Régua à esquerda (X de 10 a 48)
  // Tubo Cilíndrico centralizado em X = 75
  // Raio do cilindro: rx = 22, ry = 7.5 (largura total = 44px, X de 53 a 97)
  const centerX = 75;
  const rx = 22;
  const ry = 7.5;
  const xLeft = centerX - rx; // 53
  const xRight = centerX + rx; // 97
  const yTop = 30; // Topo do cilindro
  const yBase = 175; // Fundo do cilindro
  const tubeTravel = yBase - yTop; // 145px

  // Posição Y atual do menisco (superfície do líquido)
  const currentRatio = clampedValue / max;
  const yLiquid = yBase - currentRatio * tubeTravel;

  // Posição Y do bloco de porcentagem lateral clampado para não sair do card
  const yMarker = Math.max(30, Math.min(165, yLiquid));

  // Cores dinâmicas
  const colors = useMemo(() => {
    if (isMaxAchieved) {
      return {
        primary: '#10b981', // Esmeralda brilhante
        highlight: '#6ee7b7',
        light: '#a7f3d0',
        deep: '#047857',
        shadow: '#064e3b',
        glow: 'rgba(16, 185, 129, 0.65)'
      };
    }
    if (isTargetAchieved) {
      // Ciano / Esmeralda neon padrão da plataforma
      return {
        primary: themeTokens.primary || '#10b981',
        highlight: '#5eead4',
        light: '#99f6e4',
        deep: '#0f766e',
        shadow: '#134e4a',
        glow: 'rgba(20, 184, 166, 0.65)'
      };
    }
    // Abaixo da meta (Alerta/Crítico)
    return {
      primary: '#f43f5e',
      highlight: '#fda4af',
      light: '#fecdd3',
      deep: '#be123c',
      shadow: '#881337',
      glow: 'rgba(244, 63, 94, 0.65)'
    };
  }, [isMaxAchieved, isTargetAchieved, themeTokens]);

  // Identificadores de gradientes e filtros SVG
  const cylinderLiquidGradId = `tubeSideLiquidGrad_${theme}`;
  const cylinderLiquidCapGradId = `tubeSideLiquidCapGrad_${theme}`;
  const cylinderGlassGradId = `tubeSideGlassGrad_${theme}`;
  const cylinderRimGradId = `tubeSideRimGrad_${theme}`;
  const glowFilterId = `tubeSideGlow_${theme}`;
  const shadowFilterId = `tubeSideShadow_${theme}`;
  const liquidClipId = `tubeSideLiquidClip_${theme}`;

  return (
    <div
      className={`relative flex items-center justify-center select-none w-full ${height === undefined ? 'h-[12rem] xl:h-[12.5rem] 2xl:h-[15.5rem]' : ''} ${className}`}
      style={height !== undefined ? { height: typeof height === 'number' ? `${height}px` : height } : undefined}
    >
      <svg
        viewBox="0 0 230 230"
        className="h-full w-auto max-w-full overflow-visible drop-shadow-md"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          {/* Sombra de Oclusão do Tubo no Chão */}
          <filter id={shadowFilterId} x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur in="SourceGraphic" stdDeviation="4.5" />
          </filter>

          {/* Filtro Neon com Glow Cilíndrico */}
          <filter id={glowFilterId} x="-30%" y="-30%" width="160%" height="160%">
            <feDropShadow dx="0" dy="0" stdDeviation="4.0" floodColor={colors.primary} floodOpacity="0.75" />
            <feDropShadow dx="0" dy="0" stdDeviation="1.5" floodColor="#ffffff" floodOpacity="0.45" />
          </filter>

          {/* 1. Gradiente Cilíndrico do Líquido 3D */}
          <linearGradient id={cylinderLiquidGradId} x1={xLeft} y1="0" x2={xRight} y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={colors.deep} stopOpacity="0.95" />
            <stop offset="22%" stopColor={colors.highlight} stopOpacity="1" />
            <stop offset="50%" stopColor={colors.primary} stopOpacity="0.95" />
            <stop offset="85%" stopColor={colors.deep} stopOpacity="0.95" />
            <stop offset="100%" stopColor={colors.shadow} stopOpacity="0.95" />
          </linearGradient>

          {/* 2. Gradiente do Menisco Superior do Líquido (Elipse 3D) */}
          <radialGradient id={cylinderLiquidCapGradId} cx="45%" cy="40%" r="60%">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.95" />
            <stop offset="35%" stopColor={colors.light} stopOpacity="0.95" />
            <stop offset="80%" stopColor={colors.primary} stopOpacity="1" />
            <stop offset="100%" stopColor={colors.deep} stopOpacity="1" />
          </radialGradient>

          {/* 3. Gradiente do Corpo de Vidro Cilíndrico Translúcido */}
          <linearGradient id={cylinderGlassGradId} x1={xLeft} y1="0" x2={xRight} y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={theme === 'dark' ? '#0f172a' : '#e2e8f0'} stopOpacity="0.5" />
            <stop offset="18%" stopColor="#ffffff" stopOpacity={theme === 'dark' ? '0.25' : '0.45'} />
            <stop offset="50%" stopColor={colors.primary} stopOpacity="0.04" />
            <stop offset="85%" stopColor={colors.primary} stopOpacity="0.08" />
            <stop offset="100%" stopColor="#000000" stopOpacity="0.45" />
          </linearGradient>

          {/* 4. Gradiente da Borda Superior do Tubo (Boca do Vidro) */}
          <linearGradient id={cylinderRimGradId} x1={xLeft} y1="20" x2={xRight} y2="40" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.8" />
            <stop offset="50%" stopColor={colors.primary} stopOpacity="0.5" />
            <stop offset="100%" stopColor="#ffffff" stopOpacity="0.3" />
          </linearGradient>

          {/* Máscara de Corte para as Bolhas no Líquido */}
          <clipPath id={liquidClipId}>
            <path
              d={`
                M ${xLeft} ${yLiquid}
                L ${xLeft} ${yBase}
                A ${rx} ${ry} 0 0 0 ${xRight} ${yBase}
                L ${xRight} ${yLiquid}
                Z
              `}
            />
          </clipPath>
        </defs>

        {/* ============================================================== */}
        {/* 1. SOMBRA DE CONTATO NO CHÃO                                   */}
        {/* ============================================================== */}
        <ellipse
          cx={centerX}
          cy={yBase + ry + 3}
          rx={rx + 6}
          ry={ry + 2}
          fill="#000000"
          opacity={theme === 'dark' ? '0.65' : '0.25'}
          filter={`url(#${shadowFilterId})`}
        />

        {/* ============================================================== */}
        {/* 2. RÉGUA E MARCADORES NUMÉRICOS (Lado Esquerdo)                */}
        {/* ============================================================== */}
        <g className="text-light-text-muted dark:text-text-muted select-none">
          {/* 100% */}
          <line x1="38" y1={yTop} x2="48" y2={yTop} stroke="currentColor" strokeWidth="1.5" strokeOpacity="0.75" />
          <text x="34" y={yTop + 2.5} textAnchor="end" fontSize="7.5" fontWeight="800" fill="currentColor" opacity="0.9">
            100%
          </text>

          {/* 75% */}
          <line x1="40" y1={yBase - 0.75 * tubeTravel} x2="48" y2={yBase - 0.75 * tubeTravel} stroke="currentColor" strokeWidth="1.2" strokeOpacity="0.6" />
          <text x="34" y={yBase - 0.75 * tubeTravel + 2.5} textAnchor="end" fontSize="7.2" fontWeight="700" fill="currentColor" opacity="0.75">
            75%
          </text>

          {/* 50% */}
          <line x1="40" y1={yBase - 0.5 * tubeTravel} x2="48" y2={yBase - 0.5 * tubeTravel} stroke="currentColor" strokeWidth="1.2" strokeOpacity="0.6" />
          <text x="34" y={yBase - 0.5 * tubeTravel + 2.5} textAnchor="end" fontSize="7.2" fontWeight="700" fill="currentColor" opacity="0.75">
            50%
          </text>

          {/* 25% */}
          <line x1="42" y1={yBase - 0.25 * tubeTravel} x2="48" y2={yBase - 0.25 * tubeTravel} stroke="currentColor" strokeWidth="1.0" strokeOpacity="0.5" />
          <text x="34" y={yBase - 0.25 * tubeTravel + 2.5} textAnchor="end" fontSize="6.8" fontWeight="600" fill="currentColor" opacity="0.65">
            25%
          </text>

          {/* 0% */}
          <line x1="38" y1={yBase} x2="48" y2={yBase} stroke="currentColor" strokeWidth="1.5" strokeOpacity="0.75" />
          <text x="34" y={yBase + 2.5} textAnchor="end" fontSize="7.5" fontWeight="800" fill="currentColor" opacity="0.9">
            0%
          </text>
        </g>

        {/* ============================================================== */}
        {/* 3. TUBO DE VIDRO CILÍNDRICO 3D (Corpo Translúcido)             */}
        {/* ============================================================== */}
        <path
          d={`
            M ${xLeft} ${yTop}
            L ${xLeft} ${yBase}
            A ${rx} ${ry} 0 0 0 ${xRight} ${yBase}
            L ${xRight} ${yTop}
            A ${rx} ${ry} 0 0 1 ${xLeft} ${yTop}
            Z
          `}
          fill={`url(#${cylinderGlassGradId})`}
          stroke={colors.primary}
          strokeOpacity="0.35"
          strokeWidth="1.2"
        />

        {/* ============================================================== */}
        {/* 4. COLUNA DE LÍQUIDO 3D COM MENISCO E MICROBOLHAS              */}
        {/* ============================================================== */}
        {clampedValue > 0 && (
          <g>
            {/* Corpo Cilíndrico do Líquido */}
            <path
              d={`
                M ${xLeft} ${yLiquid}
                L ${xLeft} ${yBase}
                A ${rx} ${ry} 0 0 0 ${xRight} ${yBase}
                L ${xRight} ${yLiquid}
                Z
              `}
              fill={`url(#${cylinderLiquidGradId})`}
              filter={`url(#${glowFilterId})`}
              className="transition-all duration-1000 ease-out"
            />

            {/* Base inferior arredondada com realce de luz */}
            <path
              d={`M ${xLeft} ${yBase} A ${rx} ${ry} 0 0 0 ${xRight} ${yBase}`}
              fill="none"
              stroke={colors.highlight}
              strokeWidth="1.2"
              strokeOpacity="0.6"
            />

            {/* Microbolhas ascendentes */}
            <g clipPath={`url(#${liquidClipId})`}>
              <circle cx={centerX - 6} cy={yBase} r="1.4" fill="#ffffff">
                <animate attributeName="cy" from={yBase} to={yLiquid + 3} dur="2.8s" repeatCount="indefinite" />
                <animate attributeName="opacity" values="0;0.7;0.7;0" keyTimes="0;0.2;0.8;1" dur="2.8s" repeatCount="indefinite" />
              </circle>
              <circle cx={centerX + 6} cy={yBase} r="1.2" fill="#ffffff">
                <animate attributeName="cy" from={yBase} to={yLiquid + 3} dur="3.4s" begin="0.8s" repeatCount="indefinite" />
                <animate attributeName="opacity" values="0;0.6;0.6;0" keyTimes="0;0.2;0.8;1" dur="3.4s" begin="0.8s" repeatCount="indefinite" />
              </circle>
              <circle cx={centerX + 1} cy={yBase} r="1.7" fill="#ffffff">
                <animate attributeName="cy" from={yBase} to={yLiquid + 3} dur="3.8s" begin="1.5s" repeatCount="indefinite" />
                <animate attributeName="opacity" values="0;0.8;0.8;0" keyTimes="0;0.15;0.85;1" dur="3.8s" begin="1.5s" repeatCount="indefinite" />
              </circle>
            </g>

            {/* Disco Superior do Líquido (Menisco 3D) */}
            <g className="transition-all duration-1000 ease-out">
              <ellipse
                cx={centerX}
                cy={yLiquid}
                rx={rx}
                ry={ry}
                fill={`url(#${cylinderLiquidCapGradId})`}
                stroke="#ffffff"
                strokeWidth="1.0"
                strokeOpacity="0.85"
                style={{ filter: `drop-shadow(0 0 4px ${colors.primary})` }}
              />
            </g>
          </g>
        )}

        {/* ============================================================== */}
        {/* 5. REFLEXOS ESPECULARES DO VIDRO (Cilindro e Boca Superior)    */}
        {/* ============================================================== */}
        {/* Brilho vertical contínuo na parede esquerda */}
        <line
          x1={xLeft + 4}
          y1={yTop + 7}
          x2={xLeft + 4}
          y2={yBase - 6}
          stroke="#ffffff"
          strokeWidth="1.4"
          strokeOpacity="0.45"
          strokeLinecap="round"
          pointerEvents="none"
        />

        {/* Reflexo secundário sutil na parede direita */}
        <line
          x1={xRight - 3}
          y1={yTop + 10}
          x2={xRight - 3}
          y2={yBase - 8}
          stroke="#ffffff"
          strokeWidth="0.9"
          strokeOpacity="0.18"
          strokeLinecap="round"
          pointerEvents="none"
        />

        {/* Boca Superior do Tubo (Abertura 3D com Espessura) */}
        {/* Borda Externa */}
        <ellipse
          cx={centerX}
          cy={yTop}
          rx={rx}
          ry={ry}
          stroke={`url(#${cylinderRimGradId})`}
          strokeWidth="1.5"
          fill="none"
          pointerEvents="none"
        />
        {/* Borda Interna (Espessura do Vidro) */}
        <ellipse
          cx={centerX}
          cy={yTop}
          rx={rx - 2.5}
          ry={ry - 1.2}
          stroke={colors.primary}
          strokeOpacity="0.4"
          strokeWidth="0.9"
          fill="none"
          pointerEvents="none"
        />
        {/* Arco de brilho frontal na boca do tubo */}
        <path
          d={`M ${xLeft} ${yTop} A ${rx} ${ry} 0 0 0 ${xRight} ${yTop}`}
          fill="none"
          stroke="#ffffff"
          strokeWidth="1.3"
          strokeOpacity="0.75"
          strokeLinecap="round"
          pointerEvents="none"
        />

        {/* ============================================================== */}
        {/* 6. NÚMEROS E RÓTULO AO LADO (Conectados Dinamicamente ao Nível)*/}
        {/* ============================================================== */}
        <g
          transform={`translate(0, ${yMarker})`}
          className="transition-all duration-1000 ease-out"
        >
          {/* Linha/Ponteiro conector neon ligando o menisco ao valor */}
          <line
            x1="105"
            y1={yLiquid - yMarker}
            x2="120"
            y2={yLiquid - yMarker}
            stroke={colors.primary}
            strokeWidth="1.8"
            strokeLinecap="round"
            style={{ filter: `drop-shadow(0 0 3px ${colors.primary})` }}
          />

          {/* Ponto focal iluminado exatamente na crista do menisco */}
          <circle
            cx="105"
            cy={yLiquid - yMarker}
            r="1.6"
            fill="#ffffff"
            style={{ filter: `drop-shadow(0 0 4px ${colors.primary})` }}
          />

          {/* Linha 1: Porcentagem Real Dinâmica em Destaque Ampliado (Ao Lado) */}
          <text
            x="125"
            y="5"
            fontSize="26"
            fontWeight="800"
            fill={colors.primary}
            letterSpacing="-0.3"
            style={{ filter: `drop-shadow(0 0 1px ${colors.glow})` }}
          >
            {clampedValue.toFixed(2)}%
          </text>

          {/* Linha 2: Rótulo Contextual (Taxa da Operação / Individual) */}
          <text
            x="125"
            y="20"
            fontSize="9"
            fontWeight="700"
            fill={theme === 'dark' ? '#94a3b8' : '#64748b'}
            letterSpacing="0.2"
          >
            {label}
          </text>
        </g>
      </svg>
    </div>
  );
};

export default ThermometerSlaGauge;
