import React, { useMemo, useState } from 'react';
import type { QuickItem } from '../bridge';
import type { LangCode } from '../types';
import { tr } from '../lib/lang';

export interface ToolBlock {
  id: string;
  label: string;
  labelFi: string;
  category: 'apps' | 'audio' | 'lights' | 'timers' | 'system' | 'utils';
  /** If set, clicking opens an inline parameter picker instead of immediately appending */
  param?: 'open_app' | 'close_app' | 'volume' | 'lights' | 'timer' | 'wait' | 'youtube' | 'google' | 'website' | 'settings' | 'note';
  /** Exact working OrbiTools command string for one-tap blocks */
  cmd?: string;
  /** Shown on main settings builder by default */
  common?: boolean;
}

export const ORBI_TOOL_BLOCKS: ToolBlock[] = [
  // Common Parameterized Blocks (shown on main builder by default)
  { id: 'open_app', label: 'Open app', labelFi: 'Avaa sovellus', category: 'apps', param: 'open_app', common: true },
  { id: 'volume_pct', label: 'Volume %', labelFi: 'Äänenvoim. %', category: 'audio', param: 'volume', common: true },
  { id: 'lights_ctl', label: 'Lights', labelFi: 'Valot', category: 'lights', param: 'lights', common: true },
  { id: 'timer_set', label: 'Timer', labelFi: 'Ajastin', category: 'timers', param: 'timer', common: true },
  { id: 'wait_sec', label: 'Wait', labelFi: 'Odota', category: 'timers', param: 'wait', common: true },

  // Common One-Tap Instant Blocks (shown on main builder by default)
  { id: 'play_pause', label: 'Play / Pause', labelFi: 'Toista / Tauko', category: 'audio', cmd: 'play pause', common: true },
  { id: 'mute', label: 'Mute', labelFi: 'Mykistä', category: 'audio', cmd: 'mute', common: true },
  { id: 'vol_up', label: 'Vol +10', labelFi: 'Ääni +10', category: 'audio', cmd: 'volume up', common: true },
  { id: 'vol_down', label: 'Vol −10', labelFi: 'Ääni −10', category: 'audio', cmd: 'volume down', common: true },
  { id: 'next_track', label: 'Next track', labelFi: 'Seuraava', category: 'audio', cmd: 'next track', common: true },
  { id: 'lights_toggle', label: 'Toggle lights', labelFi: 'Valot päälle/pois', category: 'lights', cmd: 'toggle lights', common: true },

  // Additional OrbiTools behind "More tools" (user can insert OR pin to main builder!)
  { id: 'close_app', label: 'Close app', labelFi: 'Sulje sovellus', category: 'apps', param: 'close_app' },
  { id: 'open_web', label: 'Open website', labelFi: 'Avaa sivusto', category: 'apps', param: 'website' },
  { id: 'youtube', label: 'YouTube search', labelFi: 'YouTube-haku', category: 'apps', param: 'youtube' },
  { id: 'google', label: 'Google search', labelFi: 'Google-haku', category: 'apps', param: 'google' },
  { id: 'win_settings', label: 'Windows Settings', labelFi: 'Windows-asetukset', category: 'system', param: 'settings' },
  { id: 'prev_track', label: 'Previous track', labelFi: 'Edellinen', category: 'audio', cmd: 'previous track' },
  { id: 'stop_music', label: 'Stop media', labelFi: 'Pysäytä media', category: 'audio', cmd: 'stop music' },
  { id: 'unmute', label: 'Unmute', labelFi: 'Äänet päälle', category: 'audio', cmd: 'unmute' },
  { id: 'min_win', label: 'Minimize window', labelFi: 'Pienennä ikkuna', category: 'apps', cmd: 'minimize window' },
  { id: 'max_win', label: 'Maximize window', labelFi: 'Suurenna ikkuna', category: 'apps', cmd: 'maximize window' },
  { id: 'show_desktop', label: 'Show desktop', labelFi: 'Näytä työpöytä', category: 'apps', cmd: 'show desktop' },
  { id: 'screenshot', label: 'Screenshot', labelFi: 'Kuvakaappaus', category: 'system', cmd: 'take screenshot' },
  { id: 'lock_pc', label: 'Lock PC', labelFi: 'Lukitse PC', category: 'system', cmd: 'lock screen' },
  { id: 'battery', label: 'Battery status', labelFi: 'Akun tila', category: 'system', cmd: 'battery status' },
  { id: 'clipboard', label: 'Read clipboard', labelFi: 'Lue leikepöytä', category: 'system', cmd: 'read clipboard' },
  { id: 'recycle_bin', label: 'Empty recycle bin', labelFi: 'Tyhjennä roskakori', category: 'system', cmd: 'empty recycle bin' },
  { id: 'time_now', label: 'What time is it', labelFi: 'Paljonko kello on', category: 'timers', cmd: 'what time is it' },
  { id: 'cancel_timers', label: 'Cancel timers', labelFi: 'Peruuta ajastimet', category: 'timers', cmd: 'cancel timers' },
  { id: 'remember_note', label: 'Remember note', labelFi: 'Tallenna muistiinpano', category: 'utils', param: 'note' },
  { id: 'show_notes', label: 'Show notes', labelFi: 'Näytä muistiinpanot', category: 'utils', cmd: 'show notes' },
  { id: 'flip_coin', label: 'Flip a coin', labelFi: 'Heitä kolikkoa', category: 'utils', cmd: 'flip a coin' },
  { id: 'roll_d20', label: 'Roll d20', labelFi: 'Heitä d20', category: 'utils', cmd: 'roll d20' },
];

