export interface ChristmasRainConfig {
  bgDark: string;
  bgFade: string;
  primary: string;
  primaryLight: string;
  baseSize: number;
  speedMultiplier?: number;
  isLightMode?: boolean;
}

type ParticleKind = 'snow' | 'star' | 'tree' | 'gift' | 'ornament' | 'code';

interface Particle {
  kind: ParticleKind;
  x: number;
  y: number;
  vy: number;
  vxPhase: number;
  vxAmp: number;
  rot: number;
  vRot: number;
  scale: number;
  alpha: number;
  color: string;
  ribbon: string;
  glyph: string;
}

const PINE = '#10B981';
const PINE_BRIGHT = '#34D399';
const RED = '#F43F5E';
const GOLD = '#FBBF24';
const CYAN_GLOW = '#7DD3FC';

const LIGHT_PINE = '#047857';
const LIGHT_TEAL = '#2E6367';
const LIGHT_RED = '#E11D48';
const LIGHT_GOLD = '#B45309';
const LIGHT_SLATE = '#475569';

const KINDS: ParticleKind[] = ['snow', 'snow', 'snow', 'star', 'tree', 'gift', 'ornament', 'code'];

function drawSnowflake(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  rot: number,
  color: string
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.strokeStyle = color;
  ctx.lineWidth = Math.max(1.1, r * 0.16);
  ctx.lineCap = 'round';
  for (let a = 0; a < 6; a++) {
    ctx.rotate(Math.PI / 3);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(0, -r);
    ctx.moveTo(0, -r * 0.55);
    ctx.lineTo(r * 0.28, -r * 0.8);
    ctx.moveTo(0, -r * 0.55);
    ctx.lineTo(-r * 0.28, -r * 0.8);
    ctx.stroke();
  }
  ctx.restore();
}

function drawTree(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  rot: number,
  color: string
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.fillStyle = color;
  const tiers: [number, number, number, number, number, number][] = [
    [-r * 0.55, -r * 0.15, r * 0.55, -r * 0.15, 0, -r * 0.95],
    [-r * 0.72, r * 0.35, r * 0.72, r * 0.35, 0, -r * 0.45],
    [-r * 0.88, r * 0.82, r * 0.88, r * 0.82, 0, 0.05 * r],
  ];
  for (const [x1, y1, x2, y2, x3, y3] of tiers) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.lineTo(x3, y3);
    ctx.closePath();
    ctx.fill();
  }
  ctx.fillStyle = GOLD;
  ctx.fillRect(-r * 0.16, r * 0.82, r * 0.32, r * 0.26);
  ctx.restore();
}

