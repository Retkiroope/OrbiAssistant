import React, { useEffect, useRef } from 'react';
import type { OrbState } from '../types';

interface OrbiOrbProps {
  state: OrbState;
  size: number;
  audioLevel: number;
  reducedMotion: boolean;
  glowIntensity: number;
  tooltip?: string;
  interactive?: boolean;
  onPress?: () => void;
  onRelease?: () => void;
}

// Exact Android Orbi Tactile Nocturne Color.kt state colors
const STATE_RGB: Record<OrbState, [number, number, number]> = {
  idle: [184, 255, 0],      // #B8FF00 ElectricLime
  listening: [184, 255, 0], // #B8FF00 ElectricLime
  thinking: [255, 176, 32], // #FFB020 WarmAmber
  speaking: [56, 189, 248], // #38BDF8 LuminousCyan
  error: [255, 90, 110],    // #FF5A6E SoftCoral
};

/**
 * OrbiCoreCanvas — exact port of Android's OrbiCoreCanvas.kt:
 *   1. Soft ambient outer radial bloom
 *   2. Audio-reactive RMS ripple ring (listening / speaking)
 *   3. Precision outer containment ring (0.72 * radius)
 *   4. Rotating 110° rounded amber orbital arc (thinking)
 *   5. Luminous off-center radial-gradient inner core (white -> primary -> deep primary)
 */