const DEFAULT_QUICK: QuickItem[] = [
  { id: 'q_vdown', label: '−10', cmd: 'volume down', accent: 'neutral', trigger: '' },
  { id: 'q_vup', label: '+10', cmd: 'volume up', accent: 'neutral', trigger: '' },
  { id: 'q_mute', label: 'Mute', cmd: 'mute', accent: 'neutral', trigger: '' },
  { id: 'q_play', label: '⏯ Play', cmd: 'play pause', accent: 'lime', trigger: '' },
  { id: 'q_lights', label: '☀ Lights', cmd: 'toggle lights', accent: 'amber', trigger: '' },
  { id: 'q_t5', label: '+ 5m', cmd: 'timer 5 minutes', accent: 'neutral', trigger: '' },
  { id: 'q_t15', label: '+ 15m', cmd: 'timer 15 minutes', accent: 'neutral', trigger: '' },
];

const PINNED_BLOCKS_KEY = 'orbi_pinned_tool_blocks_v1';

function loadPinnedBlockIds(): string[] {
  try {
    const raw = localStorage.getItem(PINNED_BLOCKS_KEY);
    if (raw) {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) return arr.filter((x): x is string => typeof x === 'string');
    }
  } catch {
    // ignore storage errors
  }
  return [];
}

function savePinnedBlockIds(ids: string[]) {
  try {
    localStorage.setItem(PINNED_BLOCKS_KEY, JSON.stringify(ids));
  } catch {
    // ignore storage errors
  }
}

function splitSteps(cmd: string): string[] {
  return cmd
    .split(/\s*(?:,\s*(?:and\s+|then\s+)?|;|\s+and\s+then\s+|\s+then\s+|\s+and\s+)\s*/i)
    .map((s) => s.trim())
    .filter(Boolean);
}

function formatStepTag(step: string): string {
  const low = step.toLowerCase();
  const vol = low.match(/(?:set\s+)?volume(?:\s+to)?\s+(\d{1,3})/);
  if (vol) return `Vol ${vol[1]}%`;
  if (low === 'volume up') return 'Vol +10';
  if (low === 'volume down') return 'Vol −10';
  if (low === 'mute') return 'Mute';
  if (low === 'unmute') return 'Unmute';
  if (low === 'play pause') return 'Play / Pause';
  if (low === 'next track') return 'Next track';
  if (low === 'previous track') return 'Prev track';
  if (low === 'toggle lights') return 'Lights toggle';
  if (low === 'lights on') return 'Lights on';
  if (low === 'lights off') return 'Lights off';
  const wait = low.match(/^wait\s+(\d+)\s*s/);
  if (wait) return `Wait ${wait[1]}s`;
  const tm = low.match(/^timer\s+(\d+)\s*min/);
  if (tm) return `Timer ${tm[1]}m`;
  const open = step.match(/^open\s+(.+)$/i);
  if (open) return `Open ${open[1]}`;
  const close = step.match(/^close\s+(.+)$/i);
  if (close) return `Close ${close[1]}`;
  const yt = step.match(/^youtube\s+(.+)$/i);
  if (yt) return `YouTube: ${yt[1]}`;
  const gg = step.match(/^google\s+(.+)$/i);
  if (gg) return `Google: ${gg[1]}`;
  return step.length > 22 ? `${step.slice(0, 22)}…` : step;
}

const CATEGORY_LABELS: Record<ToolBlock['category'], [string, string]> = {
  apps: ['Apps & Web', 'Sovellukset & Web'],
  audio: ['Audio & Media', 'Ääni & Media'],
  lights: ['Smart Lights', 'Älyvalot'],
  timers: ['Timers & Wait', 'Ajastimet & Odota'],
  system: ['PC & System', 'PC & Järjestelmä'],
  utils: ['Utilities', 'Työkalut'],
};

interface QuickBarBuilderProps {
  lang: LangCode;
  items: QuickItem[];
  onSave: (items: QuickItem[]) => void;
  onTest?: (cmd: string) => void;
}

