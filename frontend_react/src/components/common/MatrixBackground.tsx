import React, { useEffect, useRef } from 'react';
import { themeColors, hexToRgba } from '../../../tailwind.config.js';
import { useThemeStore } from '../../store/themeStore';
import { isChristmasSeason } from '../../utils/brandLogo';
import { createChristmasRainController } from './christmasRainCanvas';

interface MatrixBackgroundProps {
  /** Opacidade global da camada de animação (padrão: 0.4 conforme diretriz) */
  opacity?: number;
  /** Tamanho base da fonte/elementos dos caracteres (pequeno e elegante) */
  fontSize?: number;
  /** Modo visual: 'auto' ativa chuva natalina em dezembro e Matrix padrão nos demais meses */
  variant?: 'auto' | 'matrix' | 'christmas';
  /** Quando true, adapta fundo e partículas ao tema ativo (Claro Stone vs Escuro Cyber) */
  respectTheme?: boolean;
}

/**
 * Componente MatrixBackground
 * Renderiza em tempo real o plano de fundo dinâmico na GPU via HTML5 Canvas:
 * - Padrão (jan-nov): chuva cibernética Matrix Cyber Ciano Positivo preservada integralmente
 * - Edição de dezembro ('christmas'): Chuva Mista Natal + Cyber (flocos, árvores, estrelas, presentes e bits)
 * - Economia de recursos: pausa automática quando a aba está em segundo plano
 */
