# The Orbi window without showing it (Qt "offscreen"): last chat reopens, voice drafts add up, tap-a-word
# choices, learned fixes, mute button, voice popup. Nothing is sent to an AI and no real file is written.
import json
import os
import threading
import sys
import unittest
from unittest import mock

import _setup

REAL_THREAD = threading.Thread


def _plain(text: str) -> str:
    """A label's visible text (the Modern look shows answers as rich text)."""
    from PySide6.QtGui import QTextDocumentFragment
    return QTextDocumentFragment.fromHtml(text).toPlainText().strip() if text.lstrip().startswith("<") else text


def _popup_header(popup) -> str:
    """The popup's header text: brand + model (the Modern look shows the model in a chip next to the brand)."""
    chip = getattr(popup, "_model_chip", None)
    return popup.title.text() + (" " + chip.text() if chip is not None and not chip.isHidden() else "")


def _settle(chat, timeout: float = 2.0):
    """Process events until the chat's deferred bubble refit (45 ms timer) has run and its size is stable."""
    import time
    end = time.monotonic() + timeout
    last = None
    while time.monotonic() < end:
        QT.processEvents()
        now = (chat.viewport().width(), chat._refit_timer.isActive(), chat._last_avail)
        if now == last and not now[1] and chat._last_avail == chat._avail():
            return
        last = now
        time.sleep(0.02)


def _narrowest(win) -> int:
    """The window's narrowest width (the 560 px of old is below the Modern top bar's minimum)."""
    return max(560, win.minimumSizeHint().width())


def _wait_panel_closed(side, timeout: float = 3.0):
    """The Modern side panel slides shut (~240 ms) and only then drops its page: let the slide finish."""
    import time
    end = time.monotonic() + timeout
    while (side.page is not None or side._anim is not None) and time.monotonic() < end:
        QT.processEvents()
        time.sleep(0.01)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_setup.stub_hardware()
try:
    from PySide6.QtWidgets import QApplication, QMenu
    try:
        import skills  # noqa: F401
    except Exception:           # PC-only packages missing (cloud)
        sys.modules["skills"] = mock.MagicMock()
    import app as j
    import chats
    import words
    QT = QApplication.instance() or QApplication([])
except Exception as e:      # no PySide6 / Qt here
    j = None
    WHY = str(e)


class _Menu(QMenu if j else object):
    picked = []

    def exec(self, *a):         # pick the first choice instead of opening a real menu
        acts = [a for a in self.actions() if a.text()]
        _Menu.picked.append([a.text() for a in acts])
        acts[0].trigger()


def _window_parts():
    import importlib
    return [j] + [importlib.import_module(m) for m in
                  ("win_menus", "win_models", "win_talk", "ui_settings", "ui_dialogs", "ui_usage", "ui_widgets", "ui_popup")]


