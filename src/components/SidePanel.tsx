import React, { useState } from 'react';
import {
  ORBI_MODELS,
  type AssistantMode,
  type ChatSession,
  type LangCode,
  type OrbiConfig,
  type SavedTrace,
  type SidePanelTab,
  type SmartLight,
  type StepItem,
  type UsageStats,
} from '../types';
import { formatTokens, tr } from '../lib/lang';

interface SidePanelProps {
  open: boolean;
  activeTab: SidePanelTab;
  config: OrbiConfig;
  usage: UsageStats;
  liveSteps: StepItem[];
  savedTraces: SavedTrace[];
  viewingTrace: SavedTrace | null;
  chats: ChatSession[];
  activeChatId: string | null;
  lights: SmartLight[];
  availableVoices: SpeechSynthesisVoice[];
  onClose: () => void;
  onSelectTab: (tab: SidePanelTab) => void;
  onSelectMode: (mode: AssistantMode) => void;
  onResetUsage: () => void;
  onSelectTrace: (trace: SavedTrace | null) => void;
  onOpenChat: (id: string) => void;
  onDeleteChat: (id: string) => void;
  onNewChat: () => void;
  onControlLights: (target: string, action: 'on' | 'off' | 'toggle', brightness?: number) => void;
  onUpdateConfig: (patch: Partial<OrbiConfig>) => void;
  onTestVoice: (lang: LangCode) => void;
  onRegeneratePin: () => void;
}

type SettingsSubTab = 'general' | 'voice' | 'motion' | 'remote';

