export type LangCode = 'en' | 'fi';

export type OrbState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'error';

export type AssistantMode = 'gemini-hydrogen' | 'gemini-lite' | 'local';

export type SidePanelTab = 'usage' | 'steps' | 'chats' | 'home' | 'settings';

export type QuickAccent = 'neutral' | 'lime' | 'amber' | 'cyan';

export interface StepItem {
  id: string;
  desc: string;
  cmd?: string;
  detail?: string;
  result?: string;
  tool?: string;
  status: 'running' | 'done' | 'error' | 'skipped';
  duration: number;
  startedAt: number;
}

export interface SavedTrace {
  key: string;
  model: string;
  ts: string;
  preview: string;
  totalDur: number;
  savedAt: number;
  steps: StepItem[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'jarvis' | 'note' | 'warn';
  text: string;
  thinking?: string;
  steps?: StepItem[];
  model?: string;
  ts: string;
  traceKey?: string;
  stepCount?: number;
  totalDur?: number;
}

export interface ChatSession {
  id: string;
  started: string;
  title: string;
  msgs: ChatMessage[];
}

export interface QuickBarItem {
  id: string;
  label: string;
  cmd: string;
  accent: QuickAccent;
  trigger: string;
}

export interface ActiveTimer {
  id: string;
  label: string;
  totalSec: number;
  remainingSec: number;
  paused: boolean;
}

export interface SmartLight {
  id: string;
  name: string;
  room: string;
  on: boolean;
  brightness: number;
}

export interface WordFix {
  heard: string;
  replacement: string;
}

export interface OrbiConfig {
  lang: LangCode;
  mode: AssistantMode;
  look: 'modern' | 'classic';
  reopenLastChat: boolean;
  popupOnBackground: boolean;
  popupWhenMinimized: boolean;
  voiceMuted: boolean;
  readTypedReplies: boolean;
  handsFreeVoice: boolean;
  voiceRate: number;
  voiceNameEn: string;
  voiceNameFi: string;
  wakeWordEnabled: boolean;
  wakeUseVoiceProfile: boolean;
  reducedMotion: boolean;
  drawerDurationMs: number;
  orbGlowIntensity: number;
  remoteEnabled: boolean;
  remotePin: string;
  usdToEur: number;
  talkKeyLabel: string;
  talkKeyCode: string;
  volume: number;
  mediaPlaying: boolean;
  mediaTrack: string;
  notes: string[];
  wordFixes: WordFix[];
}

export interface UsageModelStats {
  requests: number;
  inputTokens: number;
  outputTokens: number;
}

export interface UsageStats {
  date: string;
  byModel: Record<string, UsageModelStats>;
  localCommands: number;
}

export interface ModelMeta {
  id: AssistantMode;
  apiModel: string | null;
  label: string;
  shortLabel: string;
  group: 'local' | 'gemini';
  accent: 'lime' | 'amber' | 'cyan';
  descEn: string;
  descFi: string;
}

export const ORBI_MODELS: ModelMeta[] = [
  {
    id: 'gemini-hydrogen',
    apiModel: 'gemini-4-hydrogen',
    label: 'Gemini 4 Hydrogen',
    shortLabel: 'Gemini 4 Hydrogen',
    group: 'gemini',
    accent: 'amber',
    descEn: 'Default fast & capable Gemini 4 model with tool execution and streaming.',
    descFi: 'Oletusarvoinen nopea ja älykäs Gemini 4 -malli työkaluilla ja suoratoistolla.',
  },
  {
    id: 'gemini-lite',
    apiModel: 'gemini-3.1-flash-lite',
    label: 'Gemini 3.1 Flash Lite',
    shortLabel: 'Flash Lite',
    group: 'gemini',
    accent: 'cyan',
    descEn: 'Ultra-low latency lightweight Gemini model for quick answers and everyday chat.',
    descFi: 'Erittäin nopea ja kevyt Gemini-malli pikavastauksiin ja arjen jutteluun.',
  },
  {
    id: 'local',
    apiModel: null,
    label: 'Orbi Tools (Local)',
    shortLabel: 'Orbi Tools',
    group: 'local',
    accent: 'lime',
    descEn: 'Instant local commands only: timers, volume, media, lights, math, notes. Zero AI tokens.',
    descFi: 'Vain välittömät paikalliset komennot: ajastimet, ääni, media, valot, laskin, muistiinpanot.',
  },
];
