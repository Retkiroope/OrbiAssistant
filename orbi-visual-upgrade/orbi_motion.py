"""orbi_motion.py — Unified PySide6 motion constants and animation helpers.
Synced directly from your Orbi Desktop Studio tuning settings.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import QGraphicsOpacityEffect, QScrollArea, QWidget

# Tuned Motion Constants (synced from Orbi Studio)
ORB_INERTIA_SEC = 0.14
ORB_SPRING_STIFFNESS = 240.0
ORB_PRESS_SCALE = 0.93
ORB_GLOW_INTENSITY = 1.00
DRAWER_DURATION_MS = 240
SMOOTH_SCROLL_MS = 200
REDUCED_MOTION = False


def duration(ms: int) -> int:
    """Return 1ms when reduced motion is enabled so state updates stay instant."""
    return 1 if REDUCED_MOTION else max(1, int(ms))


def fade_in_widget(widget: QWidget, ms: int = 210, start: float = 0.0) -> QPropertyAnimation | None:
    """Smooth OutExpo opacity reveal that cleans up its graphics effect on finish
    so Qt subpixel text stays crisp on Windows and macOS."""
    if REDUCED_MOTION:
        widget.setGraphicsEffect(None)
        return None
    eff = QGraphicsOpacityEffect(widget)
    eff.setOpacity(start)
    widget.setGraphicsEffect(eff)

    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(duration(ms))
    anim.setStartValue(start)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutExpo)

    def _cleanup() -> None:
        try:
            widget.setGraphicsEffect(None)
        except RuntimeError:
            pass

    anim.finished.connect(_cleanup)
    anim.start()
    widget._orbi_fade_anim = anim
    return anim


def animate_height(widget: QWidget, target_height: int, ms: int = 200) -> QPropertyAnimation:
    """Smooth accordion expand/collapse for Thinking blocks and Live Activity Steps."""
    anim = QPropertyAnimation(widget, b"maximumHeight", widget)
    anim.setDuration(duration(ms))
    anim.setStartValue(widget.height())
    anim.setEndValue(max(0, target_height))
    anim.setEasingCurve(QEasingCurve.OutExpo)
    anim.start()
    widget._orbi_height_anim = anim
    return anim


def smooth_scroll_to_bottom(scroll_area: QScrollArea, ms: int = SMOOTH_SCROLL_MS) -> None:
    """Ease scroll bar smoothly to the bottom instead of snapping abruptly."""
    bar = scroll_area.verticalScrollBar()
    end_val = bar.maximum()
    if REDUCED_MOTION or abs(end_val - bar.value()) < 4:
        bar.setValue(end_val)
        return

    existing = getattr(scroll_area, "_orbi_scroll_anim", None)
    if existing is not None:
        existing.stop()

    anim = QPropertyAnimation(bar, b"value", scroll_area)
    anim.setDuration(duration(ms))
    anim.setStartValue(bar.value())
    anim.setEndValue(end_val)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.start()
    scroll_area._orbi_scroll_anim = anim
