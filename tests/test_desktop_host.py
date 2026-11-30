import io
import json
import threading
import time
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import _setup  # noqa: F401
import chats
import core
import desktop_host
import orbi_engine


class _FakeDesktopEngine:
    """Lightweight fake Engine covering every cockpit + desktop-only method without AI or mic hardware."""

    def __init__(self):
        self.state = "idle"
        self.busy = False
        self._last_status = "Ready"
        self.messages = [{"role": "user", "text": "hello", "ts": "10:00"}]
        self.queue = ["queued prompt"]
        self.sent = []
        self.stopped = 0
        self.new_chats = 0
        self.modes_set = []
        self.models_set = []
        self.langs_set = []
        self.mutes_set = []
        self.spoken_texts = []
        self.opened_chats = []
        self.deleted_chats = []
        self.removed_queue = []
        self.cancelled_timers = []
        self.confirms_answered = []
        self.settings = {
            "review_speech": True,
            "read_typed_replies": False,
            "start_minimized": False,
            "popup_on_background": True,
            "popup_when_minimized": False,
            "reopen_last_chat": True,
            "shell_access": True,
            "smart_model_suggest": True,
            "speed": 5,
            "permission_mode": "ask_once",
            "free_only": False,
            "shared_edition": False,
            "shell_on": True,
            "always_allow": [],
            "keys": {"gemini": {"name": "Gemini API", "has": True, "masked": "AIza…1234"}},
            "talkKey": "Right Ctrl",
            "mic": "Test Mic",
            "version": "1.5.0",
        }
        self.quick = [{"id": "q1", "label": "+5m", "cmd": "timer 5m", "accent": "lime"}]
        self.remote = {
            "running": False,
            "url": "http://192.168.1.10:8765",
            "pairUrl": "http://192.168.1.10:8765/#pin=123456",
            "ip": "192.168.1.10",
            "port": 8765,
            "pin": "123456",
            "autostart": False,
            "clients": [],
            "clientCount": 0,
            "apiVersion": 2,
            "host": "TEST-PC",
            "version": "1.5.0",
        }
        self.local_ai = {
            "installed": True,
            "running": True,
            "enabled": False,
            "smart_routing": True,
            "model": "qwen2.5:3b",
            "model_ready": True,
            "installed_models": ["qwen2.5:3b"],
            "recommended": [],
            "installing": False,
            "stage": "done",
            "progress": 100,
            "message": "Ready",
            "error": "",
        }
        self.talk_events = []
        self.popup_ops = []
        self.closed = False

    def info(self):
        return {
            "type": "info",
            "mode": "claude_pro",
            "modeName": "Claude Pro",
            "modes": [{"id": "claude_pro", "name": "Claude Pro", "ready": True, "models": [{"id": "default", "name": "Default"}]}],
            "model": "default",
            "modelLabel": "Claude Pro",
            "lang": "en",
            "muted": False,
            "talkKey": "Right Ctrl",
            "busy": self.busy,
            "state": self.state,
            "mic": "Test Mic",
            "voiceAvailable": True,
            "isDev": True,
        }

    def timers(self):
        return [{"label": "Tea", "remaining": 90, "is_action": False}]

    def quick_items(self):
        return list(self.quick)

    def save_quick_items(self, items):
        self.quick = list(items)
        return list(self.quick)

    def send(self, text, spoken=False, ephemeral=False):
        self.sent.append((text, spoken, ephemeral))

    def stop(self):
        self.stopped += 1

    def new_chat(self):
        self.new_chats += 1
        self.messages = []

    def list_chats(self, limit=50):
        return [{"id": "chat-1", "title": "Saved Chat", "started": "2026-11-30", "count": 2}]

    def open_chat(self, cid):
        self.opened_chats.append(cid)
        return [{"role": "user", "text": f"opened {cid}", "ts": "10:01"}]

    def delete_chat(self, cid):
        self.deleted_chats.append(cid)
        return True

    def set_mode(self, mode):
        self.modes_set.append(mode)
        return f"Mode: {mode}"

    def set_model(self, mode, model):
        self.models_set.append((mode, model))
        return f"Model: {mode}/{model}"

    def set_language(self, code):
        self.langs_set.append(code)
        return f"Lang: {code}"

    def set_muted(self, muted):
        self.mutes_set.append(muted)

    def speak_text(self, text):
        self.spoken_texts.append(text)
        return True

    def remove_queued(self, idx):
        self.removed_queue.append(idx)
        return []

    def cancel_timer(self, label=""):
        self.cancelled_timers.append(label)
        return []

    def answer_confirm(self, cid, ok, add_trusted=False):
        self.confirms_answered.append((cid, ok, add_trusted))

    def get_settings(self):
        return dict(self.settings)

    def set_setting(self, key, value):
        self.settings[key] = value
        return dict(self.settings)

    def set_key(self, mode, value):
        self.settings["keys"][mode] = {"name": mode, "has": bool(value), "masked": "sk-…9999" if value else ""}
        return dict(self.settings["keys"])

    def check_key(self, mode):
        has = bool(self.settings["keys"].get(mode, {}).get("has"))
        return {"ok": has, "text": "Key OK" if has else "Missing"}

    def talk_start(self):
        self.talk_events.append("start")

    def talk_stop(self):
        self.talk_events.append("stop")

    def drop_draft(self):
        self.talk_events.append("drop")

    def capture_key(self):
        return "Mouse 4"

    def test_voice(self):
        self.talk_events.append("test_voice")
        return True

    def usage(self):
        return {"claude": {"today": {"usd": 0.25}}, "gemini": {"requests": 4}}

    def remote_status(self):
        return dict(self.remote)

    def remote_start(self, port=None):
        self.remote["running"] = True
        if port is not None:
            self.remote["port"] = port
        return dict(self.remote)

    def remote_stop(self):
        self.remote["running"] = False
        return dict(self.remote)

    def remote_new_pin(self):
        self.remote["pin"] = "654321"
        return dict(self.remote)

    def remote_disconnect_all(self):
        self.remote["clients"] = []
        self.remote["clientCount"] = 0
        return dict(self.remote)

    def local_ai_status(self, fresh=True):
        return dict(self.local_ai)

    def install_local_ai(self, model=""):
        self.local_ai["installing"] = True
        if model:
            self.local_ai["model"] = model
        return dict(self.local_ai)

    def cancel_local_ai_install(self):
        self.local_ai["installing"] = False
        return dict(self.local_ai)

    def delete_local_ai_model(self, model):
        self.local_ai["installed_models"] = [m for m in self.local_ai["installed_models"] if m != model]
        return {"ok": True, "text": f"Deleted {model}", "status": dict(self.local_ai)}

    def save_popup_chat(self):
        self.popup_ops.append("save")
        return True

    def discard_popup_chat(self):
        self.popup_ops.append("discard")
        return True

    def close(self):
        self.closed = True


