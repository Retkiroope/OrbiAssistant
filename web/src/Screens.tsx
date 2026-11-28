// Full screens: Settings, Chats, Usage, Home, Steps. Same idea as the Android app: a screen with a back arrow.
import React, { useCallback, useEffect, useState } from 'react';
import { Icon } from './icons';
import { tr } from './lib/lang';
import type { Engine, ChatSummary, Home, QuickItem, Settings, Usage } from './bridge';
import type { LangCode, StepItem } from './types';

const C = { bg: '#0A0B0E', panel: '#12141A', raised: '#191C24', line: '#1E222D', lime: '#B8FF00', amber: '#FFB020', text: '#F1F3F7', muted: '#969EAE' };

export const Screen: React.FC<{ title: string; onBack: () => void; right?: React.ReactNode; children: React.ReactNode }> = ({ title, onBack, right, children }) => (
  <div className="fixed inset-0 z-40 flex flex-col orbi-slide-in" style={{ background: C.bg }}>
    <div className="flex items-center gap-1.5 px-3 py-2.5 border-b" style={{ borderColor: C.line, background: C.bg }}>
      <button type="button" onClick={onBack} className="w-9 h-9 rounded-full bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] flex items-center justify-center cursor-pointer" aria-label="Back">
        <Icon name="back" size={18} />
      </button>
      <div className="text-[17px] font-extrabold tracking-tight flex-1 pl-1">{title}</div>
      {right}
    </div>
    <div className="flex-1 min-h-0 overflow-y-auto select-text">
      <div className="max-w-[760px] mx-auto px-4 pb-10">{children}</div>
    </div>
  </div>
);

const Section: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="text-[11px] font-extrabold tracking-[1.2px] pt-6 pb-2" style={{ color: C.lime }}>{children}</div>
);

const Toggle: React.FC<{ label: string; hint?: string; value: boolean; onChange: (v: boolean) => void }> = ({ label, hint, value, onChange }) => (
  <div className="flex items-center gap-3 py-1.5">
    <div className="flex-1">
      <div className="text-[14.5px] font-medium">{label}</div>
      {hint && <div className="text-[12px]" style={{ color: C.muted }}>{hint}</div>}
    </div>
    <button type="button" role="switch" aria-checked={value} onClick={() => onChange(!value)}
      className="relative w-[46px] h-[26px] rounded-full cursor-pointer shrink-0" style={{ background: value ? C.lime : C.raised, border: `1px solid ${value ? C.lime : '#2B3140'}` }}>
      <span className="absolute top-[3px] w-[18px] h-[18px] rounded-full transition-all" style={{ left: value ? 24 : 3, background: value ? C.bg : C.muted }} />
    </button>
  </div>
);

const Btn: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement> & { primary?: boolean }> = ({ primary, className = '', ...p }) => (
  <button type="button" {...p}
    className={`h-[36px] px-4 rounded-[12px] text-[13px] font-bold cursor-pointer disabled:opacity-40 ${primary ? 'text-[#0A0B0E]' : 'text-[#F1F3F7] border border-[#2B3140] hover:border-[#B8FF00]/60'} ${className}`}
    style={primary ? { background: C.lime } : { background: C.raised }} />
);

const input = 'bg-[#12141A] border border-[#2B3140] focus:border-[#B8FF00] rounded-[12px] px-3 py-2 text-[14px] outline-none text-[#F1F3F7] placeholder-[#646C7C]';

