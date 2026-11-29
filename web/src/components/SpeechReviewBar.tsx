import React, { useMemo, useState } from 'react';
import type { AutoFixPair } from '../bridge';
import type { LangCode } from '../types';
import { tr } from '../lib/lang';
import { Icon } from '../icons';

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
 * - Explicit Pencil Edit button and instant Send button — never steals keyboard focus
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
      className={`w-full bg-[#12141A] border border-[#38BDF8]/45 rounded-[15px] ${
        compact ? 'px-2.5 py-2' : 'px-3 py-2.5'
      } flex flex-col gap-2 shrink-0 orbi-fade-in`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-bold tracking-wide text-[#38BDF8] truncate">
          {tr(lang, 'Check before sending · tap words to fix', 'Tarkista ennen lähetystä · napauta sanoja')}
        </span>
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={onEdit}
            title={tr(lang, 'Edit text manually', 'Muokkaa tekstiä')}
            className="h-[26px] px-2.5 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 hover:text-[#B8FF00] text-[11px] font-semibold text-[#F1F3F7] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
          >
            <Icon name="edit" size={12} />
            <span>{tr(lang, 'Edit', 'Muokkaa')}</span>
          </button>
          <button
            type="button"
            onClick={onSend}
            className="h-[26px] px-2.5 rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E] text-[11px] font-bold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
          >
            <Icon name="send" size={11} />
            <span>{tr(lang, 'Send', 'Lähetä')}</span>
          </button>
          <button
            type="button"
            onClick={onDiscard}
            title={tr(lang, 'Discard speech draft', 'Hylkää luonnos')}
            className="w-[26px] h-[26px] rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E] hover:text-[#FF5A6E] text-[#969EAE] flex items-center justify-center cursor-pointer"
          >
            <Icon name="close" size={13} />
          </button>
        </div>
      </div>

      {/* Tap-a-word token stream */}
      <div className="flex flex-wrap items-center gap-y-1 text-[13.5px] leading-[1.55] text-[#F1F3F7] bg-[#0A0B0E]/60 border border-[#1E222D] rounded-[11px] px-2.5 py-1.5">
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
                className={`px-1 rounded-[5px] cursor-pointer transition-colors ${
                  isAutoFix
                    ? 'bg-[#1D2808]/70 border-b-2 border-[#B8FF00] text-[#D8FF78] hover:bg-[#1D2808]'
                    : 'bg-[#0B2230]/70 border-b-2 border-[#38BDF8] text-[#7DD3FC] hover:bg-[#0B2230]'
                }`}
              >
                {tok}
              </button>

              {openIdx === idx && (
                <div className="absolute left-0 bottom-full mb-1.5 z-40 min-w-[124px] bg-[#191C24] border border-[#2B3140] rounded-[12px] p-1 flex flex-col gap-0.5 shadow-xl orbi-fade-in">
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
