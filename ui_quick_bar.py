"""ui_quick_bar.py — Tactile Nocturne Quick Instant Commands Bar + Live Timer Chips
+ Android-style Block-Based Quick Bar Builder with "More OrbiTools" pinning.
"""
from __future__ import annotations

import threading
import time
from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import orbi_blocks
import orbi_combos
import theme
from core import save_config
from lang import t


# ------------------------------------------------------------------ FlowLayout (zero clipping at any DPI)
class FlowLayout(QLayout):
    """Standard wrapping flow layout so block chips wrap cleanly across rows at any DPI/window width."""

    def __init__(self, parent=None, margin: int = 0, h_spacing: int = 6, v_spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self._h_space = h_spacing
        self._v_space = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = eff.x()
        y = eff.y()
        line_height = 0
        for item in self._items:
            w = item.widget()
            if w is not None and not w.isVisible():
                continue
            hint = item.sizeHint()
            next_x = x + hint.width() + self._h_space
            if next_x - self._h_space > eff.right() and line_height > 0:
                x = eff.x()
                y += line_height + self._v_space
                next_x = x + hint.width() + self._h_space
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + m.bottom()


# ------------------------------------------------------------------ Live Timer Chip
class TimerChip(QFrame):
    """Live countdown badge for an active timer or delayed action."""

    cancelled = Signal(str)

    def __init__(self, tid: str, label: str, remaining_sec: int, parent=None):
        super().__init__(parent)
        self.tid = tid
        self.end_ts = time.monotonic() + max(0, int(remaining_sec))
        self.label_text = label or "Timer"
        self.setObjectName("timerChip")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 6, 4)
        lay.setSpacing(6)

        self._lbl = QLabel()
        self._lbl.setObjectName("timerChipText")
        lay.addWidget(self._lbl)

        xbtn = QPushButton("✕")
        xbtn.setObjectName("timerChipClose")
        xbtn.setCursor(Qt.PointingHandCursor)
        xbtn.setFixedSize(18, 18)
        xbtn.setToolTip(t("Cancel timer", "Peruuta ajastin"))
        xbtn.clicked.connect(lambda: self.cancelled.emit(self.tid))
        lay.addWidget(xbtn)

        self._tick()
        self._timer = QTimer(self, timeout=self._tick)
        self._timer.start(1000)

    def _tick(self) -> None:
        rem = max(0, int(round(self.end_ts - time.monotonic())))
        mins, secs = divmod(rem, 60)
        hrs, mins = divmod(mins, 60)
        clock = f"{hrs}:{mins:02d}:{secs:02d}" if hrs else f"{mins:02d}:{secs:02d}"
        self._lbl.setText(f"⏱ {self.label_text}  {clock}")
        if rem <= 0:
            self._timer.stop()
            QTimer.singleShot(2500, self._safe_remove)

    def _safe_remove(self) -> None:
        self.hide()
        self.deleteLater()


