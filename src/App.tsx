import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowUp,
  History,
  Home,
  Mic,
  Plus,
  Settings as SettingsIcon,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-react';
import {
  ORBI_MODELS,
  type ActiveTimer,
  type AssistantMode,
  type ChatMessage,
  type ChatSession,
  type LangCode,
  type OrbiConfig,
  type OrbState,
  type QuickBarItem,
  type SavedTrace,
  type SidePanelTab,
  type SmartLight,
  type StepItem,
  type UsageStats,
} from './types';
import { DEFAULT_QUICK_ITEMS } from './lib/combos';
import { runFastCommand } from './lib/fastCommands';
import { formatMmSs, formatTokens, nowTimeStamp, tr } from './lib/lang';
import { OrbiOrb } from './components/OrbiOrb';
import { QuickBar } from './components/QuickBar';
import { InlineSteps } from './components/InlineSteps';
import { ChatView } from './components/ChatView';
import { SidePanel } from './components/SidePanel';
import { SplashOverlay } from './components/SplashOverlay';

const STORAGE_KEYS = {
  config: 'orbi_web_config_v1',
  quick: 'orbi_web_quick_v1',
  chats: 'orbi_web_chats_v1',
  traces: 'orbi_web_traces_v1',
  lights: 'orbi_web_lights_v1',
  usage: 'orbi_web_usage_v1',
};

const DEFAULT_CONFIG: OrbiConfig = {
  lang: 'en',
  mode: 'gemini-hydrogen',
  look: 'modern',
  reopenLastChat: true,
  popupOnBackground: true,
  popupWhenMinimized: false,
  voiceMuted: false,
  readTypedReplies: false,
  handsFreeVoice: false,
  voiceRate: 1.05,
  voiceNameEn: '',
  voiceNameFi: '',
  wakeWordEnabled: false,
  wakeUseVoiceProfile: true,
  reducedMotion: false,
  drawerDurationMs: 240,
  orbGlowIntensity: 1.0,
  remoteEnabled: true,
  remotePin: '482916',
  usdToEur: 0.87,
  talkKeyLabel: 'Right Ctrl',
  talkKeyCode: 'ControlRight',
  volume: 60,
  mediaPlaying: false,
  mediaTrack: 'Synthwave Focus Mix',
  notes: [],
  wordFixes: [],
};

const DEFAULT_LIGHTS: SmartLight[] = [
  { id: 'desk', name: 'Desk Lamp', room: 'Office', on: true, brightness: 80 },
  { id: 'ceiling', name: 'Ceiling Panel', room: 'Office', on: true, brightness: 65 },
  { id: 'living', name: 'Floor Lamp', room: 'Living Room', on: false, brightness: 45 },
  { id: 'strip', name: 'Monitor Backlight', room: 'Office', on: true, brightness: 90 },
];

function todayKey(): string {
  return new Date().toISOString().slice(0, 10);
}

