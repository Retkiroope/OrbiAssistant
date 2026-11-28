import type { ActiveTimer, LangCode, OrbiConfig, QuickBarItem, SidePanelTab, SmartLight, StepItem } from '../types';
import { findMatchingCombo, isAllLocalSteps, normalizeStep, splitCombo } from './combos';
import { formatMmSs, tr } from './lang';

export interface FastCommandContext {
  config: OrbiConfig;
  lights: SmartLight[];
  timers: ActiveTimer[];
  quickItems: QuickBarItem[];
  onSetVolume: (vol: number) => void;
  onToggleMedia: (action: 'play_pause' | 'next' | 'previous' | 'stop') => string;
  onAddTimer: (label: string, seconds: number) => void;
  onCancelTimers: () => number;
  onControlLights: (target: string, action: 'on' | 'off' | 'toggle', brightness?: number) => string;
  onAddNote: (note: string) => void;
  onForgetNote: (query: string) => boolean;
  onUiAction: (action: SidePanelTab | 'mute_voice' | 'unmute_voice') => void;
  onStep?: (step: StepItem) => void;
}

const POLITE_RE =
  /^(?:hey\s+orbi[\s,]+|orbi[\s,]+)?(?:please\s+|plz\s+|can\s+you\s+|can\s+u\s+|could\s+you\s+|could\s+u\s+|would\s+you\s+|voisitko\s+|voitko\s+|ole\s+hyvä\s+ja\s+)+/i;
const TRAIL_POLITE_RE = /[\s,]+(?:please|plz|thanks|thank you|kiitos)[.!?]*$/i;

function fmtNum(val: number): string {
  if (Math.abs(val - Math.round(val)) < 1e-9) {
    return Math.round(val)
      .toLocaleString('en-US')
      .replace(/,/g, ' ');
  }
  return val
    .toFixed(4)
    .replace(/0+$/, '')
    .replace(/\.$/, '');
}

// Recursive-descent safe arithmetic evaluator (no eval/Function)
function safeEvaluateMath(expr: string): number | null {
  const tokens: string[] = [];
  let i = 0;
  while (i < expr.length) {
    const ch = expr[i];
    if (/\s/.test(ch)) {
      i++;
      continue;
    }
    if (/[0-9.]/.test(ch)) {
      let num = '';
      while (i < expr.length && /[0-9.]/.test(expr[i])) {
        num += expr[i++];
      }
      if (!/^\d*(?:\.\d+)?$/.test(num) || num === '.') return null;
      tokens.push(num);
      continue;
    }
    if ('+-*/()%^'.includes(ch)) {
      tokens.push(ch);
      i++;
      continue;
    }
    return null;
  }

  let pos = 0;
  function parseExpr(): number {
    let left = parseTerm();
    while (pos < tokens.length && (tokens[pos] === '+' || tokens[pos] === '-')) {
      const op = tokens[pos++];
      const right = parseTerm();
      left = op === '+' ? left + right : left - right;
    }
    return left;
  }

  function parseTerm(): number {
    let left = parsePower();
    while (pos < tokens.length && (tokens[pos] === '*' || tokens[pos] === '/' || tokens[pos] === '%')) {
      const op = tokens[pos++];
      const right = parsePower();
      if (op === '*') left *= right;
      else if (op === '/') {
        if (right === 0) throw new Error('div0');
        left /= right;
      } else {
        left %= right;
      }
    }
    return left;
  }

  function parsePower(): number {
    let base = parseUnary();
    if (pos < tokens.length && tokens[pos] === '^') {
      pos++;
      const exp = parsePower();
      if (Math.abs(exp) > 100 || Math.abs(base) > 1e6) throw new Error('overflow');
      base = Math.pow(base, exp);
    }
    return base;
  }

  function parseUnary(): number {
    if (tokens[pos] === '+') {
      pos++;
      return parseUnary();
    }
    if (tokens[pos] === '-') {
      pos++;
      return -parseUnary();
    }
    return parsePrimary();
  }

  function parsePrimary(): number {
    const tok = tokens[pos];
    if (tok === '(') {
      pos++;
      const val = parseExpr();
      if (tokens[pos] !== ')') throw new Error('paren');
      pos++;
      return val;
    }
    if (tok !== undefined && /^\d*(?:\.\d+)?$/.test(tok)) {
      pos++;
      return Number(tok);
    }
    throw new Error('unexpected');
  }

  try {
    const val = parseExpr();
    if (pos !== tokens.length || !Number.isFinite(val)) return null;
    return val;
  } catch {
    return null;
  }
}