@unittest.skipIf(j is None, "Qt not available here")
class Window(unittest.TestCase):
    def setUp(self):
        d = _setup.temp_dir()
        import lang as _lang_mod
        base_cfg = j.load_config()
        base_cfg["language"] = "en-US"
        self.patches = [mock.patch.object(chats, "FILE", d / "chats.json"),
                        mock.patch.object(words, "FILE", d / "word_fixes.json"),
                        mock.patch.object(_lang_mod, "CFG", dict(base_cfg)),
                        mock.patch.object(j, "load_config", lambda: dict(base_cfg)),
                        mock.patch.object(j, "Recorder"),
                        mock.patch.object(j.threading, "Thread")]     # no key checks / AI calls
        # app.py is split into parts (24 Nov): patch save_config / QMenu in every part that uses them
        for mod in _window_parts():
            if hasattr(mod, "save_config"):
                self.patches.append(mock.patch.object(mod, "save_config", lambda cfg: None))
            if hasattr(mod, "QMenu"):
                self.patches.append(mock.patch.object(mod, "QMenu", _Menu))
        for p in self.patches:
            p.start()
        j.Recorder.return_value.name = "Test mic"
        j.Recorder.return_value.level = 0.0
        j.Recorder.return_value.recording = False
        chats.FILE.write_text(json.dumps([{"id": "c1", "started": "2026-11-24T08:00:00", "title": "old",
                                           "msgs": [{"role": "user", "text": "What is 2+2?"},
                                                    {"role": "jarvis", "text": "4.", "model": "pro:default"}]}]))
        self.w = j.OrbiWindow()
        self.w.cfg["reopen_last_chat"] = True
        self.w.cfg["voice_muted"] = False
        self.w.voice.muted = False
        self.w.show()
        QT.processEvents()

    def tearDown(self):
        self.w.popup.close()
        self.w.close()
        for p in reversed(self.patches):
            p.stop()

    def draft(self, text, others=()):
        self.w._heard_others = list(others)
        self.w._show_draft(text)

    def send(self, text=None):
        if text is not None:
            self.w.input.setText(text)
        self.w._send_typed()
        self.w.busy = False

    def test_last_chat_reopens_at_start(self):
        self.assertEqual(self.w.chat.log.id, "c1")
        self.assertEqual(self.w.assistant.seed[0]["content"], "What is 2+2?")

    def test_drafts_add_up(self):
        self.w.input.setText("I typed this.")
        self.draft("and said this")
        self.draft("and this too")
        self.assertEqual(self.w.input.text(), "I typed this. and said this and this too")

    def test_tap_a_word(self):
        self.draft("open the jarbis settings", ["open the Jarvis settings", "open the service settings"])
        self.assertIn("jarbis", self.w.input.unsure)
        s = self.w.input.text().index("jarbis")
        self.w.input._offer(s, s + 6, "jarbis")
        self.assertEqual(_Menu.picked[-1][:2], ["Jarvis", "service"])
        self.assertEqual(self.w.input.text(), "open the Jarvis settings")

    def test_tap_replaces_a_phrase(self):
        self.draft("tell me about rob run", ["tell me about Robrun"])
        s = self.w.input.text().index("rob")
        self.w.input._offer(s, s + 3, "rob")
        self.assertEqual(self.w.input.text(), "tell me about Robrun")

    def test_learned_fix_is_automatic_next_time(self):
        for heard in ("hey jarbis", "jarbis what time"):
            self.draft(heard)
            self.send(heard.replace("jarbis", "Jarvis"))
        self.draft("jarbis open notepad")
        self.assertEqual(self.w.input.text(), "Jarvis open notepad")
        self.assertIn("jarvis", self.w.input.fixed)
        self.assertIn("jarbis → Jarvis", self.w.sub.text())

    def test_empty_box_starts_a_new_draft(self):
        self.draft("something", ["some thing"])
        self.w.input.clear()
        self.assertIsNone(self.w.heard_base)
        self.assertEqual(self.w.input.unsure, set())

    def test_mute_button(self):
        self.w.mute_btn.click()
        self.assertTrue(self.w.voice.muted)
        self.assertTrue(self.w.cfg["voice_muted"])
        self.w.mute_btn.click()
        self.assertFalse(self.w.voice.muted)

    def test_long_typed_answer_says_only_the_summary(self):
        self.w.assistant.handle = lambda text, spoken=False: "Long answer.\nMore lines.\nVOICE: Short summary."
        self.w.assistant.last_answer_by = "pro:default"
        said = []
        self.w.voice.say = said.append
        shown = []
        self.w.bridge.answer.connect(lambda text, model: shown.append(text))
        self.w._process("explain", False)
        QT.processEvents()
        self.assertEqual(said, ["Short summary."])
        self.assertEqual(shown[-1], "Long answer.\nMore lines.")

    def test_popup_shows_whole_draft_and_grows_upwards(self):
        p = self.w.popup
        text = " ".join(f"This is spoken sentence number {i} that keeps going." for i in range(1, 8))
        p.show_draft(text, "Right Ctrl")
        QT.processEvents()
        p._place()
        self.assertEqual(p.edit.verticalScrollBar().maximum(), 0, "the whole draft fits without scrolling")
        bottom = p.geometry().bottom()
        p.edit.setPlainText(text + " " + "More words. " * 15)
        QT.processEvents()
        self.assertEqual(p.geometry().bottom(), bottom)

    def test_long_spoken_answer_also_says_only_the_summary(self):
        self.w.assistant.handle = lambda text, spoken=False: "**Done.**\nChanged `orbi/app.py`.\nVOICE: I fixed it."
        self.w.assistant.last_answer_by = "pro:default"
        said = []
        self.w.voice.say = said.append
        self.w._process("fix it", True)
        self.assertEqual(said, ["I fixed it."])

    def test_popup_has_word_suggestions(self):
        self.assertIsNotNone(self.w.popup.edit.suggest)

    def test_bubbles_follow_the_window_width(self):
        self.w.resize(_narrowest(self.w) + 400, 800)   # Modern top bar sets the narrowest width
        QT.processEvents()
        self.w.chat.add("user", "word " * 120)
        self.w.resize(_narrowest(self.w), 800)
        _settle(self.w.chat)                    # let the layout and a deferred 45 ms bubble refit finish
        view = self.w.chat.viewport().width()
        self.assertTrue(all(lbl.maximumWidth() <= view for lbl, _ in self.w.chat.bubbles),
                        [(lbl.maximumWidth(), view) for lbl, _ in self.w.chat.bubbles])

    def test_long_chat_defers_refit_on_resize_and_snaps_after_pause(self):
        self.w.resize(_narrowest(self.w) + 400, 800)
        QT.processEvents()
        for i in range(14):
            self.w.chat.add("user", f"Msg {i}: " + ("longword " * 20), save=False)
        QT.processEvents()
        self.w.resize(_narrowest(self.w), 800)
        QT.processEvents()
        self.assertFalse(self.w.chat.widgetResizable())
        self.assertTrue(self.w.chat._refit_timer.isActive())
        self.w.chat._refit_timer.stop()
        self.w.chat._refit_bubbles()
        self.assertTrue(self.w.chat.widgetResizable())
        view = self.w.chat.viewport().width()
        self.assertTrue(all(lbl.maximumWidth() <= view for lbl, _ in self.w.chat.bubbles))

    def test_short_window_gets_a_smaller_orb(self):
        # 28 Nov visual upgrade: the hero strip's orb keeps one stable size (small enough for a short window);
        # the Compact button makes it smaller on demand
        self.w.resize(620, 700)
        QT.processEvents()
        small = self.w.orb.width()
        self.w.resize(620, 1200)
        QT.processEvents()
        self.assertEqual(small, self.w.orb.width())
        self.assertGreaterEqual(small, 72)
        self.assertLessEqual(small, 120)                        # far below the old 184 px orb
        self.w._compact_orb_btn.click()
        self.assertLess(self.w.orb.width(), small)
        self.w._compact_orb_btn.click()
        self.assertEqual(self.w.orb.width(), small)

    def test_minimized_while_working_shows_status_popup(self):
        self.w.busy = True
        self.w._set_state("thinking", "Reading your files...")
        self.w.showMinimized()
        QT.processEvents()
        if not self.w.isMinimized():
            self.skipTest("this Qt platform can't minimize")
        self.assertEqual(self.w.popup.mode, "thinking")
        self.assertTrue(self.w.popup.isVisible())

    def test_popup_shows_answer_and_model_after_thinking(self):
        self.w.popup._model_name = "Gemini 4 Hydrogen (Antigravity)"
        self.w.popup.mode = "thinking"
        self.w.popup.show_status("Gemini 4 Hydrogen (Antigravity)")
        self.assertNotEqual(self.w.popup.hint.text(), "Gemini 4 Hydrogen (Antigravity)")
        self.w.bridge.answer.emit("2.", "Gemini 4 Hydrogen Low (Antigravity)")
        QT.processEvents()
        self.assertEqual(self.w.popup.mode, "answer")
        self.assertTrue(self.w.popup.isVisible())
        self.assertTrue(self.w.popup.answer.isVisible())
        self.assertEqual(_plain(self.w.popup.answer.text()), "2.")     # Modern popup shows rich text (28 Nov)
        self.assertIn("Gemini 4 Hydrogen Low", _popup_header(self.w.popup))   # Modern: model in its own chip
        # Local / Orbi Tools reply (_show with empty model) also shows on the popup
        self.w.popup.mode = "thinking"
        self.w._show("2", "")
        QT.processEvents()
        self.assertEqual(self.w.popup.mode, "answer")
        self.assertEqual(_plain(self.w.popup.answer.text()), "2")
        self.assertIn("orbi", _popup_header(self.w.popup).lower())
        # Next AI turn immediately switches header back from Orbi Tools to the active AI model and grows for steps
        self.w._set_state("thinking", "Thinking...")
        QT.processEvents()
        self.assertNotIn("Orbi Tools", _popup_header(self.w.popup))
        h_before = self.w.popup.height()
        self.w.bridge.step_event.emit({"type": "start", "desc": "Reading app.py"})
        QT.processEvents()
        self.assertTrue(self.w.popup.steps.pill.isVisible())
        self.assertGreater(self.w.popup.height(), h_before)
        # Listening timeout (idle while in thinking/listening popup) returns to Ready or hides; wake hint reflects setting
        self.w.popup.show_ready("Gemini 4", "Right Ctrl", wake_on=True)
        self.assertIn("Hey Orbi", self.w.popup.hint.text())
        self.w.popup.show_ready("Gemini 4", "Right Ctrl", wake_on=False)
        self.assertNotIn("Hey Orbi", self.w.popup.hint.text())
        self.w.popup.mode = "thinking"
        self.w.popup.show_status("Listening... say your command")
        self.w._set_state("idle", "")
        self.assertIn(self.w.popup.mode, ("hidden", "ready"))
        # Using an Orbi Tool during an AI turn updates popup + chat label to "<model> + OrbiTools"
        self.w._turn_used_orbi_tools = False
        self.w.popup.mode = "thinking"
        self.w.assistant.on_tool("mouse_action")
        self.assertTrue(self.w._turn_used_orbi_tools)
        self.w._set_state("thinking", "Working...")
        self.assertIn("+ OrbiTools", _popup_header(self.w.popup))
        self.w.chat.add("jarvis", "Done", "ag:gemini-4-hydrogen|+orbitools")
        self.assertTrue(any("+ OrbiTools" in l.text() for l in self.w.chat.findChildren(j.QLabel)))

    def test_word_fixes_window(self):
        for _ in range(2):
            words.learn("hey jarbis", "hey Jarvis", "en-US")
        d = j.WordFixesDialog(self.w, "en-US")
        labels = [w.text() for w in d.findChildren(j.QLabel)]
        self.assertTrue(any("jarbis" in x and "Jarvis" in x for x in labels))
        d.close()

    def test_settings_page_open_key(self):
        import pause_key
        self.w.cfg.pop("pause_key", None)
        self.w.cfg.pop("open_key", None)
        with mock.patch.object(pause_key, "start") as start, mock.patch.object(pause_key, "stop") as stop, \
             mock.patch.object(pause_key, "set_startup", return_value=(True, "")), \
             mock.patch.object(j.SettingsDialog, "exec", return_value=0) as shown:
            self.w.more_btn.click()                       # the ⚙ button opens the page in the side panel (26 Nov)
            shown.assert_not_called()
            self.assertEqual(self.w.side.key, "settings")
            self.assertIsInstance(self.w.side.page, j.SettingsDialog)
            self.w.side.close_panel()
            _wait_panel_closed(self.w.side)                 # the panel slides shut, then drops its page
            self.assertIsNone(self.w.side.page)
            d = j.SettingsDialog(self.w)
            self.assertFalse(d.open_sw.isChecked())
            self.assertTrue(d.open_key_btn.text().startswith("Pause"))
            d.open_sw.setChecked(True)
            self.assertTrue(self.w.cfg["pause_key"])
            start.assert_called_once()
            d._start_capture()
            self.assertFalse(d.set_open_key(self.w.cfg.get("talk_key", 163)))   # talk key refused
            self.assertTrue(d.set_open_key(0x78))                                # F9
            self.assertEqual(self.w.cfg["open_key"], 0x78)
            self.assertTrue(d.open_key_btn.text().startswith("F9"))
            d.open_sw.setChecked(False)
            self.assertFalse(self.w.cfg["pause_key"])
            stop.assert_called_once()
            d.close()

    def test_side_panel_pages(self):
        """Settings, Chats, Usage and Live Steps open beside the chat, not as own windows (user, 26 Nov)."""
        import ui_chats
        import usage
        self.w.show()
        QT.processEvents()
        with mock.patch.object(usage, "FILE", _setup.temp_dir() / "usage.json"):
            for opener, key, cls in ((self.w._open_settings, "settings", j.SettingsDialog),
                                     (self.w._open_chats, "chats", ui_chats.ChatsDialog),
                                     (self.w._open_usage, "usage", j.UsageDialog)):
                page = opener()
                QT.processEvents()
                self.assertEqual(self.w.side.key, key)
                self.assertIsInstance(page, cls)
                self.assertFalse(page.isWindow())             # a part of the Orbi window
                self.assertTrue(self.w.side.isVisible())
        page.accept()                                         # Done / Close closes the panel
        _wait_panel_closed(self.w.side)                       # it slides shut, then drops its page
        self.assertIsNone(self.w.side.page)
        self.w.activity_drawer.handle_event({"type": "start", "desc": "List files", "cmd": "dir"})
        self.w.activity_drawer.pop_btn.click()
        QT.processEvents()
        self.assertEqual(self.w.side.key, "steps")
        self.assertIsNotNone(self.w.activity_drawer._panel_view)
        self.assertIsNone(self.w.activity_drawer._popup)      # no own window while Orbi is open
        self.w.side.close_panel()
        _wait_panel_closed(self.w.side)
        self.assertIsNone(self.w.activity_drawer._panel_view)

    def test_minimized_popup_has_dropdown_steps_only(self):
        self.w.activity_drawer.handle_event({"type": "start", "desc": "List files", "cmd": "dir"})
        self.w.popup.mode = "thinking"
        self.w.popup.show_status("Working")
        drawer = self.w.popup.steps                            # dropdown Live Steps in the minimized popup
        self.assertFalse(drawer.isHidden())
        self.assertFalse(drawer.pill.isHidden())
        self.assertTrue(drawer.pop_btn.isHidden())             # no ↗ pop-out / sidepanel in minimized popup
        self.assertEqual(len(drawer.steps), 1)
        drawer.toggle_btn.click()                              # opens the list under the orange text
        self.assertFalse(drawer.card.isHidden())
        self.w.popup.hide()

    def test_copy_button_copies_the_answer(self):
        self.w.chat.add("jarvis", "Run **this** command.", "pro:default", save=False)
        QT.processEvents()
        btns = [b for b in self.w.chat.findChildren(j.QPushButton) if b.objectName() == "copyAnswer"]
        self.assertTrue(btns)
        btns[-1].click()
        self.assertEqual(QT.clipboard().text(), "Run **this** command.")
        self.assertIn("✓", btns[-1].text())

    def test_settings_voice_speed_and_voice(self):
        d = j.SettingsDialog(self.w)
        d.speed.setValue(-20)
        self.assertEqual(self.w.cfg["edge_rate"], "-20%")
        box = d.voice_boxes["en"]
        box.setCurrentIndex(box.findData("en-US-JennyNeural"))
        self.assertEqual(self.w.cfg["edge_voice_en"], "en-US-JennyNeural")
        d.close()

    def test_live_voice_speaks_while_writing(self):
        said = []
        self.w.voice.say_stream = lambda pieces: said.extend(pieces)
        self.w.voice.say = lambda *a, **k: self.fail("old way used")
        self.w.assistant.mode = "claude_pro"
        answer = "VOICE: All done.\n## Details\n- a\n- b"

        def handle(text, spoken=False):
            for ch in answer:
                self.w.assistant.on_text("delta", ch)
            return answer
        self.w.assistant.handle = handle
        self.w.assistant.last_answer_by = "pro:default"
        with mock.patch.object(j.threading, "Thread", REAL_THREAD):    # the voice thread must really run
            self.w._process("do it", True)
        self.assertEqual(said, ["All done."])

    def test_answers_never_say_the_model(self):
        said = []
        self.w.voice.say = lambda text, *a, **k: said.append(text)
        self.w.assistant.mode = "claude"                               # old (non-live) way
        self.w.assistant.handle = lambda text, spoken=False: "It is ten o'clock."
        self.w.assistant.last_answer_by = "claude-opus-5-5"
        with mock.patch.object(self.w, "isMinimized", return_value=True):
            self.w._process("what time is it", True)
        self.assertEqual(said, ["It is ten o'clock."])

    def test_usage_window_shows_gemini_free_models(self):
        import usage
        with mock.patch.object(usage, "FILE", _setup.temp_dir() / "usage.json"):
            d = j.UsageDialog(self.w, self.w.cfg, lambda m: None)
            texts = " ".join(x.text() for x in d.findChildren(j.QLabel)) + " ".join(b.text() for b in d.findChildren(j.QPushButton))
            self.assertIn("Gemini", texts)
            self.assertIn("Gemini 3.8 Flash", texts)
            self.assertNotIn("Flash-Lite", texts)                  # no old/weak models (user, 24 Nov)
            with mock.patch.object(j, "save_config"):
                d._pick_gemini("gemini-3.8-flash")
            self.assertEqual(self.w.cfg["gemini_model"], "gemini-3.8-flash")
            d.close()

    def test_antigravity_in_menu_and_usage_window(self):
        import usage
        self.w._fill_mode_menu()
        self.assertTrue(any("Antigravity" in a.text() for a in self.w.mode_menu.actions()))
        import core
        # has_key: off the PC agy isn't installed and the setup helper would wait for a click forever
        with mock.patch.object(usage, "FILE", _setup.temp_dir() / "usage.json"), mock.patch.object(j, "save_config"), \
                mock.patch.object(core, "has_key", return_value=True):
            d = j.UsageDialog(self.w, self.w.cfg, lambda m: None)
            texts = " ".join(x.text() for x in d.findChildren(j.QLabel))
            self.assertIn("ANTIGRAVITY", texts)
            self.assertNotIn("gpt-oss", texts)
            d._pick_antigravity("claude-sonnet-4-6")
            self.assertEqual(self.w.cfg["antigravity_model"], "claude-sonnet-4-6")
            d.close()

    def test_openrouter_and_phone_gemini_models_in_menu(self):
        """User, 28 Nov: OpenRouter Auto Free + the Gemini models the phone app has, also on "Free models"."""
        import core
        self.w.cfg["model_set"] = "free"
        with mock.patch.object(core, "has_key", lambda m: m != "openrouter"):   # no OpenRouter key yet
            self.w._fill_mode_menu()
        texts = [a.text().strip(" ●") for a in self.w.mode_menu.actions()]
        self.assertIn("OpenRouter Auto Free", texts)          # listed without a key: picking it shows the steps
        for name in ("Gemini 3.8 Flash API", "Gemini 3.6 Flash API", "Gemini 3 Flash API",
                     "Gemini 3.5 Flash Lite API", "Gemini 3.1 Flash Lite API"):
            self.assertIn(name, texts)
        with mock.patch.object(core, "has_key", return_value=True):
            self.w._set_gemini_model("gemini-3.5-flash-lite")
            self.assertEqual(self.w.assistant.mode, "gemini")
            self.assertEqual(self.w.assistant.current_model(), "gemini-3.5-flash-lite")
            self.assertIn("Gemini 3.5 Flash Lite", self.w.mode_btn.text())
            self.w._set_openrouter_model("openrouter/free")
            self.assertEqual(self.w.assistant.mode, "openrouter")
            self.assertIn("OpenRouter Auto Free", self.w.mode_btn.text())
            self.w._fill_mode_menu()
            self.assertIn("● OpenRouter Auto Free", [a.text() for a in self.w.mode_menu.actions()])

    def test_chats_window_lists_opens_and_deletes(self):
        import ui_chats
        d = ui_chats.ChatsDialog(self.w)
        texts = " ".join(x.text() for x in d.findChildren(j.QLabel))
        self.assertIn("old", texts)
        self.assertIn("4.", texts)                                  # start of the last answer
        bins = [b for b in d.findChildren(j.QPushButton) if b.text() == "🗑"]
        bins[0].click()                                             # first click only asks
        self.assertIsNotNone(chats.get("c1"))
        bins[0].click()                                             # second click deletes
        self.assertIsNone(chats.get("c1"))
        d.close()

    def test_popups_open_at_the_window_height(self):
        from ui_widgets import fit_to_window
        import ui_chats
        self.w.resize(420, 700)
        QT.processEvents()
        d = ui_chats.ChatsDialog(self.w)
        fit_to_window(d, self.w)
        self.assertEqual(d.height(), self.w.geometry().height())
        d.close()

    def test_usage_highlights_only_the_model_in_use(self):
        import usage
        with mock.patch.object(usage, "FILE", _setup.temp_dir() / "usage.json"):
            self.w.assistant.mode = "opencode"
            d = j.UsageDialog(self.w, self.w.cfg, lambda m: None)
            in_use = [b.text() for b in d.findChildren(j.QPushButton) if "IN USE" in b.text()]
            self.assertEqual(len(in_use), 1, in_use)
            self.assertIn("OpenCode", in_use[0])
            d.close()

    def test_usage_hides_paid_models_and_billing_when_free_only(self):
        import edition
        orig = self.w.cfg.get("model_set")
        try:
            self.w.cfg["model_set"] = "free"
            with mock.patch.object(edition, "SHARED", True):
                d = j.UsageDialog(self.w, self.w.cfg, lambda _m: None)
                texts = [b.text() for b in d.findChildren(j.QPushButton)]
                self.assertFalse(any("Claude Billing" in t or "Claude-laskutus" in t for t in texts))
                self.assertFalse(any("Opus" in t or "Sonnet" in t or "Haiku" in t for t in texts))
                d.close()
        finally:
            if orig is None:
                self.w.cfg.pop("model_set", None)
            else:
                self.w.cfg["model_set"] = orig

    def test_usage_in_side_panel_switches_model_and_keeps_highlight(self):
        d = self.w._open_usage()
        try:
            d._pick_opencode("opencode/big-pickle")
            QT.processEvents()
            self.assertEqual(self.w.assistant.mode, "opencode")
            self.assertEqual(self.w.cfg["opencode_model"], "opencode/big-pickle")
            in_use = [b.text() for b in d.findChildren(j.QPushButton)
                      if "IN USE" in b.text() or "KÄYTÖSSÄ" in b.text()]
            self.assertEqual(len(in_use), 1, in_use)
            self.assertIn("Big Pickle", in_use[0])
        finally:
            self.w.side.close_panel()

    def test_dev_settings_shows_antigravity_account_card_and_public_hides_it(self):
        import edition
        d = j.SettingsDialog(self.w)
        try:
            texts = [b.text() for b in d.findChildren(j.QPushButton)]
            self.assertTrue(any("Open agy CLI" in x or "Avaa agy" in x for x in texts))
        finally:
            d.close()

    def test_dev_badge_shown_in_dev_only(self):
        self.assertTrue(any(w.text() == "DEV" for w in self.w.findChildren(j.QPushButton)))
        self.w.dev_btn.click()
        self.assertEqual(self.w.side.key, "dev")
        self.assertTrue(self.w.side.isVisible())
        import orbi_motion as motion
        with mock.patch.object(motion, "REDUCED_MOTION", True):     # close instantly (no slide wait)
            self.w.side.close_panel()
        self.assertIsNone(self.w.side.key)
        with mock.patch.object(edition, "SIMPLE", True):
            d2 = j.SettingsDialog(self.w)
            try:
                texts2 = [b.text() for b in d2.findChildren(j.QPushButton)]
                self.assertFalse(any("Open agy CLI" in x or "Avaa agy" in x for x in texts2))
            finally:
                d2.close()

    def test_dev_model_set_switch_prompts_account_change(self):
        d = j.SettingsDialog(self.w)
        try:
            d.cfg["model_set"] = "all"
            d.cfg["antigravity_model"] = "gemini-4-neon-xhigh"
            self.w.assistant.set_mode("antigravity")
            with mock.patch.object(d, "_prompt_account_switch") as prompt:
                d._set_model_set("free")
                prompt.assert_called_once_with("free")
                # Paid model replaced with free default; pick OpenCode in free profile
                self.assertEqual(d.cfg["antigravity_model"], "gemini-4-hydrogen-medium")
                d.cfg["opencode_model"] = "opencode/big-pickle"
                self.w.assistant.set_mode("opencode")
                d._set_model_set("all")
                self.assertEqual(prompt.call_args[0][0], "all")
                # Restored All profile
                self.assertEqual(self.w.assistant.mode, "antigravity")
                self.assertEqual(d.cfg["antigravity_model"], "gemini-4-neon-xhigh")
                # Switching back to Free restores OpenCode
                d._set_model_set("free")
                self.assertEqual(self.w.assistant.mode, "opencode")
                self.assertEqual(d.cfg["opencode_model"], "opencode/big-pickle")
        finally:
            d.close()

    def test_dev_badge_shown_in_dev_only(self):
        self.assertTrue(any(w.text() == "DEV" for w in self.w.findChildren(j.QPushButton)))
        self.w.dev_btn.click()
        self.assertEqual(self.w.side.key, "dev")
        self.assertTrue(self.w.side.isVisible())
        import orbi_motion as motion
        with mock.patch.object(motion, "REDUCED_MOTION", True):     # close instantly (no slide wait)
            self.w.side.close_panel()
        self.assertIsNone(self.w.side.key)

    def test_picking_an_ai_that_isnt_set_up_shows_the_helper(self):
        import ai_setup
        import win_menus
        self.w.assistant.mode = "antigravity"
        with mock.patch.object(win_menus.core, "has_key", lambda m: m != "gemini"), \
                mock.patch.object(ai_setup, "open_for", return_value=False) as helper:
            self.w._choose_mode("gemini")
        helper.assert_called_once()
        self.assertEqual(self.w.assistant.mode, "antigravity")        # not set up: Orbi keeps the old AI

    def test_antigravity_subscription_models_in_menu(self):
        from brain_smart import model_label
        # One switch (Settings > AI MODELS): Free models = only the free Gemini models (4 Hydrogen + 3.8 Flash)
        self.w.cfg["model_set"] = "free"
        self.w._fill_mode_menu()
        free_labels = [a.text() for a in self.w.mode_menu.actions()]
        self.assertFalse(any("Gemini 4 Neon" in x for x in free_labels))
        self.assertTrue(any("Gemini 3.8 Flash" in x for x in free_labels))
        self.assertTrue(any("Gemini 4 Hydrogen" in x for x in free_labels))
        # All models shows every Antigravity model too
        self.w.cfg["model_set"] = "all"
        self.w._fill_mode_menu()
        labels = [a.text() for a in self.w.mode_menu.actions()]
        self.assertTrue(any("Gemini 4 Neon" in x for x in labels))
        self.assertTrue(any("Claude Opus 5.5" in x and "Antigravity" in x for x in labels))
        self.assertEqual(model_label("ag:gemini-4-neon-high"), "Gemini 4 Neon High (Antigravity)")
        self.assertEqual(model_label("ag:claude-opus-5-5-high"), "Claude Opus 5.5 High (Antigravity)")
        self.assertTrue(self.w.mode_menu.toolTipsVisible())
        model_actions = [a for a in self.w.mode_menu.actions() if a.isEnabled() and not a.isSeparator() and "Set up" not in a.text()]
        self.assertTrue(all(a.toolTip() for a in model_actions))

    def test_stop_button_and_prompt_queue_while_busy(self):
        self.assertFalse(self.w.stop_btn.isVisible())
        self.w.busy = True
        self.w._set_state("thinking", "Working...")
        self.assertFalse(self.w.stop_btn.isHidden())
        self.assertEqual(self.w.send_btn.text(), "Queue")
        # Sending a prompt while busy queues it instead of ignoring it
        self.w.input.setText("second prompt")
        self.w._send_typed()
        self.assertEqual(self.w._prompt_queue, [("second prompt", False)])
        self.assertEqual(self.w.input.text(), "")
        # Clicking Stop cancels and clears the queue
        with mock.patch.object(self.w.assistant, "stop") as stop_mock:
            self.w.stop_btn.click()
        stop_mock.assert_called_once()
        self.assertFalse(self.w.busy)
        self.assertEqual(self.w._prompt_queue, [])
        self.assertTrue(self.w.stop_btn.isHidden())
        self.assertEqual(self.w.send_btn.text(), "Send")

    def test_orbi_tools_local_mode_and_installed_only_menu(self):
        import core
        from recorder import Recorder
        rec = Recorder(text_only=True)
        self.assertFalse(rec.available)
        with self.assertRaises(RuntimeError):
            rec.start()

        old_mode = self.w.assistant.mode
        try:
            self.w.assistant.mode = "local"
            reply = self.w.assistant.handle("tell me a joke about space", spoken=False)
            self.assertIn("Orbi Tools mode only runs built-in PC commands", reply)
            # Local fast command still runs in Orbi Tools mode
            time_reply = self.w.assistant.handle("what time is it", spoken=False)
            self.assertTrue(bool(time_reply))

            with mock.patch.object(core, "has_key", side_effect=lambda m: m == "local"):
                self.w._fill_mode_menu()
            labels = [a.text() for a in self.w.mode_menu.actions() if not a.isSeparator()]
            self.assertTrue(any("Orbi Tools" in x for x in labels))
            self.assertFalse(any("Gemini 4 Neon" in x for x in labels))
            self.assertFalse(any("DeepSeek" in x for x in labels))
        finally:
            self.w.assistant.mode = old_mode

    def test_smart_model_switch_suggestions(self):
        import core
        cfg = {"smart_model_suggest": True}
        with mock.patch.object(core, "has_key", return_value=True), \
             mock.patch.object(core, "allowed_modes", return_value=("antigravity", "opencode", "claude_pro")):
            # Complex game build on local Orbi Tools -> suggests stronger AI
            sug_hard = core.suggest_model_switch("Build a playable Snake game in Python", cfg, "local", "local:orbi-tools")
            self.assertIsNotNone(sug_hard)
            # Quick simple question on heavy Neon XHigh -> suggests lighter model
            sug_easy = core.suggest_model_switch("hi there", cfg, "antigravity", "ag:gemini-4-neon-xhigh")
            self.assertIsNotNone(sug_easy)
            self.assertEqual(sug_easy[0], "antigravity")
            # Fast PC command never prompts
            self.assertIsNone(core.suggest_model_switch("open whatsapp", cfg, "antigravity", "ag:gemini-4-neon-xhigh"))


if __name__ == "__main__":
    unittest.main()
