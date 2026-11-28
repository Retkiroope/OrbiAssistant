# Speech chunks and the "VOICE:" summary line of long typed answers (voice.py).
import unittest
import _setup  # noqa: F401
import voice


class SplitForSpeech(unittest.TestCase):
    def test_short_first_piece(self):
        text = "Hello there. " + "This is a longer sentence that goes on. " * 10
        parts = voice.split_for_speech(text)
        self.assertLessEqual(len(parts[0]), voice.FIRST_CHUNK)
        self.assertEqual(" ".join(parts).split(), text.split())

    def test_long_first_sentence_is_cut(self):
        text = ("Using Claude Opus via Claude Pro, I changed the settings page, fixed the open key and "
                "ran every test again. All good.")
        parts = voice.split_for_speech(text)
        self.assertLessEqual(len(parts[0]), voice.FIRST_CHUNK)
        self.assertEqual(" ".join(parts).split(), text.split())


class Brain(unittest.TestCase):
    def test_answer_does_not_wait_for_claude_code_exit(self):
        import inspect
        try:
            import brain_claude_pro
        except Exception as e:
            self.skipTest(f"brain can't load here: {e}")
        src = inspect.getsource(brain_claude_pro.ClaudeProBrain._run) if hasattr(brain_claude_pro, "ClaudeProBrain") \
            else inspect.getsource(brain_claude_pro)
        self.assertIn("_finish_later", src)


