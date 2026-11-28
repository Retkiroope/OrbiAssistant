import React, { useEffect, useRef, useState } from 'react';
import { Volume2 } from 'lucide-react';
import type { ChatMessage, LangCode } from '../types';
import { tr } from '../lib/lang';

interface ChatViewProps {
  lang: LangCode;
  messages: ChatMessage[];
  footer?: React.ReactNode;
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
        className="text-[11px] font-semibold text-[#969EAE] hover:text-[#F1F3F7] cursor-pointer py-0.5"
      >
        {open ? '▾' : '▸'} {tr(lang, `Thinking (${steps})`, `Ajattelu (${steps})`)}
      </button>
      {open && (
        <div className="mt-1 bg-[#0D0F14] border border-[#1E222D] rounded-[10px] px-2.5 py-2 text-[11px] text-[#969EAE] whitespace-pre-wrap leading-relaxed">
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
    <div className="text-[13.5px] text-[#F1F3F7] leading-[1.6] space-y-1">
      {lines.map((line, i) => {
        if (line.startsWith('### ')) {
          return (
            <div key={i} className="text-[13.5px] font-bold text-[#F1F3F7] pt-1.5">
              {renderInlineTokens(line.slice(4), `h3_${i}`)}
            </div>
          );
        }
        if (line.startsWith('## ')) {
          return (
            <div key={i} className="text-[14.5px] font-bold text-white pt-2">
              {renderInlineTokens(line.slice(3), `h2_${i}`)}
            </div>
          );
        }
        if (line.startsWith('# ')) {
          return (
            <div key={i} className="text-[15.5px] font-extrabold text-white pt-2">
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
  footer,
  onOpenSavedTrace,
  onSpeakMessage,
}) => {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight <= 110;
    if (nearBottom || messages.length <= 2) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    }
  }, [messages, footer]);

  const copyMessage = (e: React.MouseEvent, msg: ChatMessage) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(msg.text).catch(() => {});
    setCopiedMsgId(msg.id);
    setTimeout(() => setCopiedMsgId(null), 1300);
  };

  return (
    <div
      ref={scrollRef}
      className="flex-1 min-h-0 overflow-y-auto px-1.5 py-2 flex flex-col gap-3"
    >
      {messages.map((msg) => {
        if (msg.role === 'user') {
          return (
            <div key={msg.id} className="flex justify-end orbi-fade-in">
              <div
                title={msg.ts}
                className="max-w-[82%] bg-[#1D2808] text-[#F1F3F7] border border-[#B8FF00]/38 rounded-[20px] rounded-br-[6px] px-4 py-2.5 text-[13.5px] leading-[1.5] whitespace-pre-wrap break-words"
              >
                {msg.text}
              </div>
            </div>
          );
        }

        if (msg.role === 'note') {
          return (
            <div key={msg.id} className="flex justify-center orbi-fade-in">
              <div className="bg-[#12141A] border border-[#1E222D] rounded-[12px] px-3 py-1 text-[11px] text-[#969EAE] text-center">
                {msg.text}
              </div>
            </div>
          );
        }

        if (msg.role === 'warn') {
          return (
            <div key={msg.id} className="flex justify-center orbi-fade-in">
              <div className="w-full bg-[#2B2009] border border-[#FFB020]/50 rounded-[14px] px-3.5 py-2 text-[12px] text-[#FFB020]">
                {msg.text}
              </div>
            </div>
          );
        }

        const isLocalTools = msg.model === 'Orbi Tools';
        const tagColor = isLocalTools
          ? 'text-[#B8FF00]'
          : msg.model?.includes('Lite')
            ? 'text-[#38BDF8]'
            : 'text-[#FFB020]';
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
              className={`max-w-[92%] sm:max-w-[88%] bg-[#12141A] border border-[#1E222D] rounded-[20px] rounded-bl-[6px] px-4 py-3 flex flex-col gap-1.5 transition-colors ${
                hasSteps ? 'hover:border-[#B8FF00]/45 cursor-pointer' : ''
              }`}
            >
              <div className="flex items-center gap-2 flex-wrap">
                {msg.model && (
                  <span className={`text-[11px] font-bold flex items-center gap-1.5 ${tagColor}`}>
                    <span className="text-[8px]">●</span>
                    {msg.model}
                  </span>
                )}
                {msg.ts && <span className="text-[10px] text-[#646C7C]">· {msg.ts}</span>}
                <div className="flex-1" />
                {hasSteps && msg.traceKey && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onOpenSavedTrace(msg.traceKey!);
                    }}
                    className="bg-[#1D2808] border border-[#B8FF00]/40 hover:bg-[#26350B] hover:border-[#B8FF00] rounded-[9px] px-2 py-0.5 font-mono text-[10px] font-bold text-[#B8FF00] cursor-pointer transition-colors"
                  >
                    ✓ {msg.stepCount}{' '}
                    {tr(lang, msg.stepCount === 1 ? 'step' : 'steps', msg.stepCount === 1 ? 'vaihe' : 'vaihetta')}
                    {msg.totalDur && msg.totalDur > 0 ? ` · ${msg.totalDur.toFixed(1)}s` : ''} ↗
                  </button>
                )}
                {onSpeakMessage && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSpeakMessage(msg.text);
                    }}
                    title={tr(lang, 'Read aloud', 'Lue ääneen')}
                    className="text-[#969EAE] hover:text-[#38BDF8] p-1 rounded-[7px] hover:bg-[#191C24] cursor-pointer transition-colors"
                  >
                    <Volume2 className="w-3.5 h-3.5" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={(e) => copyMessage(e, msg)}
                  className="text-[11px] font-semibold text-[#969EAE] hover:text-[#F1F3F7] px-1.5 py-0.5 rounded-[7px] hover:bg-[#191C24] cursor-pointer transition-colors"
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
      {footer}
    </div>
  );
};
