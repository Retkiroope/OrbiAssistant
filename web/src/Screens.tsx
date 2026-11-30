// Right Side Panel for Windows desktop Orbi — matches the organized desktop Python split layout
// (Models/Usage | Steps | Chats | Home | Settings with General / Voice / AI & PC / Quick Bar sub-tabs)
// while keeping silky WebView2 Tactile Nocturne graphics and animations.
import React, { useCallback, useEffect, useState } from 'react';
import { Icon } from './icons';
import { QuickBarBuilder } from './components/QuickBarBuilder';
import { SandboxSideBody, type SandboxArtifact } from './components/SandboxCanvas';
import { RemotePanel } from './components/RemotePanel';
import { tr } from './lib/lang';
import { onEvent } from './bridge';
import type { Engine, EngineInfo, ChatSummary, Home, LocalAiStatus, QuickItem, RemoteStatus, Settings, Usage } from './bridge';
import type { ChatMessage, LangCode, StepItem } from './types';

export type PanelTab = 'usage' | 'steps' | 'chats' | 'home' | 'remote' | 'settings' | 'sandbox';
type SettingsSubTab = 'general' | 'voice' | 'ai' | 'quick';

const C = {
  bg: '#0A0B0E',
  panel: '#12141A',
  card: '#161922',
  raised: '#191C24',
  line: '#1E222D',
  outline: '#2B3140',
  lime: '#B8FF00',
  limeBg: '#1D2808',
  amber: '#FFB020',
  coral: '#FF5A6E',
  text: '#F1F3F7',
  muted: '#969EAE',
  dim: '#646C7C',
};

const SectionLabel: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="text-[10.5px] font-extrabold uppercase tracking-[1.2px] text-[#969EAE] pt-1 pb-1.5">
    {children}
  </div>
);

const Card: React.FC<{ children: React.ReactNode; className?: string }> = ({ children, className = '' }) => (
  <div
    className={`rounded-[16px] border border-[#1E222D] bg-[#161922] px-4 py-3 flex flex-col gap-2.5 ${className}`}
  >
    {children}
  </div>
);

const Toggle: React.FC<{
  label: string;
  hint?: string;
  value: boolean;
  onChange: (v: boolean) => void;
}> = ({ label, hint, value, onChange }) => (
  <div className="flex items-center gap-3 py-0.5">
    <div className="flex-1 min-w-0">
      <div className="text-[13.5px] font-semibold text-[#F1F3F7] leading-snug">{label}</div>
      {hint && <div className="text-[11.5px] text-[#969EAE] leading-snug mt-0.5">{hint}</div>}
    </div>
    <button
      type="button"
      role="switch"
      aria-checked={value}
      onClick={() => onChange(!value)}
      className="relative w-[44px] h-[24px] rounded-full cursor-pointer shrink-0 transition-colors duration-200"
      style={{
        background: value ? C.lime : '#222631',
        border: `1px solid ${value ? C.lime : C.outline}`,
      }}
    >
      <span
        className="absolute top-[2px] w-[18px] h-[18px] rounded-full transition-all duration-200 shadow-sm"
        style={{
          left: value ? 22 : 2,
          background: value ? '#0A0B0E' : '#969EAE',
        }}
      />
    </button>
  </div>
);

const Btn: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement> & { primary?: boolean }> = ({
  primary,
  className = '',
  ...p
}) => (
  <button
    type="button"
    {...p}
    className={`h-[34px] px-3.5 rounded-[11px] text-[12.5px] font-bold cursor-pointer disabled:opacity-40 transition-colors ${
      primary
        ? 'bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E]'
        : 'bg-[#191C24] border border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00]/60 hover:text-[#B8FF00]'
    } ${className}`}
  />
);

const inputCls =
  'bg-[#0A0B0E] border border-[#2B3140] focus:border-[#B8FF00] rounded-[11px] px-3 py-1.5 text-[13px] outline-none text-[#F1F3F7] placeholder-[#646C7C] transition-colors';

// ------------------------------------------------------------------ Settings Body (Tabbed like old Python app)
const KeyField: React.FC<{
  label: string;
  hint: string;
  mode: string;
  s: Settings;
  lang: LangCode;
  save: (mode: string, v: string) => void;
  check?: (mode: string) => Promise<{ ok: boolean; text: string }>;
}> = ({ label, hint, mode, s, lang, save, check }) => {
  const [text, setText] = useState('');
  const [reveal, setReveal] = useState(false);
  const [checking, setChecking] = useState(false);
  const [checkRes, setCheckRes] = useState<{ ok: boolean; text: string } | null>(null);
  const st = s.keys[mode];
  const runCheck = async () => {
    if (!check || checking) return;
    setChecking(true);
    try {
      setCheckRes(await check(mode));
    } finally {
      setChecking(false);
    }
  };
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between gap-2">
        <div className="text-[13px] font-semibold text-[#F1F3F7]">{label}</div>
        <span
          className={`text-[9.5px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded-[7px] border ${
            st?.has
              ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
              : 'bg-[#191C24] border-[#2B3140] text-[#646C7C]'
          }`}
        >
          {st?.has ? tr(lang, 'SET', 'ASETETTU') : tr(lang, 'NOT SET', 'EI ASETETTU')}
        </span>
      </div>
      <div className="text-[11.5px] text-[#969EAE]">{hint}</div>
      <div className="flex gap-1.5 mt-1">
        <div className="relative flex-1 min-w-0 flex items-center">
          <input
            type={reveal ? 'text' : 'password'}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className={`${inputCls} w-full pr-8`}
            placeholder={st?.has ? `${tr(lang, 'Saved', 'Tallennettu')} ✓ ${st.masked}` : tr(lang, 'Paste API key…', 'Liitä API-avain…')}
          />
          <button
            type="button"
            onClick={() => setReveal((v) => !v)}
            title={reveal ? tr(lang, 'Hide key', 'Piilota') : tr(lang, 'Show key', 'Näytä')}
            className="absolute right-2 text-[12px] text-[#646C7C] hover:text-[#F1F3F7] cursor-pointer"
          >
            {reveal ? '🙈' : '👁'}
          </button>
        </div>
        <Btn
          primary
          disabled={!text.trim()}
          onClick={() => {
            save(mode, text);
            setText('');
            setReveal(false);
            setCheckRes(null);
          }}
        >
          {tr(lang, 'Save', 'Tallenna')}
        </Btn>
        {st?.has && check && (
          <Btn disabled={checking} onClick={() => void runCheck()}>
            {checking ? '…' : tr(lang, 'Check', 'Testaa')}
          </Btn>
        )}
        {st?.has && (
          <button
            type="button"
            onClick={() => {
              save(mode, '');
              setCheckRes(null);
            }}
            className="w-[34px] h-[34px] rounded-[11px] bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E] text-[#969EAE] hover:text-[#FF5A6E] flex items-center justify-center cursor-pointer"
            title={tr(lang, 'Remove key', 'Poista avain')}
          >
            <Icon name="trash" size={15} />
          </button>
        )}
      </div>
      {checkRes && (
        <div className={`text-[11.5px] mt-0.5 ${checkRes.ok ? 'text-[#B8FF00]' : 'text-[#FF5A6E]'}`}>
          {checkRes.ok ? '✓ ' : '✗ '}
          {checkRes.text}
        </div>
      )}
    </div>
  );
};

const DEFAULT_LOCAL_MODELS = [
  { id: 'qwen2.5:3b', name: 'Qwen 2.5 3B', desc: 'Balanced & smart (~1.9 GB, recommended)' },
  { id: 'qwen2.5:1.5b', name: 'Qwen 2.5 1.5B', desc: 'Fastest & lightest (~1.0 GB, low RAM)' },
  { id: 'qwen2.5:7b', name: 'Qwen 2.5 7B', desc: 'Smartest local (~4.7 GB, 8+ GB RAM)' },
  { id: 'llama3.2:3b', name: 'Llama 3.2 3B', desc: 'Fast everyday chat & commands (~2.0 GB)' },
  { id: 'gemma3:4b', name: 'Gemma 3 4B', desc: 'Google local model (~3.3 GB)' },
];

