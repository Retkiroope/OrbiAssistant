import React, { useEffect, useRef, useState } from 'react';
import type { ChatMessage, LangCode } from '../types';
import { tr } from '../lib/lang';

interface ChatViewProps {
  lang: LangCode;
  messages: ChatMessage[];
  empty?: React.ReactNode;
  onOpenSavedTrace: (traceKey: string) => void;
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
    <div className="bg-[#0B0D10] border border-[#252A34] rounded-[10px] overflow-hidden mt-1.5">
      <div className="bg-[#13161C] border-b border-[#232833] px-3 py-1.5 flex items-center justify-between">
        <span className="font-mono text-[11px] font-semibold text-[#959BA6]">{language || 'text'}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="bg-[#1C2029] border border-[#2D3340] hover:border-[#B6FF00] hover:text-[#B6FF00] rounded-[6px] px-2.5 py-0.5 text-[11px] font-semibold text-[#F1F3F5] cursor-pointer transition-colors"
        >
          {copied ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy', 'Kopioi')}
        </button>
      </div>
      <pre className="font-mono text-[12px] text-[#E6EBF2] p-3 overflow-x-auto whitespace-pre-wrap break-words leading-relaxed">
        {code}
      </pre>
    </div>
  );
};

const ThinkingAccordion: React.FC<{ text: string; lang: LangCode }> = ({ text, lang }) => {
  const [open, setOpen] = useState(false);
  const steps = text.split(/\n\n+/).filter((s) => s.trim()).length || 1;

  return (
    <div className="mb-1">
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        className="text-[11px] font-semibold text-[#8B919D] hover:text-[#F1F3F5] cursor-pointer py-0.5"
      >
        {open ? '▾' : '▸'} {tr(lang, `Thinking (${steps})`, `Ajattelu (${steps})`)}
      </button>
      {open && (
        <div className="mt-1 bg-[#101218] border border-[#20242D] rounded-[8px] px-2.5 py-2 text-[11px] text-[#959BA6] whitespace-pre-wrap leading-relaxed">
          {text}
        </div>
      )}
    </div>
  );
};

