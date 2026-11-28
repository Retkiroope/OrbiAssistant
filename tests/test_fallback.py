# Fallback model (Settings > AI work): when the chosen model fails, Jarvis uses the user's fallback once.
# Free / subscription models only, never a paid API (user's rule).
import unittest
from unittest import mock
import _setup  # noqa: F401

import core
import brain_opencode


class Fallback(unittest.TestCase):
    def test_choices_are_free_or_subscription_only(self):
        ids = [m for m, _ in core.fallback_choices()]
        self.assertTrue(ids)
        self.assertTrue(all(m.startswith(("opencode:", "ag:", "pro:")) for m in ids))

    def test_failed_model_falls_back_and_choice_stays(self):
        cfg = {"brain": "opencode", "opencode_model": "opencode/nemotron-3.5-super-vl-free",
               "fallback_model": "opencode:opencode/deepseek-v4.1-flash-free"}
        seen = []

        def respond(self, text, spoken=False, raw=False):
            m = self.current_model()
            seen.append(m)
            if "nemotron" in m:
                raise brain_opencode.OpenCodeError("did not answer at all")
            self.last_model = "opencode:" + m
            return "Hi."
        a = core.Assistant(cfg)
        steps = []
        a.on_step = steps.append
        with mock.patch.object(core, "has_key", lambda mode: True), \
                mock.patch.object(brain_opencode.OpenCodeBrain, "respond", respond):
            reply = a.handle("hello there my friend", spoken=False)
        self.assertEqual(seen, ["opencode/nemotron-3.5-super-vl-free", "opencode/deepseek-v4.1-flash-free"])
        self.assertIn("Hi.", reply)
        self.assertIn("fallback", reply)
        self.assertEqual(a.last_answer_by, "opencode:opencode/deepseek-v4.1-flash-free")   # the real model
        self.assertEqual(cfg["opencode_model"], "opencode/nemotron-3.5-super-vl-free")     # choice kept
        self.assertTrue(any("isn't working" in s for s in steps))

    def test_user_fallback_replaces_the_automatic_chain(self):
        b = brain_opencode.OpenCodeBrain({"fallback_model": "pro:claude-opus-5-5"})
        tried = []
        with mock.patch.object(brain_opencode.OpenCodeBrain, "_run",
                               lambda self, *a, **k: tried.append(a[2]) or (_ for _ in ()).throw(
                                   brain_opencode.OpenCodeError("x"))):
            with self.assertRaises(brain_opencode.OpenCodeError):
                b.respond("hi")
        self.assertEqual(len(set(tried)), 1)

    def test_wait_for_model_retries_and_succeeds(self):
        cfg = {"brain": "antigravity", "antigravity_model": "claude-opus-5-5-medium", "busy_wait_seconds": 5}
        a = core.Assistant(cfg)
        steps = []
        a.on_step = steps.append
        calls = {"n": 0}

        class FakeBrain:
            last_model = "ag:claude-opus-5-5-medium"
            def respond(self, text, spoken=False):
                calls["n"] += 1
                if calls["n"] < 3:
                    raise RuntimeError("HTTP 503: no capacity")
                return "Done!"

        a.brains["antigravity"] = FakeBrain()
        reply = a._respond_with_wait("antigravity", "hi", False, _backoff=(0.05, 0.05))
        self.assertEqual(reply, "Done!")
        self.assertEqual(calls["n"], 3)
        self.assertTrue(any("busy" in s.lower() for s in steps))

    def test_wait_for_model_skips_wait_on_permanent_error(self):
        self.assertTrue(core.is_transient_busy(RuntimeError("HTTP 503: no capacity")))
        self.assertTrue(core.is_transient_busy(RuntimeError("529 overloaded")))
        self.assertFalse(core.is_transient_busy(RuntimeError("AI_APICallError: Free usage limit reached")))
        self.assertFalse(core.is_transient_busy(RuntimeError("Antigravity: Third-party quota reached. Resets in 3h25m.")))
        self.assertIn("3h25m", core.error_reason("Antigravity", RuntimeError("Third-party quota reached. Resets in 3h25m.")))
        self.assertFalse(core.is_transient_busy(RuntimeError("Invalid API key 401")))

    def test_stop_prevents_fallback_from_starting(self):
        cfg = {"brain": "antigravity", "fallback_model": "pro:claude-opus-5-5", "busy_wait_seconds": 0}
        a = core.Assistant(cfg)
        fb_called = []

        class FakeBrain:
            last_model = "ag:gemini-3.8-flash-medium"
            def stop(self): pass
            def respond(self, text, spoken=False):
                a.stop()
                raise RuntimeError("Cancelled by user")

        a.brains["antigravity"] = FakeBrain()
        with mock.patch.object(core, "has_key", lambda m: True), \
                mock.patch.object(a, "_try_fallback", lambda *args: fb_called.append(True) or "should not run"):
            reply = a.handle("do something", spoken=False)
        self.assertEqual(reply, "")
        self.assertEqual(fb_called, [])


if __name__ == "__main__":
    unittest.main()
