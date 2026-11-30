"""Orbi Phone Remote Server — LAN HTTP + SSE server for Orbi Android and mobile browsers.

Works in both Public and Dev editions while strictly exposing only public-safe main-app
controls (chat, live steps, model picker, quick bar, timers, voice mute/read-aloud, language,
chat history, confirmations). Never exposes Settings, API keys, or DEV-only features.
"""
from __future__ import annotations

import hmac
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from remote_server_sse import RemoteEventBus, stream_sse_handler

DEFAULT_PORT = 8765
REMOTE_API_VERSION = 2
_MAX_BODY_BYTES = 65536
_RATE_WINDOW_SEC = 60.0
_RATE_MAX_FAILS = 8
_SSE_TICKET_TTL_SEC = 30.0


def local_ip() -> str:
    """Return this PC's LAN IPv4 address (no packets sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def ensure_pin(cfg: dict) -> str:
    pin = str(cfg.get("remote_pin") or "").strip()
    if len(pin) < 6 or not pin.isdigit():
        pin = f"{secrets.randbelow(900000) + 100000}"
        cfg["remote_pin"] = pin
    return pin


def new_pin(cfg: dict) -> str:
    pin = f"{secrets.randbelow(900000) + 100000}"
    cfg["remote_pin"] = pin
    return pin


_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0A0B0E">
<title>Orbi Remote</title>
<style>
  :root {
    --bg:#0A0B0E; --surface:#12141A; --raised:#191C24; --hi:#222631;
    --line:#1E222D; --bd:#2B3140; --txt:#F1F3F7; --mut:#969EAE; --dim:#646C7C;
    --lime:#B8FF00; --lime-bg:#1D2808; --amber:#FFB020; --cyan:#38BDF8;
    --coral:#FF5A6E; --emerald:#34D399;
    --sans: "Plus Jakarta Sans", "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
    --mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  html, body { margin:0; height:100%; background:var(--bg); color:var(--txt); font-family:var(--sans); }
  body { display:flex; flex-direction:column; height:100dvh; overflow:hidden; }
  button, input, textarea { font-family:inherit; color:inherit; }
  button:focus-visible, input:focus-visible, textarea:focus-visible { outline:2px solid var(--lime); outline-offset:1px; }

  /* Header */
  header {
    display:flex; align-items:center; gap:8px; padding:10px 12px;
    background:var(--surface); border-bottom:1px solid var(--line); flex:none;
  }
  .orb {
    width:24px; height:24px; border-radius:50%; flex:none; position:relative;
    border:2px solid var(--lime); background:radial-gradient(circle at 38% 35%, #E3FF8A, #B8FF00 55%, #5C8000);
    box-shadow:0 0 12px rgba(184,255,0,.35); transition:all .25s ease;
  }
  .orb.thinking {
    border-color:var(--amber); background:radial-gradient(circle at 38% 35%, #FFE09A, #FFB020 55%, #8A5800);
    box-shadow:0 0 14px rgba(255,176,32,.45); animation:pulse 1.1s infinite ease-in-out;
  }
  .orb.speaking {
    border-color:var(--cyan); background:radial-gradient(circle at 38% 35%, #BAE6FD, #38BDF8 55%, #0369A1);
    box-shadow:0 0 14px rgba(56,189,248,.45); animation:pulse .9s infinite ease-in-out;
  }
  .orb.listening {
    border-color:var(--lime); box-shadow:0 0 18px rgba(184,255,0,.65); animation:pulse .85s infinite ease-in-out;
  }
  .orb.error {
    border-color:var(--coral); background:radial-gradient(circle at 38% 35%, #FECDD3, #FF5A6E 55%, #881337);
    box-shadow:0 0 14px rgba(255,90,110,.45);
  }
  @keyframes pulse { 0%,100% { transform:scale(1); } 50% { transform:scale(1.1); } }

  .brand { display:flex; flex-direction:column; min-width:0; }
  .brand-row { display:flex; align-items:center; gap:6px; }
  .title { font-weight:800; font-size:14px; letter-spacing:1.2px; }
  .pill-live {
    font-size:10px; font-weight:700; padding:1px 6px; border-radius:99px;
    background:var(--lime-bg); border:1px solid rgba(184,255,0,.4); color:var(--lime);
  }
  .pill-live.off { background:#2C1218; border-color:rgba(255,90,110,.45); color:var(--coral); }
  .sub { font-size:11px; color:var(--mut); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .spacer { flex:1; min-width:4px; }
  .icon-btn {
    height:30px; min-width:30px; padding:0 8px; border-radius:10px;
    background:var(--raised); border:1px solid var(--bd); color:var(--mut);
    font-size:11.5px; font-weight:700; display:inline-flex; align-items:center; justify-content:center;
    gap:4px; cursor:pointer; flex:none;
  }
  .icon-btn.active { background:var(--lime-bg); border-color:rgba(184,255,0,.5); color:var(--lime); }
  .icon-btn.danger { background:#2C1218; border-color:rgba(255,90,110,.45); color:var(--coral); }

  /* Quick bar & timers */
  .strip {
    display:flex; align-items:center; gap:6px; padding:7px 12px;
    overflow-x:auto; border-bottom:1px solid var(--line); background:#0E1015; flex:none;
    scrollbar-width:none;
  }
  .strip::-webkit-scrollbar { display:none; }
  .chip {
    background:var(--raised); color:var(--txt); border:1px solid var(--bd);
    border-radius:99px; padding:5px 11px; font-size:12px; font-weight:600;
    white-space:nowrap; cursor:pointer; flex:none;
  }
  .chip:active { background:var(--hi); }
  .chip.lime { background:var(--lime-bg); border-color:rgba(184,255,0,.45); color:var(--lime); }
  .chip.amber { background:#2B2009; border-color:rgba(255,176,32,.45); color:var(--amber); }
  .chip.cyan { background:#0B2230; border-color:rgba(56,189,248,.45); color:var(--cyan); }
  .timer-chip {
    display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:99px;
    background:var(--lime-bg); border:1px solid rgba(184,255,0,.45); color:var(--lime);
    font-family:var(--mono); font-size:11.5px; font-weight:700; flex:none;
  }
  .timer-chip button {
    background:none; border:none; color:inherit; font-size:14px; line-height:1; cursor:pointer; padding:0 2px;
  }

  /* Confirm & Live Steps */
  .banner {
    margin:8px 12px 0; padding:10px 12px; border-radius:14px;
    background:#2B2009; border:1px solid rgba(255,176,32,.55); display:none; flex-direction:column; gap:8px; flex:none;
  }
  .banner.show { display:flex; }
  .banner-q { font-size:13px; color:#FFF3D6; line-height:1.45; white-space:pre-wrap; word-break:break-word; }
  .banner-actions { display:flex; gap:8px; }
  .btn-primary {
    background:var(--lime); color:#0A0B0E; border:none; border-radius:10px;
    padding:8px 14px; font-size:12.5px; font-weight:800; cursor:pointer;
  }
  .btn-ghost {
    background:var(--raised); color:var(--txt); border:1px solid var(--bd);
    border-radius:10px; padding:8px 14px; font-size:12.5px; font-weight:700; cursor:pointer;
  }

  .steps-drawer {
    background:#0D0F14; border-bottom:1px solid var(--line); padding:8px 12px;
    max-height:190px; overflow-y:auto; display:none; flex:none;
  }
  .steps-drawer.show { display:block; }
  .step-row { display:flex; align-items:flex-start; gap:8px; padding:4px 0; font-size:12px; border-bottom:1px solid rgba(30,34,45,.6); }
  .step-row:last-child { border-bottom:none; }
  .step-ic { font-family:var(--mono); font-weight:800; width:14px; text-align:center; flex:none; }
  .step-ic.done { color:var(--lime); }
  .step-ic.error { color:var(--coral); }
  .step-ic.running { color:var(--amber); }
  .step-desc { flex:1; color:#D6DCE8; word-break:break-word; }
  .step-dur { font-family:var(--mono); font-size:10.5px; color:var(--dim); flex:none; }

  /* Chat stream */
  main {
    flex:1; min-height:0; overflow-y:auto; padding:12px;
    display:flex; flex-direction:column; gap:12px;
  }
  .empty {
    margin:auto; text-align:center; max-width:300px; display:flex; flex-direction:column; align-items:center; gap:8px;
  }
  .empty h2 { margin:4px 0 0; font-size:18px; font-weight:800; }
  .empty p { margin:0; font-size:12.5px; color:var(--mut); line-height:1.5; }

  .msg-wrap { display:flex; flex-direction:column; gap:5px; min-width:0; }
  .msg-wrap.user { align-items:flex-end; }
  .msg-wrap.jarvis { align-items:flex-start; }
  .msg-wrap.note, .msg-wrap.warn { align-items:center; }

  .bubble {
    max-width:92%; padding:10px 14px; font-size:14px; line-height:1.55; word-break:break-word;
  }
  .bubble.user {
    background:var(--lime-bg); border:1px solid rgba(184,255,0,.38);
    border-radius:20px 20px 6px 20px; white-space:pre-wrap;
  }
  .bubble.jarvis {
    background:var(--surface); border:1px solid var(--line);
    border-radius:20px 20px 20px 6px;
  }
  .bubble.jarvis.wide { width:94%; }
  .bubble.note {
    background:rgba(25,28,36,.65); border:1px solid var(--line); border-radius:12px;
    padding:4px 11px; font-size:11.5px; font-style:italic; color:var(--mut); text-align:center;
  }
  .bubble.warn {
    width:100%; max-width:100%; background:#2B2009; border:1px solid rgba(255,176,32,.5);
    border-radius:14px; color:var(--amber); font-size:12.5px;
  }

  .meta-row {
    display:flex; align-items:center; gap:8px; padding-left:6px; flex-wrap:wrap;
    font-size:11px; color:var(--dim);
  }
  .badge-model { font-weight:700; display:inline-flex; align-items:center; gap:5px; }
  .badge-dot { width:5px; height:5px; border-radius:50%; background:currentColor; }
  .act-link {
    background:none; border:none; padding:2px 6px; border-radius:6px;
    font-size:11px; font-weight:600; color:var(--mut); cursor:pointer;
  }
  .act-link:active { background:var(--raised); color:var(--lime); }

  /* Markdown elements */
  .md { display:flex; flex-direction:column; gap:5px; min-width:0; }
  .md h1 { margin:4px 0 0; font-size:16.5px; font-weight:800; color:#fff; }
  .md h2 { margin:4px 0 0; font-size:15px; font-weight:700; color:#fff; }
  .md h3 { margin:3px 0 0; font-size:14px; font-weight:700; color:var(--txt); }
  .md p { margin:0; }
  .md a { color:var(--lime); text-decoration:underline; }
  .md code.inline {
    background:var(--raised); border:1px solid rgba(43,49,64,.8); color:#D8FF78;
    font-family:var(--mono); font-size:12px; padding:1px 5px; border-radius:6px;
  }
  .md-li { display:flex; align-items:flex-start; gap:8px; padding-left:4px; }
  .md-dot { width:5px; height:5px; border-radius:50%; background:var(--lime); margin-top:8px; flex:none; }
  .md-num { font-family:var(--mono); font-size:12px; font-weight:700; color:var(--lime); min-width:18px; margin-top:1px; flex:none; }
  .md-table-wrap { overflow-x:auto; border:1px solid var(--bd); border-radius:10px; background:#0D0F14; margin:4px 0; }
  .md-table { width:100%; border-collapse:collapse; font-size:12px; }
  .md-table th { background:var(--raised); padding:6px 9px; text-align:left; border-bottom:1px solid var(--bd); white-space:nowrap; }
  .md-table td { padding:5px 9px; border-bottom:1px solid var(--line); color:#D6DCE8; }
  .md-table tr:last-child td { border-bottom:none; }

  .code-card { border:1px solid var(--bd); border-radius:12px; background:#0D0F14; overflow:hidden; margin:4px 0; }
  .code-head {
    display:flex; align-items:center; justify-content:space-between; gap:6px;
    padding:6px 10px; background:var(--surface); border-bottom:1px solid var(--line);
  }
  .code-lang { font-family:var(--mono); font-size:10.5px; font-weight:700; color:var(--mut); text-transform:uppercase; }
  .code-pre { margin:0; padding:10px; font-family:var(--mono); font-size:11.5px; overflow-x:auto; white-space:pre-wrap; word-break:break-word; }
  .sandbox-frame { width:100%; height:260px; border:0; display:block; background:#0A0B0E; }

  .think-box {
    border:1px solid var(--line); border-radius:10px; background:#0D0F14; margin-bottom:6px; overflow:hidden;
  }
  .think-toggle {
    width:100%; background:none; border:none; padding:6px 9px; display:flex; align-items:center; gap:6px;
    font-size:11.5px; font-weight:600; color:#CFD5E2; cursor:pointer; text-align:left;
  }
  .think-body {
    padding:8px 10px; border-top:1px solid var(--line); font-size:11.5px; font-style:italic;
    color:var(--mut); white-space:pre-wrap; display:none; max-height:180px; overflow-y:auto;
  }
  .think-box.open .think-body { display:block; }

  /* Queue bar */
  .queue-bar {
    display:none; align-items:center; gap:6px; padding:6px 12px; background:#0E1015;
    border-top:1px solid var(--line); overflow-x:auto; flex:none;
  }
  .queue-bar.show { display:flex; }

  /* Footer composer */
  footer {
    display:flex; flex-direction:column; gap:8px; padding:8px 12px calc(10px + env(safe-area-inset-bottom));
    background:var(--surface); border-top:1px solid var(--line); flex:none;
  }
  .composer-row { display:flex; align-items:center; gap:7px; }
  #cmd {
    flex:1; min-width:0; background:var(--bg); border:1px solid var(--bd); border-radius:14px;
    padding:10px 13px; font-size:14.5px; outline:none;
  }
  #cmd:focus { border-color:var(--lime); }
  .composer-tools { display:flex; align-items:center; gap:6px; }
  .model-pill {
    flex:1; min-width:0; height:32px; padding:0 11px; border-radius:10px;
    background:var(--raised); border:1px solid var(--bd); color:var(--txt);
    font-size:12px; font-weight:700; display:flex; align-items:center; gap:6px; cursor:pointer;
    overflow:hidden;
  }
  .model-pill span.lbl { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .send-btn {
    height:40px; padding:0 16px; border-radius:13px; border:none;
    background:var(--lime); color:#0A0B0E; font-weight:800; font-size:13.5px; cursor:pointer; flex:none;
  }
  .stop-btn {
    height:40px; padding:0 14px; border-radius:13px; border:1px solid var(--coral);
    background:#2C1218; color:var(--coral); font-weight:800; font-size:13px; cursor:pointer; display:none; flex:none;
  }

  /* Modals / Drawers */
  .overlay {
    position:fixed; inset:0; background:rgba(6,7,10,.88); backdrop-filter:blur(4px);
    display:none; align-items:center; justify-content:center; padding:18px; z-index:40;
  }
  .overlay.show { display:flex; }
  .sheet {
    width:100%; max-width:390px; max-height:82dvh; overflow-y:auto;
    background:var(--surface); border:1px solid var(--bd); border-radius:20px; padding:18px;
    display:flex; flex-direction:column; gap:12px;
  }
  .sheet-head { display:flex; align-items:center; justify-content:space-between; }
  .sheet-title { font-size:16px; font-weight:800; }
  .pin-input {
    width:100%; background:var(--bg); border:1px solid var(--bd); border-radius:12px;
    padding:12px; font-family:var(--mono); font-size:22px; letter-spacing:6px; text-align:center;
  }
  .pin-err { font-size:12px; color:var(--coral); display:none; text-align:center; }
  .mode-group { display:flex; flex-direction:column; gap:6px; }
  .mode-name { font-size:11px; font-weight:800; letter-spacing:1px; text-transform:uppercase; color:var(--mut); }
  .mode-item {
    width:100%; text-align:left; padding:10px 12px; border-radius:12px;
    background:var(--raised); border:1px solid var(--bd); cursor:pointer;
    display:flex; align-items:center; justify-content:space-between; gap:8px;
  }
  .mode-item.active { background:var(--lime-bg); border-color:rgba(184,255,0,.55); color:var(--lime); }
  .chat-item {
    display:flex; align-items:center; gap:8px; padding:10px 11px; border-radius:12px;
    background:var(--raised); border:1px solid var(--line);
  }
  .chat-open { flex:1; min-width:0; background:none; border:none; text-align:left; cursor:pointer; padding:0; }
  .chat-t { font-size:13px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .chat-s { font-size:11px; color:var(--mut); margin-top:2px; }
</style>
</head>
<body>
<header>
  <div class="orb" id="orb"></div>
  <div class="brand">
    <div class="brand-row">
      <span class="title">ORBI</span>
      <span class="pill-live off" id="connPill">Offline</span>
    </div>
    <div class="sub" id="statusSub">Connecting…</div>
  </div>
  <div class="spacer"></div>
  <button class="icon-btn" id="stepsBtn" type="button">Steps <span id="stepCount">0</span></button>
  <button class="icon-btn" id="chatsBtn" type="button">Chats</button>
  <button class="icon-btn" id="muteBtn" type="button" title="Toggle PC voice">Vol</button>
  <button class="icon-btn" id="langBtn" type="button">EN</button>
</header>

<div class="strip" id="quickStrip" style="display:none"></div>
<div class="strip" id="timerStrip" style="display:none"></div>

<div class="banner" id="confirmBanner">
  <div class="banner-q" id="confirmText"></div>
  <div class="banner-actions">
    <button class="btn-primary" id="confirmYes" type="button">Allow</button>
    <button class="btn-ghost" id="confirmNo" type="button">Deny</button>
  </div>
</div>

<div class="steps-drawer" id="stepsDrawer"></div>

<main id="chat"></main>

<div class="queue-bar" id="queueBar"></div>

<footer>
  <div class="composer-tools">
    <button class="model-pill" id="modelBtn" type="button">
      <span class="badge-dot" style="color:var(--lime)"></span>
      <span class="lbl" id="modelLbl">Orbi</span>
      <span style="color:var(--mut);font-size:11px">▾</span>
    </button>
    <button class="icon-btn" id="newChatBtn" type="button">+ New</button>
    <button class="icon-btn" id="micBtn" type="button">Mic</button>
    <button class="icon-btn" id="logoutBtn" type="button" title="Disconnect">PIN</button>
  </div>
  <div class="composer-row">
    <input id="cmd" placeholder="Message Orbi…" autocomplete="off">
    <button class="stop-btn" id="stopBtn" type="button">Stop</button>
    <button class="send-btn" id="sendBtn" type="button">Send</button>
  </div>
</footer>

<!-- PIN Pairing Modal -->
<div class="overlay" id="pinModal">
  <div class="sheet">
    <div class="sheet-head">
      <div class="sheet-title">Connect to Orbi PC</div>
    </div>
    <div style="font-size:12.5px;color:var(--mut);line-height:1.45">
      Enter the 6-digit pairing PIN shown in Orbi Desktop &rarr; Remote.
    </div>
    <input class="pin-input" id="pinIn" type="password" inputmode="numeric" maxlength="8" placeholder="••••••" autocomplete="one-time-code">
    <div class="pin-err" id="pinErr">Incorrect PIN</div>
    <button class="btn-primary" id="pairBtn" type="button" style="width:100%;padding:11px">Connect</button>
  </div>
</div>

<!-- Model Picker Sheet -->
<div class="overlay" id="modelModal">
  <div class="sheet">
    <div class="sheet-head">
      <div class="sheet-title">Choose AI Model</div>
      <button class="icon-btn" id="closeModelBtn" type="button">✕</button>
    </div>
    <div id="modelList" style="display:flex;flex-direction:column;gap:12px"></div>
  </div>
</div>

<!-- Chats History Sheet -->
<div class="overlay" id="chatsModal">
  <div class="sheet">
    <div class="sheet-head">
      <div class="sheet-title">Saved Chats</div>
      <div style="display:flex;gap:6px">
        <button class="btn-primary" id="sheetNewChatBtn" type="button" style="padding:5px 10px">+ New</button>
        <button class="icon-btn" id="closeChatsBtn" type="button">✕</button>
      </div>
    </div>
    <div id="chatsList" style="display:flex;flex-direction:column;gap:8px"></div>
  </div>
</div>

<script>
(() => {
  'use strict';
  // Token lives strictly in JS memory (never localStorage/sessionStorage).
  let token = '';
  let es = null;
  let reconnectTimer = null;
  let state = {
    state: 'idle', status: '', busy: false, mode: 'local', modeName: 'Orbi Tools',
    modes: [], model: '', modelLabel: 'Orbi', lang: 'en', muted: false,
    messages: [], steps: [], timers: [], timersAt: Date.now(), quick: [],
    queue: [], chats: [], confirm: null, host: ''
  };
  let showSteps = false;

  const $ = id => document.getElementById(id);

  function authHeaders(extra) {
    const h = Object.assign({ 'Content-Type': 'application/json' }, extra || {});
    if (token) h['Authorization'] = 'Bearer ' + token;
    return h;
  }

  async function api(path, body) {
    const res = await fetch(path, {
      method: body !== undefined ? 'POST' : 'GET',
      headers: authHeaders(),
      body: body !== undefined ? JSON.stringify(body) : undefined,
      credentials: 'omit'
    });
    if (res.status === 401) {
      handleUnauthorized();
      throw new Error('unauthorized');
    }
    return res;
  }

  function handleUnauthorized() {
    token = '';
    if (es) { try { es.close(); } catch (_) {} es = null; }
    $('connPill').textContent = 'Locked';
    $('connPill').className = 'pill-live off';
    $('pinModal').classList.add('show');
  }

  function badgeColor(modelName) {
    const m = String(modelName || '');
    if (/orbi tools|orbi:tools/i.test(m)) return 'var(--emerald)';
    if (/openrouter/i.test(m)) return 'var(--cyan)';
    if (/claude|opus|sonnet|haiku|local|qwen|llama|gemma|ollama/i.test(m)) return 'var(--amber)';
    return 'var(--lime)';
  }

  function mmss(sec) {
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return m + ':' + (r < 10 ? '0' : '') + r;
  }

  function isSandboxCode(lang, code) {
    const l = (lang || '').toLowerCase();
    const c = (code || '').trim();
    if (l === 'svg' || /^<svg[\s>]/i.test(c)) return 'svg';
    if (l === 'html' || l === 'htm') {
      if (/<(?:!doctype|html|body|canvas|svg|script|style|div|button|form)\b/i.test(c)) return 'html';
    }
    return null;
  }

  function buildSrcDoc(kind, code) {
    if (kind === 'html' && /<!doctype\s+html|<html[\s>]/i.test(code)) return code;
    return '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      + '<style>html,body{margin:0;padding:12px;background:#0A0B0E;color:#F1F3F7;font-family:system-ui,sans-serif;min-height:100%;display:flex;align-items:center;justify-content:center}svg{max-width:100%;height:auto}</style>'
      + '</head><body>' + code + '</body></html>';
  }

  // Safe DOM inline token renderer (zero innerHTML, https?:// links only)
  function appendInline(parent, text) {
    const re = /(\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|`([^`]+)`|\*\*([^*]+)\*\*|\*([^*]+)\*)/g;
    let last = 0, m;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      if (m[2] && m[3]) {
        const a = document.createElement('a');
        a.href = m[3];
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        a.textContent = m[2];
        parent.appendChild(a);
      } else if (m[4]) {
        const c = document.createElement('code');
        c.className = 'inline';
        c.textContent = m[4];
        parent.appendChild(c);
      } else if (m[5]) {
        const b = document.createElement('strong');
        b.textContent = m[5];
        parent.appendChild(b);
      } else if (m[6]) {
        const em = document.createElement('em');
        em.textContent = m[6];
        parent.appendChild(em);
      }
      last = re.lastIndex;
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
  }

  function splitTableRow(line) {
    return line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(c => c.trim());
  }

  function isTableSep(line) {
    const t = line.trim();
    if (!t.includes('|') || !t.includes('-')) return false;
    const cells = splitTableRow(t);
    return cells.length > 0 && cells.every(c => /^:?-{2,}:?$/.test(c));
  }

  function renderMarkdownBlock(text) {
    const root = document.createElement('div');
    root.className = 'md';
    const lines = String(text || '').split(/\r?\n/);
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (line.includes('|') && i + 1 < lines.length && isTableSep(lines[i + 1])) {
        const headers = splitTableRow(line);
        const rows = [];
        let j = i + 2;
        while (j < lines.length && lines[j].includes('|') && lines[j].trim()) {
          rows.push(splitTableRow(lines[j]));
          j++;
        }
        const wrap = document.createElement('div');
        wrap.className = 'md-table-wrap';
        const tbl = document.createElement('table');
        tbl.className = 'md-table';
        const thead = document.createElement('thead');
        const htr = document.createElement('tr');
        headers.forEach(h => { const th = document.createElement('th'); appendInline(th, h); htr.appendChild(th); });
        thead.appendChild(htr);
        tbl.appendChild(thead);
        const tbody = document.createElement('tbody');
        rows.forEach(r => {
          const tr = document.createElement('tr');
          headers.forEach((_, ci) => { const td = document.createElement('td'); appendInline(td, r[ci] || ''); tr.appendChild(td); });
          tbody.appendChild(tr);
        });
        tbl.appendChild(tbody);
        wrap.appendChild(tbl);
        root.appendChild(wrap);
        i = j;
        continue;
      }
      if (line.startsWith('### ')) { const el = document.createElement('h3'); appendInline(el, line.slice(4)); root.appendChild(el); i++; continue; }
      if (line.startsWith('## ')) { const el = document.createElement('h2'); appendInline(el, line.slice(3)); root.appendChild(el); i++; continue; }
      if (line.startsWith('# ')) { const el = document.createElement('h1'); appendInline(el, line.slice(2)); root.appendChild(el); i++; continue; }
      if (/^\s*[-*•]\s+/.test(line)) {
        const row = document.createElement('div'); row.className = 'md-li';
        const dot = document.createElement('span'); dot.className = 'md-dot';
        const body = document.createElement('span'); appendInline(body, line.replace(/^\s*[-*•]\s+/, ''));
        row.appendChild(dot); row.appendChild(body); root.appendChild(row); i++; continue;
      }
      const ol = line.match(/^\s*(\d+)\.\s+(.*)$/);
      if (ol) {
        const row = document.createElement('div'); row.className = 'md-li';
        const num = document.createElement('span'); num.className = 'md-num'; num.textContent = ol[1] + '.';
        const body = document.createElement('span'); appendInline(body, ol[2]);
        row.appendChild(num); row.appendChild(body); root.appendChild(row); i++; continue;
      }
      if (!line.trim()) { const sp = document.createElement('div'); sp.style.height = '4px'; root.appendChild(sp); i++; continue; }
      const p = document.createElement('p'); appendInline(p, line); root.appendChild(p); i++;
    }
    return root;
  }

  function renderRichBody(text) {
    const frag = document.createDocumentFragment();
    const re = /```([a-zA-Z0-9_+-]*)[ \t]*\r?\n([\s\S]*?)```/g;
    let last = 0, m, hasWide = false;
    while ((m = re.exec(text)) !== null) {
      const before = text.slice(last, m.index).trim();
      if (before) frag.appendChild(renderMarkdownBlock(before));
      const lang = m[1] || 'code';
      const code = m[2].replace(/\r?\n$/, '');
      const sbKind = isSandboxCode(lang, code);
      const card = document.createElement('div');
      card.className = 'code-card';
      const head = document.createElement('div');
      head.className = 'code-head';
      const lspan = document.createElement('span');
      lspan.className = 'code-lang';
      lspan.textContent = sbKind ? (sbKind.toUpperCase() + ' PREVIEW') : lang.toUpperCase();
      const btns = document.createElement('div');
      btns.style.display = 'flex'; btns.style.gap = '6px';

      const pre = document.createElement('pre');
      pre.className = 'code-pre';
      pre.textContent = code;

      if (sbKind) {
        hasWide = true;
        const iframe = document.createElement('iframe');
        iframe.className = 'sandbox-frame';
        iframe.setAttribute('sandbox', 'allow-scripts');
        iframe.setAttribute('referrerpolicy', 'no-referrer');
        iframe.srcdoc = buildSrcDoc(sbKind, code);
        pre.style.display = 'none';

        const toggleBtn = document.createElement('button');
        toggleBtn.className = 'act-link';
        toggleBtn.type = 'button';
        toggleBtn.textContent = 'Code';
        toggleBtn.onclick = () => {
          const showingCode = pre.style.display !== 'none';
          pre.style.display = showingCode ? 'none' : 'block';
          iframe.style.display = showingCode ? 'block' : 'none';
          toggleBtn.textContent = showingCode ? 'Code' : 'Preview';
        };
        btns.appendChild(toggleBtn);
        head.appendChild(lspan); head.appendChild(btns);
        card.appendChild(head); card.appendChild(iframe); card.appendChild(pre);
      } else {
        head.appendChild(lspan); head.appendChild(btns);
        card.appendChild(head); card.appendChild(pre);
      }

      const copyBtn = document.createElement('button');
      copyBtn.className = 'act-link';
      copyBtn.type = 'button';
      copyBtn.textContent = 'Copy';
      copyBtn.onclick = () => {
        navigator.clipboard && navigator.clipboard.writeText(code).catch(() => {});
        copyBtn.textContent = 'Copied';
        setTimeout(() => { copyBtn.textContent = 'Copy'; }, 1200);
      };
      btns.appendChild(copyBtn);
      frag.appendChild(card);
      last = re.lastIndex;
    }
    const tail = text.slice(last).trim();
    if (tail || last === 0) frag.appendChild(renderMarkdownBlock(tail || text));
    if (/^\|.+\|\s*$/m.test(text)) hasWide = true;
    return { frag, hasWide };
  }

  function renderHeader() {
    const orb = $('orb');
    orb.className = 'orb ' + (state.state || 'idle');
    const stText = state.status || (state.busy ? 'Working…' : (state.host ? state.host + ' · Ready' : 'Ready'));
    $('statusSub').textContent = stText;
    $('stopBtn').style.display = state.busy ? 'inline-block' : 'none';
    $('modelLbl').textContent = state.modelLabel || state.modeName || 'Orbi';
    $('langBtn').textContent = (state.lang || 'en').toUpperCase();
    $('muteBtn').textContent = state.muted ? 'Muted' : 'Vol';
    $('muteBtn').className = 'icon-btn' + (state.muted ? ' danger' : '');
    $('stepCount').textContent = String((state.steps || []).length);
    $('stepsBtn').className = 'icon-btn' + (showSteps ? ' active' : '');
  }

  function renderQuick() {
    const el = $('quickStrip');
    const list = state.quick || [];
    el.textContent = '';
    if (!list.length) { el.style.display = 'none'; return; }
    el.style.display = 'flex';
    list.forEach(item => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip' + (item.accent && item.accent !== 'neutral' ? ' ' + item.accent : '');
      b.textContent = item.label || item.cmd;
      b.onclick = () => sendText(item.cmd);
      el.appendChild(b);
    });
  }

  function renderTimers() {
    const el = $('timerStrip');
    const list = state.timers || [];
    el.textContent = '';
    if (!list.length) { el.style.display = 'none'; return; }
    el.style.display = 'flex';
    const elapsed = Math.floor((Date.now() - (state.timersAt || Date.now())) / 1000);
    list.forEach(t => {
      const left = Math.max(0, Number(t.remaining || 0) - elapsed);
      const chip = document.createElement('span');
      chip.className = 'timer-chip';
      const lbl = document.createElement('span');
      lbl.textContent = (t.is_action ? '⚡ ' : '⏱ ') + (t.label ? t.label + ' ' : '') + mmss(left);
      const x = document.createElement('button');
      x.type = 'button'; x.textContent = '×'; x.title = 'Cancel timer';
      x.onclick = () => api('/api/timers/cancel', { label: t.label || '' }).catch(() => {});
      chip.appendChild(lbl); chip.appendChild(x); el.appendChild(chip);
    });
  }

  function renderSteps() {
    const el = $('stepsDrawer');
    el.classList.toggle('show', showSteps);
    el.textContent = '';
    const steps = state.steps || [];
    if (!steps.length) {
      const d = document.createElement('div');
      d.style.color = 'var(--mut)'; d.style.fontSize = '12px';
      d.textContent = 'No steps yet.';
      el.appendChild(d);
      return;
    }
    steps.forEach(s => {
      const row = document.createElement('div'); row.className = 'step-row';
      const ic = document.createElement('span');
      ic.className = 'step-ic ' + (s.status || 'done');
      ic.textContent = s.status === 'done' ? '✓' : s.status === 'error' ? '✕' : '●';
      const desc = document.createElement('span'); desc.className = 'step-desc';
      desc.textContent = s.desc || s.name || '';
      row.appendChild(ic); row.appendChild(desc);
      if (s.duration > 0) {
        const dur = document.createElement('span'); dur.className = 'step-dur';
        dur.textContent = Number(s.duration).toFixed(1) + 's';
        row.appendChild(dur);
      }
      el.appendChild(row);
    });
  }

  function renderConfirm() {
    const c = state.confirm;
    const el = $('confirmBanner');
    if (!c || !c.id) { el.classList.remove('show'); return; }
    $('confirmText').textContent = c.question || 'Confirm action on PC?';
    el.classList.add('show');
  }

  function renderQueue() {
    const bar = $('queueBar');
    const q = state.queue || [];
    bar.textContent = '';
    if (!q.length) { bar.classList.remove('show'); return; }
    bar.classList.add('show');
    q.forEach((txt, idx) => {
      const chip = document.createElement('span'); chip.className = 'chip amber';
      chip.textContent = 'Queued: ' + txt.slice(0, 34) + (txt.length > 34 ? '…' : '') + ' ×';
      chip.onclick = () => api('/api/queue/remove', { index: idx }).catch(() => {});
      bar.appendChild(chip);
    });
  }

  function renderMessages(scrollBottom) {
    const box = $('chat');
    const atBottom = scrollBottom || (box.scrollHeight - box.scrollTop - box.clientHeight < 140);
    box.textContent = '';
    const msgs = state.messages || [];
    if (!msgs.length) {
      const emp = document.createElement('div'); emp.className = 'empty';
      const h = document.createElement('h2'); h.textContent = 'Orbi Remote Ready';
      const p = document.createElement('p');
      p.textContent = 'Send a command or chat with your Windows PC session. Everything stays synced in real time.';
      emp.appendChild(h); emp.appendChild(p); box.appendChild(emp);
      return;
    }
    msgs.forEach(m => {
      const role = m.role === 'user' ? 'user' : m.role === 'warn' ? 'warn' : m.role === 'jarvis' ? 'jarvis' : 'note';
      const wrap = document.createElement('div'); wrap.className = 'msg-wrap ' + role;
      const bub = document.createElement('div'); bub.className = 'bubble ' + role;
      if (role === 'jarvis') {
        if (m.thinking) {
          const tb = document.createElement('div'); tb.className = 'think-box';
          const btn = document.createElement('button'); btn.type = 'button'; btn.className = 'think-toggle';
          btn.textContent = '✦ Thought process ▾';
          btn.onclick = () => tb.classList.toggle('open');
          const tbody = document.createElement('div'); tbody.className = 'think-body';
          tbody.textContent = m.thinking;
          tb.appendChild(btn); tb.appendChild(tbody); bub.appendChild(tb);
        }
        const rich = renderRichBody(m.text || '');
        if (rich.hasWide) bub.classList.add('wide');
        bub.appendChild(rich.frag);
      } else {
        bub.textContent = m.text || '';
      }
      wrap.appendChild(bub);

      if (role === 'jarvis') {
        const meta = document.createElement('div'); meta.className = 'meta-row';
        const label = m.modelLabel || m.model || 'Orbi';
        const mb = document.createElement('span'); mb.className = 'badge-model'; mb.style.color = badgeColor(label);
        const dot = document.createElement('span'); dot.className = 'badge-dot';
        mb.appendChild(dot); mb.appendChild(document.createTextNode(label));
        meta.appendChild(mb);
        if (m.ts) {
          const ts = document.createElement('span'); ts.style.fontFamily = 'var(--mono)'; ts.textContent = m.ts;
          meta.appendChild(ts);
        }
        const cp = document.createElement('button'); cp.type = 'button'; cp.className = 'act-link'; cp.textContent = 'Copy';
        cp.onclick = () => {
          navigator.clipboard && navigator.clipboard.writeText(m.text || '').catch(() => {});
          cp.textContent = 'Copied'; setTimeout(() => { cp.textContent = 'Copy'; }, 1200);
        };
        const sp = document.createElement('button'); sp.type = 'button'; sp.className = 'act-link'; sp.textContent = 'Speak PC';
        sp.onclick = () => api('/api/speak', { text: m.text || '' }).catch(() => {});
        meta.appendChild(cp); meta.appendChild(sp);
        wrap.appendChild(meta);
      }
      box.appendChild(wrap);
    });
    if (atBottom) box.scrollTop = box.scrollHeight;
  }

  function applySnapshot(d) {
    state = Object.assign({}, state, d, { timersAt: Date.now() });
    renderHeader(); renderQuick(); renderTimers(); renderSteps(); renderConfirm(); renderQueue(); renderMessages(true);
  }

  function renderModelSheet() {
    const list = $('modelList');
    list.textContent = '';
    (state.modes || []).forEach(mode => {
      const grp = document.createElement('div'); grp.className = 'mode-group';
      const hd = document.createElement('div'); hd.className = 'mode-name';
      hd.textContent = mode.name + (mode.ready ? '' : ' (Setup on PC)');
      grp.appendChild(hd);
      if (mode.models && mode.models.length) {
        mode.models.forEach(mm => {
          const active = state.mode === mode.id && state.model === mm.id;
          const b = document.createElement('button'); b.type = 'button';
          b.className = 'mode-item' + (active ? ' active' : '');
          const left = document.createElement('span'); left.textContent = mm.name;
          const right = document.createElement('span'); right.style.fontSize = '11px'; right.textContent = active ? '✓' : '';
          b.appendChild(left); b.appendChild(right);
          b.onclick = async () => {
            $('modelModal').classList.remove('show');
            await api('/api/model', { mode: mode.id, model: mm.id }).catch(() => {});
            syncState();
          };
          grp.appendChild(b);
        });
      } else {
        const active = state.mode === mode.id;
        const b = document.createElement('button'); b.type = 'button';
        b.className = 'mode-item' + (active ? ' active' : '');
        const left = document.createElement('span'); left.textContent = mode.name;
        const right = document.createElement('span'); right.style.fontSize = '11px'; right.textContent = active ? '✓' : '';
        b.appendChild(left); b.appendChild(right);
        b.onclick = async () => {
          $('modelModal').classList.remove('show');
          await api('/api/mode', { mode: mode.id }).catch(() => {});
          syncState();
        };
        grp.appendChild(b);
      }
      list.appendChild(grp);
    });
  }

  async function openChatsSheet() {
    $('chatsModal').classList.add('show');
    const list = $('chatsList');
    list.textContent = 'Loading…';
    try {
      const res = await api('/api/chats');
      const d = await res.json();
      const chats = d.chats || [];
      list.textContent = '';
      if (!chats.length) {
        const empty = document.createElement('div'); empty.style.color = 'var(--mut)'; empty.style.fontSize = '13px';
        empty.textContent = 'No saved chats yet.';
        list.appendChild(empty);
        return;
      }
      chats.forEach(c => {
        const row = document.createElement('div'); row.className = 'chat-item';
        const openBtn = document.createElement('button'); openBtn.type = 'button'; openBtn.className = 'chat-open';
        const t = document.createElement('div'); t.className = 'chat-t'; t.textContent = c.title || 'Chat';
        const s = document.createElement('div'); s.className = 'chat-s'; s.textContent = (c.started || '') + ' · ' + (c.count || 0) + ' msgs';
        openBtn.appendChild(t); openBtn.appendChild(s);
        openBtn.onclick = async () => {
          $('chatsModal').classList.remove('show');
          await api('/api/chats/open', { id: c.id }).catch(() => {});
          syncState();
        };
        const del = document.createElement('button'); del.type = 'button'; del.className = 'icon-btn danger'; del.textContent = '✕';
        del.onclick = async () => {
          await api('/api/chats/delete', { id: c.id }).catch(() => {});
          openChatsSheet();
        };
        row.appendChild(openBtn); row.appendChild(del); list.appendChild(row);
      });
    } catch (_) {}
  }

  async function syncState() {
    if (!token) return;
    try {
      const r = await api('/api/state');
      const d = await r.json();
      applySnapshot(d);
    } catch (_) {}
  }

  async function connectSSE() {
    if (!token) return;
    if (es) { try { es.close(); } catch (_) {} es = null; }
    try {
      const tr = await api('/api/sse-ticket', {});
      const td = await tr.json();
      if (!td.ticket) return;
      es = new EventSource('/api/events?ticket=' + encodeURIComponent(td.ticket));
      es.onopen = () => {
        $('connPill').textContent = 'Live';
        $('connPill').className = 'pill-live';
      };
      es.addEventListener('snapshot', e => {
        try { applySnapshot(JSON.parse(e.data)); } catch (_) {}
      });
      es.addEventListener('state', e => {
        try {
          const d = JSON.parse(e.data);
          state.state = d.state || 'idle';
          state.status = d.status || '';
          state.busy = d.state === 'thinking' || d.state === 'listening';
          renderHeader();
        } catch (_) {}
      });
      es.addEventListener('info', e => {
        try {
          const d = JSON.parse(e.data);
          Object.assign(state, d);
          renderHeader();
        } catch (_) {}
      });
      es.addEventListener('message', e => {
        try {
          const m = JSON.parse(e.data);
          state.messages = (state.messages || []).concat([m]);
          renderMessages(true);
        } catch (_) {}
      });
      es.addEventListener('step', e => {
        try {
          const ev = JSON.parse(e.data).event || {};
          const steps = (state.steps || []).slice();
          if (ev.type === 'start') {
            steps.push({ desc: ev.desc || ev.name || 'Step', status: 'running', duration: 0 });
          } else if (steps.length) {
            const last = Object.assign({}, steps[steps.length - 1]);
            last.status = ev.type === 'error' ? 'error' : 'done';
            if (ev.duration) last.duration = ev.duration;
            steps[steps.length - 1] = last;
          }
          state.steps = steps;
          renderHeader(); renderSteps();
        } catch (_) {}
      });
      es.addEventListener('timer', e => {
        try {
          const d = JSON.parse(e.data);
          state.timers = d.timers || [];
          state.timersAt = Date.now();
          renderTimers();
        } catch (_) {}
      });
      es.addEventListener('queue', e => {
        try {
          state.queue = JSON.parse(e.data).items || [];
          renderQueue();
        } catch (_) {}
      });
      es.addEventListener('confirm', e => {
        try { state.confirm = JSON.parse(e.data); renderConfirm(); } catch (_) {}
      });
      es.addEventListener('confirm_done', () => {
        state.confirm = null; renderConfirm();
      });
      es.addEventListener('chat_reset', () => { syncState(); });
      es.onerror = () => {
        $('connPill').textContent = 'Reconnecting…';
        $('connPill').className = 'pill-live off';
        if (es) { try { es.close(); } catch (_) {} es = null; }
        clearTimeout(reconnectTimer);
        if (token) reconnectTimer = setTimeout(() => { syncState(); connectSSE(); }, 2000);
      };
    } catch (_) {
      clearTimeout(reconnectTimer);
      if (token) reconnectTimer = setTimeout(connectSSE, 2500);
    }
  }

  async function pairWithPin(pinValue) {
    const clean = String(pinValue || '').trim();
    if (!clean) return;
    $('pinErr').style.display = 'none';
    try {
      const r = await fetch('/api/pair', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pin: clean, device: navigator.userAgent.includes('Android') ? 'Android Browser' : navigator.userAgent.includes('iPhone') ? 'iPhone Browser' : 'Web Browser' }),
        credentials: 'omit'
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || !d.token) {
        $('pinErr').textContent = r.status === 429 ? 'Too many attempts — wait a minute.' : 'Incorrect PIN';
        $('pinErr').style.display = 'block';
        $('pinModal').classList.add('show');
        return;
      }
      token = d.token;
      $('pinIn').value = '';
      $('pinModal').classList.remove('show');
      await syncState();
      connectSSE();
    } catch (_) {
      $('pinErr').textContent = 'Cannot reach Orbi PC';
      $('pinErr').style.display = 'block';
      $('pinModal').classList.add('show');
    }
  }

  async function sendText(txt) {
    const clean = String(txt || '').trim();
    if (!clean) return;
    await api('/api/send', { text: clean }).catch(() => {});
  }

  // Wire UI controls
  $('pairBtn').onclick = () => pairWithPin($('pinIn').value);
  $('pinIn').addEventListener('keydown', e => { if (e.key === 'Enter') pairWithPin($('pinIn').value); });
  $('sendBtn').onclick = () => { const v = $('cmd').value.trim(); if (!v) return; $('cmd').value = ''; sendText(v); };
  $('cmd').addEventListener('keydown', e => { if (e.key === 'Enter') { const v = $('cmd').value.trim(); if (!v) return; $('cmd').value = ''; sendText(v); } });
  $('stopBtn').onclick = () => api('/api/stop', {}).catch(() => {});
  $('newChatBtn').onclick = () => api('/api/new_chat', {}).then(syncState).catch(() => {});
  $('sheetNewChatBtn').onclick = () => { $('chatsModal').classList.remove('show'); api('/api/new_chat', {}).then(syncState).catch(() => {}); };
  $('stepsBtn').onclick = () => { showSteps = !showSteps; renderHeader(); renderSteps(); };
  $('chatsBtn').onclick = openChatsSheet;
  $('closeChatsBtn').onclick = () => $('chatsModal').classList.remove('show');
  $('modelBtn').onclick = () => { renderModelSheet(); $('modelModal').classList.add('show'); };
  $('closeModelBtn').onclick = () => $('modelModal').classList.remove('show');
  $('muteBtn').onclick = () => api('/api/mute', { muted: !state.muted }).catch(() => {});
  $('langBtn').onclick = () => api('/api/language', { lang: state.lang === 'fi' ? 'en' : 'fi' }).catch(() => {});
  $('confirmYes').onclick = () => { if (state.confirm) api('/api/confirm', { id: state.confirm.id, ok: true }).catch(() => {}); state.confirm = null; renderConfirm(); };
  $('confirmNo').onclick = () => { if (state.confirm) api('/api/confirm', { id: state.confirm.id, ok: false }).catch(() => {}); state.confirm = null; renderConfirm(); };
  $('logoutBtn').onclick = async () => {
    try { await api('/api/disconnect', {}); } catch (_) {}
    handleUnauthorized();
  };
  $('micBtn').onclick = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { $('statusSub').textContent = 'Browser mic not supported'; return; }
    const rec = new SR();
    rec.lang = state.lang === 'fi' ? 'fi-FI' : 'en-US';
    $('micBtn').classList.add('active');
    $('micBtn').textContent = '…';
    rec.onresult = e => { const t = e.results[0][0].transcript; $('cmd').value = t; sendText(t); $('cmd').value = ''; };
    rec.onend = () => { $('micBtn').classList.remove('active'); $('micBtn').textContent = 'Mic'; };
    rec.start();
  };

  setInterval(() => { if ((state.timers || []).length) renderTimers(); }, 1000);

  // Auto-pair from QR URL fragment (#pin=123456), then immediately scrub fragment from address bar.
  const hashMatch = (location.hash || '').match(/pin=([0-9]{4,8})/);
  if (hashMatch) {
    try { history.replaceState(null, '', location.pathname); } catch (_) {}
    pairWithPin(hashMatch[1]);
  } else {
    $('pinModal').classList.add('show');
    setTimeout(() => $('pinIn').focus(), 120);
  }
})();
</script>
</body>
</html>
"""