const LocalAiSection: React.FC<{
  engine: Engine;
  lang: LangCode;
  s: Settings;
  setSetting: (key: string, value: unknown) => Promise<void>;
}> = ({ engine, lang, s, setSetting }) => {
  const [st, setSt] = useState<LocalAiStatus | null>(s.local_ai ?? null);
  const [pickedModel, setPickedModel] = useState<string>(s.local_ai?.model || 'qwen2.5:3b');
  const [refreshing, setRefreshing] = useState(false);

  const refresh = useCallback(async () => {
    if (!engine.local_ai_status) return;
    setRefreshing(true);
    try {
      const next = await engine.local_ai_status(true);
      setSt(next);
      if (next.model) setPickedModel(next.model);
    } finally {
      setRefreshing(false);
    }
  }, [engine]);

  useEffect(() => {
    void refresh();
    const off = onEvent((ev) => {
      if (ev.type === 'local_ai') {
        setSt(ev.status);
        if (ev.status.model) setPickedModel(ev.status.model);
      }
    });
    return off;
  }, [refresh]);

  useEffect(() => {
    if (s.local_ai && !st) {
      setSt(s.local_ai);
      if (s.local_ai.model) setPickedModel(s.local_ai.model);
    }
  }, [s.local_ai, st]);

  const installedList = st?.installed_models ?? [];
  const hasPicked = installedList.some(
    (m) => m.toLowerCase() === pickedModel.toLowerCase() || m.toLowerCase() === `${pickedModel.toLowerCase()}:latest`
  );
  const enabled = Boolean(s.local_ai_enabled ?? st?.enabled);
  const smartRouting = Boolean(s.local_ai_router ?? st?.smart_routing ?? true);
  const installing = Boolean(st?.installing);

  const badge = installing
    ? { text: tr(lang, 'INSTALLING…', 'ASENNETAAN…'), cls: 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]' }
    : st?.running && st?.model_ready && enabled
      ? { text: tr(lang, 'READY', 'VALMIS'), cls: 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]' }
      : st?.installed && hasPicked
        ? { text: tr(lang, 'INSTALLED', 'ASENNETTU'), cls: 'bg-[#0B2230] border-[#38BDF8]/50 text-[#38BDF8]' }
        : st?.installed && !st?.running
          ? { text: tr(lang, 'STOPPED', 'PYSÄYTETTY'), cls: 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]' }
          : st?.installed
            ? { text: tr(lang, 'MODEL NEEDED', 'MALLI PUUTTUU'), cls: 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]' }
            : { text: tr(lang, 'NOT INSTALLED', 'EI ASENNETTU'), cls: 'bg-[#191C24] border-[#2B3140] text-[#646C7C]' };

  const recommended = st?.recommended?.length ? st.recommended : DEFAULT_LOCAL_MODELS;
  const allChoices: Array<{ id: string; label: string }> = [];
  const seen = new Set<string>();
  for (const r of recommended) {
    const isDown = installedList.some(
      (m) => m.toLowerCase() === r.id.toLowerCase() || m.toLowerCase() === `${r.id.toLowerCase()}:latest`
    );
    allChoices.push({ id: r.id, label: `${r.name} — ${r.desc}${isDown ? ' ✓' : ''}` });
    seen.add(r.id.toLowerCase());
  }
  for (const m of installedList) {
    if (!seen.has(m.toLowerCase())) {
      allChoices.push({ id: m, label: `${m} (${tr(lang, 'installed', 'asennettu')}) ✓` });
    }
  }

  const handleModelChange = async (nextModel: string) => {
    setPickedModel(nextModel);
    await setSetting('local_ai_model', nextModel);
  };

  const startInstall = async () => {
    if (!engine.install_local_ai) return;
    const next = await engine.install_local_ai(pickedModel);
    setSt(next);
  };

  const cancelInstall = async () => {
    if (!engine.cancel_local_ai_install) return;
    const next = await engine.cancel_local_ai_install();
    setSt(next);
  };

  const removeModel = async () => {
    if (!engine.delete_local_ai_model || !hasPicked) return;
    const res = await engine.delete_local_ai_model(pickedModel);
    if (res?.status) setSt(res.status);
  };

  return (
    <div>
      <SectionLabel>{tr(lang, 'LOCAL AI (OLLAMA · OFFLINE & SMART COMMANDS)', 'PAIKALLINEN AI (OLLAMA)')}</SectionLabel>
      <Card>
        <div className="flex items-center justify-between gap-2">
          <div className="text-[13.5px] font-semibold text-[#F1F3F7]">
            {tr(lang, 'On-device Local AI', 'Paikallinen tekoäly koneella')}
          </div>
          <span className={`text-[9.5px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded-[7px] border ${badge.cls}`}>
            {badge.text}
          </span>
        </div>

        <div className="text-[11.5px] text-[#969EAE] leading-relaxed">
          {tr(
            lang,
            'Optional (off by default). Runs a compact model locally via Ollama so Orbi understands natural phrasing for PC commands without hard-coded keywords and can chat offline with zero tokens.',
            'Valinnainen (oletuksena pois). Ajaa pienen mallin paikallisesti Ollaman kautta, jotta Orbi ymmärtää luonnollisia PC-komentoja ja toimii ilman nettiä tai API-kuluja.'
          )}
        </div>

        {/* Model selector */}
        <div className="flex flex-col gap-1">
          <div className="text-[11.5px] font-semibold text-[#969EAE]">
            {tr(lang, 'Local model', 'Paikallinen malli')}
          </div>
          <div className="flex items-center gap-1.5">
            <select
              value={pickedModel}
              disabled={installing}
              onChange={(e) => void handleModelChange(e.target.value)}
              className={`${inputCls} flex-1 min-w-0`}
            >
              {allChoices.map((c) => (
                <option key={c.id} value={c.id} className="bg-[#12141A]">
                  {c.label}
                </option>
              ))}
            </select>
            {hasPicked && !installing && (
              <button
                type="button"
                onClick={() => void removeModel()}
                title={tr(lang, 'Remove downloaded model to free disk space', 'Poista ladattu malli levytilan vapauttamiseksi')}
                className="w-[34px] h-[34px] rounded-[11px] bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E] text-[#969EAE] hover:text-[#FF5A6E] flex items-center justify-center cursor-pointer shrink-0"
              >
                <Icon name="trash" size={15} />
              </button>
            )}
          </div>
        </div>

        {/* Progress bar while installing */}
        {installing && (
          <div className="flex flex-col gap-1.5 pt-0.5">
            <div className="h-[6px] w-full bg-[#0A0B0E] border border-[#1E222D] rounded-full overflow-hidden">
              <div
                className="h-full bg-[#B8FF00] transition-all duration-300"
                style={{ width: `${Math.max(6, Math.min(100, st?.progress ?? 10))}%` }}
              />
            </div>
            <div className="flex items-center justify-between gap-2 text-[11.5px] text-[#969EAE]">
              <span className="truncate">{st?.message || tr(lang, 'Installing…', 'Asennetaan…')}</span>
              <span className="font-mono text-[#B8FF00] shrink-0">{st?.progress ?? 0}%</span>
            </div>
          </div>
        )}

        {/* Action buttons: Install / Download / Cancel / Refresh */}
        {(!st?.installed || !hasPicked || installing) && (
          <div className="flex items-center gap-2 pt-0.5">
            {installing ? (
              <Btn onClick={() => void cancelInstall()}>
                {tr(lang, 'Cancel', 'Peruuta')}
              </Btn>
            ) : (
              <>
                <Btn primary onClick={() => void startInstall()}>
                  {!st?.installed
                    ? tr(lang, 'Install Local AI', 'Asenna paikallinen AI')
                    : !st?.running
                      ? tr(lang, `Start & set up ${pickedModel}`, `Käynnistä & asenna ${pickedModel}`)
                      : tr(lang, `Download ${pickedModel}`, `Lataa ${pickedModel}`)}
                </Btn>
                <Btn disabled={refreshing} onClick={() => void refresh()}>
                  {refreshing ? '…' : tr(lang, 'Refresh', 'Päivitä')}
                </Btn>
              </>
            )}
          </div>
        )}

        {/* Status / error messages */}
        {!installing && st?.error && (
          <div className="text-[11.5px] text-[#FF5A6E] leading-snug">
            ✗ {st.error}
          </div>
        )}
        {!installing && !st?.error && st?.stage === 'done' && st?.message && (
          <div className="text-[11.5px] text-[#B8FF00] leading-snug">
            ✓ {st.message}
          </div>
        )}

        {/* Toggles once installed & model downloaded */}
        {st?.installed && hasPicked && !installing && (
          <div className="flex flex-col gap-2 pt-1 border-t border-[#1E222D]">
            <Toggle
              label={tr(lang, 'Enable Local AI', 'Ota paikallinen AI käyttöön')}
              hint={tr(
                lang,
                'Upgrades Orbi Tools in the model picker to Local AI for offline chat & PC control.',
                'Päivittää Orbi Tools -tilan paikalliseksi tekoälyksi offline-keskusteluun ja PC-hallintaan.'
              )}
              value={enabled}
              onChange={(v) => void setSetting('local_ai_enabled', v)}
            />
            {enabled && (
              <Toggle
                label={tr(lang, 'Smart local command understanding', 'Älykäs paikallinen komentojen tulkinta')}
                hint={tr(
                  lang,
                  'Simple commands (e.g. "open spotify") stay instant via Orbi Tools; natural PC & Orbi commands run on Local AI with zero cloud quota.',
                  'Selkeät pikakomennot (esim. "avaa spotify") ajetaan heti Orbi Toolsilla; luonnolliset PC- ja Orbi-komennot tulkitaan paikallisella AI:lla ilman pilvikiintiötä.'
                )}
                value={smartRouting}
                onChange={(v) => void setSetting('local_ai_router', v)}
              />
            )}
          </div>
        )}
      </Card>
    </div>
  );
};

