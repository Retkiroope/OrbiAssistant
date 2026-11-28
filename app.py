"""Orbi window: animated orb, chat log, typing box and hold-to-talk key.

Split 24 Nov so Claude reads only the part it needs:
  app.py        OrbiWindow (__init__, _build) + run()
  win_menus.py  header buttons, menus, chats, settings actions, window events
  win_talk.py   state, talk key, recording, drafts, sending, answers, speech
  ui_widgets.py keys, Orb, Chat, ChatInput     ui_popup.py  VoicePopup
  ui_settings.py Settings page, key dialog, Confirm, word fixes     ui_usage.py usage window
"""
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetrics, QIcon
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

import skills
import usage
import chats
import edition
from lang import t
from core import Assistant, load_config, save_config  # noqa: F401 (tests patch app.save_config)
from recorder import Recorder
from voice import Voice
import theme
from theme import STYLE, font, app_badge, dark_title_bar

from ui_widgets import Chat, ChatInput, TOOL_STATUS, ActivityDrawer
from ui_orb import Orb  # ORBI_VISUAL_UPGRADE
from ui_popup import VoicePopup, TimerPopup
# Old names still importable from app (tests and other code use app.X):
from ui_settings import KeyDialog, SettingsDialog, Confirm, WordFixesDialog  # noqa: F401,E402
from ui_usage import UsageDialog, UsageBar, eur, tokens, reset_text  # noqa: F401,E402
from win_menus import MenusMixin  # noqa: E402
from win_talk import TalkMixin  # noqa: E402


HERE = Path(__file__).parent


# ---------------------------------------------------------------- bridge from worker threads to the UI
class Bridge(QObject):
    state = Signal(str, str)        # state, status text
    step_event = Signal(dict)       # live step event dict: {type, desc, cmd, duration, ...}
    chat = Signal(str, str)         # role, text
    answer = Signal(str, str)       # AI answer text, model id that wrote it
    popup_answer = Signal(str, str) # local/tool answer text + label for the minimized VoicePopup
    draft = Signal(str)             # recognised speech -> text box for checking before sending
    confirm = Signal(str, object)   # question, holder dict
    pick_folder = Signal(str, object)   # title, holder dict (Claude Pro asks for a project's folder)
    usage = Signal()
    refresh = Signal()              # redraw header buttons (mode / language / key)
    next_queued = Signal()          # start the next queued prompt after a turn finishes
    phone_prompt = Signal(str)      # prompt sent from the Android Phone PWA
    phone_stop = Signal()
    phone_new_chat = Signal()
    quit = Signal()
    wake = Signal()                 # wake word "Orbi" heard (wake_word.py thread -> UI)
    ui_action = Signal(str)         # instant local UI commands ("settings", "chats", "usage", ...)
    timer_event = Signal(str, str)  # timer start / done / update (skills.py thread -> TimerPopup)


