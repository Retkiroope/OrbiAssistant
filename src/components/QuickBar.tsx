import React, { useMemo, useState } from 'react';
import type { ActiveTimer, LangCode, QuickAccent, QuickBarItem } from '../types';
import { DEFAULT_QUICK_ITEMS } from '../lib/combos';
import { formatMmSs, tr } from '../lib/lang';

interface QuickBarProps {
  lang: LangCode;
  items: QuickBarItem[];
  timers: ActiveTimer[];
  centered?: boolean;
  onRunCommand: (cmd: string) => void;
  onSaveItems: (items: QuickBarItem[]) => void;
  onToggleTimerPause: (id: string) => void;
  onAddTimerSeconds: (id: string, sec: number) => void;
  onRemoveTimer: (id: string) => void;
}

const ACCENT_CLASSES: Record<QuickAccent, string> = {
  neutral:
    'bg-[#12141A] border-[#2B3140] text-[#F1F3F7] hover:bg-[#191C24] hover:border-[#B8FF00]/55 hover:text-[#B8FF00]',
  lime:
    'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00] hover:bg-[#26350B] hover:border-[#B8FF00]',
  amber:
    'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020] hover:bg-[#38290C] hover:border-[#FFB020]',
  cyan:
    'bg-[#0B2230] border-[#38BDF8]/50 text-[#38BDF8] hover:bg-[#102E40] hover:border-[#38BDF8]',
};

interface ToolBlock {
  id: string;
  label: string;
  labelFi: string;
  category: 'apps' | 'audio' | 'lights' | 'timers' | 'system' | 'utils';
  param?: 'open_app' | 'close_app' | 'volume' | 'lights' | 'timer' | 'wait' | 'youtube' | 'google' | 'website' | 'settings' | 'note';
  cmd?: string;
  common?: boolean;
}

const ORBI_TOOL_BLOCKS: ToolBlock[] = [
  { id: 'open_app', label: 'Open app', labelFi: 'Avaa sovellus', category: 'apps', param: 'open_app', common: true },
  { id: 'volume_pct', label: 'Volume %', labelFi: 'Äänenvoim. %', category: 'audio', param: 'volume', common: true },
  { id: 'lights_ctl', label: 'Lights', labelFi: 'Valot', category: 'lights', param: 'lights', common: true },
  { id: 'timer_set', label: 'Timer', labelFi: 'Ajastin', category: 'timers', param: 'timer', common: true },
  { id: 'wait_sec', label: 'Wait', labelFi: 'Odota', category: 'timers', param: 'wait', common: true },
  { id: 'play_pause', label: 'Play / Pause', labelFi: 'Toista / Tauko', category: 'audio', cmd: 'play pause', common: true },
  { id: 'mute', label: 'Mute', labelFi: 'Mykistä', category: 'audio', cmd: 'mute', common: true },
  { id: 'vol_up', label: 'Vol +10', labelFi: 'Ääni +10', category: 'audio', cmd: 'volume up', common: true },
  { id: 'vol_down', label: 'Vol −10', labelFi: 'Ääni −10', category: 'audio', cmd: 'volume down', common: true },
  { id: 'next_track', label: 'Next track', labelFi: 'Seuraava', category: 'audio', cmd: 'next track', common: true },
  { id: 'lights_toggle', label: 'Toggle lights', labelFi: 'Valot päälle/pois', category: 'lights', cmd: 'toggle lights', common: true },

  // Behind "+ More tools" (with ★ pin to main!)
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
  { id: 'time_now', label: 'What time is it', labelFi: 'Paljonko kello on', category: 'timers', cmd: 'what time is it' },
  { id: 'cancel_timers', label: 'Cancel timers', labelFi: 'Peruuta ajastimet', category: 'timers', cmd: 'cancel timers' },
  { id: 'remember_note', label: 'Remember note', labelFi: 'Tallenna muistiinpano', category: 'utils', param: 'note' },
  { id: 'show_notes', label: 'Show notes', labelFi: 'Näytä muistiinpanot', category: 'utils', cmd: 'show notes' },
  { id: 'flip_coin', label: 'Flip a coin', labelFi: 'Heitä kolikkoa', category: 'utils', cmd: 'flip a coin' },
  { id: 'roll_d20', label: 'Roll d20', labelFi: 'Heitä d20', category: 'utils', cmd: 'roll d20' },
];

