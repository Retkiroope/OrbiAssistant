// Orbi's desktop WebView2 UI — styled to match Android Orbi (Tactile Nocturne) and the AI Studio preview.
// All work happens in Python (orbi_engine.py) via ./bridge.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { OrbiOrb } from './components/OrbiOrb';
import { ChatView } from './components/ChatView';
import { ChatsScreen, HomeScreen, SettingsScreen, StepsScreen, UsageScreen } from './Screens';
import { Icon } from './icons';
import { tr } from './lib/lang';
import { getEngine, isPreview, onEvent } from './bridge';
import type { Engine, EngineInfo, EngineMessage, QuickItem, StepEvent, TimerInfo } from './bridge';
import type { ChatMessage, LangCode, OrbState, StepItem } from './types';

let nextId = 1;
const toChat = (m: EngineMessage): ChatMessage => ({
  id: `m${nextId++}`,
  role: m.role,
  text: m.text,
  thinking: m.thinking || undefined,
  model: m.modelLabel || m.model || undefined,
  ts: m.ts,
});

interface Confirm {
  id: string;
  question: string;
  folder: string;
  canAlways: boolean;
}
type ScreenName = 'chat' | 'settings' | 'chats' | 'usage' | 'home' | 'steps';
type Timer = TimerInfo & { at: number };

const QUICK_ACCENT: Record<string, string> = {
  neutral: 'bg-[#12141A] border-[#2B3140] text-[#F1F3F7] hover:bg-[#191C24] hover:border-[#B8FF00]/55 hover:text-[#B8FF00]',
  lime: 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00] hover:bg-[#26350B] hover:border-[#B8FF00]',
  amber: 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020] hover:bg-[#38290C] hover:border-[#FFB020]',
  cyan: 'bg-[#0B2230] border-[#38BDF8]/50 text-[#38BDF8] hover:bg-[#102E40] hover:border-[#38BDF8]',
};

