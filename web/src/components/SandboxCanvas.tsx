import React, { useMemo, useState } from 'react';
import type { LangCode } from '../types';
import { tr } from '../lib/lang';
import { Icon } from '../icons';

export interface SandboxArtifact {
  id: string;
  language: string;
  title: string;
  code: string;
  kind: 'html' | 'svg';
}

/**
 * Detects whether a fenced code block is a runnable HTML/SVG/web artifact
 * that can safely render inside a sandboxed <iframe sandbox="allow-scripts" />.
 */
export function detectSandboxArtifact(language: string, code: string, fallbackId: string): SandboxArtifact | null {
  const langNorm = (language || '').trim().toLowerCase();
  const trimmed = code.trim();
  if (!trimmed || trimmed.length < 18) return null;

  const isSvg =
    langNorm === 'svg' ||
    ((langNorm === '' || langNorm === 'xml' || langNorm === 'code') &&
      /^<svg[\s>]/i.test(trimmed) &&
      /<\/svg>\s*$/i.test(trimmed));

  if (isSvg) {
    const titleMatch = trimmed.match(/<title[^>]*>([^<]{1,64})<\/title>/i);
    return {
      id: fallbackId,
      language: 'svg',
      title: titleMatch?.[1]?.trim() || 'SVG Diagram',
      code: trimmed,
      kind: 'svg',
    };
  }

  const looksLikeHtmlDoc = /<!doctype\s+html|<html[\s>]/i.test(trimmed);
  const looksLikeWebApp =
    /<(canvas|svg|style|script|div|main|section|form|table|button)[\s>]/i.test(trimmed) &&
    /<\/[a-z][a-z0-9-]*>/i.test(trimmed);

  const isHtmlLang = langNorm === 'html' || langNorm === 'htm';
  const isUntaggedWeb = (langNorm === '' || langNorm === 'code') && looksLikeHtmlDoc;

  if ((isHtmlLang && (looksLikeHtmlDoc || looksLikeWebApp)) || isUntaggedWeb) {
    const titleMatch =
      trimmed.match(/<title[^>]*>([^<]{1,64})<\/title>/i) ||
      trimmed.match(/<h[1-3][^>]*>([^<]{1,64})<\/h[1-3]>/i);
    return {
      id: fallbackId,
      language: 'html',
      title: titleMatch?.[1]?.trim() || 'Interactive Preview',
      code: trimmed,
      kind: 'html',
    };
  }

  return null;
}

/**
 * Wraps SVG or HTML fragments in a clean dark responsive HTML5 shell while
 * passing full HTML documents through cleanly for sandboxed iframe srcDoc.
 */
export function buildSandboxSrcDoc(artifact: SandboxArtifact): string {
  const raw = artifact.code.trim();
  if (artifact.kind === 'svg') {
    return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 16px;
    width: 100%;
    min-height: 100%;
    background: #0A0B0E;
    color: #F1F3F7;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: system-ui, -apple-system, sans-serif;
  }
  svg {
    max-width: 100%;
    max-height: calc(100vh - 32px);
    height: auto;
    display: block;
  }
</style>
</head>
<body>${raw}</body>
</html>`;
  }

  if (/<!doctype\s+html|<html[\s>]/i.test(raw)) {
    return raw;
  }

  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 12px;
    background: #0A0B0E;
    color: #F1F3F7;
    font-family: system-ui, -apple-system, sans-serif;
  }
</style>
</head>
<body>${raw}</body>
</html>`;
}

