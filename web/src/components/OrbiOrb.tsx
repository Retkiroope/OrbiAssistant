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
 * OrbiCoreCanvas — faithful port of Android's OrbiCoreCanvas.kt:
 *   - Idle / Ready: calm breathing electric-lime radial bloom + outer containment ring
 *   - Listening: concentric audio-reactive ripple rings pulsing in electric lime
 *   - Thinking: smooth rotating warm-amber orbital sweep arc with luminous tip
 *   - Speaking: undulating luminous cyan dual voice rings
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

    const mediaReduce =
      typeof window !== 'undefined' && typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
        : false;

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

      const {
        state: curState,
        audioLevel: rawLvl,
        reducedMotion: rmProp,
        glowIntensity: glow,
        interactive: isInter,
      } = propsRef.current;
      const rm = rmProp || mediaReduce;

      const targetLvl = curState === 'listening' ? Math.max(0.18, Math.min(1, rawLvl)) : 0;
      level += (targetLvl - level) * (1 - Math.exp(-dt / 0.05));

      if (!rm) {
        orbitDeg = (orbitDeg + 257 * dt) % 360;
      }

      const targetScale = !isInter ? 1.0 : pressedRef.current ? 0.92 : hoveredRef.current ? 1.045 : 1.0;
      const stiffness = 240;
      const damping = 2 * Math.sqrt(stiffness) * 0.82;
      const accel = (targetScale - scale) * stiffness - scaleVel * damping;
      scaleVel += accel * dt;
      scale += scaleVel * dt;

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

      // Calm 2.0s breathing wave for idle/ready
      const breathe = rm ? 1.0 : 0.965 + 0.055 * Math.sin(t * ((Math.PI * 2) / 2.0));
      const speakWaveA =
        curState === 'speaking' && !rm
          ? 0.065 * Math.abs(Math.sin(t * 6.8)) * Math.abs(Math.sin(t * 2.3 + 0.6))
          : 0;
      const speakWaveB =
        curState === 'speaking' && !rm
          ? 0.055 * Math.abs(Math.sin(t * 4.9 + 1.4)) * Math.abs(Math.cos(t * 2.1))
          : 0;
      const clampedGlow = Math.max(0.4, Math.min(1.4, glow));

      // 1. Soft ambient radial bloom
      const glowRadius = baseR * (curState === 'listening' ? 1.02 : curState === 'idle' ? 0.94 * breathe : 0.98);
      const glowAlpha = (curState === 'idle' ? 0.24 : 0.38) * clampedGlow;
      const bloom = ctx.createRadialGradient(cx, cy, 0, cx, cy, glowRadius);
      bloom.addColorStop(0.0, rgba(glowAlpha));
      bloom.addColorStop(0.52, rgba(glowAlpha * 0.34));
      bloom.addColorStop(1.0, rgba(0));
      ctx.fillStyle = bloom;
      ctx.beginPath();
      ctx.arc(cx, cy, glowRadius, 0, Math.PI * 2);
      ctx.fill();

      // 2a. Listening: concentric audio-reactive expanding ripple rings
      if (curState === 'listening' && !rm) {
        const ringCount = 2;
        for (let i = 0; i < ringCount; i++) {
          const phase = (t * 0.85 + i / ringCount) % 1;
          const expand = 0.56 + phase * (0.36 + level * 0.08);
          const alpha = (1 - phase) * (0.48 + level * 0.28) * clampedGlow;
          ctx.strokeStyle = rgba(alpha);
          ctx.lineWidth = Math.max(1.25 * dpr, baseR * (0.048 * (1 - phase * 0.45)));
          ctx.beginPath();
          ctx.arc(cx, cy, Math.min(baseR * 0.96, baseR * expand), 0, Math.PI * 2);
          ctx.stroke();
        }
      }

      // 2b. Speaking: dual undulating luminous cyan voice rings
      if (curState === 'speaking' && !rm) {
        const outerVoiceR = Math.min(baseR * 0.95, baseR * (0.76 + speakWaveA * 2.1));
        const midVoiceR = Math.min(baseR * 0.88, baseR * (0.64 + speakWaveB * 1.9));
        ctx.strokeStyle = rgba(0.32 * clampedGlow);
        ctx.lineWidth = Math.max(1.2 * dpr, baseR * 0.04);
        ctx.beginPath();
        ctx.arc(cx, cy, outerVoiceR, 0, Math.PI * 2);
        ctx.stroke();

        ctx.strokeStyle = rgba(0.55 * clampedGlow);
        ctx.lineWidth = Math.max(1.4 * dpr, baseR * 0.048);
        ctx.beginPath();
        ctx.arc(cx, cy, midVoiceR, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 3. Precision outer containment ring (72% radius)
      const ringR = baseR * 0.72;
      const ringStroke = Math.max(1.4 * dpr, baseR * 0.072);
      const ringAlpha = curState === 'thinking' ? 0.24 : curState === 'idle' ? 0.62 : 0.86;
      ctx.strokeStyle = rgba(ringAlpha);
      ctx.lineWidth = ringStroke;
      ctx.beginPath();
      ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
      ctx.stroke();

      // 4. Thinking: smooth rotating warm-amber orbital sweep arc + secondary counter-trail
      if (curState === 'thinking') {
        const startRad = ((orbitDeg - 90) * Math.PI) / 180;
        const sweepRad = (118 * Math.PI) / 180;
        ctx.strokeStyle = rgba(0.32);
        ctx.lineWidth = Math.max(1.5 * dpr, baseR * 0.075);
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.arc(cx, cy, ringR, startRad - 0.5, startRad + sweepRad);
        ctx.stroke();

        ctx.strokeStyle = rgba(0.98);
        ctx.lineWidth = Math.max(1.9 * dpr, baseR * 0.095);
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.arc(cx, cy, ringR, startRad, startRad + sweepRad);
        ctx.stroke();

        // Bright leading bead at the tip of the orbital sweep
        const tipX = cx + Math.cos(startRad + sweepRad) * ringR;
        const tipY = cy + Math.sin(startRad + sweepRad) * ringR;
        ctx.fillStyle = 'rgba(255, 252, 235, 0.95)';
        ctx.beginPath();
        ctx.arc(tipX, tipY, Math.max(1.1 * dpr, baseR * 0.042), 0, Math.PI * 2);
        ctx.fill();
      }

      // 5. Luminous off-center radial inner core
      const coreScale =
        curState === 'listening'
          ? 0.47 + level * 0.14 + (rm ? 0 : 0.025 * Math.sin(t * 9))
          : curState === 'speaking'
            ? 0.47 + (speakWaveA + speakWaveB) * 0.95
            : curState === 'error'
              ? 0.46 + (rm ? 0 : 0.03 * Math.sin(t * 8))
              : 0.46 * breathe;
      const coreR = Math.max(2 * dpr, baseR * coreScale);
      const offX = cx - coreR * 0.25;
      const offY = cy - coreR * 0.25;
      const coreGrad = ctx.createRadialGradient(offX, offY, 0, cx, cy, coreR * 1.45);
      coreGrad.addColorStop(0.0, 'rgba(255, 255, 255, 0.95)');
      coreGrad.addColorStop(0.45, rgba(0.96));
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
