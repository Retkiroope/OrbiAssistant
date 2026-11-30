// Orbi Windows Desktop UI (WebView2):
// Clean Android-inspired Orb & Inline Steps + Android AssistOverlay Compact Popup,
// while preserving 100% of Windows desktop features (wide split-panel layout, side Settings/Models/Steps/Chats/Home,
// Quick Bar, Talk Key capture, Pin on top, live timers, and permissions).
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { OrbiOrb } from './components/OrbiOrb';
import { ChatView, RichMessageBody, providerBadgeColor } from './components/ChatView';
import { InlineSteps } from './components/InlineSteps';
import { SpeechReviewBar } from './components/SpeechReviewBar';
import type { SandboxArtifact } from './components/SandboxCanvas';
import { DesktopSidePanel, type PanelTab } from './Screens';
import { Icon } from './icons';
import { tr } from './lib/lang';
import { getEngine, isPreview, onEvent } from './bridge';
import type { AutoFixPair, Engine, EngineInfo, EngineMessage, QuickItem, RemoteStatus, StepEvent, TimerInfo } from './bridge';
import type { ChatMessage, LangCode, OrbState, StepItem } from './types';

let nextId = 1;
const toChat = (m: EngineMessage, attachedSteps?: StepItem[]): ChatMessage => ({
  id: `m${nextId++}`,
  role: m.role,
  text: m.text,
  thinking: m.thinking || undefined,
  steps: attachedSteps && attachedSteps.length > 0 ? attachedSteps : undefined,
  model: m.modelLabel || m.model || undefined,
  ts: m.ts,
});

interface Confirm {
  id: string;
  question: string;
  folder: string;
  canAlways: boolean;
}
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

