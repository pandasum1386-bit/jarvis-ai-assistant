"""Dedicated big glowing blue AI cursor overlay with always-on-top Win32 Z-order,
60 FPS glide, highly visible click ripples, and live character-by-character typing pill.
"""

from __future__ import annotations

import math
import sys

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


def _force_win32_topmost(widget: QWidget) -> None:
    """Guarantee the overlay draws above Chrome/Explorer/maximized windows on Windows."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        hwnd = int(widget.winId())
        HWND_TOPMOST = -1
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOACTIVATE = 0x0010
        SWP_SHOWWINDOW = 0x0040
        ctypes.windll.user32.SetWindowPos(  # type: ignore[attr-defined]
            hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
        )
    except Exception:
        pass


class AICursorOverlay(QWidget):
    """Floating neon-blue AI pointer with smooth 60 FPS glide, ripples, and live typing pill."""

    ORIGIN_X = 40
    ORIGIN_Y = 40

    def __init__(self) -> None:
        super().__init__(None)
        self._label: str = "J.A.R.V.I.S."
        self._cur_x: float = 520.0
        self._cur_y: float = 320.0
        self._start_x: float = self._cur_x
        self._start_y: float = self._cur_y
        self._target_x: float = self._cur_x
        self._target_y: float = self._cur_y
        self._move_t: float = 1.0
        self._move_duration_ms: float = 420.0
        self._ripple_t: float = 1.0
        self._ripple_color: QColor = QColor(0, 212, 255)
        self._reticle_angle: float = 0.0
        self._typing_active: bool = False
        self._dragging_active: bool = False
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
        self.resize(440, 132)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)  # ~60 FPS while animating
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
        auto_hide_ms: int = 7500,
    ) -> None:
        """Glide the dedicated blue AI cursor to (x, y) and show its live action/typing caption."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left() + 18, min(int(x), geo.right() - 40))
            y = max(geo.top() + 18, min(int(y), geo.bottom() - 40))

        self._label = (label or "J.A.R.V.I.S.").strip()[:80]
        clk = (click or "").strip().lower()
        self._typing_active = clk == "type" or ("輸入" in self._label) or ("typing" in self._label.lower())
        self._dragging_active = clk == "drag" or ("拖曳" in self._label) or ("drag" in self._label.lower())
        self._resize_for_label()

        if not self.isVisible():
            # Always start from a subtle nearby offset so the user sees the cursor arrive smoothly!
            self._cur_x = max(24.0, float(x) - 110.0)
            self._cur_y = max(24.0, float(y) - 65.0)
            self._start_x = self._cur_x
            self._start_y = self._cur_y
            self._target_x = float(x)
            self._target_y = float(y)
            self._move_duration_ms = 340.0
            self._move_t = 0.0
            self.move(int(self._cur_x - self.ORIGIN_X), int(self._cur_y - self.ORIGIN_Y))
            self.show()
            self.raise_()
            _force_win32_topmost(self)
        else:
            self._start_x = self._cur_x
            self._start_y = self._cur_y
            self._target_x = float(x)
            self._target_y = float(y)
            dist = math.hypot(self._target_x - self._start_x, self._target_y - self._start_y)
            if dist > 4.0:
                self._move_duration_ms = max(220.0, min(680.0, dist * 0.72))
                self._move_t = 0.0
            else:
                self._move_t = 1.0
            self.raise_()
            _force_win32_topmost(self)

        # Trigger big vivid dual ripple on click / right-click / double-click / drag
        if clk in ("left", "right", "double", "middle", "click", "drag"):
            self._ripple_t = 0.0
            if clk == "right":
                self._ripple_color = QColor(255, 196, 26)
            elif clk == "double":
                self._ripple_color = QColor(0, 245, 160)
            elif clk == "drag":
                self._ripple_color = QColor(120, 140, 255)
            else:
                self._ripple_color = QColor(0, 218, 255)

        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self._idle_ticks = 0

        if auto_hide_ms > 0:
            self._hide_timer.start(auto_hide_ms)
        else:
            self._hide_timer.stop()
        self.repaint()

    def _resize_for_label(self) -> None:
        font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._label + "  |")
        total_w = max(250, self.ORIGIN_X + 48 + text_w + 40)
        self.resize(total_w, 128)

    def _tick(self) -> None:
        dt = float(self._anim_timer.interval())
        moving = self._move_t < 1.0
        rippling = self._ripple_t < 1.0

        if moving:
            self._move_t = min(1.0, self._move_t + dt / self._move_duration_ms)
            t = self._move_t
            ease = 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2
            self._cur_x = self._start_x + (self._target_x - self._start_x) * ease
            self._cur_y = self._start_y + (self._target_y - self._start_y) * ease
            self.move(int(self._cur_x - self.ORIGIN_X), int(self._cur_y - self.ORIGIN_Y))

        if rippling:
            # 720ms ripple so click animations are clearly visible to the human eye
            self._ripple_t = min(1.0, self._ripple_t + dt / 720.0)

        self._reticle_angle = (self._reticle_angle + 3.8) % 360.0
        self._blink_phase = (self._blink_phase + 0.16) % (math.pi * 2)
        self.update()

        if not moving and not rippling and not self._typing_active:
            self._idle_ticks += 1
            if self._idle_ticks > 12:
                self._anim_timer.stop()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        ox, oy = float(self.ORIGIN_X), float(self.ORIGIN_Y)

        # Big bright dual concentric click ripple + rotating Stark target reticle
        if self._ripple_t < 1.0:
            for offset, thickness in ((0.0, 4.0), (0.20, 2.4)):
                rt = max(0.0, min(1.0, self._ripple_t - offset))
                if rt <= 0.0:
                    continue
                radius = 9.0 + rt * 36.0
                alpha = int((1.0 - rt) * 245)
                col = QColor(self._ripple_color)
                col.setAlpha(alpha)
                painter.setPen(QPen(col, thickness))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(ox, oy), radius, radius)

            painter.save()
            painter.translate(ox, oy)
            painter.rotate(self._reticle_angle)
            ret_col = QColor(self._ripple_color)
            ret_col.setAlpha(int((1.0 - self._ripple_t) * 220))
            painter.setPen(QPen(ret_col, 2.0))
            ret_rect = QRectF(-19, -19, 38, 38)
            painter.drawArc(ret_rect, 0, 58 * 16)
            painter.drawArc(ret_rect, 120 * 16, 58 * 16)
            painter.drawArc(ret_rect, 240 * 16, 58 * 16)
            painter.restore()

        # Soft cyan-blue halo around pointer
        halo = QRadialGradient(QPointF(ox + 10, oy + 14), 40)
        halo.setColorAt(0.0, QColor(0, 195, 255, 118))
        halo.setColorAt(1.0, QColor(0, 110, 255, 0))
        painter.setBrush(halo)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(ox + 10, oy + 14), 40, 40)

        # Large bold neon-blue Stark pointer arrow (tip strictly at ox, oy)
        arrow = QPolygonF(
            [
                QPointF(ox, oy),
                QPointF(ox, oy + 42),
                QPointF(ox + 10.5, oy + 32),
                QPointF(ox + 18.5, oy + 46),
                QPointF(ox + 24.5, oy + 42),
                QPointF(ox + 17, oy + 28),
                QPointF(ox + 30, oy + 28),
            ]
        )
        grad = QLinearGradient(ox, oy, ox + 28, oy + 42)
        grad.setColorAt(0.0, QColor(102, 236, 255))
        grad.setColorAt(0.55, QColor(0, 152, 255))
        grad.setColorAt(1.0, QColor(0, 86, 224))
        painter.setBrush(grad)
        painter.setPen(
            QPen(
                QColor(240, 252, 255, 250),
                2.4,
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
        pill_x = ox + 36
        pill_y = oy + 15
        pill_w = text_w + 28
        pill_h = 32
        pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)

        border_col = QColor(0, 245, 160, 245) if self._typing_active else QColor(42, 212, 255, 245)
        painter.setBrush(QColor(5, 18, 34, 245))
        painter.setPen(QPen(border_col, 1.8))
        painter.drawRoundedRect(pill_rect, 10.0, 10.0)

        dot_col = QColor(0, 245, 160) if self._typing_active else QColor(0, 229, 255)
        painter.setBrush(dot_col)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(pill_x + 12, pill_y + pill_h / 2.0), 3.6, 3.6)

        painter.setPen(QColor(238, 252, 255))
        text_rect = QRectF(pill_x + 22, pill_y, text_w + 4, pill_h)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, display_text)
