"""ui_popup_upgrade.py — Tactile Nocturne Android AssistOverlay-inspired visual upgrade for VoicePopup & TimerPopup.
Auto-wired into ui_popup.py; preserves focus-safe WA_ShowWithoutActivating, HWND_TOPMOST, and upward regrow behavior.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

import orbi_combos
import orbi_motion as motion
import theme
from lang import t
from ui_orb import Orb


def _split_brand_and_model(raw: str) -> tuple[str, str]:
    txt = str(raw or "ORBI").replace("·", "·").strip()
    if "·" in txt:
        left, right = txt.split("·", 1)
        return left.strip() or "ORBI", right.strip()
    return txt or "ORBI", ""


def _border_rgba_for_color(color: str) -> str:
    low = (color or "").lower()
    if low in ("#ffb020", "#f59e0b"):
        return "rgba(255, 176, 32, 0.55)"
    if low in ("#38bdf8", "#60a5fa"):
        return "rgba(56, 189, 248, 0.55)"
    if low in ("#ff5a6e", "#ef4444"):
        return "rgba(255, 90, 110, 0.60)"
    return "rgba(184, 255, 0, 0.48)"


def _orb_state_for_color(color: str, fallback: str = "thinking") -> str:
    low = (color or "").lower()
    if low in ("#b8ff00", "#b6ff00", "#a3e635"):
        return "listening"
    if low in ("#38bdf8", "#60a5fa"):
        return "speaking"
    if low in ("#ff5a6e", "#ef4444"):
        return "error"
    if low in ("#ffb020", "#f59e0b"):
        return "thinking"
    return fallback


def install_popup_visual_upgrade(voice_popup_cls, timer_popup_cls) -> None:
    """Upgrade VoicePopup & TimerPopup in place with live 28px Orb, state-tinted border,
    quick command chips in Ready mode, scrollable rich Markdown answer box, & smooth fade-in.
    """
    if getattr(voice_popup_cls, "_orbi_v3_installed", False):
        return
    voice_popup_cls._orbi_v3_installed = True

    orig_init = voice_popup_cls.__init__
    orig_ready = voice_popup_cls.show_ready
    orig_draft = voice_popup_cls.show_draft
    orig_status = voice_popup_cls.show_status
    orig_answer = voice_popup_cls.show_answer
    orig_done_speaking = voice_popup_cls.done_speaking

    def _set_card_state(self, accent_color: str, orb_state: str = "idle") -> None:
        orb = getattr(self, "_orb", None)
        if orb is not None:
            orb.set_state(orb_state)
        bar = getattr(self, "_accent_bar", None)
        if bar is not None:
            bar.setStyleSheet(f"background: {accent_color}; border-radius: 2px;")
        border_col = _border_rgba_for_color(accent_color)
        self._card.setStyleSheet(
            f"QFrame#popupCard {{ background: #12141A; border: 1.5px solid {border_col}; border-radius: 20px; }}"
            "QFrame#popupCard QLabel { background: transparent; border: none; }"
        )

    def _sync_header(self) -> None:
        brand, model = _split_brand_and_model(self.title.text())
        self.title.setText(brand)
        chip = getattr(self, "_model_chip", None)
        if chip is not None:
            if model:
                chip.setText(model)
                chip.show()
            else:
                chip.hide()

    def _rebuild_popup_quick_chips(self) -> None:
        row = getattr(self, "_quick_row", None)
        lay = getattr(self, "_quick_lay", None)
        if row is None or lay is None:
            return
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        on_quick = getattr(self, "_on_quick_cmd", None)
        if on_quick is None:
            row.hide()
            return
        cfg = getattr(self, "_cfg", None) or {}
        items = orbi_combos.ranked_quick_items(cfg, orbi_combos.load_quick_items(cfg))[:5]
        if not items:
            row.hide()
            return
        for it in items:
            ico = (it.get("icon") or "").strip()
            lbl = (it.get("label") or "").strip()
            cmd = (it.get("cmd") or it.get("command") or "").strip()
            if not cmd:
                continue
            b = QPushButton(f"{ico} {lbl}".strip() if ico else lbl)
            b.setObjectName("popupQuickChipAccent" if it.get("accent") == "lime" else "popupQuickChip")
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(cmd)
            b.clicked.connect(lambda _=False, c=cmd, fn=on_quick: fn(c))
            lay.addWidget(b)
        lay.addStretch()

    def _sync_answer_scroll(self, visible: bool) -> None:
        sc = getattr(self, "_answer_scroll", None)
        if sc is None:
            return
        if not visible:
            sc.hide()
            return
        # Measure rendered rich text height so short answers stay compact and long answers scroll cleanly
        self.answer.adjustSize()
        natural_h = max(34, self.answer.sizeHint().height() + 14)
        sc.setFixedHeight(min(260, natural_h))
        sc.show()
        sc.verticalScrollBar().setValue(0)

    def upgraded_init(self, on_send, on_cancel, on_open, on_timeout=None, on_quick_cmd=None, cfg=None):
        orig_init(self, on_send, on_cancel, on_open, on_timeout=on_timeout, on_quick_cmd=on_quick_cmd, cfg=cfg)
        if not theme.modern():
            return

        self.setFixedWidth(500)
        self.setStyleSheet(theme.STYLE)
        self._last_answer_raw = ""

        v = self._card.layout()
        if v is not None:
            v.setContentsMargins(16, 10, 16, 14)
            v.setSpacing(9)

            # Subtle 3px glowing state bar across top edge
            accent = QFrame()
            accent.setObjectName("popupAccentBar")
            accent.setFixedHeight(3)
            self._accent_bar = accent
            v.insertWidget(0, accent)

            # Upgrade header row: live 28px reactive Orb + brand + model pill + Copy + Open Full + ✕
            head_item = v.itemAt(1)
            if head_item is not None and head_item.layout() is not None:
                hl = head_item.layout()
                hl.setSpacing(8)
                # Replace static badge widget (index 0) with live animated 28px Orb
                old_badge = hl.itemAt(0).widget() if hl.count() > 0 else None
                self._orb = Orb(interactive=False)
                self._orb.setFixedSize(28, 28)
                self._orb.set_loaded(True)
                if old_badge is not None:
                    hl.removeWidget(old_badge)
                    old_badge.hide()
                    old_badge.deleteLater()
                hl.insertWidget(0, self._orb, 0, Qt.AlignVCenter)

                self.title.setObjectName("popupBrand")
                self._model_chip = QLabel("")
                self._model_chip.setObjectName("popupModelChip")
                self._model_chip.hide()
                hl.insertWidget(2, self._model_chip, 0, Qt.AlignVCenter)

                self._copy_ans_btn = QPushButton(t("Copy", "Kopioi"))
                self._copy_ans_btn.setObjectName("popupGhostBtn")
                self._copy_ans_btn.setCursor(Qt.PointingHandCursor)
                self._copy_ans_btn.hide()

                def _copy_ans():
                    if self._last_answer_raw:
                        QApplication.clipboard().setText(self._last_answer_raw)
                        self._copy_ans_btn.setText(t("Copied ✓", "Kopioitu ✓"))
                        QTimer.singleShot(
                            1300,
                            lambda: self._copy_ans_btn.setText(t("Copy", "Kopioi")),
                        )

                self._copy_ans_btn.clicked.connect(_copy_ans)
                open_idx = hl.indexOf(self.open_btn)
                if open_idx >= 0:
                    hl.insertWidget(open_idx, self._copy_ans_btn)

                self.open_btn.setText(t("Open Full", "Avaa"))
                self.open_btn.setObjectName("popupGhostBtn")
                for i in range(hl.count()):
                    w = hl.itemAt(i).widget()
                    if isinstance(w, QPushButton) and w not in (self.open_btn, self._copy_ans_btn):
                        w.setText("✕")
                        w.setObjectName("popupCloseBtn")

            # Subtle hairline divider under header
            div = QFrame()
            div.setObjectName("popupDivider")
            div.setFixedHeight(1)
            v.insertWidget(2, div)

            # Quick Command Chips strip (visible in Ready mode when on_quick_cmd is wired)
            self._quick_row = QFrame()
            self._quick_row.setStyleSheet("background: transparent; border: none;")
            self._quick_lay = QHBoxLayout(self._quick_row)
            self._quick_lay.setContentsMargins(0, 0, 0, 0)
            self._quick_lay.setSpacing(6)
            self._quick_row.hide()
            v.insertWidget(3, self._quick_row)

            # Wrap self.answer inside a bounded QScrollArea so long replies scroll smoothly
            ans_idx = v.indexOf(self.answer)
            if ans_idx >= 0:
                v.removeWidget(self.answer)
                sc = QScrollArea()
                sc.setObjectName("popupAnswerScroll")
                sc.setWidgetResizable(True)
                sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                sc.setFrameShape(QFrame.NoFrame)
                sc.setStyleSheet(
                    "QScrollArea#popupAnswerScroll { background: #191C24; border: 1px solid #2B3140; border-radius: 14px; }"
                )
                host = QWidget()
                host.setStyleSheet("background: transparent;")
                hl_ans = QVBoxLayout(host)
                hl_ans.setContentsMargins(12, 10, 12, 10)
                hl_ans.setSpacing(0)
                hl_ans.addWidget(self.answer)
                sc.setWidget(host)
                sc.hide()
                self._answer_scroll = sc
                v.insertWidget(ans_idx, sc)

        # Upgrade answer QLabel for crisp clickable Markdown rendering
        self.answer.setObjectName("popupAnswerBox")
        self.answer.setTextFormat(Qt.RichText)
        self.answer.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.answer.setOpenExternalLinks(True)
        self.answer.setStyleSheet("background: transparent; border: none; padding: 0;")
        self.cancel_btn.setObjectName("popupGhostBtn")
        _set_card_state(self, theme.LIME, "idle")

    def _reveal_smooth(self, was_visible: bool) -> None:
        if not was_visible and theme.modern():
            motion.fade_in_widget(self._card, ms=180, start=0.05)

    def upgraded_ready(self, model_name: str, key: str, wake_on: bool = False):
        was_vis = self.isVisible()
        self.dismissed_by_user = False
        orig_ready(self, model_name, key, wake_on=wake_on)
        if not theme.modern():
            return
        if hasattr(self, "_copy_ans_btn"):
            self._copy_ans_btn.hide()
        _sync_answer_scroll(self, False)
        _rebuild_popup_quick_chips(self)
        if getattr(self, "_quick_row", None) is not None and getattr(self, "_on_quick_cmd", None) is not None:
            self._quick_row.show()
        _sync_header(self)
        _set_card_state(self, theme.LIME, "idle")
        self.hint.setStyleSheet("color: #969EAE; font-size: 11px; font-weight: 500; background: transparent;")
        self._place()
        _reveal_smooth(self, was_vis)

    def upgraded_draft(self, text, key, unsure=None, fixed=None, model: str = ""):
        was_vis = self.isVisible()
        self.dismissed_by_user = False
        orig_draft(self, text, key, unsure=unsure, fixed=fixed, model=model)
        if not theme.modern():
            return
        if hasattr(self, "_copy_ans_btn"):
            self._copy_ans_btn.hide()
        if hasattr(self, "_quick_row"):
            self._quick_row.hide()
        _sync_answer_scroll(self, False)
        _sync_header(self)
        _set_card_state(self, "#38BDF8", "idle")
        self.hint.setStyleSheet("color: #969EAE; font-size: 11px; background: transparent;")
        self._place()
        _reveal_smooth(self, was_vis)

    def upgraded_status(self, text, color=theme.AMBER, model: str = ""):
        was_vis = self.isVisible()
        self.dismissed_by_user = False
        orig_status(self, text, color=color, model=model)
        if not theme.modern():
            return
        if hasattr(self, "_copy_ans_btn"):
            self._copy_ans_btn.hide()
        if hasattr(self, "_quick_row"):
            self._quick_row.hide()
        _sync_answer_scroll(self, False)
        _sync_header(self)
        c = color or theme.AMBER
        _set_card_state(self, c, _orb_state_for_color(c, fallback="thinking"))
        self.hint.setStyleSheet(f"color: {c}; font-size: 12px; font-weight: 600; background: transparent;")
        self._place()
        _reveal_smooth(self, was_vis)

    def upgraded_answer(self, text, model: str = "", force: bool = False):
        was_vis = self.isVisible()
        orig_answer(self, text, model=model, force=force)
        if not theme.modern() or self.mode != "answer":
            return
        if hasattr(self, "_quick_row"):
            self._quick_row.hide()
        import thinking
        clean = thinking.strip(str(text))
        self._last_answer_raw = clean
        shown = clean if len(clean) < 1600 else clean[:1600].rstrip() + "…"
        try:
            import ui_chat_upgrade
            self.answer.setTextFormat(Qt.RichText)
            self.answer.setText(ui_chat_upgrade.inline_md_to_html(shown, font_size=13))
        except Exception:
            self.answer.setText(shown)
        if hasattr(self, "_copy_ans_btn"):
            self._copy_ans_btn.setText(t("Copy", "Kopioi"))
            self._copy_ans_btn.show()
        _sync_answer_scroll(self, True)
        _sync_header(self)
        _set_card_state(self, "#38BDF8", "speaking")
        self._place()
        _reveal_smooth(self, was_vis)

    def upgraded_done_speaking(self):
        orig_done_speaking(self)
        if theme.modern() and self.mode == "answer":
            _set_card_state(self, theme.LIME, "idle")

    orig_cancel = voice_popup_cls._cancel

    def upgraded_cancel(self):
        self.dismissed_by_user = True
        if not self.isVisible() or not theme.modern() or motion.REDUCED_MOTION:
            return orig_cancel(self)
        from PySide6.QtCore import QEasingCurve, QPropertyAnimation
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        eff = QGraphicsOpacityEffect(self._card)
        eff.setOpacity(1.0)
        self._card.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(130)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def _done_close():
            try:
                self._card.setGraphicsEffect(None)
            except RuntimeError:
                pass
            orig_cancel(self)

        anim.finished.connect(_done_close)
        self._close_fade = anim
        anim.start()

    voice_popup_cls.__init__ = upgraded_init
    voice_popup_cls.show_ready = upgraded_ready
    voice_popup_cls.show_draft = upgraded_draft
    voice_popup_cls.show_status = upgraded_status
    voice_popup_cls.show_answer = upgraded_answer
    voice_popup_cls.done_speaking = upgraded_done_speaking
    voice_popup_cls._cancel = upgraded_cancel

    # Upgrade TimerPopup with matching obsidian card & crisp tabular lime clock
    orig_t_init = timer_popup_cls.__init__
    orig_t_style = timer_popup_cls._apply_style

    def upgraded_timer_init(self):
        orig_t_init(self)
        if not theme.modern():
            return
        self.setFixedWidth(296)
        self.setStyleSheet(theme.STYLE)
        self.body.setStyleSheet(
            "color: #B8FF00; font-size: 18px; font-weight: 700; "
            "font-family: 'JetBrains Mono', 'Cascadia Code', Consolas, monospace; background: transparent;"
        )
        v = self._card.layout()
        if v is not None and v.count() > 0:
            head_item = v.itemAt(0)
            if head_item is not None and head_item.layout() is not None:
                hl = head_item.layout()
                for i in range(hl.count()):
                    w = hl.itemAt(i).widget()
                    if isinstance(w, QPushButton):
                        w.setText("✕")
                        w.setObjectName("popupCloseBtn")

    def upgraded_timer_style(self, alert: bool):
        if not theme.modern():
            return orig_t_style(self, alert)
        border = "2px solid #B8FF00" if alert else "1px solid #2B3140"
        bg = "#141A0C" if alert else "#12141A"
        self._card.setStyleSheet(
            f"QFrame#timerCard {{ background: {bg}; border: {border}; border-radius: 16px; }}"
            "QFrame#timerCard QLabel { background: transparent; border: none; }"
        )

    timer_popup_cls.__init__ = upgraded_timer_init
    timer_popup_cls._apply_style = upgraded_timer_style
