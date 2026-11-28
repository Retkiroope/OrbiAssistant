import type { QuickBarItem } from '../types';

export const DEFAULT_QUICK_ITEMS: QuickBarItem[] = [
  { id: 'q_vdown', label: '−10', cmd: 'volume down', accent: 'neutral', trigger: '' },
  { id: 'q_vup', label: '+10', cmd: 'volume up', accent: 'neutral', trigger: '' },
  { id: 'q_mute', label: 'Mute', cmd: 'mute', accent: 'neutral', trigger: '' },
  { id: 'q_play', label: '⏯ Play', cmd: 'play pause', accent: 'lime', trigger: '' },
  { id: 'q_lights', label: '☀ Lights', cmd: 'toggle lights', accent: 'amber', trigger: '' },
  { id: 'q_t5', label: '+ 5m', cmd: 'timer 5 minutes', accent: 'neutral', trigger: '' },
  { id: 'q_t15', label: '+ 15m', cmd: 'timer 15 minutes', accent: 'neutral', trigger: '' },
];

const CHAIN_SPLIT_RE =
  /\s*(?:,\s*(?:and\s+|then\s+|ja\s+)?|;|\s+&\s+|\band\s+then\b|\bafter\s+that\b|\bja\s+sitten\b|\bsen\s+jälkeen\b|\bthen\b|\band\b|\balso\b|\bplus\b|\bsitten\b|\bsekä\b|\bmyös\b|\bja\b)\s*/i;

const POLITE_STRIP_RE =
  /^(?:hey\s+orbi|ok\s+orbi|orbi|hei\s+orbi|please|kiitos)[,\s]+|[,\s]+(?:please|thanks|kiitos)$/i;

const STEP_PATTERNS: Array<[RegExp, string]> = [
  [/\b(light|lights|lamp|valo|valot|lamppu|himmennä|kirkasta)\b/i, 'Lights'],
  [/\b(mute|unmute|mykistä)\b/i, 'Mute'],
  [/\b(vol|volume|äänenvoimakkuus|ääni)\b/i, 'Volume'],
  [/\b(play|pause|resume|next|previous|skip|stop|music|musiikki|soita|tauko)\b/i, 'Media'],
  [/\b(timer|ajastin|alarm|herätys)\b/i, 'Timer'],
  [/\b(youtube|yt)\b/i, 'YouTube'],
  [/\b(google|search|hae|etsi)\b/i, 'Search'],
  [/\b(settings|asetukset|wi-?fi|bluetooth|display|sound|battery|akku)\b/i, 'System'],
  [/\b(clipboard|leikepöytä|time|kello|coin|kolikko|dice|noppa|d20|remember|muista)\b/i, 'Utility'],
  [/\b(open|launch|start|avaa|käynnistä|close|sulje|sammuta)\b/i, 'Open app'],
];

const LOCAL_STEP_RE =
  /\b(volume|vol|mute|unmute|louder|quieter|play|pause|resume|next|skip|prev|previous|stop|open|close|quit|kill|start|launch|timer|ajastin|light|lights|lamp|youtube|google|search|clipboard|settings|coin|dice|d20|remember|recall|notes|time|date|status|äänenvoimakkuus|ääni|mykistä|tauko|soita|jatka|seuraava|edellinen|avaa|sulje|valot|valo|lamppu|asetukset|kello|muista)\b/i;

export function splitCombo(sentence: string): string[] {
  return sentence
    .trim()
    .split(CHAIN_SPLIT_RE)
    .map((p) => p.replace(/^[ .!?]+|[ .!?]+$/g, ''))
    .filter(Boolean)
    .slice(0, 8);
}

export function normalizeStep(part: string): string {
  const p = part.trim().replace(POLITE_STRIP_RE, '').replace(/^[ .!?]+|[ .!?]+$/g, '');
  if (/^(?:start\s+playing|laita\s+(?:musiikki|toisto)\s+päälle|aloita\s+toisto)$/i.test(p)) {
    return 'play pause';
  }
  const mSearch = p.match(/^search\s+for\s+(.+)$/i);
  if (mSearch) {
    return `google ${mSearch[1].trim()}`;
  }
  return p;
}

export function isAllLocalSteps(parts: string[]): boolean {
  if (parts.length < 2) return false;
  for (const part of parts) {
    const low = normalizeStep(part).toLowerCase();
    if (!low || low.split(/\s+/).length > 10) return false;
    if (/\b(because|explain|why\s+does|why\s+is|how\s+to|write\s+a|create\s+a|tell\s+me)\b/i.test(low)) {
      return false;
    }
    if (!LOCAL_STEP_RE.test(low)) return false;
  }
  return true;
}

export function previewSteps(sentence: string): string[] {
  const steps: string[] = [];
  for (const part of splitCombo(sentence)) {
    let tag: string | null = null;
    for (const [pat, name] of STEP_PATTERNS) {
      if (pat.test(part)) {
        tag = name;
        break;
      }
    }
    if (tag === 'Open app') {
      const app = part.replace(/^(?:open|launch|start|avaa|käynnistä|close|sulje|sammuta)\s+/i, '').trim();
      const verb = /^(?:close|sulje|sammuta)\b/i.test(part) ? 'Close' : 'Open';
      steps.push(app ? `${verb} ${app.slice(0, 18)}` : `${verb} app`);
    } else if (tag === 'Volume') {
      const m = part.match(/(\d{1,3})\s*%?/);
      if (m) {
        steps.push(`Volume ${m[1]}%`);
      } else {
        steps.push(part.toLowerCase().includes('up') || part.includes('+') ? 'Vol +' : 'Vol −');
      }
    } else if (tag) {
      steps.push(tag);
    } else {
      steps.push(part.slice(0, 20));
    }
  }
  return steps;
}

export function findMatchingCombo(text: string, items: QuickBarItem[]): string | null {
  const norm = text
    .trim()
    .replace(/\s+/g, ' ')
    .replace(POLITE_STRIP_RE, '')
    .replace(/^[ .!?]+|[ .!?]+$/g, '')
    .toLowerCase();
  if (!norm) return null;
  for (const item of items) {
    const trig = (item.trigger || '').trim().toLowerCase();
    const lbl = (item.label || '').replace(/^[^a-zA-Z0-9äöåÄÖÅ]+/, '').trim().toLowerCase();
    if (trig && norm === trig) return item.cmd;
    if (lbl && lbl.length >= 4 && norm === lbl && (item.accent === 'lime' || item.accent === 'cyan')) {
      return item.cmd;
    }
  }
  return null;
}
