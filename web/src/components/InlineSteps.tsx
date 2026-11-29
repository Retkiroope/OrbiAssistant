import React, { useEffect, useRef, useState } from 'react';
import type { LangCode, OrbState, StepItem } from '../types';
import { tr } from '../lib/lang';
import { Icon } from '../icons';

interface InlineStepsProps {
  lang: LangCode;
  state: OrbState;
  status: string;
  steps: StepItem[];
  busy: boolean;
  compact?: boolean;
  inChat?: boolean;
  popupFeed?: boolean;
  onOpenSidePanel?: () => void;
}

const STATE_STYLES: Record<OrbState, { border: string; dot: string; text: string }> = {
  idle: { border: 'border-[#B8FF00]/45', dot: 'bg-[#B8FF00]', text: 'text-[#B8FF00]' },
  listening: { border: 'border-[#B8FF00]/60', dot: 'bg-[#B8FF00]', text: 'text-[#B8FF00]' },
  thinking: { border: 'border-[#FFB020]/55', dot: 'bg-[#FFB020]', text: 'text-[#FFB020]' },
  speaking: { border: 'border-[#38BDF8]/55', dot: 'bg-[#38BDF8]', text: 'text-[#38BDF8]' },
  error: { border: 'border-[#FF5A6E]/55', dot: 'bg-[#FF5A6E]', text: 'text-[#FF5A6E]' },
};

