import json
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import _setup  # noqa: F401
import chats
import core
import edition
import orbi_engine
import remote_server


class _FakeAssistant:
    EXIT = core.Assistant.EXIT

    def __init__(self):
        self.mode = "local"
        self.brains = {}
        self.last_answer_by = "orbi:tools"
        self.on_text = None

    def handle(self, text, spoken=False):
        return f"Echo: {text}"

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
        self.muted = False
        self.said = []

    def say(self, text, force=False):
        self.said.append(text)

    def stop(self):
        pass


class RemoteServerTests(unittest.TestCase):
    def test_pair_bearer_main_endpoints_sse_and_revoke(self):
        sent, stopped, cleared = [], [], []
        modes, models, langs, mutes, spoken = [], [], [], [], []
        opened, deleted, q_removed, t_cancelled, confirms = [], [], [], [], []
        cfg = {"remote_pin": "654321"}

        srv = remote_server.RemoteServer(
            get_state=lambda: {
                "busy": False,
                "modelLabel": "Gemini 4",
                "model_label": "Gemini 4",
                "messages": [{"role": "user", "text": "hi", "ts": "12:00"}],
                "steps": [],
                "timers": [{"label": "Tea", "remaining": 120}],
                "quick": [{"id": "q1", "label": "+5m", "cmd": "timer 5m", "accent": "neutral"}],
                "queue": [],
                "confirm": None,
            },
            on_send=sent.append,
            on_stop=lambda: stopped.append(True),
            on_new_chat=lambda: cleared.append(True),
            pin_fn=lambda: cfg["remote_pin"],
            port=0,
            on_set_mode=lambda m: (modes.append(m), "ok")[1],
            on_set_model=lambda m, mid: (models.append((m, mid)), "ok")[1],
            on_set_language=lambda l: langs.append(l),
            on_set_muted=lambda v: mutes.append(v),
            on_speak=lambda t: spoken.append(t),
            on_list_chats=lambda: [{"id": "c1", "title": "First", "started": "2026-11-29", "count": 2}],
            on_open_chat=lambda cid: (opened.append(cid), [])[1],
            on_delete_chat=lambda cid: (deleted.append(cid), True)[1],
            on_remove_queued=lambda idx: (q_removed.append(idx), [])[1],
            on_cancel_timer=lambda lbl: (t_cancelled.append(lbl), [])[1],
            on_confirm=lambda cid, ok: confirms.append((cid, ok)),
        )
        srv.start()
        try:
            port = srv.actual_port()
            base = f"http://127.0.0.1:{port}"

            # Root page serves Tactile Nocturne mobile web client (no innerHTML XSS)
            html = urlopen(base + "/", timeout=3).read().decode("utf-8")
            self.assertIn("Orbi Remote", html)
            self.assertIn('sandbox', html)
            self.assertNotIn("allow-same-origin", html)

            # Unauthenticated /api/ping exposes only minimal reachability metadata
            ping = json.loads(urlopen(base + "/api/ping", timeout=3).read().decode("utf-8"))
            self.assertTrue(ping["ok"])
            self.assertEqual(ping["app"], "orbi")
            self.assertEqual(ping["api"], remote_server.REMOTE_API_VERSION)
            self.assertNotIn("pin", ping)

            # Unauthenticated /api/state returns 401
            with self.assertRaises(HTTPError) as ctx:
                urlopen(base + "/api/state", timeout=3)
            self.assertEqual(ctx.exception.code, 401)

            # Pair with PIN -> receives high-entropy Bearer token
            pair_req = Request(
                base + "/api/pair",
                data=json.dumps({"pin": "654321", "device": "Pixel 9 (Orbi Android)"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            paired = json.loads(urlopen(pair_req, timeout=3).read().decode("utf-8"))
            self.assertTrue(paired["ok"])
            token = paired["token"]
            self.assertGreaterEqual(len(token), 32)
            self.assertEqual(srv.client_count(), 1)

            auth = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

            # Authenticated /api/state works with Bearer token
            state = json.loads(urlopen(Request(base + "/api/state", headers=auth), timeout=3).read().decode("utf-8"))
            self.assertEqual(state["model_label"], "Gemini 4")
            self.assertEqual(state["api"], remote_server.REMOTE_API_VERSION)

            # Backward-compatible X-Orbi-Pin header also works
            state2 = json.loads(
                urlopen(Request(base + "/api/state", headers={"X-Orbi-Pin": "654321"}), timeout=3).read().decode("utf-8")
            )
            self.assertEqual(state2["model_label"], "Gemini 4")

            # Main-app control POST endpoints
            calls = [
                ("/api/send", {"text": "open notepad"}),
                ("/api/stop", {}),
                ("/api/new_chat", {}),
                ("/api/mode", {"mode": "gemini"}),
                ("/api/model", {"mode": "gemini", "model": "gemini-2.5-flash"}),
                ("/api/language", {"lang": "fi"}),
                ("/api/mute", {"muted": True}),
                ("/api/speak", {"text": "Hello from phone"}),
                ("/api/chats/open", {"id": "c1"}),
                ("/api/chats/delete", {"id": "c1"}),
                ("/api/queue/remove", {"index": 0}),
                ("/api/timers/cancel", {"label": "Tea"}),
                ("/api/confirm", {"id": "cf1", "ok": True, "add_trusted": True}),
            ]
            for path, body in calls:
                r = Request(base + path, data=json.dumps(body).encode("utf-8"), headers=auth, method="POST")
                res = json.loads(urlopen(r, timeout=3).read().decode("utf-8"))
                self.assertTrue(res["ok"], path)

            self.assertEqual(sent, ["open notepad"])
            self.assertEqual(len(stopped), 1)
            self.assertEqual(len(cleared), 1)
            self.assertEqual(modes, ["gemini"])
            self.assertEqual(models, [("gemini", "gemini-2.5-flash")])
            self.assertEqual(langs, ["fi"])
            self.assertEqual(mutes, [True])
            self.assertEqual(spoken, ["Hello from phone"])
            self.assertEqual(opened, ["c1"])
            self.assertEqual(deleted, ["c1"])
            self.assertEqual(q_removed, [0])
            self.assertEqual(t_cancelled, ["Tea"])
            self.assertEqual(confirms, [("cf1", True)])

            # Chat list GET endpoint
            chat_res = json.loads(urlopen(Request(base + "/api/chats", headers=auth), timeout=3).read().decode("utf-8"))
            self.assertEqual(chat_res["chats"][0]["id"], "c1")

            # SSE ticket + streaming snapshot + live push event
            t_req = Request(base + "/api/sse-ticket", data=b"{}", headers=auth, method="POST")
            ticket = json.loads(urlopen(t_req, timeout=3).read().decode("utf-8"))["ticket"]
            seen_chunks = []

            def _read_sse():
                with urlopen(base + f"/api/events?ticket={ticket}", timeout=4) as resp:
                    for _ in range(8):
                        line = resp.readline().decode("utf-8", errors="ignore")
                        seen_chunks.append(line)
                        if "event: state" in "".join(seen_chunks):
                            break

            th = threading.Thread(target=_read_sse, daemon=True)
            th.start()
            time.sleep(0.15)
            srv.publish("state", {"state": "thinking", "status": "Working"})
            th.join(timeout=3)
            joined = "".join(seen_chunks)
            self.assertIn("event: snapshot", joined)
            self.assertIn("event: state", joined)

            # Settings & DEV-only routes must not exist (404)
            for forbidden in ("/api/settings", "/api/keys", "/api/home", "/api/lights"):
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(Request(base + forbidden, headers=auth), timeout=3)
                self.assertEqual(ctx.exception.code, 404)

            # Disconnect revokes caller's Bearer token
            urlopen(Request(base + "/api/disconnect", data=b"{}", headers=auth, method="POST"), timeout=3)
            with self.assertRaises(HTTPError) as ctx:
                urlopen(Request(base + "/api/state", headers=auth), timeout=3)
            self.assertEqual(ctx.exception.code, 401)
        finally:
            srv.stop()
            self.assertFalse(srv.running)

    def test_rate_limit_blocks_pin_bruteforce(self):
        srv = remote_server.RemoteServer(
            get_state=lambda: {},
            on_send=lambda _: None,
            on_stop=lambda: None,
            on_new_chat=lambda: None,
            pin_fn=lambda: "999888",
            port=0,
        )
        srv.start()
        try:
            base = f"http://127.0.0.1:{srv.actual_port()}"
            for _ in range(remote_server._RATE_MAX_FAILS):
                req = Request(
                    base + "/api/pair",
                    data=json.dumps({"pin": "000000"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(req, timeout=3)
                self.assertEqual(ctx.exception.code, 401)

            # Next attempt must be rate-limited (429) even with correct PIN
            req = Request(
                base + "/api/pair",
                data=json.dumps({"pin": "999888"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as ctx:
                urlopen(req, timeout=3)
            self.assertEqual(ctx.exception.code, 429)
        finally:
            srv.stop()

    def test_engine_remote_works_in_public_edition_and_hides_dev(self):
        orig_chats = chats.FILE
        orig_save = orbi_engine.save_config
        chats.FILE = _setup.temp_dir() / "chats_remote.json"
        orbi_engine.save_config = lambda cfg: None
        try:
            with mock.patch.object(edition, "SIMPLE", True):
                events = []
                eng = orbi_engine.Engine(
                    events.append,
                    cfg={"language": "en-US", "remote_pin": "135790"},
                    assistant=_FakeAssistant(),
                    recorder=None,
                    voice=_FakeVoice(),
                )
                try:
                    st = eng.remote_start(port=0)
                    self.assertTrue(st["running"])
                    self.assertEqual(st["pin"], "135790")

                    base = f"http://127.0.0.1:{st['port']}"
                    # Pair & inspect state — must NOT leak isDev
                    pair_req = Request(
                        base + "/api/pair",
                        data=json.dumps({"pin": "135790", "device": "Orbi Android"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    tok = json.loads(urlopen(pair_req, timeout=3).read().decode("utf-8"))["token"]
                    snap = json.loads(
                        urlopen(Request(base + "/api/state", headers={"Authorization": f"Bearer {tok}"}), timeout=3)
                        .read()
                        .decode("utf-8")
                    )
                    self.assertNotIn("isDev", snap)
                    self.assertIn("modes", snap)

                    # Rotate PIN revokes existing session immediately
                    st2 = eng.remote_new_pin()
                    self.assertNotEqual(st2["pin"], "135790")
                    self.assertEqual(st2["clientCount"], 0)
                    with self.assertRaises(HTTPError) as ctx:
                        urlopen(Request(base + "/api/state", headers={"Authorization": f"Bearer {tok}"}), timeout=3)
                    self.assertEqual(ctx.exception.code, 401)
                finally:
                    eng.close()
        finally:
            chats.FILE = orig_chats
            orbi_engine.save_config = orig_save

    def test_public_build_includes_remote_and_excludes_dev_home(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "public"))
        try:
            import build_public
        finally:
            sys.path.pop(0)
        self.assertNotIn("remote_server.py", build_public.SKIP_CODE)
        self.assertNotIn("remote_server_sse.py", build_public.SKIP_CODE)
        self.assertIn("tradfri_lights.py", build_public.SKIP_CODE)
        self.assertIn("ui_home.py", build_public.SKIP_CODE)


if __name__ == "__main__":
    unittest.main()