class SplitSummary(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(voice.split_summary("Long answer.\nMore.\nVOICE: Short one."),
                         ("Long answer.\nMore.", "Short one."))

    def test_markdown_around_it(self):
        self.assertEqual(voice.split_summary("Text\n\n**VOICE:** It works."), ("Text", "It works."))
        self.assertEqual(voice.split_summary("Text\n_VOICE: It works._"), ("Text", "It works."))

    def test_none(self):
        self.assertEqual(voice.split_summary("Just an answer."), ("Just an answer.", ""))

    def test_only_first_or_last_lines(self):
        reply = "line a\nVOICE: not this\n" + "\n".join(f"line {i}" for i in range(6))
        self.assertEqual(voice.split_summary(reply), (reply, ""))

    def test_first_line(self):
        self.assertEqual(voice.split_summary("VOICE: Short one.\n\n# Long\nText."), ("# Long\nText.", "Short one."))


class LiveSpeechTest(unittest.TestCase):   # speak while Claude is still writing (24 Nov)
    def feed_all(self, ls, text, step=3):
        out = []
        for i in range(0, len(text), step):
            out += ls.feed(text[i:i + step])
        return out

    def test_summary_first_is_said_at_once_and_alone(self):
        ls = voice.LiveSpeech(read_all=True)
        text = "VOICE: I fixed the bug.\n## Changes\n- one\n- two\nMore text."
        out = self.feed_all(ls, text)
        self.assertEqual(out, ["I fixed the bug."])
        self.assertEqual(ls.finish(text), [])

    def test_short_spoken_answer_sentence_by_sentence(self):
        ls = voice.LiveSpeech(read_all=True)
        text = "It is 5 degrees. Rain later today."
        out = self.feed_all(ls, text) + ls.finish(text)
        self.assertEqual(out, ["It is 5 degrees.", "Rain later today."])

    def test_typed_short_answer_not_read(self):
        ls = voice.LiveSpeech(read_all=False)
        text = "It is 5 degrees."
        self.assertEqual(self.feed_all(ls, text) + ls.finish(text), [])
        self.assertFalse(ls.started)

    def test_list_stops_live_speech_and_summary_at_end(self):
        ls = voice.LiveSpeech(read_all=True)
        text = "Here are the steps:\n1. Open it.\n2. Close it.\nVOICE: Two steps, open then close."
        out = self.feed_all(ls, text)
        self.assertEqual(out, ["Here are the steps:"])
        self.assertEqual(ls.finish(text), ["Two steps, open then close."])

    def test_bold_voice_first(self):
        ls = voice.LiveSpeech(read_all=False)
        self.assertEqual(self.feed_all(ls, "**VOICE:** Done.\nRest"), ["Done."])

    def test_text_before_a_tool_is_said(self):
        ls = voice.LiveSpeech(read_all=True)
        out = self.feed_all(ls, "Let me look") + ls.new_message()
        out += self.feed_all(ls, "It is fine.") + ls.finish("It is fine.")
        self.assertEqual(out, ["Let me look", "It is fine."])


class LiveVoiceTest(unittest.TestCase):
    def test_lead_then_pieces_in_order(self):
        said = []
        v = voice.Voice({}, muted=False)
        v.say_stream = lambda pieces: said.extend(pieces)
        lv = voice.LiveVoice(v, read_all=True, lead="Using Claude Pro")
        for ch in "Hi there. All good.":
            lv.on_text("delta", ch)
        self.assertTrue(lv.started)
        lv.finish("Hi there. All good.")
        self.assertEqual(said, ["Using Claude Pro.", "Hi there.", "All good."])

    def test_nothing_started_for_tiny_answer(self):
        v = voice.Voice({}, muted=False)
        lv = voice.LiveVoice(v, read_all=True)
        lv.on_text("delta", "Ok")
        self.assertFalse(lv.started)
        lv.finish("Ok")

    def test_not_text(self):
        self.assertEqual(voice.split_summary(None), (None, ""))

    def test_muted_voice_says_nothing(self):
        v = voice.Voice({}, muted=True)
        v._say_edge = lambda t: self.fail("spoke while muted")
        v.say("hello")


class CleanForSpeech(unittest.TestCase):   # added by Jarvis 24 Nov, NOT run yet
    def test_markdown_gone(self):
        self.assertEqual(voice.clean_for_speech("## Done\n**Voice** is `on` now."), "Done\nVoice is on now.")

    def test_lists_and_tables(self):
        out = voice.clean_for_speech("- one\n* two\n| A | B |\n|---|---|\n| x | y |")
        self.assertNotIn("|", out)
        self.assertNotIn("-", out)
        self.assertIn("one", out)
        self.assertIn("two", out)

    def test_paths_shortened(self):
        self.assertEqual(voice.clean_for_speech(r"Changed C:\Users\timih\AHK\jarvis\app.py."), "Changed app.py.")
        self.assertEqual(voice.clean_for_speech("Changed jarvis/voice.py and more."), "Changed voice.py and more.")
        self.assertEqual(voice.clean_for_speech("yes and/or no"), "yes and/or no")

    def test_snake_case_and_links(self):
        self.assertEqual(voice.clean_for_speech("read_typed_replies"), "read typed replies")
        self.assertEqual(voice.clean_for_speech("See https://x.com/a"), "See a link")


class CleanSpeechExtra(unittest.TestCase):
    def test_link_keeps_full_stop_and_tables_have_no_empty_cells(self):
        self.assertEqual(voice.clean_for_speech("See https://claude.ai/settings. Next."), "See a link. Next.")
        self.assertEqual(voice.clean_for_speech("| a | b |\n|---|---|\n| 1 | 2 |"), "a, b, 1, 2")


class VoiceStopGenerationTest(unittest.TestCase):
    def test_stop_drops_stale_queued_say_calls(self):
        import threading
        import time
        v = voice.Voice({}, muted=False)
        played = []
        entered = threading.Event()
        release = threading.Event()

        def fake_edge(chunks, voice_name=None):
            text = " ".join(chunks)
            played.append(text)
            if text == "first":
                entered.set()
                release.wait(2.0)

        v._say_edge = fake_edge
        t1 = threading.Thread(target=v.say, args=("first",))
        t1.start()
        self.assertTrue(entered.wait(1.0))

        # Queue a second call while first holds the lock, then stop() before releasing first
        t2 = threading.Thread(target=v.say, args=("stale",))
        t2.start()
        time.sleep(0.05)
        v.stop()
        release.set()
        t1.join(2.0)
        t2.join(2.0)
        self.assertEqual(played, ["first"])


if __name__ == "__main__":
    unittest.main()
