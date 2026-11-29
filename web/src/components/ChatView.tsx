import React, { useEffect, useRef, useState } from 'react';
import type { ChatMessage, LangCode, StepItem } from '../types';
import { tr } from '../lib/lang';
import { Icon } from '../icons';
import { stepCategoryIcon } from './InlineSteps';
import {
  SandboxCard,
  detectSandboxArtifact,
  type SandboxArtifact,
} from './SandboxCanvas';

interface ChatViewProps {
  lang: LangCode;
  messages: ChatMessage[];
  empty?: React.ReactNode;
  footer?: React.ReactNode;
  scrollKey?: number | string;
  onOpenSavedTrace: (traceKey: string) => void;
  onSpeakMessage?: (text: string) => void;
  onAskAi?: (prompt: string) => void;
  onOpenSandboxSide?: (artifact: SandboxArtifact) => void;
}

interface ParsedSegment {
  type: 'text' | 'code';
  content: string;
  language?: string;
}

function splitMarkdownCodeBlocks(raw: string): ParsedSegment[] {
  const segments: ParsedSegment[] = [];
  const regex = /```([a-zA-Z0-9_+-]*)[ \t]*\r?\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(raw)) !== null) {
    const before = raw.slice(lastIndex, match.index).trim();
    if (before) segments.push({ type: 'text', content: before });
    segments.push({
      type: 'code',
      language: match[1] || 'code',
      content: match[2].replace(/\r?\n$/, ''),
    });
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
    window.setTimeout(() => setCopied(false), 1400);
  };

  return (
    <div className="bg-[#0D0F14] border border-[#2B3140] rounded-[13px] overflow-hidden mt-1.5">
      <div className="bg-[#12141A] border-b border-[#1E222D] px-3 py-1.5 flex items-center justify-between gap-2">
        <span className="font-mono text-[10.5px] font-bold uppercase tracking-[0.8px] text-[#969EAE]">
          {(language || 'code').toUpperCase()}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[8px] px-2.5 py-0.5 text-[11px] font-semibold text-[#F1F3F7] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors"
        >
          <Icon name={copied ? 'check' : 'copy'} size={11} />
          <span>{copied ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
        </button>
      </div>
      <pre className="font-mono text-[12px] text-[#F1F3F7] p-3 overflow-x-auto whitespace-pre-wrap break-words leading-relaxed">
        {code}
      </pre>
    </div>
  );
};

/**
 * Collapsible Thinking & Steps block embedded cleanly at the top of completed assistant bubbles
 * (matches Android's CollapsibleThinkingBlock).
 */
const CollapsibleThinkingBlock: React.FC<{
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
  const titleText =
    steps.length > 0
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
    <div className="w-full rounded-[12px] bg-[#0D0F14] border border-[#1E222D] hover:border-[#2B3140] overflow-hidden transition-colors mb-1">
      <div className="flex items-center gap-2 px-2.5 py-1.5">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            setOpen((v) => !v);
          }}
          className="flex-1 min-w-0 flex items-center gap-2 text-left cursor-pointer"
        >
          {steps.length > 0 ? (
            <span
              className={`text-[11px] font-extrabold shrink-0 ${hasErr ? 'text-[#FF5A6E]' : 'text-[#B8FF00]'}`}
              aria-hidden="true"
            >
              {hasErr ? '✕' : '✓'}
            </span>
          ) : (
            <span className="text-[11px] text-[#FFB020] shrink-0" aria-hidden="true">
              ✦
            </span>
          )}
          <span className="text-[12px] font-semibold text-[#CFD5E2] truncate whitespace-nowrap tabular-nums">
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
            className="text-[11px] font-bold text-[#646C7C] hover:text-[#B8FF00] pl-2 border-l border-[#2B3140] cursor-pointer shrink-0"
          >
            ↗
          </button>
        )}
      </div>

      {open && (
        <div className="border-t border-[#1E222D] bg-[#0A0B0E] px-2.5 py-2 flex flex-col gap-2 max-h-[280px] overflow-y-auto orbi-fade-in">
          {steps.length > 0 && (
            <div className="flex flex-col gap-1">
              {steps.map((s, idx) => {
                const isErr = s.status === 'error';
                const cat = stepCategoryIcon(s);
                const sid = s.id || String(idx);
                const hasInfo = Boolean(s.detail || s.result || s.cmd);
                const isOpen = hasInfo && Boolean(openStepIds[sid]);
                const showCmd = Boolean(s.cmd && (!s.detail || !s.detail.includes(s.cmd)));
                return (
                  <div
                    key={sid}
                    className={`rounded-[9px] transition-colors ${hasInfo ? 'hover:bg-[#191C24]' : ''} ${
                      isOpen ? 'bg-[#191C24]/80' : ''
                    }`}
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
                      <span className={`shrink-0 mt-0.5 ${isErr ? 'text-[#FF5A6E]' : cat.color}`}>
                        <Icon name={cat.icon} size={13} />
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-[#D6DCE8] font-medium whitespace-pre-wrap break-words">
                          <span className="font-mono text-[10.5px] text-[#646C7C] mr-1 tabular-nums">{idx + 1}.</span>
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
                      <div className="ml-6 mr-1.5 mb-1.5 px-2.5 py-1.5 rounded-[8px] bg-[#12141A] border border-[#1E222D] flex flex-col gap-1 orbi-fade-in">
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
      // Strictly allow https?:// links only (blocks javascript: and data:)
      nodes.push(
        <a
          key={`${keyPrefix}_a${idx++}`}
          href={m[3]}
          target="_blank"
          rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          className="text-[#B8FF00] underline decoration-[#B8FF00]/50 hover:text-[#D9FF85] hover:decoration-[#B8FF00]"
        >
          {m[2]}
        </a>
      );
    } else if (m[4]) {
      nodes.push(
        <code
          key={`${keyPrefix}_c${idx++}`}
          className="bg-[#191C24] border border-[#2B3140]/70 text-[#D8FF78] font-mono text-[12px] px-1.5 py-0.5 rounded-[6px]"
        >
          {m[4]}
        </code>
      );
    } else if (m[5]) {
      nodes.push(
        <strong key={`${keyPrefix}_b${idx++}`} className="text-white font-semibold">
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

function splitTableRow(line: string): string[] {
  const cleaned = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return cleaned.split('|').map((c) => c.trim());
}

function isTableSeparator(line: string): boolean {
  const t = line.trim();
  if (!t.includes('|') || !t.includes('-')) return false;
  const cells = splitTableRow(t);
  return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c));
}

const MarkdownText: React.FC<{ text: string; compact?: boolean }> = ({ text, compact = false }) => {
  const lines = text.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Markdown table: header row + separator row + 0..N body rows
    if (
      line.includes('|') &&
      i + 1 < lines.length &&
      isTableSeparator(lines[i + 1])
    ) {
      const headers = splitTableRow(line);
      const rows: string[][] = [];
      let j = i + 2;
      while (j < lines.length && lines[j].trim().includes('|') && !/^\s*$/.test(lines[j])) {
        rows.push(splitTableRow(lines[j]));
        j++;
      }
      blocks.push(
        <div
          key={`tbl_${i}`}
          className="w-full overflow-x-auto rounded-[11px] border border-[#2B3140] bg-[#0D0F14] my-1.5"
        >
          <table className="w-full border-collapse text-left text-[12.5px] tabular-nums">
            <thead>
              <tr className="bg-[#191C24] border-b border-[#2B3140]">
                {headers.map((h, ci) => (
                  <th
                    key={ci}
                    className="px-3 py-2 font-semibold text-[#F1F3F7] whitespace-nowrap"
                  >
                    {renderInlineTokens(h, `th_${i}_${ci}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => (
                <tr
                  key={ri}
                  className="border-b border-[#1E222D] last:border-b-0 hover:bg-[#191C24]/50 transition-colors"
                >
                  {headers.map((_, ci) => (
                    <td key={ci} className="px-3 py-1.5 text-[#D6DCE8] align-top">
                      {renderInlineTokens(r[ci] ?? '', `td_${i}_${ri}_${ci}`)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      i = j;
      continue;
    }

    if (/^\s*---+\s*$/.test(line)) {
      blocks.push(<hr key={`hr_${i}`} className="border-0 border-t border-[#1E222D] my-2" />);
      i++;
      continue;
    }

    if (line.startsWith('### ')) {
      blocks.push(
        <h3 key={`h3_${i}`} className="text-[14px] font-bold text-[#F1F3F7] pt-1.5 leading-snug">
          {renderInlineTokens(line.slice(4), `h3_${i}`)}
        </h3>
      );
      i++;
      continue;
    }
    if (line.startsWith('## ')) {
      blocks.push(
        <h2 key={`h2_${i}`} className="text-[15.5px] font-bold text-white pt-2 leading-snug">
          {renderInlineTokens(line.slice(3), `h2_${i}`)}
        </h2>
      );
      i++;
      continue;
    }
    if (line.startsWith('# ')) {
      blocks.push(
        <h1 key={`h1_${i}`} className="text-[17px] font-extrabold text-white pt-2 leading-snug">
          {renderInlineTokens(line.slice(2), `h1_${i}`)}
        </h1>
      );
      i++;
      continue;
    }

    if (/^\s*>\s?/.test(line)) {
      const body = line.replace(/^\s*>\s?/, '');
      blocks.push(
        <div
          key={`bq_${i}`}
          className="px-3 py-1.5 rounded-[10px] bg-[#191C24]/60 border border-[#2B3140] text-[13px] text-[#CFD5E2] italic"
        >
          {renderInlineTokens(body, `bq_${i}`)}
        </div>
      );
      i++;
      continue;
    }

    if (/^\s*[-*•]\s+/.test(line)) {
      const body = line.replace(/^\s*[-*•]\s+/, '');
      blocks.push(
        <div key={`li_${i}`} className="pl-2 flex items-start gap-2.5">
          <span
            className="w-[5px] h-[5px] rounded-full bg-[#B8FF00] shrink-0 mt-[9px]"
            aria-hidden="true"
          />
          <span className="flex-1 min-w-0 break-words">{renderInlineTokens(body, `li_${i}`)}</span>
        </div>
      );
      i++;
      continue;
    }

    const olMatch = line.match(/^\s*(\d+)\.\s+(.*)$/);
    if (olMatch) {
      blocks.push(
        <div key={`ol_${i}`} className="pl-1 flex items-start gap-2">
          <span className="font-mono text-[12px] font-semibold text-[#B8FF00]/85 tabular-nums shrink-0 min-w-[18px] mt-[2px]">
            {olMatch[1]}.
          </span>
          <span className="flex-1 min-w-0 break-words">{renderInlineTokens(olMatch[2], `ol_${i}`)}</span>
        </div>
      );
      i++;
      continue;
    }

    if (!line.trim()) {
      blocks.push(<div key={`sp_${i}`} className="h-1.5" />);
      i++;
      continue;
    }

    blocks.push(
      <div key={`p_${i}`} className="break-words">
        {renderInlineTokens(line, `p_${i}`)}
      </div>
    );
    i++;
  }

  return (
    <div className={`${compact ? 'text-[13.5px]' : 'text-[14px]'} text-[#F1F3F7] leading-[1.6] space-y-1 min-w-0`}>
      {blocks}
    </div>
  );
};

/**
 * Shared rich assistant message renderer (Markdown + Code Cards + Inline Sandboxed Previews).
 * Used in both full ChatView and the floating popup.
 */
export const RichMessageBody: React.FC<{
  text: string;
  msgId: string;
  lang: LangCode;
  compact?: boolean;
  onOpenSandboxSide?: (artifact: SandboxArtifact) => void;
}> = ({ text, msgId, lang, compact = false, onOpenSandboxSide }) => {
  const segments = splitMarkdownCodeBlocks(text);
  return (
    <div className="flex flex-col gap-1.5 min-w-0 w-full">
      {segments.map((seg, idx) => {
        if (seg.type !== 'code') {
          return <MarkdownText key={idx} text={seg.content} compact={compact} />;
        }
        const artifact = detectSandboxArtifact(seg.language || '', seg.content, `${msgId}-art-${idx}`);
        if (artifact) {
          return (
            <SandboxCard
              key={idx}
              artifact={artifact}
              lang={lang}
              compact={compact}
              onExpandSide={onOpenSandboxSide}
            />
          );
        }
        return <CodeBlockCard key={idx} code={seg.content} language={seg.language || 'code'} lang={lang} />;
      })}
    </div>
  );
};

export function providerBadgeColor(modelName: string): string {
  const m = modelName || '';
  if (/orbi tools|orbi:tools/i.test(m)) return 'text-[#34D399]'; // Emerald = Orbi Tools
  if (/openrouter/i.test(m)) return 'text-[#38BDF8]'; // Cyan = OpenRouter
  if (/claude|opus|sonnet|haiku|local|qwen|llama|gemma|ollama/i.test(m)) return 'text-[#FFB020]'; // Amber = Claude / Local
  return 'text-[#B8FF00]'; // Lime = Gemini / Antigravity
}

export function isInstantToolReply(modelName?: string): boolean {
  return /orbi tools|orbi:tools/i.test(modelName || '');
}

export const ChatView: React.FC<ChatViewProps> = ({
  lang,
  messages,
  empty,
  footer,
  scrollKey,
  onOpenSavedTrace,
  onSpeakMessage,
  onAskAi,
  onOpenSandboxSide,
}) => {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight <= 160;
    if (nearBottom || messages.length <= 2) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    }
  }, [messages, footer, scrollKey]);

  const copyMessage = (e: React.MouseEvent, msg: ChatMessage) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(msg.text).catch(() => {});
    setCopiedMsgId(msg.id);
    window.setTimeout(() => setCopiedMsgId(null), 1300);
  };

  return (
    <div ref={scrollRef} className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden flex flex-col">
      {messages.length === 0 ? (
        empty ?? null
      ) : (
        <div className="w-full px-2 py-2 flex flex-col gap-3">
          {messages.map((msg, msgIdx) => {
            if (msg.role === 'user') {
              return (
                <div key={msg.id} className="flex justify-end orbi-fade-in">
                  <div
                    title={msg.ts}
                    className="max-w-[82%] bg-[#1D2808] text-[#F1F3F7] border border-[#B8FF00]/38 rounded-[20px] rounded-br-[6px] px-4 py-2.5 text-[14.5px] leading-[1.5] whitespace-pre-wrap break-words select-text"
                  >
                    {msg.text}
                  </div>
                </div>
              );
            }

            if (msg.role === 'note') {
              return (
                <div key={msg.id} className="flex justify-center orbi-fade-in">
                  <div className="bg-[#191C24]/60 border border-[#1E222D] rounded-[12px] px-3 py-1 text-[11.5px] italic text-[#969EAE] text-center select-text">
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

            const badgeStyle = providerBadgeColor(msg.model ?? '');
            const hasThoughts = Boolean(msg.thinking || (msg.steps && msg.steps.length > 0));
            const instantReply = isInstantToolReply(msg.model);
            const hasRichBlock =
              splitMarkdownCodeBlocks(msg.text).some(
                (seg, idx) =>
                  seg.type === 'code' &&
                  Boolean(detectSandboxArtifact(seg.language || '', seg.content, `${msg.id}-w-${idx}`))
              ) || /^\|.+\|\s*$/m.test(msg.text);
            let prevUserPrompt = '';
            if (instantReply) {
              for (let k = msgIdx - 1; k >= 0; k--) {
                if (messages[k].role === 'user') {
                  prevUserPrompt = messages[k].text;
                  break;
                }
              }
            }

            return (
              <div key={msg.id} className="flex flex-col items-start gap-1.5 orbi-fade-in min-w-0">
                <div
                  className={`${
                    hasRichBlock ? 'w-[92%]' : 'max-w-[92%] w-fit'
                  } min-w-0 bg-[#12141A] border border-[#1E222D] rounded-[20px] rounded-bl-[6px] px-4 py-3 flex flex-col gap-1.5 select-text`}
                >
                  {hasThoughts && (
                    <CollapsibleThinkingBlock
                      thinking={msg.thinking}
                      steps={msg.steps}
                      lang={lang}
                      onOpenSide={msg.steps?.length ? () => onOpenSavedTrace(msg.traceKey || msg.id) : undefined}
                    />
                  )}
                  <RichMessageBody
                    text={msg.text}
                    msgId={msg.id}
                    lang={lang}
                    onOpenSandboxSide={onOpenSandboxSide}
                  />
                </div>

                {/* Clean Action Row Under Assistant Bubble */}
                <div className="flex items-center gap-2 pl-2 flex-wrap">
                  {msg.model && (
                    <span className={`inline-flex items-center gap-1.5 text-[11px] font-semibold whitespace-nowrap ${badgeStyle}`}>
                      <span className="w-[5px] h-[5px] rounded-full bg-current shrink-0" aria-hidden="true" />
                      {msg.model}
                    </span>
                  )}
                  {msg.ts && (
                    <span className="font-mono text-[10.5px] text-[#646C7C] tabular-nums">{msg.ts}</span>
                  )}
                  <button
                    type="button"
                    onClick={(e) => copyMessage(e, msg)}
                    title={tr(lang, 'Copy answer', 'Kopioi vastaus')}
                    className="h-[22px] px-1.5 rounded-[7px] text-[10.5px] font-semibold text-[#969EAE] hover:text-[#F1F3F7] hover:bg-[#191C24] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors"
                  >
                    <Icon name={copiedMsgId === msg.id ? 'check' : 'copy'} size={12} />
                    <span>{copiedMsgId === msg.id ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
                  </button>
                  {onSpeakMessage && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSpeakMessage(msg.text);
                      }}
                      title={tr(lang, 'Read aloud', 'Lue ääneen')}
                      className="h-[22px] px-1.5 rounded-[7px] text-[10.5px] font-semibold text-[#969EAE] hover:text-[#38BDF8] hover:bg-[#0B2230]/60 inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors"
                    >
                      <Icon name="volume" size={12} />
                      <span>{tr(lang, 'Read Aloud', 'Lue ääneen')}</span>
                    </button>
                  )}
                  {instantReply && prevUserPrompt && onAskAi && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onAskAi(prevUserPrompt);
                      }}
                      title={tr(lang, 'Send this prompt to the active AI model instead', 'Lähetä tämä pyyntö aktiiviselle tekoälymallille')}
                      className="h-[22px] px-2 rounded-full bg-[#1D2808] border border-[#B8FF00]/45 hover:border-[#B8FF00] text-[#B8FF00] text-[10.5px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors"
                    >
                      <span>✦</span>
                      <span>{tr(lang, 'Ask AI', 'Kysy AI:lta')}</span>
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
