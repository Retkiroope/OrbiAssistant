// Right Side Panel for Windows desktop Orbi — matches the organized desktop Python split layout
// (Models/Usage | Steps | Chats | Home | Settings with General / Voice / AI & PC / Quick Bar sub-tabs)
// while keeping silky WebView2 Tactile Nocturne graphics and animations.
import React, { useCallback, useEffect, useState } from 'react';
import { Icon } from './icons';
import { tr } from './lib/lang';
import type { Engine, ChatSummary, Home, QuickItem, Settings, Usage } from './bridge';
import type { LangCode, StepItem } from './types';

export type PanelTab = 'usage' | 'steps' | 'chats' | 'home' | 'settings';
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
}> = ({ label, hint, mode, s, lang, save }) => {
  const [text, setText] = useState('');
  const st = s.keys[mode];
  return (
    <div className="flex flex-col gap-1">
      <div className="text-[13px] font-semibold text-[#F1F3F7]">{label}</div>
      <div className="text-[11.5px] text-[#969EAE]">{hint}</div>
      <div className="flex gap-1.5 mt-1">
        <input
          type="password"
          value={text}
          onChange={(e) => setText(e.target.value)}
          className={`${inputCls} flex-1 min-w-0`}
          placeholder={st?.has ? `${tr(lang, 'Saved', 'Tallennettu')} ✓ ${st.masked}` : 'API key'}
        />
        <Btn
          primary
          disabled={!text.trim()}
          onClick={() => {
            save(mode, text);
            setText('');
          }}
        >
          {tr(lang, 'Save', 'Tallenna')}
        </Btn>
        {st?.has && (
          <button
            type="button"
            onClick={() => save(mode, '')}
            className="w-[34px] h-[34px] rounded-[11px] bg-[#191C24] border border-[#2B3140] hover:border-[#FF5A6E] text-[#969EAE] hover:text-[#FF5A6E] flex items-center justify-center cursor-pointer"
            title={tr(lang, 'Remove key', 'Poista avain')}
          >
            <Icon name="trash" size={15} />
          </button>
        )}
      </div>
    </div>
  );
};

