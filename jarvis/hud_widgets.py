"""Custom Iron Man Mark-85 holographic HUD widgets with silky-smooth adaptive animation."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "NOMINAL": QColor(0, 229, 255),
    "AGENT": QColor(0, 245, 160),
    "THINKING": QColor(110, 232, 255),
    "SCANNING": QColor(255, 190, 26),
    "EXECUTING": QColor(0, 245, 160),
    "LISTENING": QColor(102, 163, 255),
    "SPEAKING": QColor(0, 255, 204),
    "ERROR": QColor(255, 82, 82),
}


class ArcReactorWidget(QWidget):
    """Animated Iron Man Mark-85 Arc Reactor with 60 FPS active motion and 0% CPU when hidden."""

    def __init__(self, parent: QWidget | None = None, size: int = 190, show_label: bool = True) -> None:
        super().__init__(parent)
        self._state = "NOMINAL"
        self._watching = False
        self._agent_on = False
        self._angle = 0.0
        self._pulse = 0.0
        self._show_label = show_label
        self.setMinimumSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # Smooth 30 FPS idle
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_state(self, state: str) -> None:
        self._state = state.upper() if state else "NOMINAL"
        target_ms = 33 if self._state == "NOMINAL" else 16  # Silky 60 FPS when active
        if self._timer.interval() != target_ms:
            self._timer.setInterval(target_ms)
        if self.isVisible():
            self.update()

    def set_watching(self, watching: bool) -> None:
        self._watching = bool(watching)
        if self.isVisible():
            self.update()

    def set_agent_mode(self, enabled: bool) -> None:
        self._agent_on = bool(enabled)
        if self.isVisible():
            self.update()

    def state(self) -> str:
        return self._state

    def _tick(self) -> None:
        if not self.isVisible():
            return
        dt_scale = self._timer.interval() / 33.0
        speed = 0.95
        if self._state in ("THINKING", "EXECUTING", "SPEAKING"):
            speed = 2.6
        elif self._state == "SCANNING":
            speed = 3.8
        elif self._state == "LISTENING":
            speed = 2.0
        elif self._agent_on:
            speed = 1.45
        self._angle = (self._angle + speed * dt_scale) % 360.0
        self._pulse = (self._pulse + 0.085 * dt_scale * (1.35 if speed > 1.8 else 1.0)) % (math.pi * 2)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        dim = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        r = dim * 0.42

        base_color = STATE_COLORS.get(self._state, STATE_COLORS["NOMINAL"])
        if self._state == "NOMINAL" and self._agent_on:
            base_color = STATE_COLORS["AGENT"]
        pulse_val = (math.sin(self._pulse) + 1.0) * 0.5  # 0..1

        # Ambient holographic aura
        glow = QRadialGradient(QPointF(cx, cy), r * 1.28)
        glow_col = QColor(base_color)
        glow_col.setAlpha(int(68 + pulse_val * 54))
        glow.setColorAt(0.0, glow_col)
        glow.setColorAt(0.5, QColor(base_color.red(), base_color.green(), base_color.blue(), 28))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), r * 1.28, r * 1.28)

        # Deep obsidian armored glass housing
        housing = QRadialGradient(QPointF(cx, cy - r * 0.25), r * 1.15)
        housing.setColorAt(0.0, QColor(14, 34, 54, 228))
        housing.setColorAt(1.0, QColor(3, 10, 18, 240))
        painter.setBrush(housing)
        painter.setPen(QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 145), 1.4))
        painter.drawEllipse(QPointF(cx, cy), r, r)

        # Precision azimuth compass ticks (large HUD reactor)
        if dim >= 110:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(self._angle * 0.25)
            for i in range(36):
                ang = i * 10
                painter.save()
                painter.rotate(ang)
                is_major = i % 3 == 0
                alpha = 155 if is_major else 65
                tick_pen = QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), alpha), 1.4 if is_major else 0.9)
                painter.setPen(tick_pen)
                inner = r * (0.90 if is_major else 0.94)
                painter.drawLine(QPointF(0, -inner), QPointF(0, -r * 0.985))
                painter.restore()
            painter.restore()

        # Outer segmented plasma arcs
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle)
        pen_dash = QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 215), max(1.8, r * 0.036))
        pen_dash.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_dash)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        outer_rect = QRectF(-r * 0.85, -r * 0.85, r * 1.70, r * 1.70)
        for i in range(6):
            painter.drawArc(outer_rect, int((i * 60 + 8) * 16), int(38 * 16))
        painter.restore()

        # Counter-rotating inner Mark-VII / Mark-85 turbine coils
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._angle * 1.4)
        pen_mid = QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 238), max(3.2, r * 0.09))
        painter.setPen(pen_mid)
        mid_rect = QRectF(-r * 0.63, -r * 0.63, r * 1.26, r * 1.26)
        for i in range(10):
            painter.drawArc(mid_rect, int((i * 36 + 5) * 16), int(22 * 16))
        painter.restore()

        # Inner high-speed micro reticle ring
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle * 2.2)
        pen_inner = QPen(QColor(210, 248, 255, 170), max(1.2, r * 0.022))
        painter.setPen(pen_inner)
        in_rect = QRectF(-r * 0.45, -r * 0.45, r * 0.90, r * 0.90)
        for i in range(4):
            painter.drawArc(in_rect, int((i * 90 + 10) * 16), int(48 * 16))
        painter.restore()

        # Core bright plasma heart
        core_r = r * (0.35 + pulse_val * 0.038)
        core_grad = QRadialGradient(QPointF(cx, cy), core_r * 1.32)
        core_grad.setColorAt(0.0, QColor(248, 255, 255, 255))
        core_grad.setColorAt(0.42, QColor(base_color.red(), base_color.green(), base_color.blue(), 242))
        core_grad.setColorAt(1.0, QColor(base_color.red(), base_color.green(), base_color.blue(), 0))
        painter.setBrush(core_grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), core_r * 1.32, core_r * 1.32)

        painter.setBrush(QColor(240, 253, 255, 252))
        painter.setPen(QPen(base_color, max(1.4, r * 0.028)))
        painter.drawEllipse(QPointF(cx, cy), core_r * 0.52, core_r * 0.52)

        # Smart Screen Watch optical scanner arc (amber)
        if self._watching:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(self._angle * 1.85)
            watch_pen = QPen(QColor(255, 198, 26, int(180 + pulse_val * 65)), max(2.0, r * 0.052))
            watch_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(watch_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            watch_rect = QRectF(-r * 1.08, -r * 1.08, r * 2.16, r * 2.16)
            painter.drawArc(watch_rect, 0, 68 * 16)
            painter.drawArc(watch_rect, 180 * 16, 68 * 16)
            painter.restore()

        # Autonomous Agent Mode halo (emerald outer pulse)
        if self._agent_on:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(-self._angle * 1.15)
            ag_pen = QPen(QColor(0, 245, 160, int(140 + pulse_val * 95)), max(1.8, r * 0.036))
            ag_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(ag_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ag_rect = QRectF(-r * 1.17, -r * 1.17, r * 2.34, r * 2.34)
            painter.drawArc(ag_rect, 90 * 16, 55 * 16)
            painter.drawArc(ag_rect, 270 * 16, 55 * 16)
            painter.restore()

        if self._show_label and dim >= 110:
            label_text = "AGENT READY" if (self._state == "NOMINAL" and self._agent_on) else self._state
            painter.setPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 245))
            font = QFont("Segoe UI", max(7, int(dim * 0.05)), QFont.Weight.Bold)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.2)
            painter.setFont(font)
            label_rect = QRectF(0, h - 22, w, 20)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, label_text)