export default function MatrixBackground({
  opacity = 0.4,
  fontSize = 13,
  variant = 'auto',
  respectTheme = false,
}: MatrixBackgroundProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const { theme } = useThemeStore();
  const isLightTheme =
    respectTheme &&
    (theme === 'light' ||
      (theme === 'system' &&
        typeof window !== 'undefined' &&
        !window.matchMedia('(prefers-color-scheme: dark)').matches));
  const useChristmasMode = variant === 'christmas' || (variant === 'auto' && isChristmasSeason());

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d', { alpha: false });
    if (!ctx) return;

    let animationFrameId: number;
    let isTabVisible = true;
    let lastDrawTime = 0;
    const targetFps = 35; // 35 FPS proporciona queda suave e fluida com baixíssimo consumo de bateria
    const frameInterval = 1000 / targetFps;

    // Conjunto de caracteres tecnológicos: Binários, Katakana e operadores cibernéticos
    const CHARS = '01010101アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン0123456789ABCDEF+-*/<>=#$%&@';
    
    const primary = themeColors.dark.primary;
    const bgCanvas = isLightTheme ? themeColors.light.background : themeColors.dark.background;

    // Paleta de cores oficial do ecossistema Positivo / Brilha+ sincronizada com Tailwind
    const PALETTE = isLightTheme
      ? {
          bgFade: hexToRgba(bgCanvas, 0.14),
          headColor: '#2E6367',
          headGlow: 'transparent',
          trailBright: primary,
          trailMid: '#64748B',
          trailDark: '#94A3B8',
          trailDim: hexToRgba('#2E6367', 0.25),
        }
      : {
          bgFade: hexToRgba(bgCanvas, 0.085),
          headColor: '#FFFFFF',
          headGlow: primary,
          trailBright: primary,
          trailMid: themeColors.dark.primaryDark || primary,
          trailDark: themeColors.dark.border || '#262626',
          trailDim: hexToRgba(primary, 0.45),
        };

    let columns = 0;
    let drops: number[] = [];
    let dropSpeeds: number[] = [];

    const christmasRain = useChristmasMode
      ? createChristmasRainController({
          bgDark: bgCanvas,
          bgFade: hexToRgba(bgCanvas, isLightTheme ? 0.36 : 0.34),
          primary,
          primaryLight: isLightTheme ? '#2E6367' : (themeColors.dark.primaryLight || '#F8FAFC'),
          baseSize: Math.max(13, fontSize),
          isLightMode: isLightTheme,
        })
      : null;

    // Ajusta o tamanho e a nitidez do Canvas com suporte a Retina / Mobile DPR
    const resizeCanvas = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2); // Limita a 2x DPR para eficiência energética
      const width = window.innerWidth;
      const height = window.innerHeight;

      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      if (christmasRain) {
        christmasRain.resize(width, height);
      } else {
        // Tamanho pequeno calibrado: 12px no mobile e 13px no desktop
        const effectiveFontSize = width < 768 ? Math.max(11, fontSize - 1) : fontSize;
        columns = Math.floor(width / (effectiveFontSize * 0.9));
        drops = [];
        dropSpeeds = [];

        for (let i = 0; i < columns; i++) {
          // Distribui posições verticais iniciais aleatórias para queda contínua
          drops[i] = Math.floor(Math.random() * -80);
          dropSpeeds[i] = 0.75 + Math.random() * 0.55;
        }
      }

      // Preenche o fundo inicial de acordo com o tema ativo
      ctx.fillStyle = bgCanvas;
      ctx.fillRect(0, 0, width, height);
    };

    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);

    // Loop de renderização procedural
    const render = (currentTime: number) => {
      animationFrameId = requestAnimationFrame(render);

      if (!isTabVisible) return;

      const elapsed = currentTime - lastDrawTime;
      if (elapsed < frameInterval) return;
      lastDrawTime = currentTime - (elapsed % frameInterval);

      if (christmasRain) {
        christmasRain.renderFrame(ctx);
        return;
      }

      const width = window.innerWidth;
      const height = window.innerHeight;
      const effectiveFontSize = width < 768 ? Math.max(11, fontSize - 1) : fontSize;

      // Efeito de rastro luminoso persistente
      ctx.fillStyle = PALETTE.bgFade;
      ctx.fillRect(0, 0, width, height);

      ctx.font = `700 ${effectiveFontSize}px 'JetBrains Mono', 'Segoe UI', monospace`;

      for (let i = 0; i < drops.length; i++) {
        const char = CHARS[Math.floor(Math.random() * CHARS.length)];
        const x = i * (effectiveFontSize * 0.9);
        const y = drops[i] * effectiveFontSize;

        // Cabeça da gota
        ctx.shadowBlur = isLightTheme ? 0 : 8;
        ctx.shadowColor = PALETTE.headGlow;
        ctx.fillStyle = PALETTE.headColor;
        ctx.fillText(char, x, y);

        // Rastro com gradiente ciano oficial do sistema
        const trailChar = CHARS[Math.floor(Math.random() * CHARS.length)];
        ctx.shadowBlur = isLightTheme ? 0 : 4;
        ctx.shadowColor = isLightTheme ? 'transparent' : PALETTE.trailBright;
        ctx.fillStyle = PALETTE.trailBright;
        ctx.fillText(trailChar, x, y - effectiveFontSize);

        ctx.shadowBlur = 0;
        ctx.fillStyle = PALETTE.trailMid;
        ctx.fillText(trailChar, x, y - effectiveFontSize * 2);

        ctx.fillStyle = PALETTE.trailDark;
        ctx.fillText(trailChar, x, y - effectiveFontSize * 3.2);

        ctx.fillStyle = PALETTE.trailDim;
        ctx.fillText(trailChar, x, y - effectiveFontSize * 4.5);

        // Reinicia a coluna quando ultrapassa a borda inferior com probabilidade orgânica
        if (y > height && Math.random() > 0.975) {
          drops[i] = 0;
        }

        drops[i] += dropSpeeds[i];
      }
    };

    animationFrameId = requestAnimationFrame(render);

    // Gerenciamento de economia de recursos ao alternar abas
    const handleVisibilityChange = () => {
      isTabVisible = document.visibilityState === 'visible';
    };
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      cancelAnimationFrame(animationFrameId);
      window.removeEventListener('resize', resizeCanvas);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [fontSize, useChristmasMode, isLightTheme]);

  return (
    <div
      aria-hidden="true"
      className={`fixed inset-0 w-full h-full pointer-events-none z-0 overflow-hidden ${
        respectTheme ? 'bg-light-background dark:bg-background' : 'bg-background'
      }`}
    >
      {/* Camada Canvas Matrix com opacidade calibrada a 40% */}
      <canvas
        ref={canvasRef}
        className="block w-full h-full"
        style={{ opacity }}
      />
    </div>
  );
}