function parseDurationSecs(low: string): number {
  const re =
    /(\d+(?:[.,]\d+)?)[\s-]*(hours?|hrs?|h|tuntia|tunti|tunnin|minutes?|mins?|m|minuuttia|minuutti|minuutin|seconds?|secs?|s|sekuntia|sekunti|sekunnin)\b/gi;
  let total = 0;
  let match: RegExpExecArray | null;
  while ((match = re.exec(low)) !== null) {
    const val = parseFloat(match[1].replace(',', '.'));
    const unit = match[2].toLowerCase();
    if (unit.startsWith('h') || unit.startsWith('tunt')) total += val * 3600;
    else if (unit.startsWith('m')) total += val * 60;
    else total += val;
  }
  return Math.round(total);
}

function tryMathOrConvert(low: string, cfg: OrbiConfig): string | null {
  const lang: LangCode = cfg.lang;

  // Percentage: "15% of 280"
  const mPct = low.match(
    /^(?:what(?:'?s| is)\s+|calculate\s+|paljonko\s+on\s+)?(\d+(?:[.,]\d+)?)\s*(?:%|percent|prosenttia)\s+(?:of|luvusta)\s+(\d+(?:[.,]\d+)?)$/
  );
  if (mPct) {
    const p = parseFloat(mPct[1].replace(',', '.'));
    const base = parseFloat(mPct[2].replace(',', '.'));
    return `${fmtNum(p)}% of ${fmtNum(base)} = ${fmtNum((base * p) / 100)}.`;
  }

  // Currency USD <-> EUR
  const rate = cfg.usdToEur || 0.87;
  const mCur = low.match(
    /^(?:what(?:'?s| is)\s+|convert\s+|paljonko\s+on\s+)?(?:\$\s*(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s*(usd|dollars?|dollaria|eur|euros?|euroa|€))\s*(?:to|in|as|->|euroina|dollareina)\s*(eur|euros?|euroina|€|usd|dollars?|dollareina|\$)?$/
  );
  if (mCur) {
    const amt = parseFloat((mCur[1] ?? mCur[2]).replace(',', '.'));
    const src = mCur[1] ? 'usd' : mCur[3];
    const dst = mCur[4] ?? '';
    const srcIsUsd = src.startsWith('usd') || src.startsWith('dollar') || src === '$';
    const dstIsEur = dst.startsWith('eur') || dst.startsWith('€') || low.includes('euroina');
    const dstIsUsd = dst.startsWith('usd') || dst.startsWith('dollar') || dst === '$' || low.includes('dollareina');
    if (srcIsUsd && (dstIsEur || !dstIsUsd)) {
      const eur = amt * rate;
      return tr(lang, `$${amt.toFixed(2)} ≈ €${eur.toFixed(2)} (rate ${rate.toFixed(2)}).`, `${amt.toFixed(2)} USD ≈ ${eur.toFixed(2)} EUR (kurssi ${rate.toFixed(2)}).`);
    }
    if (!srcIsUsd && (dstIsUsd || !dstIsEur)) {
      const usd = rate ? amt / rate : 0;
      return tr(lang, `€${amt.toFixed(2)} ≈ $${usd.toFixed(2)} (rate ${rate.toFixed(2)}).`, `${amt.toFixed(2)} EUR ≈ ${usd.toFixed(2)} USD (kurssi ${rate.toFixed(2)}).`);
    }
  }

  // Unit conversions
  const mUnit = low.match(
    /^(?:what(?:'?s| is)\s+|convert\s+)?(-?\d+(?:[.,]\d+)?)\s*°?\s*(km|kilometers?|kilometres?|mi|miles?|kg|kilograms?|kiloa|lbs?|pounds?|cm|in|inch|inches|m|meters?|metres?|ft|feet|foot|c|celsius|f|fahrenheit)\s+(?:to|in|as)\s+°?(km|kilometers?|kilometres?|mi|miles?|kg|kilograms?|kiloa|lbs?|pounds?|cm|in|inch|inches|m|meters?|metres?|ft|feet|foot|c|celsius|f|fahrenheit)$/
  );
  if (mUnit) {
    const v = parseFloat(mUnit[1].replace(',', '.'));
    const norm = (u: string) => {
      if (u.startsWith('km') || u.startsWith('kilom')) return 'km';
      if (u.startsWith('mi')) return 'mi';
      if (u.startsWith('kg') || u.startsWith('kilo')) return 'kg';
      if (u.startsWith('lb') || u.startsWith('pound')) return 'lb';
      if (u === 'cm') return 'cm';
      if (u.startsWith('in')) return 'in';
      if (u.startsWith('m')) return 'm';
      if (u.startsWith('ft') || (u.startsWith('f') && u !== 'f' && u !== 'fahrenheit')) return 'ft';
      if (u === 'c' || u === 'celsius') return 'c';
      if (u === 'f' || u === 'fahrenheit') return 'f';
      return u;
    };
    const key = `${norm(mUnit[2])}->${norm(mUnit[3])}`;
    const conv: Record<string, (x: number) => number> = {
      'km->mi': (x) => x * 0.621371,
      'mi->km': (x) => x * 1.60934,
      'kg->lb': (x) => x * 2.20462,
      'lb->kg': (x) => x * 0.453592,
      'cm->in': (x) => x / 2.54,
      'in->cm': (x) => x * 2.54,
      'm->ft': (x) => x * 3.28084,
      'ft->m': (x) => x * 0.3048,
      'c->f': (x) => (x * 9) / 5 + 32,
      'f->c': (x) => ((x - 32) * 5) / 9,
    };
    if (conv[key]) {
      return `${fmtNum(v)} ${norm(mUnit[2])} = ${fmtNum(conv[key](v))} ${norm(mUnit[3])}.`;
    }
  }

  // Pure arithmetic
  const expr = low
    .replace(/^(?:what(?:'?s| is)\s+|calculate\s+|calc\s+|compute\s+|paljonko\s+on\s+|laske\s+|=\s*)/, '')
    .replace(/[ ?]+$/, '')
    .trim();
  if (expr && expr.length <= 80) {
    const clean = expr
      .replace(/,/g, '.')
      .replace(/×/g, '*')
      .replace(/÷/g, '/')
      .replace(/\s+multiplied by\s+/g, ' * ')
      .replace(/\s+times\s+/g, ' * ')
      .replace(/\s+kertaa\s+/g, ' * ')
      .replace(/\s+divided by\s+/g, ' / ')
      .replace(/\s+jaettuna\s+/g, ' / ')
      .replace(/\s+plus\s+/g, ' + ')
      .replace(/\s+minus\s+/g, ' - ')
      .replace(/\s+miinus\s+/g, ' - ')
      .replace(/(?<=\d)\s*x\s*(?=\d)/g, ' * ');
    if (/^[\d\s.+\-*/()%^]+$/.test(clean) && /[+\-*/%^]/.test(clean) && /\d/.test(clean)) {
      const val = safeEvaluateMath(clean);
      if (val !== null) return `${expr} = ${fmtNum(val)}.`;
    }
  }
  return null;
}

function tryLights(low: string, ctx: FastCommandContext): string | null {
  if (!/\b(light|lights|lamp|lamps|valo|valot|lamppu|himmennä|kirkasta)\b/i.test(low)) {
    return null;
  }
  const mPct = low.match(/(\d{1,3})\s*%?/);
  if (mPct) {
    const pct = Math.max(0, Math.min(100, parseInt(mPct[1], 10)));
    return ctx.onControlLights('all', pct > 0 ? 'on' : 'off', pct);
  }
  if (/\b(dim|himmennä)\b/i.test(low)) {
    return ctx.onControlLights('all', 'on', 30);
  }
  if (/\b(bright|brighten|full|kirkasta)\b/i.test(low)) {
    return ctx.onControlLights('all', 'on', 100);
  }
  if (/\b(toggle|switch|vaihda)\b/i.test(low)) {
    return ctx.onControlLights('all', 'toggle');
  }
  if (/\b(off|pois|sammuta)\b/i.test(low)) {
    return ctx.onControlLights('all', 'off');
  }
  if (/\b(on|päälle|sytytä)\b/i.test(low)) {
    return ctx.onControlLights('all', 'on');
  }
  return null;
}

function trySingleFast(raw: string, low: string, ctx: FastCommandContext): string | null {
  const lang = ctx.config.lang;

  // 1. Lights
  const lightRes = tryLights(low, ctx);
  if (lightRes) return lightRes;

  // 2. UI actions
  if (/^(?:open|show|avaa|näytä)\s+(?:this\s+)?(?:orbi(?:'s|s)?\s+)?settings|^orbi\s+settings|^orbin\s+asetukset$/.test(low)) {
    ctx.onUiAction('settings');
    return tr(lang, 'Opened Orbi settings.', 'Avasin Orbin asetukset.');
  }
  if (/^(?:open|show|avaa|näytä)\s+(?:orbi\s+)?(?:chats|old\s+chats|chat\s+history|keskustelut)$/.test(low)) {
    ctx.onUiAction('chats');
    return tr(lang, 'Opened Chats.', 'Avasin keskustelut.');
  }
  if (/^(?:open|show|avaa|näytä)\s+(?:orbi\s+)?(?:usage|models|limits|käyttö|mallit)$/.test(low)) {
    ctx.onUiAction('usage');
    return tr(lang, 'Opened Models & Usage.', 'Avasin mallit ja käyttötiedot.');
  }
  if (/^(?:open|show|avaa|näytä)\s+(?:orbi\s+)?(?:home|smart\s+home|lights\s+panel|koti|valopaneeli)$/.test(low)) {
    ctx.onUiAction('home');
    return tr(lang, 'Opened Home controls.', 'Avasin kodin hallinnan.');
  }
  if (/^(?:open|show|avaa|näytä)\s+(?:live\s+)?(?:steps|trace|vaiheet)$/.test(low)) {
    ctx.onUiAction('steps');
    return tr(lang, 'Opened Live Steps.', 'Avasin live-vaiheet.');
  }
  if (/^(?:mute|turn\s+off|disable|mykistä)\s+(?:orbi(?:'s)?\s+)?voice$|^mute\s+orbi$/.test(low)) {
    ctx.onUiAction('mute_voice');
    return tr(lang, 'Orbi voice muted.', 'Orbin ääni mykistetty.');
  }
  if (/^(?:unmute|turn\s+on|enable)\s+(?:orbi(?:'s)?\s+)?voice$|^unmute\s+orbi$/.test(low)) {
    ctx.onUiAction('unmute_voice');
    return tr(lang, 'Orbi voice enabled.', 'Orbin ääni päällä.');
  }

  // 3. Volume
  const mVolSet = low.match(
    /^(?:(?:set|change|put|turn|aseta)\s+)?(?:the\s+)?(?:system\s+|pc\s+|master\s+)?(?:volume|sound|audio|äänenvoimakkuus|volyymi)(?:\s+(?:to|at|tasolle))?\s+(\d{1,3})\s*(?:%|percent|prosenttia)?$/
  );
  if (mVolSet) {
    const val = Math.max(0, Math.min(100, parseInt(mVolSet[1], 10)));
    ctx.onSetVolume(val);
    return tr(lang, `Volume set to ${val}%.`, `Äänenvoimakkuus asetettu ${val} %.`);
  }
  const mVolUp = low.match(
    /^(?:(?:turn|raise|increase|boost|nosta)\s+)?(?:the\s+)?(?:volume|sound|audio|äänenvoimakkuutta|ääntä)\s+(?:up|higher|kovemmalle|ylös)(?:\s+(?:by\s+)?(\d{1,3})\s*%?)?$|^louder$|^kovemmalle$/
  );
  if (mVolUp) {
    const step = parseInt(mVolUp[1] || '10', 10);
    const next = Math.min(100, ctx.config.volume + step);
    ctx.onSetVolume(next);
    return tr(lang, `Volume up to ${next}%.`, `Äänenvoimakkuus nyt ${next} %.`);
  }
  const mVolDown = low.match(
    /^(?:(?:turn|lower|decrease|reduce|laske|hiljennä)\s+)?(?:the\s+)?(?:volume|sound|audio|äänenvoimakkuutta|ääntä)\s+(?:down|lower|hiljemmalle|alas)(?:\s+(?:by\s+)?(\d{1,3})\s*%?)?$|^quieter$|^softer$|^hiljemmalle$/
  );
  if (mVolDown) {
    const step = parseInt(mVolDown[1] || '10', 10);
    const next = Math.max(0, ctx.config.volume - step);
    ctx.onSetVolume(next);
    return tr(lang, `Volume down to ${next}%.`, `Äänenvoimakkuus nyt ${next} %.`);
  }
  if (/^mute(?:\s+(?:the\s+)?(?:sound|audio|volume|pc|speakers))?$|^mykistä(?:\s+äänet)?$/.test(low)) {
    ctx.onSetVolume(0);
    return tr(lang, 'Audio muted (0%).', 'Äänet mykistetty (0 %).');
  }
  if (/^unmute(?:\s+(?:the\s+)?(?:sound|audio|volume|pc|speakers))?$|^poista\s+mykistys$/.test(low)) {
    ctx.onSetVolume(Math.max(40, ctx.config.volume));
    return tr(lang, `Audio unmuted (${Math.max(40, ctx.config.volume)}%).`, `Mykistys poistettu (${Math.max(40, ctx.config.volume)} %).`);
  }

  // 4. Media
  if (/^(?:pause|play|resume|play[\s/]+pause)(?:\s+(?:the\s+)?(?:music|song|track|video|media|spotify|playback))?$|^tauko$|^soita$|^jatka$/.test(low)) {
    return ctx.onToggleMedia('play_pause');
  }
  if (/^(?:next|skip)(?:\s+(?:the\s+)?(?:song|track|video|music))?$|^seuraava(?:\s+(?:kappale|biisi))?$/.test(low)) {
    return ctx.onToggleMedia('next');
  }
  if (/^(?:previous|prev|last)(?:\s+(?:song|track|video))?$|^edellinen(?:\s+(?:kappale|biisi))?$/.test(low)) {
    return ctx.onToggleMedia('previous');
  }
  if (/^stop\s+(?:the\s+)?(?:music|media|playback|song|track)$|^lopeta\s+(?:musiikki|toisto)$/.test(low)) {
    return ctx.onToggleMedia('stop');
  }

  // 5. Timers
  const hasTimerWord = /\b(timer|timers|ajastin|ajastimet|remind me in|muistuta)\b/i.test(low);
  if (hasTimerWord) {
    if (/\b(cancel|stop|delete|clear|peru|peruuta|poista)\b/i.test(low)) {
      const count = ctx.onCancelTimers();
      return count > 0
        ? tr(lang, `Cancelled ${count} active timer(s).`, `Peruutettu ${count} aktiivista ajastinta.`)
        : tr(lang, 'No active timers to cancel.', 'Ei aktiivisia ajastimia.');
    }
    const secs = parseDurationSecs(low);
    if (secs > 0) {
      const mLbl = low.match(/(?:\bfor|\bto|\bcalled|\bnamed)\s+([a-zäöå0-9][a-zäöå0-9 '\-]{1,32})$/i);
      let label = `${Math.round(secs / 60) >= 1 && secs % 60 === 0 ? `${secs / 60}m` : `${secs}s`} timer`;
      if (mLbl && !/^\d+\s*(?:h|m|s|min|sec|hour|tunti|minuutti|sekunti)/i.test(mLbl[1].trim())) {
        label = mLbl[1].trim();
      }
      ctx.onAddTimer(label, secs);
      return tr(lang, `Timer set: ${label} (${formatMmSs(secs)}).`, `Ajastin asetettu: ${label} (${formatMmSs(secs)}).`);
    }
    if (ctx.timers.length === 0) {
      return tr(lang, 'No active timers.', 'Ei aktiivisia ajastimia.');
    }
    return ctx.timers.map((tm) => `${tm.label}: ${formatMmSs(tm.remainingSec)}${tm.paused ? ' (paused)' : ''}`).join(' · ');
  }

  // 6. Date / Time
  if (
    /^(?:what(?:'s|\s+is)?\s+(?:the\s+)?)?(?:current\s+)?(?:time|date)(?:\s+(?:is\s+it|now|today))?$|^what\s+day\s+(?:is\s+it|is\s+today)$|^today(?:'s)?\s+date$|^(?:paljonko|mikä)\s+kello(?:\s+on)?$|^kello$|^mikä\s+päivä/.test(
      low
    )
  ) {
    const now = new Date();
    const locale = lang === 'fi' ? 'fi-FI' : 'en-US';
    const timeStr = now.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' });
    const dateStr = now.toLocaleDateString(locale, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    return tr(lang, `It's ${timeStr}, ${dateStr}.`, `Kello on ${timeStr}, ${dateStr}.`);
  }

  // 7. System / Web Status
  if (/^(?:check\s+|show\s+|what(?:'s| is)\s+(?:my\s+|the\s+)?)?(?:system\s+status|pc\s+status|status|battery(?:\s+status)?|järjestelmän\s+tila|koneen\s+tila|akun\s+tila)$/.test(low)) {
    const cores = navigator.hardwareConcurrency || 4;
    const online = navigator.onLine ? tr(lang, 'Online', 'Yhdistetty') : tr(lang, 'Offline', 'Offline');
    const activeLights = ctx.lights.filter((l) => l.on).length;
    return tr(
      lang,
      `Orbi Studio Web · ${online} · ${cores} logical cores · Volume ${ctx.config.volume}% · Lights ${activeLights}/${ctx.lights.length} on · ${ctx.timers.length} active timer(s).`,
      `Orbi Studio Web · ${online} · ${cores} ydintä · Ääni ${ctx.config.volume} % · Valot ${activeLights}/${ctx.lights.length} päällä · ${ctx.timers.length} aktiivista ajastinta.`
    );
  }

  // 8. Notes (Remember / Recall / Forget)
  if (/^what\s+do\s+you\s+remember$|^(?:show|list)\s+(?:my\s+)?(?:saved\s+)?notes$|^mitä\s+muistat$|^näytä\s+muistiinpanot$/.test(low)) {
    if (ctx.config.notes.length === 0) {
      return tr(lang, "You haven't saved any notes yet.", 'Et ole vielä tallentanut muistiinpanoja.');
    }
    return ctx.config.notes.map((n, idx) => `${idx + 1}. ${n}`).join('\n');
  }
  const mRem = raw.match(/^(?:remember(?:\s+that)?|muista(?:\s+että)?)\s+(.+)$/i);
  if (mRem) {
    const note = mRem[1].trim();
    ctx.onAddNote(note);
    return tr(lang, `Remembered: "${note}".`, `Tallennettu muistiin: "${note}".`);
  }
  const mFgt = raw.match(/^(?:forget(?:\s+about)?|unohda)\s+(.+)$/i);
  if (mFgt) {
    const ok = ctx.onForgetNote(mFgt[1].trim());
    return ok
      ? tr(lang, `Removed note matching "${mFgt[1].trim()}".`, `Poistettiin muistiinpano "${mFgt[1].trim()}".`)
      : tr(lang, `No saved note matched "${mFgt[1].trim()}".`, `Vastaavaa muistiinpanoa ei löytynyt: "${mFgt[1].trim()}".`);
  }

  // 9. Coin & Dice
  if (/^(?:flip|toss)\s+(?:a\s+)?coin$|^heitä\s+kolikkoa?$/.test(low)) {
    return Math.random() < 0.5 ? tr(lang, 'Heads.', 'Kruuna.') : tr(lang, 'Tails.', 'Klaava.');
  }
  const mDice = low.match(/^roll\s+(?:a\s+)?(?:dice|die)$|^roll\s+(\d*)d(\d+)$|^heitä\s+noppaa?$/);
  if (mDice) {
    const count = mDice[2] ? Math.max(1, Math.min(20, parseInt(mDice[1] || '1', 10))) : 1;
    const sides = mDice[2] ? Math.max(2, Math.min(1000, parseInt(mDice[2], 10))) : 6;
    const rolls = Array.from({ length: count }, () => Math.floor(Math.random() * sides) + 1);
    if (count === 1) {
      return tr(lang, `Rolled ${rolls[0]} (d${sides}).`, `Noppa: ${rolls[0]} (d${sides}).`);
    }
    const sum = rolls.reduce((a, b) => a + b, 0);
    return tr(lang, `Rolled ${rolls.join(', ')} (total ${sum}).`, `Nopat: ${rolls.join(', ')} (yhteensä ${sum}).`);
  }

  // 10. Open / Search Web shortcuts (browser-safe links)
  const mGoogle = raw.match(/^(?:google|search\s+google\s+for|search\s+(?:the\s+)?web\s+for|googlaa)\s+(.+)$/i);
  if (mGoogle) {
    const q = mGoogle[1].trim();
    const url = `https://www.google.com/search?q=${encodeURIComponent(q)}`;
    return tr(lang, `Web search link ready: [Search Google for "${q}"](${url})`, `Google-haku valmiina: [Hae Googlesta "${q}"](${url})`);
  }
  const mYt = raw.match(/^(?:youtube|search\s+youtube\s+for|etsi\s+youtubesta)\s+(.+)$/i);
  if (mYt) {
    const q = mYt[1].trim();
    const url = `https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`;
    return tr(lang, `YouTube link ready: [Search YouTube for "${q}"](${url})`, `YouTube-haku valmiina: [Hae YouTubesta "${q}"](${url})`);
  }
  const mOpen = low.match(/^(?:open|launch|start|avaa|käynnistä)\s+(.+)$/);
  if (mOpen && mOpen[1].split(/\s+/).length <= 3) {
    const app = mOpen[1].trim();
    return tr(
      lang,
      `Desktop app launch ("${app}") is simulated in Web Cockpit mode. Use the Windows/macOS Orbi desktop app for native OS process launching.`,
      `Työpöytäsovelluksen avaus ("${app}") on simuloitu Web-tilassa. Käytä Windows/macOS Orbi -sovellusta natiiviin avaamiseen.`
    );
  }

  // 11. Math & Unit/Currency Conversions
  const mathRes = tryMathOrConvert(low, ctx.config);
  if (mathRes) return mathRes;

  return null;
}

export function runFastCommand(text: string, ctx: FastCommandContext): { reply: string; steps: StepItem[] } | null {
  const raw = text.trim().replace(/\s+/g, ' ');
  if (!raw || raw.includes('\n') || raw.length > 180) return null;

  // Check saved custom combo triggers first
  const matchedCombo = findMatchingCombo(raw, ctx.quickItems);
  const effective = matchedCombo || raw;

  const cleaned = effective.replace(POLITE_RE, '').replace(TRAIL_POLITE_RE, '').trim();
  const low = cleaned.toLowerCase().replace(/[.!?]+$/, '').trim();
  if (!low) return null;

  if (/(?:\bbecause\b|\binstead of\b|\bhow do i\b|\bhow to\b|\bwhy does\b|\bwhy is\b|\bexplain\b)/i.test(low)) {
    return null;
  }

  // Multi-step chained combos (e.g. "set volume to 35, dim lights and timer 5 minutes")
  const parts = splitCombo(effective);
  if (parts.length >= 2 && (matchedCombo || isAllLocalSteps(parts))) {
    const outputs: string[] = [];
    const steps: StepItem[] = [];
    for (let i = 0; i < parts.length; i++) {
      const p = normalizeStep(parts[i]);
      const t0 = performance.now();
      const res = trySingleFast(p, p.toLowerCase(), ctx);
      if (res === null) {
        return null;
      }
      const dur = Math.max(0.1, Number(((performance.now() - t0) / 1000).toFixed(1)));
      const step: StepItem = {
        id: `fast_${Date.now()}_${i}`,
        desc: `Step ${i + 1}: ${p}`,
        cmd: p,
        status: 'done',
        duration: dur,
        startedAt: Date.now(),
      };
      steps.push(step);
      ctx.onStep?.(step);
      outputs.push(res);
    }
    return { reply: outputs.join(' · '), steps };
  }

  const t0 = performance.now();
  const single = trySingleFast(cleaned, low, ctx);
  if (single === null) return null;
  const dur = Math.max(0.1, Number(((performance.now() - t0) / 1000).toFixed(1)));
  const step: StepItem = {
    id: `fast_${Date.now()}`,
    desc: cleaned,
    cmd: 'orbi_fast_tool',
    status: 'done',
    duration: dur,
    startedAt: Date.now(),
  };
  ctx.onStep?.(step);
  return { reply: single, steps: [step] };
}
