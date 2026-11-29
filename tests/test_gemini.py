# Gemini brain (brain_gemini.py): free Google key, Orbi's PC tools by function calling. No network used.
import unittest
from unittest import mock
import _setup  # noqa: F401

try:
    import brain_gemini as g
    import core
except Exception as e:      # PC-only packages missing
    g = None
    WHY = str(e)


@unittest.skipIf(g is None, "brain modules can't load here")
class Gemini(unittest.TestCase):
    def brain(self, replies):
        b = g.GeminiBrain.__new__(g.GeminiBrain)
        b.cfg, b.key = {}, "test"
        b.messages, b.contents = [], []
        b.last_used = 1e18
        b.on_tool = b.on_usage = b.on_text = None
        b.last_model = None
        sent = []

        def post(body):
            sent.append(body)
            return replies.pop(0)
        b._post = post
        return b, sent

    def test_tools_are_offered_without_unsupported_keys(self):
        decls = g.tool_declarations()[0]["functionDeclarations"]
        names = {d["name"] for d in decls}
        self.assertIn("open_app", names)
        self.assertIn("look_at_screen", names)
        self.assertNotIn("additionalProperties", str(decls))

    def test_tool_call_then_answer(self):
        call = {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "open_app", "args": {"name": "notepad"}}, "thoughtSignature": "sig"}]}}]}
        done = {"candidates": [{"content": {"role": "model", "parts": [{"text": "Notepad is open."}]}}],
                "modelVersion": "gemini-3.8-flash"}
        b, sent = self.brain([call, done])
        with mock.patch.object(g.skills, "run_tool", return_value="Opened notepad.") as run:
            reply = b.respond("open notepad", spoken=True)
        run.assert_called_once_with("open_app", {"name": "notepad"})
        self.assertEqual(reply, "Notepad is open.")
        second = sent[1]["contents"]
        self.assertEqual(second[1]["parts"][0]["thoughtSignature"], "sig")          # signature sent back
        self.assertEqual(second[2]["parts"][0]["functionResponse"]["response"]["result"], "Opened notepad.")
        self.assertEqual(b.last_model, "gemini-3.8-flash")

    def test_failed_request_keeps_history_clean(self):
        b, _ = self.brain([])
        with self.assertRaises(Exception):
            b.respond("hi")
        self.assertEqual(b.contents, [])

    def test_screenshot_goes_back_as_image(self):
        parts = g.result_parts("look_at_screen", [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAA"}},
            {"type": "text", "text": "Screenshot."}])
        self.assertEqual(parts[0]["functionResponse"]["response"]["result"], "Screenshot.")
        self.assertEqual(parts[1]["inlineData"]["data"], "AAA")

    def test_never_a_backup_and_never_falls_back(self):
        self.assertEqual(core.BACKUPS["gemini"], ())
        self.assertNotIn("gemini", core.BACKUPS["claude_pro"])
        self.assertNotIn("gemini", core.BACKUPS["claude"])

    def test_system_prompt_says_google(self):
        import brain_smart
        text = brain_smart.build_system({}, "gemini-3.8-flash", web_search=False)
        self.assertIn("made by Google", text)

    def test_project_work_claim_edit_and_log(self):
        root = _setup.temp_dir()
        (root / "App").mkdir()
        (root / "App" / "a.py").write_text("x = 1\n", encoding="utf-8")
        (root / "HANDOFF.md").write_text("# HANDOFF\n\n## Log\n\n", encoding="utf-8")
        f = lambda name, args: {"functionCall": {"name": name, "args": args}}
        replies = [
            {"candidates": [{"content": {"role": "model", "parts": [f("edit_file", {"path": str(root / "App" / "a.py"),
                                                                              "old_text": "x = 1", "new_text": "x = 2"})]}}]},
            {"candidates": [{"content": {"role": "model", "parts": [f("claim_app", {"project_folder": str(root),
                                                                              "app": "App", "task": "x"})]}}]},
            {"candidates": [{"content": {"role": "model", "parts": [f("edit_file", {"path": str(root / "App" / "a.py"),
                                                                              "old_text": "x = 1", "new_text": "x = 2"})]}}]},
            {"candidates": [{"content": {"role": "model", "parts": [{"text": "Changed x to 2."}]}}]}]
        b, sent = self.brain(replies)
        b.cfg = {"project_folders": [str(root)]}
        reply = b.respond("set x to 2 in App", spoken=False)
        self.assertEqual(reply, "Changed x to 2.")
        first = sent[1]["contents"][2]["parts"][0]["functionResponse"]["response"]["result"]
        self.assertIn("claim_app", first)                              # refused before the claim
        self.assertIn("x = 2", (root / "App" / "a.py").read_text(encoding="utf-8"))
        self.assertIn("UNTESTED", (root / "HANDOFF.md").read_text(encoding="utf-8"))   # auto log
        self.assertFalse((root / "WORKING_NOW.json").exists() and "Orbi" in (root / "WORKING_NOW.json").read_text())
        system = sent[0]["systemInstruction"]["parts"][0]["text"]
        self.assertIn("list_files, read_file, search_files, edit_file and write_file", system)
        self.assertIn("Gemini (via Orbi)", system)
        self.assertNotIn("ask_project_folder", system)

    def test_usage_counted_per_free_model(self):
        import datetime as dt
        import usage
        with mock.patch.object(usage, "FILE", _setup.temp_dir() / "usage.json"):
            usage.record_gemini("gemini-3.8-flash-001", {"promptTokenCount": 100, "candidatesTokenCount": 20})
            usage.record_gemini("gemini-3.8-flash", {"promptTokenCount": 50, "candidatesTokenCount": 5})
            usage.record_gemini("gemini-3.8-flash", limited=True)
            today = usage.gemini_today()
            self.assertEqual(today["gemini-3.8-flash"]["requests"], 2)
            self.assertEqual(today["gemini-3.8-flash"]["input"], 150)
            self.assertIn("limited_at", today["gemini-3.8-flash"])        # a 429 isn't counted as a request
            self.assertEqual(list(today), list(usage.GEMINI_FREE))        # only current free models are shown
            self.assertEqual(today["gemini-3.5-flash-lite"]["requests"], 0)
            usage.reset()                                    # money reset keeps the free-limit counter
            self.assertEqual(usage.gemini_today()["gemini-3.8-flash"]["requests"], 2)
        # Pacific day: 07:00 UTC is still the day before in California (UTC-8)
        self.assertEqual(usage.gemini_day(dt.datetime(2026, 11, 24, 7, 0, tzinfo=dt.timezone.utc)), "2026-11-23")

    def test_quota_error_is_recorded_and_explained(self):
        import io
        import urllib.error
        import usage
        b, _ = self.brain([])
        del b._post
        err = urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO(b'{"error":{"message":"quota"}}'))
        with mock.patch.object(g.urllib.request, "urlopen", side_effect=err), \
             mock.patch.object(usage, "FILE", _setup.temp_dir() / "usage.json"):
            with self.assertRaises(g.GeminiError) as cm:
                b._post({})
            self.assertIn("limited_at", usage.gemini_today()["gemini-3.8-flash"])
        self.assertIn("free limit", core.error_reason("Gemini", cm.exception))

    def test_phone_app_models_are_offered(self):
        ids = [m[0] for m in g.MODELS]
        self.assertEqual(ids[0], g.DEFAULT_MODEL)
        for mid in ("gemini-3.6-flash", "gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
            self.assertIn(mid, ids)
            b, _ = self.brain([])
            b.cfg = {"gemini_model": mid}
            self.assertEqual(b.model, mid)                              # a picked model is really used
            import brain_smart
            self.assertTrue(brain_smart.model_label(mid).startswith("Gemini "), mid)
        self.assertNotIn("gemini-3.1-flash-lite-preview", ids)          # shut down by Google

    def test_old_saved_model_falls_back_to_the_current_one(self):
        b, _ = self.brain([])
        b.cfg = {"gemini_model": "gemini-3.1-flash-lite-preview"}     # shut down by Google
        self.assertEqual(b.model, g.DEFAULT_MODEL)

    def test_check_key_uses_model_string_and_ssl_context(self):
        import io
        import ssl
        import orbi_engine

        class _OkResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        seen = {}

        def fake_urlopen(req, timeout=None, context=None):
            seen["url"] = req.full_url
            seen["key"] = req.get_header("X-goog-api-key")
            seen["context"] = context
            return _OkResp(b"{}")

        import lang
        prev_lang_cfg = dict(lang.CFG)
        cfg = {"brain": "antigravity", "gemini_model": "gemini-3.8-flash", "language": "fi-FI"}
        try:
            a = core.Assistant(cfg)
            eng = orbi_engine.Engine(lambda e: None, cfg=cfg, assistant=a, recorder=False, voice=False)
            with mock.patch.object(core, "api_key", return_value="  AIza-test-key \n"), \
                 mock.patch.object(g.urllib.request, "urlopen", side_effect=fake_urlopen):
                res = eng.check_key("gemini")
            self.assertTrue(res["ok"], res)
            self.assertEqual(seen["url"], "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash")
            self.assertEqual(seen["key"], "AIza-test-key")
            self.assertIsInstance(seen["context"], ssl.SSLContext)

            # Defensive check: even if a caller passes a config dict directly, URL stays a valid model id
            seen.clear()
            with mock.patch.object(core, "api_key", return_value="AIza-test-key"), \
                 mock.patch.object(g.urllib.request, "urlopen", side_effect=fake_urlopen):
                ok, _ = core.check_key("gemini", cfg)
            self.assertTrue(ok)
            self.assertEqual(seen["url"], "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash")
        finally:
            lang.CFG = prev_lang_cfg


if __name__ == "__main__":
    unittest.main()