const SettingsBody: React.FC<{
  engine: Engine;
  lang: LangCode;
  muted: boolean;
  onLang: (l: LangCode) => void;
  onMute: () => void;
  quick: QuickItem[];
  onQuick: (items: QuickItem[]) => void;
  initialSub?: SettingsSubTab;
}> = ({ engine, lang, muted, onLang, onMute, quick, onQuick, initialSub = 'general' }) => {
  const [sub, setSub] = useState<SettingsSubTab>(initialSub);
  const [s, setS] = useState<Settings | null>(null);
  const [capturing, setCapturing] = useState(false);
  const [items, setItems] = useState<QuickItem[]>(quick);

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
    const name = await engine.capture_key();
    setCapturing(false);
    setS((p) => (p ? { ...p, talkKey: name } : p));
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
            <SectionLabel>{tr(lang, 'START', 'KÄYNNISTYS')}</SectionLabel>
            <Card>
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
            <SectionLabel>{tr(lang, 'ABOUT', 'TIETOJA')}</SectionLabel>
            <Card>
              <div className="text-[13px] font-semibold text-[#F1F3F7]">Orbi v{s.version} · Desktop WebView2</div>
              <div className="text-[11.5px] text-[#969EAE] leading-relaxed">
                {tr(
                  lang,
                  'Wake word, IKEA pairing, project folders and app aliases are still configurable in the classic Orbi.pyw window.',
                  'Herätyssana, IKEA-paritus, projektikansiot ja sovellusaliakset voi vielä säätää klassisessa Orbi.pyw-ikkunassa.'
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
                <div className="flex items-center justify-between text-[13px] font-semibold">
                  <span>{tr(lang, 'Speech speed', 'Puheen nopeus')}</span>
                  <span className="font-mono text-[12px] text-[#B8FF00]">
                    {s.speed > 0 ? `+${s.speed}` : s.speed}%
                  </span>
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
              />
              <KeyField
                label={tr(lang, 'OpenRouter API key', 'OpenRouter API -avain')}
                hint="openrouter.ai → Keys → Create key"
                mode="openrouter"
                s={s}
                lang={lang}
                save={saveKey}
              />
              <KeyField
                label={tr(lang, 'Claude API key (credits)', 'Claude API -avain')}
                hint="platform.claude.com → API keys"
                mode="claude"
                s={s}
                lang={lang}
                save={saveKey}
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
        </div>
      )}

      {sub === 'quick' && (
        <div className="flex flex-col gap-3 orbi-fade-in">
          <div>
            <SectionLabel>{tr(lang, 'QUICK BAR SHORTCUTS', 'PIKAPALKIN PAINIKKEET')}</SectionLabel>
            <Card>
              <div className="text-[12px] text-[#969EAE]">
                {tr(
                  lang,
                  'One-click shortcuts shown right above your chat. Chain commands with commas or "and".',
                  'Yhden klikkauksen pikakomennot chatin yläpuolella.'
                )}
              </div>
              <div className="flex flex-col gap-2">
                {items.map((it, i) => (
                  <div key={it.id} className="flex gap-1.5 items-center">
                    <input
                      value={it.label}
                      onChange={(e) =>
                        setItems(items.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))
                      }
                      onBlur={() => void saveItems(items)}
                      className={`${inputCls} w-[96px]`}
                      placeholder={tr(lang, 'Label', 'Nimi')}
                    />
                    <input
                      value={it.cmd}
                      onChange={(e) =>
                        setItems(items.map((x, j) => (j === i ? { ...x, cmd: e.target.value } : x)))
                      }
                      onBlur={() => void saveItems(items)}
                      className={`${inputCls} flex-1 min-w-0`}
                      placeholder={tr(lang, 'Command', 'Komento')}
                    />
                    <select
                      value={it.accent}
                      onChange={(e) =>
                        void saveItems(
                          items.map((x, j) => (j === i ? { ...x, accent: e.target.value as QuickItem['accent'] } : x))
                        )
                      }
                      className={`${inputCls} w-[76px] px-1.5`}
                    >
                      {['neutral', 'lime', 'amber', 'cyan'].map((a) => (
                        <option key={a} value={a} className="bg-[#12141A]">
                          {a}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => void saveItems(items.filter((_, j) => j !== i))}
                      className="w-8 h-8 rounded-[10px] hover:bg-[#191C24] text-[#969EAE] hover:text-[#FF5A6E] flex items-center justify-center cursor-pointer shrink-0"
                    >
                      <Icon name="trash" size={15} />
                    </button>
                  </div>
                ))}
              </div>
              <Btn
                primary
                onClick={() =>
                  setItems([...items, { id: `q_${Date.now()}`, label: '', cmd: '', accent: 'lime' }])
                }
              >
                + {tr(lang, 'Add shortcut', 'Lisää pikakomento')}
              </Btn>
            </Card>
          </div>
        </div>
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
  const text = steps
    .map(
      (s, i) =>
        `${i + 1}. ${s.desc}${s.cmd ? ` [${s.cmd}]` : ''} (${s.status}${s.duration ? `, ${s.duration.toFixed(1)}s` : ''})`
    )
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
          {steps.map((s, i) => (
            <div
              key={s.id}
              className="flex items-start gap-2.5 rounded-[13px] px-3 py-2.5 border border-[#1E222D] bg-[#161922]"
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
                <div className="text-[13px] font-medium text-[#F1F3F7]">
                  {i + 1}. {s.desc}
                </div>
                {s.cmd && <div className="text-[11.5px] font-mono text-[#969EAE] truncate mt-0.5">{s.cmd}</div>}
              </div>
              <span className="font-mono text-[11.5px] text-[#969EAE] shrink-0">
                {s.status === 'running' ? 'live…' : s.duration > 0 ? `${s.duration.toFixed(1)}s` : ''}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

// ------------------------------------------------------------------ Usage / Models Body
const fmt = (n: unknown) =>
  typeof n === 'number' ? (Number.isInteger(n) ? n.toLocaleString() : n.toFixed(2)) : String(n ?? '');

const Rows: React.FC<{ data: Record<string, any> | null | undefined }> = ({ data }) => {
  if (!data || Object.keys(data).length === 0) return <div className="text-[12.5px] text-[#646C7C]">–</div>;
  return (
    <div className="flex flex-col gap-1.5">
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="flex gap-3 text-[12.5px]">
          <span className="flex-1 min-w-0 truncate text-[#969EAE]">{k}</span>
          <span className="font-mono text-[#F1F3F7] text-right">
            {v && typeof v === 'object'
              ? Object.entries(v)
                  .map(([a, b]) => `${a}: ${fmt(b)}`)
                  .join('  ')
              : fmt(v)}
          </span>
        </div>
      ))}
    </div>
  );
};

const UsageBody: React.FC<{ engine: Engine; lang: LangCode }> = ({ engine, lang }) => {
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

  return (
    <div className="flex flex-col gap-3 orbi-fade-in">
      <div className="flex items-center justify-between">
        <SectionLabel>{tr(lang, 'MODELS & USAGE', 'MALLIT & KÄYTTÖ')}</SectionLabel>
        <button
          type="button"
          onClick={load}
          className="h-7 px-2.5 rounded-[10px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] text-[11px] font-semibold text-[#969EAE] hover:text-[#B8FF00] inline-flex items-center gap-1 cursor-pointer"
        >
          <Icon name="refresh" size={13} />
          {tr(lang, 'Refresh', 'Päivitä')}
        </button>
      </div>

      <Card>
        <div className="text-[12px] font-extrabold text-[#B8FF00]">{tr(lang, 'Claude Pro Limits', 'Claude Pro -rajat')}</div>
        {wins && Object.keys(wins).length ? (
          <div className="flex flex-col gap-2.5">
            {Object.entries(wins).map(([k, w]) => {
              const used = Math.round(((w?.used as number) ?? 0) * 100);
              const resetIso = typeof w?.resets === 'string' ? w.resets : null;
              const resetLabel = resetIso
                ? (() => {
                    const d = new Date(resetIso);
                    return Number.isNaN(d.getTime())
                      ? resetIso
                      : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                  })()
                : null;
              return (
                <div key={k}>
                  <div className="flex items-baseline gap-2 text-[12.5px]">
                    <span className="flex-1 text-[#969EAE]">{k.replace(/_/g, ' ')}</span>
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
          <Rows data={null} />
        )}
      </Card>

      <Card>
        <div className="text-[12px] font-extrabold text-[#FFB020]">{tr(lang, 'Claude API Credits', 'Claude API -krediitit')}</div>
        <div className="flex flex-col gap-1.5 text-[12.5px]">
          {(['today', 'month', 'all'] as const).map((p) => (
            <div key={p} className="flex">
              <span className="flex-1 text-[#969EAE]">
                {p === 'today' ? tr(lang, 'Today', 'Tänään') : p === 'month' ? tr(lang, 'This month', 'Tämä kuukausi') : tr(lang, 'All time', 'Yhteensä')}
              </span>
              <span className="font-mono font-semibold text-[#F1F3F7]">${fmt(u.claude?.[p]?.usd ?? 0)}</span>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <div className="text-[12px] font-extrabold text-[#38BDF8]">Gemini {tr(lang, 'Today', 'Tänään')}</div>
        <Rows data={u.gemini} />
      </Card>
      <Card>
        <div className="text-[12px] font-extrabold text-[#B8FF00]">Antigravity {tr(lang, 'Today', 'Tänään')}</div>
        <Rows data={u.antigravity} />
      </Card>
      <Card>
        <div className="text-[12px] font-extrabold text-[#FFB020]">OpenCode {tr(lang, 'Today', 'Tänään')}</div>
        <Rows data={u.opencode} />
      </Card>
      <Card>
        <div className="text-[12px] font-extrabold text-[#969EAE]">Claude Pro {tr(lang, 'Models Today', 'Mallit tänään')}</div>
        <Rows data={u.pro_models} />
      </Card>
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

  const act = async (action: string, target: string, brightness?: number) => {
    await engine.home_control(action, target, brightness ?? null);
    applyHome(await engine.home_lights());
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
  engine: Engine;
  lang: LangCode;
  muted: boolean;
  steps: StepItem[];
  quick: QuickItem[];
  onSelectTab: (t: PanelTab) => void;
  onClose: () => void;
  onLang: (l: LangCode) => void;
  onMute: () => void;
  onQuick: (items: QuickItem[]) => void;
  onOpenChat: (id: string) => void;
}> = ({
  open,
  tab,
  settingsSub = 'general',
  engine,
  lang,
  muted,
  steps,
  quick,
  onSelectTab,
  onClose,
  onLang,
  onMute,
  onQuick,
  onOpenChat,
}) => {
  const tabs: Array<{ id: PanelTab; label: string }> = [
    { id: 'usage', label: tr(lang, 'Models', 'Mallit') },
    { id: 'steps', label: tr(lang, 'Steps', 'Vaiheet') },
    { id: 'chats', label: tr(lang, 'Chats', 'Chatit') },
    { id: 'home', label: tr(lang, 'Home', 'Koti') },
    { id: 'settings', label: tr(lang, 'Settings', 'Asetukset') },
  ];

  if (!open) return null;

  return (
    <aside className="fixed inset-0 z-40 md:static md:inset-auto md:w-[430px] lg:w-[465px] shrink-0 h-full flex flex-col bg-[#12141A] md:rounded-[18px] border border-[#1E222D] overflow-hidden orbi-slide-in shadow-2xl">
      {/* Top Segmented Panel Tabs — matches the old Python desktop side panel */}
      <div className="flex items-center gap-1 px-3 py-2.5 border-b border-[#1E222D] bg-[#0F1117] shrink-0">
        {tabs.map((t) => {
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => onSelectTab(t.id)}
              className={`px-2.5 h-[30px] rounded-[11px] text-[12px] font-bold cursor-pointer transition-colors ${
                active
                  ? 'bg-[#1D2808] border border-[#B8FF00]/55 text-[#B8FF00]'
                  : 'border border-transparent text-[#969EAE] hover:bg-[#191C24] hover:text-[#F1F3F7]'
              }`}
            >
              {t.label}
            </button>
          );
        })}
        <div className="flex-1" />
        <button
          type="button"
          onClick={onClose}
          title="Close (Esc)"
          className="w-8 h-8 rounded-[10px] text-[#969EAE] hover:bg-[#191C24] hover:text-[#F1F3F7] flex items-center justify-center cursor-pointer text-[14px]"
        >
          ✕
        </button>
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 min-h-0 overflow-y-auto p-3.5 select-text">
        {tab === 'usage' && <UsageBody engine={engine} lang={lang} />}
        {tab === 'steps' && <StepsBody lang={lang} steps={steps} />}
        {tab === 'chats' && <ChatsBody engine={engine} lang={lang} onOpen={onOpenChat} />}
        {tab === 'home' && <HomeBody engine={engine} lang={lang} />}
        {tab === 'settings' && (
          <SettingsBody
            engine={engine}
            lang={lang}
            muted={muted}
            onLang={onLang}
            onMute={onMute}
            quick={quick}
            onQuick={onQuick}
            initialSub={settingsSub}
          />
        )}
      </div>
    </aside>
  );
};