// Safe React-based inline markdown renderer (no raw HTML injection)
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
          className="text-[#B6FF00] underline hover:text-[#D9FF85]"
        >
          {m[2]}
        </a>
      );
    } else if (m[4]) {
      nodes.push(
        <code
          key={`${keyPrefix}_c${idx++}`}
          className="bg-[#1C222D] text-[#D8FF78] font-mono text-[12px] px-1.5 py-0.5 rounded-[5px]"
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
        <em key={`${keyPrefix}_i${idx++}`} className="text-[#D6DBE3]">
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
    <div className="text-[13px] text-[#E6EBF2] leading-[1.62] space-y-1">
      {lines.map((line, i) => {
        if (line.startsWith('### ')) {
          return (
            <div key={i} className="text-[13px] font-bold text-[#F1F3F5] pt-1.5">
              {renderInlineTokens(line.slice(4), `h3_${i}`)}
            </div>
          );
        }
        if (line.startsWith('## ')) {
          return (
            <div key={i} className="text-[14px] font-bold text-white pt-2">
              {renderInlineTokens(line.slice(3), `h2_${i}`)}
            </div>
          );
        }
        if (line.startsWith('# ')) {
          return (
            <div key={i} className="text-[15px] font-extrabold text-white pt-2">
              {renderInlineTokens(line.slice(2), `h1_${i}`)}
            </div>
          );
        }
        if (/^\s*[-*•]\s+/.test(line)) {
          const body = line.replace(/^\s*[-*•]\s+/, '');
          return (
            <div key={i} className="pl-2.5 flex gap-2">
              <span className="text-[#B6FF00] shrink-0">•</span>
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

export const ChatView: React.FC<ChatViewProps> = ({ lang, messages, empty, onOpenSavedTrace }) => {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight <= 96;
    if (nearBottom || messages.length <= 2) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    }
  }, [messages]);

  const copyMessage = (e: React.MouseEvent, msg: ChatMessage) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(msg.text).catch(() => {});
    setCopiedMsgId(msg.id);
    setTimeout(() => setCopiedMsgId(null), 1300);
  };

  return (
    <div
      ref={scrollRef}
      className="flex-1 min-h-0 overflow-y-auto flex flex-col"
    >
      {messages.length === 0 ? (
        empty ?? <div className="flex-1 flex flex-col items-center justify-center text-center px-6 py-10 gap-2 text-[#8B919D]">
          <div className="text-[13px] font-semibold text-[#CFD5DF]">
            {tr(lang, 'Ready for voice or chat', 'Valmiina puheelle tai tekstille')}
          </div>
          <p className="text-[12px] max-w-sm leading-relaxed">
            {tr(
              lang,
              'Type a message, click a Quick Bar shortcut, or hold the Orbi orb to speak. Try "timer 5 minutes", "dim lights", "15% of 280", or ask Gemini anything.',
              'Kirjoita viesti, klikkaa pikapalkin komentoa tai pidä Orbia pohjassa puhuaksesi. Kokeile "ajastin 5 minuuttia", "himmennä valot" tai kysy Geminiltä.'
            )}
          </p>
        </div>
      ) : (
        <div className="max-w-[860px] w-full mx-auto px-3 py-3 flex flex-col gap-2.5">
        {messages.map((msg) => {
          if (msg.role === 'user') {
            return (
              <div key={msg.id} className="flex justify-end orbi-fade-in">
                <div
                  title={msg.ts}
                  className="max-w-[78%] bg-[#1F2229] text-[#E8EAED] border border-[#B6FF00]/35 rounded-[16px] px-3.5 py-2.5 text-[15px] leading-[21px] whitespace-pre-wrap break-words select-text"
                >
                  {msg.text}
                </div>
              </div>
            );
          }

          if (msg.role === 'note') {
            return (
              <div key={msg.id} className="flex justify-center orbi-fade-in">
                <div className="px-2 py-0.5 text-[12px] italic text-[#8A9099] text-center select-text">
                  {msg.text}
                </div>
              </div>
            );
          }

          if (msg.role === 'warn') {
            return (
              <div key={msg.id} className="flex justify-center orbi-fade-in">
                <div className="w-full bg-[#241C0D] border border-[#5C4518] rounded-[10px] px-3 py-1.5 text-[12px] text-[#F59E0B]">
                  {msg.text}
                </div>
              </div>
            );
          }

          const isLocalTools = /^Orbi Tools\b/i.test(msg.model ?? '');
          const tagColor = isLocalTools
            ? 'text-[#4ADE80]'
            : msg.model?.includes('API') || msg.model?.includes('Free') || msg.model?.includes('OpenRouter')
              ? 'text-[#FFB020]'
              : 'text-[#B6FF00]';
          const segments = splitMarkdownCodeBlocks(msg.text);
          const hasSteps = Boolean(msg.traceKey && msg.stepCount && msg.stepCount > 0);

          return (
            <div key={msg.id} className="flex justify-start orbi-fade-in">
              <div
                onClick={() => {
                  if (hasSteps && msg.traceKey && !window.getSelection()?.toString()) {
                    onOpenSavedTrace(msg.traceKey);
                  }
                }}
                title={
                  hasSteps
                    ? tr(lang, 'Click to open saved steps for this answer', 'Klikkaa avataksesi tämän vastauksen vaiheet')
                    : undefined
                }
                className={`max-w-[92%] bg-[#16181D] border border-[#2A2E36] rounded-[16px] px-3.5 py-2.5 flex flex-col gap-1.5 transition-colors select-text text-[15px] leading-[21px] ${
                  hasSteps ? 'hover:border-[#A3E635]/40 cursor-pointer' : ''
                }`}
              >
                <div className="flex items-center gap-2 flex-wrap">
                  {msg.model && (
                    <span className={`text-[11px] font-bold flex items-center gap-1.5 ${tagColor}`}>
                      <span className="text-[8px]">●</span>
                      {msg.model}
                    </span>
                  )}
                  {msg.ts && <span className="text-[10px] text-[#8B919D]">· {msg.ts}</span>}
                  <div className="flex-1" />
                  {hasSteps && msg.traceKey && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onOpenSavedTrace(msg.traceKey!);
                      }}
                      className="bg-[#141D12] border border-[#A3E635]/35 hover:bg-[#1C2918] hover:border-[#A3E635] hover:text-[#D9FF85] rounded-[7px] px-2 py-0.5 font-mono text-[10px] font-bold text-[#A3E635] cursor-pointer transition-colors"
                    >
                      ✓ {msg.stepCount}{' '}
                      {tr(lang, msg.stepCount === 1 ? 'step' : 'steps', msg.stepCount === 1 ? 'vaihe' : 'vaihetta')}
                      {msg.totalDur && msg.totalDur > 0 ? ` · ${msg.totalDur.toFixed(1)}s` : ''} ↗
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={(e) => copyMessage(e, msg)}
                    className="text-[11px] font-semibold text-[#8B919D] hover:text-[#F1F3F5] px-1.5 py-0.5 rounded hover:bg-[#1E232F] cursor-pointer transition-colors"
                  >
                    {copiedMsgId === msg.id ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy', 'Kopioi')}
                  </button>
                </div>

                {msg.thinking && <ThinkingAccordion text={msg.thinking} lang={lang} />}

                {segments.map((seg, idx) =>
                  seg.type === 'code' ? (
                    <CodeBlockCard key={idx} code={seg.content} language={seg.language || 'code'} lang={lang} />
                  ) : (
                    <MarkdownText key={idx} text={seg.content} />
                  )
                )}
              </div>
            </div>
          );
        })}
        </div>
      )}
    </div>
  );
};