# ---------------------------------------------------------------- main window
class OrbiWindow(MenusMixin, TalkMixin, QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.bridge = Bridge()
        self.bridge.state.connect(self._set_state)
        self.bridge.chat.connect(lambda role, text: self.chat.add(role, text))
        self.bridge.answer.connect(lambda text, model: self.chat.add("jarvis", text, model))
        self.bridge.draft.connect(self._show_draft)
        self.speech_draft = False       # True while the text box holds recognised speech
        self.heard_base = None          # what the recognizer wrote (before your fixes), to learn your word fixes
        self.heard_auto = []            # [(heard, right)] fixes Orbi made itself in this draft
        self.heard_alts = {}            # heard word -> Google's other guesses
        self.bridge.confirm.connect(self._ask_confirm)
        self.bridge.pick_folder.connect(self._pick_folder_ui)
        import brain_claude_pro
        brain_claude_pro.pick_folder = self._pick_folder_from_worker
        self.bridge.usage.connect(self.refresh_usage)
        self.bridge.refresh.connect(self._refresh_mode)
        self.bridge.next_queued.connect(self._run_next_queued)
        self.bridge.phone_prompt.connect(self._on_phone_prompt)
        self.bridge.phone_stop.connect(self._cancel_task)
        self.bridge.phone_new_chat.connect(self._new_chat)
        self.bridge.quit.connect(QApplication.quit)
        self.bridge.wake.connect(self._on_wake)
        self.bridge.ui_action.connect(self._handle_ui_action)

        if self.cfg.get("pause_key"):    # open key (default Pause) opens Orbi: make sure its helper runs (user, 24 Nov)
            try:
                import pause_key
                pause_key.start()
            except Exception:
                pass

        self.popup = VoicePopup(self._popup_send, self._popup_cancel, self._popup_open, on_timeout=self._popup_timeout)
        self.timer_popup = TimerPopup()
        self.bridge.timer_event.connect(self.timer_popup.on_event)
        skills.on_timer_event = self.bridge.timer_event.emit
        self.bridge.answer.connect(self._show_popup_answer)
        self.bridge.popup_answer.connect(self._show_popup_answer)
        self.assistant = Assistant(self.cfg)
        text_only = bool(self.cfg.get("text_only", False))
        self.recorder = Recorder(self.cfg.get("microphone", ""), text_only=text_only, lazy=True)
        if text_only or not getattr(self.recorder, "available", True):
            text_only = True
        self.voice = Voice(self.cfg, muted=text_only or bool(self.cfg.get("voice_muted", False)))
        skills.say = self._say_from_skill
        # _confirm_from_worker returns (allowed, add_to_trusted): a plain yes/no must use [0] (a tuple is always
        # true, so before 25 Nov a "No" to e.g. "shut down the computer?" still went ahead)
        skills.confirm = lambda question: bool(self._confirm_from_worker(question)[0])
        import folder_access
        folder_access.ask = lambda question, folder: self._confirm_from_worker(question, folder=folder)

        self.state = "idle"
        self.busy = False
        self._prompt_queue = []         # [(text, spoken)] queued while Orbi is busy
        self._cancelled_turn = False    # True right after Stop was pressed so worker doesn't show an error
        self.talk_vk = int(self.cfg.get("talk_key", 0xA3))
        self.key_was_down = False
        self.capturing = False
        self.capture_snapshot = set()
        self.mouse_talking = False
        self.wake = None                # wake_word.WakeListener while the wake word is on
        self.wake_talking = None        # EndOfSpeech while recording a command after "Orbi"
        self._wake_cmd = False
        self.remote = None              # remote_server.RemoteServer (personal Beta feature)

        self.setObjectName("mainWindow")
        self.setWindowTitle("Orbi")
        icon = HERE / "icon.ico"
        if icon.exists():
            self.setWindowIcon(QIcon(str(icon)))
        try:
            import orbi_motion as _orbi_motion
            _orbi_motion.configure_from_cfg(self.cfg)
        except Exception:
            pass
        self.setStyleSheet(STYLE)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(self.cfg.get("always_on_top", False)))
        self._build()
        self.resize(470, 760)
        dark_title_bar(self)

        self.key_timer = QTimer(self, timeout=self._poll_keys)
        self.key_timer.start(20)
        self.clock_timer = QTimer(self, timeout=self._tick_clock)
        self.clock_timer.start(1000)
        self._tick_clock()
        self._refresh_mode()                            # also refreshes the usage chip
        self._set_state("idle", "")
        if self.cfg.get("reopen_last_chat", True):      # carry on where you left off (user's wish, 24 Nov)
            last = chats.recent(1)
            if last:
                self._open_chat(last[0]["id"], at_start=True)
        self._startup_pending = {"keys"}
        if self.cfg.get("text_only") or not getattr(self.recorder, "available", True):
            self.chat.add("note", t("Text-only mode (voice/speech disabled).", "Vain tekstitila (puhe ja ääni pois käytöstä)."))
        else:
            self._startup_pending.add("mic")
            QTimer.singleShot(40, self._init_recorder_after_open)
        self._turn_used_orbi_tools = False
        def _on_tool(name):
            if name in skills.TOOLS:
                self._turn_used_orbi_tools = True
            self.bridge.state.emit(
                "thinking", t(*TOOL_STATUS[name]) if name in TOOL_STATUS else t("Working...", "Työskentelen..."))
        self.assistant.on_tool = _on_tool
        self.assistant.on_usage = self.bridge.usage.emit
        self.assistant.on_warn = lambda text: self.bridge.chat.emit("warn", "⚠ " + text)   # watch.py (user, 24 Nov)
        self.assistant.on_step = lambda text: self.bridge.state.emit("thinking", text)    # steps.py: the real step
        self.assistant.on_step_event = self.bridge.step_event.emit
        self.assistant.on_confirm = self._confirm_from_worker
        self.assistant.on_ui_action = self.bridge.ui_action.emit
        def _on_step_event(ev):
            self.activity_drawer.handle_event(ev)
            if self.popup.isVisible():
                QTimer.singleShot(0, self.popup._regrow_any)
        self.bridge.step_event.connect(_on_step_event)
        self.activity_drawer.mirrors.append(self.popup.steps)            # Live Steps in the minimized popup too
        self.key_status = {}            # mode -> (ok, text), from the free key check
        # free check of the AI Orbi starts with only; another one is checked when you pick it
        threading.Thread(target=self._check_keys, args=((self.assistant.mode,),), daemon=True).start()
        import os as _os
        if self.cfg.get("wake_word") and _os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self._startup_pending.add("wake")
            QTimer.singleShot(60, self._start_wake_at_startup)    # load openwakeword/onnxruntime in WakeListener thread after show
        if not edition.SIMPLE and self.cfg.get("remote_enabled", False) and _os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QTimer.singleShot(70, self._start_remote)
        QTimer.singleShot(4000, lambda: self.orb.set_loaded(True))   # fallback: glow even if a check hangs
        # no spoken greeting: the app only says what the AI answers

    def _mark_startup_done(self, part: str):
        pending = getattr(self, "_startup_pending", None)
        if pending is not None:
            pending.discard(part)
            if not pending:
                self.orb.set_loaded(True)

    def _start_wake_at_startup(self):
        try:
            self._start_wake()
        finally:
            self._mark_startup_done("wake")

    def _init_recorder_after_open(self):
        try:
            self.recorder.ensure_ready()
            if getattr(self.recorder, "available", False):
                self.chat.add("note", t("Microphone: ", "Mikrofoni: ") + self.recorder.name)
            else:
                self.chat.add("note", t("Text-only mode (voice/speech disabled).", "Vain tekstitila (puhe ja ääni pois käytöstä)."))
        finally:
            self._mark_startup_done("mic")

    # ------------------------------------------------------------ layout
    def _build(self):
        # main column (orb, chat, input) on the left; side panel (Settings, Chats, Live Steps...) on the right
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        from ui_side_panel import SidePanel
        self.left_side = SidePanel(self, side="left")
        outer.addWidget(self.left_side)
        self.main_col = QWidget()
        outer.addWidget(self.main_col, 1)
        self.side = SidePanel(self)
        outer.addWidget(self.side)
        root = QVBoxLayout(self.main_col)
        modern = theme.modern()
        root.setContentsMargins(16, 12, 16, 16) if modern else root.setContentsMargins(14, 10, 14, 14)
        root.setSpacing(10 if modern else 8)

        # header: badge + title on the left, model + usage + unified toolbar pill + clock on the right
        head = QHBoxLayout()
        head.setSpacing(6)
        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("icon")
        self.lang_btn.setCursor(Qt.PointingHandCursor)
        self.lang_btn.clicked.connect(self._toggle_language)
        self.mode_btn = QPushButton()
        self.mode_btn.setObjectName("modelBtn")
        self.mode_btn.setCursor(Qt.PointingHandCursor)
        self.mode_menu = QMenu(self)
        self.mode_btn.setMenu(self.mode_menu)
        self.mode_menu.aboutToShow.connect(self._fill_mode_menu)
        self.usage_btn = QPushButton()            # today's cost: looks like a chip, click = totals
        self.usage_btn.setObjectName("costChip")
        self.usage_btn.setCursor(Qt.PointingHandCursor)
        self.usage_btn.clicked.connect(self._open_usage)
        self.home_btn = QPushButton()             # smart home controls (IKEA lights)
        self.home_btn.setCursor(Qt.PointingHandCursor)
        self.home_btn.clicked.connect(self._open_home)
        self.key_btn = QPushButton()              # talk key, shown as a subtle keycap inside the toolbar
        self.key_btn.setObjectName("talkKey")
        self.key_btn.setCursor(Qt.PointingHandCursor)
        self.key_btn.clicked.connect(self._start_capture)
        self.pin_btn = QPushButton()
        self.pin_btn.setCursor(Qt.PointingHandCursor)
        self.pin_btn.clicked.connect(self._toggle_pin)
        self.mute_btn = QPushButton()                 # mute Orbi's spoken replies
        self.mute_btn.setCursor(Qt.PointingHandCursor)
        self.mute_btn.clicked.connect(self._toggle_mute)
        try:                                           # ⚙ = Settings page (was a ⋮ menu, user 24 Nov)
            from theme import icon_button
            self.more_btn = icon_button("settings", size=24)
        except Exception:                               # older shared/ui_theme.py without icon_button
            self.more_btn = QPushButton("⚙")
            self.more_btn.setObjectName("icon")
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.clicked.connect(self._open_settings)
        self.clock = QLabel("--:--")
        self.clock.setObjectName("clockLabel" if modern else "title")
        if modern:
            try:
                head.addWidget(app_badge("orbi", 18))
            except Exception:
                pass
        title = QLabel("ORBI")
        title.setObjectName("title")
        head.addWidget(title)
        if not edition.SIMPLE:
            import theme as _theme
            self.dev_btn = QPushButton("DEV")
            self.dev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.dev_btn.setToolTip(t("Open Dev Settings", "Avaa kehitysasetukset"))
            self.dev_btn.setStyleSheet(
                f"QPushButton {{ color: {_theme.LIME}; background: rgba(182, 255, 0, 0.12); border: 1px solid rgba(182, 255, 0, 0.35); "
                "border-radius: 6px; padding: 1px 7px; font-size: 10px; font-weight: 800; letter-spacing: 0.8px; }"
                f"QPushButton:hover {{ background: rgba(182, 255, 0, 0.24); border-color: {_theme.LIME}; }}"
            )
            self.dev_btn.clicked.connect(self._open_dev_panel)
            head.addWidget(self.dev_btn)
        head.addStretch()
        head.addWidget(self.mode_btn)
        head.addWidget(self.usage_btn)
        self.timer_pill = QPushButton()
        self.timer_pill.setCursor(Qt.PointingHandCursor)
        self.timer_pill.setToolTip(t("Click to show floating timer popup", "Klikkaa näyttääksesi ajastimen"))
        self.timer_pill.setStyleSheet(
            "QPushButton { color: #b6ff00; background: rgba(182, 255, 0, 0.10); border: 1px solid rgba(182, 255, 0, 0.35); "
            "border-radius: 10px; padding: 3px 9px; font-size: 12px; font-weight: 700; }"
            "QPushButton:hover { background: rgba(182, 255, 0, 0.20); }"
        )
        self.timer_pill.clicked.connect(lambda: self.timer_popup.on_event("start", ""))
        self.timer_pill.hide()
        head.addWidget(self.timer_pill)
        toolbar = QFrame()
        toolbar.setObjectName("topBarGroup")
        tlay = QHBoxLayout(toolbar)
        tlay.setContentsMargins(3, 2, 3, 2)
        tlay.setSpacing(2)
        for w in (self.home_btn, self.key_btn, self.mute_btn, self.pin_btn, self.lang_btn, self.more_btn):
            tlay.addWidget(w)
        head.addWidget(toolbar)
        head.addSpacing(2)
        head.addWidget(self.clock)
        _top_bar = QFrame()  # ORBI_VISUAL_UPGRADE_V4: Studio Cockpit Header
        _top_bar.setObjectName('studioTopBar')
        _top_bar.setLayout(head)
        head.setContentsMargins(10, 6, 10, 6)
        root.addWidget(_top_bar)

        # ORBI_VISUAL_UPGRADE_V2: Compact Horizontal Hero Orb Strip (+170px chat room)
        hero = QFrame()
        hero.setObjectName("heroStrip")
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(14, 10, 14, 10)
        hero_lay.setSpacing(14)

        self.orb = Orb(lambda: self.recorder.level, self._mouse_press, self._mouse_release)
        self.orb.setFixedSize(98, 98)
        hero_lay.addWidget(self.orb, 0, Qt.AlignVCenter)

        hero_text = QVBoxLayout()
        hero_text.setContentsMargins(0, 0, 0, 0)
        hero_text.setSpacing(3)
        self.big = QLabel("Ready")
        self.big.setObjectName("heroTitle")
        self.big.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.big.setFont(font(19, 800))
        self.sub = QLabel("")
        self.sub.setObjectName("heroSub")
        self.sub.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.sub.setFont(font(11, 500))
        self.sub.setWordWrap(True)
        self.wake_lbl = QPushButton("")
        self.wake_lbl.setObjectName("heroWakeBtn")
        self.wake_lbl.setFlat(True)
        self.wake_lbl.setCursor(Qt.PointingHandCursor)
        self.wake_lbl.setFont(font(10, 700))
        self.wake_lbl.clicked.connect(lambda: self._set_wake_word(not bool(self.cfg.get("wake_word", False))))
        self.wake_lbl.setVisible(False)
        hero_text.addWidget(self.big)
        hero_text.addWidget(self.sub)
        hero_text.addWidget(self.wake_lbl, 0, Qt.AlignLeft)
        hero_lay.addLayout(hero_text, 1)

        self._compact_orb_btn = QPushButton("Compact")
        self._compact_orb_btn.setObjectName("compactOrbBtn")
        self._compact_orb_btn.setCursor(Qt.PointingHandCursor)
        self._orb_is_compact = False
        def _toggle_compact_orb():
            self._orb_is_compact = not self._orb_is_compact
            sz = 54 if self._orb_is_compact else 98
            self.orb.setFixedSize(sz, sz)
            self.sub.setVisible(not self._orb_is_compact)
            self._compact_orb_btn.setText("Expand" if self._orb_is_compact else "Compact")
        self._compact_orb_btn.clicked.connect(_toggle_compact_orb)
        hero_lay.addWidget(self._compact_orb_btn, 0, Qt.AlignTop)
        root.addWidget(hero)

        # Live Activity Steps Drawer (collapsible real-time events)
        self.activity_drawer = ActivityDrawer()
        self.activity_drawer.on_open_steps = self._open_steps      # pop-out button: steps in the side panel
        root.addWidget(self.activity_drawer)
        try:  # ORBI_VISUAL_UPGRADE: Quick PC Commands & Timers Bar
            import re as _re
            from ui_quick_bar import QuickCommandsBar
            self.quick_bar = QuickCommandsBar(self.cfg)

            def _orbi_quick_cmd(cmd: str):
                m_t = _re.search(r"\btimer\s+(\d+)\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|h|hr|hour|hours)?\b", cmd, _re.I)
                if m_t:
                    val = int(m_t.group(1))
                    unit = (m_t.group(2) or "m").lower()
                    secs = val * 3600 if unit.startswith("h") else (val if unit.startswith("s") else val * 60)
                    lbl = f"{val}{'h' if unit.startswith('h') else ('s' if unit.startswith('s') else 'm')} timer"
                    self.quick_bar.add_timer(lbl, secs)
                if hasattr(self, '_start_prompt') and not getattr(self, 'busy', False):
                    self._start_prompt(cmd, False)

            self.quick_bar.command_triggered.connect(_orbi_quick_cmd)
            root.addWidget(self.quick_bar)
        except Exception as _qe:
            print(f'  (quick bar skipped: {_qe})')

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(4, 4, 4, 4)
        self.chat = Chat()
        self.chat.log = chats.ChatLog()
        cl.addWidget(self.chat)
        root.addWidget(card, 1)

        row = QHBoxLayout()
        self.chats_btn = QPushButton()          # old chats: opens the Chats window (ui_chats.py)
        self.chats_btn.setCursor(Qt.PointingHandCursor)
        self.chats_btn.clicked.connect(self._open_chats)
        self.new_btn = QPushButton()
        self.new_btn.setCursor(Qt.PointingHandCursor)
        self.new_btn.clicked.connect(self._new_chat)
        self.input = ChatInput(self._send_typed)
        self.input.textChanged.connect(self._input_changed)
        self.input.suggest = self._suggest_word
        self.popup.edit.suggest = self._suggest_word   # word suggestions in the minimized popup too (Orbi, 24 Nov)
        self.send_btn = send = QPushButton()
        send.setObjectName("primary")
        send.setCursor(Qt.PointingHandCursor)
        send.clicked.connect(self._send_typed)
        self.stop_btn = stop = QPushButton()
        stop.setCursor(Qt.PointingHandCursor)
        stop.setStyleSheet(
            "QPushButton { background: #2a1518; color: #ff6b6b; border: 1px solid #ff6b6b; "
            f"border-radius: {12 if modern else 6}px; padding: 0 12px; font-weight: 700; }} "
            "QPushButton:hover { background: #3d1d22; }"
        )
        stop.clicked.connect(self._cancel_task)
        stop.setVisible(False)
        one_line = int(QFontMetrics(self.input.font()).lineSpacing() + 26)   # same height as a 1-line input
        for b in (self.chats_btn, self.new_btn, send, stop):
            b.setFixedHeight(one_line)
        row.addWidget(self.chats_btn, 0, Qt.AlignBottom)
        row.addWidget(self.new_btn, 0, Qt.AlignBottom)
        row.addWidget(self.input, 1)
        row.addWidget(send, 0, Qt.AlignBottom)
        row.addWidget(stop, 0, Qt.AlignBottom)
        row.setContentsMargins(8, 7, 8, 7)
        row.setSpacing(7)
        _dock = QFrame()  # ORBI_VISUAL_UPGRADE_V4: Composer Dock
        _dock.setObjectName('composerDock')
        _dock.setLayout(row)
        root.addWidget(_dock)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.busy:
            self._cancel_task()
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self.side.isVisible() or getattr(self, "left_side", None) and self.left_side.isVisible()):
            if self.side.isVisible():
                self.side.close_panel()
            if getattr(self, "left_side", None) and self.left_side.isVisible():
                self.left_side.close_panel()
            event.accept()
            return
        super().keyPressEvent(event)

    def _handle_ui_action(self, action: str):
        """Instant local UI shortcuts triggered from fast_commands.py."""
        if action == "settings":
            self._open_settings()
        elif action == "chats":
            self._open_chats()
        elif action == "usage":
            self._open_usage()
        elif action == "home":
            self._open_home()
        elif action == "mute_voice" and not bool(self.cfg.get("voice_muted", False)):
            self._toggle_mute()
        elif action == "unmute_voice" and bool(self.cfg.get("voice_muted", False)):
            self._toggle_mute()
        elif action == "pin" and not bool(self.cfg.get("always_on_top", False)):
            self._toggle_pin()
        elif action == "unpin" and bool(self.cfg.get("always_on_top", False)):
            self._toggle_pin()

    def _remote_state(self) -> dict:
        from brain_smart import model_label
        cid = getattr(getattr(self.chat, "log", None), "id", None)
        cur = chats.get(cid) if cid else None
        raw_msgs = (cur or {}).get("msgs", [])[-40:]
        msgs = [{"role": m.get("role", "note"), "text": m.get("text", ""),
                 "model": model_label(m["model"]) if m.get("model") else ""}
                for m in raw_msgs]
        steps = [{"desc": s.get("desc", ""), "status": s.get("status", "running")}
                 for s in (self.activity_drawer.steps if hasattr(self, "activity_drawer") else [])]
        return {"busy": bool(self.busy), "model_label": model_label(self.assistant.current_model()),
                "messages": msgs, "steps": steps}

    def _start_remote(self) -> str:
        if edition.SIMPLE:
            return ""
        import remote_server
        remote_server.ensure_pin(self.cfg)
        save_config(self.cfg)
        if self.remote is None:
            self.remote = remote_server.RemoteServer(
                get_state=self._remote_state,
                on_send=lambda txt: self.bridge.phone_prompt.emit(txt),
                on_stop=lambda: self.bridge.phone_stop.emit(),
                on_new_chat=lambda: self.bridge.phone_new_chat.emit(),
                pin_fn=lambda: str(self.cfg.get("remote_pin") or ""),
                port=int(self.cfg.get("remote_port", remote_server.DEFAULT_PORT)),
            )
        return self.remote.start()

    def _stop_remote(self):
        if self.remote is not None:
            self.remote.stop()
            self.remote = None

    def _set_remote(self, on: bool) -> str:
        if edition.SIMPLE:
            return ""
        self.cfg["remote_enabled"] = bool(on)
        url = ""
        if on:
            url = self._start_remote()
        else:
            self._stop_remote()
        save_config(self.cfg)
        return url

    def closeEvent(self, event):
        self._stop_wake()
        self._stop_remote()
        if hasattr(self, "assistant"):
            self.assistant.shutdown()
        super().closeEvent(event)