// ------------------------------------------------------------------ Settings
const KeyField: React.FC<{ label: string; hint: string; mode: string; s: Settings; lang: LangCode; save: (mode: string, v: string) => void }> = ({ label, hint, mode, s, lang, save }) => {
  const [text, setText] = useState('');
  const st = s.keys[mode];
  return (
    <div className="py-1.5">
      <div className="text-[15px]">{label}</div>
      <div className="text-[12px]" style={{ color: C.muted }}>{hint}</div>
      <div className="flex gap-2 mt-1.5">
        <input type="password" value={text} onChange={(e) => setText(e.target.value)} className={`${input} flex-1 min-w-0`}
          placeholder={st?.has ? `${tr(lang, 'Saved', 'Tallennettu')} ✓ ${st.masked}` : 'API key'} />
        <Btn primary disabled={!text.trim()} onClick={() => { save(mode, text); setText(''); }}>{tr(lang, 'Save', 'Tallenna')}</Btn>
        {st?.has && <button type="button" onClick={() => save(mode, '')} className="w-10 h-9 rounded-full hover:bg-white/5 cursor-pointer" title={tr(lang, 'Remove key', 'Poista avain')}><Icon name="trash" size={18} className="mx-auto text-[#8A9099]" /></button>}
      </div>
    </div>
  );
};