export function downloadArtifactFile(artifact: SandboxArtifact): void {
  const isSvg = artifact.kind === 'svg';
  const ext = isSvg ? 'svg' : 'html';
  const mime = isSvg ? 'image/svg+xml;charset=utf-8' : 'text/html;charset=utf-8';
  const safeBase = artifact.title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40) || 'orbi-preview';
  const content = isSvg ? artifact.code : buildSandboxSrcDoc(artifact);
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${safeBase}.${ext}`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

interface SandboxCardProps {
  artifact: SandboxArtifact;
  lang: LangCode;
  compact?: boolean;
  onExpandSide?: (artifact: SandboxArtifact) => void;
}

/**
 * Inline Sandboxed Preview Card inside ChatView:
 * - Segmented Preview | Code toggle
 * - Reload, Copy Code, Download HTML/SVG, and Expand to Side Pane controls
 * - Strictly sandbox="allow-scripts" (NEVER allow-same-origin) so generated code
 *   cannot access window.pywebview or parent DOM/storage.
 */
export const SandboxCard: React.FC<SandboxCardProps> = ({
  artifact,
  lang,
  compact = false,
  onExpandSide,
}) => {
  const [view, setView] = useState<'preview' | 'code'>('preview');
  const [reloadNonce, setReloadNonce] = useState(0);
  const [copied, setCopied] = useState(false);

  const srcDoc = useMemo(() => buildSandboxSrcDoc(artifact), [artifact]);

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(artifact.code).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1400);
  };

  return (
    <div className="w-full bg-[#0D0F14] border border-[#2B3140] rounded-[14px] overflow-hidden mt-1.5">
      {/* Sandbox Header */}
      <div className="bg-[#12141A] border-b border-[#1E222D] px-2.5 py-2 flex items-center gap-2 flex-wrap">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="font-mono text-[10px] font-bold uppercase tracking-[0.8px] text-[#B8FF00] shrink-0">
            {artifact.language.toUpperCase()}
          </span>
          <span className="text-[#2B3140]" aria-hidden="true">·</span>
          <span className="text-[12px] font-semibold text-[#F1F3F7] truncate max-w-[170px]">
            {artifact.title}
          </span>
        </div>

        {/* Segmented Preview | Code toggle */}
        <div className="inline-flex items-center bg-[#0A0B0E] border border-[#1E222D] rounded-[9px] p-0.5 shrink-0">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setView('preview');
            }}
            className={`h-[24px] px-2.5 rounded-[7px] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors ${
              view === 'preview'
                ? 'bg-[#1D2808] text-[#B8FF00]'
                : 'text-[#969EAE] hover:text-[#F1F3F7]'
            }`}
          >
            <Icon name="play" size={11} />
            <span>{tr(lang, 'Preview', 'Esikatselu')}</span>
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setView('code');
            }}
            className={`h-[24px] px-2.5 rounded-[7px] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap transition-colors ${
              view === 'code'
                ? 'bg-[#191C24] text-[#F1F3F7]'
                : 'text-[#969EAE] hover:text-[#F1F3F7]'
            }`}
          >
            <Icon name="code" size={12} />
            <span>{tr(lang, 'Code', 'Koodi')}</span>
          </button>
        </div>

        <div className="flex-1 min-w-[4px]" />

        {/* Action controls: Reload, Copy, Download, Expand to Side Pane */}
        <div className="flex items-center gap-1 shrink-0">
          {view === 'preview' && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setReloadNonce((n) => n + 1);
              }}
              title={tr(lang, 'Reload preview', 'Lataa esikatselu uudelleen')}
              className="h-[26px] w-[26px] rounded-[8px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 hover:text-[#B8FF00] text-[#969EAE] flex items-center justify-center cursor-pointer"
            >
              <Icon name="refresh" size={13} />
            </button>
          )}
          <button
            type="button"
            onClick={handleCopy}
            title={tr(lang, 'Copy code', 'Kopioi koodi')}
            className="h-[26px] px-2 rounded-[8px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 hover:text-[#B8FF00] text-[#CFD5E2] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
          >
            <Icon name={copied ? 'check' : 'copy'} size={12} />
            <span>{copied ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              downloadArtifactFile(artifact);
            }}
            title={tr(lang, 'Download HTML', 'Lataa HTML')}
            className="h-[26px] w-[26px] rounded-[8px] bg-[#191C24] border border-[#2B3140] hover:border-[#38BDF8]/60 hover:text-[#38BDF8] text-[#969EAE] flex items-center justify-center cursor-pointer"
          >
            <Icon name="download" size={13} />
          </button>
          {onExpandSide && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onExpandSide(artifact);
              }}
              title={tr(lang, 'Expand to Side Pane', 'Avaa sivupaneeliin')}
              className="h-[26px] px-2 rounded-[8px] bg-[#1D2808] border border-[#B8FF00]/45 hover:border-[#B8FF00] text-[#B8FF00] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
            >
              <Icon name="panelRight" size={12} />
              {!compact && <span>{tr(lang, 'Side Pane', 'Sivupaneeli')}</span>}
            </button>
          )}
        </div>
      </div>

      {/* Body */}
      {view === 'preview' ? (
        <div className={`w-full bg-[#0A0B0E] ${compact ? 'h-[240px]' : 'h-[360px]'} relative`}>
          <iframe
            key={`${artifact.id}-${reloadNonce}`}
            title={artifact.title}
            sandbox="allow-scripts"
            referrerPolicy="no-referrer"
            srcDoc={srcDoc}
            className="w-full h-full border-0 block bg-[#0A0B0E]"
          />
        </div>
      ) : (
        <pre className="font-mono text-[12px] text-[#F1F3F7] p-3 max-h-[360px] overflow-auto whitespace-pre-wrap break-words leading-relaxed">
          {artifact.code}
        </pre>
      )}
    </div>
  );
};

/**
 * Full-height Sandboxed Preview inside the right DesktopSidePanel.
 */
