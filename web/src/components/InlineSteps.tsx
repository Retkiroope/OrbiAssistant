import React, { useEffect, useState } from 'react';
import type { LangCode, OrbState, StepItem } from '../types';
import { tr } from '../lib/lang';

interface InlineStepsProps {
  lang: LangCode;
  state: OrbState;
  status: string;
  steps: StepItem[];
  busy: boolean;
  compact?: boolean;
  onOpenSidePanel?: () => void;
}

const STATE_STYLES: Record<OrbState, { border: string; dot: string; text: string }> = {
  idle: { border: 'border-[#B8FF00]/40', dot: 'bg-[#B8FF00]', text: 'text-[#B8FF00]' },
  listening: { border: 'border-[#B8FF00]/55', dot: 'bg-[#B8FF00]', text: 'text-[#B8FF00]' },
  thinking: { border: 'border-[#FFB020]/55', dot: 'bg-[#FFB020]', text: 'text-[#FFB020]' },
  speaking: { border: 'border-[#38BDF8]/55', dot: 'bg-[#38BDF8]', text: 'text-[#38BDF8]' },
  error: { border: 'border-[#FF5A6E]/55', dot: 'bg-[#FF5A6E]', text: 'text-[#FF5A6E]' },
};

/**
 * Floating Live Steps Pill (Android Tactile Nocturne spec):
 * - Single centered floating pill right above the composer (rounded-full, #191C24 fill, 1px tinted state border)
 * - Animated 7px status dot + live status text + monospace elapsed timer (500ms tick) + expand chevron when >1 step
 * - Clicking smoothly expands/collapses a compact #12141A card beneath showing numbered steps
 * - Auto-collapses and fades/shrinks cleanly (150ms) when finished
 */
export const InlineSteps: React.FC<InlineStepsProps> = ({
  lang,
  state,
  status,
  steps,
  busy,
  compact = false,
  onOpenSidePanel,
}) => {
  const [expanded, setExpanded] = useState(false);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [closing, setClosing] = useState(false);
  const [mounted, setMounted] = useState(false);

  const active = busy || state === 'listening' || state === 'thinking' || state === 'speaking';

  useEffect(() => {
    if (active) {
      setMounted(true);
      setClosing(false);
      setStartedAt((prev) => prev ?? Date.now());
      return;
    }
    if (mounted) {
      setExpanded(false);
      setClosing(true);
      const t = window.setTimeout(() => {
        setMounted(false);
        setClosing(false);
        setStartedAt(null);
        setElapsedSec(0);
      }, 160);
      return () => window.clearTimeout(t);
    }
  }, [active, mounted]);

  useEffect(() => {
    if (!active || !startedAt) return;
    const tick = () => setElapsedSec(Math.max(0, Math.floor((Date.now() - startedAt) / 1000)));
    tick();
    const id = window.setInterval(tick, 500);
    return () => window.clearInterval(id);
  }, [active, startedAt]);

  if (!mounted) return null;

  const running = [...steps].reverse().find((s) => s.status === 'running') ?? steps[steps.length - 1];
  const palette = STATE_STYLES[state] ?? STATE_STYLES.thinking;
  const canExpand = steps.length > 1;

  const defaultLabel =
    state === 'listening'
      ? tr(lang, 'Listening…', 'Kuuntelen…')
      : state === 'speaking'
        ? tr(lang, 'Speaking…', 'Puhun…')
        : state === 'error'
          ? tr(lang, 'Error', 'Virhe')
          : tr(lang, 'Thinking…', 'Ajattelen…');

  const headline = (running && state === 'thinking' ? running.desc : '') || status || defaultLabel;

  return (
    <div
      className={`w-full flex flex-col items-center gap-1.5 shrink-0 transition-all duration-150 ${
        closing ? 'opacity-0 scale-95 pointer-events-none' : 'opacity-100 scale-100 orbi-pill-in'
      }`}
    >
      {/* Centered floating pill */}
      <div
        className={`inline-flex items-center gap-2 max-w-full bg-[#191C24] border ${palette.border} rounded-full ${
          compact ? 'px-3 py-1' : 'px-3.5 py-1.5'
        } transition-colors duration-200`}
      >
        <button
          type="button"
          onClick={() => {
            if (canExpand || steps.length > 0) setExpanded((v) => !v);
          }}
          className={`flex items-center gap-2 min-w-0 ${
            steps.length > 0 ? 'cursor-pointer' : 'cursor-default'
          }`}
        >
          <span className={`w-[7px] h-[7px] rounded-full shrink-0 orbi-dot-pulse ${palette.dot}`} />
          <span
            className={`${compact ? 'text-[11.5px]' : 'text-[12.5px]'} font-semibold text-[#F1F3F7] truncate max-w-[260px] sm:max-w-[380px] whitespace-nowrap`}
          >
            {headline}
          </span>
          <span className="font-mono text-[11px] text-[#969EAE] tabular-nums whitespace-nowrap shrink-0">
            {elapsedSec}s
          </span>
          {canExpand && (
            <span className="text-[11px] text-[#969EAE] shrink-0 transition-transform duration-150">
              {expanded ? '▴' : '▾'}
            </span>
          )}
        </button>

        {onOpenSidePanel && !compact && steps.length > 0 && (
          <button
            type="button"
            onClick={onOpenSidePanel}
            title={tr(lang, 'Open Steps in side panel', 'Avaa vaiheet sivupaneelissa')}
            className="text-[11px] font-bold text-[#646C7C] hover:text-[#B8FF00] pl-1 border-l border-[#2B3140] cursor-pointer shrink-0 transition-colors"
          >
            ↗
          </button>
        )}
      </div>

      {/* Smoothly expandable numbered steps card directly beneath */}
      {expanded && steps.length > 0 && (
        <div
          className={`w-full ${
            compact ? 'max-w-full max-h-[115px]' : 'max-w-[520px] max-h-[190px]'
          } overflow-y-auto bg-[#12141A] border border-[#1E222D] rounded-[14px] px-3 py-2 flex flex-col gap-1 orbi-fade-in`}
        >
          {steps.map((s, idx) => {
            const isLastActive = idx === steps.length - 1 && (s.status === 'running' || busy);
            const rowColor = isLastActive
              ? palette.text
              : s.status === 'error'
                ? 'text-[#FF5A6E]'
                : 'text-[#969EAE]';
            return (
              <div key={s.id} className="flex items-start gap-2 text-[12px] leading-snug">
                <span className={`font-mono text-[11px] shrink-0 tabular-nums ${isLastActive ? palette.text : 'text-[#646C7C]'}`}>
                  {idx + 1}.
                </span>
                <div className="flex-1 min-w-0">
                  <div className={`${rowColor} ${isLastActive ? 'font-semibold' : 'font-normal'} break-words`}>
                    {s.desc}
                  </div>
                  {s.cmd && (
                    <div className="font-mono text-[10.5px] text-[#646C7C] truncate mt-0.5">{s.cmd}</div>
                  )}
                </div>
                {s.duration > 0 && s.status !== 'running' && (
                  <span className="font-mono text-[10.5px] text-[#646C7C] tabular-nums shrink-0">
                    {s.duration.toFixed(1)}s
                  </span>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