export const SettingsScreen: React.FC<{ engine: Engine; lang: LangCode; muted: boolean; onBack: () => void; onLang: (l: LangCode) => void; onMute: () => void;
  quick: QuickItem[]; onQuick: (items: QuickItem[]) => void }> = ({ engine, lang, muted, onBack, onLang, onMute, quick, onQuick }) => {
  const [s, setS] = useState<Settings | null>(null);
  const [capturing, setCapturing] = useState(false);
  const [items, setItems] = useState<QuickItem[]>(quick);
  useEffect(() => { void engine.get_settings().then(setS); }, [engine]);
  const set = async (k: string, v: unknown) => setS(await engine.set_setting(k, v));
  const saveKey = async (mode: string, v: string) => { const keys = await engine.set_key(mode, v); setS((p) => (p ? { ...p, keys } : p)); };
  const captureKey = async () => { setCapturing(true); const name = await engine.capture_key(); setCapturing(false); setS((p) => (p ? { ...p, talkKey: name } : p)); };
  const saveItems = async (next: QuickItem[]) => { setItems(next); onQuick(await engine.save_quick_items(next)); };
  if (!s) return <Screen title={tr(lang, 'Settings', 'Asetukset')} onBack={onBack}><div className="pt-6" style={{ color: C.muted }}>…</div></Screen>;
  const perms: Array<[string, string]> = [['ask_once', tr(lang, 'Ask once per folder', 'Kysy kerran per kansio')], ['always_ask', tr(lang, 'Always ask', 'Kysy aina')],
    ['dont_ask', tr(lang, "Always allow (don't ask)", 'Salli aina (älä kysy)')], ['never', tr(lang, 'Never allow (block)', 'Älä koskaan salli (estä)')]];
  return (
    <Screen title={tr(lang, 'Settings', 'Asetukset')} onBack={onBack}>
      <Section>{tr(lang, 'AI KEYS', 'AI-AVAIMET')}</Section>
      <KeyField label={tr(lang, 'Gemini API key', 'Gemini API -avain')} hint={tr(lang, 'aistudio.google.com > Get API key (free).', 'aistudio.google.com > Get API key (ilmainen).')} mode="gemini" s={s} lang={lang} save={saveKey} />
      <KeyField label={tr(lang, 'OpenRouter API key', 'OpenRouter API -avain')} hint={tr(lang, 'openrouter.ai > Keys > Create key (free models).', 'openrouter.ai > Keys > Create key (ilmaiset mallit).')} mode="openrouter" s={s} lang={lang} save={saveKey} />
      <KeyField label={tr(lang, 'Claude API key (credits)', 'Claude API -avain (krediitit)')} hint={tr(lang, 'platform.claude.com > API keys. Each answer uses API credits.', 'platform.claude.com > API keys. Jokainen vastaus käyttää krediittejä.')} mode="claude" s={s} lang={lang} save={saveKey} />
      <div className="text-[12px] pt-2" style={{ color: C.muted }}>{tr(lang, 'Keys stay on this computer, in the Windows Credential Manager.', 'Avaimet pysyvät tällä koneella Windowsin Credential Managerissa.')}</div>

      <Section>{tr(lang, 'AI MODELS', 'AI-MALLIT')}</Section>
      <Toggle label={tr(lang, 'Free models only', 'Vain ilmaiset mallit')} hint={tr(lang, 'Hides the paid AIs.', 'Piilottaa maksulliset tekoälyt.')} value={s.free_only} onChange={(v) => void set('free_only', v)} />
      <Toggle label={tr(lang, 'Suggest a better model', 'Ehdota parempaa mallia')} value={s.smart_model_suggest} onChange={(v) => void set('smart_model_suggest', v)} />

      <Section>{tr(lang, 'LANGUAGE', 'KIELI')}</Section>
      <div className="flex gap-2">
        {(['en', 'fi'] as LangCode[]).map((l) => (
          <Btn key={l} primary={lang === l} onClick={() => onLang(l)}>{l === 'fi' ? 'Suomi' : 'English'}</Btn>
        ))}
      </div>

      <Section>{tr(lang, 'VOICE', 'ÄÄNI')}</Section>
      <Toggle label={tr(lang, 'Voice on', 'Ääni päällä')} value={!muted} onChange={onMute} />
      <Toggle label={tr(lang, 'Read typed replies too', 'Lue myös kirjoitettujen vastaukset')} hint={tr(lang, 'Off: only spoken questions are answered aloud.', 'Pois: vain puhutuille kysymyksille vastataan ääneen.')} value={s.read_typed_replies} onChange={(v) => void set('read_typed_replies', v)} />
      <div className="py-1.5">
        <div className="text-[15px]">{tr(lang, 'Speech speed', 'Puheen nopeus')} <span className="font-mono text-[13px]" style={{ color: C.muted }}>{s.speed > 0 ? `+${s.speed}` : s.speed}%</span></div>
        <input type="range" min={-30} max={40} value={s.speed}
          onChange={(e) => setS({ ...s, speed: Number(e.target.value) })}
          onMouseUp={(e) => void set('speed', Number((e.target as HTMLInputElement).value))}
          onTouchEnd={(e) => void set('speed', Number((e.target as HTMLInputElement).value))}
          onKeyUp={(e) => void set('speed', Number((e.target as HTMLInputElement).value))}
          className="orbi-slider w-full mt-1" />
      </div>

      <Section>{tr(lang, 'TALKING', 'PUHUMINEN')}</Section>
      <Toggle label={tr(lang, 'Check speech before sending', 'Tarkista puhe ennen lähetystä')} hint={tr(lang, 'Your words go in the text box first so you can fix them.', 'Sanat menevät ensin tekstikenttään, jotta voit korjata ne.')} value={s.review_speech} onChange={(v) => void set('review_speech', v)} />
      <div className="flex items-center gap-3 py-1.5">
        <div className="flex-1">
          <div className="text-[15px]">{tr(lang, 'Talk key', 'Puhenäppäin')}: <span className="font-mono">{s.talkKey}</span></div>
          <div className="text-[12px]" style={{ color: C.muted }}>{tr(lang, 'Hold it to talk, tap it to send the checked text.', 'Pidä pohjassa puhuaksesi, napauta lähettääksesi tarkistetun tekstin.')}</div>
        </div>
        <Btn disabled={capturing} onClick={() => void captureKey()}>{capturing ? tr(lang, 'Press a key…', 'Paina näppäintä…') : tr(lang, 'Change', 'Vaihda')}</Btn>
      </div>
      {s.mic && <div className="text-[13px]" style={{ color: C.muted }}>{tr(lang, 'Microphone', 'Mikrofoni')}: {s.mic}</div>}

      <Section>{tr(lang, 'PERMISSIONS', 'LUVAT')}</Section>
      <div className="text-[15px] pb-1">{tr(lang, 'When the AI wants to use a folder or run a command', 'Kun tekoäly haluaa käyttää kansiota tai ajaa komennon')}</div>
      <select value={s.permission_mode} onChange={(e) => void set('permission_mode', e.target.value)} className={`${input} w-full`}>
        {perms.map(([v, l]) => <option key={v} value={v} className="bg-[#16181D]">{l}</option>)}
      </select>
      {s.shared_edition && <Toggle label={tr(lang, 'Full shell access', 'Täysi komentorivin käyttö')} value={s.shell_access} onChange={(v) => void set('shell_access', v)} />}
      {s.always_allow.length > 0 && (
        <div className="flex items-center gap-2 pt-2 text-[12px]" style={{ color: C.muted }}>
          <span className="flex-1">{tr(lang, 'Always allowed', 'Aina sallittu')}: {s.always_allow.join(', ')}</span>
          <Btn onClick={() => void set('forget_always_allow', true)}>{tr(lang, 'Forget', 'Unohda')}</Btn>
        </div>
      )}

      <Section>{tr(lang, 'CHATS', 'KESKUSTELUT')}</Section>
      <Toggle label={tr(lang, 'Reopen the last chat on start', 'Avaa viimeisin keskustelu käynnistyksessä')} value={s.reopen_last_chat} onChange={(v) => void set('reopen_last_chat', v)} />

      <Section>{tr(lang, 'QUICK BAR', 'PIKAPALKKI')}</Section>
      <div className="text-[12px] pb-2" style={{ color: C.muted }}>{tr(lang, 'Buttons under the header. Each one sends its command, like typing it.', 'Painikkeet otsikon alla. Jokainen lähettää komentonsa kuin kirjoittaisit sen.')}</div>
      {items.map((it, i) => (
        <div key={it.id} className="flex gap-2 mb-2">
          <input value={it.label} onChange={(e) => setItems(items.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))} onBlur={() => void saveItems(items)} className={`${input} w-[110px]`} placeholder={tr(lang, 'Label', 'Nimi')} />
          <input value={it.cmd} onChange={(e) => setItems(items.map((x, j) => (j === i ? { ...x, cmd: e.target.value } : x)))} onBlur={() => void saveItems(items)} className={`${input} flex-1 min-w-0`} placeholder={tr(lang, 'Command', 'Komento')} />
          <select value={it.accent} onChange={(e) => void saveItems(items.map((x, j) => (j === i ? { ...x, accent: e.target.value as QuickItem['accent'] } : x)))} className={`${input} w-[90px]`}>
            {['neutral', 'lime', 'amber', 'cyan'].map((a) => <option key={a} value={a} className="bg-[#16181D]">{a}</option>)}
          </select>
          <button type="button" onClick={() => void saveItems(items.filter((_, j) => j !== i))} className="w-9 h-9 rounded-full hover:bg-white/5 cursor-pointer"><Icon name="trash" size={18} className="mx-auto text-[#8A9099]" /></button>
        </div>
      ))}
      <Btn onClick={() => setItems([...items, { id: `q_${Date.now()}`, label: '', cmd: '', accent: 'neutral' }])}>+ {tr(lang, 'Add button', 'Lisää painike')}</Btn>

      <Section>{tr(lang, 'ABOUT', 'TIETOJA')}</Section>
      <div className="text-[13px]" style={{ color: C.muted }}>Orbi {s.version} · WebView2</div>
      <div className="text-[12px] pt-1" style={{ color: C.muted }}>{tr(lang, 'Wake word, IKEA pairing, project folders and app names are still set in the old Orbi window.', 'Herätyssana, IKEA-yhdistäminen, projektikansiot ja sovellusnimet asetetaan vielä vanhassa Orbi-ikkunassa.')}</div>
    </Screen>
  );
};

