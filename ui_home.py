"""Orbi: the Home control panel (IKEA TRÅDFRI light switches & brightness sliders)."""
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QSlider, QVBoxLayout, QWidget)

from lang import t
import tradfri_lights
from theme import BORDER, CARD_HI, TEXT, MUTED, LIME, AMBER, RED, BLUE, STYLE, font, dark_title_bar


class _HomeBridge(QObject):
    lights_loaded = Signal(dict)
    lights_status = Signal(str, str)


class HomeDialog(QDialog):
    """Quick Home panel: IKEA light toggles + brightness sliders."""

    def __init__(self, parent, cfg, on_open_settings=None):
        super().__init__(parent)
        self.cfg = cfg
        self.on_open_settings = on_open_settings
        self.bridge = _HomeBridge()
        self.bridge.lights_loaded.connect(self._render_lights)
        self.bridge.lights_status.connect(self._set_lights_status)

        self.setWindowTitle(t("Orbi - Home", "Orbi - Koti"))
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(520)
        self.resize(540, 520)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        head_row = QHBoxLayout()
        head = QLabel(t("HOME CONTROLS", "KODIN OHJAUS"))
        head.setObjectName("title")
        head_row.addWidget(head)
        head_row.addStretch()
        ref_btn = QPushButton(t("Refresh", "Päivitä"))
        ref_btn.setCursor(Qt.PointingHandCursor)
        ref_btn.clicked.connect(self.refresh_all)
        head_row.addWidget(ref_btn)
        outer.addLayout(head_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(2, 2, 6, 2)
        self.lay.setSpacing(10)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        self._build_lights_card()
        self.lay.addStretch()

        bottom = QHBoxLayout()
        if self.on_open_settings:
            set_btn = QPushButton(t("⚙ Device Setup", "⚙ Laitteiden asetukset"))
            set_btn.setCursor(Qt.PointingHandCursor)
            set_btn.clicked.connect(self._go_settings)
            bottom.addWidget(set_btn)
        bottom.addStretch()
        close_btn = QPushButton(t("Close", "Sulje"))
        close_btn.setObjectName("primary")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(close_btn)
        outer.addLayout(bottom)

        dark_title_bar(self)
        self.refresh_all()

    def _card(self, title: str, color: str):
        f = QFrame()
        f.setObjectName("card")
        v = QVBoxLayout(f)
        v.setContentsMargins(12, 10, 12, 12)
        v.setSpacing(8)
        lbl = QLabel(title)
        lbl.setObjectName("title")
        lbl.setStyleSheet(f"color: {color};")
        v.addWidget(lbl)
        return f, v

    def _go_settings(self):
        self.accept()
        if self.on_open_settings:
            self.on_open_settings()

    # ------------------------------------------------------------ IKEA TRÅDFRI LIGHTS
    def _build_lights_card(self):
        f, v = self._card(t("IKEA TRÅDFRI LIGHTS", "IKEA TRÅDFRI -VALOT"), LIME)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.all_on_btn = QPushButton(t("All On", "Kaikki päälle"))
        self.all_off_btn = QPushButton(t("All Off", "Kaikki pois"))
        for b, act in ((self.all_on_btn, "on"), (self.all_off_btn, "off")):
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, a=act: self._run_light_cmd("all", a))
            top.addWidget(b)
        top.addStretch()
        v.addLayout(top)

        self.lights_status_lbl = QLabel("")
        self.lights_status_lbl.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
        self.lights_status_lbl.setWordWrap(True)
        v.addWidget(self.lights_status_lbl)

        self.lights_box = QWidget()
        self.lights_box.setStyleSheet("background: transparent;")
        self.lights_lay = QVBoxLayout(self.lights_box)
        self.lights_lay.setContentsMargins(0, 0, 0, 0)
        self.lights_lay.setSpacing(6)
        v.addWidget(self.lights_box)

        self.lay.addWidget(f)

    def _clear_lights_box(self):
        while self.lights_lay.count():
            item = self.lights_lay.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

    def _set_lights_status(self, text: str, color: str = MUTED):
        self.lights_status_lbl.setText(text)
        self.lights_status_lbl.setStyleSheet(f"color: {color}; font-size: 11px;")

    def _refresh_lights(self):
        if not tradfri_lights.is_paired(self.cfg):
            self._clear_lights_box()
            self.all_on_btn.setEnabled(False)
            self.all_off_btn.setEnabled(False)
            self._set_lights_status(
                t("Not paired yet — open ⚙ Device Setup to connect your IKEA TRÅDFRI gateway.",
                  "Ei vielä yhdistetty — avaa ⚙ Laitteiden asetukset yhdistääksesi IKEA TRÅDFRI -keskuksen."),
                MUTED,
            )
            return
        self.all_on_btn.setEnabled(True)
        self.all_off_btn.setEnabled(True)
        self._set_lights_status(t("Loading IKEA lights…", "Ladataan IKEA-valoja…"), AMBER)
        threading.Thread(
            target=lambda: self.bridge.lights_loaded.emit(tradfri_lights.list_raw(self.cfg)),
            daemon=True,
        ).start()

    def _render_lights(self, data: dict):
        self._clear_lights_box()
        if not data or not data.get("ok"):
            self._set_lights_status(str((data or {}).get("error") or t("Could not load lights.", "Valoja ei voitu ladata.")), RED)
            return
        lights = data.get("lights") or []
        if not lights:
            self._set_lights_status(t("No IKEA lights found on the gateway.", "Keskuksesta ei löytynyt IKEA-valoja."), MUTED)
            return
        self._set_lights_status(t(f"{len(lights)} device(s) ready", f"{len(lights)} laitetta valmiina"), LIME)
        for item in lights:
            self.lights_lay.addWidget(self._make_light_row(item))

    def _make_light_row(self, item: dict) -> QFrame:
        row_card = QFrame()
        row_card.setObjectName("lightRow")
        row_card.setStyleSheet(
            f"QFrame#lightRow {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 8px; }}"
        )
        vl = QVBoxLayout(row_card)
        vl.setContentsMargins(10, 8, 10, 8)
        vl.setSpacing(6)

        lid = item.get("id")
        name = item.get("name") or f"Light {lid}"
        is_on = bool(item.get("on"))
        bright = item.get("brightness")

        top = QHBoxLayout()
        lbl = QLabel(name)
        lbl.setFont(font(12, 700))
        lbl.setStyleSheet(f"color: {TEXT};")
        toggle = QPushButton(t("ON", "PÄÄLLÄ") if is_on else t("OFF", "POIS"))
        toggle.setCursor(Qt.PointingHandCursor)
        toggle.setFixedWidth(68)
        self._style_toggle(toggle, is_on)

        state = {"on": is_on}

        def on_toggle():
            state["on"] = not state["on"]
            self._style_toggle(toggle, state["on"])
            self._run_light_cmd(f"id:{lid}", "on" if state["on"] else "off")

        toggle.clicked.connect(on_toggle)
        top.addWidget(lbl, 1)
        top.addWidget(toggle)
        vl.addLayout(top)

        if item.get("type") == "light":
            sl_row = QHBoxLayout()
            sl_row.setSpacing(8)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(int(bright) if bright is not None else (100 if is_on else 0))
            pct = QLabel(f"{slider.value()}%")
            pct.setFixedWidth(36)
            pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            pct.setStyleSheet(f"color: {MUTED}; font-size: 11px; font-weight: 700;")

            slider.valueChanged.connect(lambda val, p=pct: p.setText(f"{val}%"))

            def on_release(s=slider, tbtn=toggle, st=state, target_id=lid):
                val = s.value()
                st["on"] = val > 0
                self._style_toggle(tbtn, st["on"])
                self._run_light_cmd(f"id:{target_id}", "on" if val > 0 else "off", brightness=val)

            slider.sliderReleased.connect(on_release)
            sl_row.addWidget(slider, 1)
            sl_row.addWidget(pct)
            vl.addLayout(sl_row)

        return row_card

    @staticmethod
    def _style_toggle(btn: QPushButton, is_on: bool):
        if is_on:
            btn.setText(t("ON", "PÄÄLLÄ"))
            btn.setStyleSheet(
                f"QPushButton {{ background: #1c2e16; color: {LIME}; border: 1px solid {LIME}; "
                f"border-radius: 6px; padding: 3px 8px; font-weight: 800; font-size: 11px; }}"
            )
        else:
            btn.setText(t("OFF", "POIS"))
            btn.setStyleSheet(
                f"QPushButton {{ background: #1a1d24; color: {MUTED}; border: 1px solid {BORDER}; "
                f"border-radius: 6px; padding: 3px 8px; font-weight: 700; font-size: 11px; }}"
            )

    def _run_light_cmd(self, target: str, action: str, brightness: int | None = None):
        self._set_lights_status(t("Sending to IKEA gateway…", "Lähetetään IKEA-keskukselle…"), AMBER)

        def work():
            msg = tradfri_lights.control(self.cfg, action=action, target=target, brightness=brightness)
            color = RED if msg.startswith("IKEA TRÅDFRI error:") else LIME
            self.bridge.lights_status.emit(msg, color)
            if target == "all" and color == LIME:
                self.bridge.lights_loaded.emit(tradfri_lights.list_raw(self.cfg))

        threading.Thread(target=work, daemon=True).start()

    def refresh_all(self):
        self._refresh_lights()
