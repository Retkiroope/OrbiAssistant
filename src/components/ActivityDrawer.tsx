import React from 'react';
import type { LangCode, StepItem } from '../types';
import { tr } from '../lib/lang';

interface ActivityDrawerProps {
  lang: LangCode;
  steps: StepItem[];
  busy: boolean;
  expanded: boolean;
  onToggle: () => void;
  onPopOut: () => void;
}

export const ActivityDrawer: React.FC<ActivityDrawerProps> = ({
  lang,
  steps,
  busy,
  expanded,
  onToggle,
  onPopOut,
}) => {
  if (steps.length === 0) return null;

  const running = busy || steps.some((s) => s.status === 'running');
  const totalDur = steps.reduce((acc, s) => acc + (s.duration || 0), 0);
  const arrow = expanded ? '▲' : '▼';

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex justify-center">
        <div
          className={`inline-flex items-center rounded-[14px] border transition-colors ${
            running
              ? 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]'
              : 'bg-[#12141A] border-[#1E222D] text-[#969EAE]'
          }`}
        >
          <button
            type="button"
            onClick={onToggle}
            className="px-3 py-1 text-[11px] font-bold hover:text-[#F1F3F7] cursor-pointer flex items-center gap-1.5"
          >
            <span>{running ? '●' : '✓'}</span>
            <span>
              {running
                ? `${tr(lang, 'Live Steps', 'Live-vaiheet')} (${steps.length})`
                : `${steps.length} ${tr(lang, 'steps', 'vaihetta')}${totalDur > 0 ? ` · ${totalDur.toFixed(1)}s` : ''}`}
            </span>
            <span className="text-[9px] ml-0.5">{arrow}</span>
          </button>
          <button
            type="button"
            onClick={onPopOut}
            title={tr(lang, 'Open Steps in side panel', 'Avaa vaiheet sivupaneeliin')}
            className="px-2.5 py-1 border-l border-[#1E222D] text-[11px] font-bold hover:bg-[#191C24] hover:text-[#B8FF00] rounded-r-[13px] cursor-pointer transition-colors"
          >
            ↗
          </button>
        </div>
      </div>

      {expanded && (
        <div className="bg-[#12141A] border border-[#1E222D] rounded-[16px] p-2.5 max-h-40 overflow-y-auto flex flex-col gap-1.5 orbi-fade-in">
          {steps.map((s, idx) => {
            const isRun = s.status === 'running';
            const isErr = s.status === 'error';
            const badgeColor = isRun
              ? 'text-[#FFB020] bg-[#2B2009]'
              : isErr
                ? 'text-[#FF5A6E] bg-[#2C1218]'
                : 'text-[#B8FF00] bg-[#1D2808]';
            const glyph = isRun ? '●' : isErr ? '✕' : '✓';
            return (
              <div
                key={s.id}
                className="flex items-center gap-2 px-2 py-1 rounded-[9px] hover:bg-[#191C24] text-[11px]"
              >
                <span
                  className={`w-[18px] h-[18px] rounded-full flex items-center justify-center text-[10px] font-extrabold shrink-0 ${badgeColor}`}
                >
                  {glyph}
                </span>
                <span className="text-[#F1F3F7] truncate flex-1 font-medium">
                  {idx + 1}. {s.desc}
                </span>
                <span
                  className={`font-mono text-[11px] shrink-0 ${
                    isRun ? 'text-[#FFB020]' : 'text-[#646C7C]'
                  }`}
                >
                  {isRun ? 'live…' : s.duration > 0 ? `${s.duration.toFixed(1)}s` : ''}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