export const SidePanel: React.FC<SidePanelProps> = ({
  open,
  activeTab,
  config,
  usage,
  liveSteps,
  savedTraces,
  viewingTrace,
  chats,
  activeChatId,
  lights,
  availableVoices,
  onClose,
  onSelectTab,
  onSelectMode,
  onResetUsage,
  onSelectTrace,
  onOpenChat,
  onDeleteChat,
  onNewChat,
  onControlLights,
  onUpdateConfig,
  onTestVoice,
  onRegeneratePin,
}) => {
  const [settingsSub, setSettingsSub] = useState<SettingsSubTab>('general');
  const [copiedTrace, setCopiedTrace] = useState(false);
  const [newHeard, setNewHeard] = useState('');
  const [newReplacement, setNewReplacement] = useState('');
  const lang = config.lang;

  if (!open) return null;

  const tabs: Array<{ key: SidePanelTab; label: string }> = [
    { key: 'usage', label: tr(lang, 'Models', 'Mallit') },
    { key: 'steps', label: tr(lang, 'Steps', 'Vaiheet') },
    { key: 'chats', label: tr(lang, 'Chats', 'Chatit') },
    { key: 'home', label: tr(lang, 'Home', 'Koti') },
    { key: 'settings', label: tr(lang, 'Settings', 'Asetukset') },
  ];

  // Usage totals
  const hydrogenStats = usage.byModel['gemini-4-hydrogen'] || { requests: 0, inputTokens: 0, outputTokens: 0 };
  const liteStats = usage.byModel['gemini-3.1-flash-lite'] || { requests: 0, inputTokens: 0, outputTokens: 0 };
  const geminiTotalTokens =
    hydrogenStats.inputTokens + hydrogenStats.outputTokens + liteStats.inputTokens + liteStats.outputTokens;
  const totalRequests = hydrogenStats.requests + liteStats.requests;
  const sessionQuotaPct = Math.min(100, Math.round((geminiTotalTokens / 250_000) * 100));

  // Steps view
  const displayedSteps = viewingTrace ? viewingTrace.steps : liveSteps;
  const traceIdx = viewingTrace ? savedTraces.findIndex((t) => t.key === viewingTrace.key) : -1;

  const copyAllSteps = () => {
    const lines = displayedSteps.map(
      (s, i) =>
        `${i + 1}. [${s.status}] ${s.desc}${s.duration ? ` (${s.duration}s)` : ''}${s.cmd ? `\n    ${s.cmd}` : ''}`
    );
    navigator.clipboard?.writeText(lines.join('\n')).catch(() => {});
    setCopiedTrace(true);
    setTimeout(() => setCopiedTrace(false), 1400);
  };

  const enVoices = availableVoices.filter((v) => v.lang.toLowerCase().startsWith('en'));
  const fiVoices = availableVoices.filter((v) => v.lang.toLowerCase().startsWith('fi'));

  return (
    <aside className="w-full lg:w-[480px] xl:w-[510px] shrink-0 h-full flex flex-col bg-[#12151C] border border-[#242936] rounded-[14px] overflow-hidden orbi-fade-in">
      {/* Studio Segmented Tab Header */}
      <div className="flex items-center gap-1 px-2.5 py-2 border-b border-[#222734] bg-[#12151C]">
        {tabs.map((tab) => {
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => onSelectTab(tab.key)}
              className={`px-2.5 py-1 rounded-[7px] text-[11px] font-semibold cursor-pointer transition-colors ${
                active
                  ? 'bg-[#1A2215] border border-[#A3E635]/45 text-[#A3E635]'
                  : 'border border-transparent text-[#8B919D] hover:bg-[#1A1E28] hover:text-[#F1F3F5]'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
        <div className="flex-1" />
        <button
          type="button"
          onClick={onClose}
          title="Close (Esc)"
          className="w-7 h-7 flex items-center justify-center rounded-[8px] text-[#8B919D] hover:bg-[#1E2126] hover:text-[#F1F3F5] cursor-pointer text-sm"
        >
          ✕
        </button>
      </div>

      {/* Tab Body */}
      <div className="flex-1 min-h-0 overflow-y-auto p-3.5 flex flex-col gap-3">
        {/* ======================== MODELS & USAGE TAB ======================== */}
        {activeTab === 'usage' && (
          <>
            <div className="grid grid-cols-3 gap-2">
              <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-2.5">
                <div className="text-[10px] font-bold tracking-wider text-[#8B919D]">GEMINI TODAY</div>
                <div className="text-[17px] font-extrabold text-[#F59E0B] mt-0.5 tabular-nums">
                  {formatTokens(geminiTotalTokens)}
                </div>
                <div className="text-[10px] text-[#8B919D]">
                  {totalRequests} {tr(lang, 'replies', 'vastausta')}
                </div>
              </div>
              <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-2.5">
                <div className="text-[10px] font-bold tracking-wider text-[#8B919D]">ORBI TOOLS</div>
                <div className="text-[17px] font-extrabold text-[#A3E635] mt-0.5 tabular-nums">
                  {usage.localCommands}
                </div>
                <div className="text-[10px] text-[#8B919D]">{tr(lang, '0-token cmds', '0-token komentoa')}</div>
              </div>
              <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-2.5">
                <div className="text-[10px] font-bold tracking-wider text-[#8B919D]">SESSION</div>
                <div className="text-[17px] font-extrabold text-[#22AFC4] mt-0.5 tabular-nums">{sessionQuotaPct}%</div>
                <div className="text-[10px] text-[#8B919D]">{tr(lang, 'daily window', 'päivän ikkuna')}</div>
              </div>
            </div>

            {/* Quota progress bar */}
            <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex flex-col gap-2">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-bold text-[#A3E635] tracking-wide">
                  {tr(lang, 'GOOGLE GEMINI · LIVE SERVER API', 'GOOGLE GEMINI · PALVELIN-API')}
                </span>
                <span className="font-mono text-[#959BA6]">{formatTokens(geminiTotalTokens)} tok</span>
              </div>
              <div className="h-[7px] w-full bg-[#1F2430] rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    sessionQuotaPct >= 90
                      ? 'bg-[#EF4444]'
                      : sessionQuotaPct >= 75
                        ? 'bg-[#F59E0B]'
                        : 'bg-[#A3E635]'
                  }`}
                  style={{ width: `${Math.max(sessionQuotaPct > 0 ? 4 : 0, sessionQuotaPct)}%` }}
                />
              </div>
              <div className="flex flex-col gap-1.5 pt-1">
                {ORBI_MODELS.filter((m) => m.group === 'gemini').map((m) => {
                  const active = config.mode === m.id;
                  const st = m.apiModel ? usage.byModel[m.apiModel] : undefined;
                  const tok = st ? st.inputTokens + st.outputTokens : 0;
                  const borderAccent =
                    m.accent === 'cyan'
                      ? 'border-[#22AFC4] text-[#22AFC4]'
                      : 'border-[#F59E0B] text-[#F59E0B]';
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => onSelectMode(m.id)}
                      className={`text-left px-3 py-2 rounded-[10px] border transition-colors cursor-pointer ${
                        active
                          ? `bg-[#1E2126] border-2 ${borderAccent}`
                          : 'bg-[#181C24] border-[#262C38] text-[#F1F3F5] hover:border-[#4A505E]'
                      }`}
                    >
                      <div className="flex items-center justify-between text-[12px] font-bold">
                        <span>
                          {m.label} {active ? tr(lang, '· ● IN USE', '· ● KÄYTÖSSÄ') : ''}
                        </span>
                        <span className="font-mono text-[11px] opacity-80">{formatTokens(tok)} tok</span>
                      </div>
                      <div className="text-[11px] text-[#959BA6] font-normal mt-0.5">
                        {tr(lang, m.descEn, m.descFi)}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Local Orbi Tools Card */}
            <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex flex-col gap-2">
              <div className="text-[11px] font-bold text-[#A3E635] tracking-wide">
                {tr(lang, 'ORBI TOOLS · ZERO-TOKEN LOCAL ENGINE', 'ORBI TOOLS · PAIKALLINEN KOMENTOMOOTTORI')}
              </div>
              {ORBI_MODELS.filter((m) => m.group === 'local').map((m) => {
                const active = config.mode === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => onSelectMode(m.id)}
                    className={`text-left px-3 py-2 rounded-[10px] border transition-colors cursor-pointer ${
                      active
                        ? 'bg-[#1E2126] border-2 border-[#A3E635] text-[#A3E635]'
                        : 'bg-[#181C24] border-[#262C38] text-[#F1F3F5] hover:border-[#4A505E]'
                    }`}
                  >
                    <div className="flex items-center justify-between text-[12px] font-bold">
                      <span>
                        {m.label} {active ? tr(lang, '· ● IN USE', '· ● KÄYTÖSSÄ') : ''}
                      </span>
                      <span className="font-mono text-[11px] opacity-80">{usage.localCommands} cmds</span>
                    </div>
                    <div className="text-[11px] text-[#959BA6] font-normal mt-0.5">
                      {tr(lang, m.descEn, m.descFi)}
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="flex justify-between items-center pt-1">
              <button
                type="button"
                onClick={onResetUsage}
                className="bg-[#181C24] border border-[#282E3B] rounded-[8px] px-3 py-1.5 text-[11px] font-semibold text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
              >
                {tr(lang, 'Reset counter', 'Nollaa laskuri')}
              </button>
              <span className="text-[11px] text-[#8B919D]">Orbi v1.2.0</span>
            </div>
          </>
        )}

        {/* ======================== LIVE & SAVED STEPS TAB ======================== */}
        {activeTab === 'steps' && (
          <>
            <div className="flex items-center justify-between">
              <div className="text-[12px] font-bold text-[#F1F3F5]">
                {viewingTrace
                  ? tr(lang, 'Saved Task Trace', 'Tallennettu vaiheloki')
                  : tr(lang, 'Live Activity Trace', 'Live-vaiheiden loki')}
              </div>
              <div className="font-mono text-[11px] font-semibold text-[#959BA6]">
                {displayedSteps.length} {tr(lang, 'steps', 'vaihetta')}
              </div>
            </div>

            {viewingTrace && (
              <div className="bg-[#121B20] border border-[#22AFC4]/45 rounded-[9px] px-2.5 py-1.5 flex items-center gap-1.5">
                <span className="text-[11px] font-semibold text-[#7DD3FC] truncate flex-1" title={viewingTrace.preview}>
                  {[viewingTrace.model, viewingTrace.ts].filter(Boolean).join(' · ')}
                </span>
                <button
                  type="button"
                  disabled={traceIdx < 0 || traceIdx >= savedTraces.length - 1}
                  onClick={() => onSelectTrace(savedTraces[traceIdx + 1] || null)}
                  className="bg-[#18232A] border border-[#273742] disabled:opacity-40 rounded-[6px] px-2 py-0.5 text-xs font-bold text-[#CBD5E1] hover:border-[#22AFC4] cursor-pointer"
                >
                  ‹
                </button>
                <button
                  type="button"
                  disabled={traceIdx <= 0}
                  onClick={() => onSelectTrace(savedTraces[traceIdx - 1] || null)}
                  className="bg-[#18232A] border border-[#273742] disabled:opacity-40 rounded-[6px] px-2 py-0.5 text-xs font-bold text-[#CBD5E1] hover:border-[#22AFC4] cursor-pointer"
                >
                  ›
                </button>
                <button
                  type="button"
                  onClick={() => onSelectTrace(null)}
                  className="bg-[#172013] border border-[#A3E635]/45 rounded-[6px] px-2 py-0.5 text-[10px] font-bold text-[#A3E635] hover:bg-[#1F2C1A] cursor-pointer"
                >
                  ← Live
                </button>
              </div>
            )}

            {displayedSteps.length === 0 ? (
              <div className="bg-[#14171E] border border-[#232833] rounded-[10px] p-4 text-[12px] text-[#959BA6] leading-relaxed">
                {tr(
                  lang,
                  'No tool steps yet. Send a command to watch live step streaming, or click any past answer with steps.',
                  'Ei vielä työkaluaskelia. Lähetä komento tai klikkaa aiempaa vastausta nähdäksesi vaiheet.'
                )}
              </div>
            ) : (
              <div className="flex flex-col gap-2">
                {displayedSteps.map((s, idx) => {
                  const isRun = s.status === 'running';
                  const isErr = s.status === 'error';
                  const badgeCls = isRun
                    ? 'text-[#FFB020] bg-[#FFB020]/15'
                    : isErr
                      ? 'text-[#EF4444] bg-[#EF4444]/15'
                      : 'text-[#B6FF00] bg-[#B6FF00]/15';
                  return (
                    <div
                      key={s.id}
                      className={`rounded-[10px] border p-2.5 flex flex-col gap-1.5 ${
                        isRun
                          ? 'bg-[#191610] border-[#FFB020]/45'
                          : 'bg-[#14171E] border-[#232833]'
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        <span
                          className={`w-[18px] h-[18px] rounded-full flex items-center justify-center text-[10px] font-extrabold shrink-0 mt-0.5 ${badgeCls}`}
                        >
                          {isRun ? '●' : isErr ? '✕' : '✓'}
                        </span>
                        <span className="text-[12px] font-semibold text-[#F1F3F5] flex-1 break-words">
                          {idx + 1}. {s.desc}
                        </span>
                        <span
                          className={`font-mono text-[11px] shrink-0 ${
                            isRun ? 'text-[#FFB020] font-bold' : 'text-[#8B919D]'
                          }`}
                        >
                          {isRun ? 'live…' : s.duration > 0 ? `${s.duration.toFixed(1)}s` : ''}
                        </span>
                      </div>
                      {s.cmd && (
                        <div className="ml-6 bg-[#0D1016] border border-[#202530] rounded-[6px] px-2 py-1 font-mono text-[11px] text-[#B7BECA] break-all">
                          {s.cmd}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {displayedSteps.length > 0 && (
              <div className="flex justify-between items-center pt-1">
                <button
                  type="button"
                  onClick={copyAllSteps}
                  className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-3 py-1 text-[11px] font-semibold text-[#C7CDD6] hover:border-[#A3E635]/55 hover:text-[#A3E635] cursor-pointer"
                >
                  {copiedTrace ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy trace', 'Kopioi loki')}
                </button>
                {!viewingTrace && savedTraces.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onSelectTrace(savedTraces[0])}
                    className="text-[11px] text-[#7DD3FC] hover:underline cursor-pointer"
                  >
                    {tr(lang, `View saved (${savedTraces.length})`, `Tallennetut (${savedTraces.length})`)}
                  </button>
                )}
              </div>
            )}
          </>
        )}

        {/* ======================== CHATS TAB ======================== */}
        {activeTab === 'chats' && (
          <>
            <div className="flex items-center justify-between">
              <div className="text-[11px] font-bold tracking-wider text-[#8B919D]">
                {tr(lang, 'SAVED CONVERSATIONS', 'TALLENNETUT KESKUSTELUT')} ({chats.length})
              </div>
              <button
                type="button"
                onClick={onNewChat}
                className="bg-[#172013] border border-[#A3E635]/45 text-[#A3E635] hover:bg-[#1F2B19] rounded-[7px] px-2.5 py-1 text-[11px] font-bold cursor-pointer"
              >
                + {tr(lang, 'New chat', 'Uusi chat')}
              </button>
            </div>
            {chats.length === 0 ? (
              <div className="bg-[#14171E] border border-[#232833] rounded-[10px] p-4 text-[12px] text-[#959BA6]">
                {tr(lang, 'No saved chats yet. Start typing to create one.', 'Ei vielä tallennettuja keskusteluja.')}
              </div>
            ) : (
              <div className="flex flex-col gap-1.5">
                {chats.map((c) => {
                  const active = c.id === activeChatId;
                  return (
                    <div
                      key={c.id}
                      onClick={() => onOpenChat(c.id)}
                      className={`rounded-[10px] border px-3 py-2 flex items-center gap-2 cursor-pointer transition-colors ${
                        active
                          ? 'bg-[#1A2215] border-[#A3E635]/45'
                          : 'bg-[#161A22] border-[#242A37] hover:border-[#3A404E]'
                      }`}
                    >
                      <div className="flex-1 min-w-0">
                        <div className="text-[12px] font-semibold text-[#F1F3F5] truncate">
                          {c.title || tr(lang, 'Untitled chat', 'Nimetön chat')}
                        </div>
                        <div className="text-[10px] text-[#8B919D] mt-0.5">
                          {c.started} · {c.msgs.length} {tr(lang, 'messages', 'viestiä')}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onDeleteChat(c.id);
                        }}
                        title={tr(lang, 'Delete chat', 'Poista chat')}
                        className="px-2 py-1 text-[11px] text-[#8B919D] hover:text-[#EF4444] hover:bg-[#232834] rounded cursor-pointer"
                      >
                        ✕
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}

        {/* ======================== HOME / SMART LIGHTS TAB ======================== */}
        {activeTab === 'home' && (
          <div className="bg-[#161A22] border border-[#242A37] rounded-[13px] p-3.5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold tracking-wider text-[#A3E635]">
                {tr(lang, 'IKEA TRÅDFRI LIGHTS', 'IKEA TRÅDFRI -VALOT')}
              </span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => onControlLights('all', 'on')}
                  className="bg-[#181C25] border border-[#282F3D] hover:border-[#A3E635]/50 hover:text-[#A3E635] rounded-[7px] px-2.5 py-1 text-[11px] font-semibold text-[#D6DBE3] cursor-pointer"
                >
                  {tr(lang, 'All On', 'Kaikki päälle')}
                </button>
                <button
                  type="button"
                  onClick={() => onControlLights('all', 'off')}
                  className="bg-[#181C25] border border-[#282F3D] hover:border-[#F59E0B]/50 hover:text-[#FCD34D] rounded-[7px] px-2.5 py-1 text-[11px] font-semibold text-[#D6DBE3] cursor-pointer"
                >
                  {tr(lang, 'All Off', 'Kaikki pois')}
                </button>
              </div>
            </div>

            <div className="text-[11px] text-[#A3E635]">
              {lights.filter((l) => l.on).length}/{lights.length}{' '}
              {tr(lang, 'devices on · synced with voice & Quick Bar', 'laitetta päällä · synkronoitu puheen kanssa')}
            </div>

            <div className="flex flex-col gap-2">
              {lights.map((light) => (
                <div
                  key={light.id}
                  className="bg-[#1E2126] border border-[#262A31] rounded-[10px] p-2.5 flex flex-col gap-2"
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-[12px] font-bold text-[#F1F3F5]">{light.name}</div>
                      <div className="text-[10px] text-[#8B919D]">{light.room}</div>
                    </div>
                    <button
                      type="button"
                      onClick={() => onControlLights(light.id, light.on ? 'off' : 'on')}
                      className={`w-16 py-1 rounded-[6px] text-[11px] font-extrabold border cursor-pointer transition-colors ${
                        light.on
                          ? 'bg-[#1C2E16] text-[#A3E635] border-[#A3E635]'
                          : 'bg-[#1A1D24] text-[#8B919D] border-[#262A31]'
                      }`}
                    >
                      {light.on ? tr(lang, 'ON', 'PÄÄLLÄ') : tr(lang, 'OFF', 'POIS')}
                    </button>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={light.on ? light.brightness : 0}
                      onChange={(e) => {
                        const val = Number(e.target.value);
                        onControlLights(light.id, val > 0 ? 'on' : 'off', val);
                      }}
                      className="orbi-slider flex-1"
                    />
                    <span className="font-mono text-[11px] font-bold text-[#959BA6] w-9 text-right tabular-nums">
                      {light.on ? light.brightness : 0}%
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ======================== SETTINGS TAB ======================== */}
        {activeTab === 'settings' && (
          <>
            <div className="bg-[#141821] border border-[#262C3A] rounded-[10px] p-1 grid grid-cols-4 gap-1">
              {(
                [
                  ['general', tr(lang, 'General', 'Yleiset')],
                  ['voice', tr(lang, 'Voice', 'Ääni')],
                  ['motion', tr(lang, 'Motion', 'Liike')],
                  ['remote', tr(lang, 'Remote', 'Etä')],
                ] as Array<[SettingsSubTab, string]>
              ).map(([k, lbl]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setSettingsSub(k)}
                  className={`py-1.5 rounded-[7px] text-[11px] font-semibold cursor-pointer transition-colors ${
                    settingsSub === k
                      ? 'bg-[#1A2215] border border-[#A3E635]/50 text-[#A3E635]'
                      : 'border border-transparent text-[#8B919D] hover:bg-[#1C212D] hover:text-[#F1F3F5]'
                  }`}
                >
                  {lbl}
                </button>
              ))}
            </div>

            {settingsSub === 'general' && (
              <div className="flex flex-col gap-2.5">
                <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex items-center justify-between">
                  <div>
                    <div className="text-[12px] font-bold text-[#F1F3F5]">{tr(lang, 'App look', 'Ulkoasu')}</div>
                    <div className="text-[11px] text-[#8B919D]">
                      {tr(lang, 'Modern Studio Dark Cockpit or Classic', 'Moderni Studio-tyyli tai Klassinen')}
                    </div>
                  </div>
                  <div className="bg-[#11141B] border border-[#262C38] rounded-[9px] p-0.5 flex">
                    {(['modern', 'classic'] as const).map((lk) => (
                      <button
                        key={lk}
                        type="button"
                        onClick={() => onUpdateConfig({ look: lk })}
                        className={`px-2.5 py-1 rounded-[7px] text-[11px] font-semibold capitalize cursor-pointer ${
                          config.look === lk ? 'bg-[#1A2215] text-[#A3E635]' : 'text-[#8B919D]'
                        }`}
                      >
                        {lk}
                      </button>
                    ))}
                  </div>
                </div>

                <label className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex items-center justify-between cursor-pointer">
                  <div>
                    <div className="text-[12px] font-bold text-[#F1F3F5]">
                      {tr(lang, 'Open my last chat on start', 'Avaa viimeisin chat käynnistyksessä')}
                    </div>
                    <div className="text-[11px] text-[#8B919D]">
                      {tr(lang, 'Automatically restores previous conversation', 'Palauttaa edellisen keskustelun')}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={config.reopenLastChat}
                    onChange={(e) => onUpdateConfig({ reopenLastChat: e.target.checked })}
                    className="accent-[#A3E635] w-4 h-4 cursor-pointer"
                  />
                </label>

                <label className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex items-center justify-between cursor-pointer">
                  <div>
                    <div className="text-[12px] font-bold text-[#F1F3F5]">
                      {tr(lang, 'Read typed replies aloud', 'Lue kirjoitetut vastaukset ääneen')}
                    </div>
                    <div className="text-[11px] text-[#8B919D]">
                      {tr(lang, 'Spoken queries are read automatically unless muted', 'Puhepyynnöt luetaan automaattisesti')}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={config.readTypedReplies}
                    onChange={(e) => onUpdateConfig({ readTypedReplies: e.target.checked })}
                    className="accent-[#A3E635] w-4 h-4 cursor-pointer"
                  />
                </label>
              </div>
            )}

            {settingsSub === 'voice' && (
              <div className="flex flex-col gap-2.5">
                <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex flex-col gap-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[12px] font-bold text-[#F1F3F5]">
                      {tr(lang, 'Speech speed', 'Puhenopeus')}
                    </span>
                    <span className="font-mono text-[11px] font-bold text-[#A3E635]">
                      {config.voiceRate.toFixed(2)}x
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0.7}
                    max={1.5}
                    step={0.05}
                    value={config.voiceRate}
                    onChange={(e) => onUpdateConfig({ voiceRate: Number(e.target.value) })}
                    className="orbi-slider w-full"
                  />

                  <div className="flex items-center gap-2 pt-1">
                    <span className="text-[11px] text-[#959BA6] w-24">English voice</span>
                    <select
                      value={config.voiceNameEn}
                      onChange={(e) => onUpdateConfig({ voiceNameEn: e.target.value })}
                      className="flex-1 min-w-0 bg-[#12151C] border border-[#262C38] rounded-[8px] px-2 py-1 text-[11px] text-[#F1F3F5]"
                    >
                      <option value="">System default</option>
                      {enVoices.map((v) => (
                        <option key={v.name} value={v.name}>
                          {v.name}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => onTestVoice('en')}
                      className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2.5 py-1 text-[11px] text-[#D6DBE3] hover:border-[#A3E635] cursor-pointer"
                    >
                      Test
                    </button>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-[#959BA6] w-24">Finnish voice</span>
                    <select
                      value={config.voiceNameFi}
                      onChange={(e) => onUpdateConfig({ voiceNameFi: e.target.value })}
                      className="flex-1 min-w-0 bg-[#12151C] border border-[#262C38] rounded-[8px] px-2 py-1 text-[11px] text-[#F1F3F5]"
                    >
                      <option value="">System default</option>
                      {fiVoices.map((v) => (
                        <option key={v.name} value={v.name}>
                          {v.name}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => onTestVoice('fi')}
                      className="bg-[#181C24] border border-[#282E3B] rounded-[7px] px-2.5 py-1 text-[11px] text-[#D6DBE3] hover:border-[#A3E635] cursor-pointer"
                    >
                      Test
                    </button>
                  </div>
                </div>

                <label className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex items-center justify-between cursor-pointer">
                  <div>
                    <div className="text-[12px] font-bold text-[#F1F3F5]">
                      {tr(lang, 'Hands-free voice (send immediately)', 'Hands-free puhe (lähetä heti)')}
                    </div>
                    <div className="text-[11px] text-[#8B919D]">
                      {tr(lang, 'Skip draft review and send speech straight away', 'Lähetä puhe suoraan ilman tarkistusta')}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={config.handsFreeVoice}
                    onChange={(e) => onUpdateConfig({ handsFreeVoice: e.target.checked })}
                    className="accent-[#A3E635] w-4 h-4 cursor-pointer"
                  />
                </label>

                <label className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex items-center justify-between cursor-pointer">
                  <div>
                    <div className="text-[12px] font-bold text-[#F1F3F5]">
                      {tr(lang, 'Use learned "Hey Orbi" voice profile', 'Käytä opittua "Hey Orbi" -ääniprofiilia')}
                    </div>
                    <div className="text-[11px] text-[#8B919D]">
                      {tr(lang, 'Saved speaker profile stays intact when toggled off', 'Tallennettu ääniprofiili säilyy poiskytkettynä')}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={config.wakeUseVoiceProfile}
                    onChange={(e) => onUpdateConfig({ wakeUseVoiceProfile: e.target.checked })}
                    className="accent-[#A3E635] w-4 h-4 cursor-pointer"
                  />
                </label>

                {/* Word Fixes */}
                <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex flex-col gap-2">
                  <div className="text-[11px] font-bold text-[#A3E635]">
                    {tr(lang, 'SPEECH WORD FIXES', 'PUHEEN SANAKORJAUKSET')}
                  </div>
                  <div className="flex gap-1.5">
                    <input
                      value={newHeard}
                      onChange={(e) => setNewHeard(e.target.value)}
                      placeholder={tr(lang, 'Heard word…', 'Kuultu sana…')}
                      className="flex-1 min-w-0 bg-[#12151C] border border-[#262C38] rounded-[7px] px-2 py-1 text-[11px] text-[#F1F3F5]"
                    />
                    <input
                      value={newReplacement}
                      onChange={(e) => setNewReplacement(e.target.value)}
                      placeholder={tr(lang, 'Fix to…', 'Korjaa →')}
                      className="flex-1 min-w-0 bg-[#12151C] border border-[#262C38] rounded-[7px] px-2 py-1 text-[11px] text-[#F1F3F5]"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (!newHeard.trim() || !newReplacement.trim()) return;
                        onUpdateConfig({
                          wordFixes: [
                            ...config.wordFixes,
                            { heard: newHeard.trim(), replacement: newReplacement.trim() },
                          ],
                        });
                        setNewHeard('');
                        setNewReplacement('');
                      }}
                      className="bg-[#A3E635] text-[#0B0C0E] rounded-[7px] px-2.5 py-1 text-[11px] font-bold cursor-pointer"
                    >
                      +
                    </button>
                  </div>
                  {config.wordFixes.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-0.5">
                      {config.wordFixes.map((wf, i) => (
                        <span
                          key={`${wf.heard}_${i}`}
                          className="inline-flex items-center gap-1.5 bg-[#181C24] border border-[#262C38] rounded-[7px] px-2 py-0.5 text-[11px] text-[#D6DBE3]"
                        >
                          <span className="text-[#8B919D]">{wf.heard}</span>
                          <span className="text-[#A3E635]">→</span>
                          <span>{wf.replacement}</span>
                          <button
                            type="button"
                            onClick={() =>
                              onUpdateConfig({
                                wordFixes: config.wordFixes.filter((_, idx) => idx !== i),
                              })
                            }
                            className="text-[#8B919D] hover:text-[#EF4444] cursor-pointer"
                          >
                            ✕
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {settingsSub === 'motion' && (
              <div className="flex flex-col gap-2.5">
                <label className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex items-center justify-between cursor-pointer">
                  <div>
                    <div className="text-[12px] font-bold text-[#F1F3F5]">
                      {tr(lang, 'Reduced motion', 'Vähennetty liike')}
                    </div>
                    <div className="text-[11px] text-[#8B919D]">
                      {tr(lang, 'Instant panels & calm non-spinning orb', 'Välittömät paneelit ja rauhallinen Orbi')}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={config.reducedMotion}
                    onChange={(e) => onUpdateConfig({ reducedMotion: e.target.checked })}
                    className="accent-[#A3E635] w-4 h-4 cursor-pointer"
                  />
                </label>

                <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3 flex flex-col gap-2">
                  <div className="flex justify-between text-[12px]">
                    <span className="font-bold text-[#F1F3F5]">{tr(lang, 'Orb glow intensity', 'Orbin hehku')}</span>
                    <span className="font-mono text-[#A3E635]">{config.orbGlowIntensity.toFixed(2)}x</span>
                  </div>
                  <input
                    type="range"
                    min={0.5}
                    max={1.4}
                    step={0.05}
                    value={config.orbGlowIntensity}
                    onChange={(e) => onUpdateConfig({ orbGlowIntensity: Number(e.target.value) })}
                    className="orbi-slider w-full"
                  />
                </div>
              </div>
            )}

            {settingsSub === 'remote' && (
              <div className="bg-[#161A22] border border-[#242A37] rounded-[12px] p-3.5 flex flex-col gap-3">
                <div className="text-[12px] font-bold text-[#A3E635]">Orbi Remote API</div>
                <div className="text-[11px] text-[#959BA6] leading-relaxed">
                  {tr(
                    lang,
                    'Orbi exposes /api/state, /api/send, /api/stop, and /api/new_chat with X-Orbi-Pin authentication for remote companion control.',
                    'Orbi tarjoaa /api/state-, /api/send-, /api/stop- ja /api/new_chat-rajapinnat X-Orbi-Pin-suojauksella.'
                  )}
                </div>
                <div className="flex items-center justify-between bg-[#11141B] border border-[#262C38] rounded-[9px] px-3 py-2">
                  <div>
                    <div className="text-[10px] text-[#8B919D] uppercase font-bold">Pairing PIN</div>
                    <div className="font-mono text-[16px] font-extrabold text-[#F1F3F5] tracking-widest">
                      {config.remotePin}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={onRegeneratePin}
                    className="bg-[#181C24] border border-[#282E3B] hover:border-[#A3E635] hover:text-[#A3E635] rounded-[8px] px-3 py-1.5 text-[11px] font-semibold text-[#D6DBE3] cursor-pointer"
                  >
                    {tr(lang, 'New PIN', 'Uusi PIN')}
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </aside>
  );
};