export function formatElapsed(totalSec: number): string {
  const s = Math.max(0, Math.floor(totalSec));
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${mins}:${String(rem).padStart(2, '0')}`;
}

export function stepCategoryIcon(step: StepItem): { icon: string; color: string } {
  const hay = `${step.tool || ''} ${step.desc || ''} ${step.cmd || ''}`.toLowerCase();
  if (/read_file|edit_file|write_file|list_files|search_files|glob|grep|file|folder|tiedosto|kansio/.test(hay)) {
    return { icon: 'file', color: 'text-[#B8FF00]' };
  }
  if (/bash|shell|exec|powershell|terminal|cmd|run_command|ahk|script|komento/.test(hay)) {
    return { icon: 'terminal', color: 'text-[#FFB020]' };
  }
  if (/web|search|url|fetch|http|browser|youtube|site|google|verkko|haku/.test(hay)) {
    return { icon: 'globe', color: 'text-[#38BDF8]' };
  }
  return { icon: 'wrench', color: 'text-[#969EAE]' };
}

/**
 * Live Steps Tracker:
 * - `popupFeed=true`: Compact auto-scrolling live steps feed inside the floating popup body.
 * - `inChat=true`: Left-aligned collapsible live steps block directly below the user's message.
 *   Hands off seamlessly to ChatView's CollapsibleThinkingBlock once the assistant reply arrives.
 * - `inChat=false`: Compact centered floating pill.
 */
export const InlineSteps: React.FC<InlineStepsProps> = ({
  lang,
  state,
  status,
  steps,
  busy,
  compact = false,
  inChat = false,
  popupFeed = false,
  onOpenSidePanel,
}) => {
  const [expanded, setExpanded] = useState(false);
  const [openStepIds, setOpenStepIds] = useState<Record<string, boolean>>({});
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [justFinished, setJustFinished] = useState(false);
  const [closing, setClosing] = useState(false);
  const [mounted, setMounted] = useState(false);
  const listRef = useRef<HTMLDivElement | null>(null);
  const prevActiveRef = useRef(false);

  const active = busy || state === 'listening' || state === 'thinking' || state === 'speaking';

  useEffect(() => {
    const wasActive = prevActiveRef.current;
    prevActiveRef.current = active;
    if (active) {
      setMounted(true);
      setClosing(false);
      setJustFinished(false);
      setStartedAt((prev) => prev ?? Date.now());
      return;
    }
    if (!inChat && !popupFeed && wasActive && steps.length > 0 && state !== 'error') {
      setJustFinished(true);
    }
  }, [active, inChat, popupFeed, steps.length, state]);

  useEffect(() => {
    if (!justFinished || active) return;
    const hideDelay = expanded ? 4500 : 2200;
    const tFade = window.setTimeout(() => setClosing(true), hideDelay);
    const tDone = window.setTimeout(() => {
      setExpanded(false);
      setJustFinished(false);
      setMounted(false);
      setClosing(false);
      setStartedAt(null);
    }, hideDelay + 180);
    return () => {
      window.clearTimeout(tFade);
      window.clearTimeout(tDone);
    };
  }, [justFinished, active, expanded]);

  useEffect(() => {
    if (active || !mounted || justFinished) return;
    setExpanded(false);
    setClosing(true);
    const t = window.setTimeout(() => {
      setMounted(false);
      setClosing(false);
      setStartedAt(null);
    }, inChat || popupFeed ? 120 : 160);
    return () => window.clearTimeout(t);
  }, [active, mounted, justFinished, inChat, popupFeed]);

  useEffect(() => {
    if (!active || !startedAt) return;
    const tick = () => setNowMs(Date.now());
    tick();
    const id = window.setInterval(tick, 250);
    return () => window.clearInterval(id);
  }, [active, startedAt]);

  useEffect(() => {
    if ((expanded || popupFeed) && listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [expanded, popupFeed, steps.length]);

  if (!mounted) return null;

  const elapsedSec = startedAt ? Math.max(0, Math.floor((nowMs - startedAt) / 1000)) : 0;
  const totalDur = steps.reduce((acc, s) => acc + (s.duration || 0), 0);
  const running = [...steps].reverse().find((s) => s.status === 'running');
  const visualState: OrbState = justFinished ? 'idle' : state;
  const palette = STATE_STYLES[visualState] ?? STATE_STYLES.thinking;
  const canExpand = steps.length > 0;
  const stepCountText =
    steps.length === 1
      ? tr(lang, '1 step', '1 vaihe')
      : tr(lang, `${steps.length} steps`, `${steps.length} vaihetta`);

  const defaultLabel = justFinished
    ? tr(lang, `Done · ${stepCountText}`, `Valmis · ${stepCountText}`)
    : state === 'listening'
      ? tr(lang, 'Listening…', 'Kuuntelen…')
      : state === 'speaking'
        ? tr(lang, 'Speaking…', 'Puhun…')
        : state === 'error'
          ? tr(lang, 'Error', 'Virhe')
          : tr(lang, 'Thinking…', 'Ajattelen…');

  const headline = justFinished
    ? defaultLabel
    : (running && state === 'thinking' ? running.desc : '') || status || defaultLabel;

  const toggleStep = (id: string) => setOpenStepIds((prev) => ({ ...prev, [id]: !prev[id] }));

  // Compact auto-scrolling live steps feed for floating popup
  if (popupFeed) {
    if (!busy && state !== 'thinking' && state !== 'listening') return null;
    return (
      <div
        className={`w-full bg-[#12141A] border ${palette.border} rounded-[14px] overflow-hidden transition-opacity duration-150 ${
          closing ? 'opacity-0 pointer-events-none' : 'opacity-100 orbi-fade-in'
        }`}
      >
        <div className="flex items-center gap-2 px-3 py-1.5">
          <span className={`w-[7px] h-[7px] rounded-full shrink-0 orbi-dot-pulse ${palette.dot}`} />
          <span className="text-[12px] font-semibold text-[#F1F3F7] truncate flex-1 min-w-0">
            {headline}
          </span>
          {steps.length > 0 && (
            <span className="font-mono text-[10.5px] text-[#969EAE] tabular-nums shrink-0 whitespace-nowrap">
              {stepCountText}
            </span>
          )}
          <span className="font-mono text-[11px] text-[#969EAE] tabular-nums shrink-0">
            {formatElapsed(elapsedSec)}
          </span>
        </div>

        {steps.length > 0 && (
          <div
            ref={listRef}
            className="border-t border-[#1E222D] bg-[#0D0F14] px-2.5 py-1.5 max-h-[96px] overflow-y-auto flex flex-col gap-1"
          >
            {steps.map((s) => {
              const isRun = s.status === 'running';
              const isErr = s.status === 'error';
              const cat = stepCategoryIcon(s);
              const liveSec = isRun && s.startedAt ? Math.max(0, (nowMs - s.startedAt) / 1000) : s.duration;
              return (
                <div key={s.id} className="flex items-center gap-1.5 text-[11.5px] leading-snug">
                  <span className={`shrink-0 ${isRun ? 'text-[#FFB020]' : isErr ? 'text-[#FF5A6E]' : cat.color}`}>
                    <Icon name={cat.icon} size={12} />
                  </span>
                  <span
                    className={`flex-1 min-w-0 truncate ${
                      isRun ? 'text-[#F1F3F7] font-semibold' : isErr ? 'text-[#FF5A6E]' : 'text-[#969EAE]'
                    }`}
                  >
                    {s.desc}
                  </span>
                  <span className="font-mono text-[10px] text-[#646C7C] tabular-nums shrink-0">
                    {liveSec > 0 ? `${liveSec.toFixed(1)}s` : ''}
                  </span>
                  <span
                    className={`w-3.5 text-center text-[10px] font-bold shrink-0 ${
                      isRun ? 'text-[#FFB020] orbi-dot-pulse' : isErr ? 'text-[#FF5A6E]' : 'text-[#B8FF00]'
                    }`}
                  >
                    {isRun ? '●' : isErr ? '✕' : '✓'}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  const renderStepsList = () => (
    <div
      ref={listRef}
      className={`${
        inChat
          ? compact
            ? 'max-h-[160px]'
            : 'max-h-[260px]'
          : compact
            ? 'max-w-full max-h-[125px]'
            : 'max-w-[520px] max-h-[220px]'
      } overflow-y-auto px-2.5 py-2 flex flex-col gap-1 orbi-fade-in ${
        inChat
          ? 'border-t border-[#1E222D] bg-[#0D0F14]'
          : 'w-full bg-[#12141A] border border-[#1E222D] rounded-[14px] shadow-xl'
      }`}
    >
      {steps.map((s, idx) => {
        const isRun = s.status === 'running';
        const isErr = s.status === 'error';
        const cat = stepCategoryIcon(s);
        const rowColor = isRun ? palette.text : isErr ? 'text-[#FF5A6E]' : 'text-[#D6DCE8]';
        const liveSec = isRun && s.startedAt ? Math.max(0, (nowMs - s.startedAt) / 1000) : s.duration;
        const hasInfo = Boolean(s.detail || s.result || s.cmd);
        const isOpen = hasInfo && Boolean(openStepIds[s.id]);
        const showCmd = Boolean(s.cmd && (!s.detail || !s.detail.includes(s.cmd)));
        return (
          <div
            key={s.id}
            className={`rounded-[9px] transition-colors ${hasInfo ? 'hover:bg-[#191C24]' : ''} ${
              isOpen ? 'bg-[#191C24]/80' : ''
            }`}
          >
            <button
              type="button"
              disabled={!hasInfo}
              onClick={() => {
                if (hasInfo) toggleStep(s.id);
              }}
              className={`w-full flex items-start gap-2 px-2 py-1.5 text-[12px] leading-snug text-left ${
                hasInfo ? 'cursor-pointer' : 'cursor-default'
              }`}
            >
              {/* Status spinner / checkmark / error */}
              {isRun ? (
                <span
                  className="w-[16px] h-[16px] rounded-full border-[1.5px] border-[#FFB020]/30 border-t-[#FFB020] orbi-spin shrink-0 mt-0.5"
                  aria-hidden="true"
                />
              ) : (
                <span
                  className={`w-[16px] h-[16px] rounded-full flex items-center justify-center text-[9.5px] font-extrabold shrink-0 mt-0.5 ${
                    isErr ? 'text-[#FF5A6E] bg-[#FF5A6E]/15' : 'text-[#B8FF00] bg-[#B8FF00]/15'
                  }`}
                >
                  {isErr ? '✕' : '✓'}
                </span>
              )}

              {/* Category icon (file, shell, web, tool) */}
              <span className={`shrink-0 mt-0.5 ${isErr ? 'text-[#FF5A6E]' : cat.color}`}>
                <Icon name={cat.icon} size={13} />
              </span>

              <div className="flex-1 min-w-0">
                <div className={`${rowColor} ${isRun ? 'font-semibold' : 'font-normal'} whitespace-pre-wrap break-words`}>
                  <span className="font-mono text-[10.5px] text-[#646C7C] mr-1 tabular-nums">{idx + 1}.</span>
                  {s.desc}
                </div>
              </div>

              <div className="flex items-center gap-1.5 shrink-0 mt-0.5">
                {liveSec > 0 && (
                  <span className={`font-mono text-[10.5px] tabular-nums ${isRun ? 'text-[#FFB020]' : 'text-[#646C7C]'}`}>
                    {liveSec.toFixed(1)}s
                  </span>
                )}
                {hasInfo && (
                  <span className="text-[9.5px] text-[#646C7C]" aria-hidden="true">
                    {isOpen ? '▴' : '▾'}
                  </span>
                )}
              </div>
            </button>

            {isOpen && (
              <div className="ml-7 mr-2 mb-2 px-2.5 py-1.5 rounded-[8px] bg-[#0A0B0E] border border-[#1E222D] flex flex-col gap-1 orbi-fade-in">
                {s.detail && (
                  <div className="text-[11.5px] text-[#CFD5E2] whitespace-pre-wrap break-words leading-relaxed">
                    {s.detail}
                  </div>
                )}
                {showCmd && (
                  <div className="font-mono text-[10.5px] text-[#969EAE] whitespace-pre-wrap break-all">
                    {s.cmd}
                  </div>
                )}
                {s.result && (
                  <div
                    className={`text-[11px] font-mono whitespace-pre-wrap break-words pt-1 border-t border-[#1E222D] ${
                      isErr ? 'text-[#FF5A6E]' : 'text-[#B8FF00]/90'
                    }`}
                  >
                    {s.result}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );

  if (inChat) {
    return (
      <div
        className={`w-full ${compact ? '' : 'max-w-[90%]'} flex flex-col items-start transition-opacity duration-150 ${
          closing ? 'opacity-0 pointer-events-none' : 'opacity-100 orbi-fade-in'
        }`}
      >
        <div className={`w-full bg-[#12141A] border ${palette.border} rounded-[14px] overflow-hidden`}>
          <div className={`flex items-center gap-2 ${compact ? 'px-2.5 py-1.5' : 'px-3 py-2'}`}>
            <button
              type="button"
              onClick={() => {
                if (canExpand) setExpanded((v) => !v);
              }}
              className={`flex-1 min-w-0 flex items-center gap-2 text-left ${
                canExpand ? 'cursor-pointer' : 'cursor-default'
              }`}
            >
              <span className={`w-[7px] h-[7px] rounded-full shrink-0 orbi-dot-pulse ${palette.dot}`} />
              <span className={`${compact ? 'text-[11.5px]' : 'text-[12.5px]'} font-semibold text-[#F1F3F7] truncate flex-1 min-w-0`}>
                {headline}
              </span>
              {steps.length > 0 && (
                <span className="font-mono text-[10.5px] font-semibold px-2 py-0.5 rounded-full bg-[#191C24] border border-[#2B3140] text-[#969EAE] tabular-nums shrink-0 whitespace-nowrap">
                  {stepCountText}
                </span>
              )}
              <span className="font-mono text-[11px] text-[#969EAE] tabular-nums whitespace-nowrap shrink-0">
                {formatElapsed(elapsedSec)}
              </span>
              {canExpand && (
                <span className="text-[11px] text-[#969EAE] shrink-0">
                  {expanded ? '▴' : '▾'}
                </span>
              )}
            </button>

            {onOpenSidePanel && !compact && steps.length > 0 && (
              <button
                type="button"
                onClick={onOpenSidePanel}
                title={tr(lang, 'Open Steps in side panel', 'Avaa vaiheet sivupaneelissa')}
                className="text-[11px] font-bold text-[#646C7C] hover:text-[#B8FF00] pl-2 border-l border-[#2B3140] cursor-pointer shrink-0 transition-colors"
              >
                ↗
              </button>
            )}
          </div>

          {expanded && steps.length > 0 && renderStepsList()}
        </div>
      </div>
    );
  }

  return (
    <div
      className={`w-full flex flex-col items-center gap-1.5 shrink-0 transition-all duration-150 ${
        closing ? 'opacity-0 scale-95 pointer-events-none' : 'opacity-100 scale-100 orbi-pill-in'
      }`}
    >
      <div
        className={`inline-flex items-center gap-2 max-w-full bg-[#191C24] border ${palette.border} rounded-full ${
          compact ? 'px-3 py-1' : 'px-3.5 py-1.5'
        } transition-colors duration-200 shadow-lg`}
      >
        <button
          type="button"
          onClick={() => {
            if (canExpand) setExpanded((v) => !v);
          }}
          className={`flex items-center gap-2 min-w-0 ${canExpand ? 'cursor-pointer' : 'cursor-default'}`}
        >
          {justFinished ? (
            <span className="text-[11px] font-extrabold text-[#B8FF00] shrink-0">✓</span>
          ) : (
            <span className={`w-[7px] h-[7px] rounded-full shrink-0 orbi-dot-pulse ${palette.dot}`} />
          )}
          <span
            className={`${compact ? 'text-[11.5px]' : 'text-[12.5px]'} font-semibold text-[#F1F3F7] truncate max-w-[230px] sm:max-w-[360px] whitespace-nowrap`}
          >
            {headline}
          </span>
          {steps.length > 0 && !justFinished && (
            <span className="font-mono text-[10.5px] font-semibold px-2 py-0.5 rounded-full bg-[#12141A] border border-[#2B3140] text-[#969EAE] tabular-nums shrink-0 whitespace-nowrap">
              {stepCountText}
            </span>
          )}
          <span className="font-mono text-[11px] text-[#969EAE] tabular-nums whitespace-nowrap shrink-0">
            {justFinished && totalDur > 0 ? `${totalDur.toFixed(1)}s` : formatElapsed(elapsedSec)}
          </span>
          {canExpand && (
            <span className="text-[11px] text-[#969EAE] shrink-0">{expanded ? '▴' : '▾'}</span>
          )}
        </button>

        {onOpenSidePanel && !compact && steps.length > 0 && (
          <button
            type="button"
            onClick={onOpenSidePanel}
            title={tr(lang, 'Open Steps in side panel', 'Avaa vaiheet sivupaneelissa')}
            className="text-[11px] font-bold text-[#646C7C] hover:text-[#B8FF00] pl-1.5 border-l border-[#2B3140] cursor-pointer shrink-0 transition-colors"
          >
            ↗
          </button>
        )}
      </div>

      {expanded && steps.length > 0 && renderStepsList()}
    </div>
  );
};