// ------------------------------------------------------------------ Chats
export const ChatsScreen: React.FC<{ engine: Engine; lang: LangCode; onBack: () => void; onOpen: (id: string) => void }> = ({ engine, lang, onBack, onOpen }) => {
  const [list, setList] = useState<ChatSummary[] | null>(null);
  useEffect(() => { void engine.list_chats(50).then(setList); }, [engine]);
  return (
    <Screen title={tr(lang, 'Chats', 'Keskustelut')} onBack={onBack}>
      {list && list.length === 0 && <div className="pt-6 text-[14px]" style={{ color: C.muted }}>{tr(lang, 'No saved chats yet.', 'Ei tallennettuja keskusteluja.')}</div>}
      <div className="pt-3 flex flex-col gap-2">
        {(list ?? []).map((c) => (
          <div key={c.id} className="flex items-center rounded-[14px] border hover:bg-white/5" style={{ borderColor: C.line, background: C.panel }}>
            <button type="button" onClick={() => onOpen(c.id)} className="flex-1 min-w-0 text-left px-4 py-3 cursor-pointer">
              <div className="text-[15px] truncate">{c.title.split('  ·  ')[1] ?? c.title}</div>
              <div className="text-[12px]" style={{ color: C.muted }}>{c.title.split('  ·  ')[0]} · {c.count} {tr(lang, 'messages', 'viestiä')}</div>
            </button>
            <button type="button" onClick={async () => { await engine.delete_chat(c.id); setList((l) => (l ?? []).filter((x) => x.id !== c.id)); }}
              className="w-10 h-10 mr-1 rounded-full hover:bg-white/5 cursor-pointer" title={tr(lang, 'Delete', 'Poista')}><Icon name="trash" size={18} className="mx-auto text-[#8A9099]" /></button>
          </div>
        ))}
      </div>
    </Screen>
  );
};

