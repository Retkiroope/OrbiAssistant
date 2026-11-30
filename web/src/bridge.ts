// The one door between the UI and Orbi's Python engine (orbi_engine.py).
//
// In the Orbi window (pywebview / WebView2) every call goes to Python: window.pywebview.api.<name>(...).
// Anywhere else (Google AI Studio preview, `npm run dev` in a normal browser) a small fake engine answers,
// so the UI can be designed without Python. Change the UI freely, but keep these names and shapes:
// they must match the Api class in orbi_web.py and the events listed at the top of orbi_engine.py.

import type { LangCode, OrbState } from './types';

export interface ModelOption { id: string; name: string; desc?: string }
export interface ModeOption { id: string; name: string; ready: boolean; models: ModelOption[] }

export interface EngineInfo {
  mode: string;
  modeName: string;
  modes: ModeOption[];
  model: string;
  modelLabel: string;
  lang: LangCode;
  muted: boolean;
  talkKey: string;
  busy: boolean;
  state: OrbState;
  voiceAvailable: boolean;
  mic?: string;
  isDev?: boolean;
}

export interface EngineMessage { role: 'user' | 'jarvis' | 'note' | 'warn'; text: string; thinking?: string; model?: string; modelLabel?: string; ts: string }
export interface ChatSummary { id: string; title: string; started: string; count: number }
export interface StepEvent { type: 'start' | 'done' | 'skipped' | 'error' | string; name?: string; desc?: string; cmd?: string; detail?: string; result?: string; duration?: number; time?: number }

export interface QuickItem { id: string; label: string; cmd: string; accent: 'neutral' | 'lime' | 'amber' | 'cyan'; trigger?: string }
export interface TimerInfo { label: string; remaining: number; is_action?: boolean }
export interface KeyStatus { name: string; has: boolean; masked: string }
export interface LocalAiModelChoice { id: string; name: string; desc: string }
export interface LocalAiStatus {
  installed: boolean;
  running: boolean;
  enabled: boolean;
  smart_routing: boolean;
  model: string;
  model_ready: boolean;
  installed_models: string[];
  recommended: LocalAiModelChoice[];
  installing: boolean;
  stage: string;
  progress: number;
  message: string;
  error: string;
}
export interface Settings {
  review_speech: boolean; read_typed_replies: boolean; start_minimized: boolean;
  popup_on_background: boolean; popup_when_minimized: boolean;
  reopen_last_chat: boolean;
  shell_access: boolean; smart_model_suggest: boolean; speed: number; permission_mode: string;
  free_only: boolean; shared_edition: boolean; shell_on: boolean; always_allow: string[];
  keys: Record<string, KeyStatus>; talkKey: string; mic: string; version: string;
  start_with_windows?: boolean; project_folders?: string[]; apps?: Record<string, string>; notes?: string[];
  local_ai_enabled?: boolean; local_ai_router?: boolean; local_ai?: LocalAiStatus;
}
export interface Light { id: string | number; name: string; type?: string; on: boolean; brightness?: number | null }
export interface Home { ok: boolean; paired?: boolean; error?: string; lights?: Light[]; groups?: Light[] }
// usage: free-form numbers from usage.py, shown as they come
export type Usage = Record<string, any>;

export interface AutoFixPair { heard: string; right: string }

export interface RemoteClient {
  id: string;
  device: string;
  ip: string;
  connectedAt: number;
}
export interface RemoteStatus {
  running: boolean;
  url: string;
  pairUrl: string;
  ip: string;
  port: number;
  pin: string;
  autostart: boolean;
  clients: RemoteClient[];
  clientCount: number;
  apiVersion: number;
  host: string;
  version: string;
}

