import json
import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import remote_server


class RemoteServerTests(unittest.TestCase):
    def test_auth_state_send_stop_and_new_chat(self):
        sent, stopped, cleared = [], [], []
        cfg = {"remote_pin": "123456"}
        srv = remote_server.RemoteServer(
            get_state=lambda: {"busy": False, "model_label": "Gemini 4", "messages": [], "steps": []},
            on_send=sent.append,
            on_stop=lambda: stopped.append(True),
            on_new_chat=lambda: cleared.append(True),
            pin_fn=lambda: cfg["remote_pin"],
            port=0,
        )
        srv.start()
        try:
            port = srv._httpd.server_address[1]
            base = f"http://127.0.0.1:{port}"

            # Root page serves HTML
            html = urlopen(base + "/", timeout=3).read().decode("utf-8")
            self.assertIn("Orbi Remote (Beta)", html)

            # Unauthenticated /api/state returns 401
            with self.assertRaises(HTTPError) as ctx:
                urlopen(base + "/api/state", timeout=3)
            self.assertEqual(ctx.exception.code, 401)

            # Authenticated /api/state returns 200
            req = Request(base + "/api/state", headers={"X-Orbi-Pin": "123456"})
            state = json.loads(urlopen(req, timeout=3).read().decode("utf-8"))
            self.assertEqual(state["model_label"], "Gemini 4")

            # Send, stop, new_chat
            for path, body in (("/api/send", {"text": "open notepad"}),
                              ("/api/stop", {}),
                              ("/api/new_chat", {})):
                r = Request(base + path, data=json.dumps(body).encode("utf-8"),
                            headers={"X-Orbi-Pin": "123456", "Content-Type": "application/json"}, method="POST")
                res = json.loads(urlopen(r, timeout=3).read().decode("utf-8"))
                self.assertTrue(res["ok"])

            self.assertEqual(sent, ["open notepad"])
            self.assertEqual(len(stopped), 1)
            self.assertEqual(len(cleared), 1)
        finally:
            srv.stop()
            self.assertFalse(srv.running)

    def test_simple_edition_never_starts_remote(self):
        import edition
        from PySide6.QtWidgets import QApplication
        _ = QApplication.instance() or QApplication([])
        with mock.patch.object(edition, "SIMPLE", True):
            import app as orbi_app
            dummy = mock.MagicMock()
            dummy.cfg = {"remote_enabled": True}
            self.assertEqual(orbi_app.JarvisWindow._start_remote(dummy), "")
            self.assertEqual(orbi_app.JarvisWindow._set_remote(dummy, True), "")

    def test_public_build_skips_remote_server(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "public"))
        try:
            import build_public
        finally:
            sys.path.pop(0)
        self.assertIn("remote_server.py", build_public.SKIP_CODE)

    def test_jarvis_window_remote_state_returns_valid_dict(self):
        from PySide6.QtWidgets import QApplication
        _ = QApplication.instance() or QApplication([])
        import app as orbi_app
        w = orbi_app.JarvisWindow()
        try:
            state = w._remote_state()
            self.assertIn("busy", state)
            self.assertIn("model_label", state)
            self.assertIsInstance(state["messages"], list)
            self.assertIsInstance(state["steps"], list)
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()