// ------------------------------------------------------------------ Steps
export const StepsScreen: React.FC<{ lang: LangCode; steps: StepItem[]; onBack: () => void }> = ({ lang, steps, onBack }) => {
  const text = steps.map((s, i) => `${i + 1}. ${s.desc}${s.cmd ? ` [${s.cmd}]` : ''} (${s.status}${s.duration ? `, ${s.duration.toFixed(1)}s` : ''})`).join('\n');
  const [copied, setCopied] = useState(false);
  return (
    <Screen title={tr(lang, 'Live Activity Trace', 'Live-vaiheet')} onBack={onBack}
      right={<Btn onClick={() => { void navigator.clipboard?.writeText(text); setCopied(true); window.setTimeout(() => setCopied(false), 1200); }}>{copied ? tr(lang, 'Copied ✓', 'Kopioitu ✓') : tr(lang, 'Copy trace', 'Kopioi vaiheet')}</Btn>}>
      {steps.length === 0 && <div className="pt-6 text-[14px]" style={{ color: C.muted }}>{tr(lang, 'No steps yet. They show here while the AI works.', 'Ei vaiheita vielä. Ne näkyvät tässä, kun tekoäly työskentelee.')}</div>}
      <div className="pt-3 flex flex-col gap-1.5">
        {steps.map((s, i) => (
          <div key={s.id} className="flex items-start gap-3 rounded-[12px] px-3 py-2 border" style={{ borderColor: C.line, background: C.panel }}>
            <span className="w-[20px] h-[20px] rounded-full flex items-center justify-center text-[11px] font-extrabold shrink-0 mt-0.5"
              style={{ color: s.status === 'running' ? C.amber : s.status === 'error' ? '#EF4444' : C.lime, background: 'rgba(255,255,255,0.06)' }}>
              {s.status === 'running' ? '●' : s.status === 'error' ? '✕' : '✓'}
            </span>
            <div className="flex-1 min-w-0">
              <div className="text-[14px]">{i + 1}. {s.desc}</div>
              {s.cmd && <div className="text-[12px] font-mono truncate" style={{ color: C.muted }}>{s.cmd}</div>}
            </div>
            <span className="font-mono text-[12px]" style={{ color: C.muted }}>{s.status === 'running' ? 'live…' : s.duration > 0 ? `${s.duration.toFixed(1)}s` : ''}</span>
          </div>
        ))}
      </div>
    </Screen>
  );
};