class RemoteServer:
    """Thread-safe LAN HTTP + SSE server for Orbi Phone Remote (Android & Web)."""

    def __init__(
        self,
        get_state: Callable[[], dict],
        on_send: Callable[[str], None],
        on_stop: Callable[[], None],
        on_new_chat: Callable[[], None],
        pin_fn: Callable[[], str],
        port: int = DEFAULT_PORT,
        *,
        on_set_mode: Callable[[str], Any] | None = None,
        on_set_model: Callable[[str, str], Any] | None = None,
        on_set_language: Callable[[str], Any] | None = None,
        on_set_muted: Callable[[bool], Any] | None = None,
        on_speak: Callable[[str], Any] | None = None,
        on_list_chats: Callable[[], list] | None = None,
        on_open_chat: Callable[[str], list] | None = None,
        on_delete_chat: Callable[[str], bool] | None = None,
        on_remove_queued: Callable[[int], list] | None = None,
        on_cancel_timer: Callable[[str], list] | None = None,
        on_confirm: Callable[[str, bool], None] | None = None,
        on_clients_changed: Callable[[], None] | None = None,
        bus: RemoteEventBus | None = None,
        app_version: str = "1.5.0",
        host_name: str = "",
    ):
        self.get_state = get_state
        self.on_send = on_send
        self.on_stop = on_stop
        self.on_new_chat = on_new_chat
        self.pin_fn = pin_fn
        self.port = int(port)
        self.on_set_mode = on_set_mode
        self.on_set_model = on_set_model
        self.on_set_language = on_set_language
        self.on_set_muted = on_set_muted
        self.on_speak = on_speak
        self.on_list_chats = on_list_chats
        self.on_open_chat = on_open_chat
        self.on_delete_chat = on_delete_chat
        self.on_remove_queued = on_remove_queued
        self.on_cancel_timer = on_cancel_timer
        self.on_confirm = on_confirm
        self.on_clients_changed = on_clients_changed
        self.bus = bus or RemoteEventBus()
        self.app_version = str(app_version or "1.5.0")
        self.host_name = str(host_name or socket.gethostname() or "Orbi PC")

        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {}          # bearer token -> metadata
        self._sse_tickets: dict[str, float] = {}                # one-time ticket -> expires_at
        self._fail_log: dict[str, list[float]] = {}             # ip -> failed auth timestamps

    @property
    def running(self) -> bool:
        return self._httpd is not None

    def actual_port(self) -> int:
        return int(self._httpd.server_address[1]) if self._httpd else self.port

    def url(self) -> str:
        return f"http://{local_ip()}:{self.actual_port()}"

    def pair_url(self) -> str:
        pin = self.pin_fn()
        return f"{self.url()}/#pin={pin}" if pin else self.url()

    def clients(self) -> list[dict[str, Any]]:
        with self._lock:
            out = [
                {
                    "id": tok[:8],
                    "device": meta["device"],
                    "ip": meta["ip"],
                    "connectedAt": meta["connectedAt"],
                }
                for tok, meta in self._sessions.items()
            ]
        return out

    def client_count(self) -> int:
        with self._lock:
            return max(len(self._sessions), self.bus.client_count)

    def _notify_clients(self) -> None:
        if callable(self.on_clients_changed):
            try:
                self.on_clients_changed()
            except Exception:
                pass

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        if self.running:
            self.bus.publish(event_type, payload)

    def revoke_all_sessions(self) -> None:
        with self._lock:
            self._sessions.clear()
            self._sse_tickets.clear()
        self.bus.close_all()
        self._notify_clients()

    def _is_rate_limited(self, ip: str) -> bool:
        now = time.monotonic()
        with self._lock:
            stamps = [t for t in self._fail_log.get(ip, []) if now - t < _RATE_WINDOW_SEC]
            if stamps:
                self._fail_log[ip] = stamps
            else:
                self._fail_log.pop(ip, None)
            return len(stamps) >= _RATE_MAX_FAILS

    def _record_fail(self, ip: str) -> None:
        now = time.monotonic()
        with self._lock:
            stamps = [t for t in self._fail_log.get(ip, []) if now - t < _RATE_WINDOW_SEC]
            stamps.append(now)
            self._fail_log[ip] = stamps

    def _clear_fail(self, ip: str) -> None:
        with self._lock:
            self._fail_log.pop(ip, None)

    def _issue_session(self, device: str, ip: str) -> str:
        tok = secrets.token_urlsafe(32)
        clean_dev = (device or "Phone").strip()[:48] or "Phone"
        with self._lock:
            # Cap concurrent sessions to prevent unbounded memory growth
            if len(self._sessions) >= 16:
                oldest = next(iter(self._sessions))
                self._sessions.pop(oldest, None)
            self._sessions[tok] = {
                "device": clean_dev,
                "ip": ip,
                "connectedAt": int(time.time()),
            }
        self._notify_clients()
        return tok

    def _revoke_token(self, tok: str) -> None:
        removed = False
        with self._lock:
            if tok in self._sessions:
                self._sessions.pop(tok, None)
                removed = True
        if removed:
            self._notify_clients()

    def _issue_sse_ticket(self) -> str:
        now = time.monotonic()
        ticket = secrets.token_urlsafe(24)
        with self._lock:
            self._sse_tickets = {k: exp for k, exp in self._sse_tickets.items() if exp > now}
            self._sse_tickets[ticket] = now + _SSE_TICKET_TTL_SEC
        return ticket

    def _consume_sse_ticket(self, ticket: str) -> bool:
        if not ticket:
            return False
        now = time.monotonic()
        with self._lock:
            exp = self._sse_tickets.pop(ticket, 0.0)
        return exp > now

    def _valid_bearer(self, tok: str) -> bool:
        if not tok:
            return False
        with self._lock:
            for existing in self._sessions:
                if hmac.compare_digest(tok, existing):
                    return True
        return False

    def _valid_pin(self, pin: str) -> bool:
        expected = self.pin_fn()
        return bool(expected) and bool(pin) and hmac.compare_digest(pin, expected)

    def start(self) -> str:
        if self._httpd is not None:
            return self.url()
        srv = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt, *args):
                pass

            def _client_ip(self) -> str:
                return str(self.client_address[0] if self.client_address else "unknown")

            def _bearer_token(self) -> str:
                auth = str(self.headers.get("Authorization") or "").strip()
                if auth.lower().startswith("bearer "):
                    return auth[7:].strip()
                return ""

            def _check_auth(self, allow_sse_ticket: bool = False) -> tuple[bool, int]:
                ip = self._client_ip()
                if srv._is_rate_limited(ip):
                    return False, 429
                bearer = self._bearer_token()
                if bearer and srv._valid_bearer(bearer):
                    return True, 200
                pin_hdr = str(self.headers.get("X-Orbi-Pin") or "").strip()
                if pin_hdr and srv._valid_pin(pin_hdr):
                    return True, 200
                if allow_sse_ticket:
                    qs = parse_qs(urlparse(self.path).query)
                    ticket = (qs.get("ticket") or [""])[0]
                    if ticket and srv._consume_sse_ticket(ticket):
                        return True, 200
                srv._record_fail(ip)
                return False, 401

            def _send_json(self, code: int, data: dict, extra_headers: dict[str, str] | None = None):
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                if extra_headers:
                    for k, v in extra_headers.items():
                        self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def _send_auth_error(self, code: int):
                if code == 429:
                    self._send_json(429, {"error": "rate_limited"}, {"Retry-After": str(int(_RATE_WINDOW_SEC))})
                else:
                    self._send_json(401, {"error": "unauthorized"})

            def _read_json(self) -> dict[str, Any]:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = 0
                if length <= 0:
                    return {}
                raw = self.rfile.read(min(length, _MAX_BODY_BYTES))
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                    return parsed if isinstance(parsed, dict) else {}
                except Exception:
                    return {}

            def do_GET(self):
                path = urlparse(self.path).path
                if path == "/":
                    raw = _HTML.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Referrer-Policy", "no-referrer")
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if path == "/api/ping":
                    self._send_json(200, {
                        "ok": True,
                        "app": "orbi",
                        "version": srv.app_version,
                        "host": srv.host_name,
                        "api": REMOTE_API_VERSION,
                    })
                    return

                if path == "/api/events":
                    ok, code = self._check_auth(allow_sse_ticket=True)
                    if not ok:
                        self._send_auth_error(code)
                        return
                    try:
                        snap = srv.get_state()
                    except Exception:
                        snap = None
                    stream_sse_handler(self, srv.bus, initial_payload=snap, on_change=srv._notify_clients)
                    return

                ok, code = self._check_auth()
                if not ok:
                    self._send_auth_error(code)
                    return

                if path == "/api/state":
                    try:
                        st = dict(srv.get_state() or {})
                        st.setdefault("host", srv.host_name)
                        st.setdefault("version", srv.app_version)
                        st["api"] = REMOTE_API_VERSION
                        st["clients"] = srv.client_count()
                        self._send_json(200, st)
                    except Exception as e:
                        self._send_json(500, {"error": str(e)})
                    return

                if path == "/api/chats":
                    try:
                        items = srv.on_list_chats() if callable(srv.on_list_chats) else []
                        self._send_json(200, {"ok": True, "chats": items})
                    except Exception as e:
                        self._send_json(500, {"error": str(e)})
                    return

                self._send_json(404, {"error": "not_found"})

            def do_POST(self):
                path = urlparse(self.path).path
                ip = self._client_ip()

                if path == "/api/pair":
                    if srv._is_rate_limited(ip):
                        self._send_auth_error(429)
                        return
                    body = self._read_json()
                    pin = str(body.get("pin") or self.headers.get("X-Orbi-Pin") or "").strip()
                    if not srv._valid_pin(pin):
                        srv._record_fail(ip)
                        self._send_json(401, {"error": "invalid_pin"})
                        return
                    srv._clear_fail(ip)
                    tok = srv._issue_session(str(body.get("device") or "Phone"), ip)
                    self._send_json(200, {
                        "ok": True,
                        "token": tok,
                        "host": srv.host_name,
                        "version": srv.app_version,
                        "api": REMOTE_API_VERSION,
                    })
                    return

                ok, code = self._check_auth()
                if not ok:
                    self._send_auth_error(code)
                    return

                body = self._read_json()

                if path == "/api/sse-ticket":
                    self._send_json(200, {"ok": True, "ticket": srv._issue_sse_ticket()})
                    return

                if path == "/api/disconnect":
                    bearer = self._bearer_token()
                    if bearer:
                        srv._revoke_token(bearer)
                    self._send_json(200, {"ok": True})
                    return

                if path == "/api/send":
                    txt = str(body.get("text") or "").strip()[:32000]
                    if not txt:
                        self._send_json(400, {"error": "empty"})
                        return
                    srv.on_send(txt)
                    self._send_json(200, {"ok": True})
                    return

                if path == "/api/stop":
                    srv.on_stop()
                    self._send_json(200, {"ok": True})
                    return

                if path == "/api/new_chat":
                    srv.on_new_chat()
                    srv.publish("chat_reset", {"reason": "new_chat"})
                    self._send_json(200, {"ok": True})
                    return

                if path == "/api/mode":
                    mode = str(body.get("mode") or "").strip()
                    if not mode or not callable(srv.on_set_mode):
                        self._send_json(400, {"error": "invalid_mode"})
                        return
                    msg = srv.on_set_mode(mode)
                    self._send_json(200, {"ok": True, "text": str(msg or "")})
                    return

                if path == "/api/model":
                    mode = str(body.get("mode") or "").strip()
                    model = str(body.get("model") or "").strip()
                    if not mode or not model or not callable(srv.on_set_model):
                        self._send_json(400, {"error": "invalid_model"})
                        return
                    msg = srv.on_set_model(mode, model)
                    self._send_json(200, {"ok": True, "text": str(msg or "")})
                    return

                if path == "/api/language":
                    code_val = "fi" if str(body.get("lang") or "").lower().startswith("fi") else "en"
                    if callable(srv.on_set_language):
                        srv.on_set_language(code_val)
                    self._send_json(200, {"ok": True, "lang": code_val})
                    return

                if path == "/api/mute":
                    muted = bool(body.get("muted", False))
                    if callable(srv.on_set_muted):
                        srv.on_set_muted(muted)
                    self._send_json(200, {"ok": True, "muted": muted})
                    return

                if path == "/api/speak":
                    txt = str(body.get("text") or "").strip()[:4000]
                    if not txt:
                        self._send_json(400, {"error": "empty"})
                        return
                    if callable(srv.on_speak):
                        srv.on_speak(txt)
                    self._send_json(200, {"ok": True})
                    return

                if path == "/api/chats/open":
                    cid = str(body.get("id") or "").strip()
                    if not cid or not callable(srv.on_open_chat):
                        self._send_json(400, {"error": "invalid_chat"})
                        return
                    msgs = srv.on_open_chat(cid)
                    srv.publish("chat_reset", {"reason": "open_chat", "id": cid})
                    self._send_json(200, {"ok": True, "messages": msgs})
                    return

                if path == "/api/chats/delete":
                    cid = str(body.get("id") or "").strip()
                    if not cid or not callable(srv.on_delete_chat):
                        self._send_json(400, {"error": "invalid_chat"})
                        return
                    deleted = bool(srv.on_delete_chat(cid))
                    self._send_json(200, {"ok": deleted})
                    return

                if path == "/api/queue/remove":
                    try:
                        idx = int(body.get("index", -1))
                    except (TypeError, ValueError):
                        idx = -1
                    items = srv.on_remove_queued(idx) if callable(srv.on_remove_queued) else []
                    self._send_json(200, {"ok": True, "items": items})
                    return

                if path == "/api/timers/cancel":
                    label = str(body.get("label") or "").strip()[:120]
                    timers = srv.on_cancel_timer(label) if callable(srv.on_cancel_timer) else []
                    self._send_json(200, {"ok": True, "timers": timers})
                    return

                if path == "/api/confirm":
                    cid = str(body.get("id") or "").strip()
                    approved = bool(body.get("ok", False))
                    if not cid or not callable(srv.on_confirm):
                        self._send_json(400, {"error": "invalid_confirm"})
                        return
                    # Remote confirm intentionally never permits permanent add_trusted changes.
                    srv.on_confirm(cid, approved)
                    srv.publish("confirm_done", {"id": cid})
                    self._send_json(200, {"ok": True})
                    return

                self._send_json(404, {"error": "not_found"})

        self._httpd = ThreadingHTTPServer(("0.0.0.0", self.port), Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True, name="orbi-remote")
        self._thread.start()
        return self.url()

    def stop(self):
        self.revoke_all_sessions()
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
            self._thread = None