class _FakeAssistant:
    EXIT = core.Assistant.EXIT

    def __init__(self):
        self.mode = "local"
        self.brains = {}
        self.last_answer_by = "orbi:tools"
        self.on_text = None

    def handle(self, text, spoken=False):
        return f"Desktop reply: {text}"

    def current_model(self, mode=None):
        return "orbi:tools"

    def set_mode(self, mode):
        self.mode = mode
        return f"Now using {mode}."

    def set_language(self, code):
        return f"lang {code}"

    def new_chat(self):
        pass

    def load_chat(self, memory):
        pass

    def stop(self):
        pass

    def shutdown(self):
        pass


class _FakeVoice:
    def __init__(self):
        self.muted = True

    def say(self, text, force=False):
        pass

    def stop(self):
        pass


class DesktopHostTests(unittest.TestCase):
    def _json_req(self, url, *, token=None, body=None, origin=None, method=None):
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if origin is not None:
            headers["Origin"] = origin
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
            method = method or "POST"
        req = Request(url, data=data, headers=headers, method=method or "GET")
        return json.loads(urlopen(req, timeout=4).read().decode("utf-8"))

    def test_loopback_bind_origin_csrf_auth_and_all_routes(self):
        eng = _FakeDesktopEngine()
        srv = desktop_host.DesktopHostServer(eng, port=0, host_name="ORBI-DEV", app_version="1.5.0")
        srv.start()
        try:
            # 1. Strict 127.0.0.1 loopback binding + handshake shape
            self.assertEqual(srv.bound_host, "127.0.0.1")
            self.assertEqual(srv._httpd.server_address[0], "127.0.0.1")
            hs = srv.handshake_payload()
            self.assertEqual(hs["port"], srv.actual_port())
            self.assertGreaterEqual(len(hs["token"]), 32)
            self.assertEqual(hs["host"], "ORBI-DEV")
            self.assertEqual(hs["version"], "1.5.0")

            base = srv.base_url()
            tok = srv.token

            # 2. Unauthenticated /api/ping succeeds (without Origin) and never leaks token
            ping = self._json_req(base + "/api/ping")
            self.assertTrue(ping["ok"])
            self.assertEqual(ping["app"], "orbi-desktop")
            self.assertEqual(ping["api"], 2)
            self.assertEqual(ping["host"], "ORBI-DEV")
            self.assertNotIn("token", ping)

            # 3. Origin header MUST be rejected with 403 {"error": "origin_forbidden"} everywhere
            for path, body, use_tok, origin in (
                ("/api/ping", None, None, "http://evil.example"),
                ("/api/state", None, tok, "http://127.0.0.1:5173"),
                ("/desktop/settings", None, tok, "null"),
                ("/desktop/setting", {"key": "shell_access", "value": True}, tok, "https://attacker.tld"),
            ):
                with self.assertRaises(HTTPError) as ctx:
                    self._json_req(base + path, token=use_tok, body=body, origin=origin)
                self.assertEqual(ctx.exception.code, 403, path)
                err_payload = json.loads(ctx.exception.read().decode("utf-8"))
                self.assertEqual(err_payload["error"], "origin_forbidden")

            # 4. Missing or invalid Bearer token returns 401 {"error": "unauthorized"}
            for bad_tok in (None, "", "wrong-token-value"):
                for path, body in (
                    ("/api/state", None),
                    ("/desktop/settings", None),
                    ("/api/send", {"text": "hi"}),
                    ("/desktop/key", {"mode": "gemini", "value": "secret"}),
                ):
                    with self.assertRaises(HTTPError) as ctx:
                        self._json_req(base + path, token=bad_tok, body=body)
                    self.assertEqual(ctx.exception.code, 401, f"{path} ({bad_tok})")

            # 5. Populate draft + confirm with folder/canAlways and verify un-sanitized /api/state
            srv.handle_engine_event({
                "type": "draft",
                "text": "open calculator",
                "alternatives": {"calculator": ["calendar"]},
                "autoFixes": [{"heard": "calc", "right": "calculator"}],
            })
            srv.handle_engine_event({
                "type": "confirm",
                "id": "c42",
                "question": "Allow access to folder?",
                "folder": r"C:\Work\Repo",
                "canAlways": True,
            })

            st = self._json_req(base + "/api/state", token=tok)
            self.assertTrue(st["isDev"])
            self.assertEqual(st["talkKey"], "Right Ctrl")
            self.assertEqual(st["draft"]["text"], "open calculator")
            self.assertEqual(st["confirm"]["id"], "c42")
            self.assertTrue(st["confirm"]["canAlways"])
            self.assertEqual(st["confirm"]["folder"], r"C:\Work\Repo")
            self.assertEqual(st["remote"]["pin"], "123456")

            # 6. Cockpit POST/GET endpoints (/api/*)
            self.assertTrue(self._json_req(base + "/api/send", token=tok, body={"text": "run check", "spoken": True, "ephemeral": True})["ok"])
            self.assertEqual(eng.sent[-1], ("run check", True, True))
            # Sending clears pending draft
            self.assertIsNone(self._json_req(base + "/api/state", token=tok)["draft"])

            self.assertTrue(self._json_req(base + "/api/stop", token=tok, body={})["ok"])
            self.assertTrue(self._json_req(base + "/api/new_chat", token=tok, body={})["ok"])
            self.assertEqual(self._json_req(base + "/api/mode", token=tok, body={"mode": "gemini"})["text"], "Mode: gemini")
            self.assertEqual(
                self._json_req(base + "/api/model", token=tok, body={"mode": "gemini", "model": "gemini-3.8-flash"})["text"],
                "Model: gemini/gemini-3.8-flash",
            )
            self.assertEqual(self._json_req(base + "/api/language", token=tok, body={"lang": "fi"})["lang"], "fi")
            self.assertTrue(self._json_req(base + "/api/mute", token=tok, body={"muted": True})["muted"])
            self.assertTrue(self._json_req(base + "/api/speak", token=tok, body={"text": "Read this"})["ok"])
            self.assertEqual(self._json_req(base + "/api/chats", token=tok)["chats"][0]["id"], "chat-1")
            self.assertEqual(len(self._json_req(base + "/api/chats/open", token=tok, body={"id": "chat-1"})["messages"]), 1)
            self.assertTrue(self._json_req(base + "/api/chats/delete", token=tok, body={"id": "chat-1"})["ok"])
            self.assertTrue(self._json_req(base + "/api/queue/remove", token=tok, body={"index": 0})["ok"])
            self.assertTrue(self._json_req(base + "/api/timers/cancel", token=tok, body={"label": "Tea"})["ok"])
            self.assertTrue(self._json_req(base + "/api/confirm", token=tok, body={"id": "c42", "ok": True, "addTrusted": True})["ok"])
            self.assertEqual(eng.confirms_answered[-1], ("c42", True, True))

            # 7. Desktop-only routes (/desktop/*)
            settings_res = self._json_req(base + "/desktop/settings", token=tok)
            self.assertTrue(settings_res["review_speech"])
            self.assertIn("gemini", settings_res["keys"])

            updated_settings = self._json_req(base + "/desktop/setting", token=tok, body={"key": "review_speech", "value": False})
            self.assertFalse(updated_settings["review_speech"])

            keys_res = self._json_req(base + "/desktop/key", token=tok, body={"mode": "claude", "value": "sk-ant-test"})
            self.assertTrue(keys_res["keys"]["claude"]["has"])
            chk_res = self._json_req(base + "/desktop/check_key", token=tok, body={"mode": "claude"})
            self.assertTrue(chk_res["ok"])

            for talk_route in ("/desktop/talk_start", "/desktop/talk_stop", "/desktop/drop_draft", "/desktop/test_voice"):
                self.assertTrue(self._json_req(base + talk_route, token=tok, body={})["ok"], talk_route)
            cap = self._json_req(base + "/desktop/capture_key", token=tok, body={})
            self.assertEqual(cap["talkKey"], "Mouse 4")
            self.assertEqual(eng.talk_events, ["start", "stop", "drop", "test_voice"])

            usage_res = self._json_req(base + "/desktop/usage", token=tok)
            self.assertEqual(usage_res["claude"]["today"]["usd"], 0.25)

            self.assertFalse(self._json_req(base + "/desktop/remote_status", token=tok)["running"])
            rem_started = self._json_req(base + "/desktop/remote_start", token=tok, body={"port": 8777})
            self.assertTrue(rem_started["running"])
            self.assertEqual(rem_started["port"], 8777)
            self.assertEqual(self._json_req(base + "/desktop/remote_new_pin", token=tok, body={})["pin"], "654321")
            self.assertTrue(self._json_req(base + "/desktop/remote_disconnect_all", token=tok, body={})["ok"])
            self.assertFalse(self._json_req(base + "/desktop/remote_stop", token=tok, body={})["running"])

            self.assertEqual(len(self._json_req(base + "/desktop/quick_items", token=tok)["items"]), 1)
            new_q = [{"id": "q2", "label": "Mute", "cmd": "mute", "accent": "cyan"}]
            self.assertEqual(self._json_req(base + "/desktop/quick_items", token=tok, body={"items": new_q})["items"][0]["id"], "q2")

            self.assertTrue(self._json_req(base + "/desktop/local_ai_status", token=tok)["installed"])
            self.assertTrue(self._json_req(base + "/desktop/local_ai_install", token=tok, body={"model": "gemma3:4b"})["installing"])
            self.assertFalse(self._json_req(base + "/desktop/local_ai_cancel", token=tok, body={})["installing"])
            del_ai = self._json_req(base + "/desktop/local_ai_delete", token=tok, body={"model": "qwen2.5:3b"})
            self.assertTrue(del_ai["ok"])

            self.assertTrue(self._json_req(base + "/desktop/popup_save", token=tok, body={})["ok"])
            self.assertTrue(self._json_req(base + "/desktop/popup_discard", token=tok, body={})["ok"])
            self.assertEqual(eng.popup_ops, ["save", "discard"])

            # 8. Graceful /desktop/shutdown triggers shutdown event cleanly
            self.assertTrue(self._json_req(base + "/desktop/shutdown", token=tok, body={})["ok"])
            self.assertTrue(srv.wait_for_shutdown(timeout=2.0))
        finally:
            srv.close()
            self.assertTrue(eng.closed)

    def test_sse_events_stream_snapshot_bearer_ticket_and_desktop_events(self):
        eng = _FakeDesktopEngine()
        srv = desktop_host.DesktopHostServer(eng, port=0)
        srv.start()
        try:
            base = srv.base_url()
            tok = srv.token

            # Connect directly via Authorization: Bearer <token>
            received: list[tuple[str, dict]] = []
            ready_ev = threading.Event()
            done_ev = threading.Event()

            def _consume_sse():
                req = Request(
                    base + "/api/events",
                    headers={"Authorization": f"Bearer {tok}", "Accept": "text/event-stream"},
                )
                with urlopen(req, timeout=5) as resp:
                    cur_event = "message"
                    data_buf = []
                    while len(received) < 5:
                        raw_line = resp.readline()
                        if not raw_line:
                            break
                        line = raw_line.decode("utf-8", errors="ignore").rstrip("\r\n")
                        if not line:
                            if data_buf:
                                received.append((cur_event, json.loads("\n".join(data_buf))))
                                if cur_event == "snapshot":
                                    ready_ev.set()
                                data_buf.clear()
                                cur_event = "message"
                        elif line.startswith("event:"):
                            cur_event = line[6:].strip()
                        elif line.startswith("data:"):
                            data_buf.append(line[5:].lstrip(" "))
                done_ev.set()

            th = threading.Thread(target=_consume_sse, daemon=True)
            th.start()
            self.assertTrue(ready_ev.wait(timeout=3.0), "Did not receive initial SSE snapshot")

            srv.handle_engine_event({"type": "state", "state": "listening", "status": "Listening…"})
            srv.handle_engine_event({"type": "draft", "text": "what time is it", "alternatives": {}, "autoFixes": []})
            srv.handle_engine_event({"type": "confirm", "id": "cf9", "question": "Run tool?", "folder": r"C:\Dev", "canAlways": True})
            srv.handle_engine_event({"type": "ui_action", "action": "settings"})

            self.assertTrue(done_ev.wait(timeout=3.0), f"Incomplete SSE frames: {received}")
            types = [ev_t for ev_t, _ in received]
            self.assertEqual(types, ["snapshot", "state", "draft", "confirm", "ui_action"])
            self.assertTrue(received[0][1]["isDev"])
            self.assertEqual(received[2][1]["text"], "what time is it")
            self.assertTrue(received[3][1]["canAlways"])
            self.assertEqual(received[3][1]["folder"], r"C:\Dev")
            self.assertEqual(received[4][1]["action"], "settings")

            # Also verify one-time ?ticket= works once and rejects replay
            ticket = self._json_req(base + "/api/sse-ticket", token=tok, body={})["ticket"]
            with urlopen(base + f"/api/events?ticket={ticket}", timeout=3) as resp:
                first_line = resp.readline().decode("utf-8", errors="ignore")
                self.assertIn("connected", first_line)
            with self.assertRaises(HTTPError) as ctx:
                urlopen(base + f"/api/events?ticket={ticket}", timeout=3)
            self.assertEqual(ctx.exception.code, 401)
        finally:
            srv.close()

    def test_real_orbi_engine_integration_preserves_trusted_confirm(self):
        orig_chats = chats.FILE
        orig_save = orbi_engine.save_config
        chats.FILE = _setup.temp_dir() / "chats_desktop_host.json"
        orbi_engine.save_config = lambda cfg: None
        try:
            eng = orbi_engine.Engine(
                cfg={"language": "en-US"},
                assistant=_FakeAssistant(),
                recorder=None,
                voice=_FakeVoice(),
            )
            srv = desktop_host.DesktopHostServer(eng, port=0)
            srv.start()
            try:
                base = srv.base_url()
                tok = srv.token

                # Test end-to-end /api/send through real Engine
                self._json_req(base + "/api/send", token=tok, body={"text": "ping test"})
                deadline = time.time() + 3.0
                msgs = []
                while time.time() < deadline:
                    msgs = self._json_req(base + "/api/state", token=tok)["messages"]
                    if any(m.get("role") == "jarvis" for m in msgs):
                        break
                    time.sleep(0.05)
                self.assertTrue(any("Desktop reply: ping test" in m.get("text", "") for m in msgs))

                # Test ask_confirm -> un-sanitized confirm snapshot -> answer with addTrusted=True
                confirm_result = {}

                def _ask():
                    ok, trusted = eng.ask_confirm("Allow folder?", folder=r"C:\TrustedTest", always=True)
                    confirm_result["res"] = (ok, trusted)

                ask_th = threading.Thread(target=_ask, daemon=True)
                ask_th.start()

                cid = ""
                deadline = time.time() + 3.0
                while time.time() < deadline:
                    conf = self._json_req(base + "/api/state", token=tok).get("confirm")
                    if conf and conf.get("id"):
                        cid = conf["id"]
                        self.assertTrue(conf["canAlways"])
                        self.assertEqual(conf["folder"], r"C:\TrustedTest")
                        break
                    time.sleep(0.03)
                self.assertTrue(bool(cid), "Confirm prompt did not appear in /api/state")

                self._json_req(base + "/api/confirm", token=tok, body={"id": cid, "ok": True, "addTrusted": True})
                ask_th.join(timeout=2.0)
                self.assertEqual(confirm_result.get("res"), (True, True))
            finally:
                srv.close()
        finally:
            chats.FILE = orig_chats
            orbi_engine.save_config = orig_save

    def test_main_handshake_stdout_redirection_and_stdin_eof_watchdog(self):
        import app_paths
        import sys

        tmp = _setup.temp_dir()
        fake_stdout = io.StringIO()
        r_fd, w_fd = __import__("os").pipe()
        stdin_reader = open(r_fd, "r", encoding="utf-8")
        stdin_writer = open(w_fd, "w", encoding="utf-8")
        fake_eng = _FakeDesktopEngine()
        fake_eng.start = lambda: {"ok": True}
        fake_eng.pick_folder = None

        orig_stdout, orig_stderr, orig_stdin = sys.stdout, sys.stderr, sys.stdin
        exit_box = {}
        try:
            with mock.patch.object(app_paths, "APP_DIR", tmp), mock.patch.object(
                orbi_engine, "Engine", side_effect=lambda emit_fn: fake_eng
            ):
                sys.stdout = fake_stdout
                sys.stdin = stdin_reader

                def _run_main():
                    exit_box["rc"] = desktop_host.main(["--port", "0", "--watch-stdin"])

                th = threading.Thread(target=_run_main, daemon=True)
                th.start()

                deadline = time.time() + 3.0
                while time.time() < deadline and "ORBI_DESKTOP_READY " not in fake_stdout.getvalue():
                    time.sleep(0.03)

                out_lines = [ln for ln in fake_stdout.getvalue().splitlines() if ln.strip()]
                self.assertEqual(len(out_lines), 1, f"Expected exactly 1 stdout handshake line, got: {out_lines}")
                self.assertTrue(out_lines[0].startswith("ORBI_DESKTOP_READY "))
                hs = json.loads(out_lines[0][len("ORBI_DESKTOP_READY "):])
                self.assertGreater(hs["port"], 0)
                self.assertGreaterEqual(len(hs["token"]), 32)
                self.assertIn("pid", hs)
                self.assertIn("host", hs)
                self.assertIn("version", hs)

                # Verify HTTP server is live on the announced port + token
                st = self._json_req(f"http://127.0.0.1:{hs['port']}/api/state", token=hs["token"])
                self.assertTrue(st["ok"])

                # Closing stdin write-end triggers EOF watchdog -> clean shutdown
                stdin_writer.close()
                th.join(timeout=4.0)
                self.assertFalse(th.is_alive(), "desktop_host.main did not exit after stdin EOF")
                self.assertEqual(exit_box.get("rc"), 0)
                self.assertTrue(fake_eng.closed)
                self.assertTrue((tmp / "orbi_desktop_log.txt").is_file())
        finally:
            sys.stdout, sys.stderr, sys.stdin = orig_stdout, orig_stderr, orig_stdin
            for fh in (stdin_reader, stdin_writer):
                try:
                    fh.close()
                except Exception:
                    pass

    def test_unlabeled_timer_cancels_cleanly_via_empty_or_default_timer_label(self):
        import skills
        skills.cancel_timers("")
        try:
            skills.set_timer(120, "")
            active = skills.active_timers_info()
            self.assertEqual(len(active), 1)
            self.assertEqual(active[0]["label"], "")
            skills.cancel_timers("Timer")
            self.assertEqual(skills.active_timers_info(), [])
        finally:
            skills.cancel_timers("")

    def test_run_settings_roundtrip_gemini_payload_and_url_context(self):
        import brain_gemini
        import brain_smart
        import skills
        import url_context_helper

        cfg = {"brain": "gemini", "gemini_model": "gemini-3.8-flash"}
        with mock.patch.object(orbi_engine, "save_config", lambda c: None):
            a = core.Assistant(cfg)
            eng = orbi_engine.Engine(lambda e: None, cfg=cfg, assistant=a, recorder=False, voice=False)
            eng.set_setting("custom_instructions", "  Always answer in bullet points.  ")
            eng.set_setting("google_search_grounding", True)
            eng.set_setting("url_context", True)
            eng.set_setting("media_resolution", "high")
            eng.set_setting("safety_level", "only_high")
            eng.set_setting("max_output_tokens", 32768)
            st = eng.get_settings()

        self.assertEqual(st["custom_instructions"], "Always answer in bullet points.")
        self.assertTrue(st["google_search_grounding"])
        self.assertTrue(st["url_context"])
        self.assertEqual(st["media_resolution"], "high")
        self.assertEqual(st["safety_level"], "only_high")
        self.assertEqual(st["max_output_tokens"], 32768)
        self.assertEqual(skills._screenshot_spec(), (2304, 92))
        skills.MEDIA_RESOLUTION = "default"

        # Custom instructions appear in shared system prompt across brains
        sys_prompt = brain_smart.build_system(cfg, "ag:gemini-4-carbon-high")
        self.assertIn("Always answer in bullet points.", sys_prompt)

        # Gemini payload includes grounding, urlContext, mediaResolution, maxOutputTokens, and safetySettings
        body = brain_gemini.build_gemini_request_body(cfg, sys_prompt, [{"role": "user", "parts": [{"text": "hi"}]}])
        self.assertEqual(body["generationConfig"]["maxOutputTokens"], 32768)
        self.assertEqual(body["generationConfig"]["mediaResolution"], "MEDIA_RESOLUTION_HIGH")
        self.assertTrue(any("googleSearch" in t for t in body["tools"]))
        self.assertTrue(any("urlContext" in t for t in body["tools"]))
        self.assertEqual(body["safetySettings"][0]["threshold"], "BLOCK_ONLY_HIGH")

        # Minimal fallback keeps maxOutputTokens while dropping unsupported extra tools / safety / mediaResolution
        min_body = brain_gemini.build_gemini_request_body(cfg, sys_prompt, [{"role": "user", "parts": [{"text": "hi"}]}], minimal=True)
        self.assertEqual(min_body["generationConfig"], {"maxOutputTokens": 32768})
        self.assertEqual(len(min_body["tools"]), 1)
        self.assertNotIn("safetySettings", min_body)

        # URL context SSRF block & HTML stripping
        self.assertFalse(url_context_helper.is_public_http_url("http://127.0.0.1:8765/api/state"))
        self.assertFalse(url_context_helper.is_public_http_url("http://localhost:8080/secret"))
        with mock.patch.object(url_context_helper, "fetch_url_text", return_value="Hello from example page"):
            enriched = url_context_helper.enrich_with_url_context("Summarize https://example.com/article.", cfg)
        self.assertIn("Hello from example page", enriched)
        self.assertIn("https://example.com/article", enriched)


if __name__ == "__main__":
    unittest.main()
