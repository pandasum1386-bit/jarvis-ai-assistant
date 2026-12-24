"""Custom Iron Man HUD widgets for J.A.R.V.I.S."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "NOMINAL": QColor(0, 229, 255),
    "THINKING": QColor(92, 225, 255),
    "SCANNING": QColor(255, 184, 0),
    "EXECUTING": QColor(0, 245, 160),
    "LISTENING": QColor(120, 170, 255),
    "SPEAKING": QColor(0, 255, 202),
    "ERROR": QColor(255, 77, 77),
}


class ArcReactorWidget(QWidget):
    """Animated holographic Arc Reactor core driven by JARVIS state."""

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
        self._timer.setInterval(33)  # ~30 FPS smooth animation
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_state(self, state: str) -> None:
        self._state = state.upper() if state else "NOMINAL"
        self.update()

    def set_watching(self, watching: bool) -> None:
        self._watching = bool(watching)
        self.update()

    def state(self) -> str:
        return self._state

    def _tick(self) -> None:
        speed = 1.1
        if self._state in ("THINKING", "EXECUTING"):
            speed = 3.2
        elif self._state == "SCANNING":
            speed = 4.6
        elif self._state == "LISTENING":
            speed = 2.4
        self._angle = (self._angle + speed) % 360.0
        self._pulse = (self._pulse + 0.08 * (1.5 if speed > 2 else 1.0)) % (math.pi * 2)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        dim = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        r = dim * 0.44

        color = STATE_COLORS.get(self._state, STATE_COLORS["NOMINAL"])
        pulse_val = (math.sin(self._pulse) + 1.0) * 0.5  # 0..1

        # Outer radial halo glow
        glow = QRadialGradient(QPointF(cx, cy), r * 1.18)
        glow_col = QColor(color)
        glow_col.setAlpha(int(65 + pulse_val * 45))
        glow.setColorAt(0.0, glow_col)
        glow.setColorAt(0.55, QColor(color.red(), color.green(), color.blue(), 28))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), r * 1.18, r * 1.18)

        # Dark armored ring base
        painter.setBrush(QColor(6, 15, 25, 210))
        painter.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 120), 1.5))
        painter.drawEllipse(QPointF(cx, cy), r, r)

        # Rotating dashed outer holographic ring
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle)
        pen_dash = QPen(QColor(color.red(), color.green(), color.blue(), 200), max(2.0, r * 0.04))
        pen_dash.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen_dash)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        outer_rect = QRectF(-r * 0.90, -r * 0.90, r * 1.80, r * 1.80)
        for i in range(6):
            painter.drawArc(outer_rect, int((i * 60 + 8) * 16), int(38 * 16))
        painter.restore()

        # Counter-rotating inner coil ring
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._angle * 1.4)
        pen_mid = QPen(QColor(color.red(), color.green(), color.blue(), 230), max(3.5, r * 0.09))
        painter.setPen(pen_mid)
        mid_rect = QRectF(-r * 0.67, -r * 0.67, r * 1.34, r * 1.34)
        for i in range(10):
            painter.drawArc(mid_rect, int((i * 36 + 5) * 16), int(22 * 16))
        painter.restore()

        # Core bright ring
        core_r = r * (0.36 + pulse_val * 0.03)
        core_grad = QRadialGradient(QPointF(cx, cy), core_r * 1.25)
        core_grad.setColorAt(0.0, QColor(240, 255, 255, 255))
        core_grad.setColorAt(0.45, QColor(color.red(), color.green(), color.blue(), 235))
        core_grad.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
        painter.setBrush(core_grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), core_r * 1.25, core_r * 1.25)

        painter.setBrush(QColor(235, 252, 255, 245))
        painter.setPen(QPen(color, max(1.5, r * 0.03)))
        painter.drawEllipse(QPointF(cx, cy), core_r * 0.56, core_r * 0.56)

        # Always-watching optical scanner ring indicator
        if self._watching:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(self._angle * 2.1)
            watch_pen = QPen(QColor(255, 196, 0, int(170 + pulse_val * 70)), max(2.0, r * 0.055))
            watch_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(watch_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            watch_rect = QRectF(-r * 1.04, -r * 1.04, r * 2.08, r * 2.08)
            painter.drawArc(watch_rect, 0, 75 * 16)
            painter.drawArc(watch_rect, 180 * 16, 75 * 16)
            painter.restore()

        if self._show_label and dim >= 110:
            painter.setPen(QColor(color.red(), color.green(), color.blue(), 235))
            font = QFont("Consolas", max(7, int(dim * 0.055)), QFont.Weight.Bold)
            painter.setFont(font)
            label_rect = QRectF(0, h - 22, w, 20)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self._state)