// ------------------------------------------------------------------ Usage
const fmt = (n: unknown) => (typeof n === 'number' ? (Number.isInteger(n) ? n.toLocaleString() : n.toFixed(2)) : String(n ?? ''));

const Rows: React.FC<{ data: Record<string, any> | null | undefined }> = ({ data }) => {
  if (!data || Object.keys(data).length === 0) return <div className="text-[13px]" style={{ color: C.muted }}>–</div>;
  return (
    <div className="flex flex-col gap-1">
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="flex gap-3 text-[13px]">
          <span className="flex-1 min-w-0 truncate" style={{ color: C.muted }}>{k}</span>
          <span className="font-mono text-right">{v && typeof v === 'object' ? Object.entries(v).map(([a, b]) => `${a}: ${fmt(b)}`).join('  ') : fmt(v)}</span>
        </div>
      ))}
    </div>
  );
};

export const UsageScreen: React.FC<{ engine: Engine; lang: LangCode; onBack: () => void }> = ({ engine, lang, onBack }) => {
  const [u, setU] = useState<Usage | null>(null);
  const load = useCallback(() => { void engine.usage().then(setU); }, [engine]);
  useEffect(load, [load]);
  const card = (title: string, body: React.ReactNode) => (
    <div className="rounded-[14px] border p-4 mt-3" style={{ borderColor: C.line, background: C.panel }}>
      <div className="text-[13px] font-bold mb-2" style={{ color: C.lime }}>{title}</div>{body}
    </div>
  );
  const wins = u?.pro?.windows as Record<string, any> | undefined;
  return (
    <Screen title={tr(lang, 'Usage', 'Käyttö')} onBack={onBack} right={<button type="button" onClick={load} className="w-10 h-10 rounded-full hover:bg-white/5 cursor-pointer"><Icon name="refresh" size={20} className="mx-auto" /></button>}>
      {!u && <div className="pt-6" style={{ color: C.muted }}>…</div>}
      {u && (
        <>
          {card(tr(lang, 'Claude Pro limits', 'Claude Pro -rajat'), wins && Object.keys(wins).length ? (
            <div className="flex flex-col gap-2">
              {Object.entries(wins).map(([k, w]) => {
                const used = Math.round(((w?.used as number) ?? 0) * 100);
                return (
                  <div key={k}>
                    <div className="flex text-[13px]"><span className="flex-1" style={{ color: C.muted }}>{k.replace(/_/g, ' ')}</span><span className="font-mono">{used}%</span></div>
                    <div className="h-[6px] rounded-full mt-1" style={{ background: C.raised }}><div className="h-full rounded-full" style={{ width: `${Math.min(100, used)}%`, background: used > 85 ? '#EF4444' : C.lime }} /></div>
                  </div>
                );
              })}
            </div>
          ) : <Rows data={null} />)}
          {card(tr(lang, 'Claude API (credits)', 'Claude API (krediitit)'), (
            <div className="flex flex-col gap-1 text-[13px]">
              {(['today', 'month', 'all'] as const).map((p) => (
                <div key={p} className="flex"><span className="flex-1" style={{ color: C.muted }}>{p === 'today' ? tr(lang, 'Today', 'Tänään') : p === 'month' ? tr(lang, 'This month', 'Tämä kuukausi') : tr(lang, 'All time', 'Yhteensä')}</span>
                  <span className="font-mono">${fmt(u.claude?.[p]?.usd ?? 0)}</span></div>
              ))}
            </div>
          ))}
          {card('Gemini ' + tr(lang, 'today', 'tänään'), <Rows data={u.gemini} />)}
          {card('Antigravity ' + tr(lang, 'today', 'tänään'), <Rows data={u.antigravity} />)}
          {card('OpenCode ' + tr(lang, 'today', 'tänään'), <Rows data={u.opencode} />)}
          {card('Claude Pro ' + tr(lang, 'models today', 'mallit tänään'), <Rows data={u.pro_models} />)}
        </>
      )}
    </Screen>
  );
};

