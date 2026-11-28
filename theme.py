# theme.py - Jarvis's look. The shared look of all apps lives in
# AHK\shared\ui_theme.py; only Jarvis's own extra rules go here.
import os
import sys


def _find_shared():
    """Walk up from this file to the AHK folder and put shared/ on the import path."""
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        d = os.path.dirname(d)
        s = os.path.join(d, "shared")
        if os.path.exists(os.path.join(s, "ui_theme.py")) or os.path.exists(os.path.join(s, "ui_theme.pyc")):
            if s not in sys.path:
                sys.path.insert(0, s)
            return
    raise ImportError("shared\\ui_theme.py was not found in the AHK folder. "
                      "It holds the look of every app - put the shared folder back next to this app.")


_find_shared()
from ui_theme import *            # noqa: E402,F401,F403  colours, font(), qc(), STYLE ...
from ui_theme import STYLE as BASE_STYLE, app_badge as _shared_app_badge   # noqa: E402
from window_tools import dark_title_bar as _dark_title_bar   # noqa: E402  shared dark Windows title bar

EMBEDDING = []      # non-empty while ui_side_panel builds a page: no own title bar (no native window) then


def dark_title_bar(widget):
    if EMBEDDING:
        return
    _dark_title_bar(widget)


def app_badge(app, size=22):
    """Use Orbi's glowing icon.ico inside Orbi headers instead of the old purple letter badge."""
    if app in ("orbi", "jarvis"):
        ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
        if os.path.exists(ico):
            from PySide6.QtCore import Qt
            from PySide6.QtGui import QIcon
            from PySide6.QtWidgets import QLabel
            lbl = QLabel()
            lbl.setFixedSize(size, size)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("background: transparent; border: none;")
            pm = QIcon(ico).pixmap(size * 2, size * 2)
            lbl.setPixmap(pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            return lbl
    return _shared_app_badge(app, size)


# ---------------------------------------------------------------- look: Classic / Modern (26 Nov)
# Classic = the look up to 26 Nov, kept exactly as it was so the user can switch back.
# Modern  = softer 2026 style: deeper background, rounder cards, more air, chat bubbles that fade in,
#           side panels that slide open. Same dark + lime brand.
# Picked in Settings > LOOK (config "look"); env ORBI_LOOK=classic|modern wins (used by look_preview.py).
# Colours are read when a module imports them, so a change shows fully after Orbi restarts.
LOOKS = ("modern", "classic")


def _read_look():
    v = os.environ.get("ORBI_LOOK", "").strip().lower()
    if v in LOOKS:
        return v
    try:
        import json
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"), encoding="utf-8") as f:
            v = str(json.load(f).get("look", "modern")).lower()
    except Exception:
        v = "modern"
    return v if v in LOOKS else "modern"


LOOK = _read_look()


def modern() -> bool:
    return LOOK == "modern"


_CLASSIC = {"BG": BG, "CARD": CARD, "CARD_HI": CARD_HI, "BORDER": BORDER, "TEXT": TEXT, "MUTED": MUTED}
if modern():
    BG, CARD, CARD_HI, BORDER, TEXT, MUTED = "#0d0e11", "#16181c", "#1e2126", "#262a31", "#f1f3f5", "#959ba6"
    # the shared stylesheet was made with the Classic colours: swap them for the Modern ones
    for _k in ("BG", "CARD", "CARD_HI", "BORDER", "TEXT", "MUTED"):
        BASE_STYLE = BASE_STYLE.replace(_CLASSIC[_k], globals()[_k])
SURFACE = "#121418" if modern() else "#18191d"      # side panel / toolbar background

STYLE = BASE_STYLE + f"""
QWidget {{ font-family: 'Segoe UI'; }}
QFrame#card QWidget#chatInner, QFrame#card QWidget#qt_scrollarea_vcontainer {{ background: transparent; }}
QPushButton {{ padding: 5px 10px; font-size: 12px; }}
QPushButton#primary {{ font-size: 13px; padding: 8px 16px; }}
QPushButton#danger {{ padding: 8px 16px; }}
QPushButton#icon {{ padding: 5px 9px; }}
QLineEdit {{ padding: 7px 10px; font-size: 14px; font-weight: 400; }}
QPlainTextEdit {{ background: {CARD}; color: {TEXT}; border: 2px solid {BORDER}; border-radius: 10px;
                  padding: 4px 6px; font-size: 14px; selection-background-color: {LIME}; selection-color: #101010; }}
QPlainTextEdit:focus {{ border-color: {LIME}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 8px 2px 8px 0; border: none; }}
QScrollBar::handle:vertical {{ background: #333741; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: #4a505e; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; border: none; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QMenu::item {{ padding: 7px 22px 7px 26px; }}
QPushButton#modelBtn {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px;
                        padding: 0 11px; min-height: 28px; max-height: 28px; font-size: 12px; font-weight: 700; }}
QPushButton#modelBtn:hover {{ background: {CARD_HI}; border-color: #3d4049; }}
QPushButton#costChip {{ background: transparent; border: 1px solid #25272d; border-radius: 8px;
                        padding: 0 9px; min-height: 28px; max-height: 28px; font-size: 11px; font-weight: 600; color: {MUTED}; }}
QPushButton#costChip:hover {{ border-color: #3d4049; color: {TEXT}; background: {CARD}; }}
QFrame#topBarGroup {{ background: #18191d; border: 1px solid #26282f; border-radius: 9px; }}
QFrame#topBarGroup QPushButton {{ background: transparent; border: none; border-radius: 6px;
                                  padding: 0 8px; min-height: 24px; max-height: 24px;
                                  font-size: 11px; font-weight: 600; color: {MUTED}; }}
QFrame#topBarGroup QPushButton:hover {{ background: {CARD_HI}; color: {TEXT}; }}
QFrame#topBarGroup QPushButton#talkKey {{ background: #202228; border: 1px solid #32353d;
                                          border-radius: 6px; padding: 0 8px; font-size: 11px;
                                          font-weight: 700; color: {TEXT}; }}
QFrame#topBarGroup QPushButton#talkKey:hover {{ border-color: #4a4e59; background: #282b33; }}
QPushButton#talkKey {{ background: #17181c; border: 1px solid #3a3d44; border-bottom-width: 2px;
                       border-radius: 7px; padding: 3px 9px; font-size: 11px; font-weight: 800; color: {TEXT}; }}
QPushButton#talkKey:hover {{ border-color: {MUTED}; }}
QFrame#stepsPill {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#stepsPill[running="true"] {{ border-color: #5a4318; background: #1d1a14; }}
QFrame#stepsPill QPushButton {{ background: transparent; border: none; padding: 3px 10px;
                                font-size: 11px; font-weight: 700; color: {MUTED}; min-height: 20px; }}
QFrame#stepsPill QPushButton:hover {{ color: {TEXT}; }}
QFrame#stepsPill QPushButton#stepsPopBtn {{ padding: 3px 8px; border-left: 1px solid {BORDER};
                                            border-top-left-radius: 0; border-bottom-left-radius: 0;
                                            border-top-right-radius: 11px; border-bottom-right-radius: 11px; }}
QFrame#stepsPill QPushButton#stepsPopBtn:hover {{ background: {CARD_HI}; color: {LIME}; }}
QFrame#activityCard {{ background: #18191d; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#stepRow {{ background: transparent; border-radius: 7px; }}
QFrame#stepRow:hover {{ background: #212329; }}
QFrame#stepPopupCard {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#stepPopupCard:hover {{ border-color: #3a3d46; }}
"""

# side panel (Settings / Chats / Live Steps ... open beside the chat, 26 Nov) - both looks
STYLE += f"""
QFrame#sidePanel {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#sidePanel QLabel#panelTitle {{ background: transparent; color: {TEXT}; font-size: 13px; font-weight: 700; }}
QFrame#sidePanel QPushButton#panelClose {{ background: transparent; border: none; color: {MUTED};
                                           font-size: 15px; padding: 0; min-width: 28px; max-width: 28px;
                                           min-height: 28px; max-height: 28px; border-radius: 8px; }}
QFrame#sidePanel QPushButton#panelClose:hover {{ background: {CARD_HI}; color: {TEXT}; }}
QFrame#panelHead {{ background: transparent; border: none; border-bottom: 1px solid {BORDER};
                    border-top-left-radius: 12px; border-top-right-radius: 12px; }}
"""

if modern():
    STYLE += f"""
QWidget {{ font-family: 'Segoe UI Variable Text', 'Segoe UI'; }}
QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 18px; }}
QLabel#title {{ color: {MUTED}; font-size: 11px; font-weight: 600; letter-spacing: 1.4px; }}
QPushButton {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 11px;
               padding: 6px 13px; font-size: 12px; font-weight: 600; }}
QPushButton:hover {{ background: #262a31; border-color: #333842; }}
QPushButton:pressed {{ background: #2d323a; }}
QPushButton#primary {{ background: {LIME}; color: #0b0c0e; border: none; border-radius: 12px;
                       padding: 8px 18px; font-size: 13px; font-weight: 700; }}
QPushButton#primary:hover {{ background: #c8ff3d; }}
QPushButton#primary:pressed {{ background: #a3e600; }}
QPushButton#icon {{ border-radius: 10px; }}
QPushButton#iconBtn {{ border-radius: 10px; }}
QLineEdit {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; padding: 8px 12px; }}
QLineEdit:focus {{ border-color: rgba(182, 255, 0, 0.55); }}
QPlainTextEdit {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 16px; padding: 6px 10px; }}
QPlainTextEdit:focus {{ border-color: rgba(182, 255, 0, 0.55); background: #181b20; }}
QComboBox {{ border-radius: 10px; padding: 6px 12px; }}
QMenu {{ background: #17191d; border: 1px solid {BORDER}; border-radius: 12px; padding: 6px; }}
QMenu::item {{ padding: 8px 24px 8px 26px; border-radius: 8px; }}
QMenu::item:selected {{ background: #23272e; color: {LIME}; }}
QPushButton#modelBtn {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; padding: 0 13px; }}
QPushButton#modelBtn:hover {{ background: {CARD_HI}; border-color: #363b45; }}
QPushButton#costChip {{ border: 1px solid {BORDER}; border-radius: 14px; padding: 0 11px; }}
QFrame#topBarGroup {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#topBarGroup QPushButton {{ border-radius: 10px; }}
QFrame#topBarGroup QPushButton#talkKey {{ background: #22262c; border: 1px solid #343944; border-radius: 8px; }}
QFrame#stepsPill {{ border-radius: 14px; }}
QFrame#activityCard {{ background: {SURFACE}; border-radius: 16px; }}
QFrame#stepPopupCard {{ border-radius: 14px; }}
QFrame#sidePanel {{ border-radius: 18px; }}
QFrame#panelHead {{ border-top-left-radius: 18px; border-top-right-radius: 18px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 10px 3px 10px 0; border: none; }}
QScrollBar::handle:vertical {{ background: #333741; border-radius: 3px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: #4a505e; }}
QFrame#segment, QFrame#segmentSmall {{ border-radius: 13px; }}
QFrame#segment QPushButton:checked, QFrame#segmentSmall QPushButton:checked {{ border-radius: 10px; }}
QToolTip {{ background: #17191d; color: {TEXT}; border: 1px solid {BORDER}; border-radius: 8px; padding: 5px 8px; }}
"""

# ORBI_VISUAL_UPGRADE_THEME
try:
    import theme_modern_patch as _orbi_tmp
    STYLE = STYLE + _orbi_tmp.EXTRA_STYLE
except Exception:
    pass
