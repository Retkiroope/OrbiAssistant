import React, { useState } from 'react';
import type { LangCode, StepItem } from '../types';
import { tr } from '../lib/lang';

interface InlineStepsProps {
  lang: LangCode;
  steps: StepItem[];
  busy: boolean;
  compact?: boolean;
  onOpenSidePanel?: () => void;
}

export const InlineSteps: React.FC<InlineStepsProps> = ({
  lang,
  steps,
  busy,
  compact = false,
  onOpenSidePanel,
}) => {
  const [expanded, setExpanded] = useState(false);

  if (steps.length === 0) return null;

  const running = steps.find((s) => s.status === 'running');
  const hasError = steps.some((s) => s.status === 'error');
  const totalDur = steps.reduce((acc, s) => acc + (s.duration > 0 ? s.duration : 0), 0);
  const doneCount = steps.filter((s) => s.status === 'done').length;

  const headline = running
    ? running.desc
    : hasError
      ? tr(lang, `${steps.length} steps (issue)`, `${steps.length} vaihetta (virhe)`)
      : tr(
          lang,
          `${steps.length} ${steps.length === 1 ? 'step' : 'steps'} completed`,
          `${steps.length} ${steps.length === 1 ? 'vaihe' : 'vaihetta'} valmis`
        );

  return (
    <div
      className={`rounded-[15px] border transition-colors orbi-fade-in ${
        running
          ? 'bg-[#12141A] border-[#FFB020]/40'
          : hasError
            ? 'bg-[#12141A] border-[#FF5A6E]/40'
            : 'bg-[#12141A] border-[#1E222D]'
      }`}
    >
      {/* Single clean Android-style collapsible summary row */}
      <div className={`flex items-center gap-2 ${compact ? 'px-2.5 py-1.5' : 'px-3 py-2'}`}>
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="flex-1 min-w-0 flex items-center gap-2 text-left cursor-pointer"
        >
          <span
            className={`w-[18px] h-[18px] rounded-full flex items-center justify-center text-[10px] font-extrabold shrink-0 ${
              running
                ? 'bg-[#2B2009] text-[#FFB020]'
                : hasError
                  ? 'bg-[#2C1218] text-[#FF5A6E]'
                  : 'bg-[#1D2808] text-[#B8FF00]'
            }`}
          >
            {running ? '●' : hasError ? '✕' : '✓'}
          </span>

          <span
            className={`flex-1 min-w-0 truncate ${
              compact ? 'text-[12px]' : 'text-[12.5px]'
            } font-semibold ${running ? 'text-[#F1F3F7]' : 'text-[#CFD5E2]'}`}
          >
            {headline}
          </span>

          <span className="font-mono text-[11px] text-[#646C7C] tabular-nums shrink-0">
            {running
              ? `${doneCount + 1}/${steps.length}`
              : totalDur > 0
                ? `${totalDur.toFixed(1)}s`
                : busy
                  ? '…'
                  : ''}
          </span>

          <span className="text-[11px] text-[#969EAE] shrink-0 pl-0.5">{expanded ? '▾' : '▸'}</span>
        </button>

        {onOpenSidePanel && !compact && (
          <button
            type="button"
            onClick={onOpenSidePanel}
            title={tr(lang, 'Open Steps in side panel', 'Avaa vaiheet sivupaneelissa')}
            className="text-[11px] font-semibold text-[#646C7C] hover:text-[#B8FF00] px-1.5 py-0.5 rounded-[7px] hover:bg-[#191C24] cursor-pointer shrink-0 transition-colors"
          >
            ↗
          </button>
        )}
      </div>

      {/* Inline expandable list (hairline rows, zero nested card clutter) */}
      {expanded && (
        <div
          className={`border-t border-[#1E222D] divide-y divide-[#1A1E28] overflow-y-auto ${
            compact ? 'max-h-[120px]' : 'max-h-[220px]'
          }`}
        >
          {steps.map((s, idx) => (
            <div
              key={s.id}
              className={`flex items-start gap-2 ${compact ? 'px-2.5 py-1.5' : 'px-3 py-2'}`}
            >
              <span
                className={`text-[10px] font-extrabold mt-0.5 shrink-0 ${
                  s.status === 'running'
                    ? 'text-[#FFB020]'
                    : s.status === 'error'
                      ? 'text-[#FF5A6E]'
                      : s.status === 'skipped'
                        ? 'text-[#646C7C]'
                        : 'text-[#B8FF00]'
                }`}
              >
                {s.status === 'running' ? '●' : s.status === 'error' ? '✕' : '✓'}
              </span>
              <div className="flex-1 min-w-0">
                <div className="text-[12px] text-[#F1F3F7] leading-snug">
                  <span className="text-[#646C7C] font-mono mr-1">{idx + 1}.</span>
                  {s.desc}
                </div>
                {s.cmd && (
                  <div className="text-[11px] font-mono text-[#646C7C] truncate mt-0.5">{s.cmd}</div>
                )}
              </div>
              <span className="font-mono text-[10.5px] text-[#646C7C] tabular-nums shrink-0">
                {s.status === 'running' ? 'live…' : s.duration > 0 ? `${s.duration.toFixed(1)}s` : ''}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
