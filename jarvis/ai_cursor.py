"""Dedicated big glowing blue AI cursor overlay with 60 FPS click & live typing animations.

Always-on-top, frameless, click-through Qt overlay so J.A.R.V.I.S. has its own visual
pointer, click ripples, target reticle, and live typing preview pill right beside it.
"""

from __future__ import annotations

import math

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
    """Floating neon-blue AI pointer with smooth 60 FPS glide, ripples, and live typing pill."""

    ORIGIN_X = 34
    ORIGIN_Y = 34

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
        self._move_duration_ms: float = 340.0
        self._ripple_t: float = 1.0
        self._ripple_color: QColor = QColor(0, 212, 255)
        self._reticle_angle: float = 0.0
        self._typing_active: bool = False
        self._blink_phase: float = 0.0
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
        self.resize(420, 124)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)  # Butter-smooth ~60 FPS while animating
        self._anim_timer.timeout.connect(self._tick)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._auto_hide)

    def _auto_hide(self) -> None:
        self._typing_active = False
        self.hide()

    def show_action(
        self,
        x: int,
        y: int,
        label: str,
        click: str = "",
        auto_hide_ms: int = 4800,
    ) -> None:
        """Glide the dedicated blue AI cursor to (x, y) and show its live action/typing caption."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left() + 12, min(int(x), geo.right() - 24))
            y = max(geo.top() + 12, min(int(y), geo.bottom() - 24))

        self._label = (label or "J.A.R.V.I.S.").strip()[:78]
        self._typing_active = click.lower() == "type" or ("輸入" in self._label) or ("typing" in self._label.lower())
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
            self._move_duration_ms = max(180.0, min(620.0, dist * 0.65))
            self._move_t = 0.0

        if click and click.lower() != "type":
            self._ripple_t = 0.0
            if click.lower() == "right":
                self._ripple_color = QColor(255, 196, 26)
            elif click.lower() == "double":
                self._ripple_color = QColor(0, 245, 160)
            else:
                self._ripple_color = QColor(0, 212, 255)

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
        total_w = max(230, self.ORIGIN_X + 46 + text_w + 42)
        self.resize(total_w, 120)

    def _tick(self) -> None:
        dt = float(self._anim_timer.interval())
        moving = self._move_t < 1.0
        rippling = self._ripple_t < 1.0

        if moving:
            self._move_t = min(1.0, self._move_t + dt / self._move_duration_ms)
            # Smooth cubic ease-in-out
            t = self._move_t
            ease = 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2
            self._cur_x = self._start_x + (self._target_x - self._start_x) * ease
            self._cur_y = self._start_y + (self._target_y - self._start_y) * ease
            self.move(int(self._cur_x - self.ORIGIN_X), int(self._cur_y - self.ORIGIN_Y))

        if rippling:
            self._ripple_t = min(1.0, self._ripple_t + dt / 460.0)

        self._reticle_angle = (self._reticle_angle + 3.2) % 360.0
        self._blink_phase = (self._blink_phase + 0.14) % (math.pi * 2)
        self.update()

        if not moving and not rippling and not self._typing_active:
            self._idle_ticks += 1
            if self._idle_ticks > 10:
                self._anim_timer.stop()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        ox, oy = float(self.ORIGIN_X), float(self.ORIGIN_Y)

        # Dual concentric click ripple + subtle rotating Stark reticle
        if self._ripple_t < 1.0:
            for offset, thickness in ((0.0, 3.0), (0.22, 1.8)):
                rt = max(0.0, min(1.0, self._ripple_t - offset))
                if rt <= 0.0:
                    continue
                radius = 7.0 + rt * 32.0
                alpha = int((1.0 - rt) * 235)
                col = QColor(self._ripple_color)
                col.setAlpha(alpha)
                painter.setPen(QPen(col, thickness))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(ox, oy), radius, radius)

            painter.save()
            painter.translate(ox, oy)
            painter.rotate(self._reticle_angle)
            ret_col = QColor(self._ripple_color)
            ret_col.setAlpha(int((1.0 - self._ripple_t) * 200))
            painter.setPen(QPen(ret_col, 1.6))
            ret_rect = QRectF(-16, -16, 32, 32)
            painter.drawArc(ret_rect, 0, 55 * 16)
            painter.drawArc(ret_rect, 120 * 16, 55 * 16)
            painter.drawArc(ret_rect, 240 * 16, 55 * 16)
            painter.restore()

        # Soft cyan-blue halo around pointer
        halo = QRadialGradient(QPointF(ox + 9, oy + 13), 38)
        halo.setColorAt(0.0, QColor(0, 185, 255, 108))
        halo.setColorAt(1.0, QColor(0, 110, 255, 0))
        painter.setBrush(halo)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(ox + 9, oy + 13), 38, 38)

        # Large bold neon-blue Stark pointer arrow (tip strictly at ox, oy)
        arrow = QPolygonF(
            [
                QPointF(ox, oy),
                QPointF(ox, oy + 40),
                QPointF(ox + 10, oy + 30.5),
                QPointF(ox + 17.5, oy + 44),
                QPointF(ox + 23.5, oy + 40.5),
                QPointF(ox + 16, oy + 27),
                QPointF(ox + 28.5, oy + 27),
            ]
        )
        grad = QLinearGradient(ox, oy, ox + 26, oy + 40)
        grad.setColorAt(0.0, QColor(92, 232, 255))
        grad.setColorAt(0.55, QColor(0, 152, 255))
        grad.setColorAt(1.0, QColor(0, 88, 224))
        painter.setBrush(grad)
        painter.setPen(
            QPen(
                QColor(238, 251, 255, 248),
                2.2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPolygon(arrow)

        # Action / live typing caption pill right beside the blue cursor
        font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        display_text = self._label
        if self._typing_active and math.sin(self._blink_phase) > 0:
            display_text = self._label + " |"
        text_w = fm.horizontalAdvance(self._label + " |")
        pill_x = ox + 34
        pill_y = oy + 14
        pill_w = text_w + 26
        pill_h = 30
        pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)

        border_col = QColor(0, 245, 160, 235) if self._typing_active else QColor(42, 206, 255, 238)
        painter.setBrush(QColor(5, 18, 34, 240))
        painter.setPen(QPen(border_col, 1.5))
        painter.drawRoundedRect(pill_rect, 10.0, 10.0)

        # Pulsing status dot inside pill
        dot_col = QColor(0, 245, 160) if self._typing_active else QColor(0, 229, 255)
        painter.setBrush(dot_col)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(pill_x + 11, pill_y + pill_h / 2.0), 3.4, 3.4)

        painter.setPen(QColor(235, 252, 255))
        text_rect = QRectF(pill_x + 20, pill_y, text_w + 4, pill_h)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, display_text)
