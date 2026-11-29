import React, { useEffect, useRef, useState } from 'react';
import type { ChatMessage, LangCode, StepItem } from '../types';
import { tr } from '../lib/lang';
import { Icon } from '../icons';

interface ChatViewProps {
  lang: LangCode;
  messages: ChatMessage[];
  empty?: React.ReactNode;
  footer?: React.ReactNode;
  scrollKey?: number | string;
  onOpenSavedTrace: (traceKey: string) => void;
  onSpeakMessage?: (text: string) => void;
}

interface ParsedSegment {
  type: 'text' | 'code';
  content: string;
  language?: string;
}

function splitMarkdownCodeBlocks(raw: string): ParsedSegment[] {
  const segments: ParsedSegment[] = [];
  const regex = /```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(raw)) !== null) {
    const before = raw.slice(lastIndex, match.index).trim();
    if (before) segments.push({ type: 'text', content: before });
    segments.push({ type: 'code', language: match[1] || 'code', content: match[2].replace(/\n$/, '') });
    lastIndex = regex.lastIndex;
  }

  const tail = raw.slice(lastIndex).trim();
  if (tail || segments.length === 0) {
    segments.push({ type: 'text', content: tail || raw });
  }
  return segments;
}

const CodeBlockCard: React.FC<{ code: string; language: string; lang: LangCode }> = ({
  code,
  language,
  lang,
}) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(code).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 1400);
  };

  return (
    <div className="bg-[#0D0F14] border border-[#2B3140] rounded-[12px] overflow-hidden mt-1.5">
      <div className="bg-[#12141A] border-b border-[#1E222D] px-3 py-1.5 flex items-center justify-between">
        <span className="font-mono text-[11px] font-semibold text-[#969EAE]">{language || 'text'}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[7px] px-2.5 py-0.5 text-[11px] font-semibold text-[#F1F3F7] cursor-pointer transition-colors"
        >
          {copied ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy', 'Kopioi')}
        </button>
      </div>
      <pre className="font-mono text-[12px] text-[#F1F3F7] p-3 overflow-x-auto whitespace-pre-wrap break-words leading-relaxed">
        {code}
      </pre>
    </div>
  );
};

const ThoughtProcessAccordion: React.FC<{
  thinking?: string;
  steps?: StepItem[];
  lang: LangCode;
  onOpenSide?: () => void;
}> = ({ thinking, steps = [], lang, onOpenSide }) => {
  const [open, setOpen] = useState(false);
  const [openStepIds, setOpenStepIds] = useState<Record<string, boolean>>({});
  const toggleStep = (id: string) => setOpenStepIds((prev) => ({ ...prev, [id]: !prev[id] }));
  const thinkParas = thinking ? thinking.split(/\n\n+/).filter((s) => s.trim()).length : 0;
  const totalCount = steps.length > 0 ? steps.length : Math.max(1, thinkParas);
  const totalDur = steps.reduce((acc, s) => acc + (s.duration || 0), 0);
  const hasErr = steps.some((s) => s.status === 'error');
  const titleText = steps.length > 0
    ? tr(
        lang,
        `${totalCount} ${totalCount === 1 ? 'step' : 'steps'} completed${totalDur > 0 ? ` · ${totalDur.toFixed(1)}s` : ''}`,
        `${totalCount} ${totalCount === 1 ? 'vaihe' : 'vaihetta'} valmis${totalDur > 0 ? ` · ${totalDur.toFixed(1)}s` : ''}`
      )
    : tr(
        lang,
        `Thought process · ${totalCount} ${totalCount === 1 ? 'part' : 'parts'}`,
        `Ajattelu · ${totalCount} ${totalCount === 1 ? 'osa' : 'osaa'}`
      );

  return (
    <div className="w-full max-w-[90%] rounded-[14px] bg-[#12141A] border border-[#1E222D] hover:border-[#2B3140] overflow-hidden transition-colors">
      <div className="flex items-center gap-2 px-3 py-1.5">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            setOpen((v) => !v);
          }}
          className="flex-1 min-w-0 flex items-center gap-2 text-left cursor-pointer"
        >
          {steps.length > 0 ? (
            <span className={`text-[11px] font-extrabold shrink-0 ${hasErr ? 'text-[#FF5A6E]' : 'text-[#B8FF00]'}`} aria-hidden="true">
              {hasErr ? '✕' : '✓'}
            </span>
          ) : (
            <span className="text-[11px] text-[#FFB020] shrink-0" aria-hidden="true">✦</span>
          )}
          <span className="text-[12px] font-semibold text-[#CFD5E2] truncate whitespace-nowrap">
            {titleText}
          </span>
          <span className="text-[10.5px] text-[#969EAE] shrink-0 ml-auto">{open ? '▴' : '▾'}</span>
        </button>
        {onOpenSide && steps.length > 0 && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onOpenSide();
            }}
            title={tr(lang, 'Open Steps panel', 'Avaa vaiheet sivupaneelissa')}
            className="text-[10.5px] text-[#646C7C] hover:text-[#B8FF00] pl-1.5 border-l border-[#2B3140] cursor-pointer shrink-0"
          >
            ↗
          </button>
        )}
      </div>

      {open && (
        <div className="border-t border-[#1E222D] bg-[#0F1117] px-2.5 py-2 flex flex-col gap-2 max-h-[280px] overflow-y-auto orbi-fade-in">
          {steps.length > 0 && (
            <div className="flex flex-col gap-1">
              {steps.map((s, idx) => {
                const isErr = s.status === 'error';
                const sid = s.id || String(idx);
                const hasInfo = Boolean(s.detail || s.result || s.cmd);
                const isOpen = hasInfo && Boolean(openStepIds[sid]);
                const showCmd = Boolean(s.cmd && (!s.detail || !s.detail.includes(s.cmd)));
                return (
                  <div
                    key={sid}
                    className={`rounded-[9px] transition-colors ${
                      hasInfo ? 'hover:bg-[#161923]' : ''
                    } ${isOpen ? 'bg-[#141721]' : ''}`}
                  >
                    <button
                      type="button"
                      disabled={!hasInfo}
                      onClick={(e) => {
                        e.stopPropagation();
                        if (hasInfo) toggleStep(sid);
                      }}
                      className={`w-full flex items-start gap-2 px-1.5 py-1 text-[12px] leading-snug text-left ${
                        hasInfo ? 'cursor-pointer' : 'cursor-default'
                      }`}
                    >
                      <span
                        className={`w-[16px] h-[16px] rounded-full flex items-center justify-center text-[9.5px] font-extrabold shrink-0 mt-0.5 ${
                          isErr ? 'text-[#FF5A6E] bg-[#FF5A6E]/15' : 'text-[#B8FF00] bg-[#B8FF00]/15'
                        }`}
                      >
                        {isErr ? '✕' : '✓'}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-[#D6DCE8] font-medium whitespace-pre-wrap break-words">
                          <span className="font-mono text-[10.5px] text-[#646C7C] mr-1">{idx + 1}.</span>
                          {s.desc}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0 mt-0.5">
                        {s.duration > 0 && (
                          <span className="font-mono text-[10.5px] text-[#646C7C] tabular-nums">
                            {s.duration.toFixed(1)}s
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
                      <div className="ml-6 mr-1.5 mb-1.5 px-2.5 py-1.5 rounded-[8px] bg-[#0B0D12] border border-[#1E222D] flex flex-col gap-1 orbi-fade-in">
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
                            className={`text-[11px] whitespace-pre-wrap break-words pt-1 border-t border-[#1E222D] ${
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
          )}
          {thinking && (
            <div className="text-[11.5px] italic text-[#969EAE] whitespace-pre-wrap break-words leading-relaxed">
              {thinking}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

function renderInlineTokens(line: string, keyPrefix: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  const pattern = /(\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|`([^`]+)`|\*\*([^*]+)\*\*|\*([^*]+)\*)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let idx = 0;

  while ((m = pattern.exec(line)) !== null) {
    if (m.index > last) {
      nodes.push(<React.Fragment key={`${keyPrefix}_t${idx++}`}>{line.slice(last, m.index)}</React.Fragment>);
    }
    if (m[2] && m[3]) {
      nodes.push(
        <a
          key={`${keyPrefix}_a${idx++}`}
          href={m[3]}
          target="_blank"
          rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          className="text-[#B8FF00] underline hover:text-[#D9FF85]"
        >
          {m[2]}
        </a>
      );
    } else if (m[4]) {
      nodes.push(
        <code
          key={`${keyPrefix}_c${idx++}`}
          className="bg-[#191C24] text-[#D8FF78] font-mono text-[12px] px-1.5 py-0.5 rounded-[5px]"
        >
          {m[4]}
        </code>
      );
    } else if (m[5]) {
      nodes.push(
        <strong key={`${keyPrefix}_b${idx++}`} className="text-white font-bold">
          {m[5]}
        </strong>
      );
    } else if (m[6]) {
      nodes.push(
        <em key={`${keyPrefix}_i${idx++}`} className="text-[#CFD5E2]">
          {m[6]}
        </em>
      );
    }
    last = pattern.lastIndex;
  }

  if (last < line.length) {
    nodes.push(<React.Fragment key={`${keyPrefix}_end`}>{line.slice(last)}</React.Fragment>);
  }
  return nodes;
}

const MarkdownText: React.FC<{ text: string }> = ({ text }) => {
  const lines = text.split('\n');
  return (
    <div className="text-[14px] text-[#F1F3F7] leading-[1.6] space-y-1">
      {lines.map((line, i) => {
        if (line.startsWith('### ')) {
          return (
            <div key={i} className="text-[14px] font-bold text-[#F1F3F7] pt-1.5">
              {renderInlineTokens(line.slice(4), `h3_${i}`)}
            </div>
          );
        }
        if (line.startsWith('## ')) {
          return (
            <div key={i} className="text-[15px] font-bold text-white pt-2">
              {renderInlineTokens(line.slice(3), `h2_${i}`)}
            </div>
          );
        }
        if (line.startsWith('# ')) {
          return (
            <div key={i} className="text-[16px] font-extrabold text-white pt-2">
              {renderInlineTokens(line.slice(2), `h1_${i}`)}
            </div>
          );
        }
        if (/^\s*[-*•]\s+/.test(line)) {
          const body = line.replace(/^\s*[-*•]\s+/, '');
          return (
            <div key={i} className="pl-2.5 flex gap-2">
              <span className="text-[#B8FF00] shrink-0">•</span>
              <span className="flex-1">{renderInlineTokens(body, `li_${i}`)}</span>
            </div>
          );
        }
        if (/^\s*\d+\.\s+/.test(line)) {
          return (
            <div key={i} className="pl-1">
              {renderInlineTokens(line.trim(), `ol_${i}`)}
            </div>
          );
        }
        if (!line.trim()) {
          return <div key={i} className="h-1.5" />;
        }
        return <div key={i}>{renderInlineTokens(line, `p_${i}`)}</div>;
      })}
    </div>
  );
};

export const ChatView: React.FC<ChatViewProps> = ({
  lang,
  messages,
  empty,
  footer,
  scrollKey,
  onOpenSavedTrace,
  onSpeakMessage,
}) => {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight <= 140;
    if (nearBottom || messages.length <= 2) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    }
  }, [messages, footer, scrollKey]);

  const copyMessage = (e: React.MouseEvent, msg: ChatMessage) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(msg.text).catch(() => {});
    setCopiedMsgId(msg.id);
    setTimeout(() => setCopiedMsgId(null), 1300);
  };

  return (
    <div ref={scrollRef} className="flex-1 min-h-0 overflow-y-auto flex flex-col">
      {messages.length === 0 ? (
        empty ?? null
      ) : (
        <div className="w-full px-2 py-2 flex flex-col gap-3">
          {messages.map((msg) => {
            if (msg.role === 'user') {
              return (
                <div key={msg.id} className="flex justify-end orbi-fade-in">
                  <div
                    title={msg.ts}
                    className="max-w-[80%] bg-[#1D2808] text-[#F1F3F7] border border-[#B8FF00]/38 rounded-[20px] rounded-br-[6px] px-4 py-2.5 text-[14.5px] leading-[1.5] whitespace-pre-wrap break-words select-text"
                  >
                    {msg.text}
                  </div>
                </div>
              );
            }

            if (msg.role === 'note') {
              return (
                <div key={msg.id} className="flex justify-center orbi-fade-in">
                  <div className="bg-[#12141A] border border-[#1E222D] rounded-[12px] px-3 py-1 text-[11px] text-[#969EAE] text-center select-text">
                    {msg.text}
                  </div>
                </div>
              );
            }

            if (msg.role === 'warn') {
              return (
                <div key={msg.id} className="flex justify-center orbi-fade-in">
                  <div className="w-full bg-[#2B2009] border border-[#FFB020]/50 rounded-[14px] px-3.5 py-2 text-[12px] text-[#FFB020] select-text">
                    {msg.text}
                  </div>
                </div>
              );
            }

            // Model badge colors per Tactile Nocturne spec:
            // Lime for Gemini, Amber for Claude, Cyan for OpenRouter / Orbi Tools
            const mName = msg.model ?? '';
            const badgeStyle = /claude|opus|sonnet|haiku/i.test(mName)
              ? 'text-[#FFB020]'
              : /openrouter|orbi tools|local|deepseek|opencode/i.test(mName)
                ? 'text-[#38BDF8]'
                : 'text-[#B8FF00]';

            const segments = splitMarkdownCodeBlocks(msg.text);
            const hasThoughts = Boolean(msg.thinking || (msg.steps && msg.steps.length > 0));

            return (
              <div key={msg.id} className="flex flex-col items-start gap-1.5 orbi-fade-in">
                {hasThoughts && (
                  <ThoughtProcessAccordion
                    thinking={msg.thinking}
                    steps={msg.steps}
                    lang={lang}
                    onOpenSide={msg.steps?.length ? () => onOpenSavedTrace(msg.traceKey || msg.id) : undefined}
                  />
                )}
                <div className="max-w-[90%] bg-[#12141A] border border-[#1E222D] rounded-[20px] rounded-bl-[6px] px-4 py-3 flex flex-col gap-1.5 select-text">
                  {segments.map((seg, idx) =>
                    seg.type === 'code' ? (
                      <CodeBlockCard key={idx} code={seg.content} language={seg.language || 'code'} lang={lang} />
                    ) : (
                      <MarkdownText key={idx} text={seg.content} />
                    )
                  )}
                </div>

                {/* Subtle below-bubble footer: model badge + compact Copy & Speak icon buttons */}
                <div className="flex items-center gap-2 pl-2">
                  {msg.model && (
                    <span className={`inline-flex items-center gap-1 text-[11px] font-semibold whitespace-nowrap ${badgeStyle}`}>
                      <span className="text-[7px]">●</span>
                      {msg.model}
                    </span>
                  )}
                  {msg.ts && <span className="font-mono text-[10px] text-[#646C7C] tabular-nums">{msg.ts}</span>}
                  <button
                    type="button"
                    onClick={(e) => copyMessage(e, msg)}
                    title={tr(lang, 'Copy answer', 'Kopioi vastaus')}
                    className="h-[22px] px-1.5 rounded-[7px] text-[10.5px] font-semibold text-[#646C7C] hover:text-[#F1F3F7] hover:bg-[#191C24] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors"
                  >
                    <Icon name="copy" size={12} />
                    <span>{copiedMsgId === msg.id ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
                  </button>
                  {onSpeakMessage && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSpeakMessage(msg.text);
                      }}
                      title={tr(lang, 'Speak answer aloud', 'Lue vastaus ääneen')}
                      className="h-[22px] px-1.5 rounded-[7px] text-[10.5px] font-semibold text-[#646C7C] hover:text-[#38BDF8] hover:bg-[#0B2230]/60 inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors"
                    >
                      <Icon name="volume" size={12} />
                      <span>{tr(lang, 'Speak', 'Puhu')}</span>
                    </button>
                  )}
                </div>
              </div>
            );
          })}
          {footer}
        </div>
      )}
    </div>
  );
};
