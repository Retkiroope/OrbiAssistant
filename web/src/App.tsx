// Orbi's main window, styled like the Android app (charcoal + lime, one column, round mic and send buttons).
// All the work happens in Python (orbi_engine.py): this file only shows it and calls it through ./bridge.
import React, { useCallback, useEffect, useRef, useState } from 'react';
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
  id: `m${nextId++}`, role: m.role, text: m.text, thinking: m.thinking || undefined, model: m.modelLabel || m.model || undefined, ts: m.ts,
});

interface Confirm { id: string; question: string; folder: string; canAlways: boolean }
type ScreenName = 'chat' | 'settings' | 'chats' | 'usage' | 'home' | 'steps';
type Timer = TimerInfo & { at: number };

const ACCENT: Record<string, string> = {
  neutral: 'text-[#E8EAED] border-[#2A2E36]', lime: 'text-[#B6FF00] border-[#B6FF00]/50', amber: 'text-[#FFB020] border-[#FFB020]/50', cyan: 'text-[#4DA3FF] border-[#4DA3FF]/50',
};
const pillBtn = 'rounded-[12px] border border-[#2A2E36] px-2.5 py-1 text-[13px] text-[#8A9099] hover:text-[#E8EAED] hover:bg-white/5 cursor-pointer whitespace-nowrap';
const iconBtn = 'w-10 h-10 rounded-full flex items-center justify-center hover:bg-white/5 cursor-pointer text-[#8A9099]';

