# Wake word "Orbi" (wake_word.py + win_talk wake parts): when a command ends, the window flow after the wake
# word (beep, listening, hands-free send, "nothing heard"), the mic pause rule, and that the public build skips it.
import os
import sys
import unittest
from unittest import mock

import _setup

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_setup.stub_hardware()
import wake_word  # noqa: E402


class EndOfSpeechTest(unittest.TestCase):
    def test_done_after_silence(self):
        e = wake_word.EndOfSpeech(silence=1.0, no_speech=5)
        e.start = 0
        self.assertEqual(e.update(0.3, now=0.5), "")       # talking
        self.assertEqual(e.update(0.0, now=1.2), "")       # short pause
        self.assertEqual(e.update(0.0, now=1.6), "done")   # 1.1 s quiet

    def test_nothing_said(self):
        e = wake_word.EndOfSpeech(no_speech=4)
        e.start = 0
        self.assertEqual(e.update(0.01, now=3.9), "")
        self.assertEqual(e.update(0.01, now=4.0), "nothing")

    def test_longest(self):
        e = wake_word.EndOfSpeech(longest=10)
        e.start = 0
        self.assertEqual(e.update(0.5, now=10), "done")

    def test_sensitivity(self):
        self.assertEqual(wake_word.threshold({}), 0.5)
        self.assertEqual(wake_word.threshold({"wake_sensitivity": "high"}), 0.3)
        self.assertEqual(wake_word.threshold({"wake_sensitivity": "junk"}), 0.5)

    def test_public_build_ships_it(self):
        """User, 28 Nov: the public Orbi ships the "Hey Orbi" wake word (off by default, Settings > VOICE)."""
        sys.path.insert(0, str(_setup.HERE / "public"))
        try:
            import build_public
        finally:
            sys.path.pop(0)
        self.assertNotIn("wake_word.py", build_public.SKIP_CODE)


try:
    import test_window
    Base = test_window.Window if test_window.j else None
except Exception:
    Base = None


@unittest.skipIf(Base is None, "Qt not available here")
class WakeWindow(unittest.TestCase):
    setUp = Base.setUp if Base else None          # the same hidden window as test_window (its tests don't rerun)
    tearDown = Base.tearDown if Base else None
    def test_wake_flow_hands_to_finish_recording(self):
        w = self.w
        w.cfg["review_speech"] = True
        w.wake = mock.MagicMock(listening=True)
        rec = w.recorder
        rec.recording = False
        rec.start.side_effect = lambda: setattr(rec, "recording", True)
        with mock.patch.object(wake_word, "beep") as beep:
            w._on_wake()
        beep.assert_called_with("wake")
        self.assertEqual(w.state, "listening")
        self.assertTrue(w._wake_cmd)
        self.assertIn("command", w.sub.text())
        w._sync_wake_label()
        self.assertIn("listening", w.wake_lbl.text().lower())
        self.assertTrue(w._wake_paused())                 # mic is handed to the recording
        with mock.patch.object(test_window.j.threading, "Thread") as th:
            w.wake_talking.start -= 3
            w.wake_talking.last_loud = w.wake_talking.start   # spoke, then long quiet
            w.talk_started -= 3
            w._poll_keys()
            self.assertIsNone(w.wake_talking)
            self.assertEqual(th.call_args.kwargs.get("args"), (True,))   # wake=True handed to finish recording

    def test_wake_finish_recording_shows_draft_popup(self):
        w = self.w
        w.cfg["review_speech"] = True
        with mock.patch("win_talk.transcribe_all", return_value=["turn on lights"]):
            with mock.patch.object(w.recorder, "stop", return_value=b"audio"):
                w._finish_recording(wake=True)
        self.assertTrue(w.speech_draft)
        self.assertEqual(w.input.text(), "turn on lights")
        self.assertEqual(w.popup.mode, "draft")
        self.assertEqual(w.popup.edit.text(), "turn on lights")
        w.popup.hide()
        w._popup_cancel()

    def test_nothing_heard(self):
        w = self.w
        w.wake = mock.MagicMock(listening=True)
        rec = w.recorder
        rec.recording = False
        rec.start.side_effect = lambda: setattr(rec, "recording", True)
        with mock.patch.object(wake_word, "beep") as beep:
            w._on_wake()
            w.wake_talking.start = -100
            w._poll_keys()
        beep.assert_called_with("none")
        rec.stop.assert_called()
        self.assertEqual(w.state, "idle")
        self.assertFalse(w._wake_cmd)

    def test_ignored_while_busy(self):
        w = self.w
        w.busy = True
        with mock.patch.object(wake_word, "beep") as beep:
            w._on_wake()
        beep.assert_not_called()
        w.busy = False

    def test_idle_text_and_label(self):
        w = self.w
        w.wake = mock.MagicMock(listening=True)
        w._set_state("idle", "")
        self.assertIn("Hey Orbi", w.sub.text())
        self.assertNotIn("Jarvis", w.sub.text())
        w._sync_wake_label()
        self.assertIn("Hey Orbi", w.wake_lbl.text())
        w._stop_wake()
        self.assertIn("off", w.wake_lbl.text().lower())
        self.assertNotIn('"Hey Orbi"', w.sub.text())

    def test_missing_engine_keeps_it_off(self):
        w = self.w
        with mock.patch.object(wake_word, "available", return_value=(False, "not installed")):
            w._set_wake_word(True)
        self.assertFalse(w.cfg["wake_word"])
        self.assertIsNone(w.wake)


del Base

if __name__ == "__main__":
    unittest.main()