function drawStar(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  rot: number,
  color: string
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.fillStyle = color;
  ctx.beginPath();
  for (let i = 0; i < 8; i++) {
    const rad = i % 2 === 0 ? r : r * 0.36;
    const ang = (i * Math.PI) / 4;
    const px = Math.cos(ang) * rad;
    const py = Math.sin(ang) * rad;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function drawGift(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  rot: number,
  boxColor: string,
  ribbonColor: string
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  const s = r * 1.35;
  ctx.fillStyle = boxColor;
  ctx.fillRect(-s / 2, -s / 2, s, s);
  ctx.fillStyle = ribbonColor;
  ctx.fillRect(-s * 0.12, -s / 2, s * 0.24, s);
  ctx.fillRect(-s / 2, -s * 0.12, s, s * 0.24);
  ctx.restore();
}

function drawOrnament(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  rot: number,
  color: string
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(0, r * 0.15, r * 0.72, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = GOLD;
  ctx.fillRect(-r * 0.22, -r * 0.78, r * 0.44, r * 0.25);
  ctx.restore();
}

function createParticle(
  kind: ParticleKind,
  width: number,
  height: number,
  randomY: boolean,
  primary: string,
  primaryLight: string,
  isLightMode = false
): Particle {
  const paletteMap: Record<ParticleKind, string[]> = isLightMode
    ? {
        snow: [LIGHT_TEAL, primary, LIGHT_SLATE],
        star: [LIGHT_GOLD, LIGHT_TEAL, primary],
        tree: [LIGHT_PINE, LIGHT_TEAL],
        gift: [LIGHT_RED, LIGHT_GOLD, LIGHT_PINE],
        ornament: [LIGHT_RED, LIGHT_GOLD, LIGHT_TEAL],
        code: [LIGHT_TEAL, primary, LIGHT_PINE],
      }
    : {
        snow: [primaryLight, CYAN_GLOW, '#FFFFFF'],
        star: [GOLD, primaryLight, CYAN_GLOW],
        tree: [PINE, PINE_BRIGHT],
        gift: [RED, GOLD, PINE],
        ornament: [RED, GOLD, CYAN_GLOW],
        code: [primary, CYAN_GLOW, PINE],
      };
  const palette = paletteMap[kind];
  const color = palette[Math.floor(Math.random() * palette.length)];
  const ribbon = isLightMode
    ? (color === LIGHT_GOLD ? LIGHT_RED : LIGHT_GOLD)
    : (color === GOLD ? RED : GOLD);

  return {
    kind,
    x: Math.random() * width,
    y: randomY ? Math.random() * height : -20 - Math.random() * 40,
    vy: (0.7 + Math.random() * 1.1) * (kind === 'snow' ? 0.9 : 1.0),
    vxPhase: Math.random() * Math.PI * 2,
    vxAmp: 0.25 + Math.random() * 0.45,
    rot: Math.random() * Math.PI * 2,
    vRot: (Math.random() - 0.5) * 0.025,
    scale: 0.55 + Math.random() * 0.65,
    alpha: isLightMode ? (0.45 + Math.random() * 0.35) : (0.55 + Math.random() * 0.45),
    color,
    ribbon,
    glyph: Math.random() > 0.35 ? (Math.random() > 0.5 ? '0' : '1') : '+',
  };
}

/**
 * Stateful controller for Option 1 ("Misto Natal + Cyber") seasonal background rain.
 */
export function createChristmasRainController(config: ChristmasRainConfig) {
  let width = 0;
  let height = 0;
  let particles: Particle[] = [];
  const speed = config.speedMultiplier ?? 1.0;
  const isLightMode = Boolean(config.isLightMode);

  const resize = (w: number, h: number) => {
    width = w;
    height = h;
    const count = Math.min(130, Math.max(55, Math.floor((w * h) / 11000)));
    particles = [];
    for (let i = 0; i < count; i++) {
      const kind = KINDS[i % KINDS.length];
      particles.push(createParticle(kind, width, height, true, config.primary, config.primaryLight, isLightMode));
    }
  };

  const renderFrame = (ctx: CanvasRenderingContext2D) => {
    const effectiveSize = width < 768 ? Math.max(12, config.baseSize - 1) : config.baseSize;

    ctx.fillStyle = config.bgFade;
    ctx.fillRect(0, 0, width, height);

    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      const r = effectiveSize * 0.58 * p.scale;

      p.y += p.vy * speed * (effectiveSize / 14);
      p.vxPhase += 0.025 * speed;
      p.x += Math.sin(p.vxPhase) * p.vxAmp;
      p.rot += p.vRot * speed;

      if (p.y > height + 30) {
        particles[i] = createParticle(p.kind, width, height, false, config.primary, config.primaryLight, isLightMode);
        continue;
      }
      if (p.x < -30) p.x = width + 20;
      if (p.x > width + 30) p.x = -20;

      ctx.save();
      ctx.globalAlpha = p.alpha;
      ctx.shadowBlur = isLightMode ? 0 : (p.kind === 'star' || p.kind === 'snow' ? 7 : 5);
      ctx.shadowColor = isLightMode ? 'transparent' : p.color;

      if (p.kind === 'snow') {
        drawSnowflake(ctx, p.x, p.y, r, p.rot, p.color);
      } else if (p.kind === 'tree') {
        drawTree(ctx, p.x, p.y, r, Math.sin(p.vxPhase) * 0.14, p.color);
      } else if (p.kind === 'star') {
        drawStar(ctx, p.x, p.y, r * 0.9, p.rot, p.color);
      } else if (p.kind === 'gift') {
        drawGift(ctx, p.x, p.y, r * 0.85, Math.sin(p.vxPhase) * 0.2, p.color, p.ribbon);
      } else if (p.kind === 'ornament') {
        drawOrnament(ctx, p.x, p.y, r * 0.85, Math.sin(p.vxPhase) * 0.15, p.color);
      } else {
        ctx.fillStyle = p.color;
        ctx.font = `700 ${Math.round(effectiveSize * 0.85)}px 'JetBrains Mono', monospace`;
        ctx.fillText(p.glyph, p.x, p.y);
      }
      ctx.restore();
    }
  };

  return { resize, renderFrame };
}
