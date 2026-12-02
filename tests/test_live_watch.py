"""Unit tests for engine/live_watch.py and DesktopHostServer live_watch routes."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE_DIR = os.path.join(ROOT, "engine")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import desktop_host  # noqa: E402
import live_watch  # noqa: E402


class TestLiveWatchCore(unittest.TestCase):
    def test_parse_vision_verdict_json_and_fenced(self) -> None:
        v1 = live_watch.parse_vision_verdict(
            '{"found": true, "confidence": 92, "where": "Right", "note": "orange electrical box on brick wall"}'
        )
        self.assertTrue(v1["found"])
        self.assertEqual(v1["confidence"], 92)
        self.assertEqual(v1["where"], "right")
        self.assertIn("electrical box", v1["note"])

        v2 = live_watch.parse_vision_verdict(
            '```json\n{"found": false, "confidence": 12, "where": "none", "note": "empty street"}\n```'
        )
        self.assertFalse(v2["found"])
        self.assertEqual(v2["confidence"], 12)
        self.assertEqual(v2["where"], "")

    def test_frame_mad_unchanged_and_changed(self) -> None:
        a = bytes([100] * 100)
        b = bytes([101] * 100)
        c = bytes([160] * 100)
        self.assertAlmostEqual(live_watch._frame_mad(a, a), 0.0)
        self.assertAlmostEqual(live_watch._frame_mad(a, b), 1.0)
        self.assertAlmostEqual(live_watch._frame_mad(a, c), 60.0)

    def test_watcher_detects_skips_unchanged_and_respects_cooldown(self) -> None:
        events: list[dict] = []
        frames = [
            ("frame1", bytes([10] * 64)),
            ("frame1_same", bytes([10] * 64)),  # should be skipped by smart_skip
            ("frame2_hit", bytes([200] * 64)),  # should trigger alert
            ("frame3_hit_cooldown", bytes([40] * 64)),  # found, but inside cooldown -> no 2nd alert
        ]
        idx = {"n": 0}
        infer_calls = {"n": 0}

        def fake_grab(_monitor: str) -> tuple[str, bytes]:
            i = min(idx["n"], len(frames) - 1)
            idx["n"] += 1
            return frames[i]

        def fake_infer(backend, screen_b64, ref_b64, objective, gm, om):
            infer_calls["n"] += 1
            if "hit" in screen_b64:
                return {"found": True, "confidence": 88, "where": "right", "note": "orange fuse box"}
            return {"found": False, "confidence": 15, "where": "", "note": "not visible"}

        cfg: dict = {}
        w = live_watch.LiveScreenWatcher(
            cfg,
            emit=events.append,
            grab_fn=fake_grab,
            infer_fn=fake_infer,
            save_cfg_fn=lambda _c: None,
        )
        w.update({
            "objective": "Orange electrical box",
            "backend": "gemini",
            "intervalSec": 1.0,
            "cooldownSec": 30.0,
            "minConfidence": 65,
            "smartSkip": True,
        })

        # Pass 1: not found
        st1 = w._run_one_check(allow_skip=True)
        self.assertEqual(st1["checksCount"], 1)
        self.assertFalse(st1["lastFound"])

        # Pass 2: identical frame -> skipped without calling AI
        st2 = w._run_one_check(allow_skip=True)
        self.assertEqual(st2["checksCount"], 1)
        self.assertEqual(st2["skippedCount"], 1)
        self.assertEqual(infer_calls["n"], 1)

        # Pass 3: changed frame -> found -> emits live_watch_alert
        st3 = w._run_one_check(allow_skip=True)
        self.assertEqual(st3["checksCount"], 2)
        self.assertTrue(st3["lastFound"])
        self.assertEqual(st3["hitsCount"], 1)
        alerts = [e for e in events if e.get("type") == "live_watch_alert"]
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["where"], "right")
        self.assertEqual(alerts[0]["confidence"], 88)

        # Pass 4: changed frame -> found again within cooldown -> no duplicate alert
        st4 = w._run_one_check(allow_skip=True)
        self.assertEqual(st4["checksCount"], 3)
        self.assertEqual(st4["hitsCount"], 1)
        alerts_after = [e for e in events if e.get("type") == "live_watch_alert"]
        self.assertEqual(len(alerts_after), 1)

    def test_start_requires_objective_or_reference(self) -> None:
        w = live_watch.LiveScreenWatcher({}, emit=lambda _e: None, save_cfg_fn=lambda _c: None)
        st = w.start({"objective": "", "referencePath": ""})
        self.assertFalse(st["running"])
        self.assertTrue(bool(st["lastError"]))

    def test_desktop_host_live_watch_routes(self) -> None:
        class _FakeEngine:
            def __init__(self) -> None:
                self._raw_emit = lambda _ev: None
                self.state = "idle"
                self.busy = False
                self.queue: list = []
                self.watcher = live_watch.LiveScreenWatcher(
                    {},
                    emit=lambda ev: self._raw_emit(ev),
                    grab_fn=lambda _m: ("img_b64", bytes([120] * 64)),
                    infer_fn=lambda *a: {"found": True, "confidence": 91, "where": "center", "note": "box ahead"},
                    save_cfg_fn=lambda _c: None,
                )

            def info(self) -> dict:
                return {"state": "idle", "busy": False, "mode": "gemini", "modes": [], "lang": "en"}

            def messages(self) -> list:
                return []

            def timers(self) -> list:
                return []

            def quick_items(self) -> list:
                return []

            def remote_status(self) -> dict:
                return {"running": False}

            def live_watch_status(self, probe: bool = False) -> dict:
                return self.watcher.status(probe_backends=False)

            def live_watch_start(self, params=None) -> dict:
                return self.watcher.start(params)

            def live_watch_stop(self) -> dict:
                return self.watcher.stop()

            def live_watch_update(self, params=None) -> dict:
                return self.watcher.update(params)

            def live_watch_test(self, params=None) -> dict:
                return self.watcher.check_once(params)

            def close(self) -> None:
                self.watcher.stop()

        eng = _FakeEngine()
        srv = desktop_host.DesktopHostServer(eng, port=0)
        base = srv.start()
        try:
            def _req(method: str, path: str, body: dict | None = None) -> dict:
                data = json.dumps(body).encode("utf-8") if body is not None else None
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=data,
                    headers={
                        "Authorization": f"Bearer {srv.token}",
                        "Content-Type": "application/json",
                    },
                    method=method,
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            snap = _req("GET", "/api/state")
            self.assertIn("liveWatch", snap)
            self.assertFalse(snap["liveWatch"]["running"])

            test_res = _req(
                "POST",
                "/desktop/live_watch_test",
                {"objective": "Orange fuse box", "backend": "ollama", "ollamaModel": "gemma3:4b"},
            )
            self.assertTrue(test_res["ok"])
            self.assertTrue(test_res["lastFound"])
            self.assertEqual(test_res["lastLocation"], "center")
            self.assertEqual(test_res["backend"], "ollama")

            start_res = _req(
                "POST",
                "/desktop/live_watch_start",
                {"objective": "Orange fuse box", "backend": "gemini", "intervalSec": 5.0},
            )
            self.assertTrue(start_res["running"])

            stop_res = _req("POST", "/desktop/live_watch_stop", {})
            self.assertFalse(stop_res["running"])
        finally:
            srv.close()


if __name__ == "__main__":
    unittest.main()