# ------------------------------------------------------------------ Parameter Picker Dialog (Tap-to-Pick)
class BlockParamDialog(QDialog):
    """Tactile Nocturne picker for parameterized OrbiTool blocks (e.g. Open <app>, Volume <%>, Wait <sec>)."""

    def __init__(self, spec: orbi_blocks.BlockSpec, cfg: dict, initial_value: str = "", parent=None):
        super().__init__(parent)
        self.spec = spec
        self.cfg = cfg
        self.chosen_value: str = ""
        self.setWindowTitle(spec.param_title or spec.short_label)
        self.setMinimumWidth(420)
        self.setStyleSheet(theme.STYLE + "QDialog { background: #0A0B0E; }")
        theme.dark_title_bar(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        hdr = QLabel(spec.param_title or spec.short_label)
        hdr.setStyleSheet("color: #F1F3F7; font-size: 16px; font-weight: 800;")
        root.addWidget(hdr)

        desc = QLabel(spec.description)
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #969EAE; font-size: 12px;")
        root.addWidget(desc)

        presets = orbi_blocks.presets_for_block(spec, cfg)
        if presets:
            plbl = QLabel(t("QUICK PICKS", "PIKAVALINNAT"))
            plbl.setObjectName("title")
            root.addWidget(plbl)

            preset_box = QWidget()
            preset_box.setStyleSheet("background: transparent;")
            fl = FlowLayout(preset_box, margin=0, h_spacing=6, v_spacing=6)
            for pval in presets[:18]:
                pb = QPushButton(pval)
                pb.setObjectName("blockPresetChip")
                pb.setCursor(Qt.PointingHandCursor)
                pb.clicked.connect(lambda _=False, v=pval: self._pick_immediate(v))
                fl.addWidget(pb)
            root.addWidget(preset_box)

        if spec.param_type != "choice" or not presets:
            clbl = QLabel(t("OR TYPE CUSTOM VALUE", "TAI KIRJOITA OMA ARVO"))
            clbl.setObjectName("title")
            root.addWidget(clbl)

            self.input = QLineEdit(initial_value)
            self.input.setPlaceholderText(spec.param_placeholder or "")
            self.input.returnPressed.connect(self._accept_custom)
            root.addWidget(self.input)
        else:
            self.input = QLineEdit(initial_value)
            self.input.setPlaceholderText(spec.param_placeholder or "")
            self.input.returnPressed.connect(self._accept_custom)
            root.addWidget(self.input)

        foot = QHBoxLayout()
        foot.addStretch()
        cancel_btn = QPushButton(t("Cancel", "Peruuta"))
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(t("Add Block", "Lisää lohko"))
        ok_btn.setObjectName("primary")
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.clicked.connect(self._accept_custom)
        foot.addWidget(cancel_btn)
        foot.addWidget(ok_btn)
        root.addLayout(foot)

        if initial_value:
            self.input.selectAll()
        self.input.setFocus()

    def _pick_immediate(self, val: str) -> None:
        self.chosen_value = val
        self.accept()

    def _accept_custom(self) -> None:
        val = self.input.text().strip()
        if not val:
            return
        self.chosen_value = val
        self.accept()


# ------------------------------------------------------------------ More OrbiTools Catalog Dialog
class MoreOrbiToolsDialog(QDialog):
    """Categorized & searchable catalog of all remaining verified OrbiTools.
    Users can directly "+ Add" a tool to their active command chain OR "★ Pin" it
    so it shows up permanently on the main Quick Bar Builder surface (just like Android).
    """

    block_added = Signal(object)    # emits BlockStep
    pins_changed = Signal()

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._active_cat = "All"
        self.setWindowTitle(t("More OrbiTools — Add or Pin to Builder", "Lisää OrbiTools-työkaluja — Lisää tai kiinnitä"))
        self.setMinimumSize(620, 520)
        self.resize(700, 580)
        self.setStyleSheet(theme.STYLE + "QDialog { background: #0A0B0E; }")
        theme.dark_title_bar(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        hdr = QLabel(t("⚡ More OrbiTools", "⚡ Lisää OrbiTools-työkaluja"))
        hdr.setStyleSheet("color: #F1F3F7; font-size: 17px; font-weight: 800;")
        root.addWidget(hdr)

        sub = QLabel(
            t(
                "All verified offline PC actions. Click '+ Add' to insert into your current command chain, "
                "or '★ Pin' to keep a block directly on the main builder page.",
                "Kaikki varmistetut paikalliset PC-toiminnot. Klikkaa '+ Lisää' lisätäksesi komentoketjuun "
                "tai '★ Kiinnitä' pitääksesi lohkon suoraan päänäkymässä.",
            )
        )
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #969EAE; font-size: 12px;")
        root.addWidget(sub)

        # Search input
        self.search_in = QLineEdit()
        self.search_in.setPlaceholderText(t("Search tools (e.g. screenshot, minimize, clipboard, lights…)", "Hae työkaluja…"))
        self.search_in.textChanged.connect(self._render_list)
        root.addWidget(self.search_in)

        # Category filter chips
        cat_wrap = QWidget()
        cat_wrap.setStyleSheet("background: transparent;")
        self._cat_flow = FlowLayout(cat_wrap, margin=0, h_spacing=6, v_spacing=6)
        self._cat_btns: dict[str, QPushButton] = {}
        cats = ["All"] + list(orbi_blocks.more_blocks_by_category(cfg).keys())
        for cat in cats:
            btn = QPushButton(cat)
            btn.setObjectName("moreCatChip")
            btn.setProperty("active", cat == "All")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, c=cat: self._select_cat(c))
            self._cat_flow.addWidget(btn)
            self._cat_btns[cat] = btn
        root.addWidget(cat_wrap)

        # Scrollable tool list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self._list_host = QWidget()
        self._list_host.setStyleSheet("background: transparent;")
        self._list_lay = QVBoxLayout(self._list_host)
        self._list_lay.setContentsMargins(0, 2, 4, 2)
        self._list_lay.setSpacing(8)
        scroll.setWidget(self._list_host)
        root.addWidget(scroll, 1)

        foot = QHBoxLayout()
        self._pin_count_lbl = QLabel("")
        self._pin_count_lbl.setStyleSheet("color: #969EAE; font-size: 11px;")
        foot.addWidget(self._pin_count_lbl)
        foot.addStretch()
        done_btn = QPushButton(t("Done", "Valmis"))
        done_btn.setObjectName("primary")
        done_btn.setCursor(Qt.PointingHandCursor)
        done_btn.clicked.connect(self.accept)
        foot.addWidget(done_btn)
        root.addLayout(foot)

        self._render_list()

    def _select_cat(self, cat: str) -> None:
        self._active_cat = cat
        for c, b in self._cat_btns.items():
            b.setProperty("active", c == cat)
            b.style().unpolish(b)
            b.style().polish(b)
        self._render_list()

    def _render_list(self) -> None:
        while self._list_lay.count():
            item = self._list_lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        query = self.search_in.text().strip().lower()
        pinned = set(orbi_blocks.pinned_block_ids(self.cfg))
        self._pin_count_lbl.setText(
            t(f"{len(pinned)} extra block(s) pinned to main builder", f"{len(pinned)} lisälohkoa kiinnitetty")
        )

        grouped = orbi_blocks.more_blocks_by_category(self.cfg)
        shown = 0
        for cat, specs in grouped.items():
            if self._active_cat != "All" and cat != self._active_cat:
                continue
            filtered = [
                s for s in specs
                if not query
                or query in s.label.lower()
                or query in s.description.lower()
                or query in s.category.lower()
                or query in s.command_template.lower()
            ]
            if not filtered:
                continue
            cat_hdr = QLabel(cat.upper())
            cat_hdr.setObjectName("title")
            self._list_lay.addWidget(cat_hdr)

            for spec in filtered:
                shown += 1
                is_pinned = spec.id in pinned
                card = QFrame()
                card.setObjectName("moreToolCard")
                row = QHBoxLayout(card)
                row.setContentsMargins(12, 9, 12, 9)
                row.setSpacing(10)

                info = QVBoxLayout()
                info.setSpacing(2)
                title_row = QHBoxLayout()
                title_row.setSpacing(6)
                name_lbl = QLabel(spec.label.lstrip("+ ").strip())
                name_lbl.setStyleSheet("color: #F1F3F7; font-size: 13px; font-weight: 700;")
                title_row.addWidget(name_lbl)
                kind_tag = QLabel(t("Customizable", "Muokattava") if spec.kind == "param" else t("One-tap", "Pikatoiminto"))
                kind_tag.setStyleSheet(
                    "color: #B8FF00; background: #1D2808; border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: 700;"
                    if spec.kind == "param"
                    else "color: #969EAE; background: #222631; border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: 600;"
                )
                title_row.addWidget(kind_tag)
                title_row.addStretch()
                info.addLayout(title_row)

                desc_lbl = QLabel(spec.description)
                desc_lbl.setWordWrap(True)
                desc_lbl.setStyleSheet("color: #969EAE; font-size: 11px;")
                info.addWidget(desc_lbl)
                row.addLayout(info, 1)

                pin_btn = QPushButton(t("★ Pinned", "★ Kiinnitetty") if is_pinned else t("☆ Pin", "☆ Kiinnitä"))
                pin_btn.setObjectName("blockPinBtn")
                pin_btn.setProperty("pinned", is_pinned)
                pin_btn.setCursor(Qt.PointingHandCursor)
                pin_btn.setToolTip(t("Pin this block onto the main Quick Bar Builder page", "Kiinnitä lohko päänäkymään"))
                pin_btn.clicked.connect(lambda _=False, bid=spec.id: self._toggle_pin(bid))
                row.addWidget(pin_btn, 0, Qt.AlignVCenter)

                add_btn = QPushButton(t("+ Add", "+ Lisää"))
                add_btn.setObjectName("blockAddBtn")
                add_btn.setCursor(Qt.PointingHandCursor)
                add_btn.clicked.connect(lambda _=False, s=spec: self._add_spec(s))
                row.addWidget(add_btn, 0, Qt.AlignVCenter)

                self._list_lay.addWidget(card)

        if shown == 0:
            empty = QLabel(t("No matching OrbiTools found.", "Vastaavia työkaluja ei löytynyt."))
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("color: #646C7C; padding: 28px; font-size: 12px;")
            self._list_lay.addWidget(empty)
        self._list_lay.addStretch()

    def _toggle_pin(self, block_id: str) -> None:
        orbi_blocks.toggle_pinned_block(self.cfg, block_id)
        save_config(self.cfg)
        self.pins_changed.emit()
        self._render_list()

    def _add_spec(self, spec: orbi_blocks.BlockSpec) -> None:
        if spec.kind == "action":
            step = orbi_blocks.make_step(spec)
        else:
            dlg = BlockParamDialog(spec, self.cfg, parent=self)
            if dlg.exec() != QDialog.Accepted:
                return
            step = orbi_blocks.make_step(spec, dlg.chosen_value)
        if step is not None:
            self.block_added.emit(step)


# ------------------------------------------------------------------ Block-Based Quick Bar Builder Dialog
class QuickBarBuilderDialog(QDialog):
    """Android-style Visual Block-Based Quick Bar & Combo Command Builder.
    Builds guaranteed-working offline commands by snapping verified OrbiTools blocks together,
    with common blocks up front and additional tools behind 'More OrbiTools' (pinnable to main page).
    """

    saved = Signal()

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.items: list[dict] = [dict(x) for x in orbi_combos.load_quick_items(cfg)]
        self._current_idx: int = -1
        self._steps: list[orbi_blocks.BlockStep] = []
        self._syncing_raw = False

        self.setWindowTitle(t("Orbi — Quick Bar & Block Builder", "Orbi — Pikapalkki & Lohkorakentaja"))
        self.setMinimumSize(780, 600)
        self.resize(900, 660)
        self.setStyleSheet(theme.STYLE + "QDialog { background: #0A0B0E; }")
        theme.dark_title_bar(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        hdr_row = QHBoxLayout()
        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(2)
        hdr = QLabel(t("⚡ Quick Bar & Custom Instant Commands", "⚡ Pikapalkki & Omat pikakomennot"))
        hdr.setStyleSheet("color: #F1F3F7; font-size: 17px; font-weight: 800;")
        hdr_col.addWidget(hdr)
        sub = QLabel(
            t(
                "Tap customizable blocks (like Open <app> or Volume <%>) or one-tap actions to build guaranteed-working offline chains.",
                "Napauta muokattavia lohkoja tai pikatoimintoja rakentaaksesi varmasti toimivia offline-komentoketjuja.",
            )
        )
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #969EAE; font-size: 12px;")
        hdr_col.addWidget(sub)
        hdr_row.addLayout(hdr_col, 1)
        root.addLayout(hdr_row)

        body = QHBoxLayout()
        body.setSpacing(14)

        # ==================== LEFT PANE: SAVED BUTTONS LIST ====================
        left = QVBoxLayout()
        left.setSpacing(8)
        list_hdr = QLabel(t("YOUR QUICK BUTTONS", "PIKAPAINIKKEESI"))
        list_hdr.setObjectName("title")
        left.addWidget(list_hdr)

        self.list_w = QListWidget()
        self.list_w.setObjectName("comboList")
        self.list_w.setMinimumWidth(220)
        self.list_w.setMaximumWidth(260)
        self.list_w.currentRowChanged.connect(self._on_select)
        left.addWidget(self.list_w, 1)

        lbtns = QHBoxLayout()
        lbtns.setSpacing(6)
        add_btn = QPushButton(t("+ New", "+ Uusi"))
        add_btn.setObjectName("primary")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._new_item)
        reset_btn = QPushButton(t("↺ Defaults", "↺ Oletukset"))
        reset_btn.setCursor(Qt.PointingHandCursor)
        reset_btn.setToolTip(t("Restore the default quick buttons", "Palauta oletuspainikkeet"))
        reset_btn.clicked.connect(self._reset_defaults)
        lbtns.addWidget(add_btn, 1)
        lbtns.addWidget(reset_btn)
        left.addLayout(lbtns)
        body.addLayout(left)

        # ==================== RIGHT PANE: BLOCK BUILDER (SCROLLABLE) ====================
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        right_card = QFrame()
        right_card.setObjectName("card")
        rc = QVBoxLayout(right_card)
        rc.setContentsMargins(16, 14, 16, 14)
        rc.setSpacing(12)

        # 1. Button Identity Row (Label + Icon + Accent)
        id_row = QHBoxLayout()
        id_row.setSpacing(8)

        lbl_col = QVBoxLayout()
        lbl_col.setSpacing(4)
        l1 = QLabel(t("BUTTON LABEL", "PAINIKKEEN NIMI"))
        l1.setObjectName("title")
        self.label_in = QLineEdit()
        self.label_in.setPlaceholderText(t("e.g. Music Mode, Work Setup, Mute…", "esim. Musiikkitila, Työtila…"))
        lbl_col.addWidget(l1)
        lbl_col.addWidget(self.label_in)
        id_row.addLayout(lbl_col, 2)

        ico_col = QVBoxLayout()
        ico_col.setSpacing(4)
        l2 = QLabel(t("ICON", "KUVAKE"))
        l2.setObjectName("title")
        self.icon_in = QLineEdit()
        self.icon_in.setMaxLength(4)
        self.icon_in.setPlaceholderText("⚡")
        self.icon_in.setFixedWidth(58)
        self.icon_in.setAlignment(Qt.AlignCenter)
        ico_col.addWidget(l2)
        ico_col.addWidget(self.icon_in)
        id_row.addLayout(ico_col)

        acc_col = QVBoxLayout()
        acc_col.setSpacing(4)
        l3 = QLabel(t("ACCENT", "VÄRI"))
        l3.setObjectName("title")
        self.accent_box = QComboBox()
        self.accent_box.addItems(["neutral", "lime", "amber", "cyan"])
        self.accent_box.setFixedWidth(104)
        acc_col.addWidget(l3)
        acc_col.addWidget(self.accent_box)
        id_row.addLayout(acc_col)
        rc.addLayout(id_row)

        # 2. Optional Voice Trigger
        trig_col = QVBoxLayout()
        trig_col.setSpacing(4)
        tlbl = QLabel(t("WHEN I SAY OR TYPE (OPTIONAL VOICE TRIGGER)", "KUN SANON TAI KIRJOITAN (VALINNAINEN)"))
        tlbl.setObjectName("title")
        self.trigger_in = QLineEdit()
        self.trigger_in.setPlaceholderText(t("e.g. music mode, gaming setup, movie time", "esim. musiikkitila, pelitila"))
        trig_col.addWidget(tlbl)
        trig_col.addWidget(self.trigger_in)
        rc.addLayout(trig_col)

        # 3. Visual Ordered Step Chain Canvas
        chain_hdr = QHBoxLayout()
        clbl = QLabel(t("COMMAND CHAIN (BLOCKS)", "KOMENTOKETJU (LOHKOT)"))
        clbl.setObjectName("title")
        chain_hdr.addWidget(clbl)
        chain_hdr.addStretch()
        self.clear_chain_btn = QPushButton(t("Clear chain", "Tyhjennä"))
        self.clear_chain_btn.setObjectName("subtleLinkBtn")
        self.clear_chain_btn.setCursor(Qt.PointingHandCursor)
        self.clear_chain_btn.clicked.connect(self._clear_chain)
        chain_hdr.addWidget(self.clear_chain_btn)
        rc.addLayout(chain_hdr)

        self.chain_frame = QFrame()
        self.chain_frame.setObjectName("blockChainCanvas")
        self.chain_flow = FlowLayout(self.chain_frame, margin=10, h_spacing=6, v_spacing=6)
        self.chain_frame.setMinimumHeight(54)
        rc.addWidget(self.chain_frame)

        # Live verified offline preview pill
        self.preview_lbl = QLabel("")
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setStyleSheet(
            "color: #B8FF00; background: #1D2808; border: 1px solid rgba(184, 255, 0, 0.30);"
            " border-radius: 10px; padding: 7px 10px; font-size: 11px; font-weight: 600;"
        )
        rc.addWidget(self.preview_lbl)

        # 4. Customizable Blocks Palette (Lime-outlined Android pills)
        param_hdr = QHBoxLayout()
        plbl = QLabel(t("CUSTOMIZABLE BLOCKS (TAP TO PICK VALUE)", "MUOKATTAVAT LOHKOT (NAPAUTA VALITAKSESI)"))
        plbl.setObjectName("title")
        plbl.setStyleSheet("color: #B8FF00; font-size: 10px; font-weight: 800; letter-spacing: 0.9px;")
        param_hdr.addWidget(plbl)
        param_hdr.addStretch()
        rc.addLayout(param_hdr)

        self._param_wrap = QWidget()
        self._param_wrap.setStyleSheet("background: transparent;")
        self._param_flow = FlowLayout(self._param_wrap, margin=0, h_spacing=6, v_spacing=6)
        rc.addWidget(self._param_wrap)

        # 5. One-Tap Instant Actions Palette (Elevated dark Android pills)
        albl = QLabel(t("ONE-TAP INSTANT ACTIONS", "PIKATOIMINNOT"))
        albl.setObjectName("title")
        rc.addWidget(albl)

        self._action_wrap = QWidget()
        self._action_wrap.setStyleSheet("background: transparent;")
        self._action_flow = FlowLayout(self._action_wrap, margin=0, h_spacing=6, v_spacing=6)
        rc.addWidget(self._action_wrap)

        # 6. "More OrbiTools" Button + Optional Raw Text Toggle
        extra_row = QHBoxLayout()
        extra_row.setSpacing(8)
        more_count = len(orbi_blocks.more_blocks(self.cfg))
        self.more_btn = QPushButton(t(f"＋ More OrbiTools ({more_count})…", f"＋ Lisää OrbiTools ({more_count})…"))
        self.more_btn.setObjectName("moreToolsBtn")
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.setToolTip(
            t(
                "Browse all verified PC tools (Media, Windows, System, Lights, Utilities) and pin favorites here",
                "Selaa kaikkia varmistettuja PC-työkaluja ja kiinnitä suosikit tähän näkymään",
            )
        )
        self.more_btn.clicked.connect(self._open_more_tools)
        extra_row.addWidget(self.more_btn)
        extra_row.addStretch()

        self.raw_toggle_btn = QPushButton(t("▸ Edit raw text", "▸ Muokkaa raakatekstiä"))
        self.raw_toggle_btn.setObjectName("subtleLinkBtn")
        self.raw_toggle_btn.setCheckable(True)
        self.raw_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.raw_toggle_btn.toggled.connect(self._toggle_raw_editor)
        extra_row.addWidget(self.raw_toggle_btn)
        rc.addLayout(extra_row)

        self.cmd_in = QLineEdit()
        self.cmd_in.setPlaceholderText(t("Combined command (auto-built from blocks above)", "Yhdistetty komento"))
        self.cmd_in.textChanged.connect(self._on_raw_cmd_edited)
        self.cmd_in.hide()
        rc.addWidget(self.cmd_in)

        # 7. Save / Test / Delete Action Row
        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        self.test_btn = QPushButton(t("▶ Test now", "▶ Testaa nyt"))
        self.test_btn.setCursor(Qt.PointingHandCursor)
        self.test_btn.clicked.connect(self._test_current)
        self.del_btn = QPushButton(t("Delete", "Poista"))
        self.del_btn.setObjectName("danger")
        self.del_btn.setCursor(Qt.PointingHandCursor)
        self.del_btn.clicked.connect(self._delete_current)
        self.save_item_btn = QPushButton(t("Save Button", "Tallenna painike"))
        self.save_item_btn.setObjectName("primary")
        self.save_item_btn.setCursor(Qt.PointingHandCursor)
        self.save_item_btn.clicked.connect(self._save_current)
        act_row.addWidget(self.test_btn)
        act_row.addStretch()
        act_row.addWidget(self.del_btn)
        act_row.addWidget(self.save_item_btn)
        rc.addLayout(act_row)
        rc.addStretch()

        right_scroll.setWidget(right_card)
        body.addWidget(right_scroll, 1)
        root.addLayout(body, 1)

        foot = QHBoxLayout()
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #969EAE; font-size: 11px;")
        foot.addWidget(self.status_lbl, 1)
        close_btn = QPushButton(t("Close", "Sulje"))
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        foot.addWidget(close_btn)
        root.addLayout(foot)

        self._rebuild_block_palettes()
        self._reload_list(select_idx=0)

    # ------------------------------------------------------------------ Palettes
    def _clear_flow(self, flow: FlowLayout) -> None:
        while flow.count():
            item = flow.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _rebuild_block_palettes(self) -> None:
        self._clear_flow(self._param_flow)
        self._clear_flow(self._action_flow)

        param_specs, action_specs = orbi_blocks.main_blocks(self.cfg)
        pinned = set(orbi_blocks.pinned_block_ids(self.cfg))

        for spec in param_specs:
            txt = f"{spec.label} ★" if (not spec.common and spec.id in pinned) else spec.label
            btn = QPushButton(txt)
            btn.setObjectName("blockParamBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(spec.description)
            btn.clicked.connect(lambda _=False, s=spec: self._on_block_clicked(s))
            self._param_flow.addWidget(btn)

        for spec in action_specs:
            txt = f"{spec.label} ★" if (not spec.common and spec.id in pinned) else spec.label
            btn = QPushButton(txt)
            btn.setObjectName("blockActionBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(spec.description)
            btn.clicked.connect(lambda _=False, s=spec: self._on_block_clicked(s))
            self._action_flow.addWidget(btn)

        self._param_wrap.updateGeometry()
        self._action_wrap.updateGeometry()

    def _on_block_clicked(self, spec: orbi_blocks.BlockSpec) -> None:
        if spec.kind == "action":
            step = orbi_blocks.make_step(spec)
        else:
            dlg = BlockParamDialog(spec, self.cfg, parent=self)
            if dlg.exec() != QDialog.Accepted:
                return
            step = orbi_blocks.make_step(spec, dlg.chosen_value)
        if step is not None:
            self._append_step(step)

    def _open_more_tools(self) -> None:
        dlg = MoreOrbiToolsDialog(self.cfg, parent=self)
        dlg.block_added.connect(self._append_step)
        dlg.pins_changed.connect(self._rebuild_block_palettes)
        dlg.exec()

    # ------------------------------------------------------------------ Visual Step Chain
    def _append_step(self, step: orbi_blocks.BlockStep) -> None:
        self._steps.append(step)
        self._sync_chain_to_raw()
        self._render_chain()
        self._update_preview()

    def _remove_step(self, idx: int) -> None:
        if 0 <= idx < len(self._steps):
            self._steps.pop(idx)
            self._sync_chain_to_raw()
            self._render_chain()
            self._update_preview()

    def _move_step(self, idx: int, delta: int) -> None:
        new_idx = idx + delta
        if 0 <= idx < len(self._steps) and 0 <= new_idx < len(self._steps):
            self._steps[idx], self._steps[new_idx] = self._steps[new_idx], self._steps[idx]
            self._sync_chain_to_raw()
            self._render_chain()
            self._update_preview()

    def _edit_step(self, idx: int) -> None:
        if not (0 <= idx < len(self._steps)):
            return
        cur = self._steps[idx]
        spec = orbi_blocks.BLOCKS_BY_ID.get(cur.block_id)
        if spec is None or spec.kind != "param":
            return
        dlg = BlockParamDialog(spec, self.cfg, initial_value=cur.param, parent=self)
        if dlg.exec() != QDialog.Accepted:
            return
        updated = orbi_blocks.make_step(spec, dlg.chosen_value)
        if updated is not None:
            self._steps[idx] = updated
            self._sync_chain_to_raw()
            self._render_chain()
            self._update_preview()

    def _clear_chain(self) -> None:
        self._steps = []
        self._sync_chain_to_raw()
        self._render_chain()
        self._update_preview()

    def _sync_chain_to_raw(self) -> None:
        self._syncing_raw = True
        try:
            self.cmd_in.setText(orbi_blocks.chain_to_command(self._steps))
        finally:
            self._syncing_raw = False

    def _render_chain(self) -> None:
        self._clear_flow(self.chain_flow)
        if not self._steps:
            empty = QLabel(
                t(
                    "Tap any block below to start building your command chain…",
                    "Napauta mitä tahansa lohkoa alta aloittaaksesi komentoketjun…",
                )
            )
            empty.setStyleSheet("color: #646C7C; font-size: 12px; padding: 4px 2px;")
            self.chain_flow.addWidget(empty)
            self.clear_chain_btn.setVisible(False)
            self.chain_frame.updateGeometry()
            return

        self.clear_chain_btn.setVisible(True)
        for i, step in enumerate(self._steps):
            if i > 0:
                arrow = QLabel("→")
                arrow.setStyleSheet("color: #646C7C; font-size: 12px; font-weight: 800; padding: 4px 1px;")
                self.chain_flow.addWidget(arrow)

            chip = QFrame()
            chip.setObjectName("chainStepChip")
            is_custom = step.block_id == "custom"
            chip.setProperty("custom", is_custom)
            hl = QHBoxLayout(chip)
            hl.setContentsMargins(9, 4, 5, 4)
            hl.setSpacing(4)

            spec = orbi_blocks.BLOCKS_BY_ID.get(step.block_id)
            lbl_btn = QPushButton(f"{i + 1}. {step.label}")
            lbl_btn.setObjectName("chainStepLabel")
            lbl_btn.setFlat(True)
            if spec and spec.kind == "param":
                lbl_btn.setCursor(Qt.PointingHandCursor)
                lbl_btn.setToolTip(t("Click to change value", "Klikkaa muokataksesi arvoa"))
                lbl_btn.clicked.connect(lambda _=False, idx=i: self._edit_step(idx))
            hl.addWidget(lbl_btn)

            if i > 0:
                left_b = QPushButton("◀")
                left_b.setObjectName("chainMiniBtn")
                left_b.setCursor(Qt.PointingHandCursor)
                left_b.setToolTip(t("Move earlier", "Siirrä aiemmaksi"))
                left_b.clicked.connect(lambda _=False, idx=i: self._move_step(idx, -1))
                hl.addWidget(left_b)

            if i < len(self._steps) - 1:
                right_b = QPushButton("▶")
                right_b.setObjectName("chainMiniBtn")
                right_b.setCursor(Qt.PointingHandCursor)
                right_b.setToolTip(t("Move later", "Siirrä myöhemmäksi"))
                right_b.clicked.connect(lambda _=False, idx=i: self._move_step(idx, 1))
                hl.addWidget(right_b)

            del_b = QPushButton("✕")
            del_b.setObjectName("chainMiniClose")
            del_b.setCursor(Qt.PointingHandCursor)
            del_b.setToolTip(t("Remove step", "Poista vaihe"))
            del_b.clicked.connect(lambda _=False, idx=i: self._remove_step(idx))
            hl.addWidget(del_b)

            self.chain_flow.addWidget(chip)

        self.chain_frame.updateGeometry()

    def _toggle_raw_editor(self, checked: bool) -> None:
        self.cmd_in.setVisible(checked)
        self.raw_toggle_btn.setText(
            t("▾ Hide raw text", "▾ Piilota raakateksti") if checked else t("▸ Edit raw text", "▸ Muokkaa raakatekstiä")
        )

    def _on_raw_cmd_edited(self) -> None:
        if self._syncing_raw:
            return
        self._steps = orbi_blocks.parse_command_to_chain(self.cmd_in.text())
        self._render_chain()
        self._update_preview()

    # ------------------------------------------------------------------ Saved List & CRUD
    def _reload_list(self, select_idx: int = 0) -> None:
        self.list_w.blockSignals(True)
        self.list_w.clear()
        for it in self.items:
            ico = (it.get("icon") or "").strip()
            lbl = (it.get("label") or it.get("cmd") or it.get("command") or "").strip()
            trig = (it.get("trigger") or "").strip()
            txt = f"{ico + '  ' if ico else ''}{lbl}"
            if trig:
                txt += f"  ·  “{trig}”"
            self.list_w.addItem(QListWidgetItem(txt))
        self.list_w.blockSignals(False)
        if self.items:
            idx = max(0, min(select_idx, len(self.items) - 1))
            self.list_w.setCurrentRow(idx)
            self._on_select(idx)
        else:
            self._new_item()

    def _on_select(self, row: int) -> None:
        if row < 0 or row >= len(self.items):
            return
        self._current_idx = row
        it = self.items[row]
        self.label_in.setText(it.get("label", ""))
        self.icon_in.setText(it.get("icon", ""))
        self.trigger_in.setText(it.get("trigger", ""))
        acc = it.get("accent", "neutral")
        if acc == "default":
            acc = "neutral"
        self.accent_box.setCurrentText(acc if acc in ("neutral", "lime", "amber", "cyan") else "neutral")
        cmd = (it.get("cmd") or it.get("command") or "").strip()
        self._steps = orbi_blocks.parse_command_to_chain(cmd)
        self._sync_chain_to_raw()
        self._render_chain()
        self._update_preview()

    def _new_item(self) -> None:
        self._current_idx = -1
        self.list_w.clearSelection()
        self.label_in.clear()
        self.icon_in.setText("⚡")
        self.trigger_in.clear()
        self.accent_box.setCurrentText("lime")
        self._steps = []
        self._sync_chain_to_raw()
        self._render_chain()
        self.label_in.setFocus()
        self._update_preview()

    def _update_preview(self) -> None:
        cmd = self.cmd_in.text().strip()
        if not cmd:
            self.preview_lbl.setText(
                t("Add one or more verified blocks above to build an instant offline command.", "Lisää yksi tai useampi lohko yllä.")
            )
            self.preview_lbl.setStyleSheet(
                "color: #969EAE; background: #191C24; border: 1px solid #2B3140;"
                " border-radius: 10px; padding: 7px 10px; font-size: 11px;"
            )
            return
        info = orbi_blocks.preview_chain_info(cmd, self.cfg)
        n = len(info["steps"])
        chain = "  →  ".join(info["steps"])
        if info["offline"]:
            self.preview_lbl.setText(t(f"✓ Instant offline ({n} steps):  {chain}", f"✓ Välitön offline ({n} vaihetta):  {chain}"))
            self.preview_lbl.setStyleSheet(
                "color: #B8FF00; background: #1D2808; border: 1px solid rgba(184, 255, 0, 0.34);"
                " border-radius: 10px; padding: 7px 10px; font-size: 11px; font-weight: 600;"
            )
        else:
            self.preview_lbl.setText(
                t(
                    f"⚡ Custom command ({n} step):  {chain}  ·  Tip: use OrbiTools blocks for guaranteed offline speed",
                    f"⚡ Oma komento ({n} vaihe):  {chain}",
                )
            )
            self.preview_lbl.setStyleSheet(
                "color: #FFB020; background: #2B2009; border: 1px solid rgba(255, 176, 32, 0.38);"
                " border-radius: 10px; padding: 7px 10px; font-size: 11px; font-weight: 600;"
            )

    def _save_current(self) -> None:
        cmd = self.cmd_in.text().strip()
        lbl = self.label_in.text().strip()
        if not lbl and self._steps:
            lbl = self._steps[0].label[:18]
        if not cmd:
            self.status_lbl.setText(t("Add at least one block first.", "Lisää ensin vähintään yksi lohko."))
            return
        if not lbl:
            lbl = cmd[:16]
        entry = {
            "id": (self.items[self._current_idx]["id"] if 0 <= self._current_idx < len(self.items) else f"q_{int(time.time() * 1000)}"),
            "label": lbl,
            "icon": self.icon_in.text().strip(),
            "cmd": cmd,
            "trigger": self.trigger_in.text().strip(),
            "accent": self.accent_box.currentText(),
        }
        if 0 <= self._current_idx < len(self.items):
            self.items[self._current_idx] = entry
            sel = self._current_idx
        else:
            self.items.append(entry)
            sel = len(self.items) - 1
        orbi_combos.save_quick_items(self.cfg, self.items)
        self.saved.emit()
        self._reload_list(select_idx=sel)
        self.status_lbl.setText(t(f"✓ Saved “{lbl}” to Quick Bar.", f"✓ Tallennettu “{lbl}” pikapalkkiin."))

    def _delete_current(self) -> None:
        if 0 <= self._current_idx < len(self.items):
            removed = self.items.pop(self._current_idx)
            orbi_combos.save_quick_items(self.cfg, self.items)
            self.saved.emit()
            self._reload_list(select_idx=max(0, self._current_idx - 1))
            self.status_lbl.setText(t(f"Deleted “{removed.get('label', '')}”.", f"Poistettu “{removed.get('label', '')}”."))

    def _reset_defaults(self) -> None:
        self.items = [dict(x) for x in orbi_combos.DEFAULT_QUICK_ITEMS]
        orbi_combos.save_quick_items(self.cfg, self.items)
        self.saved.emit()
        self._reload_list(select_idx=0)
        self.status_lbl.setText(t("Restored default Quick Bar buttons.", "Palautettiin oletuspikakomennot."))

    def _test_current(self) -> None:
        cmd = self.cmd_in.text().strip()
        if not cmd:
            return
        self.status_lbl.setText(t("Running test…", "Suoritetaan testiä…"))
        self.test_btn.setEnabled(False)

        def _worker():
            try:
                import fast_commands
                res = fast_commands.fast_command(cmd, self.cfg)
                msg = res or t("(Would be sent to your active AI model)", "(Lähetettäisiin aktiiviselle tekoälylle)")
            except Exception as e:
                msg = f"Error: {e}"
            QTimer.singleShot(0, self, lambda m=msg: self._finish_test(m))

        threading.Thread(target=_worker, daemon=True).start()

    def _finish_test(self, msg: str) -> None:
        self.test_btn.setEnabled(True)
        self.status_lbl.setText(f"▶ {msg[:110]}")


# ------------------------------------------------------------------ Quick Commands Bar
class QuickCommandsBar(QFrame):
    """Ranked quick-action chips + live active timers strip + Block Builder access."""

    command_triggered = Signal(str)

    def __init__(self, cfg: dict | None = None, parent=None):
        super().__init__(parent)
        self.cfg = cfg if cfg is not None else {}
        self.setObjectName("quickBar")
        self._timers: dict[str, TimerChip] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(2, 4, 2, 4)
        root.setSpacing(6)

        # Row 1: Horizontally scrollable quick-action chips + Edit button
        row1 = QHBoxLayout()
        row1.setContentsMargins(0, 0, 0, 0)
        row1.setSpacing(6)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setFixedHeight(38)
        self._scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self._chip_host = QWidget()
        self._chip_host.setStyleSheet("background: transparent;")
        self._chips_lay = QHBoxLayout(self._chip_host)
        self._chips_lay.setContentsMargins(0, 2, 0, 2)
        self._chips_lay.setSpacing(6)
        self._scroll.setWidget(self._chip_host)
        row1.addWidget(self._scroll, 1)

        self.edit_btn = QPushButton(t("✎ Blocks", "✎ Lohkot"))
        self.edit_btn.setObjectName("quickEditBtn")
        self.edit_btn.setCursor(Qt.PointingHandCursor)
        self.edit_btn.setToolTip(
            t("Open Block-Based Quick Bar Builder & Custom Commands", "Avaa lohkopohjainen pikakomentojen rakentaja")
        )
        self.edit_btn.clicked.connect(self.open_builder)
        row1.addWidget(self.edit_btn, 0, Qt.AlignVCenter)
        root.addLayout(row1)

        # Row 2: Active Timers & Delayed Actions (auto-hides when empty)
        self._timer_row = QFrame()
        self._timer_row.setStyleSheet("background: transparent; border: none;")
        self._timer_lay = QHBoxLayout(self._timer_row)
        self._timer_lay.setContentsMargins(0, 0, 0, 0)
        self._timer_lay.setSpacing(6)
        self._timer_lay.addStretch()
        self._timer_row.hide()
        root.addWidget(self._timer_row)

        self.rebuild_chips()

    def rebuild_chips(self) -> None:
        while self._chips_lay.count():
            item = self._chips_lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        items = orbi_combos.load_quick_items(self.cfg)
        ranked = orbi_combos.ranked_quick_items(self.cfg, items)
        for it in ranked:
            ico = (it.get("icon") or "").strip()
            lbl = (it.get("label") or "").strip()
            cmd = (it.get("cmd") or it.get("command") or "").strip()
            if not cmd:
                continue
            acc = it.get("accent", "neutral")
            btn = QPushButton(f"{ico} {lbl}".strip() if ico else lbl)
            btn.setObjectName("quickChipAccent" if acc == "lime" else "quickChip")
            btn.setCursor(Qt.PointingHandCursor)
            tip = cmd
            if it.get("trigger"):
                tip += f"\nVoice: “{it['trigger']}”"
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _=False, c=cmd: self.command_triggered.emit(c))
            self._chips_lay.addWidget(btn)
        self._chips_lay.addStretch()

    def record_use(self, cmd: str) -> None:
        orbi_combos.record_quick_usage(self.cfg, cmd)

    def open_builder(self) -> None:
        dlg = QuickBarBuilderDialog(self.cfg, self.window())
        dlg.saved.connect(self.rebuild_chips)
        dlg.exec()
        self.rebuild_chips()

    def add_timer(self, tid: str, label: str, remaining_sec: int, on_cancel=None) -> None:
        if tid in self._timers:
            self.remove_timer(tid)
        chip = TimerChip(tid, label, remaining_sec, self._timer_row)

        def _on_cancel(t_id: str) -> None:
            self.remove_timer(t_id)
            if on_cancel:
                try:
                    on_cancel(t_id)
                except Exception:
                    pass

        chip.cancelled.connect(_on_cancel)
        self._timers[tid] = chip
        self._timer_lay.insertWidget(max(0, self._timer_lay.count() - 1), chip)
        self._timer_row.show()

    def remove_timer(self, tid: str) -> None:
        chip = self._timers.pop(tid, None)
        if chip is not None:
            chip.hide()
            chip.deleteLater()
        if not self._timers:
            self._timer_row.hide()
