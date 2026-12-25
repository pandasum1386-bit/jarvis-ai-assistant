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
        font = QFont("Consolas", 9, QFont.Weight.Bold)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._label + "  |")
        total_w = max(270, self.ORIGIN_X + 54 + text_w + 48)
        self.resize(total_w, 136)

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

        self._reticle_angle = (self._reticle_angle + 4.2) % 360.0
        self._blink_phase = (self._blink_phase + 0.16) % (math.pi * 2)
        self.update()

        if not moving and not rippling and not self._typing_active:
            self._idle_ticks += 1
            if self._idle_ticks > 16:
                self._anim_timer.stop()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        ox, oy = float(self.ORIGIN_X), float(self.ORIGIN_Y)
        pulse = (math.sin(self._blink_phase) + 1.0) * 0.5

        # 1. Always-on subtle Cyberpunk J.A.R.V.I.S. dual rotating targeting reticle at tip (ox, oy)
        painter.save()
        painter.translate(ox, oy)
        painter.rotate(self._reticle_angle)
        painter.setPen(QPen(QColor(0, 229, 255, 165), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        ret_outer = QRectF(-20, -20, 40, 40)
        painter.drawArc(ret_outer, 0, 56 * 16)
        painter.drawArc(ret_outer, 120 * 16, 56 * 16)
        painter.drawArc(ret_outer, 240 * 16, 56 * 16)
        painter.rotate(-self._reticle_angle * 2.1)
        accent = QColor(0, 245, 160, 175) if self._typing_active else QColor(255, 64, 180, 165)
        painter.setPen(QPen(accent, 1.3))
        ret_inner = QRectF(-13, -13, 26, 26)
        painter.drawArc(ret_inner, 20 * 16, 80 * 16)
        painter.drawArc(ret_inner, 200 * 16, 80 * 16)
        painter.restore()

        # 2. Click / action shockwave ripples
        if self._ripple_t < 1.0:
            for offset, thickness in ((0.0, 3.6), (0.22, 2.0)):
                rt = max(0.0, min(1.0, self._ripple_t - offset))
                if rt <= 0.0:
                    continue
                radius = 12.0 + rt * 38.0
                alpha = int((1.0 - rt) * 245)
                col = QColor(self._ripple_color)
                col.setAlpha(alpha)
                painter.setPen(QPen(col, thickness))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(ox, oy), radius, radius)

        # 3. Neon Cyberpunk aura around pointer
        halo = QRadialGradient(QPointF(ox + 10, oy + 14), 42)
        halo.setColorAt(0.0, QColor(0, 229, 255, int(95 + pulse * 35)))
        halo.setColorAt(0.55, QColor(0, 110, 255, 45))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(halo)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(ox + 10, oy + 14), 42, 42)

        # 4. Sharp Cyberpunk J.A.R.V.I.S. neon blade pointer (tip strictly at ox, oy)
        arrow = QPolygonF(
            [
                QPointF(ox, oy),
                QPointF(ox + 2, oy + 38),
                QPointF(ox + 11, oy + 29),
                QPointF(ox + 18, oy + 43),
                QPointF(ox + 23, oy + 40),
                QPointF(ox + 16, oy + 26),
                QPointF(ox + 28, oy + 25),
            ]
        )
        grad = QLinearGradient(ox, oy, ox + 28, oy + 42)
        grad.setColorAt(0.0, QColor(145, 248, 255))
        grad.setColorAt(0.5, QColor(0, 188, 255))
        grad.setColorAt(1.0, QColor(24, 68, 225))
        painter.setBrush(grad)
        painter.setPen(
            QPen(
                QColor(225, 252, 255, 250),
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.MiterJoin,
            )
        )
        painter.drawPolygon(arrow)
        # Inner cybernetic spine accent
        painter.setPen(QPen(QColor(255, 72, 185, 200), 1.4))
        painter.drawLine(QPointF(ox + 4, oy + 8), QPointF(ox + 17, oy + 36))

        # 5. Chamfered Cyberpunk HUD action tag right beside cursor
        font = QFont("Consolas", 9, QFont.Weight.Bold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        display_text = self._label
        if self._typing_active and math.sin(self._blink_phase) > 0:
            display_text = self._label + " |"
        text_w = fm.horizontalAdvance(self._label + " |")
        px = ox + 36
        py = oy + 12
        pw = text_w + 34
        ph = 34
        cut = 8.0
        tag_poly = QPolygonF(
            [
                QPointF(px + cut, py),
                QPointF(px + pw, py),
                QPointF(px + pw, py + ph - cut),
                QPointF(px + pw - cut, py + ph),
                QPointF(px, py + ph),
                QPointF(px, py + cut),
            ]
        )
        border_col = QColor(0, 245, 160, 245) if self._typing_active else QColor(0, 229, 255, 245)
        painter.setBrush(QColor(4, 14, 28, 238))
        painter.setPen(QPen(border_col, 1.6))
        painter.drawPolygon(tag_poly)

        # Left neon accent bar + status LED
        bar_col = QColor(0, 245, 160) if self._typing_active else QColor(255, 64, 180)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bar_col)
        painter.drawRect(QRectF(px + 3, py + 7, 3.0, ph - 14))

        painter.setPen(QColor(135, 244, 255))
        hdr_font = QFont("Consolas", 7, QFont.Weight.Bold)
        painter.setFont(hdr_font)
        painter.drawText(QRectF(px + 11, py + 2, pw - 14, 12), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "J.A.R.V.I.S. // LOCK")

        painter.setFont(font)
        painter.setPen(QColor(240, 252, 255))
        painter.drawText(QRectF(px + 11, py + 13, text_w + 8, 19), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, display_text)
