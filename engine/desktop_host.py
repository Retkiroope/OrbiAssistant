"""Orbi Loopback Desktop Host — Localhost-only HTTP + SSE bridge for Compose Multiplatform Desktop.

Launched as a managed child process by the Compose Desktop JVM app:
    python.exe -u engine\\desktop_host.py

Security & Architecture:
- Binds strictly to 127.0.0.1:<ephemeral_port> (NEVER 0.0.0.0 — LAN Phone Remote stays isolated).
- Emits one handshake line to real stdout:
      ORBI_DESKTOP_READY {"port": <p>, "token": "<t>", "pid": <pid>, "host": "<h>", "version": "<v>"}
- Redirects all subsequent stdout/stderr to <orbi_dir>\\orbi_desktop_log.txt (UTF-8, line-buffered).
- Rejects ANY request carrying an Origin header with 403 {"error": "origin_forbidden"} (CSRF / DNS-rebinding guard).
- Requires Authorization: Bearer <token> (constant-time hmac.compare_digest) on every route except GET /api/ping
  (plus one-time ?ticket= support on GET /api/events via POST /api/sse-ticket).
- Watches stdin for EOF by default (--watch-stdin / --no-stdin-watch) so JVM exit/crash cleanly shuts down Engine.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hmac
import json
import os
import pathlib
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

ENGINE_DIR = pathlib.Path(__file__).resolve().parent
ROOT_DIR = ENGINE_DIR.parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(1, str(ROOT_DIR))

if not os.path.isfile(os.environ.get("SSL_CERT_FILE", "")):
    try:
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()
    except Exception:
        if os.path.isfile("/etc/ssl/cert.pem"):
            os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"

from remote_server_sse import RemoteEventBus, stream_sse_handler  # noqa: E402

DESKTOP_API_VERSION = 2
HANDSHAKE_PREFIX = "ORBI_DESKTOP_READY"
_MAX_BODY_BYTES = 131072
_SSE_TICKET_TTL_SEC = 30.0

DESKTOP_SSE_EVENTS = frozenset({
    "state",
    "message",
    "step",
    "info",
    "timer",
    "queue",
    "confirm",
    "confirm_done",
    "chat_reset",
    "draft",
    "submit_draft",
    "usage",
    "local_ai",
    "remote",
    "ui_action",
    "popup",
    "quit",
})


def _json_safe(obj: Any) -> Any:
    """Recursively convert datetime/date/Path/set/tuple values into JSON-serializable primitives."""
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, _dt.datetime):
        return obj.isoformat(timespec="seconds")
    if isinstance(obj, _dt.date):
        return obj.isoformat()
    if isinstance(obj, pathlib.Path):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(v) for v in obj]
    return str(obj)


def _native_pick_folder(title: str = "Select folder") -> str:
    """Native Windows folder picker fallback when Settings > Add Folder is called with an empty path."""
    if os.name != "nt":
        return ""
    safe_title = str(title or "Select folder").replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f = New-Object System.Windows.Forms.Form; $f.TopMost = $true; $f.ShowInTaskbar = $false; "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        f"$d.Description = '{safe_title}'; $d.ShowNewFolderButton = $true; "
        "if ($d.ShowDialog($f) -eq [System.Windows.Forms.DialogResult]::OK) { "
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Write-Output $d.SelectedPath }"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            return (res.stdout or "").strip()
    except Exception:
        pass
    return ""


class DesktopHostServer:
    """Loopback-only (127.0.0.1) HTTP + SSE server bridging Compose Desktop to orbi_engine.Engine."""

    def __init__(
        self,
        engine: Any,
        *,
        port: int = 0,
        token: str | None = None,
        bus: RemoteEventBus | None = None,
        host_name: str = "",
        app_version: str = "",
        on_shutdown_requested: Callable[[str], None] | None = None,
    ) -> None:
        self.engine = engine
        self.port = int(port)
        self.token = str(token or secrets.token_urlsafe(32))
        self.bus = bus or RemoteEventBus()
        self.host_name = str(host_name or socket.gethostname() or "Orbi-PC")
        if not app_version:
            try:
                import edition
                app_version = str(getattr(edition, "VERSION", "1.5.0"))
            except Exception:
                app_version = "1.5.0"
        self.app_version = app_version
        self.on_shutdown_requested = on_shutdown_requested

        self._lock = threading.RLock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._shutdown_event = threading.Event()
        self._closed = False
        self._sse_tickets: dict[str, float] = {}

        self._last_status: str = str(getattr(engine, "_last_status", "") or "")
        self._live_steps: list[dict[str, Any]] = []
        self._pending_confirm: dict[str, Any] | None = None
        self._pending_draft: dict[str, Any] | None = None
        self._event_counter: int = 0

        self._wire_engine_callbacks()

    def _wire_engine_callbacks(self) -> None:
        eng = self.engine
        if eng is None:
            return
        if getattr(eng, "pick_folder", None) is None:
            try:
                eng.pick_folder = _native_pick_folder
            except Exception:
                pass
        if getattr(eng, "_desktop_host_wired", False):
            return
        if hasattr(eng, "_raw_emit"):
            prev_emit = eng._raw_emit

            def _chained_emit(ev: dict[str, Any]) -> None:
                if callable(prev_emit):
                    try:
                        prev_emit(ev)
                    except Exception:
                        pass
                self.handle_engine_event(ev)

            eng._raw_emit = _chained_emit
            eng._desktop_host_wired = True

    @property
    def running(self) -> bool:
        return self._httpd is not None

    @property
    def bound_host(self) -> str:
        return str(self._httpd.server_address[0]) if self._httpd else "127.0.0.1"

    def actual_port(self) -> int:
        return int(self._httpd.server_address[1]) if self._httpd else self.port

    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.actual_port()}"

    def handshake_payload(self) -> dict[str, Any]:
        return {
            "port": self.actual_port(),
            "token": self.token,
            "pid": os.getpid(),
            "host": self.host_name,
            "version": self.app_version,
        }

    def handle_engine_event(self, event: dict[str, Any]) -> None:
        """Process an event emitted by orbi_engine.Engine, update desktop state cache, and push to SSE."""
        if not isinstance(event, dict):
            return
        safe_ev = _json_safe(dict(event))
        ev_type = str(safe_ev.get("type") or "").strip()
        if not ev_type:
            return

        with self._lock:
            self._event_counter += 1
            if ev_type == "state":
                self._last_status = str(safe_ev.get("status") or "")
            elif ev_type == "step":
                inner = safe_ev.get("event") if isinstance(safe_ev.get("event"), dict) else {}
                step_type = str(inner.get("type") or "info")
                if step_type == "start":
                    for s in self._live_steps:
                        if s.get("status") == "running":
                            s["status"] = "done"
                            s["type"] = "done"
                    self._live_steps.append({
                        "type": "start",
                        "status": "running",
                        "name": str(inner.get("name") or ""),
                        "desc": str(inner.get("desc") or inner.get("name") or "Working"),
                        "cmd": str(inner.get("cmd") or ""),
                        "detail": str(inner.get("detail") or ""),
                        "result": str(inner.get("result") or ""),
                        "duration": 0.0,
                    })
                elif step_type == "skipped":
                    self._live_steps.append({
                        "type": "skipped",
                        "status": "skipped",
                        "name": str(inner.get("name") or ""),
                        "desc": str(inner.get("desc") or inner.get("name") or "Skipped"),
                        "cmd": str(inner.get("cmd") or ""),
                        "detail": str(inner.get("detail") or ""),
                        "result": str(inner.get("result") or ""),
                        "duration": 0.0,
                    })
                elif self._live_steps:
                    last = self._live_steps[-1]
                    is_err = step_type == "error"
                    last["type"] = "error" if is_err else "done"
                    last["status"] = "error" if is_err else "done"
                    if inner.get("detail"):
                        last["detail"] = str(inner["detail"])
                    if inner.get("result"):
                        last["result"] = str(inner["result"])
                    if inner.get("duration") is not None:
                        try:
                            last["duration"] = float(inner.get("duration") or 0.0)
                        except (TypeError, ValueError):
                            pass
            elif ev_type == "message" and safe_ev.get("role") == "user":
                self._live_steps = []
                self._pending_draft = None
            elif ev_type == "chat_reset":
                self._live_steps = []
                self._pending_draft = None
            elif ev_type == "confirm":
                self._pending_confirm = {
                    "id": str(safe_ev.get("id") or ""),
                    "question": str(safe_ev.get("question") or ""),
                    "folder": str(safe_ev.get("folder") or ""),
                    "canAlways": bool(safe_ev.get("canAlways", False)),
                }
            elif ev_type == "confirm_done":
                cid = str(safe_ev.get("id") or "")
                if self._pending_confirm and (not cid or self._pending_confirm.get("id") == cid):
                    self._pending_confirm = None
            elif ev_type == "draft":
                self._pending_draft = {
                    "text": str(safe_ev.get("text") or ""),
                    "alternatives": dict(safe_ev.get("alternatives") or {}),
                    "autoFixes": list(safe_ev.get("autoFixes") or []),
                }
            elif ev_type == "submit_draft":
                self._pending_draft = None

        if ev_type in DESKTOP_SSE_EVENTS or ev_type.isalnum():
            self.publish(ev_type, safe_ev)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        if self.running:
            self.bus.publish(event_type, _json_safe(payload))

    def snapshot(self) -> dict[str, Any]:
        """Build full un-sanitized desktop state snapshot (includes isDev, confirm.canAlways/folder, draft, remote)."""
        eng = self.engine
        info_fn = getattr(eng, "info", None)
        inf: dict[str, Any] = dict(info_fn() or {}) if callable(info_fn) else {}

        # Messages
        if hasattr(eng, "_format_msgs") and hasattr(eng, "_current_msgs"):
            try:
                messages = list(eng._format_msgs(eng._current_msgs()))
            except Exception:
                messages = []
        elif callable(getattr(eng, "messages", None)):
            messages = list(eng.messages())
        else:
            messages = list(getattr(eng, "messages", []) or [])

        # Timers
        timers_fn = getattr(eng, "timers", None)
        try:
            timers = list(timers_fn() or []) if callable(timers_fn) else []
        except Exception:
            timers = []

        # Quick items
        quick_fn = getattr(eng, "quick_items", None)
        try:
            quick = list(quick_fn() or []) if callable(quick_fn) else []
        except Exception:
            quick = []

        # Queue
        raw_queue = getattr(eng, "queue", []) or []
        queue_items = [str(item[0]) if isinstance(item, (list, tuple)) and item else str(item) for item in raw_queue]

        # Remote status
        rem_fn = getattr(eng, "remote_status", None)
        try:
            remote_st = dict(rem_fn() or {}) if callable(rem_fn) else {}
        except Exception:
            remote_st = {}

        # Custom models added by user
        cm_fn = getattr(eng, "custom_models", None)
        try:
            custom_models = dict(cm_fn() or {}) if callable(cm_fn) else {}
        except Exception:
            custom_models = {}

        with self._lock:
            steps = list(self._live_steps) if self._live_steps else list(getattr(eng, "_live_steps", []) or [])
            confirm = dict(self._pending_confirm) if self._pending_confirm else None
            if confirm is None:
                eng_conf = getattr(eng, "_pending_confirm", None)
                if isinstance(eng_conf, dict) and eng_conf.get("id"):
                    confirm = {
                        "id": str(eng_conf.get("id") or ""),
                        "question": str(eng_conf.get("question") or ""),
                        "folder": str(eng_conf.get("folder") or ""),
                        "canAlways": bool(eng_conf.get("canAlways", False)),
                    }
            draft = dict(self._pending_draft) if self._pending_draft else None
            status_text = self._last_status or str(getattr(eng, "_last_status", "") or "")

        out: dict[str, Any] = {
            "ok": True,
            "host": self.host_name,
            "version": self.app_version,
            "api": DESKTOP_API_VERSION,
            "clients": self.bus.client_count,
            "state": str(inf.get("state", getattr(eng, "state", "idle")) or "idle"),
            "status": status_text,
            "busy": bool(inf.get("busy", getattr(eng, "busy", False))),
            "mode": str(inf.get("mode", "local")),
            "modeName": str(inf.get("modeName", "Orbi Tools")),
            "modes": list(inf.get("modes", [])),
            "model": str(inf.get("model", "")),
            "modelLabel": str(inf.get("modelLabel", "")),
            "model_label": str(inf.get("modelLabel", "")),
            "lang": str(inf.get("lang", "en")),
            "muted": bool(inf.get("muted", False)),
            "talkKey": str(inf.get("talkKey", "Right Ctrl")),
            "mic": str(inf.get("mic", "")),
            "voiceAvailable": bool(inf.get("voiceAvailable", False)),
            "isDev": bool(inf.get("isDev", True)),
            "messages": messages,
            "steps": steps,
            "timers": timers,
            "quick": quick,
            "queue": queue_items,
            "confirm": confirm,
            "draft": draft,
            "remote": remote_st,
            "customModels": custom_models,
        }
        return _json_safe(out)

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

    def _valid_bearer(self, candidate: str) -> bool:
        return bool(candidate) and hmac.compare_digest(candidate, self.token)

    def request_shutdown(self, reason: str = "requested") -> None:
        if self._shutdown_event.is_set():
            return
        self._shutdown_event.set()
        if callable(self.on_shutdown_requested):
            try:
                self.on_shutdown_requested(reason)
            except Exception:
                pass

    def wait_for_shutdown(self, timeout: float | None = None) -> bool:
        return self._shutdown_event.wait(timeout=timeout)

    def start(self) -> str:
        if self._httpd is not None:
            return self.base_url()
        srv = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:
                pass

            def _client_ip(self) -> str:
                return str(self.client_address[0] if self.client_address else "")

            def _bearer_token(self) -> str:
                auth = str(self.headers.get("Authorization") or "").strip()
                if auth.lower().startswith("bearer "):
                    return auth[7:].strip()
                return ""

            def _send_json(self, code: int, data: dict[str, Any]) -> None:
                raw = json.dumps(_json_safe(data), ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(raw)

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

            def _guard_security(self, *, require_auth: bool = True, allow_sse_ticket: bool = False) -> bool:
                # 1. Enforce strict loopback source IP
                if self._client_ip() not in ("127.0.0.1", "::1"):
                    self._send_json(403, {"error": "loopback_only"})
                    return False
                # 2. Reject ANY request with an Origin header (blocks browser CSRF / DNS rebinding)
                if self.headers.get("Origin") is not None:
                    self._send_json(403, {"error": "origin_forbidden"})
                    return False
                if not require_auth:
                    return True
                # 3. Constant-time Bearer token check (or one-time SSE ticket on /api/events)
                bearer = self._bearer_token()
                if bearer and srv._valid_bearer(bearer):
                    return True
                if allow_sse_ticket:
                    qs = parse_qs(urlparse(self.path).query)
                    ticket = (qs.get("ticket") or [""])[0]
                    if ticket and srv._consume_sse_ticket(ticket):
                        return True
                self._send_json(401, {"error": "unauthorized"})
                return False

            def do_OPTIONS(self) -> None:
                if self.headers.get("Origin") is not None:
                    self._send_json(403, {"error": "origin_forbidden"})
                    return
                self._send_json(405, {"error": "method_not_allowed"})

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                path = parsed.path

                if path == "/api/ping":
                    if not self._guard_security(require_auth=False):
                        return
                    self._send_json(200, {
                        "ok": True,
                        "app": "orbi-desktop",
                        "version": srv.app_version,
                        "host": srv.host_name,
                        "api": DESKTOP_API_VERSION,
                    })
                    return

                if path == "/api/events":
                    if not self._guard_security(require_auth=True, allow_sse_ticket=True):
                        return
                    try:
                        snap = srv.snapshot()
                    except Exception:
                        snap = None
                    try:
                        stream_sse_handler(self, srv.bus, initial_payload=snap)
                    finally:
                        self.close_connection = True
                    return

                if not self._guard_security(require_auth=True):
                    return

                try:
                    if path == "/api/state":
                        self._send_json(200, srv.snapshot())
                        return

                    if path == "/api/chats":
                        qs = parse_qs(parsed.query)
                        try:
                            limit = int((qs.get("limit") or ["50"])[0])
                        except (TypeError, ValueError):
                            limit = 50
                        items = srv.engine.list_chats(limit)
                        self._send_json(200, {"ok": True, "chats": items})
                        return

                    if path == "/desktop/settings":
                        st = dict(srv.engine.get_settings() or {})
                        self._send_json(200, {"ok": True, **st, "settings": st})
                        return

                    if path == "/desktop/usage":
                        u = dict(srv.engine.usage() or {})
                        self._send_json(200, {"ok": True, **u, "usage": u})
                        return

                    if path == "/desktop/remote_status":
                        st = dict(srv.engine.remote_status() or {})
                        self._send_json(200, {"ok": True, **st, "status": st, "remote": st})
                        return

                    if path == "/desktop/quick_items":
                        items = list(srv.engine.quick_items() or [])
                        self._send_json(200, {"ok": True, "items": items, "quick": items})
                        return

                    if path == "/desktop/local_ai_status":
                        qs = parse_qs(parsed.query)
                        fresh_raw = (qs.get("fresh") or ["1"])[0].strip().lower()
                        fresh = fresh_raw not in ("0", "false", "no")
                        st = dict(srv.engine.local_ai_status(fresh) or {})
                        self._send_json(200, {"ok": True, **st, "status": st})
                        return

                    if path == "/desktop/home_lights":
                        res = dict(srv.engine.home_lights() or {})
                        self._send_json(200, res)
                        return

                    if path == "/desktop/custom_models":
                        cm_fn = getattr(srv.engine, "custom_models", None)
                        cm = dict(cm_fn() or {}) if callable(cm_fn) else {}
                        self._send_json(200, {"ok": True, "customModels": cm})
                        return

                    self._send_json(404, {"error": "not_found"})
                except Exception as e:
                    self._send_json(500, {"error": str(e)})

            def do_POST(self) -> None:
                path = urlparse(self.path).path
                if not self._guard_security(require_auth=True):
                    return

                body = self._read_json()

                try:
                    # ---- Session / SSE helpers ----
                    if path == "/api/sse-ticket":
                        self._send_json(200, {"ok": True, "ticket": srv._issue_sse_ticket()})
                        return

                    if path == "/api/disconnect":
                        self._send_json(200, {"ok": True})
                        return

                    # ---- Cockpit routes (/api/*) ----
                    if path == "/api/send":
                        txt = str(body.get("text") or "").strip()[:32000]
                        if not txt:
                            self._send_json(400, {"error": "empty"})
                            return
                        spoken = bool(body.get("spoken", False))
                        ephemeral = bool(body.get("ephemeral", False))
                        with srv._lock:
                            srv._pending_draft = None
                        srv.engine.send(txt, spoken, ephemeral=ephemeral)
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/api/stop":
                        srv.engine.stop()
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/api/new_chat":
                        with srv._lock:
                            before = srv._event_counter
                            srv._pending_draft = None
                            srv._live_steps = []
                        srv.engine.new_chat()
                        if srv._event_counter == before:
                            srv.publish("chat_reset", {"type": "chat_reset", "reason": "new_chat", "messages": []})
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/api/mode":
                        mode = str(body.get("mode") or "").strip()
                        if not mode:
                            self._send_json(400, {"error": "invalid_mode"})
                            return
                        msg = srv.engine.set_mode(mode)
                        self._send_json(200, {"ok": True, "text": str(msg or "")})
                        return

                    if path == "/api/model":
                        mode = str(body.get("mode") or "").strip()
                        model = str(body.get("model") or "").strip()
                        if not mode or not model:
                            self._send_json(400, {"error": "invalid_model"})
                            return
                        msg = srv.engine.set_model(mode, model)
                        self._send_json(200, {"ok": True, "text": str(msg or "")})
                        return

                    if path == "/api/language":
                        code_val = "fi" if str(body.get("lang") or "").lower().startswith("fi") else "en"
                        msg = srv.engine.set_language(code_val)
                        self._send_json(200, {"ok": True, "lang": code_val, "text": str(msg or "")})
                        return

                    if path == "/api/mute":
                        muted = bool(body.get("muted", False))
                        srv.engine.set_muted(muted)
                        self._send_json(200, {"ok": True, "muted": muted})
                        return

                    if path == "/api/speak":
                        txt = str(body.get("text") or "").strip()[:4000]
                        if not txt:
                            self._send_json(400, {"error": "empty"})
                            return
                        srv.engine.speak_text(txt)
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/api/chats/open":
                        cid = str(body.get("id") or "").strip()
                        if not cid:
                            self._send_json(400, {"error": "invalid_chat"})
                            return
                        with srv._lock:
                            before = srv._event_counter
                            srv._live_steps = []
                        msgs = srv.engine.open_chat(cid)
                        if srv._event_counter == before:
                            srv.publish("chat_reset", {"type": "chat_reset", "reason": "open_chat", "id": cid, "messages": msgs})
                        self._send_json(200, {"ok": True, "messages": msgs})
                        return

                    if path == "/api/chats/delete":
                        cid = str(body.get("id") or "").strip()
                        if not cid:
                            self._send_json(400, {"error": "invalid_chat"})
                            return
                        deleted = bool(srv.engine.delete_chat(cid))
                        self._send_json(200, {"ok": deleted})
                        return

                    if path == "/api/queue/remove":
                        try:
                            idx = int(body.get("index", -1))
                        except (TypeError, ValueError):
                            idx = -1
                        items = srv.engine.remove_queued(idx)
                        self._send_json(200, {"ok": True, "items": items})
                        return

                    if path == "/api/timers/cancel":
                        label = str(body.get("label") or "").strip()[:120]
                        timers = srv.engine.cancel_timer(label)
                        self._send_json(200, {"ok": True, "timers": timers})
                        return

                    if path == "/api/confirm":
                        cid = str(body.get("id") or "").strip()
                        if not cid:
                            self._send_json(400, {"error": "invalid_confirm"})
                            return
                        approved = bool(body.get("ok", False))
                        add_trusted = bool(body.get("addTrusted", body.get("add_trusted", False)))
                        with srv._lock:
                            before = srv._event_counter
                            if srv._pending_confirm and srv._pending_confirm.get("id") == cid:
                                srv._pending_confirm = None
                        srv.engine.answer_confirm(cid, approved, add_trusted)
                        if srv._event_counter == before:
                            srv.publish("confirm_done", {"type": "confirm_done", "id": cid})
                        self._send_json(200, {"ok": True})
                        return

                    # ---- Desktop-only routes (/desktop/*) ----
                    if path == "/desktop/setting":
                        key = str(body.get("key") or "").strip()
                        if not key:
                            self._send_json(400, {"error": "invalid_key"})
                            return
                        st = dict(srv.engine.set_setting(key, body.get("value")) or {})
                        self._send_json(200, {"ok": True, **st, "settings": st})
                        return

                    if path == "/desktop/key":
                        mode = str(body.get("mode") or "").strip()
                        if not mode:
                            self._send_json(400, {"error": "invalid_mode"})
                            return
                        val = str(body.get("value") or "")
                        keys = dict(srv.engine.set_key(mode, val) or {})
                        self._send_json(200, {"ok": True, "keys": keys, **keys})
                        return

                    if path == "/desktop/check_key":
                        mode = str(body.get("mode") or "").strip()
                        if not mode:
                            self._send_json(400, {"error": "invalid_mode"})
                            return
                        res = dict(srv.engine.check_key(mode) or {})
                        self._send_json(200, {"ok": bool(res.get("ok", False)), "text": str(res.get("text", ""))})
                        return

                    if path == "/desktop/talk_start":
                        srv.engine.talk_start()
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/desktop/talk_stop":
                        srv.engine.talk_stop()
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/desktop/drop_draft":
                        with srv._lock:
                            srv._pending_draft = None
                        srv.engine.drop_draft()
                        self._send_json(200, {"ok": True})
                        return

                    if path == "/desktop/capture_key":
                        key_name = str(srv.engine.capture_key() or "")
                        self._send_json(200, {"ok": True, "talkKey": key_name, "key": key_name})
                        return

                    if path == "/desktop/test_voice":
                        ok = bool(srv.engine.test_voice())
                        self._send_json(200, {"ok": ok})
                        return

                    if path == "/desktop/remote_start":
                        raw_port = body.get("port")
                        chosen_port: int | None = None
                        if raw_port is not None and str(raw_port).strip() != "":
                            try:
                                chosen_port = int(raw_port)
                            except (TypeError, ValueError):
                                chosen_port = None
                        st = dict(srv.engine.remote_start(chosen_port) or {})
                        self._send_json(200, {"ok": True, **st, "status": st, "remote": st})
                        return

                    if path == "/desktop/remote_stop":
                        st = dict(srv.engine.remote_stop() or {})
                        self._send_json(200, {"ok": True, **st, "status": st, "remote": st})
                        return

                    if path == "/desktop/remote_new_pin":
                        st = dict(srv.engine.remote_new_pin() or {})
                        self._send_json(200, {"ok": True, **st, "status": st, "remote": st})
                        return

                    if path == "/desktop/remote_disconnect_all":
                        st = dict(srv.engine.remote_disconnect_all() or {})
                        self._send_json(200, {"ok": True, **st, "status": st, "remote": st})
                        return

                    if path == "/desktop/quick_items":
                        items = body.get("items") if isinstance(body.get("items"), list) else []
                        saved = list(srv.engine.save_quick_items(items) or [])
                        self._send_json(200, {"ok": True, "items": saved, "quick": saved})
                        return

                    if path == "/desktop/local_ai_install":
                        model = str(body.get("model") or "").strip()
                        st = dict(srv.engine.install_local_ai(model) or {})
                        self._send_json(200, {"ok": True, **st, "status": st})
                        return

                    if path == "/desktop/local_ai_cancel":
                        st = dict(srv.engine.cancel_local_ai_install() or {})
                        self._send_json(200, {"ok": True, **st, "status": st})
                        return

                    if path == "/desktop/local_ai_delete":
                        model = str(body.get("model") or "").strip()
                        res = dict(srv.engine.delete_local_ai_model(model) or {})
                        st = dict(res.get("status") or {})
                        self._send_json(200, {
                            **st,
                            "ok": bool(res.get("ok", True)),
                            "text": str(res.get("text", "")),
                            "status": st,
                        })
                        return

                    if path == "/desktop/popup_save":
                        ok = bool(srv.engine.save_popup_chat())
                        self._send_json(200, {"ok": ok})
                        return

                    if path == "/desktop/popup_discard":
                        ok = bool(srv.engine.discard_popup_chat())
                        self._send_json(200, {"ok": ok})
                        return

                    if path == "/desktop/home_control":
                        action = str(body.get("action") or "").strip()
                        target = str(body.get("target") or "all").strip()
                        brightness = body.get("brightness")
                        text = str(srv.engine.home_control(action, target, brightness) or "")
                        self._send_json(200, {"ok": True, "text": text})
                        return

                    if path == "/desktop/home_discover":
                        res = dict(srv.engine.home_discover() or {})
                        self._send_json(200, res)
                        return

                    if path == "/desktop/home_pair":
                        ip = str(body.get("ip") or "").strip()
                        code = str(body.get("code") or "").strip()
                        res = dict(srv.engine.home_pair(ip, code) or {})
                        self._send_json(200, res)
                        return

                    if path == "/desktop/open_url":
                        ok = bool(srv.engine.open_url(str(body.get("url") or "")))
                        self._send_json(200, {"ok": ok})
                        return

                    if path == "/desktop/models_search":
                        provider = str(body.get("provider") or "gemini").strip()
                        query = str(body.get("query") or "").strip()
                        free_only = bool(body.get("freeOnly", False))
                        refresh = bool(body.get("refresh", False))
                        res = dict(srv.engine.search_models(provider, query, free_only, refresh) or {})
                        self._send_json(200, res)
                        return

                    if path == "/desktop/models_add":
                        mode = str(body.get("mode") or body.get("provider") or "gemini").strip()
                        mid = str(body.get("id") or body.get("model") or "").strip()
                        name = str(body.get("name") or "").strip()
                        desc = str(body.get("desc") or "").strip()
                        if not mid:
                            self._send_json(400, {"ok": False, "error": "model id is required"})
                            return
                        cm = dict(srv.engine.add_custom_model(mode, mid, name, desc) or {})
                        self._send_json(200, {"ok": True, "customModels": cm})
                        return

                    if path == "/desktop/models_remove":
                        mode = str(body.get("mode") or body.get("provider") or "gemini").strip()
                        mid = str(body.get("id") or body.get("model") or "").strip()
                        cm = dict(srv.engine.remove_custom_model(mode, mid) or {})
                        self._send_json(200, {"ok": True, "customModels": cm})
                        return

                    if path == "/desktop/shutdown":
                        self._send_json(200, {"ok": True})
                        threading.Thread(
                            target=srv.request_shutdown,
                            args=("http_shutdown",),
                            daemon=True,
                            name="orbi-desktop-shutdown",
                        ).start()
                        return

                    self._send_json(404, {"error": "not_found"})
                except Exception as e:
                    self._send_json(500, {"error": str(e)})

        class _LoopbackHTTPServer(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request: Any, client_address: Any) -> None:
                exc = sys.exc_info()[1]
                if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)):
                    return
                super().handle_error(request, client_address)

        # Bind STRICTLY to 127.0.0.1 (never 0.0.0.0)
        httpd = _LoopbackHTTPServer(("127.0.0.1", self.port), Handler)
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True, name="orbi-desktop-http")
        self._thread.start()
        return self.base_url()

    def stop(self) -> None:
        """Stop the HTTP server and terminate active SSE connections (does not close engine)."""
        self.bus.close_all()
        httpd = self._httpd
        self._httpd = None
        self._thread = None
        if httpd is not None:
            try:
                httpd.shutdown()
                httpd.server_close()
            except Exception:
                pass

    def close(self) -> None:
        """Stop the HTTP server and cleanly shut down the underlying Engine once."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self._shutdown_event.set()
        self.stop()
        close_fn = getattr(self.engine, "close", None)
        if callable(close_fn):
            try:
                close_fn()
            except Exception:
                pass


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Orbi Loopback Desktop Host")
    p.add_argument("--port", type=int, default=0, help="Loopback port on 127.0.0.1 (default: 0 ephemeral)")
    watch_grp = p.add_mutually_exclusive_group()
    watch_grp.add_argument(
        "--watch-stdin",
        dest="watch_stdin",
        action="store_true",
        default=True,
        help="Shut down automatically when stdin hits EOF (default)",
    )
    watch_grp.add_argument(
        "--no-stdin-watch",
        dest="watch_stdin",
        action="store_false",
        help="Do not exit on stdin EOF (useful for tests/manual runs)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    os.chdir(str(ROOT_DIR))

    from app_paths import APP_DIR
    log_path = pathlib.Path(APP_DIR) / "orbi_desktop_log.txt"

    # Save real stdout/stderr and redirect sys.stdout/sys.stderr immediately
    # so Engine/CLI/C-lib output never pollutes the single ORBI_DESKTOP_READY stdout handshake line.
    real_stdout = sys.stdout
    real_stderr = sys.stderr
    log_fh = open(log_path, "a", encoding="utf-8", buffering=1)
    sys.stdout = log_fh
    sys.stderr = log_fh

    print(f"\n[{_dt.datetime.now():%Y-%m-%d %H:%M:%S}] Starting Orbi Desktop Host (pid={os.getpid()})")

    server_ref: dict[str, DesktopHostServer | None] = {"srv": None}

    def _emit_from_engine(ev: dict[str, Any]) -> None:
        srv = server_ref["srv"]
        if srv is not None:
            srv.handle_engine_event(ev)
            if isinstance(ev, dict) and ev.get("type") == "quit":
                threading.Timer(1.0, lambda: srv.request_shutdown("engine_quit")).start()

    from orbi_engine import Engine
    engine = Engine(_emit_from_engine)
    engine._desktop_host_wired = True
    if engine.pick_folder is None:
        engine.pick_folder = _native_pick_folder

    srv = DesktopHostServer(engine, port=args.port)
    server_ref["srv"] = srv

    try:
        engine.start()
    except Exception as e:
        print(f"engine.start() warning: {e}")

    srv.start()

    handshake_json = json.dumps(srv.handshake_payload(), ensure_ascii=False)
    real_stdout.write(f"{HANDSHAKE_PREFIX} {handshake_json}\n")
    real_stdout.flush()
    print(f"Listening on {srv.base_url()} (watch_stdin={args.watch_stdin})")

    def _handle_sig(_signum: int, _frame: Any) -> None:
        srv.request_shutdown("signal")

    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _handle_sig)
            except Exception:
                pass

    if args.watch_stdin:
        def _stdin_watchdog() -> None:
            try:
                if sys.stdin is not None:
                    while not srv.wait_for_shutdown(timeout=0.0):
                        chunk = sys.stdin.read(64)
                        if not chunk:
                            break
            except Exception:
                pass
            srv.request_shutdown("stdin_eof")

        threading.Thread(target=_stdin_watchdog, daemon=True, name="orbi-stdin-watchdog").start()

    try:
        while not srv.wait_for_shutdown(timeout=0.5):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        print(f"[{_dt.datetime.now():%Y-%m-%d %H:%M:%S}] Shutting down Orbi Desktop Host")
        srv.close()
        sys.stdout = real_stdout
        sys.stderr = real_stderr
        try:
            log_fh.flush()
            log_fh.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