export type EngineEvent =
  | { type: 'state'; state: OrbState; status: string }
  | ({ type: 'message' } & EngineMessage)
  | { type: 'step'; event: StepEvent }
  | { type: 'draft'; text: string; alternatives?: Record<string, string[]>; autoFixes?: AutoFixPair[] }
  | { type: 'submit_draft' }
  | { type: 'confirm'; id: string; question: string; folder: string; canAlways: boolean }
  | { type: 'confirm_done'; id: string }
  | { type: 'chat_reset'; reason?: string; id?: string; messages?: EngineMessage[] }
  | ({ type: 'info' } & EngineInfo)
  | { type: 'timer'; kind: string; data: string; timers?: TimerInfo[] }
  | { type: 'queue'; items: string[] }
  | { type: 'usage' }
  | { type: 'local_ai'; status: LocalAiStatus }
  | { type: 'remote'; status: RemoteStatus }
  | { type: 'popup'; active: boolean }
  | { type: 'ui_action'; action: unknown }
  | { type: 'quit' };

export interface Engine {
  start(): Promise<EngineInfo & { messages: EngineMessage[]; timers?: TimerInfo[]; quick?: QuickItem[]; remote?: RemoteStatus }>;
  info(): Promise<EngineInfo>;
  send(text: string, spoken?: boolean, ephemeral?: boolean): Promise<boolean>;
  remove_queued?(index: number): Promise<string[]>;
  save_popup_chat?(): Promise<boolean>;
  discard_popup_chat?(): Promise<boolean>;
  stop(): Promise<boolean>;
  new_chat(): Promise<boolean>;
  list_chats(limit?: number): Promise<ChatSummary[]>;
  open_chat(id: string): Promise<EngineMessage[]>;
  delete_chat(id: string): Promise<boolean>;
  set_mode(mode: string): Promise<string>;
  set_model(mode: string, modelId: string): Promise<string>;
  set_language(code: string): Promise<string>;
  set_muted(muted: boolean): Promise<boolean>;
  talk_start(): Promise<boolean>;
  talk_stop(): Promise<boolean>;
  drop_draft(): Promise<boolean>;
  answer_confirm(id: string, ok: boolean, addTrusted?: boolean): Promise<boolean>;
  get_settings(): Promise<Settings>;
  set_setting(key: string, value: unknown): Promise<Settings>;
  set_key(mode: string, value: string): Promise<Record<string, KeyStatus>>;
  check_key?(mode: string): Promise<{ ok: boolean; text: string }>;
  local_ai_status?(fresh?: boolean): Promise<LocalAiStatus>;
  install_local_ai?(model?: string): Promise<LocalAiStatus>;
  cancel_local_ai_install?(): Promise<LocalAiStatus>;
  delete_local_ai_model?(model: string): Promise<{ ok: boolean; text: string; status: LocalAiStatus }>;
  capture_key(): Promise<string>;
  quick_items(): Promise<QuickItem[]>;
  save_quick_items(items: QuickItem[]): Promise<QuickItem[]>;
  usage(): Promise<Usage>;
  home_lights(): Promise<Home>;
  home_control(action: string, target?: string, brightness?: number | null): Promise<string>;
  home_discover(): Promise<{ ok: boolean; text: string }>;
  home_pair(ip: string, code: string): Promise<{ ok: boolean; text: string }>;
  timers(): Promise<TimerInfo[]>;
  cancel_timer?(label?: string): Promise<TimerInfo[]>;
  speak_text?(text: string): Promise<boolean>;
  test_voice?(): Promise<boolean>;
  open_url?(url: string): Promise<boolean>;
  remote_status?(): Promise<RemoteStatus>;
  remote_start?(port?: number): Promise<RemoteStatus>;
  remote_stop?(): Promise<RemoteStatus>;
  remote_new_pin?(): Promise<RemoteStatus>;
  remote_disconnect_all?(): Promise<RemoteStatus>;
  ui_ready?(): Promise<boolean>;
  window(
    what:
      | 'on_top'
      | 'size'
      | 'minimize'
      | 'compact'
      | 'dismiss_popup'
      | 'drag'
      | 'resize_drag'
      | 'open_main'
      | 'popup_height'
      | 'popup_border',
    value?: unknown
  ): Promise<boolean>;
  log?(text: string): Promise<boolean>;
}