const SettingsBody: React.FC<{
  engine: Engine;
  lang: LangCode;
  muted: boolean;
  onLang: (l: LangCode) => void;
  onMute: () => void;
  onTalkKey?: (name: string) => void;
  quick: QuickItem[];
  onQuick: (items: QuickItem[]) => void;
  onRunCommand?: (cmd: string) => void;
  initialSub?: SettingsSubTab;
}> = ({ engine, lang, muted, onLang, onMute, onTalkKey, quick, onQuick, onRunCommand, initialSub = 'general' }) => {
  const [sub, setSub] = useState<SettingsSubTab>(initialSub);
  const [s, setS] = useState<Settings | null>(null);
  const [capturing, setCapturing] = useState(false);
  const [items, setItems] = useState<QuickItem[]>(quick);
  const [newNote, setNewNote] = useState('');
  const [appName, setAppName] = useState('');
  const [appTarget, setAppTarget] = useState('');

  const checkKey = (mode: string) =>
    engine.check_key ? engine.check_key(mode) : Promise.resolve({ ok: false, text: 'Not supported' });

  useEffect(() => {
    setSub(initialSub);
  }, [initialSub]);

  useEffect(() => {
    setItems(quick);
  }, [quick]);

  useEffect(() => {
    void engine.get_settings().then(setS);
  }, [engine]);

  const set = async (k: string, v: unknown) => setS(await engine.set_setting(k, v));
  const saveKey = async (mode: string, v: string) => {
    const keys = await engine.set_key(mode, v);
    setS((p) => (p ? { ...p, keys } : p));
  };
  const captureKey = async () => {
    setCapturing(true);
    try {
      const name = await engine.capture_key();
      setS((p) => (p ? { ...p, talkKey: name } : p));
      onTalkKey?.(name);
    } finally {
      setCapturing(false);
    }
  };
  const saveItems = async (next: QuickItem[]) => {
    setItems(next);
    onQuick(await engine.save_quick_items(next));
  };

  if (!s) {
    return <div className="pt-8 text-center text-[13px] text-[#969EAE]">Loading…</div>;
  }

  const subTabs: Array<{ id: SettingsSubTab; label: string }> = [
    { id: 'general', label: tr(lang, 'General', 'Yleiset') },
    { id: 'voice', label: tr(lang, 'Voice', 'Ääni') },
    { id: 'ai', label: tr(lang, 'AI & PC', 'AI & PC') },
    { id: 'quick', label: tr(lang, 'Quick Bar', 'Pikapalkki') },
  ];

  const perms: Array<[string, string]> = [
    ['ask_once', tr(lang, 'Ask once per folder', 'Kysy kerran per kansio')],
    ['always_ask', tr(lang, 'Always ask', 'Kysy aina')],
    ['dont_ask', tr(lang, "Always allow (don't ask)", 'Salli aina (älä kysy)')],
    ['never', tr(lang, 'Never allow (block)', 'Älä koskaan salli (estä)')],
  ];

  return (
    <div className="flex flex-col gap-3">
      {/* Sub-tab bar — exact match to the desktop screenshot */}
      <div className="grid grid-cols-4 gap-1 bg-[#0A0B0E] border border-[#1E222D] rounded-[13px] p-1">
        {subTabs.map((t) => {
          const active = sub === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setSub(t.id)}
              className={`h-[30px] rounded-[10px] text-[12px] font-bold cursor-pointer transition-colors ${
                active
                  ? 'bg-[#1D2808] border border-[#B8FF00]/50 text-[#B8FF00]'
                  : 'border border-transparent text-[#969EAE] hover:text-[#F1F3F7] hover:bg-[#191C24]'
              }`}
            >
              {t.label}
            </button>
          );
        })}
      </div>

      {sub === 'general' && (
        <div className="flex flex-col gap-3 orbi-fade-in">
          <div>
            <SectionLabel>{tr(lang, 'START & BACKGROUND POPUP', 'KÄYNNISTYS & TAUSTAPOPUP')}</SectionLabel>
            <Card>
              <Toggle
                label={tr(lang, 'Start with Windows', 'Käynnistä Windowsin mukana')}
                hint={tr(lang, 'Launch Orbi automatically when you sign in.', 'Käynnistä Orbi automaattisesti kirjautuessa.')}
                value={Boolean(s.start_with_windows)}
                onChange={(v) => void set('start_with_windows', v)}
              />
              <Toggle
                label={tr(lang, 'Open my last chat on start', 'Avaa viimeisin keskustelu käynnistyksessä')}
                hint={tr(lang, 'Pick up right where you left off.', 'Jatka siitä mihin jäit.')}
                value={s.reopen_last_chat}
                onChange={(v) => void set('reopen_last_chat', v)}
              />
              <Toggle
                label={tr(lang, 'Open Orbi minimized', 'Avaa Orbi pienennettynä')}
                hint={tr(lang, 'Start quietly in the background.', 'Käynnistä hiljaa taustalle.')}
                value={s.start_minimized}
                onChange={(v) => void set('start_minimized', v)}
              />
              <Toggle
                label={tr(lang, 'Show popup on background activity', 'Näytä popup taustatoiminnassa')}
                hint={tr(
                  lang,
                  'Automatically pops up while listening, thinking, or answering when minimized (unless closed on purpose).',
                  'Aukeaa automaattisesti kun Orbi kuuntelee, ajattelee tai vastaa pienennettynä (ellei suljettu tarkoituksella).'
                )}
                value={s.popup_on_background ?? true}
                onChange={(v) => void set('popup_on_background', v)}
              />
              <Toggle
                label={tr(lang, 'Always show mini popup when minimized', 'Näytä mini-popup aina pienennettynä')}
                hint={tr(
                  lang,
                  'Keep the compact floating popup visible whenever you minimize Orbi.',
                  'Pidä kompakti kelluva popup näkyvillä aina kun pienennät ikkunan.'
                )}
                value={s.popup_when_minimized ?? false}
                onChange={(v) => void set('popup_when_minimized', v)}
              />
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, 'LANGUAGE', 'KIELI')}</SectionLabel>
            <Card>
              <div className="flex gap-2">
                {(['en', 'fi'] as LangCode[]).map((l) => (
                  <Btn key={l} primary={lang === l} className="flex-1" onClick={() => onLang(l)}>
                    {l === 'fi' ? 'Suomi (FI)' : 'English (EN)'}
                  </Btn>
                ))}
              </div>
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, 'SAVED NOTES', 'MUISTIINPANOT')}</SectionLabel>
            <Card>
              {(s.notes ?? []).length === 0 ? (
                <div className="text-[12px] text-[#969EAE]">
                  {tr(lang, 'Nothing yet. Say "remember that …" or add a note below.', 'Ei vielä mitään. Sano "muista että …" tai lisää alle.')}
                </div>
              ) : (
                <div className="flex flex-col gap-1.5">
                  {(s.notes ?? []).map((n, idx) => (
                    <div key={`${idx}-${n}`} className="flex items-center gap-2 bg-[#0A0B0E] border border-[#1E222D] rounded-[10px] px-3 py-1.5">
                      <span className="flex-1 text-[12.5px] text-[#F1F3F7] break-words">{n}</span>
                      <button
                        type="button"
                        onClick={() => void set('remove_note', idx)}
                        className="text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer p-1"
                        title={tr(lang, 'Delete', 'Poista')}
                      >
                        <Icon name="trash" size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div className="flex gap-1.5">
                <input
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && newNote.trim()) {
                      void set('add_note', newNote.trim());
                      setNewNote('');
                    }
                  }}
                  className={`${inputCls} flex-1 min-w-0`}
                  placeholder={tr(lang, 'Add a memory note…', 'Lisää muistiinpano…')}
                />
                <Btn
                  primary
                  disabled={!newNote.trim()}
                  onClick={() => {
                    void set('add_note', newNote.trim());
                    setNewNote('');
                  }}
                >
                  {tr(lang, 'Add', 'Lisää')}
                </Btn>
              </div>
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, 'ABOUT', 'TIETOJA')}</SectionLabel>
            <Card>
              <div className="text-[13px] font-semibold text-[#F1F3F7]">Orbi v{s.version} · Desktop WebView2</div>
              <div className="text-[11.5px] text-[#969EAE] leading-relaxed">
                {tr(
                  lang,
                  'Wake word training is still in the classic Orbi.pyw window. Everything else works right here.',
                  'Herätyssanan koulutus on vielä klassisessa Orbi.pyw-ikkunassa. Kaikki muu toimii suoraan tässä.'
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      {sub === 'voice' && (
        <div className="flex flex-col gap-3 orbi-fade-in">
          <div>
            <SectionLabel>{tr(lang, 'SPEECH OUTPUT', 'PUHEEN TOISTO')}</SectionLabel>
            <Card>
              <Toggle
                label={tr(lang, 'Voice replies on', 'Puhevastaukset päällä')}
                value={!muted}
                onChange={onMute}
              />
              <Toggle
                label={tr(lang, 'Read typed replies too', 'Lue myös kirjoitetut vastaukset')}
                hint={tr(lang, 'Off: only spoken questions are answered aloud.', 'Pois: vain puhuttuihin vastataan ääneen.')}
                value={s.read_typed_replies}
                onChange={(v) => void set('read_typed_replies', v)}
              />
              <div className="pt-1">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="text-[13px] font-semibold text-[#F1F3F7]">{tr(lang, 'Speed', 'Puheen nopeus')}</div>
                    <div className="text-[11px] text-[#969EAE]">{tr(lang, 'How fast Orbi talks.', 'Kuinka nopeasti Orbi puhuu.')}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[12px] font-bold text-[#B8FF00]">
                      {s.speed > 0 ? `+${s.speed}` : s.speed}%
                    </span>
                    <button
                      type="button"
                      onClick={() => void engine.test_voice?.()}
                      className="h-7 px-3 rounded-[9px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[11.5px] font-bold text-[#F1F3F7] cursor-pointer transition-colors"
                    >
                      {tr(lang, 'Test', 'Testaa')}
                    </button>
                  </div>
                </div>
                <input
                  type="range"
                  min={-30}
                  max={40}
                  value={s.speed}
                  onChange={(e) => setS({ ...s, speed: Number(e.target.value) })}
                  onMouseUp={(e) => void set('speed', Number((e.target as HTMLInputElement).value))}
                  onTouchEnd={(e) => void set('speed', Number((e.target as HTMLInputElement).value))}
                  onKeyUp={(e) => void set('speed', Number((e.target as HTMLInputElement).value))}
                  className="orbi-slider w-full mt-2"
                />
              </div>
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, 'TALKING & MICROPHONE', 'PUHUMINEN & MIKROFONI')}</SectionLabel>
            <Card>
              <Toggle
                label={tr(lang, 'Check speech before sending', 'Tarkista puhe ennen lähetystä')}
                hint={tr(
                  lang,
                  'Your spoken words go into the text box first so you can fix them.',
                  'Puhutut sanat menevät ensin tekstikenttään tarkistettavaksi.'
                )}
                value={s.review_speech}
                onChange={(v) => void set('review_speech', v)}
              />
              <div className="flex items-center gap-3 pt-1">
                <div className="flex-1 min-w-0">
                  <div className="text-[13.5px] font-semibold">
                    {tr(lang, 'Talk key', 'Puhenäppäin')}:{' '}
                    <span className="font-mono text-[#B8FF00]">{s.talkKey}</span>
                  </div>
                  <div className="text-[11.5px] text-[#969EAE]">
                    {tr(lang, 'Hold to talk anywhere, tap to send checked text.', 'Pidä pohjassa puhuaksesi, napauta lähettääksesi.')}
                  </div>
                </div>
                <Btn disabled={capturing} onClick={() => void captureKey()}>
                  {capturing ? tr(lang, 'Press key…', 'Paina…') : tr(lang, 'Change', 'Vaihda')}
                </Btn>
              </div>
              {s.mic && (
                <div className="text-[12px] text-[#969EAE] bg-[#0A0B0E] border border-[#1E222D] rounded-[10px] px-3 py-1.5">
                  {tr(lang, 'Microphone', 'Mikrofoni')}: <span className="text-[#F1F3F7]">{s.mic}</span>
                </div>
              )}
            </Card>
          </div>
        </div>
      )}

      {sub === 'ai' && (
        <div className="flex flex-col gap-3 orbi-fade-in">
          <div>
            <SectionLabel>{tr(lang, 'AI MODELS', 'AI-MALLIT')}</SectionLabel>
            <Card>
              <Toggle
                label={tr(lang, 'Free models only', 'Vain ilmaiset mallit')}
                hint={tr(lang, 'Hides paid API models from the picker.', 'Piilottaa maksulliset mallit.')}
                value={s.free_only}
                onChange={(v) => void set('free_only', v)}
              />
              <Toggle
                label={tr(lang, 'Suggest a better model', 'Ehdota parempaa mallia')}
                value={s.smart_model_suggest}
                onChange={(v) => void set('smart_model_suggest', v)}
              />
            </Card>
          </div>

          <LocalAiSection engine={engine} lang={lang} s={s} setSetting={set} />

          <div>
            <SectionLabel>{tr(lang, 'AI KEYS (WINDOWS CREDENTIAL MANAGER)', 'AI-AVAIMET')}</SectionLabel>
            <Card className="gap-3.5">
              <KeyField
                label={tr(lang, 'Gemini API key', 'Gemini API -avain')}
                hint="aistudio.google.com → Get API key"
                mode="gemini"
                s={s}
                lang={lang}
                save={saveKey}
                check={checkKey}
              />
              <KeyField
                label={tr(lang, 'OpenRouter API key', 'OpenRouter API -avain')}
                hint="openrouter.ai → Keys → Create key"
                mode="openrouter"
                s={s}
                lang={lang}
                save={saveKey}
                check={checkKey}
              />
              <KeyField
                label={tr(lang, 'Claude API key (credits)', 'Claude API -avain')}
                hint="platform.claude.com → API keys"
                mode="claude"
                s={s}
                lang={lang}
                save={saveKey}
                check={checkKey}
              />
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, 'PC & FOLDER PERMISSIONS', 'TIETOKONEEN LUVAT')}</SectionLabel>
            <Card>
              <div className="text-[13px] font-semibold">
                {tr(lang, 'When AI wants to access a folder or run a command', 'Kun AI haluaa käyttää kansiota tai ajaa komennon')}
              </div>
              <select
                value={s.permission_mode}
                onChange={(e) => void set('permission_mode', e.target.value)}
                className={`${inputCls} w-full`}
              >
                {perms.map(([v, l]) => (
                  <option key={v} value={v} className="bg-[#12141A]">
                    {l}
                  </option>
                ))}
              </select>
              {s.shared_edition && (
                <Toggle
                  label={tr(lang, 'Full shell access', 'Täysi komentorivin käyttö')}
                  value={s.shell_access}
                  onChange={(v) => void set('shell_access', v)}
                />
              )}
              {s.always_allow.length > 0 && (
                <div className="flex items-center gap-2 pt-1 text-[11.5px] text-[#969EAE]">
                  <span className="flex-1 truncate">
                    {tr(lang, 'Always allowed', 'Aina sallittu')}: {s.always_allow.join(', ')}
                  </span>
                  <Btn onClick={() => void set('forget_always_allow', true)}>{tr(lang, 'Forget', 'Unohda')}</Btn>
                </div>
              )}
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, s.shared_edition ? 'TRUSTED FOLDERS' : 'PROJECT FOLDERS', s.shared_edition ? 'LUOTETUT KANSIOT' : 'PROJEKTIKANSIOT')}</SectionLabel>
            <Card>
              {(s.project_folders ?? []).length === 0 ? (
                <div className="text-[12px] text-[#969EAE]">
                  {tr(lang, 'No folders added yet.', 'Ei kansioita vielä.')}
                </div>
              ) : (
                <div className="flex flex-col gap-1.5">
                  {(s.project_folders ?? []).map((f) => (
                    <div key={f} className="flex items-center gap-2 bg-[#0A0B0E] border border-[#1E222D] rounded-[10px] px-3 py-1.5">
                      <span className="flex-1 font-mono text-[11.5px] text-[#F1F3F7] truncate" title={f}>{f}</span>
                      <button
                        type="button"
                        onClick={() => void set('remove_folder', f)}
                        className="text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer p-1"
                        title={tr(lang, 'Remove', 'Poista')}
                      >
                        <Icon name="trash" size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div>
                <Btn onClick={() => void set('add_folder', '')}>
                  + {tr(lang, 'Add folder…', 'Lisää kansio…')}
                </Btn>
              </div>
            </Card>
          </div>

          <div>
            <SectionLabel>{tr(lang, 'CUSTOM APPS', 'OMAT OHJELMAT')}</SectionLabel>
            <Card>
              {Object.keys(s.apps ?? {}).length === 0 ? (
                <div className="text-[12px] text-[#969EAE]">
                  {tr(lang, 'Add short names for apps or scripts so you can say "open <name>".', 'Lisää lyhyitä nimiä sovelluksille, jotta voit sanoa "avaa <nimi>".')}
                </div>
              ) : (
                <div className="flex flex-col gap-1.5">
                  {Object.entries(s.apps ?? {}).map(([k, v]) => (
                    <div key={k} className="flex items-center gap-2 bg-[#0A0B0E] border border-[#1E222D] rounded-[10px] px-3 py-1.5">
                      <span className="text-[12px] font-bold text-[#B8FF00] shrink-0">{k}</span>
                      <span className="flex-1 font-mono text-[11px] text-[#969EAE] truncate" title={v}>{v}</span>
                      <button
                        type="button"
                        onClick={() => void set('remove_app', k)}
                        className="text-[#969EAE] hover:text-[#FF5A6E] cursor-pointer p-1"
                        title={tr(lang, 'Remove', 'Poista')}
                      >
                        <Icon name="trash" size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div className="flex gap-1.5">
                <input
                  value={appName}
                  onChange={(e) => setAppName(e.target.value)}
                  className={`${inputCls} w-[105px]`}
                  placeholder={tr(lang, 'Name', 'Nimi')}
                />
                <input
                  value={appTarget}
                  onChange={(e) => setAppTarget(e.target.value)}
                  className={`${inputCls} flex-1 min-w-0`}
                  placeholder={tr(lang, 'Path or command', 'Polku tai komento')}
                />
                <Btn
                  primary
                  disabled={!appName.trim() || !appTarget.trim()}
                  onClick={() => {
                    void set('add_app', { name: appName.trim(), target: appTarget.trim() });
                    setAppName('');
                    setAppTarget('');
                  }}
                >
                  {tr(lang, 'Add', 'Lisää')}
                </Btn>
              </div>
            </Card>
          </div>
        </div>
      )}

      {sub === 'quick' && (
        <QuickBarBuilder
          lang={lang}
          items={items}
          onSave={(next) => void saveItems(next)}
          onTest={onRunCommand}
        />
      )}
    </div>
  );
};

// ------------------------------------------------------------------ Chats Body
const ChatsBody: React.FC<{ engine: Engine; lang: LangCode; onOpen: (id: string) => void }> = ({
  engine,
  lang,
  onOpen,
}) => {
  const [list, setList] = useState<ChatSummary[] | null>(null);
  useEffect(() => {
    void engine.list_chats(50).then(setList);
  }, [engine]);

  if (!list) return <div className="pt-8 text-center text-[13px] text-[#969EAE]">Loading…</div>;
  if (list.length === 0) {
    return (
      <div className="pt-8 text-center text-[13px] text-[#969EAE]">
        {tr(lang, 'No saved chats yet.', 'Ei tallennettuja keskusteluja.')}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2 orbi-fade-in">
      {list.map((c) => (
        <div
          key={c.id}
          className="flex items-center rounded-[14px] border border-[#1E222D] bg-[#161922] hover:border-[#2B3140] transition-colors"
        >
          <button
            type="button"
            onClick={() => onOpen(c.id)}
            className="flex-1 min-w-0 text-left px-3.5 py-2.5 cursor-pointer"
          >
            <div className="text-[13.5px] font-semibold text-[#F1F3F7] truncate">
              {c.title.split('  ·  ')[1] ?? c.title}
            </div>
            <div className="text-[11.5px] text-[#969EAE] mt-0.5">
              {c.title.split('  ·  ')[0]} · {c.count} {tr(lang, 'messages', 'viestiä')}
            </div>
          </button>
          <button
            type="button"
            onClick={async () => {
              await engine.delete_chat(c.id);
              setList((l) => (l ?? []).filter((x) => x.id !== c.id));
            }}
            className="w-9 h-9 mr-1.5 rounded-[10px] hover:bg-[#191C24] text-[#969EAE] hover:text-[#FF5A6E] flex items-center justify-center cursor-pointer"
            title={tr(lang, 'Delete', 'Poista')}
          >
            <Icon name="trash" size={16} />
          </button>
        </div>
      ))}
    </div>
  );
};

// ------------------------------------------------------------------ Steps Body
const StepsBody: React.FC<{ lang: LangCode; steps: StepItem[] }> = ({ lang, steps }) => {
  const [openIds, setOpenIds] = useState<Record<string, boolean>>({});
  const toggleStep = (id: string) => setOpenIds((prev) => ({ ...prev, [id]: !prev[id] }));

  const text = steps
    .map((s, i) => {
      const head = `${i + 1}. ${s.desc}${s.cmd ? ` [${s.cmd}]` : ''} (${s.status}${s.duration ? `, ${s.duration.toFixed(1)}s` : ''})`;
      const extra = [s.detail, s.result ? `Result: ${s.result}` : ''].filter(Boolean).join('\n   ');
      return extra ? `${head}\n   ${extra}` : head;
    })
    .join('\n');
  const [copied, setCopied] = useState(false);

  return (
    <div className="flex flex-col gap-2.5 orbi-fade-in">
      <div className="flex items-center justify-between">
        <SectionLabel>{tr(lang, 'LIVE ACTIVITY TRACE', 'LIVE-VAIHEET')}</SectionLabel>
        {steps.length > 0 && (
          <Btn
            onClick={() => {
              void navigator.clipboard?.writeText(text);
              setCopied(true);
              window.setTimeout(() => setCopied(false), 1200);
            }}
          >
            {copied ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy trace', 'Kopioi')}
          </Btn>
        )}
      </div>
      {steps.length === 0 ? (
        <Card>
          <div className="text-[13px] text-[#969EAE]">
            {tr(
              lang,
              'No steps yet. Real-time tool calls and progress appear here while Orbi works.',
              'Ei vaiheita vielä. Reaaliaikaiset työkalut näkyvät tässä, kun Orbi työskentelee.'
            )}
          </div>
        </Card>
      ) : (
        <div className="flex flex-col gap-1.5">
          {steps.map((s, i) => {
            const hasInfo = Boolean(s.detail || s.result || s.cmd);
            const isOpen = hasInfo && Boolean(openIds[s.id]);
            const showCmd = Boolean(s.cmd && (!s.detail || !s.detail.includes(s.cmd)));
            return (
              <div
                key={s.id}
                className={`rounded-[13px] border transition-colors ${
                  isOpen ? 'border-[#2E3445] bg-[#161922]' : 'border-[#1E222D] bg-[#161922]'
                } ${hasInfo ? 'hover:border-[#2B3140]' : ''}`}
              >
                <button
                  type="button"
                  disabled={!hasInfo}
                  onClick={() => {
                    if (hasInfo) toggleStep(s.id);
                  }}
                  className={`w-full flex items-start gap-2.5 px-3 py-2.5 text-left ${
                    hasInfo ? 'cursor-pointer' : 'cursor-default'
                  }`}
                >
                  <span
                    className="w-[20px] h-[20px] rounded-full flex items-center justify-center text-[10px] font-extrabold shrink-0 mt-0.5"
                    style={{
                      color: s.status === 'running' ? C.amber : s.status === 'error' ? C.coral : C.lime,
                      background:
                        s.status === 'running' ? '#2B2009' : s.status === 'error' ? '#2C1218' : C.limeBg,
                    }}
                  >
                    {s.status === 'running' ? '●' : s.status === 'error' ? '✕' : '✓'}
                  </span>
                  <div className="flex-1 min-w-0">
                    <div className="text-[13px] font-medium text-[#F1F3F7] break-words">
                      {i + 1}. {s.desc}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0 mt-0.5">
                    <span className="font-mono text-[11.5px] text-[#969EAE] tabular-nums">
                      {s.status === 'running' ? 'live…' : s.duration > 0 ? `${s.duration.toFixed(1)}s` : ''}
                    </span>
                    {hasInfo && (
                      <span className="text-[10px] text-[#646C7C]" aria-hidden="true">
                        {isOpen ? '▴' : '▾'}
                      </span>
                    )}
                  </div>
                </button>
                {isOpen && (
                  <div className="mx-3 mb-2.5 px-2.5 py-2 rounded-[9px] bg-[#0E1016] border border-[#1E222D] flex flex-col gap-1.5 orbi-fade-in">
                    {s.detail && (
                      <div className="text-[12px] text-[#CFD5E2] whitespace-pre-wrap break-words leading-relaxed">
                        {s.detail}
                      </div>
                    )}
                    {showCmd && (
                      <div className="text-[11px] font-mono text-[#969EAE] whitespace-pre-wrap break-all">
                        {s.cmd}
                      </div>
                    )}
                    {s.result && (
                      <div
                        className={`text-[11.5px] whitespace-pre-wrap break-words pt-1 border-t border-[#1E222D] ${
                          s.status === 'error' ? 'text-[#FF5A6E]' : 'text-[#B8FF00]/90'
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
    </div>
  );
};

// ------------------------------------------------------------------ Extended Usage & Limits Body (Android v2.0 style + Wide Desktop Detail)
const fmt = (n: unknown) =>
  typeof n === 'number' ? (Number.isInteger(n) ? n.toLocaleString() : n.toFixed(2)) : String(n ?? '');

const fmtCompactTok = (n: number): string => {
  if (!Number.isFinite(n) || n <= 0) return '0';
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`;
  return String(Math.round(n));
};

const fmtTime = (iso: unknown): string | null => {
  if (typeof iso !== 'string' || !iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

const ProviderTable: React.FC<{
  data: Record<string, any> | null | undefined;
  emptyText: string;
}> = ({ data, emptyText }) => {
  const entries = data && !data.error ? Object.entries(data) : [];
  if (!entries.length) {
    return <div className="text-[12px] text-[#646C7C]">{emptyText}</div>;
  }
  return (
    <div className="flex flex-col gap-1.5">
      {entries.map(([model, v]) => {
        const obj = v && typeof v === 'object' ? v : null;
        const reqs = Number(obj?.requests ?? obj?.answers ?? 0);
        const inp = Number(obj?.input ?? 0);
        const out = Number(obj?.output ?? 0);
        const tot = inp + out;
        const limitedAt = obj?.limited_at || obj?.busy_at;
        return (
          <div
            key={model}
            className="flex items-center gap-2 rounded-[10px] bg-[#101218] border border-[#1E222D] px-2.5 py-1.5 text-[12px]"
          >
            <div className="flex-1 min-w-0">
              <div className="font-semibold text-[#F1F3F7] truncate">{model}</div>
              {limitedAt && (
                <div className="text-[10.5px] text-[#FF5A6E]">
                  {obj?.limited_at ? `429 limit at ${limitedAt}` : `Busy at ${limitedAt}`}
                </div>
              )}
            </div>
            <div className="text-right font-mono shrink-0">
              <div className="text-[#F1F3F7] font-bold">{reqs} req</div>
              {tot > 0 && <div className="text-[10.5px] text-[#969EAE]">~{fmtCompactTok(tot)} tok</div>}
            </div>
          </div>
        );
      })}
    </div>
  );
};

const UsageBody: React.FC<{
  engine: Engine;
  lang: LangCode;
  info: EngineInfo | null;
  messages: ChatMessage[];
  onResetChat?: () => void;
}> = ({ engine, lang, info, messages, onResetChat }) => {
  const [u, setU] = useState<Usage | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    setErr(null);
    void engine
      .usage()
      .then(setU)
      .catch((e) => setErr(String(e)));
  }, [engine]);
  useEffect(load, [load]);

  if (err) {
    return (
      <div className="flex flex-col gap-2 pt-4">
        <div className="rounded-[13px] px-3 py-2.5 bg-[#2C1218] border border-[#FF5C77]/40 text-[12.5px] text-[#FF5C77]">
          {err}
        </div>
        <Btn onClick={load}>{tr(lang, 'Retry', 'Yritä uudelleen')}</Btn>
      </div>
    );
  }

  if (!u) return <div className="pt-8 text-center text-[13px] text-[#969EAE]">Loading…</div>;
  const wins = u?.pro?.windows as Record<string, any> | undefined;

  // Compute aggregate today metrics across all providers
  const sumMap = (m: Record<string, any> | undefined) => {
    let reqs = 0;
    let tok = 0;
    if (m && !m.error) {
      for (const v of Object.values(m)) {
        if (v && typeof v === 'object') {
          reqs += Number(v.requests ?? v.answers ?? 0);
          tok += Number(v.input ?? 0) + Number(v.output ?? 0);
        }
      }
    }
    return { reqs, tok };
  };

  const gemSum = sumMap(u.gemini);
  const agSum = sumMap(u.antigravity);
  const ocSum = sumMap(u.opencode);
  const proTodayReqs = Number(u.claude_pro?.today?.requests ?? 0);
  const proTodayTok = Number(u.claude_pro?.today?.input ?? 0) + Number(u.claude_pro?.today?.output ?? 0);
  const apiTodayReqs = Number(u.claude?.today?.requests ?? 0);
  const apiTodayTok = Number(u.claude?.today?.input ?? 0) + Number(u.claude?.today?.output ?? 0);

  const todayTotalReqs = gemSum.reqs + agSum.reqs + ocSum.reqs + proTodayReqs + apiTodayReqs;
  const todayTotalTok = gemSum.tok + agSum.tok + ocSum.tok + proTodayTok + apiTodayTok;

  const userTurns = messages.filter((m) => m.role === 'user').length;
  const aiReplies = messages.filter((m) => m.role === 'jarvis').length;
  const chatChars = messages.reduce((acc, m) => acc + (m.text?.length || 0), 0);
  const chatContextTok = Math.round(chatChars / 4);
  const geminiResetLabel = fmtTime(u.gemini_reset);

  return (
    <div className="flex flex-col gap-3 orbi-fade-in">
      <div className="flex items-center justify-between">
        <SectionLabel>{tr(lang, 'USAGE & LIMITS', 'KÄYTTÖ & RAJAT')}</SectionLabel>
        <button
          type="button"
          onClick={load}
          className="h-7 px-2.5 rounded-[10px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] text-[11px] font-semibold text-[#969EAE] hover:text-[#B8FF00] inline-flex items-center gap-1 cursor-pointer"
        >
          <Icon name="refresh" size={13} />
          {tr(lang, 'Refresh', 'Päivitä')}
        </button>
      </div>

      {/* 1. ACTIVE ENGINE Hero Card (matching Android v2.0!) */}
      <div className="rounded-[16px] border border-[#B8FF00]/45 bg-[#12170D] px-4 py-3 flex flex-col gap-1">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[10px] font-extrabold uppercase tracking-[1.2px] text-[#B8FF00]">
            {tr(lang, 'ACTIVE ENGINE', 'AKTIIVINEN MOOTTORI')}
          </span>
          <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[#1D2808] border border-[#B8FF00]/45 text-[#B8FF00]">
            {info?.mode === 'local' ? tr(lang, 'OFFLINE', 'PAIKALLINEN') : tr(lang, 'ACTIVE', 'KÄYTÖSSÄ')}
          </span>
        </div>
        <div className="text-[17px] font-extrabold text-[#F1F3F7] leading-snug">
          {info ? info.modelLabel || info.modeName : 'Orbi'}
        </div>
        <div className="text-[11.5px] font-mono text-[#969EAE] truncate">
          {info ? `${info.modeName}${info.model ? ` · ${info.model}` : ''}` : '—'}
        </div>
      </div>

      {/* 2. 4-Card KPI Metric Grid (matching Android v2.0!) */}
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-[14px] border border-[#1E222D] bg-[#141720] px-3.5 py-2.5">
          <div className="text-[9.5px] font-extrabold uppercase tracking-[1px] text-[#969EAE]">
            {tr(lang, 'TODAY REQUESTS', 'PYYNNÖT TÄNÄÄN')}
          </div>
          <div className="text-[20px] font-extrabold font-mono text-[#B8FF00] mt-0.5 tabular-nums">
            {todayTotalReqs}
          </div>
        </div>
        <div className="rounded-[14px] border border-[#1E222D] bg-[#141720] px-3.5 py-2.5">
          <div className="text-[9.5px] font-extrabold uppercase tracking-[1px] text-[#969EAE]">
            {tr(lang, 'TODAY TOKENS', 'TOKENIT TÄNÄÄN')}
          </div>
          <div className="text-[20px] font-extrabold font-mono text-[#38BDF8] mt-0.5 tabular-nums">
            ~{fmtCompactTok(todayTotalTok)}
          </div>
        </div>
        <div className="rounded-[14px] border border-[#1E222D] bg-[#141720] px-3.5 py-2.5">
          <div className="text-[9.5px] font-extrabold uppercase tracking-[1px] text-[#969EAE]">
            {tr(lang, 'CHAT CONTEXT', 'CHAT-KONTEKSTI')}
          </div>
          <div className="text-[20px] font-extrabold font-mono text-[#FFB020] mt-0.5 tabular-nums">
            ~{fmtCompactTok(chatContextTok)} tok
          </div>
        </div>
        <div className="rounded-[14px] border border-[#1E222D] bg-[#141720] px-3.5 py-2.5">
          <div className="text-[9.5px] font-extrabold uppercase tracking-[1px] text-[#969EAE]">
            {tr(lang, 'TURNS / PROMPTS', 'VUOROT / VIESTIT')}
          </div>
          <div className="text-[20px] font-extrabold font-mono text-[#F1F3F7] mt-0.5 tabular-nums">
            {aiReplies} / {userTurns}
          </div>
        </div>
      </div>

      {/* 3. Claude Pro Live Plan Windows (when available) */}
      <Card>
        <div className="flex items-center justify-between gap-2">
          <div className="text-[12px] font-extrabold text-[#B8FF00]">{tr(lang, 'Claude Pro Plan Windows', 'Claude Pro -rajat')}</div>
          {u?.pro?.seen && (
            <span className="text-[10.5px] font-mono text-[#646C7C]">
              {fmtTime(u.pro.seen)}
            </span>
          )}
        </div>
        {wins && Object.keys(wins).length ? (
          <div className="flex flex-col gap-2.5">
            {Object.entries(wins).map(([k, w]) => {
              const used = Math.round(((w?.used as number) ?? 0) * 100);
              const resetLabel = fmtTime(w?.resets);
              return (
                <div key={k}>
                  <div className="flex items-baseline gap-2 text-[12.5px]">
                    <span className="flex-1 text-[#969EAE] capitalize">{k.replace(/_/g, ' ')}</span>
                    {resetLabel && (
                      <span className="text-[11px] text-[#646C7C]">
                        {tr(lang, 'resets', 'nollautuu')} {resetLabel}
                      </span>
                    )}
                    <span className="font-mono font-bold text-[#F1F3F7]">{used}%</span>
                  </div>
                  <div className="h-[6px] rounded-full mt-1 bg-[#222631] overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${Math.min(100, used)}%`, background: used > 85 ? C.coral : C.lime }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="text-[12px] text-[#646C7C]">
            {tr(lang, 'No Claude Pro session limits recorded yet.', 'Ei tallennettuja Claude Pro -rajoja vielä.')}
          </div>
        )}
      </Card>

      {/* 4. Extended Desktop Provider Breakdown (Antigravity, Gemini Free, OpenCode, Claude API) */}
      <Card>
        <div className="flex items-center justify-between gap-2">
          <div className="text-[12px] font-extrabold text-[#B8FF00]">Antigravity {tr(lang, 'Today', 'Tänään')}</div>
          <span className="text-[11px] font-mono text-[#969EAE]">
            {agSum.reqs} req · ~{fmtCompactTok(agSum.tok)} tok
          </span>
        </div>
        <ProviderTable data={u.antigravity} emptyText={tr(lang, 'No Antigravity requests today.', 'Ei Antigravity-pyyntöjä tänään.')} />
      </Card>

      <Card>
        <div className="flex items-center justify-between gap-2">
          <div className="text-[12px] font-extrabold text-[#38BDF8]">Gemini Free Tier {tr(lang, 'Today', 'Tänään')}</div>
          {geminiResetLabel && (
            <span className="text-[10.5px] text-[#646C7C]">
              {tr(lang, 'Resets', 'Nollautuu')} {geminiResetLabel}
            </span>
          )}
        </div>
        <ProviderTable data={u.gemini} emptyText={tr(lang, 'No Gemini requests today.', 'Ei Gemini-pyyntöjä tänään.')} />
      </Card>

      <div className="grid grid-cols-1 gap-3">
        <Card>
          <div className="flex items-center justify-between gap-2">
            <div className="text-[12px] font-extrabold text-[#FFB020]">OpenCode {tr(lang, 'Today', 'Tänään')}</div>
            <span className="text-[11px] font-mono text-[#969EAE]">{ocSum.reqs} req</span>
          </div>
          <ProviderTable data={u.opencode} emptyText={tr(lang, 'No OpenCode requests today.', 'Ei OpenCode-pyyntöjä tänään.')} />
        </Card>

        <Card>
          <div className="flex items-center justify-between gap-2">
            <div className="text-[12px] font-extrabold text-[#FFB020]">{tr(lang, 'Claude API Credits', 'Claude API -krediitit')}</div>
            <span className="text-[11px] font-mono text-[#969EAE]">
              {u.claude?.all?.requests ?? 0} {tr(lang, 'total req', 'pyyntöä')}
            </span>
          </div>
          <div className="grid grid-cols-3 gap-2 pt-0.5">
            {(['today', 'month', 'all'] as const).map((p) => (
              <div key={p} className="rounded-[10px] bg-[#101218] border border-[#1E222D] px-2.5 py-2 text-center">
                <div className="text-[10px] uppercase tracking-wider text-[#646C7C]">
                  {p === 'today' ? tr(lang, 'Today', 'Tänään') : p === 'month' ? tr(lang, 'Month', 'Kuukausi') : tr(lang, 'All time', 'Yhteensä')}
                </div>
                <div className="font-mono text-[13.5px] font-extrabold text-[#F1F3F7] mt-0.5">
                  ${fmt(u.claude?.[p]?.usd ?? 0)}
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* 5. PROVIDER & FREE-TIER LIMITS Guide (matching Android v2.0!) */}
      <Card className="gap-3">
        <div className="text-[10.5px] font-extrabold uppercase tracking-[1.2px] text-[#B8FF00]">
          {tr(lang, 'DESKTOP FREE-TIER & PROVIDER LIMITS', 'ILMAISTASOT & PALVELURAJAT')}
        </div>
        <div className="flex flex-col gap-2.5 text-[12px]">
          <div>
            <div className="font-bold text-[#F1F3F7]">OrbiTools (Offline)</div>
            <div className="text-[11.5px] text-[#969EAE] leading-snug">
              {tr(
                lang,
                'Unlimited · 0 API usage — runs all local Windows apps, volume, IKEA lights, timers & Quick Bar block chains instantly.',
                'Rajaton · 0 API-käyttöä — ajaa sovellukset, äänen, valot, ajastimet ja pikapalikat heti paikallisesti.'
              )}
            </div>
          </div>
          <div>
            <div className="font-bold text-[#F1F3F7]">Antigravity & OpenCode (Free)</div>
            <div className="text-[11.5px] text-[#969EAE] leading-snug">
              {tr(
                lang,
                'Zero-credit cloud coding & reasoning models included on desktop.',
                'Maksuttomat pilvimallit koodaukseen ja yleiskäyttöön työpöydällä.'
              )}
            </div>
          </div>
          <div>
            <div className="font-bold text-[#F1F3F7]">Gemini API & OpenRouter Free</div>
            <div className="text-[11.5px] text-[#969EAE] leading-snug">
              {tr(
                lang,
                'Gemini free daily limits reset at Pacific midnight; OpenRouter free offers 50 req/day (1,000/day with credit).',
                'Geminin ilmaiset päivärajat nollautuvat keskiyöllä (Pacific); OpenRouter Free tarjoaa 50 pyyntöä/pv.'
              )}
            </div>
          </div>
          <div className="text-[11px] text-[#646C7C] border-t border-[#1E222D] pt-2 leading-snug">
            {tr(
              lang,
              'Tip: On transient 429/503 errors, Orbi automatically waits and retries without losing your active chat.',
              'Vinkki: Tilapäisissä 429/503-virheissä Orbi odottaa ja yrittää uudelleen menettämättä keskustelua.'
            )}
          </div>
        </div>
      </Card>

      {/* 6. Bottom Action Row (matching Android v2.0!) */}
      <div className="flex items-center gap-2 pt-0.5">
        <Btn
          primary
          className="flex-1"
          onClick={() => void engine.open_url?.('https://aistudio.google.com/usage')}
        >
          {tr(lang, 'AI Studio Limits ↗', 'AI Studio -rajat ↗')}
        </Btn>
        {onResetChat && (
          <Btn className="flex-1" onClick={onResetChat}>
            {tr(lang, 'Reset Chat', 'Tyhjennä chat')}
          </Btn>
        )}
      </div>
    </div>
  );
};

// ------------------------------------------------------------------ Smart Home Body
const HomeBody: React.FC<{ engine: Engine; lang: LangCode }> = ({ engine, lang }) => {
  const [h, setH] = useState<Home | null>(null);
  const [levels, setLevels] = useState<Record<string, number>>({});
  const applyHome = useCallback((fresh: Home) => {
    setH(fresh);
    const next: Record<string, number> = {};
    for (const l of fresh.lights ?? []) {
      if (l.brightness != null) next[String(l.id)] = l.brightness;
    }
    setLevels(next);
  }, []);
  const load = useCallback(() => {
    setH(null);
    void engine.home_lights().then(applyHome);
  }, [engine, applyHome]);
  useEffect(load, [load]);

  const [pairIp, setPairIp] = useState('');
  const [pairCode, setPairCode] = useState('');
  const [pairMsg, setPairMsg] = useState('');
  const [pairing, setPairing] = useState(false);

  const act = async (action: string, target: string, brightness?: number) => {
    await engine.home_control(action, target, brightness ?? null);
    applyHome(await engine.home_lights());
  };

  const discoverGateway = async () => {
    setPairMsg(tr(lang, 'Searching…', 'Etsitään…'));
    const res = await engine.home_discover();
    if (res.ok && res.text) setPairIp(res.text);
    setPairMsg(res.text || (res.ok ? 'OK' : tr(lang, 'Not found', 'Ei löytynyt')));
  };

  const pairGateway = async () => {
    if (!pairIp.trim() || !pairCode.trim()) return;
    setPairing(true);
    setPairMsg(tr(lang, 'Pairing…', 'Yhdistetään…'));
    try {
      const res = await engine.home_pair(pairIp.trim(), pairCode.trim());
      setPairMsg(res.text);
      if (res.ok) load();
    } finally {
      setPairing(false);
    }
  };

  return (
    <div className="flex flex-col gap-3 orbi-fade-in">
      <div className="flex items-center justify-between">
        <SectionLabel>{tr(lang, 'IKEA SMART HOME', 'IKEA ÄLYKOTI')}</SectionLabel>
        <button
          type="button"
          onClick={load}
          className="h-7 px-2.5 rounded-[10px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] text-[11px] font-semibold text-[#969EAE] hover:text-[#B8FF00] inline-flex items-center gap-1 cursor-pointer"
        >
          <Icon name="refresh" size={13} />
          {tr(lang, 'Refresh', 'Päivitä')}
        </button>
      </div>

      {!h && <div className="pt-6 text-center text-[13px] text-[#969EAE]">Loading…</div>}
      {h && !h.ok && (
        <Card>
          <div className="text-[13px] text-[#969EAE]">{h.error || tr(lang, 'Lights are not available.', 'Valot eivät ole saatavilla.')}</div>
          <div className="text-[12px] font-bold text-[#B8FF00] pt-1">{tr(lang, 'Pair IKEA TRÅDFRI Gateway', 'Yhdistä IKEA TRÅDFRI -reititin')}</div>
          <div className="flex gap-1.5">
            <input
              value={pairIp}
              onChange={(e) => setPairIp(e.target.value)}
              className={`${inputCls} flex-1 min-w-0`}
              placeholder={tr(lang, 'Gateway IP (e.g. 192.168.1.50)', 'Reitittimen IP (esim. 192.168.1.50)')}
            />
            <Btn onClick={() => void discoverGateway()}>{tr(lang, 'Find', 'Etsi')}</Btn>
          </div>
          <div className="flex gap-1.5">
            <input
              type="password"
              value={pairCode}
              onChange={(e) => setPairCode(e.target.value)}
              className={`${inputCls} flex-1 min-w-0`}
              placeholder={tr(lang, 'Security code (under gateway)', 'Turvakoodi (reitittimen pohjassa)')}
            />
            <Btn primary disabled={pairing || !pairIp.trim() || !pairCode.trim()} onClick={() => void pairGateway()}>
              {pairing ? '…' : tr(lang, 'Pair', 'Yhdistä')}
            </Btn>
          </div>
          {pairMsg && <div className="text-[11.5px] text-[#969EAE]">{pairMsg}</div>}
        </Card>
      )}
      {h?.ok && (
        <>
          <div className="flex gap-2">
            <Btn primary className="flex-1" onClick={() => void act('on', 'all')}>
              {tr(lang, 'All on', 'Kaikki päälle')}
            </Btn>
            <Btn className="flex-1" onClick={() => void act('off', 'all')}>
              {tr(lang, 'All off', 'Kaikki pois')}
            </Btn>
          </div>
          {(h.groups ?? []).map((g) => (
            <Card key={`g${g.id}`} className="!flex-row items-center">
              <div className="flex-1 min-w-0">
                <div className="text-[14px] font-semibold text-[#F1F3F7] truncate">{g.name}</div>
                <div className="text-[11.5px] text-[#969EAE]">{tr(lang, 'Room', 'Huone')}</div>
              </div>
              <Btn primary={g.on} onClick={() => void act(g.on ? 'off' : 'on', g.name)}>
                {g.on ? tr(lang, 'On', 'Päällä') : tr(lang, 'Off', 'Pois')}
              </Btn>
            </Card>
          ))}
          {(h.lights ?? []).map((l) => {
            const key = String(l.id);
            const val = levels[key] ?? l.brightness ?? 50;
            return (
              <Card key={`l${l.id}`}>
                <div className="flex items-center gap-3">
                  <div className="flex-1 min-w-0 text-[14px] font-semibold text-[#F1F3F7] truncate">
                    {l.name}
                    {l.brightness != null && (
                      <span className="ml-2 text-[12px] font-mono text-[#B8FF00]">{val}%</span>
                    )}
                  </div>
                  <Btn primary={l.on} onClick={() => void act(l.on ? 'off' : 'on', l.name)}>
                    {l.on ? tr(lang, 'On', 'Päällä') : tr(lang, 'Off', 'Pois')}
                  </Btn>
                </div>
                {l.brightness != null && (
                  <input
                    type="range"
                    min={1}
                    max={100}
                    value={val}
                    className="orbi-slider w-full mt-1"
                    onChange={(e) => setLevels((p) => ({ ...p, [key]: Number(e.target.value) }))}
                    onMouseUp={(e) => void act('on', l.name, Number((e.target as HTMLInputElement).value))}
                    onTouchEnd={(e) => void act('on', l.name, Number((e.target as HTMLInputElement).value))}
                    onKeyUp={(e) => void act('on', l.name, Number((e.target as HTMLInputElement).value))}
                  />
                )}
              </Card>
            );
          })}
        </>
      )}
    </div>
  );
};

// ------------------------------------------------------------------ Unified Desktop Right Side Panel
export const DesktopSidePanel: React.FC<{
  open: boolean;
  tab: PanelTab;
  settingsSub?: SettingsSubTab;
  sandboxArtifact?: SandboxArtifact | null;
  remoteStatus?: RemoteStatus | null;
  onRemoteStatusChange?: (st: RemoteStatus) => void;
  engine: Engine;
  info: EngineInfo | null;
  messages: ChatMessage[];
  lang: LangCode;
  muted: boolean;
  steps: StepItem[];
  quick: QuickItem[];
  onSelectTab: (t: PanelTab) => void;
  onClose: () => void;
  onLang: (l: LangCode) => void;
  onMute: () => void;
  onTalkKey?: (name: string) => void;
  onQuick: (items: QuickItem[]) => void;
  onRunCommand?: (cmd: string) => void;
  onOpenChat: (id: string) => void;
  onNewChat?: () => void;
}> = ({
  open,
  tab,
  settingsSub = 'general',
  sandboxArtifact = null,
  remoteStatus = null,
  onRemoteStatusChange,
  engine,
  info,
  messages,
  lang,
  muted,
  steps,
  quick,
  onSelectTab,
  onClose,
  onLang,
  onMute,
  onTalkKey,
  onQuick,
  onRunCommand,
  onOpenChat,
  onNewChat,
}) => {
  const tabs: Array<{ id: PanelTab; label: string }> = [
    ...(sandboxArtifact || tab === 'sandbox'
      ? [{ id: 'sandbox' as PanelTab, label: tr(lang, 'Preview', 'Esikatselu') }]
      : []),
    { id: 'usage', label: tr(lang, 'Usage', 'Käyttö') },
    { id: 'steps', label: tr(lang, 'Steps', 'Vaiheet') },
    { id: 'chats', label: tr(lang, 'Chats', 'Chatit') },
    { id: 'remote', label: tr(lang, 'Remote', 'Etä') },
    { id: 'home', label: tr(lang, 'Home', 'Koti') },
    { id: 'settings', label: tr(lang, 'Settings', 'Asetukset') },
  ];

  if (!open) return null;

  const widthClass =
    tab === 'sandbox'
      ? 'md:w-[500px] lg:w-[560px]'
      : 'md:w-[460px] lg:w-[500px]';

  return (
    <aside
      className={`fixed inset-0 z-40 md:static md:inset-auto ${widthClass} shrink-0 h-full flex flex-col bg-[#12141A] md:rounded-[18px] border border-[#1E222D] overflow-hidden orbi-slide-in shadow-2xl`}
    >
      {/* Top Segmented Panel Tabs */}
      <div className="flex items-center gap-1 px-3 py-2.5 border-b border-[#1E222D] bg-[#0F1117] shrink-0 overflow-x-auto">
        {tabs.map((t) => {
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => onSelectTab(t.id)}
              className={`px-2.5 h-[30px] rounded-[11px] text-[12px] font-bold cursor-pointer whitespace-nowrap shrink-0 transition-colors ${
                active
                  ? 'bg-[#1D2808] border border-[#B8FF00]/55 text-[#B8FF00]'
                  : 'border border-transparent text-[#969EAE] hover:bg-[#191C24] hover:text-[#F1F3F7]'
              }`}
            >
              {t.label}
            </button>
          );
        })}
        <div className="flex-1 min-w-[4px]" />
        <button
          type="button"
          onClick={onClose}
          title="Close (Esc)"
          className="w-8 h-8 rounded-[10px] text-[#969EAE] hover:bg-[#191C24] hover:text-[#F1F3F7] flex items-center justify-center cursor-pointer shrink-0 text-[14px]"
        >
          ✕
        </button>
      </div>

      {/* Scrollable Body */}
      <div
        className={`flex-1 min-h-0 ${
          tab === 'sandbox' ? 'p-3 flex flex-col overflow-hidden' : 'overflow-y-auto p-3.5'
        } select-text`}
      >
        {tab === 'sandbox' && <SandboxSideBody artifact={sandboxArtifact} lang={lang} />}
        {tab === 'usage' && (
          <UsageBody engine={engine} lang={lang} info={info} messages={messages} onResetChat={onNewChat} />
        )}
        {tab === 'steps' && <StepsBody lang={lang} steps={steps} />}
        {tab === 'chats' && <ChatsBody engine={engine} lang={lang} onOpen={onOpenChat} />}
        {tab === 'remote' && (
          <RemotePanel
            engine={engine}
            lang={lang}
            initial={remoteStatus}
            onStatusChange={onRemoteStatusChange}
          />
        )}
        {tab === 'home' && <HomeBody engine={engine} lang={lang} />}
        {tab === 'settings' && (
          <SettingsBody
            engine={engine}
            lang={lang}
            muted={muted}
            onLang={onLang}
            onMute={onMute}
            onTalkKey={onTalkKey}
            quick={quick}
            onQuick={onQuick}
            onRunCommand={onRunCommand}
            initialSub={settingsSub}
          />
        )}
      </div>
    </aside>
  );
};
