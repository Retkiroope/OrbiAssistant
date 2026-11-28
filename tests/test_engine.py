# The window-free engine (orbi_engine.py) that the new WebView2 window uses. Fake AI, voice and microphone.
import threading
import time
import unittest
import _setup  # noqa: F401
import chats
import core
import orbi_engine
from orbi_engine import Engine


class FakeAssistant:
    EXIT = core.Assistant.EXIT

    def __init__(self, reply="Hi there."):
        self.reply = reply
        self.mode = "local"
        self.brains = {}
        self.last_answer_by = "pro:default"
        self.on_text = None
        self.loaded = None
        self.stopped = False
        self.gate = None

    def handle(self, text, spoken=False):
        if self.gate:
            self.gate.wait(5)
        return self.reply(text) if callable(self.reply) else self.reply

    def current_model(self, mode=None):
        return "pro:default"

    def set_mode(self, mode):
        self.mode = mode
        return f"mode {mode}"

    def set_language(self, code):
        return "ok"

    def new_chat(self):
        pass

    def load_chat(self, memory):
        self.loaded = memory

    def stop(self):
        self.stopped = True

    def shutdown(self):
        pass


class FakeVoice:
    def __init__(self):
        self.muted = False
        self.said = []

    def say(self, text):
        self.said.append(text)

    def stop(self):
        pass


class FakeRecorder:
    available = True
    recording = False

    def __init__(self, audio=b"x"):
        self.audio = audio

    def ensure_ready(self):
        pass

    def start(self):
        self.recording = True

    def stop(self):
        self.recording = False
        return self.audio


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