const mmss = (s: number) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h
    ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
    : `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
};

const formatClock = (ms: number) => {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
};

export const App: React.FC = () => {
  const engine = useRef<Engine | null>(null);
  const [ready, setReady] = useState(false);
  const [info, setInfo] = useState<EngineInfo | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [state, setState] = useState<OrbState>('idle');
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState('');
  const [steps, setSteps] = useState<StepItem[]>([]);
  const [menuOpen, setMenuOpen] = useState(false);
  const [screen, setScreen] = useState<ScreenName>('chat');
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [quick, setQuick] = useState<QuickItem[]>([]);
  const [timers, setTimers] = useState<Timer[]>([]);
  const [pinned, setPinned] = useState(false);
  const [compact, setCompact] = useState(false);
  const [clock, setClock] = useState(Date.now());
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const draftRef = useRef('');
  draftRef.current = draft;
  const lang: LangCode = info?.lang ?? 'en';

  useEffect(() => {
    const id = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const addStep = useCallback((ev: StepEvent) => {
    setSteps((prev) => {
      const now = Date.now();
      const close = (list: StepItem[], st: StepItem['status']) =>
        list.map((s) => (s.status === 'running' ? { ...s, status: st, duration: (now - s.startedAt) / 1000 } : s));
      if (ev.type === 'start') {
        return [
          ...close(prev, 'done'),
          { id: `s${now}-${prev.length}`, desc: ev.desc || ev.name || '…', cmd: ev.cmd, status: 'running', duration: 0, startedAt: now },
        ];
      }
      if (ev.type === 'skipped') {
        return [...prev, { id: `s${now}-${prev.length}`, desc: ev.desc || '…', cmd: ev.cmd, status: 'skipped', duration: 0, startedAt: now }];
      }
      if (ev.type === 'error') return close(prev, 'error');
      return close(prev, 'done');
    });
  }, []);

  const busyRef = useRef(false);
  busyRef.current = busy;

  const send = useCallback(async (text?: string) => {
    const t = (text ?? draftRef.current).trim();
    if (!t || !engine.current) return;
    if (text === undefined) setDraft('');
    if (!busyRef.current) setSteps([]);
    await engine.current.send(t, false);
  }, []);

  // ---------------------------------------------------------------- engine events
  useEffect(() => {
    const stamp = (list: TimerInfo[]): Timer[] => list.map((t) => ({ ...t, at: Date.now() }));
    const off = onEvent((e) => {
      switch (e.type) {
        case 'state':
          setState(e.state);
          setStatus(e.status);
          setBusy(e.state === 'thinking');
          break;
        case 'message':
          setMessages((prev) => [...prev, toChat(e)]);
          if (e.role === 'jarvis') setBusy(false);
          break;
        case 'step':
          addStep(e.event);
          break;
        case 'draft':
          setDraft(e.text);
          window.setTimeout(() => inputRef.current?.focus(), 0);
          break;
        case 'submit_draft':
          void send();
          break;
        case 'confirm':
          setConfirm({ id: e.id, question: e.question, folder: e.folder, canAlways: e.canAlways });
          break;
        case 'info': {
          const { type: _t, ...rest } = e;
          setInfo(rest);
          break;
        }
        case 'timer':
          if (e.timers) setTimers(stamp(e.timers));
          break;
        case 'quit':
          setStatus('…');
          break;
        default:
          break;
      }
    });
    getEngine()
      .then(async (en) => {
        engine.current = en;
        const start = await en.start();
        const { messages: msgs, timers: tm, quick: q, ...rest } = start;
        setInfo(rest);
        setMessages(msgs.map(toChat));
        setQuick(q ?? []);
        setTimers(stamp(tm ?? []));
        setReady(true);
        const sp = document.getElementById('orbi-splash');
        if (sp) {
          const msg = document.getElementById('orbi-splash-msg');
          if (msg) msg.textContent = rest.lang === 'fi' ? 'Valmis' : 'Ready';
          window.setTimeout(() => {
            sp.classList.add('orbi-splash-out');
            window.setTimeout(() => sp.remove(), 300);
          }, 120);
        }
      })
      .catch((err) => {
        document.getElementById('orbi-splash')?.remove();
        setState('error');
        setStatus(String(err?.message || err));
        (window as unknown as { __orbiShowError?: (m: string) => void }).__orbiShowError?.(String(err?.stack || err));
      });
    return () => {
      off();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---------------------------------------------------------------- actions
  const pickModel = async (mode: string, model?: string) => {
    setMenuOpen(false);
    if (!engine.current) return;
    if (model) await engine.current.set_model(mode, model);
    else await engine.current.set_mode(mode);
  };
  const setLang = (l: LangCode) => void engine.current?.set_language(l);
  const toggleMute = () => info && void engine.current?.set_muted(!info.muted);
  const newChat = async () => {
    await engine.current?.new_chat();
    setMessages([]);
    setSteps([]);
  };
  const openChat = async (id: string) => {
    if (!engine.current) return;
    setMessages((await engine.current.open_chat(id)).map(toChat));
    setSteps([]);
    setScreen('chat');
  };
  const answer = (ok: boolean, always = false) => {
    if (confirm) void engine.current?.answer_confirm(confirm.id, ok, always);
    setConfirm(null);
  };
  const togglePin = () => {
    const v = !pinned;
    setPinned(v);
    void engine.current?.window('on_top', v);
  };
  const toggleCompact = () => {
    const v = !compact;
    setCompact(v);
    void engine.current?.window('size', v ? [460, 740] : [1120, 780]);
  };
  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void send();
    } else if (e.key === 'Escape' && busy) {
      void engine.current?.stop();
    }
  };

  useEffect(() => {
    const onWinKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (menuOpen) setMenuOpen(false);
      else if (screen !== 'chat') setScreen('chat');
    };
    window.addEventListener('keydown', onWinKey);
    return () => window.removeEventListener('keydown', onWinKey);
  }, [menuOpen, screen]);

  const hasConversation = useMemo(
    () => messages.some((m) => m.role === 'user' || m.role === 'jarvis'),
    [messages]
  );

  const stepsRunning = steps.some((s) => s.status === 'running');
  const listening = state === 'listening';
  const talkHint = info?.voiceAvailable
    ? tr(
        lang,
        `Hold the orb or ${info.talkKey} to speak, or type a message below.`,
        `Pidä Orbia tai ${info.talkKey} pohjassa puhuaksesi, tai kirjoita alle.`
      )
    : tr(lang, 'Type a message below or pick an instant command.', 'Kirjoita viesti alle tai valitse pikakomento.');

  const heroTitleText =
    state === 'listening'
      ? tr(lang, 'Listening…', 'Kuuntelen…')
      : state === 'thinking'
        ? tr(lang, 'Thinking…', 'Ajattelen…')
        : state === 'speaking'
          ? tr(lang, 'Speaking', 'Puhun')
          : state === 'error'
            ? tr(lang, 'Error', 'Virhe')
            : tr(lang, 'Ready when you are.', 'Valmis kun sinä olet.');

  const heroTitleColor =
    state === 'thinking'
      ? 'text-[#FFB020]'
      : state === 'speaking'
        ? 'text-[#38BDF8]'
        : state === 'error'
          ? 'text-[#FF5A6E]'
          : 'text-[#F1F3F7]';

  const modelDotColor =
    info?.mode === 'local'
      ? 'text-[#B8FF00]'
      : info && /lite|flash/i.test(info.modelLabel + info.modeName)
        ? 'text-[#38BDF8]'
        : info && /api|free|openrouter/i.test(info.modelLabel + info.modeName)
          ? 'text-[#FFB020]'
          : 'text-[#B8FF00]';

  const statusColor =
    state === 'thinking'
      ? 'text-[#FFB020]'
      : state === 'error'
        ? 'text-[#FF5A6E]'
        : state === 'speaking'
          ? 'text-[#38BDF8]'
          : 'text-[#B8FF00]';

  return (
    <div className="h-screen flex flex-col bg-[#0A0B0E] text-[#F1F3F7] select-none relative" data-clock={clock}>
      {/* 1. Clean 2-Row Obsidian Top Header (Android Tactile Nocturne) */}
      <header className="bg-[#0A0B0E] border-b border-[#1E222D] px-4 pt-3 pb-2.5 flex flex-col gap-2 shrink-0">
        {/* Row 1: Live 28px Luminous Mini Orb + ORBI + Action Pills + Clock */}
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-2">
            <OrbiOrb
              state={state}
              size={28}
              audioLevel={listening ? 0.6 : 0}
              reducedMotion={false}
              glowIntensity={0.95}
              interactive={false}
            />
            <span className="text-[15px] font-extrabold tracking-[1.6px] text-[#F1F3F7]">ORBI</span>
            {isPreview() && (
              <span className="text-[10px] font-extrabold tracking-wider text-[#B8FF00] bg-[#1D2808] border border-[#B8FF00]/40 rounded-[7px] px-1.5 py-0.5">
                PREVIEW
              </span>
            )}
          </div>

          <div className="flex-1 min-w-[8px]" />

          {/* Lime Language Pill */}
          <button
            type="button"
            onClick={() => setLang(lang === 'fi' ? 'en' : 'fi')}
            title={tr(lang, 'Switch language (EN / FI)', 'Vaihda kieli (EN / FI)')}
            className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] rounded-[12px] px-2.5 h-[28px] text-[11px] font-extrabold text-[#B8FF00] cursor-pointer transition-colors"
          >
            {lang.toUpperCase()}
          </button>

          {/* Home Pill */}
          <button
            type="button"
            onClick={() => setScreen('home')}
            title={tr(lang, 'Smart Home', 'Älykoti')}
            className="bg-[#191C24] border border-[#2B3140] hover:border-[#3D4559] hover:text-[#F1F3F7] rounded-[12px] px-2.5 h-[28px] text-[11px] font-semibold text-[#969EAE] cursor-pointer transition-colors"
          >
            {tr(lang, 'Home', 'Koti')}
          </button>

          {/* Pin Pill */}
          <button
            type="button"
            onClick={togglePin}
            title={tr(lang, 'Keep window on top', 'Pidä ikkuna päällimmäisenä')}
            className={`border rounded-[12px] px-2.5 h-[28px] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer transition-colors ${
              pinned
                ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
                : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:border-[#3D4559] hover:text-[#F1F3F7]'
            }`}
          >
            <Icon name="pin" size={13} />
            <span className="hidden sm:inline">{tr(lang, 'Pin', 'Kiinnitä')}</span>
          </button>

          {/* Compact / Full Window Toggle */}
          <button
            type="button"
            onClick={toggleCompact}
            title={tr(lang, 'Toggle compact window size', 'Vaihda kompakti ikkunakoko')}
            className="bg-[#191C24] border border-[#2B3140] hover:border-[#3D4559] hover:text-[#F1F3F7] rounded-[12px] px-2.5 h-[28px] text-[11px] font-semibold text-[#969EAE] hidden md:inline-flex items-center gap-1 cursor-pointer transition-colors"
          >
            <Icon name={compact ? 'expand' : 'compact'} size={13} />
            <span>{compact ? tr(lang, 'Full', 'Täysi') : tr(lang, 'Compact', 'Pieni')}</span>
          </button>

          {/* Live Steps Button */}
          <button
            type="button"
            onClick={() => setScreen('steps')}
            title={tr(lang, 'Live Steps', 'Live-vaiheet')}
            className="relative w-[30px] h-[28px] rounded-[12px] bg-[#191C24] border border-[#2B3140] hover:border-[#3D4559] text-[#969EAE] hover:text-[#F1F3F7] flex items-center justify-center cursor-pointer transition-colors"
          >
            <Icon name="steps" size={15} />
            {steps.length > 0 && (
              <span
                className={`absolute -top-1 -right-1 text-[9px] font-extrabold rounded-full px-1 leading-[14px] ${
                  stepsRunning ? 'bg-[#FFB020] text-[#0A0B0E]' : 'bg-[#B8FF00] text-[#0A0B0E]'
                }`}
              >
                {steps.length}
              </span>
            )}
          </button>

          {/* Voice Mute/Unmute Pill */}
          <button
            type="button"
            onClick={toggleMute}
            title={info?.muted ? tr(lang, 'Unmute voice', 'Ääni päälle') : tr(lang, 'Mute voice', 'Mykistä ääni')}
            className={`w-[30px] h-[28px] rounded-[12px] border flex items-center justify-center cursor-pointer transition-colors ${
              info?.muted
                ? 'bg-[#191C24] border-[#2B3140] text-[#646C7C]'
                : 'bg-[#1D2808] border-[#B8FF00]/45 text-[#B8FF00]'
            }`}
          >
            <Icon name={info?.muted ? 'mute' : 'volume'} size={15} />
          </button>

          {/* Electric-Lime Settings Pill */}
          <button
            type="button"
            onClick={() => setScreen('settings')}
            title={tr(lang, 'Settings', 'Asetukset')}
            className="w-[30px] h-[28px] rounded-[12px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] text-[#B8FF00] flex items-center justify-center cursor-pointer transition-colors"
          >
            <Icon name="settings" size={15} />
          </button>

          <span className="font-mono text-[11px] font-semibold text-[#646C7C] pl-0.5 tabular-nums hidden sm:inline">
            {formatClock(clock)}
          </span>
        </div>

        {/* Row 2: Uncrowded Model Selector Pill + Usage Pill + Active Timer Pills */}
        <div className="flex items-center gap-2 flex-wrap">
          <div className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 rounded-[14px] px-3 h-[30px] text-[12px] font-bold text-[#F1F3F7] flex items-center gap-2 cursor-pointer transition-colors"
            >
              <span className={`text-[10px] ${modelDotColor}`}>●</span>
              <span className="truncate max-w-[230px]">{info ? info.modelLabel || info.modeName : '…'}</span>
              <span className="text-[10px] text-[#969EAE]">▾</span>
            </button>

            {menuOpen && info && (
              <>
                <div className="fixed inset-0 z-30" onClick={() => setMenuOpen(false)} />
                <div className="absolute left-0 mt-1.5 w-[290px] max-h-[70vh] overflow-y-auto bg-[#12141A] border border-[#2B3140] rounded-[16px] p-1.5 shadow-2xl z-40 orbi-fade-in">
                  {info.modes.map((m, idx) => (
                    <div key={m.id}>
                      {idx > 0 && <div className="my-1 border-t border-[#1E222D]" />}
                      <button
                        type="button"
                        disabled={!m.ready}
                        onClick={() => pickModel(m.id)}
                        className="w-full text-left px-2.5 py-1.5 rounded-[10px] text-[10px] font-bold tracking-wider text-[#646C7C] hover:bg-[#191C24] disabled:opacity-40 cursor-pointer flex items-center"
                      >
                        <span className="flex-1">{m.name.toUpperCase()}</span>
                        {info.mode === m.id && <span className="text-[#B8FF00] text-[10px]">●</span>}
                        {!m.ready && <span className="font-normal">{tr(lang, 'not set up', 'ei käytössä')}</span>}
                      </button>
                      {m.ready &&
                        m.models.map((mm) => {
                          const sel = info.mode === m.id && info.model === mm.id;
                          return (
                            <button
                              key={mm.id}
                              type="button"
                              onClick={() => pickModel(m.id, mm.id)}
                              className="w-full text-left px-2.5 py-1.5 rounded-[10px] hover:bg-[#191C24] flex items-center gap-2 text-[12.5px] cursor-pointer"
                            >
                              <span className={`w-3 text-[10px] ${sel ? 'text-[#B8FF00]' : 'text-transparent'}`}>●</span>
                              <span className={sel ? 'text-[#B8FF00] font-bold' : 'text-[#F1F3F7]'}>{mm.name}</span>
                            </button>
                          );
                        })}
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setScreen('usage')}
            className="inline-flex items-center bg-[#12141A] border border-[#1E222D] hover:border-[#2B3140] hover:text-[#F1F3F7] rounded-[14px] px-3 h-[30px] text-[11px] font-semibold text-[#969EAE] cursor-pointer transition-colors"
          >
            {tr(lang, 'Usage', 'Käyttö')}
          </button>

          {timers.map((t, i) => {
            const left = Math.max(0, t.remaining - Math.floor((clock - t.at) / 1000));
            return (
              <span
                key={`t${i}`}
                className="inline-flex items-center gap-1.5 bg-[#1D2808] border border-[#B8FF00]/45 text-[#B8FF00] rounded-[14px] px-3 h-[30px] text-[11px] font-mono font-bold whitespace-nowrap"
              >
                ⏱ {t.label ? `${t.label} ` : ''}
                {mmss(left)}
              </span>
            );
          })}
        </div>
      </header>

      {/* 2. Main Body — Adaptive Android Empty-Chat Hero vs Active Chat Stream */}
      <div className="flex-1 min-h-0 flex flex-col px-3 sm:px-4 pt-2.5 pb-1 gap-2">
        {!hasConversation ? (
          /* Android EmptyChatHero: Centered 132px Luminous Orb + Headline + Instant Commands */
          <div className="flex-1 min-h-0 overflow-y-auto flex flex-col items-center justify-center text-center px-4 py-6 gap-4">
            <OrbiOrb
              state={state}
              size={132}
              audioLevel={listening ? 0.65 : 0}
              reducedMotion={false}
              glowIntensity={1.0}
              tooltip={talkHint}
              onPress={() => void engine.current?.talk_start()}
              onRelease={() => void engine.current?.talk_stop()}
            />

            <div className="flex flex-col items-center gap-1.5 max-w-md">
              <h1 className={`text-[24px] font-extrabold tracking-tight ${heroTitleColor}`}>
                {ready ? heroTitleText : tr(lang, 'Starting…', 'Käynnistetään…')}
              </h1>
              <p className="text-[13px] text-[#969EAE] leading-relaxed">{status || talkHint}</p>
            </div>

            {quick.length > 0 && (
              <div className="pt-2 flex flex-col items-center gap-2.5 w-full max-w-[560px]">
                <div className="text-[10px] font-bold uppercase tracking-[1.4px] text-[#646C7C]">
                  {tr(lang, 'INSTANT COMMANDS', 'PIKAKOMENNOT')}
                </div>
                <div className="flex items-center justify-center gap-1.5 flex-wrap">
                  {quick.map((q) => (
                    <button
                      key={q.id}
                      type="button"
                      onClick={() => void send(q.cmd)}
                      title={q.cmd}
                      className={`border rounded-[14px] px-3 py-1.5 text-[12px] font-semibold cursor-pointer transition-colors ${
                        QUICK_ACCENT[q.accent] ?? QUICK_ACCENT.neutral
                      }`}
                    >
                      {q.label}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setScreen('settings')}
                    title={tr(lang, 'Edit Quick Bar in Settings', 'Muokkaa pikapalkkia asetuksissa')}
                    className="bg-[#12141A] border border-[#1E222D] rounded-[14px] px-2.5 py-1.5 text-[11px] font-semibold text-[#969EAE] hover:border-[#B8FF00] hover:text-[#B8FF00] hover:bg-[#1D2808] cursor-pointer transition-colors"
                  >
                    {tr(lang, '✎ Edit', '✎ Muokkaa')}
                  </button>
                </div>
              </div>
            )}
          </div>
        ) : (
          /* Active Chat Layout: Slim Status Strip + Quick Bar + Seamless ChatView */
          <>
            <div className="max-w-[860px] w-full mx-auto flex flex-col gap-2 shrink-0">
              <section className="bg-[#12141A] border border-[#1E222D] rounded-[18px] px-3 py-2 flex items-center gap-3">
                <OrbiOrb
                  state={state}
                  size={48}
                  audioLevel={listening ? 0.65 : 0}
                  reducedMotion={false}
                  glowIntensity={1.0}
                  tooltip={talkHint}
                  onPress={() => void engine.current?.talk_start()}
                  onRelease={() => void engine.current?.talk_stop()}
                />
                <div className="flex-1 min-w-0">
                  <div className={`text-[15px] font-extrabold leading-tight ${heroTitleColor}`}>
                    {state === 'idle' ? tr(lang, 'Ready', 'Valmis') : heroTitleText}
                  </div>
                  <div className="text-[11.5px] font-medium text-[#969EAE] truncate">{status || talkHint}</div>
                </div>
                {steps.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setScreen('steps')}
                    className={`rounded-[12px] border px-2.5 py-1 text-[11px] font-bold cursor-pointer transition-colors ${
                      stepsRunning
                        ? 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]'
                        : 'bg-[#1D2808] border-[#B8FF00]/40 text-[#B8FF00]'
                    }`}
                  >
                    {stepsRunning ? '●' : '✓'} {steps.length} {tr(lang, 'steps', 'vaihetta')} ↗
                  </button>
                )}
              </section>

              {quick.length > 0 && (
                <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5">
                  {quick.map((q) => (
                    <button
                      key={q.id}
                      type="button"
                      onClick={() => void send(q.cmd)}
                      title={q.cmd}
                      className={`border rounded-[14px] px-3 py-1 text-[11.5px] font-semibold whitespace-nowrap cursor-pointer transition-colors ${
                        QUICK_ACCENT[q.accent] ?? QUICK_ACCENT.neutral
                      }`}
                    >
                      {q.label}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <main className="flex-1 min-h-0 flex flex-col select-text">
              <ChatView lang={lang} messages={messages} onOpenSavedTrace={() => setScreen('steps')} />
            </main>
          </>
        )}
      </div>

      {/* Inline live status caption above dock if active */}
      {(status || busy) && hasConversation && (
        <div className={`max-w-[860px] w-full mx-auto px-5 py-1 text-[12px] font-medium ${statusColor}`}>{status}</div>
      )}

      {/* 3. Android Circular Composer Dock */}
      <footer className="bg-[#0A0B0E] border-t border-[#1E222D] px-3 sm:px-4 py-2.5 shrink-0">
        <div className="max-w-[860px] w-full mx-auto flex items-end gap-2">
          <button
            type="button"
            onClick={newChat}
            title={tr(lang, 'New chat', 'Uusi keskustelu')}
            className="h-[42px] w-[42px] rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[#F1F3F7] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
          >
            <Icon name="add" size={18} />
          </button>

          <button
            type="button"
            onClick={() => setScreen('chats')}
            title={tr(lang, 'Chat history', 'Keskusteluhistoria')}
            className="h-[42px] w-[42px] rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[#969EAE] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
          >
            <Icon name="history" size={18} />
          </button>

          <textarea
            ref={inputRef}
            value={draft}
            rows={1}
            onKeyDown={onKeyDown}
            onChange={(e) => {
              setDraft(e.target.value);
              if (!e.target.value) void engine.current?.drop_draft();
            }}
            placeholder={
              busy ? tr(lang, 'Queue next message…', 'Jonota seuraava viesti…') : tr(lang, 'Message Orbi…', 'Viesti Orbille…')
            }
            className="flex-1 min-w-0 min-h-[42px] max-h-32 resize-none bg-[#12141A] border border-[#2B3140] focus:border-[#B8FF00] rounded-[22px] px-4 py-2.5 text-[14px] text-[#F1F3F7] placeholder-[#646C7C] outline-none select-text leading-snug transition-colors"
          />

          <button
            type="button"
            title={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')}
            aria-label="mic"
            onMouseDown={() => void engine.current?.talk_start()}
            onMouseUp={() => void engine.current?.talk_stop()}
            onMouseLeave={() => {
              if (listening) void engine.current?.talk_stop();
            }}
            className={`h-[42px] w-[42px] rounded-full border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
              listening
                ? 'bg-[#B8FF00] border-[#B8FF00] text-[#0A0B0E]'
                : 'bg-[#191C24] border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00] hover:text-[#B8FF00]'
            }`}
          >
            <Icon name="mic" size={18} />
          </button>

          {busy ? (
            <button
              type="button"
              onClick={() => void engine.current?.stop()}
              aria-label="stop"
              title={tr(lang, 'Stop', 'Pysäytä')}
              className="h-[42px] w-[42px] rounded-full bg-[#2C1218] border border-[#FF5A6E] text-[#FF5A6E] hover:bg-[#3F1922] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
            >
              <Icon name="stop" size={16} />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void send()}
              disabled={!draft.trim()}
              aria-label="send"
              title={tr(lang, 'Send', 'Lähetä')}
              className="h-[42px] w-[42px] rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] active:bg-[#9FE000] disabled:bg-[#191C24] disabled:text-[#646C7C] disabled:border disabled:border-[#2B3140] text-[#0A0B0E] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
            >
              <Icon name="send" size={17} />
            </button>
          )}
        </div>
      </footer>

      {/* 4. Full Screens (Settings, Chats, Usage, Home, Steps) */}
      {screen === 'settings' && engine.current && (
        <SettingsScreen
          engine={engine.current}
          lang={lang}
          muted={!!info?.muted}
          onBack={() => setScreen('chat')}
          onLang={setLang}
          onMute={toggleMute}
          quick={quick}
          onQuick={setQuick}
        />
      )}
      {screen === 'chats' && engine.current && (
        <ChatsScreen engine={engine.current} lang={lang} onBack={() => setScreen('chat')} onOpen={openChat} />
      )}
      {screen === 'usage' && engine.current && (
        <UsageScreen engine={engine.current} lang={lang} onBack={() => setScreen('chat')} />
      )}
      {screen === 'home' && engine.current && (
        <HomeScreen engine={engine.current} lang={lang} onBack={() => setScreen('chat')} />
      )}
      {screen === 'steps' && <StepsScreen lang={lang} steps={steps} onBack={() => setScreen('chat')} />}

      {/* 5. Permission Confirmation Modal */}
      {confirm && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-[2px] flex items-center justify-center p-4 z-50">
          <div className="w-full max-w-[440px] bg-[#12141A] border border-[#FFB020]/50 rounded-[20px] p-5 flex flex-col gap-3 shadow-2xl orbi-fade-in">
            <div className="text-[13px] font-extrabold uppercase tracking-wider text-[#FFB020]">
              {tr(lang, 'Orbi asks', 'Orbi kysyy')}
            </div>
            <div className="text-[14.5px] text-[#F1F3F7] whitespace-pre-wrap max-h-[50vh] overflow-y-auto select-text leading-relaxed">
              {confirm.question}
            </div>
            {confirm.folder && (
              <div className="text-[12px] font-mono text-[#969EAE] bg-[#0A0B0E] border border-[#1E222D] rounded-[10px] px-3 py-1.5 break-all">
                {confirm.folder}
              </div>
            )}
            <div className="flex gap-2 justify-end flex-wrap pt-1">
              <button
                type="button"
                onClick={() => answer(false)}
                className="h-9 px-4 rounded-[12px] bg-[#191C24] border border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7] text-[13px] font-semibold cursor-pointer"
              >
                {tr(lang, 'No', 'Ei')}
              </button>
              {confirm.canAlways && (
                <button
                  type="button"
                  onClick={() => answer(true, true)}
                  className="h-9 px-4 rounded-[12px] bg-[#191C24] border border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00]/60 text-[13px] font-semibold cursor-pointer"
                >
                  {tr(lang, 'Always allow', 'Salli aina')}
                </button>
              )}
              <button
                type="button"
                onClick={() => answer(true)}
                className="h-9 px-5 rounded-[12px] bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E] text-[13px] font-bold cursor-pointer"
              >
                {tr(lang, 'Yes', 'Kyllä')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