export const OrbiOrb: React.FC<OrbiOrbProps> = ({
  state,
  size,
  audioLevel,
  reducedMotion,
  glowIntensity,
  tooltip,
  interactive = true,
  onPress,
  onRelease,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const propsRef = useRef({ state, audioLevel, reducedMotion, glowIntensity, interactive });
  const hoveredRef = useRef(false);
  const pressedRef = useRef(false);

  useEffect(() => {
    propsRef.current = { state, audioLevel, reducedMotion, glowIntensity, interactive };
  }, [state, audioLevel, reducedMotion, glowIntensity, interactive]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let rafId = 0;
    let lastTime = performance.now();
    let t = 0;
    let level = 0;
    let orbitDeg = 0;
    let scale = 1.0;
    let scaleVel = 0;
    const rgb: [number, number, number] = [...STATE_RGB[propsRef.current.state]];

    const render = (now: number) => {
      const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) / 1000));
      lastTime = now;
      t += dt;

      const { state: curState, audioLevel: rawLvl, reducedMotion: rm, glowIntensity: glow, interactive: isInter } =
        propsRef.current;

      // Smooth audio level
      const targetLvl = curState === 'listening' ? Math.max(0, Math.min(1, rawLvl)) : 0;
      level += (targetLvl - level) * (1 - Math.exp(-dt / 0.045));

      // Thinking orbital arc rotation (1400ms per full revolution -> ~257 deg/s)
      if (!rm) {
        orbitDeg = (orbitDeg + 257 * dt) % 360;
      }

      // Tactile spring for interactive hover / press
      const targetScale = !isInter ? 1.0 : pressedRef.current ? 0.93 : hoveredRef.current ? 1.04 : 1.0;
      const stiffness = 240;
      const damping = 2 * Math.sqrt(stiffness) * 0.82;
      const accel = (targetScale - scale) * stiffness - scaleVel * damping;
      scaleVel += accel * dt;
      scale += scaleVel * dt;

      // Smooth ~260ms state color crossfade
      const tgt = STATE_RGB[curState];
      const kCol = 1 - Math.exp(-dt / 0.085);
      rgb[0] += (tgt[0] - rgb[0]) * kCol;
      rgb[1] += (tgt[1] - rgb[1]) * kCol;
      rgb[2] += (tgt[2] - rgb[2]) * kCol;

      const dpr = window.devicePixelRatio || 1;
      const pxSize = Math.max(1, Math.round(size * dpr));
      if (canvas.width !== pxSize || canvas.height !== pxSize) {
        canvas.width = pxSize;
        canvas.height = pxSize;
      }

      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const cx = canvas.width / 2;
      const cy = canvas.height / 2;
      const baseR = (Math.min(canvas.width, canvas.height) / 2) * scale;
      const r = Math.round(rgb[0]);
      const g = Math.round(rgb[1]);
      const b = Math.round(rgb[2]);
      const rgba = (a: number) => `rgba(${r}, ${g}, ${b}, ${Math.max(0, Math.min(1, a)).toFixed(3)})`;

      // READY: calm 1800ms breathing radial core (0.90x–1.04x)
      const breathe = rm ? 1.0 : 0.97 + 0.07 * Math.sin(t * ((Math.PI * 2) / 1.8));
      const speakWave =
        curState === 'speaking' && !rm
          ? 0.06 * Math.abs(Math.sin(t * 7.2)) * Math.abs(Math.sin(t * 2.5 + 0.8))
          : 0;
      const clampedGlow = Math.max(0.4, Math.min(1.4, glow));

      // 1. Soft outer ambient glow bloom (22% on READY)
      const glowRadius = baseR * (curState === 'listening' ? 1.02 : 0.96);
      const glowAlpha = (curState === 'idle' ? 0.22 : 0.36) * clampedGlow;
      const bloom = ctx.createRadialGradient(cx, cy, 0, cx, cy, glowRadius);
      bloom.addColorStop(0.0, rgba(glowAlpha));
      bloom.addColorStop(0.55, rgba(glowAlpha * 0.32));
      bloom.addColorStop(1.0, rgba(0));
      ctx.fillStyle = bloom;
      ctx.beginPath();
      ctx.arc(cx, cy, glowRadius, 0, Math.PI * 2);
      ctx.fill();

      // 2. Audio-reactive ripple ring (listening / speaking)
      if ((curState === 'listening' || curState === 'speaking') && !rm) {
        const amp = curState === 'listening' ? 0.1 + level * 0.2 : 0.1 + speakWave * 1.6;
        const rippleR = Math.min(baseR * 0.94, baseR * (0.64 + amp * 0.32));
        ctx.strokeStyle = rgba(0.42 * clampedGlow);
        ctx.lineWidth = Math.max(1.5 * dpr, baseR * 0.045);
        ctx.beginPath();
        ctx.arc(cx, cy, rippleR, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 3. Outer containment ring (72% radius; dimmed in THINKING so the 110° sweep pops)
      const ringR = baseR * 0.72;
      const ringStroke = Math.max(1.4 * dpr, baseR * 0.075);
      const ringAlpha = curState === 'thinking' ? 0.28 : curState === 'idle' ? 0.62 : 0.85;
      ctx.strokeStyle = rgba(ringAlpha);
      ctx.lineWidth = ringStroke;
      ctx.beginPath();
      ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
      ctx.stroke();

      // 4. Thinking orbital arc (110° rounded arc rotating smoothly)
      if (curState === 'thinking') {
        const startRad = ((orbitDeg - 90) * Math.PI) / 180;
        const sweepRad = (110 * Math.PI) / 180;
        ctx.strokeStyle = rgba(0.98);
        ctx.lineWidth = Math.max(1.8 * dpr, baseR * 0.095);
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.arc(cx, cy, ringR, startRad, startRad + sweepRad);
        ctx.stroke();
      }

      // 5. Luminous off-center radial inner core (white 94% -> primary 95% -> primary 55%)
      const coreScale =
        curState === 'listening'
          ? 0.48 + level * 0.16
          : curState === 'speaking'
            ? 0.48 + speakWave * 1.2
            : 0.46 * breathe;
      const coreR = Math.max(2 * dpr, baseR * coreScale);
      const offX = cx - coreR * 0.25;
      const offY = cy - coreR * 0.25;
      const coreGrad = ctx.createRadialGradient(offX, offY, 0, cx, cy, coreR * 1.45);
      coreGrad.addColorStop(0.0, 'rgba(255, 255, 255, 0.94)');
      coreGrad.addColorStop(0.45, rgba(0.95));
      coreGrad.addColorStop(1.0, rgba(0.55));
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
      ctx.fill();

      ctx.restore();
      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [size]);

  return (
    <canvas
      ref={canvasRef}
      width={size}
      height={size}
      style={{ width: size, height: size }}
      title={tooltip}
      className={`${interactive ? 'cursor-pointer' : 'pointer-events-none'} select-none shrink-0 touch-none`}
      onMouseEnter={() => {
        if (interactive) hoveredRef.current = true;
      }}
      onMouseLeave={() => {
        hoveredRef.current = false;
        if (interactive && pressedRef.current) {
          pressedRef.current = false;
          onRelease?.();
        }
      }}
      onPointerDown={(e) => {
        if (!interactive || e.button !== 0) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        pressedRef.current = true;
        onPress?.();
      }}
      onPointerUp={(e) => {
        if (!interactive) return;
        if (pressedRef.current) {
          pressedRef.current = false;
          onRelease?.();
        }
        if (e.currentTarget.hasPointerCapture(e.pointerId)) {
          e.currentTarget.releasePointerCapture(e.pointerId);
        }
      }}
    />
  );
};
