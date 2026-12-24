"""Custom Iron Man Mark-85 HUD widgets for J.A.R.V.I.S. (with low-CPU adaptive rendering)."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "NOMINAL": QColor(0, 229, 255),
    "THINKING": QColor(110, 232, 255),
    "SCANNING": QColor(255, 190, 26),
    "EXECUTING": QColor(0, 245, 160),
    "LISTENING": QColor(102, 163, 255),
    "SPEAKING": QColor(0, 255, 204),
    "ERROR": QColor(255, 82, 82),
}


class ArcReactorWidget(QWidget):
    """Animated holographic Arc Reactor core with adaptive low-CPU frame pacing."""

    def __init__(self, parent: QWidget | None = None, size: int = 190, show_label: bool = True) -> None:
        super().__init__(parent)
        self._state = "NOMINAL"
        self._watching = False
        self._angle = 0.0
        self._pulse = 0.0
        self._show_label = show_label
        self.setMinimumSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._timer = QTimer(self)
        self._timer.setInterval(50)  # 20 FPS idle for low CPU
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_state(self, state: str) -> None:
        self._state = state.upper() if state else "NOMINAL"
        # Smoothly speed up only while actively working; stay cool & low-CPU when idle
        target_ms = 50 if self._state == "NOMINAL" else 33
        if self._timer.interval() != target_ms:
            self._timer.setInterval(target_ms)
        if self.isVisible():
            self.update()

    def set_watching(self, watching: bool) -> None:
        self._watching = bool(watching)
        if self.isVisible():
            self.update()

    def state(self) -> str:
        return self._state

    def _tick(self) -> None:
        # Skip animation math and repaints completely when hidden!
        if not self.isVisible():
            return
        speed = 0.9
        if self._state in ("THINKING", "EXECUTING", "SPEAKING"):
            speed = 2.9
        elif self._state == "SCANNING":
            speed = 4.2
        elif self._state == "LISTENING":
            speed = 2.2
        self._angle = (self._angle + speed) % 360.0
        self._pulse = (self._pulse + 0.09 * (1.4 if speed > 2 else 1.0)) % (math.pi * 2)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        dim = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        r = dim * 0.43

        color = STATE_COLORS.get(self._state, STATE_COLORS["NOMINAL"])
        pulse_val = (math.sin(self._pulse) + 1.0) * 0.5  # 0..1

        # Outer radial halo glow
        glow = QRadialGradient(QPointF(cx, cy), r * 1.24)
        glow_col = QColor(color)
        glow_col.setAlpha(int(62 + pulse_val * 48))
        glow.setColorAt(0.0, glow_col)
        glow.setColorAt(0.55, QColor(color.red(), color.green(), color.blue(), 24))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), r * 1.24, r * 1.24)

        # Dark obsidian-glass armored housing
        housing = QRadialGradient(QPointF(cx, cy - r * 0.2), r * 1.1)
        housing.setColorAt(0.0, QColor(12, 30, 48, 225))
        housing.setColorAt(1.0, QColor(4, 11, 20, 238))
        painter.setBrush(housing)
        painter.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 135), 1.4))
        painter.drawEllipse(QPointF(cx, cy), r, r)

        # Subtle HUD degree tick marks (large widget only)
        if dim >= 110:
            painter.save()
            painter.translate(cx, cy)
            tick_pen = QPen(QColor(color.red(), color.green(), color.blue(), 95), 1.0)
            painter.setPen(tick_pen)
            for i in range(24):
                ang = i * 15
                painter.save()
                painter.rotate(ang)
                inner = r * (0.91 if i % 3 == 0 else 0.94)
                painter.drawLine(QPointF(0, -inner), QPointF(0, -r * 0.985))
                painter.restore()
            painter.restore()

        # Rotating dashed outer holographic ring
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle)
        pen_dash = QPen(QColor(color.red(), color.green(), color.blue(), 205), max(1.8, r * 0.036))
        pen_dash.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen_dash)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        outer_rect = QRectF(-r * 0.86, -r * 0.86, r * 1.72, r * 1.72)
        for i in range(6):
            painter.drawArc(outer_rect, int((i * 60 + 8) * 16), int(38 * 16))
        painter.restore()

        # Counter-rotating inner coil ring (10 Mark-VII segments)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._angle * 1.35)
        pen_mid = QPen(QColor(color.red(), color.green(), color.blue(), 235), max(3.2, r * 0.088))
        painter.setPen(pen_mid)
        mid_rect = QRectF(-r * 0.64, -r * 0.64, r * 1.28, r * 1.28)
        for i in range(10):
            painter.drawArc(mid_rect, int((i * 36 + 5) * 16), int(22 * 16))
        painter.restore()

        # Core bright plasma ring
        core_r = r * (0.37 + pulse_val * 0.035)
        core_grad = QRadialGradient(QPointF(cx, cy), core_r * 1.3)
        core_grad.setColorAt(0.0, QColor(246, 255, 255, 255))
        core_grad.setColorAt(0.42, QColor(color.red(), color.green(), color.blue(), 240))
        core_grad.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
        painter.setBrush(core_grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), core_r * 1.3, core_r * 1.3)

        painter.setBrush(QColor(238, 253, 255, 250))
        painter.setPen(QPen(color, max(1.4, r * 0.028)))
        painter.drawEllipse(QPointF(cx, cy), core_r * 0.54, core_r * 0.54)

        # Smart Screen Watch optical scanner arc (subtle amber ring)
        if self._watching:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(self._angle * 1.9)
            watch_pen = QPen(QColor(255, 198, 26, int(175 + pulse_val * 65)), max(2.0, r * 0.052))
            watch_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(watch_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            watch_rect = QRectF(-r * 1.07, -r * 1.07, r * 2.14, r * 2.14)
            painter.drawArc(watch_rect, 0, 68 * 16)
            painter.drawArc(watch_rect, 180 * 16, 68 * 16)
            painter.restore()

        if self._show_label and dim >= 110:
            painter.setPen(QColor(color.red(), color.green(), color.blue(), 240))
            font = QFont("Segoe UI", max(7, int(dim * 0.05)), QFont.Weight.Bold)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
            painter.setFont(font)
            label_rect = QRectF(0, h - 22, w, 20)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self._state)
