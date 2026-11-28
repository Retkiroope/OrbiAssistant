"""ui_orb.py — Upgraded spring-physics Orbi ring widget for Windows & macOS (PySide6).
Drop-in compatible with existing Orb(level_fn, on_press, on_release) constructor.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

import orbi_motion as motion
from lang import t
from theme import AMBER, BLUE, LIME, RED

ORB_SIZE = 184
ANDROID_LIME = "#A3E635"
ANDROID_CYAN = "#22AFC4"
ANDROID_AMBER = "#F59E0B"
STATE_COLORS = {
    "idle": ANDROID_LIME,
    "listening": ANDROID_LIME,
    "thinking": ANDROID_AMBER,
    "speaking": ANDROID_CYAN,
    "error": RED,
}
STATE_SPEEDS = {
    "idle": 34.0,
    "listening": 118.0,
    "thinking": 275.0,
    "speaking": 148.0,
    "error": 14.0,
}


class Orb(QWidget):
    """Fluid spinning Orbi ring with spring physics and smooth velocity inertia."""

    ACTIVE_MS = 16  # 60 fps while interacting or speaking
    IDLE_MS = 33    # 30 fps low-CPU idle breathing

    def __init__(self, level_fn, on_press, on_release, parent=None):
        super().__init__(parent)
        self.setFixedSize(ORB_SIZE, ORB_SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setToolTip(t("Hold to talk", "Pidä pohjassa ja puhu"))

        self.level_fn = level_fn
        self.on_press = on_press
        self.on_release = on_release

        self.state = "idle"
        self.loaded = False
        self.t = 0.0
        self.level = 0.0
        self.spin = 0.0
        self._spin_vel = 18.0
        self._ready_flash = 0.0

        # Tactile hover & press spring state
        self._hovered = False
        self._pressed = False
        self._scale = 1.0
        self._scale_vel = 0.0

        # Floating-point RGB color state (no stepped int truncation)
        base = QColor(LIME)
        self._rgb = [float(base.red()), float(base.green()), float(base.blue())]
        self._last_tick = time.perf_counter()

        self.timer = QTimer(self, timeout=self._tick)
        self.timer.start(self.ACTIVE_MS)

    def set_state(self, state: str) -> None:
        if state in STATE_COLORS:
            self.state = state

    def set_loaded(self, loaded: bool = True) -> None:
        if loaded and not self.loaded:
            self._ready_flash = 1.0
        self.loaded = loaded
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.on_press()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._pressed = False
            self.on_release()

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, max(0.001, now - self._last_tick))
        self._last_tick = now
        self.t += dt

        if self._ready_flash > 0.0:
            self._ready_flash = max(0.0, self._ready_flash - dt * 0.9)

        # Smooth mic audio level
        target_lvl = float(self.level_fn()) if self.state == "listening" else 0.0
        self.level += (target_lvl - self.level) * (1.0 - math.exp(-dt / 0.042))

        # Smooth angular velocity inertia
        target_speed = STATE_SPEEDS[self.state]
        if self.state == "idle" and not self.loaded:
            target_speed = 18.0
        k_vel = 1.0 - math.exp(-dt / motion.ORB_INERTIA_SEC)
        self._spin_vel += (target_speed - self._spin_vel) * k_vel
        if not motion.REDUCED_MOTION:
            self.spin = (self.spin + self._spin_vel * dt) % 360.0

        # Critically damped spring for tactile press/hover scale
        target_scale = motion.ORB_PRESS_SCALE if self._pressed else (1.035 if self._hovered else 1.0)
        stiffness = motion.ORB_SPRING_STIFFNESS
        damping = 2.0 * math.sqrt(stiffness) * 0.82
        accel = (target_scale - self._scale) * stiffness - self._scale_vel * damping
        self._scale_vel += accel * dt
        self._scale += self._scale_vel * dt

        # Smooth floating-point RGB transition
        tgt = QColor(STATE_COLORS[self.state])
        k_col = 1.0 - math.exp(-dt / 0.14)
        self._rgb[0] += (tgt.red() - self._rgb[0]) * k_col
        self._rgb[1] += (tgt.green() - self._rgb[1]) * k_col
        self._rgb[2] += (tgt.blue() - self._rgb[2]) * k_col

        self.update()
        settling = abs(self._scale - target_scale) > 0.001 or abs(self._scale_vel) > 0.01
        want = self.ACTIVE_MS if (self.state != "idle" or self._ready_flash > 0 or settling) else self.IDLE_MS
        if self.timer.interval() != want:
            self.timer.setInterval(want)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(self.width() / 230.0, self.height() / 230.0)
        cx, cy = 115.0, 115.0
        r, g_ch, b = int(self._rgb[0]), int(self._rgb[1]), int(self._rgb[2])
        flash = self._ready_flash

        if self.state == "idle":
            pulse = 0.025 * math.sin(self.t * 1.9) + flash * 0.08
            bright = (0.86 if self.loaded else 0.42) + flash * 0.34
        elif self.state == "listening":
            pulse = 0.035 + self.level * 0.21
            bright = 1.08
        elif self.state == "thinking":
            pulse = 0.028 * math.sin(self.t * 5.6)
            bright = 1.0
        elif self.state == "speaking":
            cadence = abs(math.sin(self.t * 7.2)) * abs(math.sin(self.t * 2.4 + 0.9))
            pulse = 0.04 + 0.095 * cadence
            bright = 1.06
        else:
            pulse, bright = 0.0, 0.88

        bright *= motion.ORB_GLOW_INTENSITY

        def c(alpha: float, boost: int = 0) -> QColor:
            return QColor(
                min(255, r + boost),
                min(255, g_ch + boost),
                min(255, b + boost),
                int(max(0, min(255, alpha * bright))),
            )

        rr = 60.0 * (1.0 + pulse) * self._scale

        # Layered radial ambient glow
        halo_r = rr * (1.82 + flash * 0.24)
        grad = QRadialGradient(QPointF(cx, cy), halo_r)
        grad.setColorAt(0.0, c(22))
        grad.setColorAt(0.45, c(74 if self.loaded else 34))
        grad.setColorAt(0.74, c(36 if self.loaded else 14))
        grad.setColorAt(1.0, c(0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawEllipse(QPointF(cx, cy), halo_r, halo_r)

        # Dual harmonic listening ripples
        if self.state == "listening":
            for idx in range(2):
                phase = (self.t * 1.45 + idx * 0.5) % 1.0
                rip_r = rr + 12.0 + phase * (30.0 + self.level * 22.0)
                alpha = (1.0 - phase) * (95.0 + self.level * 145.0)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(c(alpha, boost=30), 2.2 - phase * 0.8))
                p.drawEllipse(QPointF(cx, cy), rip_r, rip_r)

        # Hollow #0F1115 obsidian cockpit core
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 17, 21, 240))
        p.drawEllipse(QPointF(cx, cy), rr - 8.5, rr - 8.5)

        # Main neon-lime / state conical outer ring
        ring_w = 15.5 * self._scale
        cg = QConicalGradient(QPointF(cx, cy), -self.spin)
        cg.setColorAt(0.00, c(255, boost=82))
        cg.setColorAt(0.14, c(242, boost=28))
        cg.setColorAt(0.46, c(155))
        cg.setColorAt(0.76, c(110))
        cg.setColorAt(0.92, c(215, boost=24))
        cg.setColorAt(1.00, c(255, boost=82))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(cg, ring_w, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QPointF(cx, cy), rr, rr)

        # Android companion signature: embedded #22AFC4 cyan inner ring (counter-rotating shimmer)
        inner_r = rr - ring_w * 0.62
        cyan_col = QColor(34, 175, 196, int(max(0, min(255, 205 * bright))))
        cyan_soft = QColor(34, 175, 196, int(max(0, min(255, 85 * bright))))
        ig = QConicalGradient(QPointF(cx, cy), self.spin * 0.85)
        ig.setColorAt(0.00, cyan_col)
        ig.setColorAt(0.35, cyan_soft)
        ig.setColorAt(0.70, cyan_col)
        ig.setColorAt(1.00, cyan_col)
        p.setPen(QPen(ig, 3.2 * self._scale, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # Outer orbital accents
        orbit_r = rr + 16.5
        orect = QRectF(cx - orbit_r, cy - orbit_r, orbit_r * 2, orbit_r * 2)
        p.setPen(QPen(c(165, boost=45), 2.4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(orect, int(self.spin * 16), int(72 * 16))
        p.setPen(QPen(QColor(34, 175, 196, int(max(0, min(255, 130 * bright)))), 1.8, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(orect, int((-self.spin * 0.65 + 180) * 16), int(54 * 16))
