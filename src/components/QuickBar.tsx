import React, { useState } from 'react';
import type { ActiveTimer, LangCode, QuickAccent, QuickBarItem } from '../types';
import { DEFAULT_QUICK_ITEMS, previewSteps } from '../lib/combos';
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

type ParamKind = 'open' | 'volume' | 'lights' | 'timer' | 'youtube' | 'settings' | null;

const INSTANT_BLOCKS: Array<[string, string]> = [
  ['+ Mute', 'mute'],
  ['+ Vol +', 'volume up'],
  ['+ Vol −', 'volume down'],
  ['+ Play/Pause', 'play pause'],
  ['+ Next song', 'next track'],
  ['+ Time', 'what time is it'],
  ['+ Status', 'system status'],
  ['+ Notes', 'show notes'],
  ['+ Flip coin', 'flip a coin'],
  ['+ Roll d20', 'roll d20'],
];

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
  const [cmdIn, setCmdIn] = useState('');
  const [accentIn, setAccentIn] = useState<QuickAccent>('lime');
  const [paramPicker, setParamPicker] = useState<ParamKind>(null);
  const [volVal, setVolVal] = useState(40);
  const [customApp, setCustomApp] = useState('');
  const [customTimerMin, setCustomTimerMin] = useState('');
  const [ytQuery, setYtQuery] = useState('');

  const openBuilder = () => {
    setDraftItems(items.map((x) => ({ ...x })));
    clearForm();
    setBuilderOpen(true);
  };

  const clearForm = () => {
    setEditingId(null);
    setLabelIn('');
    setTriggerIn('');
    setCmdIn('');
    setAccentIn('lime');
    setParamPicker(null);
  };

  const appendPhrase = (phrase: string) => {
    const cur = cmdIn.trim();
    if (!cur) {
      setCmdIn(phrase);
    } else {
      const sep = cur.includes(',') || !cur.includes(' and ') ? ', ' : ' and ';
      setCmdIn(`${cur.replace(/,\s*$/, '')}${sep}${phrase}`);
    }
    setParamPicker(null);
  };

  const saveFormItem = () => {
    const cmd = cmdIn.trim();
    if (!cmd) return;
    const lbl = labelIn.trim() || cmd.slice(0, 16);
    const trig = triggerIn.trim();
    let updated: QuickBarItem[];
    if (editingId) {
      updated = draftItems.map((it) =>
        it.id === editingId ? { ...it, label: lbl, cmd, trigger: trig, accent: accentIn } : it
      );
    } else {
      updated = [
        ...draftItems,
        {
          id: `c_${Math.random().toString(36).slice(2, 8)}`,
          label: lbl,
          cmd,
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
    setCmdIn(item.cmd);
    setAccentIn(item.accent);
  };

  const resetDefaults = () => {
    const fresh = DEFAULT_QUICK_ITEMS.map((x) => ({ ...x }));
    setDraftItems(fresh);
    onSaveItems(fresh);
  };

  const stepsPreview = cmdIn.trim() ? previewSteps(cmdIn.trim()) : [];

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
            title={tr(lang, 'Customize Quick Bar & add command combos', 'Muokkaa pikapalkkia & lisää komboja')}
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

      {/* Quick Bar & Instant Combo Builder Modal */}
      {builderOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/75 backdrop-blur-[2px] flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setBuilderOpen(false);
          }}
        >
          <div className="bg-[#0A0B0E] border border-[#2B3140] rounded-[20px] w-full max-w-[630px] max-h-[90vh] flex flex-col overflow-hidden shadow-2xl orbi-fade-in">
            <div className="flex items-center justify-between px-4 py-3 border-b border-[#1E222D] bg-[#12141A]">
              <h2 className="text-[15px] font-extrabold text-[#F1F3F7]">
                {tr(lang, 'Customize Quick Bar & Instant Combos', 'Muokkaa pikapalkkia & pikakomboja')}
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
                {tr(lang, 'ACTIVE BAR SHORTCUTS (click ◀ ▶ to reorder)', 'AKTIIVISET PIKAPAINIKKEET (järjestä ◀ ▶)')}
              </div>
              <div className="bg-[#12141A] border border-[#1E222D] rounded-[14px] p-2 max-h-40 overflow-y-auto flex flex-col gap-1.5">
                {draftItems.map((item, idx) => (
                  <div
                    key={item.id}
                    className="bg-[#191C24] border border-[#2B3140] rounded-[10px] px-2.5 py-1.5 flex items-center gap-2"
                  >
                    <span className="text-[12px] font-bold text-[#F1F3F7] shrink-0">{item.label}</span>
                    <span className="font-mono text-[11px] text-[#969EAE] truncate flex-1">{item.cmd}</span>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => moveItem(idx, -1)}
                        className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-white hover:bg-[#222631] rounded cursor-pointer"
                      >
                        ◀
                      </button>
                      <button
                        type="button"
                        onClick={() => moveItem(idx, 1)}
                        className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-white hover:bg-[#222631] rounded cursor-pointer"
                      >
                        ▶
                      </button>
                      <button
                        type="button"
                        onClick={() => editItem(item)}
                        className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-white hover:bg-[#222631] rounded cursor-pointer"
                      >
                        ✎
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteItem(idx)}
                        className="px-1.5 py-0.5 text-[11px] text-[#969EAE] hover:text-[#FF5A6E] hover:bg-[#222631] rounded cursor-pointer"
                      >
                        ✕
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {/* Combo Builder Card */}
              <div className="bg-[#12141A] border border-[#1E222D] rounded-[16px] p-3.5 flex flex-col gap-2.5">
                <div className="text-[12px] font-bold text-[#B8FF00]">
                  {tr(lang, 'Create / Edit Chained Command Combo', 'Luo tai muokkaa ketjutettu pikakombo')}
                </div>

                <div className="flex gap-2 flex-wrap sm:flex-nowrap">
                  <input
                    value={labelIn}
                    onChange={(e) => setLabelIn(e.target.value)}
                    placeholder={tr(lang, 'Button label (e.g. 🎮 Gaming)', 'Painikkeen nimi (esim. 🎮 Pelitila)')}
                    className="flex-1 min-w-0 bg-[#191C24] border border-[#2B3140] focus:border-[#B8FF00] rounded-[10px] px-2.5 py-1.5 text-[12px] text-[#F1F3F7] outline-none"
                  />
                  <input
                    value={triggerIn}
                    onChange={(e) => setTriggerIn(e.target.value)}
                    placeholder={tr(lang, 'Voice trigger (e.g. gaming mode)', 'Äänikomento (esim. pelitila)')}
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

                <div className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                  {tr(lang, 'PARAMETERIZED BLOCKS (click to pick value & append)', 'MUOKATTAVAT PALIKAT (klikkaa ja lisää)')}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(
                    [
                      ['+ Open <app>', 'open'],
                      ['+ Volume <%>', 'volume'],
                      ['+ Lights', 'lights'],
                      ['+ Timer', 'timer'],
                      ['+ YouTube', 'youtube'],
                      ['+ Settings', 'settings'],
                    ] as Array<[string, ParamKind]>
                  ).map(([lbl, kind]) => (
                    <button
                      key={lbl}
                      type="button"
                      onClick={() => setParamPicker(paramPicker === kind ? null : kind)}
                      className="bg-[#0B2230] border border-[#38BDF8]/45 hover:bg-[#102E40] hover:border-[#38BDF8] rounded-[9px] px-2.5 py-1 text-[11px] font-semibold text-[#38BDF8] cursor-pointer"
                    >
                      {lbl}
                    </button>
                  ))}
                </div>

                {/* Inline Parameter Picker */}
                {paramPicker && (
                  <div className="bg-[#0A0B0E] border border-[#38BDF8]/35 rounded-[12px] p-2.5 flex flex-wrap items-center gap-1.5 orbi-fade-in">
                    {paramPicker === 'open' && (
                      <>
                        {['Spotify', 'Chrome', 'Discord', 'Steam', 'VS Code', 'Notepad'].map((app) => (
                          <button
                            key={app}
                            type="button"
                            onClick={() => appendPhrase(`open ${app}`)}
                            className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                          >
                            {app}
                          </button>
                        ))}
                        <input
                          value={customApp}
                          onChange={(e) => setCustomApp(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && customApp.trim()) {
                              appendPhrase(`open ${customApp.trim()}`);
                              setCustomApp('');
                            }
                          }}
                          placeholder="Custom app…"
                          className="flex-1 min-w-[110px] bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none"
                        />
                      </>
                    )}
                    {paramPicker === 'volume' && (
                      <>
                        {[0, 25, 50, 75, 100].map((pct) => (
                          <button
                            key={pct}
                            type="button"
                            onClick={() => appendPhrase(`set volume to ${pct}`)}
                            className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                          >
                            {pct}%
                          </button>
                        ))}
                        <input
                          type="range"
                          min={0}
                          max={100}
                          value={volVal}
                          onChange={(e) => setVolVal(Number(e.target.value))}
                          className="orbi-slider flex-1 min-w-[80px]"
                        />
                        <span className="font-mono text-[11px] font-bold text-[#B8FF00] w-9 text-right">
                          {volVal}%
                        </span>
                        <button
                          type="button"
                          onClick={() => appendPhrase(`set volume to ${volVal}`)}
                          className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                        >
                          Add
                        </button>
                      </>
                    )}
                    {paramPicker === 'lights' &&
                      [
                        ['Toggle', 'toggle lights'],
                        ['On', 'lights on'],
                        ['Off', 'lights off'],
                        ['Dim 30%', 'lights 30%'],
                        ['100%', 'lights 100%'],
                      ].map(([txt, cmd]) => (
                        <button
                          key={txt}
                          type="button"
                          onClick={() => appendPhrase(cmd)}
                          className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                        >
                          {txt}
                        </button>
                      ))}
                    {paramPicker === 'timer' && (
                      <>
                        {[
                          ['1m', 'timer 1 minute'],
                          ['5m', 'timer 5 minutes'],
                          ['10m', 'timer 10 minutes'],
                          ['15m', 'timer 15 minutes'],
                          ['30m', 'timer 30 minutes'],
                        ].map(([txt, cmd]) => (
                          <button
                            key={txt}
                            type="button"
                            onClick={() => appendPhrase(cmd)}
                            className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                          >
                            {txt}
                          </button>
                        ))}
                        <input
                          value={customTimerMin}
                          onChange={(e) => setCustomTimerMin(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && customTimerMin.trim()) {
                              appendPhrase(`timer ${customTimerMin.trim()} minutes`);
                              setCustomTimerMin('');
                            }
                          }}
                          placeholder="min…"
                          className="w-16 bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none"
                        />
                      </>
                    )}
                    {paramPicker === 'youtube' && (
                      <>
                        <input
                          value={ytQuery}
                          onChange={(e) => setYtQuery(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && ytQuery.trim()) {
                              appendPhrase(`youtube ${ytQuery.trim()}`);
                              setYtQuery('');
                            }
                          }}
                          placeholder="YouTube search query…"
                          className="flex-1 bg-[#12141A] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] outline-none"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            if (ytQuery.trim()) {
                              appendPhrase(`youtube ${ytQuery.trim()}`);
                              setYtQuery('');
                            }
                          }}
                          className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                        >
                          Add
                        </button>
                      </>
                    )}
                    {paramPicker === 'settings' &&
                      ['Settings', 'Home', 'Chats', 'Usage', 'Steps'].map((pg) => (
                        <button
                          key={pg}
                          type="button"
                          onClick={() => appendPhrase(`open ${pg.toLowerCase()}`)}
                          className="bg-[#191C24] border border-[#2B3140] rounded-[9px] px-2 py-1 text-[11px] text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
                        >
                          {pg}
                        </button>
                      ))}
                  </div>
                )}

                <div className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                  {tr(lang, 'ONE-TAP INSTANT BLOCKS', 'YHDEN KLIKKAUKSEN PIKAPALIKAT')}
                </div>
                <div className="grid grid-cols-5 gap-1.5">
                  {INSTANT_BLOCKS.map(([lbl, phrase]) => (
                    <button
                      key={lbl}
                      type="button"
                      onClick={() => appendPhrase(phrase)}
                      className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] rounded-[9px] px-2 py-1 text-[11px] font-semibold text-[#F1F3F7] cursor-pointer truncate"
                    >
                      {lbl}
                    </button>
                  ))}
                </div>

                <input
                  value={cmdIn}
                  onChange={(e) => setCmdIn(e.target.value)}
                  placeholder={tr(
                    lang,
                    'Combined sentence: e.g. set volume to 35, dim lights and timer 5 minutes',
                    'Yhdistetty komento: esim. set volume to 35, dim lights and timer 5 minutes'
                  )}
                  className="w-full bg-[#191C24] border border-[#2B3140] focus:border-[#B8FF00] rounded-[12px] px-3 py-2 text-[12px] text-[#F1F3F7] outline-none"
                />

                {stepsPreview.length > 0 && (
                  <div className="bg-[#1D2808] border border-[#B8FF00]/40 rounded-[10px] px-2.5 py-1.5 text-[#B8FF00] font-mono text-[11px] font-semibold">
                    ✓ Instant offline ({stepsPreview.length} step{stepsPreview.length === 1 ? '' : 's'}):{' '}
                    {stepsPreview.join('  →  ')}
                  </div>
                )}

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => {
                      if (cmdIn.trim()) onRunCommand(cmdIn.trim());
                    }}
                    className="bg-[#191C24] border border-[#2B3140] rounded-[10px] px-3 py-1.5 text-[11px] font-semibold text-[#F1F3F7] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] cursor-pointer"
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
                    onClick={saveFormItem}
                    className="bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E] rounded-[12px] px-3.5 py-1.5 text-[12px] font-bold cursor-pointer"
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