const mmss = (s: number) => {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}` : `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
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

  useEffect(() => { const id = window.setInterval(() => setClock(Date.now()), 1000); return () => window.clearInterval(id); }, []);

  const addStep = useCallback((ev: StepEvent) => {
    setSteps((prev) => {
      const now = Date.now();
      const close = (list: StepItem[], st: StepItem['status']) => list.map((s) => (s.status === 'running' ? { ...s, status: st, duration: (now - s.startedAt) / 1000 } : s));
      if (ev.type === 'start') return [...close(prev, 'done'), { id: `s${now}-${prev.length}`, desc: ev.desc || ev.name || '…', cmd: ev.cmd, status: 'running', duration: 0, startedAt: now }];
      if (ev.type === 'skipped') return [...prev, { id: `s${now}-${prev.length}`, desc: ev.desc || '…', cmd: ev.cmd, status: 'skipped', duration: 0, startedAt: now }];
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
        case 'state': setState(e.state); setStatus(e.status); setBusy(e.state === 'thinking'); break;
        case 'message': setMessages((prev) => [...prev, toChat(e)]); if (e.role === 'jarvis') setBusy(false); break;
        case 'step': addStep(e.event); break;
        case 'draft': setDraft(e.text); window.setTimeout(() => inputRef.current?.focus(), 0); break;
        case 'submit_draft': void send(); break;
        case 'confirm': setConfirm({ id: e.id, question: e.question, folder: e.folder, canAlways: e.canAlways }); break;
        case 'info': { const { type: _t, ...rest } = e; setInfo(rest); break; }
        case 'timer': if (e.timers) setTimers(stamp(e.timers)); break;
        case 'quit': setStatus('…'); break;
        default: break;
      }
    });
    getEngine().then(async (en) => {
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
    }).catch((err) => {
      document.getElementById('orbi-splash')?.remove();
      setState('error');
      setStatus(String(err?.message || err));
      (window as unknown as { __orbiShowError?: (m: string) => void }).__orbiShowError?.(String(err?.stack || err));
    });
    return () => { off(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---------------------------------------------------------------- actions
  const pickModel = async (mode: string, model?: string) => {
    setMenuOpen(false);
    if (!engine.current) return;
    if (model) await engine.current.set_model(mode, model); else await engine.current.set_mode(mode);
  };
  const setLang = (l: LangCode) => void engine.current?.set_language(l);
  const toggleMute = () => info && void engine.current?.set_muted(!info.muted);
  const newChat = async () => { await engine.current?.new_chat(); setMessages([]); setSteps([]); };
  const openChat = async (id: string) => {
    if (!engine.current) return;
    setMessages((await engine.current.open_chat(id)).map(toChat));
    setSteps([]);
    setScreen('chat');
  };
  const answer = (ok: boolean, always = false) => { if (confirm) void engine.current?.answer_confirm(confirm.id, ok, always); setConfirm(null); };
  const togglePin = () => { const v = !pinned; setPinned(v); void engine.current?.window('on_top', v); };
  const toggleCompact = () => { const v = !compact; setCompact(v); void engine.current?.window('size', v ? [430, 640] : [1120, 780]); };
  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(); }
    else if (e.key === 'Escape' && busy) void engine.current?.stop();
  };

  const stepsRunning = steps.some((s) => s.status === 'running');
  const talkHint = info?.voiceAvailable
    ? tr(lang, `Hold ${info.talkKey} or the mic and talk`, `Pidä ${info.talkKey} tai mikrofonia pohjassa ja puhu`)
    : tr(lang, 'Type a message', 'Kirjoita viesti');
  const statusColor = state === 'thinking' ? 'text-[#FFB020]' : state === 'error' ? 'text-[#EF4444]' : state === 'speaking' ? 'text-[#4DA3FF]' : 'text-[#B6FF00]';
  const modelColor = info && /api|free|openrouter/i.test(info.modelLabel + info.modeName) ? 'text-[#FFB020]' : 'text-[#B6FF00]';
  const listening = state === 'listening';

  useEffect(() => {
    const onWinKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (menuOpen) setMenuOpen(false);
      else if (screen !== 'chat') setScreen('chat');
    };
    window.addEventListener('keydown', onWinKey);
    return () => window.removeEventListener('keydown', onWinKey);
  }, [menuOpen, screen]);

  const emptyState = (
    <div className="h-full flex flex-col items-center justify-center text-center px-6 gap-3">
      <OrbiOrb state={state} size={110} audioLevel={listening ? 0.6 : 0} reducedMotion={false} glowIntensity={1}
        tooltip={talkHint} onPress={() => void engine.current?.talk_start()} onRelease={() => void engine.current?.talk_stop()} />
      <div className="text-[#8A9099] mt-2">{talkHint}</div>
      <div className="text-[13px] text-[#8A9099] max-w-[420px]">
        {tr(lang, 'Try: "open Spotify", "timer 10 minutes", "volume 40"', 'Kokeile: "avaa Spotify", "ajastin 10 minuuttia", "äänenvoimakkuus 40"')}
      </div>
    </div>
  );

  return (
    <div className="h-screen flex flex-col bg-[#0E0F12] text-[#E8EAED] select-none relative" data-clock={clock}>
      {/* ---- header line 1 */}
      <header className="flex items-center gap-1 pl-4 pr-1 pt-1.5 pb-0.5 shrink-0">
        <OrbiOrb state={state} size={30} audioLevel={0} reducedMotion={false} glowIntensity={0.6} tooltip="" onPress={() => {}} onRelease={() => {}} />
        <span className="font-bold text-[18px] ml-2.5 tracking-wide">ORBI</span>
        {isPreview() && <span className="ml-2 text-[10px] font-bold text-[#FFB020] border border-[#FFB020]/40 rounded-[6px] px-1.5 py-0.5">PREVIEW</span>}
        <div className="flex-1" />
        <button type="button" onClick={() => setLang(lang === 'fi' ? 'en' : 'fi')} className="min-w-[40px] h-10 px-2 text-[14px] font-medium text-[#B6FF00] cursor-pointer hover:bg-white/5 rounded-full">{lang.toUpperCase()}</button>
        <button type="button" onClick={toggleMute} className={iconBtn} title={tr(lang, 'Voice on/off', 'Ääni päälle/pois')}><Icon name={info?.muted ? 'mute' : 'volume'} /></button>
        <button type="button" onClick={() => setScreen('steps')} className={`${iconBtn} relative`} title={tr(lang, 'Steps', 'Vaiheet')}>
          <Icon name="steps" />
          {steps.length > 0 && <span className={`absolute top-1.5 right-1 text-[9px] font-bold rounded-full px-1 ${stepsRunning ? 'bg-[#FFB020] text-[#0E0F12]' : 'bg-[#B6FF00] text-[#0E0F12]'}`}>{steps.length}</span>}
        </button>
        <button type="button" onClick={() => setScreen('chats')} className={iconBtn} title={tr(lang, 'Chats', 'Keskustelut')}><Icon name="history" /></button>
        <button type="button" onClick={() => setScreen('settings')} className={`${iconBtn} !text-[#B6FF00]`} title={tr(lang, 'Settings', 'Asetukset')}><Icon name="settings" /></button>
      </header>

      {/* ---- header line 2: AI chip, usage, home, pin, compact */}
      <div className="flex items-center justify-center gap-2 px-3 py-1 shrink-0 flex-wrap">
        <div className="relative">
          <button type="button" onClick={() => setMenuOpen((o) => !o)} className={`rounded-[12px] border border-[#2A2E36] px-2.5 py-1 text-[13px] max-w-[300px] truncate cursor-pointer hover:bg-white/5 ${modelColor}`}>
            {info ? (info.modelLabel || info.modeName) : '…'} ▾
          </button>
          {menuOpen && info && (
            <>
              <div className="fixed inset-0 z-30" onClick={() => setMenuOpen(false)} />
              <div className="absolute left-1/2 -translate-x-1/2 mt-1.5 w-[300px] max-h-[70vh] overflow-y-auto bg-[#1F2229] border border-[#2A2E36] rounded-[14px] py-2 shadow-2xl z-40 orbi-fade-in">
                {info.modes.map((m) => (
                  <div key={m.id}>
                    <button type="button" disabled={!m.ready} onClick={() => pickModel(m.id)} className="w-full text-left px-4 py-1.5 text-[11px] font-bold tracking-wider text-[#8A9099] hover:bg-white/5 disabled:opacity-40 cursor-pointer flex">
                      <span className="flex-1">{m.name.toUpperCase()}</span>
                      {info.mode === m.id && <span className="text-[#B6FF00]">●</span>}
                      {!m.ready && <span className="font-normal">{tr(lang, 'not set up', 'ei käytössä')}</span>}
                    </button>
                    {m.ready && m.models.map((mm) => {
                      const sel = info.mode === m.id && info.model === mm.id;
                      return (
                        <button key={mm.id} type="button" onClick={() => pickModel(m.id, mm.id)} className="w-full text-left px-4 py-1.5 hover:bg-white/5 cursor-pointer text-[14px]">
                          {mm.name}{sel ? '  ✓' : ''}
                        </button>
                      );
                    })}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
        <button type="button" onClick={() => setScreen('usage')} className={pillBtn}>{tr(lang, 'Usage', 'Käyttö')}</button>
        <button type="button" onClick={() => setScreen('home')} className={pillBtn}>{tr(lang, 'Home', 'Koti')}</button>
        <button type="button" onClick={togglePin} className={`${pillBtn} ${pinned ? '!text-[#B6FF00] !border-[#B6FF00]/50' : ''}`} title={tr(lang, 'Keep on top', 'Pidä päällimmäisenä')}>
          <Icon name="pin" size={14} className="inline -mt-0.5" /> {tr(lang, 'Pin', 'Kiinnitä')}
        </button>
        <button type="button" onClick={toggleCompact} className={pillBtn} title={tr(lang, 'Small window', 'Pieni ikkuna')}>
          <Icon name={compact ? 'expand' : 'compact'} size={14} className="inline -mt-0.5" /> {compact ? tr(lang, 'Full', 'Täysi') : tr(lang, 'Compact', 'Pieni')}
        </button>
      </div>

      {/* ---- quick bar + timers */}
      {(quick.length > 0 || timers.length > 0) && (
        <div className="flex items-center gap-1.5 px-3 pb-1.5 overflow-x-auto shrink-0">
          {timers.map((t, i) => {
            const left = Math.max(0, t.remaining - Math.floor((clock - t.at) / 1000));
            return <span key={`t${i}`} className="rounded-[12px] border border-[#B6FF00]/40 text-[#B6FF00] px-2.5 py-1 text-[13px] font-mono whitespace-nowrap">⏱ {t.label ? `${t.label} ` : ''}{mmss(left)}</span>;
          })}
          {quick.map((q) => (
            <button key={q.id} type="button" onClick={() => void send(q.cmd)} title={q.cmd} className={`rounded-[12px] border px-2.5 py-1 text-[13px] whitespace-nowrap cursor-pointer hover:bg-white/5 ${ACCENT[q.accent] ?? ACCENT.neutral}`}>{q.label}</button>
          ))}
        </div>
      )}
      <div className="h-px bg-[#2A2E36] shrink-0" />

      {/* ---- chat */}
      <main className="flex-1 min-h-0 flex flex-col select-text">
        <ChatView lang={lang} messages={messages} empty={ready ? emptyState : <div className="h-full flex items-center justify-center text-[#8A9099]">…</div>} onOpenSavedTrace={() => setScreen('steps')} />
      </main>

      {/* ---- status line */}
      {(status || busy) && <div className={`max-w-[860px] w-full mx-auto px-4 py-1 text-[13px] ${statusColor}`}>{status}</div>}

      {/* ---- input row */}
      <footer className="max-w-[860px] w-full mx-auto flex items-end gap-1.5 p-2 shrink-0">
        <button type="button" onClick={newChat} className={iconBtn} title={tr(lang, 'New chat', 'Uusi keskustelu')}><Icon name="add" /></button>
        <textarea ref={inputRef} value={draft} rows={1} onKeyDown={onKeyDown}
          onChange={(e) => { setDraft(e.target.value); if (!e.target.value) void engine.current?.drop_draft(); }}
          placeholder={tr(lang, 'Message Orbi', 'Viesti Orbille')}
          className="flex-1 min-w-0 min-h-[48px] max-h-36 resize-none bg-transparent border border-[#2A2E36] focus:border-[#B6FF00] rounded-[24px] px-4 py-3 text-[15px] outline-none placeholder-[#8A9099] select-text leading-snug" />
        <button type="button" title={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')} aria-label="mic"
          onMouseDown={() => void engine.current?.talk_start()} onMouseUp={() => void engine.current?.talk_stop()} onMouseLeave={() => { if (listening) void engine.current?.talk_stop(); }}
          className={`w-12 h-12 rounded-full flex items-center justify-center cursor-pointer shrink-0 ${listening ? 'bg-[#B6FF00] text-[#0E0F12]' : 'bg-[#1F2229] text-[#B6FF00]'}`}>
          <Icon name="mic" />
        </button>
        <button type="button" onClick={() => (busy ? void engine.current?.stop() : void send())} aria-label={busy ? 'stop' : 'send'}
          className="w-12 h-12 rounded-full flex items-center justify-center cursor-pointer shrink-0 bg-[#B6FF00] text-[#0E0F12]">
          <Icon name={busy ? 'stop' : 'send'} />
        </button>
      </footer>

      {/* ---- screens */}
      {screen === 'settings' && engine.current && <SettingsScreen engine={engine.current} lang={lang} muted={!!info?.muted} onBack={() => setScreen('chat')} onLang={setLang} onMute={toggleMute} quick={quick} onQuick={setQuick} />}
      {screen === 'chats' && engine.current && <ChatsScreen engine={engine.current} lang={lang} onBack={() => setScreen('chat')} onOpen={openChat} />}
      {screen === 'usage' && engine.current && <UsageScreen engine={engine.current} lang={lang} onBack={() => setScreen('chat')} />}
      {screen === 'home' && engine.current && <HomeScreen engine={engine.current} lang={lang} onBack={() => setScreen('chat')} />}
      {screen === 'steps' && <StepsScreen lang={lang} steps={steps} onBack={() => setScreen('chat')} />}

      {/* ---- AI asks permission */}
      {confirm && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center p-4 z-50">
          <div className="w-full max-w-[420px] bg-[#1F2229] border border-[#FFB020]/50 rounded-[18px] p-5 flex flex-col gap-3 orbi-fade-in">
            <div className="text-[14px] font-bold text-[#FFB020]">{tr(lang, 'Orbi asks', 'Orbi kysyy')}</div>
            <div className="text-[15px] whitespace-pre-wrap max-h-[50vh] overflow-y-auto select-text">{confirm.question}</div>
            {confirm.folder && <div className="text-[12px] font-mono text-[#8A9099] break-all">{confirm.folder}</div>}
            <div className="flex gap-2 justify-end flex-wrap">
              <button type="button" className={pillBtn} onClick={() => answer(false)}>{tr(lang, 'No', 'Ei')}</button>
              {confirm.canAlways && <button type="button" className={pillBtn} onClick={() => answer(true, true)}>{tr(lang, 'Always allow', 'Salli aina')}</button>}
              <button type="button" onClick={() => answer(true)} className="h-9 px-5 rounded-[12px] bg-[#B6FF00] text-[#0E0F12] text-[14px] font-bold cursor-pointer">{tr(lang, 'Yes', 'Kyllä')}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
