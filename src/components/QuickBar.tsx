import React, { useState } from 'react';
import type { ActiveTimer, LangCode, QuickAccent, QuickBarItem } from '../types';
import { DEFAULT_QUICK_ITEMS, previewSteps } from '../lib/combos';
import { formatMmSs, tr } from '../lib/lang';

interface QuickBarProps {
  lang: LangCode;
  items: QuickBarItem[];
  timers: ActiveTimer[];
  onRunCommand: (cmd: string) => void;
  onSaveItems: (items: QuickBarItem[]) => void;
  onToggleTimerPause: (id: string) => void;
  onAddTimerSeconds: (id: string, sec: number) => void;
  onRemoveTimer: (id: string) => void;
}

const ACCENT_CLASSES: Record<QuickAccent, string> = {
  neutral:
    'bg-[#181C25] border-[#282F3D] text-[#D6DBE3] hover:bg-[#1F2430] hover:border-[#A3E635]/50 hover:text-[#A3E635]',
  lime:
    'bg-[#172013] border-[#A3E635]/45 text-[#A3E635] hover:bg-[#1F2B19] hover:border-[#A3E635]',
  amber:
    'bg-[#221C11] border-[#F59E0B]/50 text-[#FCD34D] hover:bg-[#2C2314] hover:border-[#F59E0B]',
  cyan:
    'bg-[#112026] border-[#22AFC4]/45 text-[#5EEAD4] hover:bg-[#162B33] hover:border-[#22AFC4]',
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
      <div className="bg-[#12151C] border border-[#232936] rounded-[13px] px-2 py-1.5 flex flex-col gap-1.5">
        <div className="flex items-center gap-1.5 flex-wrap">
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onRunCommand(item.cmd)}
              title={item.trigger ? `${item.cmd}  (voice: "${item.trigger}")` : item.cmd}
              className={`border rounded-[8px] px-2.5 py-1 text-[11px] font-semibold cursor-pointer transition-colors ${ACCENT_CLASSES[item.accent]}`}
            >
              {item.label}
            </button>
          ))}
          <div className="flex-1" />
          <button
            type="button"
            onClick={openBuilder}
            title={tr(lang, 'Customize Quick Bar & add command combos', 'Muokkaa pikapalkkia & lisää komboja')}
            className="border border-[#262C38] rounded-[8px] px-2 py-1 text-[11px] font-semibold text-[#8B919D] hover:border-[#A3E635] hover:text-[#A3E635] hover:bg-[#181D15] cursor-pointer transition-colors"
          >
            {tr(lang, '✎ Edit', '✎ Muokkaa')}
          </button>
        </div>

        {timers.length > 0 && (
          <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
            {timers.map((tm) => (
              <div
                key={tm.id}
                className="bg-[#151820] border border-[#262C38] rounded-[9px] px-2.5 py-1 inline-flex items-center gap-2 orbi-fade-in"
              >
                <span className="text-[#A3E635] text-xs">⏱</span>
                <span className="text-[#E2E7EF] text-[11px] font-semibold">{tm.label}</span>
                <span className="font-mono text-[12px] font-bold text-[#A3E635] tabular-nums">
                  {formatMmSs(tm.remainingSec)}
                </span>
                <button
                  type="button"
                  onClick={() => onToggleTimerPause(tm.id)}
                  className="text-[11px] text-[#959BA6] hover:text-[#F1F3F5] hover:bg-[#232834] px-1.5 py-0.5 rounded-[5px] cursor-pointer"
                >
                  {tm.paused ? tr(lang, 'Resume', 'Jatka') : tr(lang, 'Pause', 'Tauko')}
                </button>
                <button
                  type="button"
                  onClick={() => onAddTimerSeconds(tm.id, 300)}
                  className="text-[11px] text-[#959BA6] hover:text-[#F1F3F5] hover:bg-[#232834] px-1.5 py-0.5 rounded-[5px] cursor-pointer"
                >
                  +5m
                </button>
                <button
                  type="button"
                  onClick={() => onRemoveTimer(tm.id)}
                  className="text-[11px] text-[#959BA6] hover:text-[#F1F3F5] hover:bg-[#232834] px-1.5 py-0.5 rounded-[5px] cursor-pointer"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Quick Bar & Instant Combo Builder Modal (ported from ui_quick_bar.py) */}
      {builderOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-[2px] flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setBuilderOpen(false);
          }}
        >
          <div className="bg-[#0F1115] border border-[#262C38] rounded-[16px] w-full max-w-[630px] max-h-[90vh] flex flex-col overflow-hidden shadow-2xl orbi-fade-in">
            <div className="flex items-center justify-between px-4 py-3 border-b border-[#222734] bg-[#12151C]">
              <h2 className="text-[15px] font-extrabold text-[#F1F3F5]">
                {tr(lang, 'Customize Quick Bar & Instant Combos', 'Muokkaa pikapalkkia & pikakomboja')}
              </h2>
              <button
                type="button"
                onClick={resetDefaults}
                className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2.5 py-1 text-[11px] font-semibold text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
              >
                {tr(lang, 'Reset defaults', 'Palauta oletukset')}
              </button>
            </div>

            <div className="p-4 overflow-y-auto flex flex-col gap-3">
              {/* Active shortcuts */}
              <div className="text-[10px] font-bold uppercase tracking-wider text-[#8B919D]">
                {tr(lang, 'ACTIVE BAR SHORTCUTS (click ◀ ▶ to reorder)', 'AKTIIVISET PIKAPAINIKKEET (järjestä ◀ ▶)')}
              </div>
              <div className="bg-[#12151C] border border-[#242936] rounded-[10px] p-2 max-h-40 overflow-y-auto flex flex-col gap-1.5">
                {draftItems.map((item, idx) => (
                  <div
                    key={item.id}
                    className="bg-[#161A22] border border-[#242936] rounded-[8px] px-2.5 py-1.5 flex items-center gap-2"
                  >
                    <span className="text-[12px] font-bold text-[#F1F3F5] shrink-0">{item.label}</span>
                    <span className="font-mono text-[11px] text-[#8B919D] truncate flex-1">{item.cmd}</span>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => moveItem(idx, -1)}
                        className="px-1.5 py-0.5 text-[11px] text-[#959BA6] hover:text-white hover:bg-[#232834] rounded cursor-pointer"
                      >
                        ◀
                      </button>
                      <button
                        type="button"
                        onClick={() => moveItem(idx, 1)}
                        className="px-1.5 py-0.5 text-[11px] text-[#959BA6] hover:text-white hover:bg-[#232834] rounded cursor-pointer"
                      >
                        ▶
                      </button>
                      <button
                        type="button"
                        onClick={() => editItem(item)}
                        className="px-1.5 py-0.5 text-[11px] text-[#959BA6] hover:text-white hover:bg-[#232834] rounded cursor-pointer"
                      >
                        ✎
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteItem(idx)}
                        className="px-1.5 py-0.5 text-[11px] text-[#959BA6] hover:text-[#EF4444] hover:bg-[#232834] rounded cursor-pointer"
                      >
                        ✕
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {/* Combo Builder Card */}
              <div className="bg-[#161A22] border border-[#242A37] rounded-[13px] p-3.5 flex flex-col gap-2.5">
                <div className="text-[12px] font-bold text-[#A3E635]">
                  {tr(lang, 'Create / Edit Chained Command Combo', 'Luo tai muokkaa ketjutettu pikakombo')}
                </div>

                <div className="flex gap-2 flex-wrap sm:flex-nowrap">
                  <input
                    value={labelIn}
                    onChange={(e) => setLabelIn(e.target.value)}
                    placeholder={tr(lang, 'Button label (e.g. 🎮 Gaming)', 'Painikkeen nimi (esim. 🎮 Pelitila)')}
                    className="flex-1 min-w-0 bg-[#12151C] border border-[#262C38] focus:border-[#A3E635]/60 rounded-[8px] px-2.5 py-1.5 text-[12px] text-[#F1F3F5] outline-none"
                  />
                  <input
                    value={triggerIn}
                    onChange={(e) => setTriggerIn(e.target.value)}
                    placeholder={tr(lang, 'Voice trigger (e.g. gaming mode)', 'Äänikomento (esim. pelitila)')}
                    className="flex-1 min-w-0 bg-[#12151C] border border-[#262C38] focus:border-[#A3E635]/60 rounded-[8px] px-2.5 py-1.5 text-[12px] text-[#F1F3F5] outline-none"
                  />
                  <select
                    value={accentIn}
                    onChange={(e) => setAccentIn(e.target.value as QuickAccent)}
                    className="bg-[#12151C] border border-[#262C38] rounded-[8px] px-2 py-1.5 text-[12px] text-[#F1F3F5] outline-none"
                  >
                    <option value="lime">lime</option>
                    <option value="cyan">cyan</option>
                    <option value="amber">amber</option>
                    <option value="neutral">neutral</option>
                  </select>
                </div>

                <div className="text-[10px] font-bold uppercase tracking-wider text-[#8B919D]">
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
                      className="bg-[#122127] border border-[#22AFC4]/40 hover:bg-[#182D35] hover:border-[#22AFC4] rounded-[7px] px-2 py-1 text-[11px] font-semibold text-[#67E8F9] cursor-pointer"
                    >
                      {lbl}
                    </button>
                  ))}
                </div>

                {/* Inline Parameter Picker */}
                {paramPicker && (
                  <div className="bg-[#11141B] border border-[#22AFC4]/35 rounded-[9px] p-2 flex flex-wrap items-center gap-1.5 orbi-fade-in">
                    {paramPicker === 'open' && (
                      <>
                        {['Spotify', 'Chrome', 'Discord', 'Steam', 'VS Code', 'Notepad'].map((app) => (
                          <button
                            key={app}
                            type="button"
                            onClick={() => appendPhrase(`open ${app}`)}
                            className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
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
                          className="flex-1 min-w-[110px] bg-[#161A22] border border-[#262C38] rounded-[7px] px-2 py-1 text-[11px] text-[#F1F3F5] outline-none"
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
                            className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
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
                        <span className="font-mono text-[11px] font-bold text-[#A3E635] w-9 text-right">
                          {volVal}%
                        </span>
                        <button
                          type="button"
                          onClick={() => appendPhrase(`set volume to ${volVal}`)}
                          className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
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
                          className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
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
                            className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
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
                          className="w-16 bg-[#161A22] border border-[#262C38] rounded-[7px] px-2 py-1 text-[11px] text-[#F1F3F5] outline-none"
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
                          className="flex-1 bg-[#161A22] border border-[#262C38] rounded-[7px] px-2 py-1 text-[11px] text-[#F1F3F5] outline-none"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            if (ytQuery.trim()) {
                              appendPhrase(`youtube ${ytQuery.trim()}`);
                              setYtQuery('');
                            }
                          }}
                          className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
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
                          className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2 py-1 text-[11px] text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
                        >
                          {pg}
                        </button>
                      ))}
                  </div>
                )}

                <div className="text-[10px] font-bold uppercase tracking-wider text-[#8B919D]">
                  {tr(lang, 'ONE-TAP INSTANT BLOCKS', 'YHDEN KLIKKAUKSEN PIKAPALIKAT')}
                </div>
                <div className="grid grid-cols-5 gap-1.5">
                  {INSTANT_BLOCKS.map(([lbl, phrase]) => (
                    <button
                      key={lbl}
                      type="button"
                      onClick={() => appendPhrase(phrase)}
                      className="bg-[#181C25] border border-[#272D3B] hover:border-[#A3E635]/55 hover:text-[#A3E635] rounded-[7px] px-2 py-1 text-[11px] font-semibold text-[#CFD5DF] cursor-pointer truncate"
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
                  className="w-full bg-[#12151C] border border-[#262C38] focus:border-[#A3E635]/60 rounded-[8px] px-3 py-2 text-[12px] text-[#F1F3F5] outline-none"
                />

                {stepsPreview.length > 0 && (
                  <div className="bg-[#141D12] border border-[#A3E635]/35 rounded-[8px] px-2.5 py-1.5 text-[#A3E635] font-mono text-[11px] font-semibold">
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
                    className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-3 py-1.5 text-[11px] font-semibold text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
                  >
                    {tr(lang, '▶ Test now', '▶ Testaa nyt')}
                  </button>
                  <button
                    type="button"
                    onClick={clearForm}
                    className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-3 py-1.5 text-[11px] font-semibold text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
                  >
                    {tr(lang, 'Clear', 'Tyhjennä')}
                  </button>
                  <div className="flex-1" />
                  <button
                    type="button"
                    onClick={saveFormItem}
                    className="bg-[#A3E635] hover:bg-[#B8F255] text-[#0B0C0E] rounded-[9px] px-3.5 py-1.5 text-[12px] font-bold cursor-pointer"
                  >
                    {editingId
                      ? tr(lang, 'Save changes', 'Tallenna muutokset')
                      : tr(lang, '+ Add to Quick Bar', '+ Lisää pikapalkkiin')}
                  </button>
                </div>
              </div>
            </div>

            <div className="px-4 py-2.5 border-t border-[#222734] bg-[#12151C] flex justify-end">
              <button
                type="button"
                onClick={() => setBuilderOpen(false)}
                className="bg-[#A3E635] hover:bg-[#B8F255] text-[#0B0C0E] rounded-[10px] px-4 py-1.5 text-[12px] font-bold cursor-pointer"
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