JarvisWindow = OrbiWindow      # old name (before the 28 Nov rename), kept one release for other code


def run():
    import sys
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from PySide6.QtWidgets import QSplashScreen

    app = QApplication(sys.argv)
    minimized = "--minimized" in sys.argv or bool(load_config().get("start_minimized", False))

    splash = None
    if not minimized:
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QPen
        pm = QPixmap(300, 160)
        pm.fill(QColor("#0F1115"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#222734"))
        p.drawRoundedRect(1, 1, 298, 158, 14, 14)
        # Signature lime + cyan mini Orbi ring emblem
        c_pt = QPointF(150.0, 56.0)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#A3E635"), 5.5, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(c_pt, 20.0, 20.0)
        p.setPen(QPen(QColor("#22AFC4"), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(c_pt, 14.0, 14.0)
        p.setPen(QColor("#F1F3F5"))
        f = p.font()
        f.setPointSize(14)
        f.setBold(True)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 2.0)
        p.setFont(f)
        p.drawText(0, 92, 300, 26, Qt.AlignCenter, "ORBI")
        p.setPen(QColor("#959BA6"))
        f.setPointSize(9)
        f.setBold(False)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 0.0)
        p.setFont(f)
        p.drawText(0, 120, 300, 22, Qt.AlignCenter, t("Starting...", "Käynnistetään..."))
        p.end()
        splash = QSplashScreen(pm, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        splash.show()
        app.processEvents()

    w = OrbiWindow()
    if splash:
        splash.finish(w)

    if minimized:      # started minimized: wait on taskbar and open the compact popup showing the active model
        w.showMinimized()
        w._show_popup_ready()
    else:
        w.show()
    sys.exit(app.exec())