const inputCls =
  'bg-[#191C24] border border-[#2B3140] focus:border-[#B8FF00] rounded-[11px] px-3 py-1.5 text-[12.5px] text-[#F1F3F7] placeholder-[#646C7C] outline-none select-text transition-colors';

export const QuickBarBuilder: React.FC<QuickBarBuilderProps> = ({ lang, items, onSave, onTest }) => {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [labelIn, setLabelIn] = useState('');
  const [triggerIn, setTriggerIn] = useState('');
  const [accentIn, setAccentIn] = useState<QuickItem['accent']>('lime');
  const [stepChain, setStepChain] = useState<string[]>([]);

  const [activeParam, setActiveParam] = useState<ToolBlock['param'] | null>(null);
  const [showMore, setShowMore] = useState(false);
  const [pinnedExtra, setPinnedExtra] = useState<string[]>(() => loadPinnedBlockIds());

  // Parameter picker inputs
  const [appInput, setAppInput] = useState('');
  const [volVal, setVolVal] = useState(40);
  const [timerMin, setTimerMin] = useState('10');
  const [waitSec, setWaitSec] = useState('2');
  const [queryInput, setQueryInput] = useState('');
  const [webInput, setWebInput] = useState('');
  const [noteInput, setNoteInput] = useState('');

  const mainBlocks = useMemo(
    () => ORBI_TOOL_BLOCKS.filter((b) => b.common || pinnedExtra.includes(b.id)),
    [pinnedExtra]
  );

  const extraBlocks = useMemo(
    () => ORBI_TOOL_BLOCKS.filter((b) => !b.common),
    []
  );

  const togglePinBlock = (blockId: string) => {
    const next = pinnedExtra.includes(blockId)
      ? pinnedExtra.filter((id) => id !== blockId)
      : [...pinnedExtra, blockId];
    setPinnedExtra(next);
    savePinnedBlockIds(next);
  };

  const appendStep = (cmd: string) => {
    const clean = cmd.trim();
    if (!clean) return;
    setStepChain((prev) => (prev.length >= 8 ? prev : [...prev, clean]));
    setActiveParam(null);
    setAppInput('');
    setQueryInput('');
    setWebInput('');
    setNoteInput('');
  };

  const removeStep = (idx: number) => {
    setStepChain((prev) => prev.filter((_, i) => i !== idx));
  };

  const moveStep = (idx: number, delta: number) => {
    setStepChain((prev) => {
      const nxt = idx + delta;
      if (nxt < 0 || nxt >= prev.length) return prev;
      const copy = [...prev];
      [copy[idx], copy[nxt]] = [copy[nxt], copy[idx]];
      return copy;
    });
  };

  const handleBlockClick = (block: ToolBlock) => {
    if (block.param) {
      setActiveParam((cur) => (cur === block.param ? null : block.param!));
    } else if (block.cmd) {
      appendStep(block.cmd);
    }
  };

  const combinedCmd = stepChain.join(', ');

  const clearForm = () => {
    setEditingId(null);
    setLabelIn('');
    setTriggerIn('');
    setAccentIn('lime');
    setStepChain([]);
    setActiveParam(null);
  };

  const saveShortcut = () => {
    if (!combinedCmd) return;
    const autoLabel = formatStepTag(stepChain[0]);
    const label = (labelIn.trim() || autoLabel).slice(0, 24);
    const trigger = triggerIn.trim();
    let next: QuickItem[];
    if (editingId) {
      next = items.map((it) =>
        it.id === editingId ? { ...it, label, cmd: combinedCmd, accent: accentIn, trigger } : it
      );
    } else {
      next = [
        ...items,
        { id: `q_${Date.now()}`, label, cmd: combinedCmd, accent: accentIn, trigger },
      ];
    }
    onSave(next);
    clearForm();
  };

  const startEdit = (it: QuickItem) => {
    setEditingId(it.id);
    setLabelIn(it.label);
    setTriggerIn(it.trigger || '');
    setAccentIn(it.accent || 'lime');
    setStepChain(splitSteps(it.cmd));
    setActiveParam(null);
  };

  const moveItem = (idx: number, delta: number) => {
    const nxt = idx + delta;
    if (nxt < 0 || nxt >= items.length) return;
    const copy = [...items];
    [copy[idx], copy[nxt]] = [copy[nxt], copy[idx]];
    onSave(copy);
  };

  const deleteItem = (idx: number) => {
    const target = items[idx];
    if (target && target.id === editingId) clearForm();
    onSave(items.filter((_, i) => i !== idx));
  };

  const resetDefaults = () => {
    onSave(DEFAULT_QUICK.map((x) => ({ ...x })));
    clearForm();
  };

  const groupedExtra = useMemo(() => {
    const groups: Partial<Record<ToolBlock['category'], ToolBlock[]>> = {};
    for (const b of extraBlocks) {
      (groups[b.category] ||= []).push(b);
    }
    return groups;
  }, [extraBlocks]);

  return (
    <div className="flex flex-col gap-3 orbi-fade-in">
      {/* 1. Active Quick Bar Shortcuts */}
      <div className="bg-[#161922] border border-[#1E222D] rounded-[16px] p-3 flex flex-col gap-2">
        <div className="flex items-center justify-between gap-2">
          <div className="text-[10.5px] font-extrabold uppercase tracking-[1.1px] text-[#646C7C]">
            {tr(lang, 'ACTIVE SHORTCUTS', 'AKTIIVISET PIKAPAINIKKEET')} ({items.length})
          </div>
          <button
            type="button"
            onClick={resetDefaults}
            className="text-[11px] font-semibold text-[#969EAE] hover:text-[#B8FF00] cursor-pointer transition-colors"
          >
            {tr(lang, 'Reset defaults', 'Palauta oletukset')}
          </button>
        </div>

        {items.length === 0 ? (
          <div className="text-[12px] text-[#646C7C] py-2 text-center">
            {tr(lang, 'No shortcuts yet. Build one from blocks below.', 'Ei pikakomentoja vielä. Rakenna palikoista alla.')}
          </div>
        ) : (
          <div className="flex flex-col gap-1.5 max-h-[180px] overflow-y-auto pr-0.5">
            {items.map((it, idx) => (
              <div
                key={it.id}
                className={`flex items-center gap-1.5 rounded-[11px] px-2.5 py-1.5 border transition-colors ${
                  editingId === it.id
                    ? 'bg-[#1D2808]/60 border-[#B8FF00]/55'
                    : 'bg-[#12141A] border-[#1E222D]'
                }`}
              >
                <span className="text-[12px] font-bold text-[#F1F3F7] shrink-0 max-w-[100px] truncate">
                  {it.label}
                </span>
                <span className="text-[11px] font-mono text-[#969EAE] truncate flex-1 min-w-0">
                  {splitSteps(it.cmd).map(formatStepTag).join(' → ')}
                </span>
                <div className="flex items-center gap-0.5 shrink-0">
                  <button
                    type="button"
                    onClick={() => moveItem(idx, -1)}
                    disabled={idx === 0}
                    className="w-6 h-6 rounded-[7px] text-[10px] text-[#969EAE] hover:text-white hover:bg-[#191C24] disabled:opacity-30 cursor-pointer"
                    title={tr(lang, 'Move left', 'Siirrä vasemmalle')}
                  >
                    ◀
                  </button>
                  <button
                    type="button"
                    onClick={() => moveItem(idx, 1)}
                    disabled={idx === items.length - 1}
                    className="w-6 h-6 rounded-[7px] text-[10px] text-[#969EAE] hover:text-white hover:bg-[#191C24] disabled:opacity-30 cursor-pointer"
                    title={tr(lang, 'Move right', 'Siirrä oikealle')}
                  >
                    ▶
                  </button>
                  <button
                    type="button"
                    onClick={() => startEdit(it)}
                    className="w-6 h-6 rounded-[7px] text-[11px] text-[#969EAE] hover:text-[#B8FF00] hover:bg-[#191C24] cursor-pointer"
                    title={tr(lang, 'Edit', 'Muokkaa')}
                  >
                    ✎
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteItem(idx)}
                    className="w-6 h-6 rounded-[7px] text-[11px] text-[#969EAE] hover:text-[#FF5A6E] hover:bg-[#191C24] cursor-pointer"
                    title={tr(lang, 'Delete', 'Poista')}
                  >
                    ✕
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 2. Block-Based OrbiTools Combo Builder (Android v2.0 visual style, zero broken free-typing!) */}
      <div className="bg-[#161922] border border-[#1E222D] rounded-[16px] p-3.5 flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-[11.5px] font-extrabold uppercase tracking-[1.1px] text-[#B8FF00]">
            <span>⚡</span>
            <span>
              {editingId
                ? tr(lang, 'EDIT CUSTOM COMMAND', 'MUOKKAA PIKAKOMENTOA')
                : tr(lang, 'CUSTOM INSTANT COMMANDS', 'OMAT PIKAKOMENNOT')}
            </span>
          </div>
          {editingId && (
            <button
              type="button"
              onClick={clearForm}
              className="text-[11px] font-semibold text-[#969EAE] hover:text-[#F1F3F7] cursor-pointer"
            >
              {tr(lang, 'Cancel edit', 'Peruuta')}
            </button>
          )}
        </div>

        {/* Shortcut Name + Voice Trigger + Color */}
        <div className="grid grid-cols-1 gap-1.5">
          <div className="flex gap-1.5">
            <input
              value={labelIn}
              onChange={(e) => setLabelIn(e.target.value)}
              placeholder={tr(lang, 'Button name (e.g. Gaming)', 'Painikkeen nimi (esim. Pelitila)')}
              className={`${inputCls} flex-1 min-w-0`}
            />
            <select
              value={accentIn}
              onChange={(e) => setAccentIn(e.target.value as QuickItem['accent'])}
              className={`${inputCls} w-[82px] px-2`}
            >
              <option value="lime" className="bg-[#12141A]">lime</option>
              <option value="cyan" className="bg-[#12141A]">cyan</option>
              <option value="amber" className="bg-[#12141A]">amber</option>
              <option value="neutral" className="bg-[#12141A]">neutral</option>
            </select>
          </div>
          <input
            value={triggerIn}
            onChange={(e) => setTriggerIn(e.target.value)}
            placeholder={tr(lang, 'When I say or type… (optional voice trigger)', 'Kun sanon tai kirjoitan… (valinnainen)')}
            className={`${inputCls} w-full`}
          />
        </div>

        {/* Customizable Parameter Blocks (Lime-bordered pills matching Android v2.0!) */}
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] font-extrabold uppercase tracking-[1px] text-[#B8FF00]/90">
              {tr(lang, 'CUSTOMIZABLE BLOCKS (TAP TO PICK VALUE)', 'MUOKATTAVAT PALIKAT (VALITSE ARVO)')}
            </span>
            <button
              type="button"
              onClick={() => setShowMore((v) => !v)}
              className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border cursor-pointer transition-colors shrink-0 ${
                showMore
                  ? 'bg-[#1D2808] border-[#B8FF00]/65 text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7] hover:border-[#3D4559]'
              }`}
            >
              {showMore
                ? tr(lang, 'Hide more ▴', 'Piilota ▴')
                : tr(lang, `+ More tools (${extraBlocks.length})`, `+ Lisää (${extraBlocks.length})`)}
            </button>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {mainBlocks
              .filter((b) => Boolean(b.param))
              .map((b) => {
                const isSelected = activeParam === b.param;
                return (
                  <button
                    key={b.id}
                    type="button"
                    onClick={() => handleBlockClick(b)}
                    className={`rounded-full px-3 py-1 text-[11.5px] font-semibold border cursor-pointer transition-colors ${
                      isSelected
                        ? 'bg-[#26350B] border-[#B8FF00] text-[#B8FF00] shadow-[0_0_12px_rgba(184,255,0,0.18)]'
                        : 'bg-[#141A0C] border-[#B8FF00]/45 text-[#C8FF3A] hover:border-[#B8FF00] hover:bg-[#1D2808]'
                    }`}
                  >
                    + {lang === 'fi' ? b.labelFi : b.label}
                  </button>
                );
              })}
          </div>
        </div>

        {/* One-Tap Instant Actions (Clean neutral dark pills matching Android v2.0!) */}
        <div className="flex flex-col gap-1.5">
          <span className="text-[10px] font-extrabold uppercase tracking-[1px] text-[#646C7C]">
            {tr(lang, 'ONE-TAP INSTANT ACTIONS', 'YHDEN NAPAUTUKSEN TOIMINNOT')}
          </span>
          <div className="flex flex-wrap gap-1.5">
            {mainBlocks
              .filter((b) => !b.param)
              .map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => handleBlockClick(b)}
                  className="rounded-full px-3 py-1 text-[11.5px] font-semibold border bg-[#12141A] border-[#262C38] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer transition-colors"
                >
                  + {lang === 'fi' ? b.labelFi : b.label}
                </button>
              ))}
          </div>
        </div>

        {/* Inline Parameter Picker (only when a parameterized block is clicked) */}
        {activeParam && (
          <div className="bg-[#0A0B0E] border border-[#38BDF8]/45 rounded-[12px] p-2.5 flex flex-col gap-2 orbi-fade-in">
            {(activeParam === 'open_app' || activeParam === 'close_app') && (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {['Spotify', 'Chrome', 'Discord', 'Steam', 'VS Code', 'Notepad', 'Calculator', 'Explorer'].map((app) => (
                    <button
                      key={app}
                      type="button"
                      onClick={() => appendStep(`${activeParam === 'close_app' ? 'close' : 'open'} ${app}`)}
                      className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[9px] px-2.5 py-1 text-[11.5px] font-semibold text-[#F1F3F7] cursor-pointer"
                    >
                      {app}
                    </button>
                  ))}
                </div>
                <div className="flex gap-1.5">
                  <input
                    value={appInput}
                    onChange={(e) => setAppInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && appInput.trim()) {
                        appendStep(`${activeParam === 'close_app' ? 'close' : 'open'} ${appInput.trim()}`);
                      }
                    }}
                    placeholder={tr(lang, 'Other app name (e.g. Rob Run)…', 'Muu sovellus (esim. Rob Run)…')}
                    className={`${inputCls} flex-1 min-w-0`}
                  />
                  <button
                    type="button"
                    disabled={!appInput.trim()}
                    onClick={() => appendStep(`${activeParam === 'close_app' ? 'close' : 'open'} ${appInput.trim()}`)}
                    className="px-3 rounded-[10px] bg-[#B8FF00] disabled:bg-[#191C24] disabled:text-[#646C7C] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                  >
                    {tr(lang, 'Add', 'Lisää')}
                  </button>
                </div>
              </>
            )}

            {activeParam === 'volume' && (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {[0, 20, 40, 60, 80, 100].map((pct) => (
                    <button
                      key={pct}
                      type="button"
                      onClick={() => appendStep(`set volume to ${pct}`)}
                      className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[9px] px-2.5 py-1 text-[11.5px] font-mono font-bold text-[#F1F3F7] cursor-pointer"
                    >
                      {pct}%
                    </button>
                  ))}
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={volVal}
                    onChange={(e) => setVolVal(Number(e.target.value))}
                    className="orbi-slider flex-1"
                  />
                  <span className="font-mono text-[12px] font-bold text-[#B8FF00] w-10 text-right">{volVal}%</span>
                  <button
                    type="button"
                    onClick={() => appendStep(`set volume to ${volVal}`)}
                    className="px-3 py-1 rounded-[9px] bg-[#B8FF00] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                  >
                    {tr(lang, 'Add', 'Lisää')}
                  </button>
                </div>
              </>
            )}

            {activeParam === 'lights' && (
              <div className="flex flex-wrap gap-1.5">
                {[
                  [tr(lang, 'Toggle', 'Vaihda'), 'toggle lights'],
                  [tr(lang, 'Lights on', 'Valot päälle'), 'lights on'],
                  [tr(lang, 'Lights off', 'Valot pois'), 'lights off'],
                  ['Dim 30%', 'lights 30%'],
                  ['50%', 'lights 50%'],
                  ['100%', 'lights 100%'],
                ].map(([lbl, cmd]) => (
                  <button
                    key={cmd}
                    type="button"
                    onClick={() => appendStep(cmd)}
                    className="bg-[#191C24] border border-[#2B3140] hover:border-[#FFB020] hover:text-[#FFB020] rounded-[9px] px-2.5 py-1 text-[11.5px] font-semibold text-[#F1F3F7] cursor-pointer"
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            )}

            {activeParam === 'timer' && (
              <div className="flex flex-wrap items-center gap-1.5">
                {[1, 5, 10, 15, 30, 45].map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => appendStep(`timer ${m} ${m === 1 ? 'minute' : 'minutes'}`)}
                    className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[9px] px-2.5 py-1 text-[11.5px] font-mono font-bold text-[#F1F3F7] cursor-pointer"
                  >
                    {m}m
                  </button>
                ))}
                <input
                  type="number"
                  min={1}
                  max={240}
                  value={timerMin}
                  onChange={(e) => setTimerMin(e.target.value)}
                  className={`${inputCls} w-16 text-center`}
                />
                <button
                  type="button"
                  onClick={() => {
                    const n = Math.max(1, Math.min(240, Number(timerMin) || 5));
                    appendStep(`timer ${n} ${n === 1 ? 'minute' : 'minutes'}`);
                  }}
                  className="px-2.5 py-1 rounded-[9px] bg-[#B8FF00] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                >
                  {tr(lang, 'Add min', 'Lisää min')}
                </button>
              </div>
            )}

            {activeParam === 'wait' && (
              <div className="flex flex-wrap items-center gap-1.5">
                {[1, 2, 3, 5, 10].map((sec) => (
                  <button
                    key={sec}
                    type="button"
                    onClick={() => appendStep(`wait ${sec}s`)}
                    className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[9px] px-2.5 py-1 text-[11.5px] font-mono font-bold text-[#F1F3F7] cursor-pointer"
                  >
                    {sec}s
                  </button>
                ))}
                <input
                  type="number"
                  min={1}
                  max={30}
                  value={waitSec}
                  onChange={(e) => setWaitSec(e.target.value)}
                  className={`${inputCls} w-14 text-center`}
                />
                <button
                  type="button"
                  onClick={() => {
                    const n = Math.max(1, Math.min(30, Number(waitSec) || 2));
                    appendStep(`wait ${n}s`);
                  }}
                  className="px-2.5 py-1 rounded-[9px] bg-[#B8FF00] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                >
                  {tr(lang, 'Add sec', 'Lisää s')}
                </button>
              </div>
            )}

            {activeParam === 'website' && (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {['youtube.com', 'github.com', 'gmail.com', 'reddit.com'].map((site) => (
                    <button
                      key={site}
                      type="button"
                      onClick={() => appendStep(`open ${site}`)}
                      className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[9px] px-2.5 py-1 text-[11.5px] font-semibold text-[#F1F3F7] cursor-pointer"
                    >
                      {site}
                    </button>
                  ))}
                </div>
                <div className="flex gap-1.5">
                  <input
                    value={webInput}
                    onChange={(e) => setWebInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && webInput.trim()) appendStep(`open ${webInput.trim()}`);
                    }}
                    placeholder="example.com…"
                    className={`${inputCls} flex-1 min-w-0`}
                  />
                  <button
                    type="button"
                    disabled={!webInput.trim()}
                    onClick={() => appendStep(`open ${webInput.trim()}`)}
                    className="px-3 rounded-[10px] bg-[#B8FF00] disabled:bg-[#191C24] disabled:text-[#646C7C] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                  >
                    {tr(lang, 'Add', 'Lisää')}
                  </button>
                </div>
              </>
            )}

            {(activeParam === 'youtube' || activeParam === 'google') && (
              <div className="flex gap-1.5">
                <input
                  value={queryInput}
                  onChange={(e) => setQueryInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && queryInput.trim()) appendStep(`${activeParam} ${queryInput.trim()}`);
                  }}
                  placeholder={
                    activeParam === 'youtube'
                      ? tr(lang, 'YouTube search query…', 'YouTube-hakusana…')
                      : tr(lang, 'Google search query…', 'Google-hakusana…')
                  }
                  className={`${inputCls} flex-1 min-w-0`}
                />
                <button
                  type="button"
                  disabled={!queryInput.trim()}
                  onClick={() => appendStep(`${activeParam} ${queryInput.trim()}`)}
                  className="px-3 rounded-[10px] bg-[#B8FF00] disabled:bg-[#191C24] disabled:text-[#646C7C] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                >
                  {tr(lang, 'Add', 'Lisää')}
                </button>
              </div>
            )}

            {activeParam === 'settings' && (
              <div className="flex flex-wrap gap-1.5">
                {['Wi-Fi', 'Bluetooth', 'Display', 'Sound', 'Apps'].map((pg) => (
                  <button
                    key={pg}
                    type="button"
                    onClick={() => appendStep(`open ${pg.toLowerCase()} settings`)}
                    className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] rounded-[9px] px-2.5 py-1 text-[11.5px] font-semibold text-[#F1F3F7] cursor-pointer"
                  >
                    {pg}
                  </button>
                ))}
              </div>
            )}

            {activeParam === 'note' && (
              <div className="flex gap-1.5">
                <input
                  value={noteInput}
                  onChange={(e) => setNoteInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && noteInput.trim()) appendStep(`remember ${noteInput.trim()}`);
                  }}
                  placeholder={tr(lang, 'Note text to remember…', 'Tallennettava muistiinpano…')}
                  className={`${inputCls} flex-1 min-w-0`}
                />
                <button
                  type="button"
                  disabled={!noteInput.trim()}
                  onClick={() => appendStep(`remember ${noteInput.trim()}`)}
                  className="px-3 rounded-[10px] bg-[#B8FF00] disabled:bg-[#191C24] disabled:text-[#646C7C] text-[#0A0B0E] text-[11.5px] font-bold cursor-pointer"
                >
                  {tr(lang, 'Add', 'Lisää')}
                </button>
              </div>
            )}
          </div>
        )}

        {/* More OrbiTools Library (with Pin-to-Main ☆ toggle just like Android!) */}
        {showMore && (
          <div className="bg-[#0A0B0E] border border-[#1E222D] rounded-[13px] p-2.5 flex flex-col gap-2.5 max-h-[260px] overflow-y-auto orbi-fade-in">
            <div className="text-[11px] text-[#969EAE]">
              {tr(
                lang,
                'Tap a tool to add it now, or tap ★ to pin it to your main blocks above.',
                'Klikkaa työkalua lisätäksesi sen nyt, tai ★ kiinnittääksesi sen pääpalikoihin.'
              )}
            </div>
            {(Object.keys(groupedExtra) as ToolBlock['category'][]).map((cat) => {
              const list = groupedExtra[cat] || [];
              if (!list.length) return null;
              return (
                <div key={cat} className="flex flex-col gap-1">
                  <div className="text-[10px] font-extrabold uppercase tracking-[1px] text-[#646C7C]">
                    {lang === 'fi' ? CATEGORY_LABELS[cat][1] : CATEGORY_LABELS[cat][0]}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {list.map((b) => {
                      const isPinned = pinnedExtra.includes(b.id);
                      return (
                        <div
                          key={b.id}
                          className="inline-flex items-center rounded-[10px] bg-[#161922] border border-[#2B3140] overflow-hidden"
                        >
                          <button
                            type="button"
                            onClick={() => handleBlockClick(b)}
                            className="px-2 py-1 text-[11px] font-semibold text-[#F1F3F7] hover:text-[#B8FF00] cursor-pointer"
                          >
                            + {lang === 'fi' ? b.labelFi : b.label}
                          </button>
                          <button
                            type="button"
                            onClick={() => togglePinBlock(b.id)}
                            title={
                              isPinned
                                ? tr(lang, 'Unpin from main blocks', 'Poista pääpalikoista')
                                : tr(lang, 'Pin to main blocks', 'Kiinnitä pääpalikoihin')
                            }
                            className={`px-1.5 py-1 border-l border-[#2B3140] text-[11px] cursor-pointer transition-colors ${
                              isPinned ? 'text-[#B8FF00] bg-[#1D2808]' : 'text-[#646C7C] hover:text-[#FFB020]'
                            }`}
                          >
                            {isPinned ? '★' : '☆'}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Assembled Visual Block Chain (strictly built from verified OrbiTools blocks!) */}
        <div className="bg-[#0A0B0E] border border-[#1E222D] rounded-[12px] p-2.5 flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-extrabold uppercase tracking-[1px] text-[#646C7C]">
              {tr(lang, 'COMMAND CHAIN', 'KOMENTOKETJU')} ({stepChain.length}/8)
            </span>
            {stepChain.length > 0 && (
              <button
                type="button"
                onClick={() => setStepChain([])}
                className="text-[10.5px] font-semibold text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer"
              >
                {tr(lang, 'Clear steps', 'Tyhjennä')}
              </button>
            )}
          </div>

          {stepChain.length === 0 ? (
            <div className="text-[12px] text-[#646C7C] py-1">
              {tr(
                lang,
                'Tap OrbiTools blocks above to build a guaranteed working command or multi-step chain.',
                'Klikkaa OrbiTools-palikoita yllä rakentaaksesi varmasti toimivan komennon tai ketjun.'
              )}
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-1.5">
                {stepChain.map((st, idx) => (
                  <React.Fragment key={`${st}-${idx}`}>
                    {idx > 0 && <span className="text-[11px] text-[#646C7C] font-bold">→</span>}
                    <div className="inline-flex items-center gap-1 bg-[#1D2808] border border-[#B8FF00]/45 rounded-[9px] px-2 py-1 text-[11.5px] font-semibold text-[#B8FF00]">
                      <span className="font-mono text-[10px] text-[#B8FF00]/70">{idx + 1}.</span>
                      <span>{formatStepTag(st)}</span>
                      {stepChain.length > 1 && (
                        <>
                          <button
                            type="button"
                            onClick={() => moveStep(idx, -1)}
                            disabled={idx === 0}
                            className="text-[9px] text-[#969EAE] hover:text-white disabled:opacity-25 cursor-pointer pl-0.5"
                          >
                            ◀
                          </button>
                          <button
                            type="button"
                            onClick={() => moveStep(idx, 1)}
                            disabled={idx === stepChain.length - 1}
                            className="text-[9px] text-[#969EAE] hover:text-white disabled:opacity-25 cursor-pointer"
                          >
                            ▶
                          </button>
                        </>
                      )}
                      <button
                        type="button"
                        onClick={() => removeStep(idx)}
                        className="text-[10px] text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer pl-0.5"
                      >
                        ✕
                      </button>
                    </div>
                  </React.Fragment>
                ))}
              </div>
              <div className="text-[11px] font-mono text-[#646C7C] truncate">
                ✓ {combinedCmd}
              </div>
            </>
          )}
        </div>

        {/* Action Row: Test + Save */}
        <div className="flex items-center gap-2 pt-0.5">
          {onTest && (
            <button
              type="button"
              disabled={!combinedCmd}
              onClick={() => combinedCmd && onTest(combinedCmd)}
              className="h-8 px-3 rounded-[11px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 text-[12px] font-semibold text-[#F1F3F7] disabled:opacity-40 cursor-pointer transition-colors"
            >
              ▶ {tr(lang, 'Test', 'Testaa')}
            </button>
          )}
          <div className="flex-1" />
          <button
            type="button"
            disabled={!combinedCmd}
            onClick={saveShortcut}
            className="h-8 px-3.5 rounded-[11px] bg-[#B8FF00] hover:bg-[#C9FF3A] disabled:bg-[#191C24] disabled:text-[#646C7C] text-[#0A0B0E] text-[12px] font-bold cursor-pointer transition-colors"
          >
            {editingId
              ? tr(lang, 'Save shortcut', 'Tallenna muutokset')
              : tr(lang, '+ Add to Quick Bar', '+ Lisää pikapalkkiin')}
          </button>
        </div>
      </div>
    </div>
  );
};