const CATEGORY_LABELS: Record<ToolBlock['category'], [string, string]> = {
  apps: ['Apps & Web', 'Sovellukset & Web'],
  audio: ['Audio & Media', 'Ääni & Media'],
  lights: ['Smart Lights', 'Älyvalot'],
  timers: ['Timers & Wait', 'Ajastimet & Odota'],
  system: ['PC & System', 'PC & Järjestelmä'],
  utils: ['Utilities', 'Työkalut'],
};

const PINNED_BLOCKS_KEY = 'orbi_pinned_tool_blocks_v1';

function loadPinned(): string[] {
  try {
    const raw = localStorage.getItem(PINNED_BLOCKS_KEY);
    if (raw) {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) return arr.filter((x): x is string => typeof x === 'string');
    }
  } catch {
    // ignore
  }
  return [];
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

export const QuickBar: React.FC<QuickBarProps> = ({
  lang,
  items,
  timers,
  centered = false,
  onRunCommand,
  onSaveItems,
  onToggleTimerPause,
  onAddTimerSeconds,
  onRemoveTimer,
}) => {
  const [builderOpen, setBuilderOpen] = useState(false);
  const [draftItems, setDraftItems] = useState<QuickBarItem[]>(items);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [labelIn, setLabelIn] = useState('');
  const [triggerIn, setTriggerIn] = useState('');
  const [stepChain, setStepChain] = useState<string[]>([]);
  const [accentIn, setAccentIn] = useState<QuickAccent>('lime');
  const [activeParam, setActiveParam] = useState<ToolBlock['param'] | null>(null);
  const [showMore, setShowMore] = useState(false);
  const [pinnedExtra, setPinnedExtra] = useState<string[]>(() => loadPinned());

  const [volVal, setVolVal] = useState(40);
  const [appInput, setAppInput] = useState('');
  const [timerMin, setTimerMin] = useState('10');
  const [waitSec, setWaitSec] = useState('2');
  const [queryInput, setQueryInput] = useState('');
  const [webInput, setWebInput] = useState('');
  const [noteInput, setNoteInput] = useState('');

  const mainBlocks = useMemo(
    () => ORBI_TOOL_BLOCKS.filter((b) => b.common || pinnedExtra.includes(b.id)),
    [pinnedExtra]
  );
  const extraBlocks = useMemo(() => ORBI_TOOL_BLOCKS.filter((b) => !b.common), []);
  const groupedExtra = useMemo(() => {
    const g: Partial<Record<ToolBlock['category'], ToolBlock[]>> = {};
    for (const b of extraBlocks) (g[b.category] ||= []).push(b);
    return g;
  }, [extraBlocks]);

  const togglePin = (id: string) => {
    const next = pinnedExtra.includes(id) ? pinnedExtra.filter((x) => x !== id) : [...pinnedExtra, id];
    setPinnedExtra(next);
    try {
      localStorage.setItem(PINNED_BLOCKS_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const openBuilder = () => {
    setDraftItems(items.map((x) => ({ ...x })));
    clearForm();
    setBuilderOpen(true);
  };

  const clearForm = () => {
    setEditingId(null);
    setLabelIn('');
    setTriggerIn('');
    setStepChain([]);
    setAccentIn('lime');
    setActiveParam(null);
  };

  const appendStep = (phrase: string) => {
    const clean = phrase.trim();
    if (!clean) return;
    setStepChain((prev) => (prev.length >= 8 ? prev : [...prev, clean]));
    setActiveParam(null);
    setAppInput('');
    setQueryInput('');
    setWebInput('');
    setNoteInput('');
  };

  const combinedCmd = stepChain.join(', ');

  const saveFormItem = () => {
    if (!combinedCmd) return;
    const lbl = (labelIn.trim() || formatStepTag(stepChain[0])).slice(0, 24);
    const trig = triggerIn.trim();
    let updated: QuickBarItem[];
    if (editingId) {
      updated = draftItems.map((it) =>
        it.id === editingId ? { ...it, label: lbl, cmd: combinedCmd, trigger: trig, accent: accentIn } : it
      );
    } else {
      updated = [
        ...draftItems,
        {
          id: `c_${Math.random().toString(36).slice(2, 8)}`,
          label: lbl,
          cmd: combinedCmd,
          trigger: trig,
          accent: accentIn,
        },
      ];
    }
    setDraftItems(updated);
    onSaveItems(updated);
    clearForm();
  };

  const moveItem = (idx: number, delta: number) => {
    const nxt = idx + delta;
    if (nxt < 0 || nxt >= draftItems.length) return;
    const copy = [...draftItems];
    [copy[idx], copy[nxt]] = [copy[nxt], copy[idx]];
    setDraftItems(copy);
    onSaveItems(copy);
  };

  const deleteItem = (idx: number) => {
    const copy = draftItems.filter((_, i) => i !== idx);
    setDraftItems(copy);
    onSaveItems(copy);
  };

  const editItem = (item: QuickBarItem) => {
    setEditingId(item.id);
    setLabelIn(item.label);
    setTriggerIn(item.trigger);
    setStepChain(splitSteps(item.cmd));
    setAccentIn(item.accent);
  };

  const resetDefaults = () => {
    const fresh = DEFAULT_QUICK_ITEMS.map((x) => ({ ...x }));
    setDraftItems(fresh);
    onSaveItems(fresh);
  };

  return (
    <>
      <div className={`flex flex-col gap-2 ${centered ? 'items-center' : ''}`}>
        <div
          className={`flex items-center gap-1.5 flex-wrap ${
            centered ? 'justify-center max-w-[540px]' : ''
          }`}
        >
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onRunCommand(item.cmd)}
              title={item.trigger ? `${item.cmd}  (voice: "${item.trigger}")` : item.cmd}
              className={`border rounded-[14px] px-3 py-1.5 text-[11.5px] font-semibold cursor-pointer transition-colors ${ACCENT_CLASSES[item.accent]}`}
            >
              {item.label}
            </button>
          ))}
          {!centered && <div className="flex-1" />}
          <button
            type="button"
            onClick={openBuilder}
            title={tr(lang, 'Build Quick Bar shortcuts from OrbiTools blocks', 'Rakenna pikapalkki OrbiTools-palikoista')}
            className="bg-[#12141A] border border-[#1E222D] rounded-[14px] px-2.5 py-1.5 text-[11px] font-semibold text-[#969EAE] hover:border-[#B8FF00] hover:text-[#B8FF00] hover:bg-[#1D2808] cursor-pointer transition-colors"
          >
            {tr(lang, '✎ Edit', '✎ Muokkaa')}
          </button>
        </div>

        {timers.length > 0 && (
          <div className={`flex items-center gap-1.5 flex-wrap ${centered ? 'justify-center' : ''}`}>
            {timers.map((tm) => (
              <div
                key={tm.id}
                className="bg-[#12141A] border border-[#2B3140] rounded-[14px] px-3 py-1 inline-flex items-center gap-2 orbi-fade-in"
              >
                <span className="text-[#B8FF00] text-xs">⏱</span>
                <span className="text-[#F1F3F7] text-[11px] font-semibold">{tm.label}</span>
                <span className="font-mono text-[12px] font-bold text-[#B8FF00] tabular-nums">
                  {formatMmSs(tm.remainingSec)}
                </span>
                <button
                  type="button"
                  onClick={() => onToggleTimerPause(tm.id)}
                  className="text-[11px] text-[#969EAE] hover:text-[#F1F3F7] hover:bg-[#191C24] px-1.5 py-0.5 rounded-[7px] cursor-pointer"
                >
                  {tm.paused ? tr(lang, 'Resume', 'Jatka') : tr(lang, 'Pause', 'Tauko')}
                </button>
                <button
                  type="button"
                  onClick={() => onAddTimerSeconds(tm.id, 300)}
                  className="text-[11px] text-[#969EAE] hover:text-[#F1F3F7] hover:bg-[#191C24] px-1.5 py-0.5 rounded-[7px] cursor-pointer"
                >
                  +5m
                </button>
                <button
                  type="button"
                  onClick={() => onRemoveTimer(tm.id)}
                  className="text-[11px] text-[#969EAE] hover:text-[#FF5A6E] hover:bg-[#191C24] px-1.5 py-0.5 rounded-[7px] cursor-pointer"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Block-Based OrbiTools Quick Bar Builder Modal */}
      {builderOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/75 backdrop-blur-[2px] flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setBuilderOpen(false);
          }}
        >
          <div className="bg-[#0A0B0E] border border-[#2B3140] rounded-[20px] w-full max-w-[640px] max-h-[90vh] flex flex-col overflow-hidden shadow-2xl orbi-fade-in">
            <div className="flex items-center justify-between px-4 py-3 border-b border-[#1E222D] bg-[#12141A]">
              <h2 className="text-[15px] font-extrabold text-[#F1F3F7]">
                {tr(lang, 'Quick Bar Block Builder (OrbiTools)', 'Pikapalkin palikkarakentaja (OrbiTools)')}
              </h2>
              <button
                type="button"
                onClick={resetDefaults}
                className="bg-[#191C24] border border-[#2B3140] rounded-[10px] px-2.5 py-1 text-[11px] font-semibold text-[#969EAE] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
              >
                {tr(lang, 'Reset defaults', 'Palauta oletukset')}
              </button>
            </div>

            <div className="p-4 overflow-y-auto flex flex-col gap-3">
              {/* Active shortcuts */}
              <div className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                {tr(lang, 'ACTIVE BAR SHORTCUTS', 'AKTIIVISET PIKAPAINIKKEET')} ({draftItems.length})
              </div>
              <div className="bg-[#12141A] border border-[#1E222D] rounded-[14px] p-2 max-h-36 overflow-y-auto flex flex-col gap-1.5">
                {draftItems.map((item, idx) => (
                  <div
                    key={item.id}
                    className={`border rounded-[10px] px-2.5 py-1.5 flex items-center gap-2 ${
                      editingId === item.id ? 'bg-[#1D2808]/60 border-[#B8FF00]/55' : 'bg-[#191C24] border-[#2B3140]'
                    }`}
                  >
                    <span className="text-[12px] font-bold text-[#F1F3F7] shrink-0">{item.label}</span>
                    <span className="font-mono text-[11px] text-[#969EAE] truncate flex-1">
                      {splitSteps(item.cmd).map(formatStepTag).join(' → ')}
                    </span>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <button type="button" onClick={() => moveItem(idx, -1)} className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-white hover:bg-[#222631] rounded cursor-pointer">◀</button>
                      <button type="button" onClick={() => moveItem(idx, 1)} className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-white hover:bg-[#222631] rounded cursor-pointer">▶</button>
                      <button type="button" onClick={() => editItem(item)} className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-[#B8FF00] hover:bg-[#222631] rounded cursor-pointer">✎</button>
                      <button type="button" onClick={() => deleteItem(idx)} className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-[#FF5A6E] hover:bg-[#222631] rounded cursor-pointer">✕</button>
                    </div>
                  </div>
                ))}
              </div>

              {/* Block Builder Card */}
              <div className="bg-[#12141A] border border-[#1E222D] rounded-[16px] p-3.5 flex flex-col gap-2.5">
                <div className="text-[12px] font-bold text-[#B8FF00]">
                  {editingId
                    ? tr(lang, 'Edit Shortcut Blocks', 'Muokkaa pikakomennon palikoita')
                    : tr(lang, 'Build Shortcut from OrbiTools Blocks', 'Rakenna pikakomento OrbiTools-palikoista')}
                </div>

                <div className="flex gap-2 flex-wrap sm:flex-nowrap">
                  <input
                    value={labelIn}
                    onChange={(e) => setLabelIn(e.target.value)}
                    placeholder={tr(lang, 'Button name (e.g. Gaming)', 'Painikkeen nimi (esim. Pelitila)')}
                    className="flex-1 min-w-0 bg-[#191C24] border border-[#2B3140] focus:border-[#B8FF00] rounded-[10px] px-2.5 py-1.5 text-[12px] text-[#F1F3F7] outline-none"
                  />
                  <input
                    value={triggerIn}
                    onChange={(e) => setTriggerIn(e.target.value)}
                    placeholder={tr(lang, 'Voice trigger (optional)', 'Äänikomento (valinnainen)')}
                    className="flex-1 min-w-0 bg-[#191C24] border border-[#2B3140] focus:border-[#B8FF00] rounded-[10px] px-2.5 py-1.5 text-[12px] text-[#F1F3F7] outline-none"
                  />
                  <select
                    value={accentIn}
                    onChange={(e) => setAccentIn(e.target.value as QuickAccent)}
                    className="bg-[#191C24] border border-[#2B3140] rounded-[10px] px-2 py-1.5 text-[12px] text-[#F1F3F7] outline-none"
                  >
                    <option value="lime">lime</option>
                    <option value="cyan">cyan</option>
                    <option value="amber">amber</option>
                    <option value="neutral">neutral</option>
                  </select>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                    {tr(lang, 'COMMON & PINNED ORBITOOLS BLOCKS', 'YLEISET & KIINNITETYT PALIKAT')}
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowMore((v) => !v)}
                    className={`text-[11px] font-bold px-2.5 py-0.5 rounded-[8px] border cursor-pointer transition-colors ${
                      showMore
                        ? 'bg-[#1D2808] border-[#B8FF00]/55 text-[#B8FF00]'
                        : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7]'
                    }`}
                  >
                    {showMore ? tr(lang, 'Hide more ▴', 'Piilota ▴') : `+ ${tr(lang, 'More tools', 'Lisää')} (${extraBlocks.length})`}
                  </button>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {mainBlocks.map((b) => (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => (b.param ? setActiveParam(activeParam === b.param ? null : b.param) : b.cmd && appendStep(b.cmd))}
                      className={`rounded-[9px] px-2.5 py-1 text-[11px] font-semibold border cursor-pointer transition-colors ${
                        b.param && activeParam === b.param
                          ? 'bg-[#102E40] border-[#38BDF8] text-[#38BDF8]'
                          : b.param
                            ? 'bg-[#0B2230] border-[#38BDF8]/45 text-[#38BDF8] hover:border-[#38BDF8]'
                            : 'bg-[#191C24] border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00]'
                      }`}
                    >
                      + {lang === 'fi' ? b.labelFi : b.label}
                      {b.param ? ' ▾' : ''}
                    </button>
                  ))}
                </div>

                {/* Inline Parameter Picker */}
                {activeParam && (
                  <div className="bg-[#0A0B0E] border border-[#38BDF8]/40 rounded-[12px] p-2.5 flex flex-wrap items-center gap-1.5 orbi-fade-in">
                    {(activeParam === 'open_app' || activeParam === 'close_app') && (
                      <>
                        {['Spotify', 'Chrome', 'Discord', 'Steam', 'VS Code', 'Notepad'].map((app) => (
                          <button
                            key={app}
                            type="button"
                            onClick={() => appendStep(`${activeParam === 'close_app' ? 'close' : 'open'} ${app}`)}
                            className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                          >
                            {app}
                          </button>
                        ))}
                        <input
                          value={appInput}
                          onChange={(e) => setAppInput(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && appInput.trim()) appendStep(`${activeParam === 'close_app' ? 'close' : 'open'} ${appInput.trim()}`);
                          }}
                          placeholder="Other app…"
                          className="flex-1 min-w-[110px] bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none"
                        />
                      </>
                    )}
                    {activeParam === 'volume' && (
                      <>
                        {[0, 25, 50, 75, 100].map((pct) => (
                          <button key={pct} type="button" onClick={() => appendStep(`set volume to ${pct}`)} className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00] cursor-pointer">
                            {pct}%
                          </button>
                        ))}
                        <input type="range" min={0} max={100} value={volVal} onChange={(e) => setVolVal(Number(e.target.value))} className="orbi-slider flex-1 min-w-[80px]" />
                        <span className="font-mono text-[11px] font-bold text-[#B8FF00] w-9 text-right">{volVal}%</span>
                        <button type="button" onClick={() => appendStep(`set volume to ${volVal}`)} className="bg-[#B8FF00] text-[#0A0B0E] rounded-[9px] px-2.5 py-1 text-[11px] font-bold cursor-pointer">Add</button>
                      </>
                    )}
                    {activeParam === 'lights' &&
                      [['Toggle', 'toggle lights'], ['On', 'lights on'], ['Off', 'lights off'], ['Dim 30%', 'lights 30%'], ['100%', 'lights 100%']].map(([txt, cmd]) => (
                        <button key={cmd} type="button" onClick={() => appendStep(cmd)} className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#FFB020] hover:text-[#FFB020] cursor-pointer">
                          {txt}
                        </button>
                      ))}
                    {activeParam === 'timer' && (
                      <>
                        {[1, 5, 10, 15, 30].map((m) => (
                          <button key={m} type="button" onClick={() => appendStep(`timer ${m} ${m === 1 ? 'minute' : 'minutes'}`)} className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00] cursor-pointer">
                            {m}m
                          </button>
                        ))}
                        <input type="number" min={1} max={240} value={timerMin} onChange={(e) => setTimerMin(e.target.value)} className="w-16 bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none" />
                        <button type="button" onClick={() => appendStep(`timer ${Math.max(1, Number(timerMin) || 5)} minutes`)} className="bg-[#B8FF00] text-[#0A0B0E] rounded-[9px] px-2.5 py-1 text-[11px] font-bold cursor-pointer">Add</button>
                      </>
                    )}
                    {activeParam === 'wait' && (
                      <>
                        {[1, 2, 3, 5, 10].map((s) => (
                          <button key={s} type="button" onClick={() => appendStep(`wait ${s}s`)} className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00] cursor-pointer">
                            {s}s
                          </button>
                        ))}
                        <input type="number" min={1} max={30} value={waitSec} onChange={(e) => setWaitSec(e.target.value)} className="w-14 bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none" />
                        <button type="button" onClick={() => appendStep(`wait ${Math.max(1, Number(waitSec) || 2)}s`)} className="bg-[#B8FF00] text-[#0A0B0E] rounded-[9px] px-2.5 py-1 text-[11px] font-bold cursor-pointer">Add</button>
                      </>
                    )}
                    {activeParam === 'website' && (
                      <>
                        {['youtube.com', 'github.com', 'gmail.com'].map((site) => (
                          <button key={site} type="button" onClick={() => appendStep(`open ${site}`)} className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00] cursor-pointer">{site}</button>
                        ))}
                        <input value={webInput} onChange={(e) => setWebInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && webInput.trim()) appendStep(`open ${webInput.trim()}`); }} placeholder="example.com…" className="flex-1 min-w-[110px] bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none" />
                      </>
                    )}
                    {(activeParam === 'youtube' || activeParam === 'google') && (
                      <>
                        <input value={queryInput} onChange={(e) => setQueryInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && queryInput.trim()) appendStep(`${activeParam} ${queryInput.trim()}`); }} placeholder={`${activeParam} query…`} className="flex-1 bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none" />
                        <button type="button" onClick={() => queryInput.trim() && appendStep(`${activeParam} ${queryInput.trim()}`)} className="bg-[#B8FF00] text-[#0A0B0E] rounded-[9px] px-2.5 py-1 text-[11px] font-bold cursor-pointer">Add</button>
                      </>
                    )}
                    {activeParam === 'settings' &&
                      ['Wi-Fi', 'Bluetooth', 'Display', 'Sound', 'Apps'].map((pg) => (
                        <button key={pg} type="button" onClick={() => appendStep(`open ${pg.toLowerCase()} settings`)} className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00] cursor-pointer">{pg}</button>
                      ))}
                    {activeParam === 'note' && (
                      <>
                        <input value={noteInput} onChange={(e) => setNoteInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && noteInput.trim()) appendStep(`remember ${noteInput.trim()}`); }} placeholder="Note to remember…" className="flex-1 bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none" />
                        <button type="button" onClick={() => noteInput.trim() && appendStep(`remember ${noteInput.trim()}`)} className="bg-[#B8FF00] text-[#0A0B0E] rounded-[9px] px-2.5 py-1 text-[11px] font-bold cursor-pointer">Add</button>
                      </>
                    )}
                  </div>
                )}

                {/* More OrbiTools Drawer with ★ Pin to main */}
                {showMore && (
                  <div className="bg-[#0A0B0E] border border-[#1E222D] rounded-[12px] p-2.5 flex flex-col gap-2 max-h-48 overflow-y-auto orbi-fade-in">
                    <div className="text-[11px] text-[#969EAE]">
                      {tr(lang, 'Click a block to add it, or tap ★ to pin it to your main blocks above.', 'Klikkaa palikkaa lisätäksesi, tai ★ kiinnittääksesi pääpalikoihin.')}
                    </div>
                    {(Object.keys(groupedExtra) as ToolBlock['category'][]).map((cat) => (
                      <div key={cat} className="flex flex-col gap-1">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                          {lang === 'fi' ? CATEGORY_LABELS[cat][1] : CATEGORY_LABELS[cat][0]}
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {(groupedExtra[cat] || []).map((b) => {
                            const isPinned = pinnedExtra.includes(b.id);
                            return (
                              <div key={b.id} className="inline-flex items-center rounded-[9px] bg-[#161922] border border-[#2B3140] overflow-hidden">
                                <button
                                  type="button"
                                  onClick={() => (b.param ? setActiveParam(b.param) : b.cmd && appendStep(b.cmd))}
                                  className="px-2 py-1 text-[11px] font-semibold text-[#F1F3F7] hover:text-[#B8FF00] cursor-pointer"
                                >
                                  + {lang === 'fi' ? b.labelFi : b.label}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => togglePin(b.id)}
                                  title={isPinned ? 'Unpin from main' : 'Pin to main blocks'}
                                  className={`px-1.5 py-1 border-l border-[#2B3140] text-[11px] cursor-pointer ${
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
                    ))}
                  </div>
                )}

                {/* Visual Verified Step Chain (no free typing!) */}
                <div className="bg-[#0A0B0E] border border-[#1E222D] rounded-[12px] p-2.5 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                      {tr(lang, 'COMMAND CHAIN', 'KOMENTOKETJU')} ({stepChain.length}/8)
                    </span>
                    {stepChain.length > 0 && (
                      <button type="button" onClick={() => setStepChain([])} className="text-[10.5px] text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer">
                        {tr(lang, 'Clear', 'Tyhjennä')}
                      </button>
                    )}
                  </div>
                  {stepChain.length === 0 ? (
                    <div className="text-[11.5px] text-[#646C7C]">
                      {tr(lang, 'Tap blocks above to assemble a guaranteed working OrbiTools command.', 'Klikkaa palikoita yllä rakentaaksesi varmasti toimivan komennon.')}
                    </div>
                  ) : (
                    <>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {stepChain.map((st, idx) => (
                          <React.Fragment key={`${st}-${idx}`}>
                            {idx > 0 && <span className="text-[11px] text-[#646C7C]">→</span>}
                            <div className="inline-flex items-center gap-1 bg-[#1D2808] border border-[#B8FF00]/45 rounded-[9px] px-2 py-1 text-[11px] font-semibold text-[#B8FF00]">
                              <span>{idx + 1}. {formatStepTag(st)}</span>
                              <button type="button" onClick={() => setStepChain((prev) => prev.filter((_, i) => i !== idx))} className="text-[10px] text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer pl-0.5">✕</button>
                            </div>
                          </React.Fragment>
                        ))}
                      </div>
                      <div className="text-[11px] font-mono text-[#646C7C] truncate">✓ {combinedCmd}</div>
                    </>
                  )}
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    disabled={!combinedCmd}
                    onClick={() => combinedCmd && onRunCommand(combinedCmd)}
                    className="bg-[#191C24] border border-[#2B3140] rounded-[10px] px-3 py-1.5 text-[11px] font-semibold text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] disabled:opacity-40 cursor-pointer"
                  >
                    {tr(lang, '▶ Test now', '▶ Testaa nyt')}
                  </button>
                  <button
                    type="button"
                    onClick={clearForm}
                    className="bg-[#191C24] border border-[#2B3140] rounded-[10px] px-3 py-1.5 text-[11px] font-semibold text-[#969EAE] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                  >
                    {tr(lang, 'Clear', 'Tyhjennä')}
                  </button>
                  <div className="flex-1" />
                  <button
                    type="button"
                    disabled={!combinedCmd}
                    onClick={saveFormItem}
                    className="bg-[#B8FF00] hover:bg-[#C9FF3A] disabled:bg-[#191C24] disabled:text-[#646C7C] text-[#0A0B0E] rounded-[12px] px-3.5 py-1.5 text-[12px] font-bold cursor-pointer"
                  >
                    {editingId
                      ? tr(lang, 'Save changes', 'Tallenna muutokset')
                      : tr(lang, '+ Add to Quick Bar', '+ Lisää pikapalkkiin')}
                  </button>
                </div>
              </div>
            </div>

            <div className="px-4 py-2.5 border-t border-[#1E222D] bg-[#12141A] flex justify-end">
              <button
                type="button"
                onClick={() => setBuilderOpen(false)}
                className="bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E] rounded-[12px] px-4 py-1.5 text-[12px] font-bold cursor-pointer"
              >
                {tr(lang, 'Done', 'Valmis')}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