type Listener = (e: EngineEvent) => void;
const listeners = new Set<Listener>();

export function onEvent(fn: Listener): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function dispatch(e: EngineEvent) {
  listeners.forEach((fn) => {
    try { fn(e); } catch (err) { console.error(err); }
  });
}

declare global {
  interface Window {
    pywebview?: { api: Engine };
    __orbi?: {
      receive: (e: EngineEvent) => void;
      receiveBatch?: (events: EngineEvent[]) => void;
    };
  }
}
// Python calls this with every event (or serialized batch of events)
window.__orbi = {
  receive: dispatch,
  receiveBatch: (events: EngineEvent[]) => {
    if (!Array.isArray(events)) return;
    for (const ev of events) dispatch(ev);
  },
};

// ------------------------------------------------------------------ fake engine (AI Studio / browser preview)
function nowTs() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

const fakeQuick: QuickItem[] = [
  { id: 'q1', label: '−10', cmd: 'volume down', accent: 'neutral' }, { id: 'q2', label: '+10', cmd: 'volume up', accent: 'neutral' },
  { id: 'q3', label: '⏯ Play', cmd: 'play pause', accent: 'lime' }, { id: 'q4', label: '☀ Lights', cmd: 'toggle lights', accent: 'amber' },
  { id: 'q5', label: '+ 5m', cmd: 'timer 5 minutes', accent: 'neutral' },
];
const fakeLocalAi: LocalAiStatus = {
  installed: false,
  running: false,
  enabled: false,
  smart_routing: true,
  model: 'qwen2.5:3b',
  model_ready: false,
  installed_models: [],
  recommended: [
    { id: 'qwen2.5:3b', name: 'Qwen 2.5 3B', desc: 'Balanced & smart (~1.9 GB, recommended)' },
    { id: 'qwen2.5:1.5b', name: 'Qwen 2.5 1.5B', desc: 'Fastest & lightest (~1.0 GB, low RAM)' },
    { id: 'qwen2.5:7b', name: 'Qwen 2.5 7B', desc: 'Smartest local (~4.7 GB, 8+ GB RAM)' },
    { id: 'llama3.2:3b', name: 'Llama 3.2 3B', desc: 'Fast everyday chat & commands (~2.0 GB)' },
    { id: 'gemma3:4b', name: 'Gemma 3 4B', desc: 'Google local model (~3.3 GB)' },
  ],
  installing: false,
  stage: '',
  progress: 0,
  message: '',
  error: '',
};

const fakeSettings: Settings = {
  review_speech: true, read_typed_replies: false, start_minimized: false,
  popup_on_background: true, popup_when_minimized: false,
  reopen_last_chat: true, shell_access: false, smart_model_suggest: true,
  speed: 5, permission_mode: 'ask_once', free_only: false, shared_edition: false, shell_on: true, always_allow: [],
  keys: { claude: { name: 'Claude API', has: false, masked: '' }, gemini: { name: 'Gemini API', has: true, masked: 'AIzaSyC…x9Qk' }, openrouter: { name: 'OpenRouter', has: false, masked: '' } },
  talkKey: 'Right Ctrl', mic: 'Preview microphone', version: '1.5.0',
  local_ai_enabled: false, local_ai_router: true, local_ai: fakeLocalAi,
};

