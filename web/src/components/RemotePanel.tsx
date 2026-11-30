import React, { useEffect, useMemo, useState } from 'react';
import { Icon } from '../icons';
import { tr } from '../lib/lang';
import { encodeQrMatrix } from '../lib/qr';
import { onEvent, type Engine, type RemoteStatus } from '../bridge';
import type { LangCode } from '../types';

const QrSvg: React.FC<{ value: string; size?: number }> = ({ value, size = 168 }) => {
  const matrix = useMemo(() => encodeQrMatrix(value), [value]);
  const n = matrix.length;
  const quiet = 2;
  const total = n + quiet * 2;

  return (
    <div className="p-2.5 rounded-[14px] bg-white inline-flex items-center justify-center shadow-sm">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${total} ${total}`}
        shapeRendering="crispEdges"
        role="img"
        aria-label="Orbi Remote QR code"
      >
        <rect width={total} height={total} fill="#FFFFFF" />
        {matrix.map((row, r) =>
          row.map((dark, c) =>
            dark ? (
              <rect key={`${r}-${c}`} x={c + quiet} y={r + quiet} width={1} height={1} fill="#0A0B0E" />
            ) : null
          )
        )}
      </svg>
    </div>
  );
};

export const RemotePanel: React.FC<{
  engine: Engine;
  lang: LangCode;
  initial?: RemoteStatus | null;
  onStatusChange?: (st: RemoteStatus) => void;
}> = ({ engine, lang, initial = null, onStatusChange }) => {
  const [st, setSt] = useState<RemoteStatus | null>(initial);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState<'url' | 'pin' | 'android' | null>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    if (initial) setSt(initial);
  }, [initial]);

  useEffect(() => {
    let alive = true;
    if (engine.remote_status) {
      void engine
        .remote_status()
        .then((next) => {
          if (!alive) return;
          setSt(next);
          onStatusChange?.(next);
        })
        .catch(() => {});
    }
    return () => {
      alive = false;
    };
  }, [engine]);

  useEffect(() => {
    return onEvent((ev) => {
      if (ev.type === 'remote') {
        setSt(ev.status);
        onStatusChange?.(ev.status);
      }
    });
  }, [onStatusChange]);

  const copy = (kind: 'url' | 'pin' | 'android', text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopied(kind);
    window.setTimeout(() => setCopied(null), 1400);
  };

  const toggleServer = async () => {
    if (busy) return;
    setBusy(true);
    setErr('');
    try {
      const next = st?.running
        ? await engine.remote_stop?.()
        : await engine.remote_start?.();
      if (next) {
        setSt(next);
        onStatusChange?.(next);
      }
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  const rotatePin = async () => {
    if (busy || !engine.remote_new_pin) return;
    setBusy(true);
    setErr('');
    try {
      const next = await engine.remote_new_pin();
      setSt(next);
      onStatusChange?.(next);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  const disconnectAll = async () => {
    if (busy || !engine.remote_disconnect_all) return;
    setBusy(true);
    try {
      const next = await engine.remote_disconnect_all();
      setSt(next);
      onStatusChange?.(next);
    } finally {
      setBusy(false);
    }
  };

  const toggleAutostart = async (nextVal: boolean) => {
    await engine.set_setting('remote_autostart', nextVal);
    if (engine.remote_status) {
      const next = await engine.remote_status();
      setSt(next);
      onStatusChange?.(next);
    }
  };

  const running = Boolean(st?.running);
  const formattedPin = st?.pin ? `${st.pin.slice(0, 3)} ${st.pin.slice(3)}` : '------';
  const androidConnectInfo = st ? `${st.ip}:${st.port} (PIN: ${st.pin})` : '';

  return (
    <div className="flex flex-col gap-3 orbi-fade-in">
      {/* Server Control Card */}
      <div className="rounded-[16px] border border-[#1E222D] bg-[#161922] px-4 py-3.5 flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <span className="w-8 h-8 rounded-[10px] bg-[#191C24] border border-[#2B3140] flex items-center justify-center text-[#B8FF00] shrink-0">
              <Icon name="phone" size={16} />
            </span>
            <div className="min-w-0">
              <div className="text-[14px] font-bold text-[#F1F3F7] truncate">
                {tr(lang, 'Phone Remote Server', 'Puhelimen etäohjaus')}
              </div>
              <div className="text-[11.5px] text-[#969EAE] truncate">
                {tr(lang, 'Orbi Android & mobile browser over Wi-Fi / LAN', 'Orbi Android ja puhelimen selain Wi-Fi-verkossa')}
              </div>
            </div>
          </div>
          <span
            className={`text-[10px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded-[7px] border shrink-0 ${
              running
                ? 'bg-[#1D2808] border-[#B8FF00]/50 text-[#B8FF00]'
                : 'bg-[#191C24] border-[#2B3140] text-[#646C7C]'
            }`}
          >
            {running ? tr(lang, 'RUNNING', 'KÄYNNISSÄ') : tr(lang, 'OFF', 'POIS')}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => void toggleServer()}
            className={`flex-1 h-[36px] rounded-[11px] text-[13px] font-bold cursor-pointer disabled:opacity-40 transition-colors ${
              running
                ? 'bg-[#2C1218] border border-[#FF5A6E]/55 text-[#FF5A6E] hover:bg-[#3A1720]'
                : 'bg-[#B8FF00] hover:bg-[#C9FF3A] text-[#0A0B0E]'
            }`}
          >
            {busy
              ? '…'
              : running
                ? tr(lang, 'Stop Remote Server', 'Pysäytä etäpalvelin')
                : tr(lang, 'Start Remote Server', 'Käynnistä etäpalvelin')}
          </button>
        </div>

        <div className="flex items-center gap-3 pt-1 border-t border-[#1E222D]">
          <div className="flex-1 min-w-0">
            <div className="text-[12.5px] font-semibold text-[#F1F3F7]">
              {tr(lang, 'Start automatically with Orbi', 'Käynnistä automaattisesti Orbin mukana')}
            </div>
            <div className="text-[11px] text-[#969EAE]">
              {tr(lang, 'Off by default. Only listens on your local network.', 'Oletuksena pois. Kuuntelee vain lähiverkossa.')}
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={Boolean(st?.autostart)}
            onClick={() => void toggleAutostart(!st?.autostart)}
            className="relative w-[44px] h-[24px] rounded-full cursor-pointer shrink-0 transition-colors duration-200"
            style={{
              background: st?.autostart ? '#B8FF00' : '#222631',
              border: `1px solid ${st?.autostart ? '#B8FF00' : '#2B3140'}`,
            }}
          >
            <span
              className="absolute top-[2px] w-[18px] h-[18px] rounded-full transition-all duration-200"
              style={{
                left: st?.autostart ? 22 : 2,
                background: st?.autostart ? '#0A0B0E' : '#969EAE',
              }}
            />
          </button>
        </div>

        {err && <div className="text-[11.5px] text-[#FF5A6E]">{err}</div>}
      </div>

      {/* Live Connection & QR Card */}
      {st && running && (
        <div className="rounded-[16px] border border-[#B8FF00]/30 bg-[#12141A] px-4 py-4 flex flex-col gap-3.5">
          <div className="flex flex-col items-center gap-2 text-center">
            <QrSvg value={st.pairUrl} size={164} />
            <div className="text-[11.5px] text-[#969EAE] max-w-[260px] leading-snug">
              {tr(
                lang,
                'Scan with Orbi Android or your phone camera to connect instantly on the same Wi-Fi.',
                'Skannaa Orbi Androidilla tai puhelimen kameralla yhdistääksesi heti samassa Wi-Fi-verkossa.'
              )}
            </div>
          </div>

          {/* Address & PIN rows */}
          <div className="flex flex-col gap-2">
            <div className="rounded-[12px] bg-[#0A0B0E] border border-[#1E222D] px-3 py-2 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                  {tr(lang, 'Browser / Server URL', 'Selain- / palvelinosoite')}
                </div>
                <div className="font-mono text-[13px] font-semibold text-[#F1F3F7] truncate select-text">
                  {st.url}
                </div>
              </div>
              <button
                type="button"
                onClick={() => copy('url', st.url)}
                className="h-[28px] px-2.5 rounded-[8px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[11px] font-semibold text-[#F1F3F7] inline-flex items-center gap-1 cursor-pointer shrink-0"
              >
                <Icon name={copied === 'url' ? 'check' : 'copy'} size={12} />
                <span>{copied === 'url' ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
              </button>
            </div>

            <div className="rounded-[12px] bg-[#0A0B0E] border border-[#1E222D] px-3 py-2 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[10px] font-bold uppercase tracking-wider text-[#646C7C]">
                  {tr(lang, '6-Digit Pairing PIN', '6-numeroinen paritus-PIN')}
                </div>
                <div className="font-mono text-[20px] font-extrabold tracking-[4px] text-[#B8FF00] select-text">
                  {formattedPin}
                </div>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => copy('pin', st.pin)}
                  className="h-[28px] px-2.5 rounded-[8px] bg-[#191C24] border border-[#2B3140] hover:border-[#B8FF00] hover:text-[#B8FF00] text-[11px] font-semibold text-[#F1F3F7] inline-flex items-center gap-1 cursor-pointer"
                >
                  <Icon name={copied === 'pin' ? 'check' : 'copy'} size={12} />
                  <span>{copied === 'pin' ? tr(lang, 'Copied', 'Kopioitu') : tr(lang, 'Copy', 'Kopioi')}</span>
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void rotatePin()}
                  title={tr(lang, 'Generate new PIN and disconnect existing devices', 'Luo uusi PIN ja katkaise nykyiset yhteydet')}
                  className="h-[28px] px-2.5 rounded-[8px] bg-[#191C24] border border-[#2B3140] hover:border-[#FFB020] hover:text-[#FFB020] text-[11px] font-semibold text-[#969EAE] inline-flex items-center gap-1 cursor-pointer"
                >
                  <Icon name="refresh" size={12} />
                  <span>{tr(lang, 'New PIN', 'Uusi PIN')}</span>
                </button>
              </div>
            </div>
          </div>

          {/* Connected Devices */}
          <div className="pt-2 border-t border-[#1E222D] flex flex-col gap-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-extrabold uppercase tracking-[1px] text-[#969EAE]">
                {tr(lang, `Connected devices (${st.clientCount})`, `Yhdistetyt laitteet (${st.clientCount})`)}
              </span>
              {st.clientCount > 0 && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void disconnectAll()}
                  className="text-[11px] font-semibold text-[#FF5A6E] hover:underline cursor-pointer"
                >
                  {tr(lang, 'Disconnect all', 'Katkaise kaikki')}
                </button>
              )}
            </div>
            {st.clients.length === 0 ? (
              <div className="text-[12px] text-[#646C7C]">
                {tr(lang, 'Waiting for Orbi Android or a phone browser…', 'Odotetaan Orbi Androidia tai puhelimen selainta…')}
              </div>
            ) : (
              <div className="flex flex-col gap-1.5">
                {st.clients.map((c) => (
                  <div
                    key={c.id}
                    className="flex items-center justify-between gap-2 rounded-[10px] bg-[#0A0B0E] border border-[#1E222D] px-3 py-1.5"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="w-2 h-2 rounded-full bg-[#B8FF00] shrink-0" />
                      <span className="text-[12.5px] font-semibold text-[#F1F3F7] truncate">{c.device}</span>
                    </div>
                    <span className="font-mono text-[11px] text-[#646C7C] shrink-0">{c.ip}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* What Remote Can Control & Android Companion Info */}
      <div className="rounded-[16px] border border-[#1E222D] bg-[#161922] px-4 py-3 flex flex-col gap-2">
        <div className="flex items-center justify-between gap-2">
          <div className="text-[11px] font-extrabold uppercase tracking-[1px] text-[#969EAE]">
            {tr(lang, 'WHAT REMOTE CONTROLS', 'ETÄOHJAUKSEN OMINAISUUDET')}
          </div>
          {st && running && (
            <button
              type="button"
              onClick={() => copy('android', androidConnectInfo)}
              className="text-[11px] font-semibold text-[#38BDF8] hover:underline cursor-pointer"
            >
              {copied === 'android'
                ? tr(lang, 'Copied info', 'Tiedot kopioitu')
                : tr(lang, 'Copy IP + PIN', 'Kopioi IP + PIN')}
            </button>
          )}
        </div>
        <div className="text-[12px] text-[#CFD5E2] leading-relaxed flex flex-col gap-1">
          <div>
            • {tr(lang, 'Full chat, live steps, AI model switcher, quick bar, active timers, saved chats, PC voice mute/read-aloud, and confirmations.', 'Täysi chat, vaiheet, AI-mallin vaihto, pikapalkki, ajastimet, tallennetut chatit, PC-ääni ja vahvistukset.')}
          </div>
          <div className="text-[#969EAE]">
            • {tr(lang, 'Settings, API keys, folder permissions, and DEV-only tools stay strictly local on your PC.', 'Asetukset, API-avaimet, kansioluoat ja DEV-työkalut pysyvät vain tietokoneella.')}
          </div>
        </div>
      </div>
    </div>
  );
};