export const SandboxSideBody: React.FC<{
  artifact: SandboxArtifact | null;
  lang: LangCode;
}> = ({ artifact, lang }) => {
  const [view, setView] = useState<'preview' | 'code'>('preview');
  const [reloadNonce, setReloadNonce] = useState(0);
  const [copied, setCopied] = useState(false);

  const srcDoc = useMemo(() => (artifact ? buildSandboxSrcDoc(artifact) : ''), [artifact]);

  if (!artifact) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-center px-6 py-12 gap-2">
        <div className="text-[14px] font-bold text-[#F1F3F7]">
          {tr(lang, 'No active canvas preview', 'Ei aktiivista esikatselua')}
        </div>
        <div className="text-[12.5px] text-[#969EAE] max-w-xs leading-relaxed">
          {tr(
            lang,
            'Click "Side Pane" on any HTML or SVG preview in chat to interact with it side-by-side.',
            'Klikkaa "Sivupaneeli" minkä tahansa HTML- tai SVG-esikatselun kohdalla avataksesi sen tähän.'
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col gap-2.5">
      <div className="flex items-center gap-2 flex-wrap shrink-0">
        <div className="min-w-0 flex-1">
          <div className="text-[13.5px] font-bold text-[#F1F3F7] truncate">{artifact.title}</div>
          <div className="text-[11px] font-mono text-[#969EAE]">
            {artifact.language.toUpperCase()} · {tr(lang, 'Isolated sandbox', 'Eristetty hiekkalaatikko')}
          </div>
        </div>

        <div className="inline-flex items-center bg-[#0A0B0E] border border-[#1E222D] rounded-[9px] p-0.5 shrink-0">
          <button
            type="button"
            onClick={() => setView('preview')}
            className={`h-[26px] px-2.5 rounded-[7px] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap ${
              view === 'preview' ? 'bg-[#1D2808] text-[#B8FF00]' : 'text-[#969EAE] hover:text-[#F1F3F7]'
            }`}
          >
            <Icon name="play" size={11} />
            <span>{tr(lang, 'Preview', 'Esikatselu')}</span>
          </button>
          <button
            type="button"
            onClick={() => setView('code')}
            className={`h-[26px] px-2.5 rounded-[7px] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap ${
              view === 'code' ? 'bg-[#191C24] text-[#F1F3F7]' : 'text-[#969EAE] hover:text-[#F1F3F7]'
            }`}
          >
            <Icon name="code" size={12} />
            <span>{tr(lang, 'Code', 'Koodi')}</span>
          </button>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {view === 'preview' && (
            <button
              type="button"
              onClick={() => setReloadNonce((n) => n + 1)}
              title={tr(lang, 'Reload', 'Lataa uudelleen')}
              className="h-[28px] w-[28px] rounded-[9px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 hover:text-[#B8FF00] text-[#969EAE] flex items-center justify-center cursor-pointer"
            >
              <Icon name="refresh" size={14} />
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              navigator.clipboard?.writeText(artifact.code).catch(() => {});
              setCopied(true);
              window.setTimeout(() => setCopied(false), 1400);
            }}
            title={tr(lang, 'Copy Code', 'Kopioi koodi')}
            className="h-[28px] px-2.5 rounded-[9px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 hover:text-[#B8FF00] text-[#F1F3F7] text-[11.5px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
          >
            <Icon name={copied ? 'check' : 'copy'} size={13} />
            <span>{copied ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
          </button>
          <button
            type="button"
            onClick={() => downloadArtifactFile(artifact)}
            title={tr(lang, 'Download HTML', 'Lataa HTML')}
            className="h-[28px] px-2.5 rounded-[9px] bg-[#191C24] border border-[#2B3140] hover:border-[#38BDF8]/60 hover:text-[#38BDF8] text-[#F1F3F7] text-[11.5px] font-semibold inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
          >
            <Icon name="download" size={13} />
            <span>{tr(lang, 'Download', 'Lataa')}</span>
          </button>
        </div>
      </div>

      <div className="flex-1 min-h-0 rounded-[14px] border border-[#2B3140] bg-[#0A0B0E] overflow-hidden">
        {view === 'preview' ? (
          <iframe
            key={`side-${artifact.id}-${reloadNonce}`}
            title={artifact.title}
            sandbox="allow-scripts"
            referrerPolicy="no-referrer"
            srcDoc={srcDoc}
            className="w-full h-full border-0 block bg-[#0A0B0E]"
          />
        ) : (
          <pre className="w-full h-full font-mono text-[12px] text-[#F1F3F7] p-3.5 overflow-auto whitespace-pre-wrap break-words leading-relaxed">
            {artifact.code}
          </pre>
        )}
      </div>
    </div>
  );
};
