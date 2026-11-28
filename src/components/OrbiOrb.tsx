import React, { useEffect, useRef } from 'react';
import type { OrbState } from '../types';

interface OrbiOrbProps {
  state: OrbState;
  size: number;
  audioLevel: number;
  reducedMotion: boolean;
  glowIntensity: number;
  tooltip: string;
  onPress: () => void;
  onRelease: () => void;
}

const STATE_RGB: Record<OrbState, [number, number, number]> = {
  idle: [163, 230, 53],      // #A3E635 Android Lime
  listening: [163, 230, 53], // #A3E635 Android Lime
  thinking: [245, 158, 11],  // #F59E0B Amber
  speaking: [34, 175, 196],  // #22AFC4 Cyan
  error: [239, 68, 68],      // #EF4444 Red
};

const STATE_SPEEDS: Record<OrbState, number> = {
  idle: 34,
  listening: 118,
  thinking: 275,
  speaking: 148,
  error: 14,
};

export const OrbiOrb: React.FC<OrbiOrbProps> = ({
  state,
  size,
  audioLevel,
  reducedMotion,
  glowIntensity,
  tooltip,
  onPress,
  onRelease,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const propsRef = useRef({ state, audioLevel, reducedMotion, glowIntensity });
  const hoveredRef = useRef(false);
  const pressedRef = useRef(false);

  useEffect(() => {
    propsRef.current = { state, audioLevel, reducedMotion, glowIntensity };
  }, [state, audioLevel, reducedMotion, glowIntensity]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let rafId = 0;
    let lastTime = performance.now();
    let t = 0;
    let level = 0;
    let spin = 0;
    let spinVel = 34;
    let scale = 1.0;
    let scaleVel = 0;
    let readyFlash = 0.8;
    const rgb: [number, number, number] = [163, 230, 53];

    const render = (now: number) => {
      const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) / 1000));
      lastTime = now;
      t += dt;

      const { state: curState, audioLevel: rawLvl, reducedMotion: rm, glowIntensity: glow } = propsRef.current;

      if (readyFlash > 0) {
        readyFlash = Math.max(0, readyFlash - dt * 0.9);
      }

      const targetLvl = curState === 'listening' ? rawLvl : 0;
      level += (targetLvl - level) * (1 - Math.exp(-dt / 0.042));

      // Smooth angular velocity inertia (0.14s from orbi_motion.py)
      const targetSpeed = STATE_SPEEDS[curState];
      const kVel = 1 - Math.exp(-dt / 0.14);
      spinVel += (targetSpeed - spinVel) * kVel;
      if (!rm) {
        spin = (spin + spinVel * dt) % 360;
      }

      // Critically damped spring for tactile press/hover scale (stiffness 240, pressScale 0.93)
      const targetScale = pressedRef.current ? 0.93 : hoveredRef.current ? 1.035 : 1.0;
      const stiffness = 240;
      const damping = 2 * Math.sqrt(stiffness) * 0.82;
      const accel = (targetScale - scale) * stiffness - scaleVel * damping;
      scaleVel += accel * dt;
      scale += scaleVel * dt;

      // Floating-point RGB interpolation
      const tgt = STATE_RGB[curState];
      const kCol = 1 - Math.exp(-dt / 0.14);
      rgb[0] += (tgt[0] - rgb[0]) * kCol;
      rgb[1] += (tgt[1] - rgb[1]) * kCol;
      rgb[2] += (tgt[2] - rgb[2]) * kCol;

      const dpr = window.devicePixelRatio || 1;
      const pxSize = Math.round(size * dpr);
      if (canvas.width !== pxSize || canvas.height !== pxSize) {
        canvas.width = pxSize;
        canvas.height = pxSize;
      }

      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Map 230x230 virtual coordinate space to canvas (exact match to ui_orb.py)
      const ratio = canvas.width / 230;
      ctx.scale(ratio, ratio);

      const cx = 115;
      const cy = 115;
      const r = Math.round(rgb[0]);
      const g = Math.round(rgb[1]);
      const b = Math.round(rgb[2]);

      let pulse = 0;
      let bright = 0.88;
      if (curState === 'idle') {
        pulse = (rm ? 0 : 0.025 * Math.sin(t * 1.9)) + readyFlash * 0.07;
        bright = 0.88 + readyFlash * 0.3;
      } else if (curState === 'listening') {
        pulse = 0.035 + level * 0.21;
        bright = 1.08;
      } else if (curState === 'thinking') {
        pulse = rm ? 0.015 : 0.028 * Math.sin(t * 5.6);
        bright = 1.0;
      } else if (curState === 'speaking') {
        const cadence = Math.abs(Math.sin(t * 7.2)) * Math.abs(Math.sin(t * 2.4 + 0.9));
        pulse = rm ? 0.03 : 0.04 + 0.095 * cadence;
        bright = 1.06;
      }

      bright *= glow;

      const col = (alpha255: number, boost = 0) => {
        const rr = Math.min(255, r + boost);
        const gg = Math.min(255, g + boost);
        const bb = Math.min(255, b + boost);
        const aa = Math.max(0, Math.min(1, (alpha255 * bright) / 255));
        return `rgba(${rr}, ${gg}, ${bb}, ${aa.toFixed(3)})`;
      };

      const rr = 60 * (1 + pulse) * scale;

      // 1. Layered radial ambient glow
      const haloR = rr * (1.82 + readyFlash * 0.2);
      const halo = ctx.createRadialGradient(cx, cy, 0, cx, cy, haloR);
      halo.addColorStop(0.0, col(24));
      halo.addColorStop(0.45, col(78));
      halo.addColorStop(0.74, col(36));
      halo.addColorStop(1.0, col(0));
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, haloR, 0, Math.PI * 2);
      ctx.fill();

      // 2. Dual harmonic listening ripples
      if (curState === 'listening' && !rm) {
        for (let idx = 0; idx < 2; idx++) {
          const phase = (t * 1.45 + idx * 0.5) % 1;
          const ripR = rr + 12 + phase * (30 + level * 22);
          const alpha = (1 - phase) * (95 + level * 145);
          ctx.strokeStyle = col(alpha, 30);
          ctx.lineWidth = 2.2 - phase * 0.8;
          ctx.beginPath();
          ctx.arc(cx, cy, ripR, 0, Math.PI * 2);
          ctx.stroke();
        }
      }

      // 3. Hollow #0F1115 obsidian cockpit core
      ctx.fillStyle = 'rgba(15, 17, 21, 0.94)';
      ctx.beginPath();
      ctx.arc(cx, cy, Math.max(10, rr - 8.5), 0, Math.PI * 2);
      ctx.fill();

      // 4. Main neon-lime / state conical outer ring
      const ringW = 15.5 * scale;
      const spinRad = (spin * Math.PI) / 180;
      const cg = ctx.createConicGradient(spinRad, cx, cy);
      cg.addColorStop(0.0, col(255, 82));
      cg.addColorStop(0.14, col(242, 28));
      cg.addColorStop(0.46, col(155));
      cg.addColorStop(0.76, col(110));
      cg.addColorStop(0.92, col(215, 24));
      cg.addColorStop(1.0, col(255, 82));
      ctx.strokeStyle = cg;
      ctx.lineWidth = ringW;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.arc(cx, cy, rr, 0, Math.PI * 2);
      ctx.stroke();

      // 5. Embedded #22AFC4 cyan inner shimmer ring (counter-rotating)
      const innerR = rr - ringW * 0.62;
      const cyanHi = `rgba(34, 175, 196, ${Math.min(1, (205 * bright) / 255).toFixed(3)})`;
      const cyanLo = `rgba(34, 175, 196, ${Math.min(1, (85 * bright) / 255).toFixed(3)})`;
      const ig = ctx.createConicGradient(-spinRad * 0.85, cx, cy);
      ig.addColorStop(0.0, cyanHi);
      ig.addColorStop(0.35, cyanLo);
      ig.addColorStop(0.7, cyanHi);
      ig.addColorStop(1.0, cyanHi);
      ctx.strokeStyle = ig;
      ctx.lineWidth = 3.2 * scale;
      ctx.beginPath();
      ctx.arc(cx, cy, Math.max(8, innerR), 0, Math.PI * 2);
      ctx.stroke();

      // 6. Outer orbital accents
      const orbitR = rr + 16.5;
      ctx.strokeStyle = col(165, 45);
      ctx.lineWidth = 2.4;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.arc(cx, cy, orbitR, -spinRad, -spinRad + (72 * Math.PI) / 180);
      ctx.stroke();

      ctx.strokeStyle = `rgba(34, 175, 196, ${Math.min(1, (130 * bright) / 255).toFixed(3)})`;
      ctx.lineWidth = 1.8;
      const oppStart = ((spin * 0.65 + 180) * Math.PI) / 180;
      ctx.beginPath();
      ctx.arc(cx, cy, orbitR, oppStart, oppStart + (54 * Math.PI) / 180);
      ctx.stroke();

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
      className="cursor-pointer select-none shrink-0 touch-none"
      onMouseEnter={() => {
        hoveredRef.current = true;
      }}
      onMouseLeave={() => {
        hoveredRef.current = false;
        if (pressedRef.current) {
          pressedRef.current = false;
          onRelease();
        }
      }}
      onPointerDown={(e) => {
        if (e.button !== 0) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        pressedRef.current = true;
        onPress();
      }}
      onPointerUp={(e) => {
        if (pressedRef.current) {
          pressedRef.current = false;
          onRelease();
        }
        if (e.currentTarget.hasPointerCapture(e.pointerId)) {
          e.currentTarget.releasePointerCapture(e.pointerId);
        }
      }}
    />
  );
};