// ------------------------------------------------------------------ Home (lights)
export const HomeScreen: React.FC<{ engine: Engine; lang: LangCode; onBack: () => void }> = ({ engine, lang, onBack }) => {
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
  const load = useCallback(() => { setH(null); void engine.home_lights().then(applyHome); }, [engine, applyHome]);
  useEffect(load, [load]);
  const act = async (action: string, target: string, brightness?: number) => {
    await engine.home_control(action, target, brightness ?? null);
    applyHome(await engine.home_lights());
  };
  return (
    <Screen title={tr(lang, 'Home', 'Koti')} onBack={onBack} right={<button type="button" onClick={load} className="w-10 h-10 rounded-full hover:bg-white/5 cursor-pointer"><Icon name="refresh" size={20} className="mx-auto" /></button>}>
      {!h && <div className="pt-6" style={{ color: C.muted }}>…</div>}
      {h && !h.ok && <div className="pt-6 text-[14px]" style={{ color: C.muted }}>{h.error || tr(lang, 'Lights are not available.', 'Valot eivät ole saatavilla.')}</div>}
      {h?.ok && (
        <div className="pt-3 flex flex-col gap-2">
          <div className="flex gap-2">
            <Btn primary onClick={() => void act('on', 'all')}>{tr(lang, 'All on', 'Kaikki päälle')}</Btn>
            <Btn onClick={() => void act('off', 'all')}>{tr(lang, 'All off', 'Kaikki pois')}</Btn>
          </div>
          {(h.groups ?? []).map((g) => (
            <div key={`g${g.id}`} className="flex items-center gap-3 rounded-[14px] border px-4 py-3" style={{ borderColor: C.line, background: C.panel }}>
              <div className="flex-1"><div className="text-[15px]">{g.name}</div><div className="text-[12px]" style={{ color: C.muted }}>{tr(lang, 'Room', 'Huone')}</div></div>
              <Btn primary={g.on} onClick={() => void act(g.on ? 'off' : 'on', g.name)}>{g.on ? tr(lang, 'On', 'Päällä') : tr(lang, 'Off', 'Pois')}</Btn>
            </div>
          ))}
          {(h.lights ?? []).map((l) => {
            const key = String(l.id);
            const val = levels[key] ?? l.brightness ?? 50;
            return (
              <div key={`l${l.id}`} className="rounded-[14px] border px-4 py-3" style={{ borderColor: C.line, background: C.panel }}>
                <div className="flex items-center gap-3">
                  <div className="flex-1 text-[15px]">{l.name}{l.brightness != null ? <span className="ml-2 text-[12px] font-mono" style={{ color: C.muted }}>{val}%</span> : null}</div>
                  <Btn primary={l.on} onClick={() => void act(l.on ? 'off' : 'on', l.name)}>{l.on ? tr(lang, 'On', 'Päällä') : tr(lang, 'Off', 'Pois')}</Btn>
                </div>
                {l.brightness != null && (
                  <input type="range" min={1} max={100} value={val} className="orbi-slider w-full mt-2"
                    onChange={(e) => setLevels((p) => ({ ...p, [key]: Number(e.target.value) }))}
                    onMouseUp={(e) => void act('on', l.name, Number((e.target as HTMLInputElement).value))}
                    onTouchEnd={(e) => void act('on', l.name, Number((e.target as HTMLInputElement).value))}
                    onKeyUp={(e) => void act('on', l.name, Number((e.target as HTMLInputElement).value))} />
                )}
              </div>
            );
          })}
        </div>
      )}
    </Screen>
  );
};