function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function playChime() {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    [523.25, 659.25, 783.99].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.001, now + i * 0.11);
      gain.gain.exponentialRampToValueAtTime(0.12, now + i * 0.11 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.11 + 0.35);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + i * 0.11);
      osc.stop(now + i * 0.11 + 0.38);
    });
  } catch {
    // Ignore audio context errors in restricted environments
  }
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function App() {
  const [config, setConfig] = useState<OrbiConfig>(() => ({
    ...DEFAULT_CONFIG,
    ...loadJson<Partial<OrbiConfig>>(STORAGE_KEYS.config, {}),
  }));
  const [quickItems, setQuickItems] = useState<QuickBarItem[]>(() =>
    loadJson<QuickBarItem[]>(STORAGE_KEYS.quick, DEFAULT_QUICK_ITEMS)
  );
  const [chats, setChats] = useState<ChatSession[]>(() => loadJson<ChatSession[]>(STORAGE_KEYS.chats, []));
  const [savedTraces, setSavedTraces] = useState<SavedTrace[]>(() =>
    loadJson<SavedTrace[]>(STORAGE_KEYS.traces, [])
  );
  const [lights, setLights] = useState<SmartLight[]>(() =>
    loadJson<SmartLight[]>(STORAGE_KEYS.lights, DEFAULT_LIGHTS)
  );
  const [usage, setUsage] = useState<UsageStats>(() => {
    const loaded = loadJson<UsageStats>(STORAGE_KEYS.usage, {
      date: todayKey(),
      byModel: {},
      localCommands: 0,
    });
    return loaded.date === todayKey()
      ? loaded
      : { date: todayKey(), byModel: {}, localCommands: 0 };
  });

  const [activeChatId, setActiveChatId] = useState<string | null>(() => {
    const cfg = { ...DEFAULT_CONFIG, ...loadJson<Partial<OrbiConfig>>(STORAGE_KEYS.config, {}) };
    if (!cfg.reopenLastChat) return null;
    const saved = loadJson<ChatSession[]>(STORAGE_KEYS.chats, []);
    return saved[0]?.id ?? null;
  });

  const [messages, setMessages] = useState<ChatMessage[]>(() => {
    const cfg = { ...DEFAULT_CONFIG, ...loadJson<Partial<OrbiConfig>>(STORAGE_KEYS.config, {}) };
    if (!cfg.reopenLastChat) return [];
    const saved = loadJson<ChatSession[]>(STORAGE_KEYS.chats, []);
    if (saved[0]?.msgs?.length) {
      return [
        ...saved[0].msgs,
        {
          id: `reopen_${Date.now()}`,
          role: 'note',
          text: tr(
            cfg.lang,
            'Last chat reopened — Orbi remembers it, just keep typing.',
            'Viimeisin keskustelu avattu — Orbi muistaa sen, jatka vain kirjoittamista.'
          ),
          ts: '',
        },
      ];
    }
    return [];
  });

  const [inputText, setInputText] = useState('');
  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [statusSub, setStatusSub] = useState('');
  const [busy, setBusy] = useState(false);
  const [queued, setQueued] = useState<string[]>([]);
  const [compactPopup, setCompactPopup] = useState(false);
  const [popupSaved, setPopupSaved] = useState(false);
  const [copiedPopup, setCopiedPopup] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);
  const [clockText, setClockText] = useState(nowTimeStamp());

  const [liveSteps, setLiveSteps] = useState<StepItem[]>([]);
  const [viewingTrace, setViewingTrace] = useState<SavedTrace | null>(null);

  const [sideOpen, setSideOpen] = useState(false);
  const [sideTab, setSideTab] = useState<SidePanelTab>('usage');
  const [modelMenuOpen, setModelMenuOpen] = useState(false);
  const [capturingKey, setCapturingKey] = useState(false);
  const [timers, setTimers] = useState<ActiveTimer[]>([]);
  const [availableVoices, setAvailableVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [showSplash, setShowSplash] = useState(true);

  const abortRef = useRef<AbortController | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const listeningRef = useRef(false);
  const talkKeyDownRef = useRef(false);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);

  const lang = config.lang;
  const currentModelMeta = useMemo(
    () => ORBI_MODELS.find((m) => m.id === config.mode) || ORBI_MODELS[0],
    [config.mode]
  );

  // Persist to localStorage
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.config, JSON.stringify(config));
  }, [config]);
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.quick, JSON.stringify(quickItems));
  }, [quickItems]);
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.chats, JSON.stringify(chats.slice(0, 50)));
  }, [chats]);
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.traces, JSON.stringify(savedTraces.slice(0, 25)));
  }, [savedTraces]);
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.lights, JSON.stringify(lights));
  }, [lights]);
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.usage, JSON.stringify(usage));
  }, [usage]);

  // Live clock
  useEffect(() => {
    const id = window.setInterval(() => setClockText(nowTimeStamp()), 1000);
    return () => clearInterval(id);
  }, []);

  // Load browser TTS voices
  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const load = () => setAvailableVoices(window.speechSynthesis.getVoices());
    load();
    window.speechSynthesis.addEventListener?.('voiceschanged', load);
    return () => window.speechSynthesis.removeEventListener?.('voiceschanged', load);
  }, []);

  // Close model menu on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setModelMenuOpen(false);
      }
    };
    window.addEventListener('mousedown', handler);
    return () => window.removeEventListener('mousedown', handler);
  }, []);

  // Live timer countdown ticker
  useEffect(() => {
    if (timers.length === 0) return;
    const id = window.setInterval(() => {
      setTimers((prev) => {
        const next: ActiveTimer[] = [];
        for (const tm of prev) {
          if (tm.paused) {
            next.push(tm);
          } else if (tm.remainingSec <= 1) {
            playChime();
            setMessages((ms) => [
              ...ms,
              {
                id: `tdone_${Date.now()}_${tm.id}`,
                role: 'note',
                text: `⏱ ${tr(lang, `Timer finished: ${tm.label}`, `Ajastin valmis: ${tm.label}`)}`,
                ts: nowTimeStamp(),
              },
            ]);
          } else {
            next.push({ ...tm, remainingSec: tm.remainingSec - 1 });
          }
        }
        return next;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [timers.length, lang]);

  // Simulated gentle mic pulse while listening
  useEffect(() => {
    if (orbState !== 'listening') {
      setAudioLevel(0);
      return;
    }
    const id = window.setInterval(() => {
      setAudioLevel(0.25 + Math.random() * 0.55);
    }, 90);
    return () => clearInterval(id);
  }, [orbState]);

  const updateConfig = useCallback((patch: Partial<OrbiConfig>) => {
    setConfig((prev) => ({ ...prev, ...patch }));
  }, []);

  const speakText = useCallback(
    (text: string, targetLang?: LangCode) => {
      if (config.voiceMuted || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
      const clean = text
        .replace(/```[\s\S]*?```/g, ' code block ')
        .replace(/[*_`#[\]()]/g, '')
        .trim()
        .slice(0, 600);
      if (!clean) return;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(clean);
      const useLang = targetLang || config.lang;
      utter.lang = useLang === 'fi' ? 'fi-FI' : 'en-US';
      utter.rate = config.voiceRate;
      const preferredName = useLang === 'fi' ? config.voiceNameFi : config.voiceNameEn;
      if (preferredName) {
        const match = availableVoices.find((v) => v.name === preferredName);
        if (match) utter.voice = match;
      }
      utter.onstart = () => setOrbState('speaking');
      utter.onend = () => setOrbState('idle');
      utter.onerror = () => setOrbState('idle');
      window.speechSynthesis.speak(utter);
    },
    [config.voiceMuted, config.lang, config.voiceRate, config.voiceNameEn, config.voiceNameFi, availableVoices]
  );

  const persistMessagesToChat = useCallback(
    (nextMessages: ChatMessage[], existingId: string | null) => {
      const saveable = nextMessages.filter((m) => m.role === 'user' || m.role === 'jarvis');
      if (saveable.length === 0) return existingId;
      const firstUser = saveable.find((m) => m.role === 'user');
      const titleRaw = firstUser ? firstUser.text.replace(/\s+/g, ' ').trim() : 'Chat';
      const title = titleRaw.length > 42 ? `${titleRaw.slice(0, 42)}…` : titleRaw;
      const id = existingId || `c_${Date.now()}`;
      const started = new Date().toLocaleString(lang === 'fi' ? 'fi-FI' : 'en-US', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      });

      setChats((prev) => {
        const existing = prev.find((c) => c.id === id);
        const session: ChatSession = {
          id,
          started: existing?.started || started,
          title: existing?.title || title,
          msgs: saveable,
        };
        return [session, ...prev.filter((c) => c.id !== id)].slice(0, 50);
      });
      setActiveChatId(id);
      return id;
    },
    [lang]
  );

  const handleAddTimer = useCallback((label: string, seconds: number) => {
    setTimers((prev) => [
      ...prev,
      {
        id: `t_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        label,
        totalSec: seconds,
        remainingSec: seconds,
        paused: false,
      },
    ]);
  }, []);

  const handleControlLights = useCallback(
    (target: string, action: 'on' | 'off' | 'toggle', brightness?: number): string => {
      let summary = '';
      setLights((prev) => {
        const tgt = target.toLowerCase();
        const isAll = tgt === 'all' || tgt === '';
        const anyOn = prev.some((l) => l.on);
        const next = prev.map((l) => {
          const matches = isAll || l.id === tgt || l.name.toLowerCase().includes(tgt) || l.room.toLowerCase().includes(tgt);
          if (!matches) return l;
          const nextOn = action === 'toggle' ? !anyOn : action === 'on';
          const nextBright =
            typeof brightness === 'number'
              ? Math.max(0, Math.min(100, brightness))
              : nextOn
                ? Math.max(20, l.brightness)
                : l.brightness;
          return { ...l, on: nextOn && nextBright > 0, brightness: nextBright };
        });
        const onCount = next.filter((l) => l.on).length;
        summary =
          typeof brightness === 'number'
            ? tr(lang, `Lights set to ${brightness}% (${onCount}/${next.length} on).`, `Valot asetettu ${brightness} % (${onCount}/${next.length} päällä).`)
            : onCount === 0
              ? tr(lang, 'All lights turned off.', 'Kaikki valot sammutettu.')
              : tr(lang, `${onCount}/${next.length} lights on.`, `${onCount}/${next.length} valoa päällä.`);
        return next;
      });
      return summary || tr(lang, 'Lights updated.', 'Valot päivitetty.');
    },
    [lang]
  );

  const handleToggleMedia = useCallback(
    (action: 'play_pause' | 'next' | 'previous' | 'stop'): string => {
      const tracks = ['Synthwave Focus Mix', 'Nordic Lo-Fi Beats', 'Midnight Coding Radio', 'Ambient Deep Work'];
      let reply = '';
      setConfig((prev) => {
        const curIdx = Math.max(0, tracks.indexOf(prev.mediaTrack));
        if (action === 'play_pause') {
          const playing = !prev.mediaPlaying;
          reply = playing
            ? tr(lang, `Playing: ${prev.mediaTrack}.`, `Toistetaan: ${prev.mediaTrack}.`)
            : tr(lang, 'Playback paused.', 'Toisto tauolla.');
          return { ...prev, mediaPlaying: playing };
        }
        if (action === 'stop') {
          reply = tr(lang, 'Playback stopped.', 'Toisto pysäytetty.');
          return { ...prev, mediaPlaying: false };
        }
        const nextIdx = (curIdx + (action === 'next' ? 1 : tracks.length - 1)) % tracks.length;
        const track = tracks[nextIdx];
        reply = tr(lang, `Now playing: ${track}.`, `Nyt soi: ${track}.`);
        return { ...prev, mediaPlaying: true, mediaTrack: track };
      });
      return reply || tr(lang, 'Media command executed.', 'Mediakomento suoritettu.');
    },
    [lang]
  );

  const openPanel = useCallback((tab: SidePanelTab) => {
    setSideTab(tab);
    setSideOpen(true);
  }, []);

  const handleNewChat = useCallback(() => {
    abortRef.current?.abort();
    setBusy(false);
    setOrbState('idle');
    setStatusSub('');
    setActiveChatId(null);
    setMessages([]);
    setLiveSteps([]);
    setViewingTrace(null);
  }, []);

  const handleCancel = useCallback(() => {
    abortRef.current?.abort();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setBusy(false);
    setOrbState('idle');
    setQueued([]);
    setStatusSub(tr(lang, 'Cancelled', 'Peruutettu'));
  }, [lang]);

  // Core prompt submission (fast local engine first -> Gemini SSE server stream)
  const submitPrompt = useCallback(
    async (rawText: string, spoken = false) => {
      const text = rawText.trim();
      if (!text) return;
      if (busy) {
        setQueued((prev) => [...prev, text]);
        setInputText('');
        return;
      }

      if ('speechSynthesis' in window) window.speechSynthesis.cancel();

      const ts = nowTimeStamp();
      const userMsg: ChatMessage = {
        id: `u_${Date.now()}`,
        role: 'user',
        text,
        ts,
      };
      const baseMessages = [...messages, userMsg];
      setMessages(baseMessages);
      setInputText('');
      setViewingTrace(null);
      setLiveSteps([]);

      // 1. Instant local fast-path (<10ms, 0 tokens)
      const collectedFastSteps: StepItem[] = [];
      const fastRes = runFastCommand(text, {
        config,
        lights,
        timers,
        quickItems,
        onSetVolume: (vol) => updateConfig({ volume: vol }),
        onToggleMedia: handleToggleMedia,
        onAddTimer: handleAddTimer,
        onCancelTimers: () => {
          const count = timers.length;
          setTimers([]);
          return count;
        },
        onControlLights: handleControlLights,
        onAddNote: (note) => updateConfig({ notes: [...config.notes, note] }),
        onForgetNote: (query) => {
          const q = query.toLowerCase();
          const filtered = config.notes.filter((n) => !n.toLowerCase().includes(q));
          if (filtered.length === config.notes.length) return false;
          updateConfig({ notes: filtered });
          return true;
        },
        onUiAction: (action) => {
          if (action === 'mute_voice') updateConfig({ voiceMuted: true });
          else if (action === 'unmute_voice') updateConfig({ voiceMuted: false });
          else openPanel(action);
        },
        onStep: (st) => collectedFastSteps.push(st),
      });

      if (fastRes) {
        const traceKey = `tr_${Date.now()}`;
        const totalDur = Number(fastRes.steps.reduce((a, s) => a + s.duration, 0).toFixed(1));
        setLiveSteps(fastRes.steps);
        const trace: SavedTrace = {
          key: traceKey,
          model: 'Orbi Tools',
          ts,
          preview: fastRes.reply.slice(0, 90),
          totalDur,
          savedAt: Date.now(),
          steps: fastRes.steps,
        };
        setSavedTraces((prev) => [trace, ...prev].slice(0, 25));
        setUsage((prev) => ({ ...prev, localCommands: prev.localCommands + 1 }));

        const botMsg: ChatMessage = {
          id: `b_${Date.now()}`,
          role: 'jarvis',
          text: fastRes.reply,
          steps: fastRes.steps,
          model: 'Orbi Tools',
          ts: nowTimeStamp(),
          traceKey,
          stepCount: fastRes.steps.length,
          totalDur,
        };
        const finalMsgs = [...baseMessages, botMsg];
        setMessages(finalMsgs);
        persistMessagesToChat(finalMsgs, activeChatId);
        setStatusSub(tr(lang, 'Instant local command', 'Välitön paikallinen komento'));
        if (spoken || config.readTypedReplies) speakText(fastRes.reply);
        return;
      }

      // 2. If in local-only mode, explain available local commands
      if (config.mode === 'local' || !currentModelMeta.apiModel) {
        const botMsg: ChatMessage = {
          id: `b_${Date.now()}`,
          role: 'jarvis',
          text: tr(
            lang,
            'Orbi Tools (Local) only runs instant local commands (timers, volume, lights, media, math, unit/currency conversions, notes, coin/dice). Switch to **Gemini 4 Hydrogen** in the top model menu for general AI chat.',
            'Orbi Tools (Paikallinen) suorittaa vain pikakomennot (ajastimet, ääni, valot, media, laskin, muistiinpanot). Vaihda **Gemini 4 Hydrogen** -malliin ylävalikosta yleiseen tekoälykeskusteluun.'
          ),
          model: 'Orbi Tools',
          ts: nowTimeStamp(),
        };
        const finalMsgs = [...baseMessages, botMsg];
        setMessages(finalMsgs);
        persistMessagesToChat(finalMsgs, activeChatId);
        return;
      }

      // 3. Real server-side Gemini SSE streaming call
      setBusy(true);
      setOrbState('thinking');
      setStatusSub(`${tr(lang, 'Querying', 'Kysytään')} ${currentModelMeta.label}…`);

      const controller = new AbortController();
      abortRef.current = controller;

      const assistantMsgId = `g_${Date.now()}`;
      const streamSteps: StepItem[] = [];
      let streamedText = '';

      setMessages([
        ...baseMessages,
        {
          id: assistantMsgId,
          role: 'jarvis',
          text: '…',
          model: currentModelMeta.label,
          ts: nowTimeStamp(),
        },
      ]);

      try {
        const history = baseMessages
          .filter((m) => m.role === 'user' || m.role === 'jarvis')
          .slice(0, -1)
          .slice(-14)
          .map((m) => ({
            role: m.role === 'user' ? ('user' as const) : ('model' as const),
            text: m.text,
          }));

        const contextSummary = `Volume ${config.volume}%, ${lights.filter((l) => l.on).length}/${lights.length} lights on, ${timers.length} active timer(s), ${config.notes.length} saved note(s).`;

        const resp = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify({
            message: text,
            history,
            model: currentModelMeta.apiModel,
            lang,
            spoken,
            contextSummary,
          }),
        });

        if (!resp.ok) {
          const errBody = await resp.json().catch(() => ({ error: `HTTP ${resp.status}` }));
          throw new Error(errBody.error || `Request failed (${resp.status})`);
        }

        const reader = resp.body?.getReader();
        if (!reader) throw new Error('Streaming response body unavailable');

        const decoder = new TextDecoder();
        let buffer = '';

        const upsertStep = (st: StepItem) => {
          const idx = streamSteps.findIndex((x) => x.id === st.id);
          if (idx >= 0) streamSteps[idx] = { ...streamSteps[idx], ...st };
          else streamSteps.push(st);
          setLiveSteps([...streamSteps]);
          if (st.status === 'running') setStatusSub(st.desc);
        };

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split('\n\n');
          buffer = frames.pop() || '';

          for (const frame of frames) {
            const evMatch = frame.match(/^event:\s*(.+)$/m);
            const dataMatch = frame.match(/^data:\s*(.+)$/m);
            if (!evMatch || !dataMatch) continue;
            const eventName = evMatch[1].trim();
            const payload = JSON.parse(dataMatch[1]);

            if (eventName === 'step') {
              upsertStep({
                id: payload.id || `st_${Date.now()}`,
                desc: payload.desc || 'Step',
                cmd: payload.cmd || '',
                status: payload.status || 'running',
                duration: Number(payload.duration || 0),
                startedAt: Date.now(),
              });
            } else if (eventName === 'tool') {
              const tName = String(payload.name || '');
              const args = payload.args || {};
              const stepId = `tool_${Date.now()}_${tName}`;
              if (tName === 'set_timer' && Number(args.seconds) > 0) {
                handleAddTimer(String(args.label || 'Timer'), Number(args.seconds));
              } else if (tName === 'control_lights') {
                const act = args.action === 'off' ? 'off' : args.action === 'toggle' ? 'toggle' : 'on';
                handleControlLights(
                  String(args.target || 'all'),
                  act,
                  typeof args.brightness === 'number' ? args.brightness : undefined
                );
              } else if (tName === 'set_volume' && typeof args.level === 'number') {
                updateConfig({ volume: Math.max(0, Math.min(100, args.level)) });
              } else if (tName === 'remember_note' && args.note) {
                updateConfig({ notes: [...config.notes, String(args.note)] });
              }
              upsertStep({
                id: stepId,
                desc: `Tool: ${tName}`,
                cmd: `${tName}(${JSON.stringify(args)})`,
                status: 'done',
                duration: 0.1,
                startedAt: Date.now(),
              });
            } else if (eventName === 'delta') {
              streamedText += String(payload.text || '');
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantMsgId ? { ...m, text: streamedText } : m))
              );
            } else if (eventName === 'done') {
              const finalText = String(payload.text || streamedText || '');
              const traceKey = streamSteps.length > 0 ? `tr_${Date.now()}` : undefined;
              const totalDur = Number(streamSteps.reduce((a, s) => a + (s.duration || 0), 0).toFixed(1));
              if (traceKey && streamSteps.length > 0) {
                const trace: SavedTrace = {
                  key: traceKey,
                  model: currentModelMeta.label,
                  ts: nowTimeStamp(),
                  preview: finalText.slice(0, 90),
                  totalDur,
                  savedAt: Date.now(),
                  steps: [...streamSteps],
                };
                setSavedTraces((prev) => [trace, ...prev].slice(0, 25));
              }

              const modelKey = String(payload.model || currentModelMeta.apiModel);
              const inTok = Number(payload.inputTokens || 0);
              const outTok = Number(payload.outputTokens || 0);
              setUsage((prev) => {
                const cur = prev.byModel[modelKey] || { requests: 0, inputTokens: 0, outputTokens: 0 };
                return {
                  ...prev,
                  byModel: {
                    ...prev.byModel,
                    [modelKey]: {
                      requests: cur.requests + 1,
                      inputTokens: cur.inputTokens + inTok,
                      outputTokens: cur.outputTokens + outTok,
                    },
                  },
                };
              });

              const finalMsg: ChatMessage = {
                id: assistantMsgId,
                role: 'jarvis',
                text: finalText,
                steps: streamSteps,
                model: currentModelMeta.label,
                ts: nowTimeStamp(),
                traceKey,
                stepCount: streamSteps.length,
                totalDur,
              };
              const completedList = [...baseMessages, finalMsg];
              setMessages(completedList);
              persistMessagesToChat(completedList, activeChatId);
              if (spoken || config.readTypedReplies) speakText(finalText);
            } else if (eventName === 'error') {
              throw new Error(String(payload.error || 'Gemini API error'));
            }
          }
        }
        setOrbState('idle');
        setStatusSub('');
      } catch (err: unknown) {
        if ((err as Error)?.name === 'AbortError') {
          setMessages((prev) => prev.filter((m) => m.id !== assistantMsgId || m.text !== '…'));
        } else {
          const msg = err instanceof Error ? err.message : String(err);
          setOrbState('error');
          setStatusSub(msg.slice(0, 72));
          setMessages((prev) => [
            ...prev.filter((m) => m.id !== assistantMsgId),
            {
              id: `err_${Date.now()}`,
              role: 'warn',
              text: `⚠ ${msg}`,
              ts: nowTimeStamp(),
            },
          ]);
          setTimeout(() => setOrbState('idle'), 3000);
        }
      } finally {
        setBusy(false);
        abortRef.current = null;
      }
    },
    [
      busy,
      messages,
      config,
      lights,
      timers,
      quickItems,
      currentModelMeta,
      lang,
      activeChatId,
      updateConfig,
      handleToggleMedia,
      handleAddTimer,
      handleControlLights,
      openPanel,
      persistMessagesToChat,
      speakText,
    ]
  );

  // Auto-drain queued follow-up messages when Orbi finishes
  useEffect(() => {
    if (!busy && queued.length > 0) {
      const [nextText, ...rest] = queued;
      setQueued(rest);
      void submitPrompt(nextText, false);
    }
  }, [busy, queued, submitPrompt]);

  // Sync state with server Remote API (every 3s while remoteEnabled)
  useEffect(() => {
    if (!config.remoteEnabled) return;
    const sync = async () => {
      try {
        const res = await fetch('/api/remote/sync', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            busy,
            model_label: currentModelMeta.label,
            messages: messages.slice(-20).map((m) => ({ role: m.role, text: m.text, model: m.model })),
            steps: liveSteps.map((s) => ({ desc: s.desc, status: s.status })),
            pin: config.remotePin,
          }),
        });
        const data = await res.json().catch(() => null);
        if (data?.queued?.length && !busy) {
          submitPrompt(data.queued[0], false);
        }
      } catch {
        // Ignore transient sync failures
      }
    };
    const id = window.setInterval(sync, 3000);
    return () => clearInterval(id);
  }, [config.remoteEnabled, config.remotePin, busy, currentModelMeta.label, messages, liveSteps, submitPrompt]);

  // Apply learned word fixes to speech transcripts
  const applyWordFixes = useCallback(
    (transcript: string): string => {
      let out = transcript;
      for (const wf of config.wordFixes) {
        if (!wf.heard) continue;
        const escaped = wf.heard.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        out = out.replace(new RegExp(`\\b${escaped}\\b`, 'gi'), wf.replacement);
      }
      return out;
    },
    [config.wordFixes]
  );

  // Push-to-talk Web Speech Recognition
  const startListening = useCallback(() => {
    if (listeningRef.current || busy) return;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    const SR = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SR) {
      setMessages((prev) => [
        ...prev,
        {
          id: `nosr_${Date.now()}`,
          role: 'note',
          text: tr(
            lang,
            'Browser speech recognition is unavailable here — type in the box below.',
            'Selaimen puheentunnistus ei ole käytettävissä — kirjoita alla olevaan kenttään.'
          ),
          ts: nowTimeStamp(),
        },
      ]);
      return;
    }

    try {
      const rec = new SR();
      rec.lang = lang === 'fi' ? 'fi-FI' : 'en-US';
      rec.interimResults = true;
      rec.continuous = false;
      let latestTranscript = '';

      rec.onresult = (e) => {
        let joined = '';
        for (let i = 0; i < e.results.length; i++) {
          joined += e.results[i][0].transcript;
        }
        latestTranscript = applyWordFixes(joined.trim());
        setStatusSub(latestTranscript || tr(lang, 'Listening…', 'Kuuntelen…'));
      };

      rec.onerror = () => {
        listeningRef.current = false;
        setOrbState('idle');
        setStatusSub('');
      };

      rec.onend = () => {
        listeningRef.current = false;
        setOrbState('idle');
        if (latestTranscript) {
          if (config.handsFreeVoice) {
            submitPrompt(latestTranscript, true);
          } else {
            setInputText((prev) => (prev ? `${prev} ${latestTranscript}` : latestTranscript));
            setStatusSub(tr(lang, 'Review draft & press Enter to send', 'Tarkista teksti ja lähetä Enterillä'));
            inputRef.current?.focus();
          }
        } else {
          setStatusSub('');
        }
      };

      recRef.current = rec;
      listeningRef.current = true;
      setOrbState('listening');
      setStatusSub(tr(lang, 'Listening…', 'Kuuntelen…'));
      rec.start();
    } catch {
      listeningRef.current = false;
      setOrbState('idle');
    }
  }, [busy, lang, config.handsFreeVoice, applyWordFixes, submitPrompt]);

  const stopListening = useCallback(() => {
    if (!listeningRef.current) return;
    try {
      recRef.current?.stop();
    } catch {
      listeningRef.current = false;
      setOrbState('idle');
    }
  }, []);

  // Global keyboard shortcuts (Esc closes side panel / cancels task; Talk Key hold-to-talk)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (capturingKey) {
        e.preventDefault();
        if (e.key !== 'Escape') {
          const pretty = e.code
            .replace('ControlRight', 'Right Ctrl')
            .replace('ControlLeft', 'Left Ctrl')
            .replace('AltRight', 'Right Alt')
            .replace('Key', '');
          updateConfig({ talkKeyCode: e.code, talkKeyLabel: pretty });
        }
        setCapturingKey(false);
        return;
      }

      if (e.key === 'Escape') {
        if (busy) {
          handleCancel();
        } else if (sideOpen) {
          setSideOpen(false);
        }
        return;
      }

      if (e.code === config.talkKeyCode && !e.repeat && !talkKeyDownRef.current) {
        const tag = (e.target as HTMLElement)?.tagName;
        if (tag === 'INPUT' || tag === 'TEXTAREA') return;
        talkKeyDownRef.current = true;
        startListening();
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === config.talkKeyCode && talkKeyDownRef.current) {
        talkKeyDownRef.current = false;
        stopListening();
      }
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
    };
  }, [capturingKey, busy, sideOpen, config.talkKeyCode, updateConfig, handleCancel, startListening, stopListening]);

  // Usage chip readout
  const totalTokensToday = useMemo(() => {
    return Object.values(usage.byModel).reduce((acc, s) => acc + s.inputTokens + s.outputTokens, 0);
  }, [usage]);

  const heroTitleText =
    orbState === 'listening'
      ? tr(lang, 'Listening', 'Kuuntelen')
      : orbState === 'thinking'
        ? tr(lang, 'Thinking', 'Ajattelen')
        : orbState === 'speaking'
          ? tr(lang, 'Speaking', 'Puhun')
          : orbState === 'error'
            ? tr(lang, 'Error', 'Virhe')
            : tr(lang, 'Ready', 'Valmis');

  const heroTitleColor =
    orbState === 'thinking'
      ? 'text-[#FFB020]'
      : orbState === 'speaking'
        ? 'text-[#38BDF8]'
        : orbState === 'error'
          ? 'text-[#FF5A6E]'
          : 'text-[#F1F3F7]';

  const activeTimer = timers[0];
  const hasConversation = useMemo(
    () => messages.some((m) => m.role === 'user' || m.role === 'jarvis'),
    [messages]
  );

  const modelDotColor =
    config.mode === 'local'
      ? 'text-[#B8FF00]'
      : config.mode === 'gemini-lite'
        ? 'text-[#38BDF8]'
        : 'text-[#FFB020]';

  return (
    <div
      className={`h-screen w-screen overflow-hidden flex bg-[#0A0B0E] text-[#F1F3F7] ${
        config.reducedMotion ? 'reduced-motion' : ''
      }`}
    >
      {showSplash && (
        <SplashOverlay
          lang={lang}
          reducedMotion={config.reducedMotion}
          onDone={() => setShowSplash(false)}
        />
      )}
      {/* Main Android Tactile Nocturne Column */}
      <div className="flex-1 min-w-0 h-full flex flex-col">
        {/* 1. Clean 2-Row Obsidian Top Header (Android TopAppBar) */}
        <header className="bg-[#0A0B0E] border-b border-[#1E222D] px-4 pt-3 pb-2.5 flex flex-col gap-2 shrink-0">
          {/* Row 1: Live 28px Mini Orb + ORBI + Language Pill + Compact Actions */}
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-2">
              <OrbiOrb
                state={orbState}
                size={28}
                audioLevel={audioLevel}
                reducedMotion={config.reducedMotion}
                glowIntensity={config.orbGlowIntensity}
                tooltip={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')}
                onPress={startListening}
                onRelease={stopListening}
              />
              <span className="text-[15px] font-extrabold tracking-[1.6px] text-[#F1F3F7]">ORBI</span>
              <button
                type="button"
                onClick={() => openPanel('settings')}
                title={tr(lang, 'Open Settings', 'Avaa asetukset')}
                className="text-[10px] font-extrabold tracking-wider text-[#B8FF00] bg-[#1D2808] border border-[#B8FF00]/40 hover:border-[#B8FF00] rounded-[7px] px-1.5 py-0.5 cursor-pointer transition-colors"
              >
                DEV
              </button>
              <button
                type="button"
                onClick={() => openPanel('usage')}
                title={`${formatTokens(totalTokensToday)} tok · ${usage.localCommands} ${tr(lang, 'local', 'paik.')}`}
                className={`border rounded-[11px] px-2.5 h-[28px] text-[11px] font-semibold cursor-pointer whitespace-nowrap transition-colors ${
                  sideOpen && sideTab === 'usage'
                    ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
                    : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#F1F3F7] hover:border-[#3D4559]'
                }`}
              >
                {tr(lang, 'Usage', 'Käyttö')}
              </button>
            </div>

            <div className="flex-1 min-w-[8px]" />

            {/* Android Lime Language Pill */}
            <button
              type="button"
              onClick={() => updateConfig({ lang: lang === 'en' ? 'fi' : 'en' })}
              title={tr(lang, 'Switch language (EN / FI)', 'Vaihda kieli (EN / FI)')}
              className="bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] rounded-[12px] px-2.5 h-[28px] text-[11px] font-extrabold text-[#B8FF00] cursor-pointer transition-colors"
            >
              {lang.toUpperCase()}
            </button>

            <button
              type="button"
              onClick={() => openPanel('home')}
              title={tr(lang, 'Smart Home', 'Älykoti')}
              className={`border rounded-[12px] px-2.5 h-[28px] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer transition-colors ${
                sideOpen && sideTab === 'home'
                  ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:border-[#3D4559] hover:text-[#F1F3F7]'
              }`}
            >
              <Home className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">{tr(lang, 'Home', 'Koti')}</span>
            </button>

            <button
              type="button"
              onClick={() => updateConfig({ voiceMuted: !config.voiceMuted })}
              title={config.voiceMuted ? tr(lang, 'Unmute voice', 'Poista mykistys') : tr(lang, 'Mute voice', 'Mykistä ääni')}
              className={`w-[30px] h-[28px] rounded-[12px] border flex items-center justify-center cursor-pointer transition-colors ${
                config.voiceMuted
                  ? 'bg-[#191C24] border-[#2B3140] text-[#646C7C]'
                  : 'bg-[#1D2808] border-[#B8FF00]/45 text-[#B8FF00]'
              }`}
            >
              {config.voiceMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
            </button>

            <button
              type="button"
              onClick={() => setCompactPopup((v) => !v)}
              title={tr(lang, 'Open floating mini popup', 'Avaa kelluva mini-popup')}
              className="border rounded-[11px] px-2.5 h-[28px] text-[11px] font-bold bg-[#191C24] border-[#2B3140] text-[#969EAE] hover:text-[#B8FF00] hover:border-[#B8FF00]/55 cursor-pointer whitespace-nowrap transition-colors"
            >
              {tr(lang, 'Popup', 'Popup')}
            </button>

            <button
              type="button"
              onClick={() => openPanel('settings')}
              title={tr(lang, 'Settings', 'Asetukset')}
              className={`w-[30px] h-[28px] rounded-[12px] border flex items-center justify-center cursor-pointer transition-colors ${
                sideOpen && sideTab === 'settings'
                  ? 'bg-[#1D2808] border-[#B8FF00] text-[#B8FF00]'
                  : 'bg-[#191C24] border-[#2B3140] hover:border-[#B8FF00] text-[#B8FF00]'
              }`}
            >
              <SettingsIcon className="w-3.5 h-3.5" />
            </button>

            <span className="font-mono text-[11px] font-semibold text-[#646C7C] pl-0.5 tabular-nums hidden sm:inline">
              {clockText}
            </span>
          </div>

          {/* Active Timers (only shown when running) */}
          {timers.length > 0 && (
            <div className="flex items-center gap-2 flex-wrap">
              {timers.map((tm) => (
                <span
                  key={tm.id}
                  className="inline-flex items-center gap-1.5 bg-[#1D2808] border border-[#B8FF00]/45 text-[#B8FF00] rounded-full px-3 h-[28px] text-[11px] font-mono font-bold whitespace-nowrap tabular-nums"
                >
                  <span>⏱ {tm.label ? `${tm.label} ` : ''}{formatMmSs(tm.remainingSec)}</span>
                  <button
                    type="button"
                    onClick={() => setTimers((prev) => prev.filter((x) => x.id !== tm.id))}
                    title={tr(lang, 'Cancel timer', 'Peruuta ajastin')}
                    className="ml-0.5 w-4 h-4 rounded-full hover:bg-black/30 flex items-center justify-center text-[11px] leading-none cursor-pointer"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          )}
        </header>

        {/* 2. Main Body — Clean Android Empty-Chat Orb vs Full-Height Active Chat Stream */}
        <div className="flex-1 min-h-0 flex flex-col px-3 sm:px-4 pt-2.5 pb-2 gap-2">
          {!hasConversation ? (
            /* Android EmptyChatHero: Centered Luminous 112px Orb + Greeting + Instant Chips */
            <div className="flex-1 min-h-0 overflow-y-auto flex flex-col items-center justify-center text-center px-4 py-6 gap-4">
              <OrbiOrb
                state={orbState}
                size={112}
                audioLevel={audioLevel}
                reducedMotion={config.reducedMotion}
                glowIntensity={config.orbGlowIntensity}
                tooltip={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')}
                onPress={startListening}
                onRelease={stopListening}
              />

              <div className="flex flex-col items-center gap-1.5 max-w-md">
                <h1 className={`font-display text-[22px] font-bold tracking-tight ${heroTitleColor}`}>
                  {orbState === 'idle'
                    ? tr(lang, 'Ready when you are.', 'Valmis kun sinä olet.')
                    : heroTitleText}
                </h1>
                <p className="text-[13px] text-[#969EAE] leading-relaxed">
                  {statusSub ||
                    tr(
                      lang,
                      `Hold the orb, ${config.talkKeyLabel}, or the mic to talk.`,
                      `Pidä Orbia, ${config.talkKeyLabel}-näppäintä tai mikrofonia pohjassa.`
                    )}
                </p>
              </div>

              <div className="pt-2 flex flex-col items-center gap-2 w-full">
                <div className="font-display text-[10px] font-bold uppercase tracking-[1.1px] text-[#646C7C]">
                  {tr(lang, 'INSTANT COMMANDS (NO KEY NEEDED)', 'PIKAKOMENNOT (TOIMII PAIKALLISESTI)')}
                </div>
                <QuickBar
                  lang={lang}
                  items={quickItems}
                  timers={timers}
                  centered
                  onRunCommand={(cmd) => submitPrompt(cmd, false)}
                  onSaveItems={setQuickItems}
                  onToggleTimerPause={(id) =>
                    setTimers((prev) => prev.map((tm) => (tm.id === id ? { ...tm, paused: !tm.paused } : tm)))
                  }
                  onAddTimerSeconds={(id, sec) =>
                    setTimers((prev) =>
                      prev.map((tm) => (tm.id === id ? { ...tm, remainingSec: tm.remainingSec + sec } : tm))
                    )
                  }
                  onRemoveTimer={(id) => setTimers((prev) => prev.filter((tm) => tm.id !== id))}
                />
              </div>
            </div>
          ) : (
            /* Active Chat Layout: Slim Quick Bar + Seamless Chat Stream */
            <>
              <QuickBar
                lang={lang}
                items={quickItems}
                timers={timers}
                onRunCommand={(cmd) => submitPrompt(cmd, false)}
                onSaveItems={setQuickItems}
                onToggleTimerPause={(id) =>
                  setTimers((prev) => prev.map((tm) => (tm.id === id ? { ...tm, paused: !tm.paused } : tm)))
                }
                onAddTimerSeconds={(id, sec) =>
                  setTimers((prev) =>
                    prev.map((tm) => (tm.id === id ? { ...tm, remainingSec: tm.remainingSec + sec } : tm))
                  )
                }
                onRemoveTimer={(id) => setTimers((prev) => prev.filter((tm) => tm.id !== id))}
              />

              <ChatView
                lang={lang}
                messages={messages}
                onOpenSavedTrace={(traceKey) => {
                  const found = savedTraces.find((t) => t.key === traceKey) || null;
                  if (found) {
                    setViewingTrace(found);
                    openPanel('steps');
                  }
                }}
                onSpeakMessage={(text) => speakText(text, lang)}
              />
            </>
          )}

          {/* Centered Floating Live Steps Pill right above composer */}
          <InlineSteps
            lang={lang}
            state={orbState}
            status={statusSub}
            steps={liveSteps}
            busy={busy}
            onOpenSidePanel={() => {
              setViewingTrace(null);
              openPanel('steps');
            }}
          />

          {/* Stacked Queued Follow-Up Messages above composer */}
          {queued.length > 0 && (
            <div className="flex flex-col gap-1 shrink-0 orbi-fade-in">
              {queued.map((qText, idx) => (
                <div
                  key={`pq-${idx}-${qText.slice(0, 12)}`}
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
                    onClick={() => setQueued((prev) => prev.filter((_, i) => i !== idx))}
                    title={tr(lang, 'Remove from queue', 'Poista jonosta')}
                    className="w-5 h-5 rounded-full text-[#969EAE] hover:text-[#FF5A6E] hover:bg-[#2C1218] flex items-center justify-center text-[12px] cursor-pointer shrink-0 transition-colors"
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 3. Unified Composer Card (textarea + bottom toolbar with Model Selector inside) */}
        <div className="px-3 sm:px-4 pb-3 pt-1 shrink-0">
          <footer className="bg-[#12141A] border border-[#2B3140] focus-within:border-[#B8FF00]/65 rounded-[20px] px-3 pt-2.5 pb-2 flex flex-col gap-1.5 transition-colors">
            <textarea
              ref={inputRef}
              rows={1}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  submitPrompt(inputText, false);
                }
              }}
              placeholder={
                busy
                  ? tr(lang, 'Queue next message…', 'Jonota seuraava viesti…')
                  : tr(lang, 'Message Orbi…', 'Viesti Orbille…')
              }
              className="w-full min-h-[36px] max-h-32 resize-none bg-transparent px-1 py-0.5 text-[14px] text-[#F1F3F7] placeholder-[#646C7C] outline-none leading-snug"
            />

            <div className="flex items-center gap-1.5 pt-0.5">
              <button
                type="button"
                onClick={handleNewChat}
                title={tr(lang, 'New chat', 'Uusi chat')}
                className="h-[32px] w-[32px] rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[#F1F3F7] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
              >
                <Plus className="w-4 h-4" />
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
                <History className="w-4 h-4" />
              </button>

              {/* Model selector inside the composer bar (opens upwards) */}
              <div className="relative min-w-0" ref={menuRef}>
                <button
                  type="button"
                  onClick={() => setModelMenuOpen((v) => !v)}
                  title={tr(lang, 'Switch AI model', 'Vaihda tekoälymalli')}
                  className="h-[32px] px-2.5 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 text-[12px] font-bold text-[#F1F3F7] flex items-center gap-1.5 max-w-[250px] cursor-pointer transition-colors"
                >
                  <span className={`text-[8px] shrink-0 ${modelDotColor}`}>●</span>
                  <span className="truncate">{currentModelMeta.shortLabel}</span>
                  <span className="text-[10px] text-[#969EAE] shrink-0">▾</span>
                </button>

                {modelMenuOpen && (
                  <div className="absolute left-0 bottom-full mb-1.5 w-[280px] bg-[#12141A] border border-[#2B3140] rounded-[16px] p-1.5 shadow-2xl z-40 orbi-fade-in">
                    <div className="px-2.5 py-1 text-[10px] font-bold tracking-wider text-[#646C7C]">
                      {tr(lang, 'GOOGLE GEMINI (LIVE API)', 'GOOGLE GEMINI (LIVE API)')}
                    </div>
                    {ORBI_MODELS.filter((m) => m.group === 'gemini').map((m) => {
                      const sel = config.mode === m.id;
                      return (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => {
                            updateConfig({ mode: m.id });
                            setModelMenuOpen(false);
                          }}
                          className="w-full text-left px-2.5 py-1.5 rounded-[10px] hover:bg-[#191C24] flex items-center gap-2 text-[12px] cursor-pointer"
                        >
                          <span className={`w-3 text-[10px] ${sel ? 'text-[#B8FF00]' : 'text-transparent'}`}>●</span>
                          <span className={sel ? 'text-[#B8FF00] font-bold' : 'text-[#F1F3F7]'}>{m.label}</span>
                        </button>
                      );
                    })}
                    <div className="my-1 border-t border-[#1E222D]" />
                    <div className="px-2.5 py-1 text-[10px] font-bold tracking-wider text-[#646C7C]">
                      {tr(lang, 'ORBI TOOLS (BUILT-IN, NO AI)', 'ORBI TOOLS (PAIKALLINEN)')}
                    </div>
                    {ORBI_MODELS.filter((m) => m.group === 'local').map((m) => {
                      const sel = config.mode === m.id;
                      return (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => {
                            updateConfig({ mode: m.id });
                            setModelMenuOpen(false);
                          }}
                          className="w-full text-left px-2.5 py-1.5 rounded-[10px] hover:bg-[#191C24] flex items-center gap-2 text-[12px] cursor-pointer"
                        >
                          <span className={`w-3 text-[10px] ${sel ? 'text-[#B8FF00]' : 'text-transparent'}`}>●</span>
                          <span className={sel ? 'text-[#B8FF00] font-bold' : 'text-[#F1F3F7]'}>{m.label}</span>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="flex-1" />

              <button
                type="button"
                onClick={() => (orbState === 'listening' ? stopListening() : startListening())}
                title={tr(lang, 'Tap or hold to speak', 'Klikkaa puhuaksesi')}
                className={`h-[34px] w-[34px] rounded-full border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                  orbState === 'listening'
                    ? 'bg-[#B8FF00] border-[#B8FF00] text-[#0A0B0E]'
                    : 'bg-[#191C24] border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00] hover:text-[#B8FF00]'
                }`}
              >
                <Mic className="w-4 h-4" />
              </button>

              {busy ? (
                <button
                  type="button"
                  onClick={handleCancel}
                  title={tr(lang, 'Stop', 'Pysäytä')}
                  className="h-[34px] w-[34px] rounded-full bg-[#2C1218] border border-[#FF5A6E] text-[#FF5A6E] hover:bg-[#3F1922] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
                >
                  <Square className="w-3.5 h-3.5 fill-current" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => submitPrompt(inputText, false)}
                  disabled={!inputText.trim()}
                  title={tr(lang, 'Send', 'Lähetä')}
                  className="h-[34px] w-[34px] rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] active:bg-[#9FE000] disabled:bg-[#191C24] disabled:text-[#646C7C] disabled:border disabled:border-[#2B3140] text-[#0A0B0E] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
                >
                  <ArrowUp className="w-4 h-4 stroke-[2.5]" />
                </button>
              )}
            </div>
          </footer>
        </div>
      </div>

      {/* Right Sliding Studio Side Panel */}
      <SidePanel
        open={sideOpen}
        activeTab={sideTab}
        config={config}
        usage={usage}
        messages={messages}
        liveSteps={liveSteps}
        savedTraces={savedTraces}
        viewingTrace={viewingTrace}
        chats={chats}
        activeChatId={activeChatId}
        lights={lights}
        availableVoices={availableVoices}
        capturingKey={capturingKey}
        onToggleCaptureKey={() => setCapturingKey((v) => !v)}
        onClose={() => setSideOpen(false)}
        onSelectTab={(tab) => {
          setSideTab(tab);
          if (tab === 'steps' && !viewingTrace) {
            setViewingTrace(null);
          }
        }}
        onSelectMode={(mode: AssistantMode) => {
          updateConfig({ mode });
          const meta = ORBI_MODELS.find((m) => m.id === mode);
          if (meta) {
            setMessages((prev) => [
              ...prev,
              {
                id: `mode_${Date.now()}`,
                role: 'note',
                text: tr(lang, `Now using ${meta.label}.`, `Nyt käytössä ${meta.label}.`),
                ts: '',
              },
            ]);
          }
        }}
        onResetUsage={() =>
          setUsage({
            date: todayKey(),
            byModel: {},
            localCommands: 0,
          })
        }
        onSelectTrace={setViewingTrace}
        onOpenChat={(id) => {
          const found = chats.find((c) => c.id === id);
          if (!found) return;
          setActiveChatId(found.id);
          setMessages([
            ...found.msgs,
            {
              id: `open_${Date.now()}`,
              role: 'note',
              text: tr(
                lang,
                'Old chat reopened — Orbi remembers it, just keep typing.',
                'Vanha keskustelu avattu — Orbi muistaa sen, jatka vain kirjoittamista.'
              ),
              ts: '',
            },
          ]);
        }}
        onDeleteChat={(id) => {
          setChats((prev) => prev.filter((c) => c.id !== id));
          if (activeChatId === id) {
            setActiveChatId(null);
            setMessages([]);
          }
        }}
        onNewChat={handleNewChat}
        onControlLights={handleControlLights}
        onUpdateConfig={updateConfig}
        onTestVoice={(targetLang) =>
          speakText(
            targetLang === 'fi'
              ? 'Hei, olen Orbi. Puhe toimii normaalisti.'
              : 'Hi, this is Orbi. Voice output is working.',
            targetLang
          )
        }
        onRegeneratePin={() => {
          const pin = String(Math.floor(100000 + Math.random() * 900000));
          updateConfig({ remotePin: pin });
        }}
      />

      {/* Android-style Floating Quick Popup / Compact Mode */}
      {compactPopup && (
        <div
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px] flex items-end justify-end p-5"
          onClick={() => setCompactPopup(false)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className={`w-full max-w-[460px] max-h-[540px] flex flex-col bg-[#0A0B0E] border rounded-[12px] shadow-2xl orbi-fade-in transition-colors ${
              orbState === 'thinking'
                ? 'border-[#D99416]'
                : orbState === 'speaking'
                  ? 'border-[#38BDF8]'
                  : orbState === 'error'
                    ? 'border-[#E14B5F]'
                    : orbState === 'listening'
                      ? 'border-[#84CC16]'
                      : 'border-[#2B3140]'
            }`}
          >
            <div className="flex-1 min-h-0 flex flex-col px-3 py-2.5 gap-2">
              <div className="flex items-center gap-1.5 shrink-0">
                <div className="flex items-center gap-2 min-w-0">
                  <OrbiOrb
                    state={orbState}
                    size={24}
                    audioLevel={audioLevel}
                    reducedMotion={config.reducedMotion}
                    glowIntensity={config.orbGlowIntensity}
                    tooltip={tr(lang, 'Hold to talk', 'Pidä pohjassa ja puhu')}
                    onPress={startListening}
                    onRelease={stopListening}
                  />
                  <span className={`text-[13.5px] font-extrabold tracking-tight truncate ${heroTitleColor}`}>
                    {heroTitleText}
                  </span>
                </div>

                <div className="flex-1 min-w-[6px]" />

                <button
                  type="button"
                  onClick={() => updateConfig({ voiceMuted: !config.voiceMuted })}
                  className={`w-[30px] h-[28px] rounded-[11px] border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                    config.voiceMuted
                      ? 'bg-[#2C1218] border-[#FF5A6E]/50 text-[#FF5A6E]'
                      : 'bg-[#191C24] border-[#2B3140] text-[#38BDF8] hover:border-[#38BDF8]/60'
                  }`}
                >
                  {config.voiceMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() => setCompactPopup(false)}
                  className="h-[28px] px-2.5 rounded-[11px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/55 hover:text-[#B8FF00] text-[11.5px] font-bold text-[#969EAE] cursor-pointer whitespace-nowrap shrink-0 transition-colors"
                >
                  {tr(lang, 'Open Full', 'Avaa')}
                </button>
                <button
                  type="button"
                  onClick={() => setCompactPopup(false)}
                  title={tr(lang, 'Close popup (×)', 'Sulje popup')}
                  className="w-[28px] h-[28px] rounded-[11px] bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E]/70 hover:text-[#FF5A6E] text-[13px] font-bold text-[#969EAE] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
                >
                  ×
                </button>
              </div>

              {(() => {
                const lastAns = [...messages].reverse().find((m) => m.role === 'jarvis');
                const lastUsr = [...messages].reverse().find((m) => m.role === 'user');
                const hasBody = Boolean(lastAns || lastUsr || busy || orbState !== 'idle');
                if (!hasBody) return null;
                return (
                  <div className="flex-1 min-h-0 overflow-y-auto flex flex-col gap-2 pr-0.5">
                    {lastUsr && (
                      <div className="self-end max-w-[88%] bg-[#1D2808] border border-[#B8FF00]/38 rounded-[18px] rounded-br-[5px] px-3.5 py-1.5 text-[13px] text-[#F1F3F7]">
                        {lastUsr.text}
                      </div>
                    )}
                    <InlineSteps lang={lang} state={orbState} status={statusSub} steps={liveSteps} busy={busy} compact />
                    {lastAns && (
                      <div className="bg-[#12141A] border border-[#1E222D] rounded-[18px] rounded-bl-[5px] px-3.5 py-2.5 flex flex-col gap-1.5">
                        <div className="text-[13.5px] text-[#F1F3F7] whitespace-pre-wrap leading-[1.55] break-words">
                          {lastAns.text}
                        </div>
                        <div className="flex items-center justify-between pt-1 border-t border-[#1E222D]">
                          <span className="text-[10.5px] text-[#646C7C]">{lastAns.model || 'Orbi'}</span>
                          <button
                            type="button"
                            onClick={() => {
                              navigator.clipboard?.writeText(lastAns.text).catch(() => {});
                              setCopiedPopup(true);
                              window.setTimeout(() => setCopiedPopup(false), 1200);
                            }}
                            className="text-[11px] font-semibold text-[#969EAE] hover:text-[#B8FF00] cursor-pointer"
                          >
                            {copiedPopup ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy', 'Kopioi')}
                          </button>
                        </div>
                      </div>
                    )}
                    {lastAns && (
                      <div className="flex items-center justify-between gap-2 px-0.5 pt-0.5">
                        {popupSaved ? (
                          <>
                            <span className="text-[11px] font-medium text-[#B8FF00] truncate">
                              {tr(lang, 'Saved · continues here', 'Tallennettu · jatkaa tätä')}
                            </span>
                            <button
                              type="button"
                              onClick={() => {
                                setPopupSaved(false);
                                handleNewChat();
                              }}
                              className="h-[24px] px-2.5 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] text-[10.5px] font-semibold text-[#F1F3F7] cursor-pointer whitespace-nowrap shrink-0"
                            >
                              {tr(lang, 'New', 'Uusi')}
                            </button>
                          </>
                        ) : (
                          <>
                            <button
                              type="button"
                              onClick={() => setPopupSaved(true)}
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
                );
              })()}

              {/* Unified Composer Card — exact same visuals & object order as main app */}
              <div className="bg-[#12141A] border border-[#2B3140] focus-within:border-[#B8FF00]/65 rounded-[18px] px-3 pt-2 pb-2 flex flex-col gap-1.5 shrink-0 transition-colors">
                <textarea
                  rows={1}
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      submitPrompt(inputText, false);
                    }
                  }}
                  placeholder={tr(lang, 'Message Orbi…', 'Viesti Orbille…')}
                  className="w-full min-h-[28px] max-h-24 resize-none bg-transparent px-1 py-0.5 text-[13.5px] text-[#F1F3F7] placeholder-[#646C7C] outline-none leading-snug"
                />

                <div className="flex items-center gap-1.5">
                  <div className="relative min-w-0">
                    <button
                      type="button"
                      onClick={() => setModelMenuOpen((v) => !v)}
                      title={tr(lang, 'Switch AI model', 'Vaihda tekoälymalli')}
                      className="h-[30px] px-2.5 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00]/60 text-[12px] font-bold text-[#F1F3F7] flex items-center gap-1.5 max-w-[260px] cursor-pointer transition-colors"
                    >
                      <span className={`text-[8px] shrink-0 ${modelDotColor}`}>●</span>
                      <span className="truncate">{currentModelMeta.shortLabel}</span>
                      <span className="text-[10px] text-[#969EAE] shrink-0">▾</span>
                    </button>

                    {modelMenuOpen && (
                      <div className="absolute left-0 bottom-full mb-2 w-[270px] max-h-[220px] overflow-y-auto bg-[#12141A] border border-[#2B3140] rounded-[14px] p-1.5 shadow-2xl z-50 orbi-fade-in">
                        <div className="px-2.5 py-1 text-[10px] font-bold tracking-wider text-[#646C7C]">
                          {tr(lang, 'GOOGLE GEMINI (LIVE API)', 'GOOGLE GEMINI (LIVE API)')}
                        </div>
                        {ORBI_MODELS.filter((m) => m.group === 'gemini').map((m) => {
                          const sel = config.mode === m.id;
                          return (
                            <button
                              key={m.id}
                              type="button"
                              onClick={() => {
                                updateConfig({ mode: m.id });
                                setModelMenuOpen(false);
                              }}
                              className="w-full text-left px-2.5 py-1.5 rounded-[9px] hover:bg-[#191C24] flex items-center gap-2 text-[12px] cursor-pointer"
                            >
                              <span className={`w-3 text-[10px] ${sel ? 'text-[#B8FF00]' : 'text-transparent'}`}>●</span>
                              <span className={sel ? 'text-[#B8FF00] font-bold' : 'text-[#F1F3F7]'}>{m.label}</span>
                            </button>
                          );
                        })}
                        <div className="my-1 border-t border-[#1E222D]" />
                        <div className="px-2.5 py-1 text-[10px] font-bold tracking-wider text-[#646C7C]">
                          {tr(lang, 'ORBI TOOLS (BUILT-IN, NO AI)', 'ORBI TOOLS (PAIKALLINEN)')}
                        </div>
                        {ORBI_MODELS.filter((m) => m.group === 'local').map((m) => {
                          const sel = config.mode === m.id;
                          return (
                            <button
                              key={m.id}
                              type="button"
                              onClick={() => {
                                updateConfig({ mode: m.id });
                                setModelMenuOpen(false);
                              }}
                              className="w-full text-left px-2.5 py-1.5 rounded-[9px] hover:bg-[#191C24] flex items-center gap-2 text-[12px] cursor-pointer"
                            >
                              <span className={`w-3 text-[10px] ${sel ? 'text-[#B8FF00]' : 'text-transparent'}`}>●</span>
                              <span className={sel ? 'text-[#B8FF00] font-bold' : 'text-[#F1F3F7]'}>{m.label}</span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div className="flex-1" />

                  <button
                    type="button"
                    onClick={() => (orbState === 'listening' ? stopListening() : startListening())}
                    className={`h-[32px] w-[32px] rounded-full border flex items-center justify-center cursor-pointer shrink-0 transition-colors ${
                      orbState === 'listening'
                        ? 'bg-[#B8FF00] border-[#B8FF00] text-[#0A0B0E]'
                        : 'bg-[#191C24] border-[#2B3140] text-[#F1F3F7] hover:border-[#B8FF00] hover:text-[#B8FF00]'
                    }`}
                  >
                    <Mic className="w-4 h-4" />
                  </button>
                  {busy ? (
                    <button
                      type="button"
                      onClick={handleCancel}
                      className="h-[32px] w-[32px] rounded-full bg-[#2C1218] border border-[#FF5A6E] text-[#FF5A6E] flex items-center justify-center cursor-pointer shrink-0"
                    >
                      <Square className="w-3.5 h-3.5 fill-current" />
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => submitPrompt(inputText, false)}
                      disabled={!inputText.trim()}
                      className="h-[32px] w-[32px] rounded-full bg-[#B8FF00] hover:bg-[#C9FF3A] disabled:bg-[#191C24] disabled:text-[#646C7C] disabled:border disabled:border-[#2B3140] text-[#0A0B0E] flex items-center justify-center cursor-pointer shrink-0 transition-colors"
                    >
                      <ArrowUp className="w-4 h-4 stroke-[2.5]" />
                    </button>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