const isPopupWindow = typeof window !== 'undefined' && window.location.hash.includes('orbi-popup');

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

  // Desktop right-side split panel state
  const [sideOpen, setSideOpen] = useState(false);
  const [sideTab, setSideTab] = useState<PanelTab>('settings');
  const [settingsSub, setSettingsSub] = useState<'general' | 'voice' | 'ai' | 'quick'>('general');
  const [sandboxArtifact, setSandboxArtifact] = useState<SandboxArtifact | null>(null);
  const [remoteStatus, setRemoteStatus] = useState<RemoteStatus | null>(null);

  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [quick, setQuick] = useState<QuickItem[]>([]);
  const [timers, setTimers] = useState<Timer[]>([]);
  const [queued, setQueued] = useState<string[]>([]);
  const [reviewDraft, setReviewDraft] = useState<{
    alternatives: Record<string, string[]>;
    autoFixes: AutoFixPair[];
  } | null>(null);
  const [pinned, setPinned] = useState(false);
  const [compactPopup, setCompactPopup] = useState(isPopupWindow);
  const [popupSaved, setPopupSaved] = useState(false);
  const [popupTurnCount, setPopupTurnCount] = useState(0);
  const [popupStartIdx, setPopupStartIdx] = useState(0);
  const [copiedPopup, setCopiedPopup] = useState(false);
  const [clock, setClock] = useState(Date.now());
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const popupHeaderRef = useRef<HTMLDivElement | null>(null);
  const popupBodyInnerRef = useRef<HTMLDivElement | null>(null);
  const popupFooterRef = useRef<HTMLDivElement | null>(null);
  const lastPopupHeightRef = useRef(0);
  const popupManualResizeRef = useRef(false);
  const messagesLenRef = useRef(0);
  messagesLenRef.current = messages.length;
  const popupTurnCountRef = useRef(0);
  popupTurnCountRef.current = popupTurnCount;
  const draftRef = useRef('');
  draftRef.current = draft;
  const stepsRef = useRef<StepItem[]>([]);
  stepsRef.current = steps;
  const compactRef = useRef(false);
  compactRef.current = compactPopup;
  const popupSavedRef = useRef(false);
  popupSavedRef.current = popupSaved;
  const lang: LangCode = info?.lang ?? 'en';

  useEffect(() => {
    const id = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const openPanel = useCallback(
    (tab: PanelTab, sub?: 'general' | 'voice' | 'ai' | 'quick') => {
      if (sub) setSettingsSub(sub);
      if (sideOpen && sideTab === tab && !sub) {
        setSideOpen(false);
      } else {
        setSideTab(tab);
        setSideOpen(true);
      }
    },
    [sideOpen, sideTab]
  );

  const openSandboxSide = useCallback((artifact: SandboxArtifact) => {
    setSandboxArtifact(artifact);
    setSideTab('sandbox');
    setSideOpen(true);
  }, []);

  const addStep = useCallback((ev: StepEvent) => {
    setSteps((prev) => {
      const now = Date.now();
      const close = (list: StepItem[], st: StepItem['status'], patch?: StepEvent) =>
        list.map((s) =>
          s.status === 'running'
            ? {
                ...s,
                status: st,
                detail: patch?.detail || s.detail,
                result: patch?.result || s.result,
                duration:
                  typeof patch?.duration === 'number' && patch.duration > 0
                    ? patch.duration
                    : (now - s.startedAt) / 1000,
              }
            : s
        );
      if (ev.type === 'start') {
        return [
          ...close(prev, 'done'),
          {
            id: `s${now}-${prev.length}`,
            desc: ev.desc || ev.name || '…',
            cmd: ev.cmd,
            detail: ev.detail,
            result: ev.result,
            tool: ev.name,
            status: 'running',
            duration: 0,
            startedAt: now,
          },
        ];
      }
      if (ev.type === 'skipped') {
        return [
          ...prev,
          {
            id: `s${now}-${prev.length}`,
            desc: ev.desc || '…',
            cmd: ev.cmd,
            detail: ev.detail,
            result: ev.result,
            tool: ev.name,
            status: 'skipped',
            duration: 0,
            startedAt: now,
          },
        ];
      }
      if (ev.type === 'error') return close(prev, 'error', ev);
      return close(prev, 'done', ev);
    });
  }, []);

  const busyRef = useRef(false);
  busyRef.current = busy;

  const send = useCallback(async (text?: string) => {
    const t = (text ?? draftRef.current).trim();
    if (!t || !engine.current) return;
    if (text === undefined) setDraft('');
    setReviewDraft(null);
    if (!busyRef.current) setSteps([]);
    const ephemeral = compactRef.current && !popupSavedRef.current;
    if (compactRef.current) setPopupTurnCount((c) => c + 1);
    await engine.current.send(t, false, ephemeral);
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
        case 'message': {
          const attached = e.role === 'jarvis' && stepsRef.current.length > 0 ? [...stepsRef.current] : undefined;
          setMessages((prev) => [...prev, toChat(e, attached)]);
          if (e.role === 'jarvis') setBusy(false);
          break;
        }
        case 'step':
          addStep(e.event);
          break;
        case 'queue':
          setQueued(Array.isArray(e.items) ? e.items : []);
          break;
        case 'draft':
          // Never steal keyboard focus unless user clicks Edit
          setDraft(e.text);
          setReviewDraft({
            alternatives: e.alternatives ?? {},
            autoFixes: e.autoFixes ?? [],
          });
          break;
        case 'submit_draft':
          void send();
          break;
        case 'confirm':
          setConfirm({ id: e.id, question: e.question, folder: e.folder, canAlways: e.canAlways });
          break;
        case 'confirm_done':
          setConfirm((prev) => (prev && prev.id === e.id ? null : prev));
          break;
        case 'chat_reset':
          if (Array.isArray(e.messages)) {
            setMessages(e.messages.map((m) => toChat(m)));
          } else {
            setMessages([]);
          }
          setSteps([]);
          break;
        case 'remote':
          setRemoteStatus(e.status);
          break;
        case 'info': {
          const { type: _t, ...rest } = e;
          setInfo(rest);
          break;
        }
        case 'timer':
          if (e.timers) setTimers(stamp(e.timers));
          break;
        case 'popup':
          if (isPopupWindow) {
            const active = Boolean(e.active);
            setCompactPopup(active);
            setMenuOpen(false);
            setSideOpen(false);
            if (active) {
              popupManualResizeRef.current = false;
              lastPopupHeightRef.current = 0;
              if (!popupSavedRef.current && popupTurnCountRef.current === 0) {
                setPopupStartIdx(messagesLenRef.current);
              }
            }
          }
          break;
        case 'ui_action': {
          const act = String(e.action || '').trim().toLowerCase();
          if (act === 'settings') {
            setSideTab('settings');
            setSideOpen(true);
          } else if (act === 'settings_ai') {
            setSettingsSub('ai');
            setSideTab('settings');
            setSideOpen(true);
          } else if (act === 'settings_voice') {
            setSettingsSub('voice');
            setSideTab('settings');
            setSideOpen(true);
          } else if (act === 'settings_quick') {
            setSettingsSub('quick');
            setSideTab('settings');
            setSideOpen(true);
          } else if (act === 'chats' || act === 'usage' || act === 'steps' || act === 'home') {
            setSideTab(act);
            setSideOpen(true);
          } else if (act === 'close_panel') {
            setSideOpen(false);
          } else if (act === 'pin') {
            setPinned(true);
            void engine.current?.window('on_top', true);
          } else if (act === 'unpin') {
            setPinned(false);
            void engine.current?.window('on_top', false);
          } else if (act === 'popup') {
            void engine.current?.window('compact', true);
          } else if (act === 'close_popup') {
            void engine.current?.window('open_main');
          } else if (act === 'minimize') {
            void engine.current?.window('minimize');
          } else if (act === 'new_chat') {
            setMessages([]);
            setSteps([]);
          }
          break;
        }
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
        const { messages: msgs, timers: tm, quick: q, remote: rem, ...rest } = start;
        setInfo(rest);
        const mapped = msgs.map((m) => toChat(m));
        setMessages(mapped);
        if (isPopupWindow) setPopupStartIdx(mapped.length);
        setQuick(q ?? []);
        setTimers(stamp(tm ?? []));
        if (rem) setRemoteStatus(rem);
        setReady(true);
        void en.ui_ready?.();
      })
      .catch((err) => {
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
    setMessages((await engine.current.open_chat(id)).map((m) => toChat(m)));
    setSteps([]);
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
  const toggleCompactPopup = useCallback(
    (want?: boolean) => {
      const next = typeof want === 'boolean' ? want : !compactPopup;
      setMenuOpen(false);
      if (isPreview()) {
        setCompactPopup(next);
        setSideOpen(false);
        return;
      }
      if (isPopupWindow && !next) {
        void engine.current?.window('open_main');
        return;
      }
      if (!isPopupWindow) {
        void engine.current?.window('compact', next);
        return;
      }
      setCompactPopup(next);
      void engine.current?.window('compact', next);
    },
    [compactPopup]
  );
  const dismissCompactPopup = useCallback(() => {
    setMenuOpen(false);
    popupManualResizeRef.current = false;
    lastPopupHeightRef.current = 0;
    if (!popupSavedRef.current && popupTurnCount > 0) {
      void engine.current?.discard_popup_chat?.();
      setPopupTurnCount(0);
    }
    setPopupStartIdx(messagesLenRef.current);
    setReviewDraft(null);
    void engine.current?.window('popup_height', 144);
    if (isPopupWindow) {
      void engine.current?.window('dismiss_popup', true);
    } else {
      setCompactPopup(false);
      void engine.current?.window('dismiss_popup', true);
    }
  }, [popupTurnCount]);

  const savePopupChat = useCallback(async () => {
    await engine.current?.save_popup_chat?.();
    setPopupSaved(true);
  }, []);

  const detachPopupChat = useCallback(async () => {
    await engine.current?.new_chat();
    setPopupSaved(false);
    setPopupTurnCount(0);
    setPopupStartIdx(0);
    popupManualResizeRef.current = false;
    lastPopupHeightRef.current = 0;
    setMessages([]);
    setSteps([]);
  }, []);

  const removeQueued = useCallback(async (idx: number) => {
    setQueued((prev) => prev.filter((_, i) => i !== idx));
    await engine.current?.remove_queued?.(idx);
  }, []);

  const cancelTimer = useCallback(async (label: string) => {
    await engine.current?.cancel_timer?.(label);
  }, []);

  const speakMessage = useCallback((text: string) => {
    void engine.current?.speak_text?.(text);
  }, []);

  const askAi = useCallback(
    (prompt: string) => {
      const cleaned = prompt.trim();
      if (!cleaned) return;
      const forward = tr(lang, `Answer with AI: ${cleaned}`, `Vastaa tekoälyllä: ${cleaned}`);
      void send(forward);
    },
    [lang, send]
  );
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
      else if (sideOpen) setSideOpen(false);
    };
    window.addEventListener('keydown', onWinKey);
    return () => window.removeEventListener('keydown', onWinKey);
  }, [menuOpen, sideOpen]);

  const listening = state === 'listening';
  const talkHint = info?.voiceAvailable
    ? tr(
        lang,
        `Hold the orb, ${info.talkKey}, or the mic to talk`,
        `Pidä Orbia, ${info.talkKey}-näppäintä tai mikrofonia pohjassa`
      )
    : tr(lang, 'Type a command or message below', 'Kirjoita komento tai viesti alle');

  const stateTitle =
    state === 'listening'
      ? tr(lang, 'Listening…', 'Kuuntelen…')
      : state === 'thinking'
        ? tr(lang, 'Thinking…', 'Ajattelen…')
        : state === 'speaking'
          ? tr(lang, 'Speaking', 'Puhun')
          : state === 'error'
            ? tr(lang, 'Error', 'Virhe')
            : tr(lang, 'Ready when you are.', 'Valmis kun sinä olet.');

  const stateColor =
    state === 'thinking'
      ? 'text-[#FFB020]'
      : state === 'speaking'
        ? 'text-[#38BDF8]'
        : state === 'error'
          ? 'text-[#FF5A6E]'
          : state === 'listening'
            ? 'text-[#B8FF00]'
            : 'text-[#F1F3F7]';

  const popupBorderHex =
    state === 'thinking'
      ? '#FFB020'
      : state === 'speaking'
        ? '#38BDF8'
        : state === 'error'
          ? '#FF5A6E'
          : '#B8FF00';

  const popupFrameBorderClass =
    state === 'thinking'
      ? 'border-[#FFB020]/80'
      : state === 'speaking'
        ? 'border-[#38BDF8]/80'
        : state === 'error'
          ? 'border-[#FF5A6E]/85'
          : state === 'listening'
            ? 'border-[#B8FF00]/90'
            : 'border-[#B8FF00]/45';

  const modelDotColor =
    info?.mode === 'local'
      ? 'text-[#B8FF00]'
      : info && /openrouter/i.test(info.modelLabel + info.modeName)
        ? 'text-[#38BDF8]'
        : info && /claude|opus|sonnet|haiku/i.test(info.modelLabel + info.modeName)
          ? 'text-[#FFB020]'
          : 'text-[#B8FF00]';

  const popupMsgs = messages.slice(popupStartIdx);
  const latestAnswer = [...popupMsgs].reverse().find((m) => m.role === 'jarvis');
  const latestUser = [...popupMsgs].reverse().find((m) => m.role === 'user');
  const hasSpeechReview = Boolean(reviewDraft && draft.trim());
  const hasPopupContent = Boolean(
    latestAnswer || latestUser || busy || state !== 'idle' || hasSpeechReview || timers.length > 0
  );

  // Sync crisp native Windows 11 DWM border color with Orbi's live state
  useEffect(() => {
    if (!compactPopup) return;
    void engine.current?.window('popup_border', popupBorderHex);
  }, [compactPopup, popupBorderHex]);

  // Auto-rescale floating popup height cleanly whenever text/steps/menu appear or clear
  useLayoutEffect(() => {
    if (!compactPopup) return;
    const syncHeight = () => {
      const headerH = popupHeaderRef.current?.offsetHeight ?? 28;
      const bodyH = hasPopupContent ? (popupBodyInnerRef.current?.scrollHeight ?? 0) : 0;
      const footerH = popupFooterRef.current?.offsetHeight ?? 84;
      // Outer padding (20px) + vertical gaps + subtle breathing room
      const chrome = 24 + (hasPopupContent ? 16 : 8);
      let desired = Math.ceil(headerH + bodyH + footerH + chrome);
      if (menuOpen) desired = Math.max(desired, 340);
      desired = Math.max(136, Math.min(540, desired));

      // If user manually dragged resize corner, still expand when text overflows, but don't fight shrink
      if (popupManualResizeRef.current && desired <= lastPopupHeightRef.current) return;
      if (Math.abs(desired - lastPopupHeightRef.current) < 3) return;
      lastPopupHeightRef.current = desired;
      void engine.current?.window('popup_height', desired);
    };

    syncHeight();
    const raf = window.requestAnimationFrame(syncHeight);
    if (typeof ResizeObserver === 'undefined') {
      return () => window.cancelAnimationFrame(raf);
    }
    const ro = new ResizeObserver(() => syncHeight());
    if (popupBodyInnerRef.current) ro.observe(popupBodyInnerRef.current);
    if (popupFooterRef.current) ro.observe(popupFooterRef.current);
    return () => {
      window.cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, [compactPopup, hasPopupContent, menuOpen, messages, steps, state, busy, draft, reviewDraft, popupSaved]);

  const renderModelDropdown = (dropUp: boolean, maxHeightClass = 'max-h-[60vh]') =>
    menuOpen && info && (
      <>
        <div className="fixed inset-0 z-30" onClick={() => setMenuOpen(false)} />
        <div
          className={`absolute left-0 ${
            dropUp ? 'bottom-full mb-2' : 'mt-1.5'
          } w-[290px] ${maxHeightClass} overflow-y-auto bg-[#12141A] border border-[#2B3140] rounded-[14px] p-1.5 shadow-2xl z-40 orbi-fade-in`}
        >
          {info.modes.map((m, idx) => (
            <div key={m.id}>
              {idx > 0 && <div className="my-1 border-t border-[#1E222D]" />}
              <button
                type="button"
                disabled={!m.ready}
                onClick={() => pickModel(m.id)}
                className="w-full text-left px-2.5 py-1.5 rounded-[9px] text-[10px] font-bold tracking-wider text-[#646C7C] hover:bg-[#191C24] disabled:opacity-40 cursor-pointer flex items-center"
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
                      className="w-full text-left px-2.5 py-1.5 rounded-[9px] hover:bg-[#191C24] flex items-start gap-2 cursor-pointer"
                    >
                      <span className={`w-3 text-[10px] mt-0.5 shrink-0 ${sel ? 'text-[#B8FF00]' : 'text-transparent'}`}>●</span>
                      <div className="flex-1 min-w-0">
                        <div className={`text-[12.5px] truncate ${sel ? 'text-[#B8FF00] font-bold' : 'text-[#F1F3F7]'}`}>
                          {mm.name}
                        </div>
                        {mm.desc && (
                          <div className="text-[10.5px] text-[#646C7C] truncate leading-snug">{mm.desc}</div>
                        )}
                      </div>
                    </button>
                  );
                })}
            </div>
          ))}
        </div>
      </>
    );

  // ==================== FLOATING POPUP (Android AssistChipOverlay polish) ====================
  if (compactPopup) {
    const popupLiveTitle = hasSpeechReview
      ? tr(lang, 'Check before sending', 'Tarkista ennen lähetystä')
      : state === 'listening'
        ? tr(lang, 'Listening…', 'Kuuntelen…')
        : state === 'thinking'
          ? tr(lang, 'Thinking…', 'Ajattelen…')
          : state === 'speaking'
            ? tr(lang, 'Speaking…', 'Puhun…')
            : state === 'error'
              ? tr(lang, 'Error', 'Virhe')
              : 'ORBI';

    const popupTitleColor = hasSpeechReview
      ? 'text-[#38BDF8]'
      : state === 'idle'
        ? 'text-[#F1F3F7] tracking-[1.2px]'
        : stateColor;

    const startDrag = (e: React.MouseEvent) => {
      if (e.button !== 0) return;
      if ((e.target as HTMLElement).closest('button, input, textarea, a, select')) return;
      void engine.current?.window('drag');
    };

    const popupCard = (
      <div
        className={`${
          isPreview() ? 'w-full max-w-[440px] max-h-[82vh] shadow-2xl' : 'h-screen w-screen'
        } overflow-hidden bg-[#0A0B0E] text-[#F1F3F7] select-none flex flex-col relative rounded-[18px] border-[1.5px] transition-colors duration-200 ${popupFrameBorderClass}`}
        data-clock={clock}
      >
        {/* Centered 36px x 4px drag pill at top */}
        <div
          onMouseDown={startDrag}
          className="w-full pt-1.5 pb-0.5 flex justify-center shrink-0 cursor-grab active:cursor-grabbing"
        >
          <div className="w-[36px] h-[4px] rounded-full bg-[#2B3140]" />
        </div>

        <div className="flex-1 min-h-0 flex flex-col px-3 pt-1 pb-2.5 gap-2 relative">
          {/* Draggable header row: Grip + 26px OrbiOrb + dynamic state title + Mute + Open Full App + Close */}
          <div
            ref={popupHeaderRef}
            onMouseDown={startDrag}
            title={tr(lang, 'Drag to move', 'Vedä siirtääksesi')}
            className="flex items-center gap-1.5 shrink-0 cursor-grab active:cursor-grabbing"
          >
            <span className="text-[#646C7C] shrink-0 flex items-center" aria-hidden="true">
              <Icon name="grip" size={14} />
            </span>

            <div className="flex items-center gap-2 min-w-0">
              <OrbiOrb
                state={state}
                size={26}
                audioLevel={listening ? 0.65 : 0}
                reducedMotion={false}
                glowIntensity={1.0}
                tooltip={talkHint}
                onPress={() => void engine.current?.talk_start()}
                onRelease={() => void engine.current?.talk_stop()}
              />
              <span className={`text-[13.5px] font-extrabold truncate ${popupTitleColor}`}>
                {popupLiveTitle}
              </span>
            </div>

            <div className="flex-1 min-w-[6px]" />

            <button
              type="button"
              onClick={toggleMute}
              title={info?.muted ? tr(lang, 'Voice muted — click to unmute', 'Ääni pois — klikkaa päälle') : tr(lang, 'Voice on — click to mute', 'Ääni päällä')}
              className={`w-[28px] h-[28px] rounded-[10px] border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                info?.muted
                  ? 'bg-[#2C1218] border-[#FF5A6E]/50 text-[#FF5A6E]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#38BDF8] hover:border-[#38BDF8]/60'
              }`}
            >
              <Icon name={info?.muted ? 'mute' : 'volume'} size={14} />
            </button>

            <button
              type="button"
              onClick={() => toggleCompactPopup(false)}
              title={tr(lang, 'Open Full App', 'Avaa täysi ikkuna')}
              aria-label={tr(lang, 'Open Full App', 'Avaa täysi ikkuna')}
              className="w-[28px] h-[28px] rounded-[10px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 hover:text-[#B8FF00] text-[13px] font-bold text-[#969EAE] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
            >
              ↗
            </button>

            <button
              type="button"
              onClick={dismissCompactPopup}
              title={tr(lang, 'Close popup (×)', 'Sulje popup')}
              aria-label={tr(lang, 'Close', 'Sulje')}
              className="w-[28px] h-[28px] rounded-[10px] bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E]/70 hover:text-[#FF5A6E] text-[14px] font-bold text-[#969EAE] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
            >
              ×
            </button>
          </div>

          {/* Auto-expanding response stream */}
          {hasPopupContent && (
            <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden pr-0.5 select-text">
              <div ref={popupBodyInnerRef} className="flex flex-col gap-2 py-0.5">
                {/* Active Countdown Timers inside Popup */}
                {timers.length > 0 && (
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {timers.map((t, i) => {
                      const left = Math.max(0, t.remaining - Math.floor((clock - t.at) / 1000));
                      const isAction = Boolean(t.is_action);
                      return (
                        <span
                          key={`pt${i}`}
                          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 h-[25px] text-[11px] font-mono font-bold whitespace-nowrap tabular-nums border ${
                            isAction
                              ? 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]'
                              : 'bg-[#1D2808] border-[#B8FF00]/45 text-[#B8FF00]'
                          }`}
                        >
                          <span>{isAction ? '⚡' : '⏱'}</span>
                          <span>
                            {t.label ? `${t.label} ` : ''}
                            {mmss(left)}
                          </span>
                          <button
                            type="button"
                            onClick={() => void cancelTimer(t.label)}
                            title={tr(lang, 'Cancel timer', 'Peruuta ajastin')}
                            className="ml-0.5 w-3.5 h-3.5 rounded-full hover:bg-black/30 flex items-center justify-center text-[11px] leading-none cursor-pointer"
                          >
                            ×
                          </button>
                        </span>
                      );
                    })}
                  </div>
                )}

                {latestUser && (
                  <div className="self-end max-w-[88%] bg-[#1D2808] border border-[#B8FF00]/38 rounded-[18px] rounded-br-[5px] px-3.5 py-1.5 text-[13px] text-[#F1F3F7] leading-snug break-words">
                    {latestUser.text}
                  </div>
                )}

                {/* Compact auto-scrolling Live Steps feed inside popup */}
                <InlineSteps lang={lang} state={state} status={status} steps={steps} busy={busy} popupFeed />

                {latestAnswer && (
                  <div className="bg-[#12141A] border border-[#1E222D] rounded-[18px] rounded-bl-[5px] px-3.5 py-2.5 flex flex-col gap-1.5 min-w-0">
                    <RichMessageBody text={latestAnswer.text} msgId={latestAnswer.id} lang={lang} compact />
                    <div className="flex items-center justify-between pt-1.5 border-t border-[#1E222D] gap-2">
                      <span
                        className={`inline-flex items-center gap-1.5 text-[10.5px] font-semibold truncate ${providerBadgeColor(
                          latestAnswer.model || ''
                        )}`}
                      >
                        <span className="w-[5px] h-[5px] rounded-full bg-current shrink-0" aria-hidden="true" />
                        {latestAnswer.model || 'Orbi'}
                      </span>
                      <div className="flex items-center gap-2 shrink-0">
                        <button
                          type="button"
                          onClick={() => speakMessage(latestAnswer.text)}
                          className="text-[11px] font-semibold text-[#969EAE] hover:text-[#38BDF8] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
                        >
                          <Icon name="volume" size={11} />
                          <span>{tr(lang, 'Speak', 'Puhu')}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard?.writeText(latestAnswer.text).catch(() => {});
                            setCopiedPopup(true);
                            window.setTimeout(() => setCopiedPopup(false), 1200);
                          }}
                          className="text-[11px] font-semibold text-[#969EAE] hover:text-[#B8FF00] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
                        >
                          <Icon name={copiedPopup ? 'check' : 'copy'} size={11} />
                          <span>{copiedPopup ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
                        </button>
                      </div>
                    </div>
                  </div>
                )}

                {hasSpeechReview && reviewDraft && (
                  <SpeechReviewBar
                    lang={lang}
                    text={draft}
                    alternatives={reviewDraft.alternatives}
                    autoFixes={reviewDraft.autoFixes}
                    compact
                    onChangeText={(next) => setDraft(next)}
                    onEdit={() => {
                      setReviewDraft(null);
                      window.setTimeout(() => inputRef.current?.focus(), 0);
                    }}
                    onSend={() => void send()}
                    onDiscard={() => {
                      setDraft('');
                      setReviewDraft(null);
                      void engine.current?.drop_draft();
                    }}
                  />
                )}

                {latestAnswer && (
                  <div className="flex items-center justify-between gap-2 px-0.5 pt-0.5">
                    {popupSaved ? (
                      <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-[#1D2808]/80 border border-[#B8FF00]/40">
                        <span className="text-[11px] font-semibold text-[#B8FF00] whitespace-nowrap">
                          {tr(lang, 'Saved · continuing chat', 'Tallennettu · jatkuu')}
                        </span>
                        <button
                          type="button"
                          onClick={() => void detachPopupChat()}
                          className="text-[10.5px] font-bold text-[#F1F3F7] hover:text-[#B8FF00] pl-2 border-l border-[#B8FF00]/30 cursor-pointer whitespace-nowrap"
                        >
                          {tr(lang, 'New', 'Uusi')}
                        </button>
                      </div>
                    ) : (
                      <>
                        <button
                          type="button"
                          onClick={() => void savePopupChat()}
                          className="h-[24px] px-2.5 rounded-full bg-[#1D2808] border border-[#B8FF00]/45 hover:border-[#B8FF00] text-[11px] font-semibold text-[#B8FF00] cursor-pointer whitespace-nowrap shrink-0"
                        >
                          {tr(lang, 'Save chat', 'Tallenna chat')}
                        </button>
                        <span className="text-[10.5px] text-[#646C7C] truncate">
                          {tr(lang, 'Close (×) to discard', 'Sulje (×) hylätäksesi')}
                        </span>
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}

          {!hasPopupContent && <div className="flex-1" />}

          {/* Unified Composer Card */}
          <div
            ref={popupFooterRef}
            className="bg-[#12141A] border border-[#2B3140] focus-within:border-[#B8FF00]/65 rounded-[18px] px-3 pt-2 pb-2 flex flex-col gap-1.5 shrink-0 transition-colors"
          >
            <textarea
              ref={inputRef}
              value={draft}
              rows={1}
              onKeyDown={onKeyDown}
              onChange={(e) => {
                setDraft(e.target.value);
                if (!e.target.value) {
                  setReviewDraft(null);
                  void engine.current?.drop_draft();
                }
              }}
              placeholder={
                busy ? tr(lang, 'Queue next message…', 'Jonota seuraava viesti…') : tr(lang, 'Message Orbi…', 'Viesti Orbille…')
              }
              className="w-full min-h-[28px] max-h-24 resize-none bg-transparent px-1 py-0.5 text-[13.5px] text-[#F1F3F7] placeholder-[#646C7C] outline-none select-text leading-snug"
            />

            <div className="flex items-center gap-1.5">
              <div className="relative min-w-0">
                <button
                  type="button"
                  onClick={() => setMenuOpen((o) => !o)}
                  title={tr(lang, 'Switch AI model', 'Vaihda tekoälymalli')}
                  className="h-[30px] px-2.5 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 text-[12px] font-bold text-[#F1F3F7] flex items-center gap-1.5 max-w-[260px] cursor-pointer transition-colors"
                >
                  <span className={`text-[8px] shrink-0 ${modelDotColor}`}>●</span>
                  <span className="truncate">{info ? info.modelLabel || info.modeName : '…'}</span>
                  <span className="text-[10px] text-[#969EAE] shrink-0">▾</span>
                </button>
                {renderModelDropdown(true, 'max-h-[210px]')}
              </div>

              <div className="flex-1" />

              <button
                type="button"
                title={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')}
                aria-label="mic"
                onMouseDown={() => void engine.current?.talk_start()}
                onMouseUp={() => void engine.current?.talk_stop()}
                onMouseLeave={() => {
                  if (listening) void engine.current?.talk_stop();
                }}
                className={`h-[32px] w-[32px] rounded-full border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                  listening
                    ? 'bg-[#B8FF00] border-[#B8FF00] text-[#0A0B0E]'
                    : 'bg-[#191C24] border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00] hover:text-[#B8FF00]'
                }`}
              >
                <Icon name="mic" size={15} />
              </button>

              {busy ? (
                <button
                  type="button"
                  onClick={() => void engine.current?.stop()}
                  aria-label="stop"
                  title={tr(lang, 'Stop', 'Pysäytä')}
                  className="h-[32px] w-[32px] rounded-full bg-[#2C1218] border border-[#FF5A6E] text-[#FF5A6E] hover:bg-[#3F1922] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
                >
                  <Icon name="stop" size={14} />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => void send()}
                  disabled={!draft.trim()}
                  aria-label="send"
                  title={tr(lang, 'Send', 'Lähetä')}
                  className="h-[32px] w-[32px] rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] active:bg-[#9FE000] disabled:bg-[#191C24] disabled:text-[#646C7C] disabled:border disabled:border-[#2B3140] text-[#0A0B0E] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
                >
                  <Icon name="send" size={14} />
                </button>
              )}
            </div>
          </div>

          {/* Subtle native bottom-right resize grip */}
          <div
            onMouseDown={(e) => {
              e.stopPropagation();
              if (e.button === 0) {
                popupManualResizeRef.current = true;
                void engine.current?.window('resize_drag');
              }
            }}
            title={tr(lang, 'Drag to resize', 'Vedä muuttaaksesi kokoa')}
            className="absolute bottom-0.5 right-0.5 w-3 h-3 cursor-nwse-resize opacity-35 hover:opacity-90 flex items-end justify-end"
          >
            <svg width="8" height="8" viewBox="0 0 10 10" aria-hidden="true">
              <path d="M9 3L3 9M9 6.5L6.5 9" stroke="#969EAE" strokeWidth="1.3" strokeLinecap="round" />
            </svg>
          </div>
        </div>
      </div>
    );

    if (isPreview()) {
      return (
        <div className="h-screen w-screen bg-[#050608] flex items-center justify-center p-4">
          {popupCard}
        </div>
      );
    }

    return popupCard;
  }

  // ==================== CLEAN ANDROID EMPTY-CHAT HERO ====================
  const emptyChatHero = (
    <div className="flex-1 min-h-0 overflow-y-auto flex flex-col items-center justify-center text-center px-6 py-8 gap-4">
      <OrbiOrb
        state={state}
        size={112}
        audioLevel={listening ? 0.65 : 0}
        reducedMotion={false}
        glowIntensity={1.0}
        tooltip={talkHint}
        onPress={() => void engine.current?.talk_start()}
        onRelease={() => void engine.current?.talk_stop()}
      />

      <div className="flex flex-col items-center gap-1 max-w-md">
        <h1 className={`text-[21px] font-extrabold tracking-tight ${stateColor}`}>
          {ready ? stateTitle : tr(lang, 'Starting…', 'Käynnistetään…')}
        </h1>
        <p className="text-[13px] text-[#969EAE] leading-relaxed">{status || talkHint}</p>
        <p className="text-[12px] text-[#646C7C] pt-0.5">
          {tr(
            lang,
            'Try: "open Spotify", "timer 10 minutes", "volume 40"',
            'Kokeile: "avaa Spotify", "ajastin 10 minuuttia", "äänenvoimakkuus 40"'
          )}
        </p>
      </div>

      {quick.length > 0 && (
        <div className="flex flex-col items-center gap-2 max-w-xl pt-2">
          <div className="font-display text-[10px] font-bold uppercase tracking-[1.1px] text-[#646C7C]">
            {tr(lang, 'INSTANT COMMANDS (NO KEY NEEDED)', 'PIKAKOMENNOT (TOIMII PAIKALLISESTI)')}
          </div>
          <div className="flex items-center justify-center gap-1.5 flex-wrap">
            {quick.map((q) => (
              <button
                key={q.id}
                type="button"
                onClick={() => void send(q.cmd)}
                title={q.cmd}
                className={`border rounded-full px-3.5 py-1.5 text-[12px] font-semibold whitespace-nowrap cursor-pointer transition-colors ${
                  QUICK_ACCENT[q.accent] ?? QUICK_ACCENT.neutral
                }`}
              >
                {q.label}
              </button>
            ))}
            <button
              type="button"
              onClick={() => openPanel('settings', 'quick')}
              title={tr(lang, 'Edit Quick Bar shortcuts', 'Muokkaa pikapalkkia')}
              className="bg-[#12141A] border border-[#1E222D] hover:border-[#B8FF00] hover:text-[#B8FF00] hover:bg-[#1D2808] rounded-full px-3 py-1.5 text-[11.5px] font-semibold text-[#969EAE] cursor-pointer whitespace-nowrap transition-colors"
            >
              {tr(lang, '✎ Edit', '✎ Muokkaa')}
            </button>
          </div>
        </div>
      )}
    </div>
  );

  // ==================== FULL WINDOWS DESKTOP SPLIT LAYOUT ====================
  return (
    <div
      className="h-screen w-screen overflow-hidden flex gap-3 p-3 bg-[#0A0B0E] text-[#F1F3F7] select-none relative"
      data-clock={clock}
    >
      {/* ==================== LEFT MAIN COCKPIT COLUMN ==================== */}
      <div className="flex-1 min-w-0 h-full flex flex-col gap-2">
        {/* 1. Organized 2-Row Desktop Header (all desktop controls, zero bulky Ready banner!) */}
        <header className="flex flex-col gap-2 pb-2 border-b border-[#1E222D] shrink-0">
          {/* Row 1: Interactive Mini Orb + ORBI + EN + Home + Talk Key + Mute + Pin + Compact Popup + Settings + Clock */}
          <div className="flex items-center gap-1.5 flex-wrap">
            <div className="flex items-center gap-2 pr-1">
              <OrbiOrb
                state={state}
                size={28}
                audioLevel={listening ? 0.65 : 0}
                reducedMotion={false}
                glowIntensity={1.0}
                tooltip={talkHint}
                onPress={() => void engine.current?.talk_start()}
                onRelease={() => void engine.current?.talk_stop()}
              />
              <span className="text-[15px] font-extrabold tracking-[1.6px] text-[#F1F3F7]">ORBI</span>
              {info?.isDev && (
                <button
                  type="button"
                  onClick={() => openPanel('settings', 'ai')}
                  title={tr(lang, 'Dev edition · Open AI & PC settings', 'Dev-versio · Avaa AI-asetukset')}
                  className="text-[10px] font-extrabold tracking-[0.8px] text-[#B8FF00] bg-[#B8FF00]/12 border border-[#B8FF00]/35 hover:bg-[#B8FF00]/24 hover:border-[#B8FF00] rounded-[7px] px-1.5 py-0.5 cursor-pointer transition-colors"
                >
                  DEV
                </button>
              )}
              {isPreview() && (
                <span className="text-[10px] font-extrabold tracking-wider text-[#B8FF00] bg-[#1D2808] border border-[#B8FF00]/40 rounded-[7px] px-1.5 py-0.5">
                  PREVIEW
                </span>
              )}
              <button
                type="button"
                onClick={() => openPanel('usage')}
                className={`border rounded-[11px] px-2.5 h-[28px] text-[11.5px] font-semibold cursor-pointer whitespace-nowrap transition-colors ${
                  sideOpen && sideTab === 'usage'
                    ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
                    : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7] hover:border-[#3D4559]'
                }`}
              >
                {tr(lang, 'Usage', 'Käyttö')}
              </button>
            </div>

            <div className="flex-1 min-w-[6px]" />

            <button
              type="button"
              onClick={() => setLang(lang === 'fi' ? 'en' : 'fi')}
              title={tr(lang, 'Switch language (EN / FI)', 'Vaihda kieli (EN / FI)')}
              className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] rounded-[11px] px-2.5 h-[28px] text-[11px] font-extrabold text-[#B8FF00] cursor-pointer whitespace-nowrap"
            >
              {lang.toUpperCase()}
            </button>

            <button
              type="button"
              onClick={() => openPanel('remote')}
              title={
                remoteStatus?.running
                  ? tr(lang, `Phone Remote running · ${remoteStatus.url}`, `Etäohjaus käynnissä · ${remoteStatus.url}`)
                  : tr(lang, 'Phone Remote Control (Android & Browser)', 'Puhelimen etäohjaus (Android & selain)')
              }
              className={`border rounded-[11px] px-2.5 h-[28px] text-[11.5px] font-semibold inline-flex items-center gap-1.5 cursor-pointer whitespace-nowrap transition-colors ${
                sideOpen && sideTab === 'remote'
                  ? 'bg-[#1D2808] border-[#B8FF00]/55 text-[#B8FF00]'
                  : remoteStatus?.running
                    ? 'bg-[#1D2808]/65 border-[#B8FF00]/40 text-[#B8FF00] hover:border-[#B8FF00]'
                    : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7] hover:border-[#3D4559]'
              }`}
            >
              <span
                className={`w-[6px] h-[6px] rounded-full shrink-0 ${
                  remoteStatus?.running ? 'bg-[#B8FF00] orbi-pulse-dot' : 'bg-[#646C7C]'
                }`}
                aria-hidden="true"
              />
              <span>{tr(lang, 'Remote', 'Etä')}</span>
              {remoteStatus?.running && remoteStatus.clientCount > 0 && (
                <span className="font-mono text-[10px] font-extrabold bg-[#B8FF00] text-[#0A0B0E] rounded-full px-1.5 leading-[15px]">
                  {remoteStatus.clientCount}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={() => openPanel('home')}
              className={`border rounded-[11px] px-2.5 h-[28px] text-[11.5px] font-semibold cursor-pointer whitespace-nowrap transition-colors ${
                sideOpen && sideTab === 'home'
                  ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7] hover:border-[#3D4559]'
              }`}
            >
              {tr(lang, 'Home', 'Koti')}
            </button>

            <button
              type="button"
              onClick={toggleMute}
              title={info?.muted ? tr(lang, 'Voice muted — click to unmute', 'Ääni pois — klikkaa päälle') : tr(lang, 'Voice on — click to mute', 'Ääni päällä')}
              className={`w-[30px] h-[28px] rounded-[11px] border flex items-center justify-center cursor-pointer transition-colors ${
                info?.muted
                  ? 'bg-[#2C1218] border-[#FF5A6E]/50 text-[#FF5A6E]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#38BDF8] hover:border-[#38BDF8]/60'
              }`}
            >
              <Icon name={info?.muted ? 'mute' : 'volume'} size={15} />
            </button>

            <button
              type="button"
              onClick={togglePin}
              title={tr(lang, 'Keep window on top', 'Pidä ikkuna päällimmäisenä')}
              className={`border rounded-[11px] px-2.5 h-[28px] text-[11.5px] font-bold cursor-pointer whitespace-nowrap transition-colors ${
                pinned
                  ? 'bg-[#1D2808] border-[#B8FF00]/55 text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7]'
              }`}
            >
              {tr(lang, 'Pin', 'Kiinnitä')}
            </button>

            <button
              type="button"
              onClick={() => toggleCompactPopup(true)}
              title={tr(lang, 'Open floating mini popup', 'Avaa kelluva mini-popup')}
              className="border rounded-[11px] px-2.5 h-[28px] text-[11.5px] font-bold bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#B8FF00] hover:border-[#B8FF00]/55 cursor-pointer whitespace-nowrap transition-colors"
            >
              {tr(lang, 'Popup', 'Popup')}
            </button>

            <button
              type="button"
              onClick={() => openPanel('settings')}
              title={tr(lang, 'Open side Settings panel', 'Avaa asetukset sivupaneeliin')}
              className={`w-[30px] h-[28px] rounded-[11px] border flex items-center justify-center cursor-pointer transition-colors ${
                sideOpen && sideTab === 'settings'
                  ? 'bg-[#1D2808] border-[#B8FF00] text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#B8FF00] hover:border-[#B8FF00]'
              }`}
            >
              <Icon name="settings" size={15} />
            </button>

            <span className="font-mono text-[13px] font-extrabold tracking-wider text-[#F1F3F7] pl-1 tabular-nums">
              {formatClock(clock)}
            </span>
          </div>

          {/* Active Timers (only rendered when timers are running) */}
          {timers.length > 0 && (
            <div className="flex items-center gap-2 flex-wrap">
              {timers.map((t, i) => {
                const left = Math.max(0, t.remaining - Math.floor((clock - t.at) / 1000));
                const isAction = Boolean(t.is_action);
                return (
                  <span
                    key={`t${i}`}
                    className={`inline-flex items-center gap-1.5 rounded-full px-3 h-[28px] text-[11.5px] font-mono font-bold whitespace-nowrap tabular-nums border ${
                      isAction
                        ? 'bg-[#2B2009] border-[#FFB020]/50 text-[#FFB020]'
                        : 'bg-[#1D2808] border-[#B8FF00]/45 text-[#B8FF00]'
                    }`}
                  >
                    <span>{isAction ? '⚡' : '⏱'}</span>
                    <span>
                      {t.label ? `${t.label} ` : ''}
                      {mmss(left)}
                    </span>
                    <button
                      type="button"
                      onClick={() => void cancelTimer(t.label)}
                      title={tr(lang, 'Cancel timer', 'Peruuta ajastin')}
                      className="ml-0.5 w-4 h-4 rounded-full hover:bg-black/30 flex items-center justify-center text-[11px] leading-none cursor-pointer"
                    >
                      ×
                    </button>
                  </span>
                );
              })}
            </div>
          )}
        </header>

        {/* 2. Slim Quick Commands Bar (only shown here when chat has messages; empty chat shows it centered under the Orb!) */}
        {messages.length > 0 && quick.length > 0 && (
          <div className="flex items-center gap-1.5 flex-wrap shrink-0">
            {quick.map((q) => (
              <button
                key={q.id}
                type="button"
                onClick={() => void send(q.cmd)}
                title={q.cmd}
                className={`border rounded-full px-2.5 py-1 text-[11.5px] font-semibold whitespace-nowrap cursor-pointer transition-colors ${
                  QUICK_ACCENT[q.accent] ?? QUICK_ACCENT.neutral
                }`}
              >
                {q.label}
              </button>
            ))}
            <button
              type="button"
              onClick={() => openPanel('settings', 'quick')}
              title={tr(lang, 'Edit Quick Bar shortcuts', 'Muokkaa pikapalkkia')}
              className="bg-[#12141A] border border-[#1E222D] hover:border-[#B8FF00] hover:text-[#B8FF00] hover:bg-[#1D2808] rounded-full px-2.5 py-1 text-[11px] font-semibold text-[#969EAE] cursor-pointer whitespace-nowrap transition-colors"
            >
              {tr(lang, '✎ Edit', '✎ Muokkaa')}
            </button>
          </div>
        )}

        {/* 3. Wide Desktop Chat Stream (with live expandable steps inline below user's message) */}
        <main className="flex-1 min-h-0 flex flex-col select-text">
          <ChatView
            lang={lang}
            messages={messages}
            empty={emptyChatHero}
            footer={
              <InlineSteps
                lang={lang}
                state={state}
                status={status}
                steps={steps}
                busy={busy}
                inChat
                onOpenSidePanel={() => openPanel('steps')}
              />
            }
            scrollKey={`${steps.length}-${busy ? 1 : 0}-${state}`}
            onOpenSavedTrace={() => openPanel('steps')}
            onSpeakMessage={speakMessage}
            onAskAi={askAi}
            onOpenSandboxSide={openSandboxSide}
          />
        </main>

        {/* 5. Stacked Queued Follow-Up Messages above the composer */}
        {queued.length > 0 && (
          <div className="flex flex-col gap-1 shrink-0 orbi-fade-in">
            {queued.map((qText, idx) => (
              <div
                key={`q-${idx}-${qText.slice(0, 12)}`}
                className="flex items-center gap-2 bg-[#12141A] border border-[#2B3140] rounded-[12px] px-3 py-1.5"
              >
                {idx === 0 && (
                  <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#FFB020] bg-[#2B2009] border border-[#FFB020]/35 rounded-full px-2 py-0.5 whitespace-nowrap shrink-0">
                    QUEUED ({queued.length})
                  </span>
                )}
                <span className="flex-1 min-w-0 text-[12.5px] text-[#CFD5E2] truncate">{qText}</span>
                <button
                  type="button"
                  onClick={() => void removeQueued(idx)}
                  title={tr(lang, 'Remove from queue', 'Poista jonosta')}
                  className="w-5 h-5 rounded-full text-[#969EAE] hover:text-[#FF5A6E] hover:bg-[#2C1218] flex items-center justify-center text-[12px] cursor-pointer shrink-0 transition-colors"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        )}

        {/* 6. Tap-a-Word Speech Review Bar (never steals keyboard focus unless Edit is clicked) */}
        {reviewDraft && draft.trim() && (
          <SpeechReviewBar
            lang={lang}
            text={draft}
            alternatives={reviewDraft.alternatives}
            autoFixes={reviewDraft.autoFixes}
            onChangeText={(next) => setDraft(next)}
            onEdit={() => {
              setReviewDraft(null);
              window.setTimeout(() => inputRef.current?.focus(), 0);
            }}
            onSend={() => void send()}
            onDiscard={() => {
              setDraft('');
              setReviewDraft(null);
              void engine.current?.drop_draft();
            }}
          />
        )}

        {/* 7. Unified Composer Card (textarea + bottom toolbar with Model Selector inside!) */}
        <footer className="bg-[#12141A] border border-[#2B3140] focus-within:border-[#B8FF00]/65 rounded-[20px] px-3 pt-2.5 pb-2 flex flex-col gap-1.5 shrink-0 transition-colors">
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
            className="w-full min-h-[36px] max-h-32 resize-none bg-transparent px-1 py-0.5 text-[14px] text-[#F1F3F7] placeholder-[#646C7C] outline-none select-text leading-snug"
          />

          <div className="flex items-center gap-1.5 pt-0.5">
            <button
              type="button"
              onClick={newChat}
              title={tr(lang, 'New chat', 'Uusi keskustelu')}
              className="h-[32px] w-[32px] rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[#F1F3F7] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
            >
              <Icon name="add" size={16} />
            </button>

            <button
              type="button"
              onClick={() => openPanel('chats')}
              title={tr(lang, 'Chat history', 'Keskusteluhistoria')}
              className={`h-[32px] w-[32px] rounded-full border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                sideOpen && sideTab === 'chats'
                  ? 'bg-[#1D2808] border-[#B8FF00] text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[#969EAE]'
              }`}
            >
              <Icon name="history" size={16} />
            </button>

            {/* Model selector inside the composer bar (opens upwards) */}
            <div className="relative min-w-0">
              <button
                type="button"
                onClick={() => setMenuOpen((o) => !o)}
                title={tr(lang, 'Switch AI model', 'Vaihda tekoälymalli')}
                className="h-[32px] px-2.5 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 text-[12px] font-bold text-[#F1F3F7] flex items-center gap-1.5 max-w-[250px] cursor-pointer transition-colors"
              >
                <span className={`text-[8px] shrink-0 ${modelDotColor}`}>●</span>
                <span className="truncate">{info ? info.modelLabel || info.modeName : '…'}</span>
                <span className="text-[10px] text-[#969EAE] shrink-0">▾</span>
              </button>
              {renderModelDropdown(true, 'max-h-[60vh]')}
            </div>

            <div className="flex-1" />

            <button
              type="button"
              title={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')}
              aria-label="mic"
              onMouseDown={() => void engine.current?.talk_start()}
              onMouseUp={() => void engine.current?.talk_stop()}
              onMouseLeave={() => {
                if (listening) void engine.current?.talk_stop();
              }}
              className={`h-[34px] w-[34px] rounded-full border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                listening
                  ? 'bg-[#B8FF00] border-[#B8FF00] text-[#0A0B0E]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00] hover:text-[#B8FF00]'
              }`}
            >
              <Icon name="mic" size={16} />
            </button>

            {busy ? (
              <button
                type="button"
                onClick={() => void engine.current?.stop()}
                aria-label="stop"
                title={tr(lang, 'Stop', 'Pysäytä')}
                className="h-[34px] w-[34px] rounded-full bg-[#2C1218] border border-[#FF5A6E] text-[#FF5A6E] hover:bg-[#3F1922] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
              >
                <Icon name="stop" size={15} />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void send()}
                disabled={!draft.trim()}
                aria-label="send"
                title={tr(lang, 'Send', 'Lähetä')}
                className="h-[34px] w-[34px] rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] active:bg-[#9FE000] disabled:bg-[#191C24] disabled:text-[#646C7C] disabled:border disabled:border-[#2B3140] text-[#0A0B0E] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
              >
                <Icon name="send" size={15} />
              </button>
            )}
          </div>
        </footer>
      </div>

      {/* ==================== RIGHT SLIDING DESKTOP SIDE PANEL ==================== */}
      {engine.current && (
        <DesktopSidePanel
          open={sideOpen}
          tab={sideTab}
          settingsSub={settingsSub}
          sandboxArtifact={sandboxArtifact}
          remoteStatus={remoteStatus}
          onRemoteStatusChange={setRemoteStatus}
          engine={engine.current}
          info={info}
          messages={messages}
          lang={lang}
          muted={!!info?.muted}
          steps={steps}
          quick={quick}
          onSelectTab={(t) => setSideTab(t)}
          onClose={() => setSideOpen(false)}
          onLang={setLang}
          onMute={toggleMute}
          onTalkKey={(name) => setInfo((prev) => (prev ? { ...prev, talkKey: name } : prev))}
          onQuick={setQuick}
          onRunCommand={(cmd) => void send(cmd)}
          onOpenChat={openChat}
          onNewChat={newChat}
        />
      )}

      {/* ==================== PERMISSION CONFIRMATION MODAL ==================== */}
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
