import React, { useMemo, useState } from 'react';
import type { AutoFixPair } from '../bridge';
import type { LangCode } from '../types';
import { tr } from '../lib/lang';

interface SpeechReviewBarProps {
  lang: LangCode;
  text: string;
  alternatives: Record<string, string[]>;
  autoFixes: AutoFixPair[];
  compact?: boolean;
  onChangeText: (next: string) => void;
  onEdit: () => void;
  onSend: () => void;
  onDiscard: () => void;
}

/**
 * Tap-a-Word Speech Review Bar (Tactile Nocturne):
 * - Cyan-underlined uncertain words: tap to swap with an alternative transcription
 * - Lime-underlined auto-learned fixes: tap to undo back to the originally heard word
 * - Explicit Edit (pencil) and Send buttons — never steals keyboard focus unless Edit is clicked
 */
export const SpeechReviewBar: React.FC<SpeechReviewBarProps> = ({
  lang,
  text,
  alternatives,
  autoFixes,
  compact = false,
  onChangeText,
  onEdit,
  onSend,
  onDiscard,
}) => {
  const [openIdx, setOpenIdx] = useState<number | null>(null);

  const tokens = useMemo(() => text.split(/(\s+)/), [text]);

  const autoMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const pair of autoFixes) {
      if (pair.right && pair.heard) {
        map.set(pair.right.toLowerCase(), pair.heard);
      }
    }
    return map;
  }, [autoFixes]);

  const replaceToken = (idx: number, replacement: string) => {
    const cur = tokens[idx] || '';
    const m = cur.match(/^([^a-zA-Z0-9äöåÄÖÅ']*)([a-zA-Z0-9äöåÄÖÅ']+)([^a-zA-Z0-9äöåÄÖÅ']*)$/);
    const nextTok = m ? `${m[1]}${replacement}${m[3]}` : replacement;
    const nextTokens = [...tokens];
    nextTokens[idx] = nextTok;
    onChangeText(nextTokens.join(''));
    setOpenIdx(null);
  };

  return (
    <div
      className={`w-full bg-[#12141A] border border-[#38BDF8]/45 rounded-[14px] ${
        compact ? 'px-2.5 py-2' : 'px-3 py-2.5'
      } flex flex-col gap-2 shrink-0 orbi-fade-in`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-display text-[10px] font-bold uppercase tracking-[0.9px] text-[#38BDF8] whitespace-nowrap">
          {tr(lang, 'REVIEW SPEECH · TAP WORDS TO FIX', 'TARKISTA PUHE · NAPAUTA SANOJA')}
        </span>
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={onEdit}
            title={tr(lang, 'Edit text manually', 'Muokkaa tekstiä')}
            className="h-[24px] px-2 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 text-[11px] font-semibold text-[#F1F3F7] cursor-pointer whitespace-nowrap"
          >
            ✎ {tr(lang, 'Edit', 'Muokkaa')}
          </button>
          <button
            type="button"
            onClick={onSend}
            className="h-[24px] px-2.5 rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E] text-[11px] font-bold cursor-pointer whitespace-nowrap"
          >
            {tr(lang, 'Send', 'Lähetä')}
          </button>
          <button
            type="button"
            onClick={onDiscard}
            title={tr(lang, 'Discard speech draft', 'Hylkää luonnos')}
            className="w-[24px] h-[24px] rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E] hover:text-[#FF5A6E] text-[#969EAE] text-[11px] font-bold flex items-center justify-center cursor-pointer"
          >
            ×
          </button>
        </div>
      </div>

      {/* Tap-a-word token stream */}
      <div className="flex flex-wrap items-center gap-y-1 text-[13.5px] leading-[1.55] text-[#F1F3F7]">
        {tokens.map((tok, idx) => {
          if (/^\s+$/.test(tok)) return <span key={idx}>{tok}</span>;
          const clean = tok.replace(/^[^a-zA-Z0-9äöåÄÖÅ']+|[^a-zA-Z0-9äöåÄÖÅ']+$/g, '').toLowerCase();
          const alts = clean ? alternatives[clean] : undefined;
          const undoHeard = clean ? autoMap.get(clean) : undefined;
          const isUncertain = Boolean(alts && alts.length > 0);
          const isAutoFix = Boolean(undoHeard);

          if (!isUncertain && !isAutoFix) {
            return <span key={idx}>{tok}</span>;
          }

          return (
            <span key={idx} className="relative inline-block">
              <button
                type="button"
                onClick={() => {
                  if (isAutoFix && !isUncertain && undoHeard) {
                    replaceToken(idx, undoHeard);
                  } else {
                    setOpenIdx(openIdx === idx ? null : idx);
                  }
                }}
                title={
                  isAutoFix
                    ? tr(lang, `Auto-fixed from "${undoHeard}" — click to undo`, `Korjattu sanasta "${undoHeard}" — klikkaa kumotaksesi`)
                    : tr(lang, 'Uncertain word — click to pick alternative', 'Epävarma sana — klikkaa vaihtaaksesi')
                }
                className={`px-0.5 rounded-[4px] cursor-pointer transition-colors ${
                  isAutoFix
                    ? 'border-b-2 border-[#B8FF00] text-[#D8FF78] hover:bg-[#1D2808]'
                    : 'border-b-2 border-[#38BDF8] text-[#7DD3FC] hover:bg-[#0B2230]'
                }`}
              >
                {tok}
              </button>

              {openIdx === idx && (
                <div className="absolute left-0 bottom-full mb-1.5 z-40 min-w-[120px] bg-[#191C24] border border-[#2B3140] rounded-[12px] p-1 flex flex-col gap-0.5 shadow-xl orbi-fade-in">
                  {undoHeard && (
                    <button
                      type="button"
                      onClick={() => replaceToken(idx, undoHeard)}
                      className="text-left px-2.5 py-1 rounded-[8px] text-[12px] font-semibold text-[#B8FF00] hover:bg-[#1D2808] cursor-pointer whitespace-nowrap"
                    >
                      ↺ {undoHeard}
                    </button>
                  )}
                  {(alts ?? []).map((alt) => (
                    <button
                      key={alt}
                      type="button"
                      onClick={() => replaceToken(idx, alt)}
                      className="text-left px-2.5 py-1 rounded-[8px] text-[12px] font-semibold text-[#F1F3F7] hover:bg-[#0B2230] hover:text-[#38BDF8] cursor-pointer whitespace-nowrap"
                    >
                      {alt}
                    </button>
                  ))}
                </div>
              )}
            </span>
          );
        })}
      </div>
    </div>
  );
};