function makeFake(): Engine {
  const later = (ms: number, fn: () => void) => window.setTimeout(fn, ms);
  const info: EngineInfo = {
    mode: 'claude_pro', modeName: 'Claude Pro',
    modes: [
      { id: 'local', name: 'Orbi Tools', ready: true, models: [] },
      { id: 'claude_pro', name: 'Claude Pro', ready: true, models: [{ id: 'default', name: 'Default' }, { id: 'claude-opus-5-5', name: 'Opus 5.5' }, { id: 'claude-sonnet-5-5', name: 'Sonnet 5.5' }] },
      { id: 'claude', name: 'Claude API', ready: false, models: [{ id: 'claude-haiku-5-5', name: 'Haiku 5.5' }] },
      { id: 'gemini', name: 'Gemini API', ready: true, models: [{ id: 'gemini-3.8-flash', name: 'Gemini 3.8 Flash' }] },
    ],
    model: 'default', modelLabel: 'Opus 5.5 (Claude Code)', lang: 'en', muted: false, talkKey: 'Right Ctrl',
    busy: false, state: 'idle', voiceAvailable: true,
  };
  const chats: ChatSummary[] = [
    { id: 'demo1', title: '27.11 18:02  ·  Turn the lights to 40%', started: '', count: 4 },
    { id: 'demo2', title: '26.11 09:15  ·  What is on my calendar', started: '', count: 2 },
  ];
  let timer = 0;
  let fakeTimers: TimerInfo[] = [];
  const fakeRemote: RemoteStatus = {
    running: false,
    url: 'http://192.168.1.50:8765',
    pairUrl: 'http://192.168.1.50:8765/#pin=482910',
    ip: '192.168.1.50',
    port: 8765,
    pin: '482910',
    autostart: false,
    clients: [],
    clientCount: 0,
    apiVersion: 2,
    host: 'ORBI-PC',
    version: '1.5.0',
  };
  const emitInfo = () => dispatch({ type: 'info', ...info });

  const DEMO_SNAKE = `Here is a playable **Neon Snake** mini-game inside Orbi's isolated sandbox, along with the controls:

| Key | Action |
| --- | --- |
| Arrow keys / WASD | Steer snake |
| Space | Pause or restart |

\`\`\`html
<!doctype html>
<html>
<head>
<title>Orbi Neon Snake</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0A0B0E; color: #F1F3F7; font-family: system-ui, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; gap: 10px; user-select: none; }
  .bar { display: flex; align-items: center; gap: 16px; font-size: 13px; color: #969EAE; }
  .score { color: #B8FF00; font-weight: 700; font-family: monospace; }
  canvas { background: #12141A; border: 1.5px solid #2B3140; border-radius: 12px; display: block; }
  button { background: #1D2808; color: #B8FF00; border: 1px solid rgba(184,255,0,.45); border-radius: 8px; padding: 4px 12px; font-size: 12px; font-weight: 700; cursor: pointer; }
  button:hover { border-color: #B8FF00; }
</style>
</head>
<body>
  <div class="bar"><span>Score: <span id="sc" class="score">0</span></span><button id="rst">Restart</button></div>
  <canvas id="c" width="280" height="240"></canvas>
  <script>
    const c = document.getElementById('c'), ctx = c.getContext('2d'), sc = document.getElementById('sc');
    const G = 20, W = c.width / G, H = c.height / G;
    let snake, dir, food, score, alive;
    function reset() {
      snake = [{x: 6, y: 6}, {x: 5, y: 6}, {x: 4, y: 6}];
      dir = {x: 1, y: 0}; score = 0; alive = true;
      food = {x: 10, y: 6}; sc.textContent = '0';
    }
    function spawn() {
      food = {x: Math.floor(Math.random() * W), y: Math.floor(Math.random() * H)};
    }
    window.addEventListener('keydown', (e) => {
      const m = {ArrowUp:[0,-1],w:[0,-1],ArrowDown:[0,1],s:[0,1],ArrowLeft:[-1,0],a:[-1,0],ArrowRight:[1,0],d:[1,0]};
      if (e.code === 'Space' && !alive) return reset();
      const d = m[e.key];
      if (d && (d[0] !== -dir.x || d[1] !== -dir.y)) { dir = {x: d[0], y: d[1]}; e.preventDefault(); }
    });
    document.getElementById('rst').onclick = reset;
    reset();
    setInterval(() => {
      if (alive) {
        const h = {x: (snake[0].x + dir.x + W) % W, y: (snake[0].y + dir.y + H) % H};
        if (snake.some((s) => s.x === h.x && s.y === h.y)) { alive = false; }
        else {
          snake.unshift(h);
          if (h.x === food.x && h.y === food.y) { score += 10; sc.textContent = String(score); spawn(); }
          else snake.pop();
        }
      }
      ctx.fillStyle = '#12141A'; ctx.fillRect(0, 0, c.width, c.height);
      ctx.fillStyle = '#FF5A6E'; ctx.beginPath(); ctx.arc(food.x*G+G/2, food.y*G+G/2, 6, 0, Math.PI*2); ctx.fill();
      snake.forEach((s, i) => {
        ctx.fillStyle = i === 0 ? '#B8FF00' : 'rgba(184,255,0,0.68)';
        ctx.fillRect(s.x*G+2, s.y*G+2, G-4, G-4);
      });
      if (!alive) {
        ctx.fillStyle = 'rgba(10,11,14,0.72)'; ctx.fillRect(0, 0, c.width, c.height);
        ctx.fillStyle = '#FFB020'; ctx.font = 'bold 16px sans-serif'; ctx.textAlign = 'center';
        ctx.fillText('Game Over — Press Space', c.width/2, c.height/2);
      }
    }, 130);
  </script>
</body>
</html>
\`\`\``;

  const DEMO_SVG = `Here is a live SVG architecture diagram rendered in the sandbox:

\`\`\`svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 180">
  <title>Orbi Pipeline</title>
  <rect width="420" height="180" rx="14" fill="#12141A" stroke="#2B3140" />
  <rect x="24" y="64" width="102" height="52" rx="12" fill="#1D2808" stroke="#B8FF00" />
  <text x="75" y="95" text-anchor="middle" fill="#B8FF00" font-size="13" font-weight="700" font-family="sans-serif">Voice / Chat</text>
  <rect x="159" y="64" width="102" height="52" rx="12" fill="#191C24" stroke="#FFB020" />
  <text x="210" y="95" text-anchor="middle" fill="#FFB020" font-size="13" font-weight="700" font-family="sans-serif">Orbi Core</text>
  <rect x="294" y="64" width="102" height="52" rx="12" fill="#0B2230" stroke="#38BDF8" />
  <text x="345" y="95" text-anchor="middle" fill="#38BDF8" font-size="13" font-weight="700" font-family="sans-serif">Tools &amp; AI</text>
  <path d="M126 90h33M261 90h33" stroke="#969EAE" stroke-width="2" stroke-linecap="round" />
</svg>
\`\`\``;

  return {
    async start() {
      return {
        ...info,
        quick: fakeQuick,
        timers: fakeTimers,
        remote: { ...fakeRemote, clients: [...fakeRemote.clients] },
        messages: [{ role: 'note', text: 'Preview mode: this is a fake engine. In the Orbi window the real Python engine answers.', ts: nowTs() }],
      };
    },
    async info() { return { ...info }; },
    async send(text) {
      dispatch({ type: 'message', role: 'user', text, ts: nowTs() });
      const low = text.trim().toLowerCase();
      if (/^(volume\s+(up|down)|play\s+pause|toggle\s+lights)$/.test(low)) {
        later(140, () => {
          dispatch({
            type: 'message',
            role: 'jarvis',
            text: `Executed **${text}** instantly via Orbi Tools.`,
            model: 'orbi:tools',
            modelLabel: 'Orbi Tools',
            ts: nowTs(),
          });
        });
        return true;
      }
      if (low.includes('timer')) {
        fakeTimers = [...fakeTimers, { label: 'Preview', remaining: 300 }];
        later(160, () => {
          dispatch({ type: 'timer', kind: 'start', data: 'Preview', timers: [...fakeTimers] });
          dispatch({
            type: 'message',
            role: 'jarvis',
            text: 'Timer set for **5 minutes**.',
            model: 'orbi:tools',
            modelLabel: 'Orbi Tools',
            ts: nowTs(),
          });
        });
        return true;
      }
      info.busy = true;
      dispatch({ type: 'state', state: 'thinking', status: info.modelLabel });
      const demoSteps: Array<{ name: string; desc: string; detail: string; cmd?: string }> = [
        { name: 'read_file', desc: 'Reading workspace context', detail: 'Inspecting prompt intent and layout constraints' },
        { name: 'run_command', desc: 'Preparing response artifacts', detail: 'Formatting Markdown and runnable preview', cmd: 'orbi --format-preview' },
      ];
      demoSteps.forEach((s, i) =>
        later(260 + i * 450, () =>
          dispatch({ type: 'step', event: { type: 'start', name: s.name, desc: s.desc, detail: s.detail, cmd: s.cmd, time: Date.now() / 1000 } })
        )
      );
      timer = later(1300, () => {
        dispatch({ type: 'step', event: { type: 'done', desc: 'Completed', duration: 0.6, result: 'Ready' } });
        const replyText = /snake|game|html|canvas|demo|preview/.test(low)
          ? DEMO_SNAKE
          : /svg|diagram/.test(low)
            ? DEMO_SVG
            : `You said: **${text}**\n\n- Try typing \`snake\` to launch a playable HTML Canvas preview\n- Try typing \`svg\` to inspect a live SVG diagram\n- Try clicking **+ 5m** to test active timers`;
        dispatch({
          type: 'message',
          role: 'jarvis',
          text: replyText,
          thinking: 'Evaluated the request and composed a structured Tactile Nocturne response.',
          model: 'pro:' + info.model,
          modelLabel: info.modelLabel,
          ts: nowTs(),
        });
        dispatch({ type: 'state', state: 'speaking', status: '' });
        later(850, () => { info.busy = false; dispatch({ type: 'state', state: 'idle', status: '' }); });
      });
      return true;
    },
    async stop() { window.clearTimeout(timer); info.busy = false; dispatch({ type: 'state', state: 'idle', status: 'Stopped.' }); return true; },
    async new_chat() { return true; },
    async list_chats() { return chats; },
    async open_chat(id) { return [{ role: 'user', text: `Opened chat ${id}`, ts: '18:02' }, { role: 'jarvis', text: 'Done.', modelLabel: 'Opus 5.5', ts: '18:02' }]; },
    async delete_chat(id) { const i = chats.findIndex((c) => c.id === id); if (i >= 0) chats.splice(i, 1); return true; },
    async set_mode(mode) {
      const m = info.modes.find((x) => x.id === mode);
      if (m) { info.mode = m.id; info.modeName = m.name; info.modelLabel = m.models[0]?.name ?? m.name; info.model = m.models[0]?.id ?? ''; }
      emitInfo();
      return `Now using ${info.modeName}.`;
    },
    async set_model(mode, modelId) {
      const m = info.modes.find((x) => x.id === mode);
      const mm = m?.models.find((x) => x.id === modelId);
      if (m) { info.mode = m.id; info.modeName = m.name; }
      if (mm) { info.model = mm.id; info.modelLabel = mm.name; }
      emitInfo();
      return `Now using ${info.modelLabel}.`;
    },
    async set_language(code) { info.lang = code.startsWith('fi') ? 'fi' : 'en'; emitInfo(); return ''; },
    async set_muted(muted) { info.muted = muted; emitInfo(); return true; },
    async talk_start() { dispatch({ type: 'state', state: 'listening', status: '' }); return true; },
    async talk_stop() {
      dispatch({ type: 'state', state: 'thinking', status: 'Understanding...' });
      later(600, () => { dispatch({ type: 'state', state: 'idle', status: 'Check the text, then Enter' }); dispatch({ type: 'draft', text: 'turn the lights off' }); });
      return true;
    },
    async drop_draft() { return true; },
    async answer_confirm() { return true; },
    async get_settings() { return { ...fakeSettings, local_ai: { ...fakeLocalAi } }; },
    async set_setting(key, value) {
      (fakeSettings as unknown as Record<string, unknown>)[key] = value;
      if (key === 'local_ai_enabled') fakeLocalAi.enabled = Boolean(value);
      if (key === 'local_ai_router') fakeLocalAi.smart_routing = Boolean(value);
      if (key === 'local_ai_model' && typeof value === 'string') {
        fakeLocalAi.model = value;
        fakeLocalAi.model_ready = fakeLocalAi.installed_models.includes(value);
      }
      if (key === 'remote_autostart') {
        fakeRemote.autostart = Boolean(value);
        dispatch({ type: 'remote', status: { ...fakeRemote, clients: [...fakeRemote.clients] } });
      }
      return { ...fakeSettings, local_ai: { ...fakeLocalAi } };
    },
    async set_key(mode, value) { fakeSettings.keys[mode] = { name: fakeSettings.keys[mode]?.name ?? mode, has: !!value, masked: value ? 'AIza…xYz1' : '' }; return fakeSettings.keys; },
    async check_key(mode) { return { ok: !!fakeSettings.keys[mode]?.has, text: fakeSettings.keys[mode]?.has ? 'Key OK (preview)' : 'No key set' }; },
    async local_ai_status() { return { ...fakeLocalAi }; },
    async install_local_ai(model) {
      const target = model || fakeLocalAi.model;
      fakeLocalAi.installing = true; fakeLocalAi.stage = 'pulling_model'; fakeLocalAi.progress = 20;
      fakeLocalAi.message = `Downloading ${target}… (preview)`; fakeLocalAi.error = '';
      dispatch({ type: 'local_ai', status: { ...fakeLocalAi } });
      later(700, () => {
        if (!fakeLocalAi.installing) return;
        fakeLocalAi.progress = 68; fakeLocalAi.message = `Downloading ${target}: 68%`;
        dispatch({ type: 'local_ai', status: { ...fakeLocalAi } });
      });
      later(1400, () => {
        if (!fakeLocalAi.installing) return;
        fakeLocalAi.installing = false; fakeLocalAi.installed = true; fakeLocalAi.running = true;
        fakeLocalAi.enabled = true; fakeLocalAi.model = target; fakeLocalAi.model_ready = true;
        if (!fakeLocalAi.installed_models.includes(target)) fakeLocalAi.installed_models.push(target);
        fakeLocalAi.stage = 'done'; fakeLocalAi.progress = 100; fakeLocalAi.message = `Local AI ready (${target})!`;
        fakeSettings.local_ai_enabled = true;
        dispatch({ type: 'local_ai', status: { ...fakeLocalAi } });
      });
      return { ...fakeLocalAi };
    },
    async cancel_local_ai_install() {
      fakeLocalAi.installing = false; fakeLocalAi.stage = ''; fakeLocalAi.progress = 0; fakeLocalAi.message = 'Cancelled.';
      dispatch({ type: 'local_ai', status: { ...fakeLocalAi } });
      return { ...fakeLocalAi };
    },
    async delete_local_ai_model(model) {
      fakeLocalAi.installed_models = fakeLocalAi.installed_models.filter((m) => m !== model);
      fakeLocalAi.model_ready = fakeLocalAi.installed_models.includes(fakeLocalAi.model);
      dispatch({ type: 'local_ai', status: { ...fakeLocalAi } });
      return { ok: true, text: `Removed ${model}.`, status: { ...fakeLocalAi } };
    },
    async capture_key() { return 'Right Ctrl'; },
    async quick_items() { return fakeQuick; },
    async save_quick_items(items) { fakeQuick.splice(0, fakeQuick.length, ...items); return fakeQuick; },
    async usage() { return { claude: { today: { usd: 0.12, input: 12000, output: 3400 }, month: { usd: 1.4 }, all: { usd: 8.2 } }, pro: { windows: { five_hour: { used: 0.32 } } }, gemini: {} }; },
    async home_lights() { return { ok: true, paired: true, lights: [{ id: 1, name: 'Desk lamp', on: true, brightness: 60 }, { id: 2, name: 'Ceiling', on: false, brightness: 0 }], groups: [{ id: 'g1', name: 'Living room', on: true }] }; },
    async home_control() { return 'ok'; },
    async home_discover() { return { ok: true, text: '192.168.1.50' }; },
    async home_pair() { return { ok: true, text: 'Paired (preview)' }; },
    async timers() { return [...fakeTimers]; },
    async cancel_timer(label) {
      fakeTimers = label ? fakeTimers.filter((t) => t.label !== label) : [];
      dispatch({ type: 'timer', kind: 'cancel', data: label || '', timers: [...fakeTimers] });
      return [...fakeTimers];
    },
    async speak_text() { return true; },
    async remove_queued() { return []; },
    async save_popup_chat() { return true; },
    async discard_popup_chat() { return true; },
    async test_voice() { return true; },
    async open_url() { return true; },
    async remote_status() { return { ...fakeRemote, clients: [...fakeRemote.clients] }; },
    async remote_start() {
      fakeRemote.running = true;
      fakeRemote.clients = [
        { id: 'and-01', device: 'Orbi Android (Preview)', ip: '192.168.1.42', connectedAt: Math.floor(Date.now() / 1000) },
      ];
      fakeRemote.clientCount = fakeRemote.clients.length;
      dispatch({ type: 'remote', status: { ...fakeRemote, clients: [...fakeRemote.clients] } });
      return { ...fakeRemote, clients: [...fakeRemote.clients] };
    },
    async remote_stop() {
      fakeRemote.running = false;
      fakeRemote.clients = [];
      fakeRemote.clientCount = 0;
      dispatch({ type: 'remote', status: { ...fakeRemote, clients: [] } });
      return { ...fakeRemote, clients: [] };
    },
    async remote_new_pin() {
      const next = String(100000 + Math.floor(Math.random() * 900000));
      fakeRemote.pin = next;
      fakeRemote.pairUrl = `${fakeRemote.url}/#pin=${next}`;
      fakeRemote.clients = [];
      fakeRemote.clientCount = 0;
      dispatch({ type: 'remote', status: { ...fakeRemote, clients: [] } });
      return { ...fakeRemote, clients: [] };
    },
    async remote_disconnect_all() {
      fakeRemote.clients = [];
      fakeRemote.clientCount = 0;
      dispatch({ type: 'remote', status: { ...fakeRemote, clients: [] } });
      return { ...fakeRemote, clients: [] };
    },
    async ui_ready() { return true; },
    async window() { return true; },
  };
}

// ------------------------------------------------------------------ pick the real or the fake engine
let fake: Engine | null = null;

function waitForPywebview(ms: number): Promise<boolean> {
  if (window.pywebview?.api) return Promise.resolve(true);
  return new Promise((resolve) => {
    const done = (ok: boolean) => { window.removeEventListener('pywebviewready', onReady); resolve(ok); };
    const onReady = () => done(true);
    window.addEventListener('pywebviewready', onReady);
    window.setTimeout(() => done(!!window.pywebview?.api), ms);
  });
}

let ready: Promise<Engine> | null = null;

export function getEngine(): Promise<Engine> {
  if (!ready) {
    // inside the Orbi window window.pywebview exists at once and its api arrives a moment later
    // orbi_web.py opens the page as index.html#orbi: then wait for Python as long as it takes to start
    const inApp = !!window.pywebview || location.hash.includes('orbi');
    ready = waitForPywebview(inApp ? 30000 : 1200).then((ok) => {
      if (ok && window.pywebview) return window.pywebview.api;
      if (inApp) throw new Error('Orbi engine did not start (window.pywebview.api missing). See error.txt.');
      fake = makeFake();
      return fake;
    });
  }
  return ready;
}

export function isPreview(): boolean {
  return fake !== null;
}