class EngineTests(unittest.TestCase):
    def setUp(self):
        self._file = chats.FILE
        chats.FILE = _setup.temp_dir() / "chats_engine.json"
        if chats.FILE.exists():
            chats.FILE.unlink()
        self._save = orbi_engine.save_config
        orbi_engine.save_config = lambda cfg: None
        self._core_save = core.save_config
        core.save_config = lambda cfg: None          # orbi_combos saves through core: never touch the real config.json
        self.events = []
        self.a = FakeAssistant()
        self.voice = FakeVoice()
        self.rec = FakeRecorder()
        self.e = Engine(self.events.append, cfg={"language": "en-US", "review_speech": True},
                        assistant=self.a, recorder=self.rec, voice=self.voice)

    def tearDown(self):
        chats.FILE = self._file
        orbi_engine.save_config = self._save
        core.save_config = self._core_save

    def of(self, kind):
        return [ev for ev in self.events if ev["type"] == kind]

    def test_send_shows_question_and_answer_and_saves_them(self):
        self.e.send("hello")
        self.assertTrue(wait_for(lambda: any(m["role"] == "jarvis" for m in self.of("message"))))
        msgs = self.of("message")
        self.assertEqual([m["role"] for m in msgs], ["user", "jarvis"])
        self.assertEqual(msgs[1]["text"], "Hi there.")
        self.assertTrue(wait_for(lambda: not self.e.busy))
        saved = chats.recent(1)[0]["msgs"]
        self.assertEqual([m["role"] for m in saved], ["user", "jarvis"])
        self.assertEqual(self.voice.said, [])         # typed question: answer is not read aloud by default

    def test_spoken_question_is_answered_aloud(self):
        self.e.send("hello", spoken=True)
        self.assertTrue(wait_for(lambda: self.voice.said == ["Hi there."]))

    def test_sending_while_busy_queues_it(self):
        self.a.gate = threading.Event()
        self.a.reply = lambda text: f"answer to {text}"
        self.e.send("one")
        self.e.send("two")
        self.assertEqual(self.e.queue, [("two", False, False)])
        self.a.gate.set()
        self.assertTrue(wait_for(lambda: len([m for m in self.of("message") if m["role"] == "jarvis"]) == 2))
        answers = [m["text"] for m in self.of("message") if m["role"] == "jarvis"]
        self.assertEqual(answers, ["answer to one", "answer to two"])

    def test_goodbye_asks_the_window_to_close(self):
        self.a.reply = core.Assistant.EXIT
        self.e.send("goodbye")
        self.assertTrue(wait_for(lambda: self.of("quit")))

    def test_confirm_waits_for_the_answer(self):
        got = {}
        threading.Thread(target=lambda: got.update(r=self.e.ask_confirm("Delete it?")), daemon=True).start()
        self.assertTrue(wait_for(lambda: self.of("confirm")))
        ask = self.of("confirm")[0]
        self.assertEqual(ask["question"], "Delete it?")
        self.e.answer_confirm(ask["id"], True)
        self.assertTrue(wait_for(lambda: "r" in got))
        self.assertEqual(got["r"], (True, False))

    def test_stop_unblocks_a_waiting_confirm(self):
        got = {}
        threading.Thread(target=lambda: got.update(r=self.e.ask_confirm("Run it?")), daemon=True).start()
        self.assertTrue(wait_for(lambda: self.of("confirm")))
        self.e.stop()
        self.assertTrue(wait_for(lambda: "r" in got))
        self.assertEqual(got["r"][0], False)
        self.assertTrue(self.a.stopped)

    def test_speech_becomes_a_draft_and_a_tap_sends_it(self):
        orig = orbi_engine.Engine._finish_recording

        def fake_finish(engine):
            engine._draft_heard, engine._draft_auto = "turn the lights of", []
            engine.emit({"type": "draft", "text": "turn the lights of"})
        orbi_engine.Engine._finish_recording = fake_finish
        try:
            self.e.talk_start()
            self.e.talk_started -= 1                  # held for a second
            self.e.talk_stop()
            self.assertTrue(wait_for(lambda: self.of("draft")))
            self.e.talk_start()                        # quick tap
            self.e.talk_stop()
            self.assertTrue(self.of("submit_draft"))
        finally:
            orbi_engine.Engine._finish_recording = orig

    def test_sent_draft_counts_as_spoken(self):
        self.e._draft_heard, self.e._draft_auto = "hello", []
        self.e.send("hello")
        self.assertTrue(wait_for(lambda: self.voice.said == ["Hi there."]))
        self.assertIsNone(self.e._draft_heard)

    def test_reopen_a_chat_loads_it_into_the_ai(self):
        log = chats.ChatLog()
        log.add("user", "What is 2+2?")
        log.add("jarvis", "4", "pro:default")
        cid = chats.recent(1)[0]["id"]
        msgs = self.e.open_chat(cid)
        self.assertEqual([m["text"] for m in msgs], ["What is 2+2?", "4"])
        self.assertTrue(self.a.loaded)

    def test_info_lists_modes_and_language(self):
        info = self.e.info()
        self.assertEqual(info["lang"], "en")
        self.assertEqual(info["modes"][0]["id"], "local")
        self.assertIn("talkKey", info)
        self.assertEqual(orbi_engine.key_name(0xA3), "Right Ctrl")
        self.assertEqual(orbi_engine.key_name(0x71), "F2")

    def test_mute_saves_and_stops_voice(self):
        self.e.set_muted(True)
        self.assertTrue(self.voice.muted)
        self.assertTrue(self.of("info")[-1]["muted"])

    def test_settings_roundtrip(self):
        s = self.e.set_setting("speed", 12)
        self.assertEqual(s["speed"], 12)
        self.assertEqual(self.e.cfg["edge_rate"], "+12%")
        self.assertFalse(self.e.set_setting("review_speech", False)["review_speech"])
        self.assertEqual(self.e.set_setting("permission_mode", "never")["permission_mode"], "never")
        self.assertEqual(self.e.set_setting("permission_mode", "bogus")["permission_mode"], "never")   # not allowed: unchanged

    def test_language_accepts_locale_codes(self):
        self.a.set_language = lambda code: f"lang {code}"
        self.e.set_language("fi-FI")
        self.assertEqual(self.of("message")[-1]["text"], "lang fi")

    def test_quick_items_are_cleaned_and_saved(self):
        out = self.e.save_quick_items([{"label": "A", "cmd": "volume up", "accent": "lime"}, {"label": "empty", "cmd": " "},
                                       {"label": "B", "cmd": "mute", "accent": "weird"}])
        self.assertEqual([q["cmd"] for q in out], ["volume up", "mute"])
        self.assertEqual(out[1]["accent"], "neutral")

    def test_start_can_be_called_twice_for_main_and_popup(self):
        self.e.log.add("user", "hello")
        self.e.log.add("jarvis", "hi back", "claude-haiku-5-5")
        first = self.e.start()
        second = self.e.start()
        self.assertIsInstance(first.get("isDev"), bool)
        self.assertEqual([m["text"] for m in first["messages"]], ["hello", "hi back"])
        self.assertEqual([m["text"] for m in second["messages"]], ["hello", "hi back"])

    def test_close_sends_nothing_more_to_the_page(self):
        self.e.close()
        self.events.clear()
        self.e.emit({"type": "state"})
        self.assertEqual(self.events, [])


if __name__ == "__main__":
    unittest.main()
