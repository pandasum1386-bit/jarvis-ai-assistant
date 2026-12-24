"""Dedicated big glowing blue AI cursor overlay with live action label (OpenClaw-style).

Always-on-top, frameless, click-through Qt overlay so J.A.R.V.I.S. has its own visual
pointer and status pill without hijacking the user's real hardware mouse.
"""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget


class AICursorOverlay(QWidget):
    """Floating neon-blue AI mouse pointer with action caption pill and click ripple."""

    # Extra canvas room around hotspot (0,0) for glow, ripple, and side caption pill
    ORIGIN_X = 28
    ORIGIN_Y = 28

    def __init__(self) -> None:
        super().__init__(None)
        self._label: str = "J.A.R.V.I.S."
        self._cur_x: float = 420.0
        self._cur_y: float = 260.0
        self._start_x: float = self._cur_x
        self._start_y: float = self._cur_y
        self._target_x: float = self._cur_x
        self._target_y: float = self._cur_y
        self._move_t: float = 1.0
        self._move_duration_ms: float = 360.0
        self._ripple_t: float = 1.0
        self._ripple_color: QColor = QColor(0, 195, 255)
        self._idle_ticks: int = 0

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.resize(380, 120)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(20)  # Smooth 50 FPS only while actively animating
        self._anim_timer.timeout.connect(self._tick)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def show_action(
        self,
        x: int,
        y: int,
        label: str,
        click: str = "",
        auto_hide_ms: int = 4500,
    ) -> None:
        """Glide the dedicated blue AI cursor to (x, y) and show its live action caption."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left() + 12, min(int(x), geo.right() - 24))
            y = max(geo.top() + 12, min(int(y), geo.bottom() - 24))

        self._label = (label or "J.A.R.V.I.S.").strip()[:64]
        self._resize_for_label()

        if not self.isVisible():
            self._cur_x = float(x)
            self._cur_y = float(y)
            self._start_x = self._cur_x
            self._start_y = self._cur_y
            self._target_x = self._cur_x
            self._target_y = self._cur_y
            self._move_t = 1.0
            self.move(int(self._cur_x - self.ORIGIN_X), int(self._cur_y - self.ORIGIN_Y))
            self.show()
            self.raise_()
        else:
            self._start_x = self._cur_x
            self._start_y = self._cur_y
            self._target_x = float(x)
            self._target_y = float(y)
            dist = math.hypot(self._target_x - self._start_x, self._target_y - self._start_y)
            self._move_duration_ms = max(200.0, min(680.0, dist * 0.75))
            self._move_t = 0.0

        if click:
            self._ripple_t = 0.0
            self._ripple_color = (
                QColor(255, 196, 26) if click.lower() == "right" else QColor(0, 210, 255)
            )

        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self._idle_ticks = 0

        if auto_hide_ms > 0:
            self._hide_timer.start(auto_hide_ms)
        else:
            self._hide_timer.stop()
        self.update()

    def _resize_for_label(self) -> None:
        font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._label)
        total_w = max(200, self.ORIGIN_X + 44 + text_w + 32)
        self.resize(total_w, 108)

    def _tick(self) -> None:
        dt = float(self._anim_timer.interval())
        moving = self._move_t < 1.0
        rippling = self._ripple_t < 1.0

        if moving:
            self._move_t = min(1.0, self._move_t + dt / self._move_duration_ms)
            ease = 1.0 - (1.0 - self._move_t) ** 3
            self._cur_x = self._start_x + (self._target_x - self._start_x) * ease
            self._cur_y = self._start_y + (self._target_y - self._start_y) * ease
            self.move(int(self._cur_x - self.ORIGIN_X), int(self._cur_y - self.ORIGIN_Y))

        if rippling:
            self._ripple_t = min(1.0, self._ripple_t + dt / 420.0)

        self.update()

        if not moving and not rippling:
            self._idle_ticks += 1
            if self._idle_ticks > 3:
                self._anim_timer.stop()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        ox, oy = float(self.ORIGIN_X), float(self.ORIGIN_Y)

        # Click / right-click ripple ring at hotspot
        if self._ripple_t < 1.0:
            radius = 8.0 + self._ripple_t * 28.0
            alpha = int((1.0 - self._ripple_t) * 220)
            col = QColor(self._ripple_color)
            col.setAlpha(alpha)
            painter.setPen(QPen(col, 3.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(ox, oy), radius, radius)

        # Soft blue halo around the pointer hotspot
        halo = QRadialGradient(QPointF(ox + 8, oy + 12), 34)
        halo.setColorAt(0.0, QColor(0, 175, 255, 95))
        halo.setColorAt(1.0, QColor(0, 120, 255, 0))
        painter.setBrush(halo)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(ox + 8, oy + 12), 34, 34)

        # Large bold neon-blue pointer arrow (tip strictly at ox, oy)
        arrow = QPolygonF(
            [
                QPointF(ox, oy),
                QPointF(ox, oy + 38),
                QPointF(ox + 9.5, oy + 29),
                QPointF(ox + 16.5, oy + 42),
                QPointF(ox + 22.5, oy + 39),
                QPointF(ox + 15.5, oy + 26),
                QPointF(ox + 27, oy + 26),
            ]
        )
        grad = QLinearGradient(ox, oy, ox + 24, oy + 38)
        grad.setColorAt(0.0, QColor(64, 224, 255))
        grad.setColorAt(0.55, QColor(0, 148, 255))
        grad.setColorAt(1.0, QColor(0, 92, 230))
        painter.setBrush(grad)
        painter.setPen(QPen(QColor(235, 250, 255, 245), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPolygon(arrow)

        # Action caption pill right beside the blue cursor
        font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._label)
        pill_x = ox + 32
        pill_y = oy + 14
        pill_w = text_w + 22
        pill_h = 28
        pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)

        painter.setBrush(QColor(6, 20, 36, 236))
        painter.setPen(QPen(QColor(38, 198, 255, 235), 1.5))
        painter.drawRoundedRect(pill_rect, 9.0, 9.0)

        # Small glowing blue dot inside the caption pill
        painter.setBrush(QColor(0, 229, 255))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(pill_x + 10, pill_y + pill_h / 2.0), 3.2, 3.2)

        painter.setPen(QColor(232, 250, 255))
        text_rect = QRectF(pill_x + 18, pill_y, text_w + 2, pill_h)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._label)
