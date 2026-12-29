"""Custom Chamfered Holographic HUD Widgets (inspired by Stark / Itachi glassmorphic desktop HUD).

All widgets pause painting when hidden to keep CPU usage near zero while idle.
"""

from __future__ import annotations

import math
import os
import shutil
import sys
from collections import deque
from typing import Deque, List, Tuple

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

# Color palette matched to the deep-navy holographic glass HUD
COL_CYAN = QColor(0, 212, 255)
COL_CYAN_BRIGHT = QColor(120, 238, 255)
COL_STEEL = QColor(58, 138, 198)
COL_AMBER = QColor(246, 200, 95)
COL_EMERALD = QColor(0, 245, 160)
COL_RED = QColor(255, 88, 102)
COL_BG_DARK = QColor(5, 14, 26, 216)
COL_BG_DEEP = QColor(4, 11, 20, 234)

STATE_GLOW_COLORS = {
    "NOMINAL": QColor(24, 168, 255),
    "AGENT": QColor(255, 68, 52),
    "THINKING": QColor(78, 224, 255),
    "SCANNING": QColor(246, 200, 95),
    "EXECUTING": QColor(255, 108, 42),
    "LISTENING": QColor(80, 185, 255),
    "SPEAKING": QColor(0, 255, 210),
    "ERROR": QColor(255, 88, 102),
}


def set_hud_mode(mode: str) -> None:
    """Switch all shared holographic HUD widget colors in-place for 'normal' (blue), 'agent' (red), or 'code' (green)."""
    m = (mode or "normal").lower()
    if m == "agent":
        COL_CYAN.setRgb(255, 78, 58)          # Bright scarlet-red accent
        COL_CYAN_BRIGHT.setRgb(255, 152, 76)  # Ember orange-red highlight
        COL_STEEL.setRgb(148, 30, 38)         # Deep crimson structural edge
        COL_AMBER.setRgb(255, 190, 68)        # Fiery amber-gold complement
        COL_EMERALD.setRgb(255, 104, 48)      # Hot ember orange
        COL_RED.setRgb(255, 52, 68)
        COL_BG_DARK.setRgb(28, 5, 8, 224)     # Deep crimson glass
        COL_BG_DEEP.setRgb(18, 3, 6, 238)     # Darker wine-obsidian glass
        STATE_GLOW_COLORS["NOMINAL"].setRgb(255, 72, 54)
        STATE_GLOW_COLORS["THINKING"].setRgb(255, 138, 48)
        STATE_GLOW_COLORS["EXECUTING"].setRgb(255, 88, 38)
        STATE_GLOW_COLORS["LISTENING"].setRgb(255, 118, 68)
        STATE_GLOW_COLORS["SPEAKING"].setRgb(255, 174, 62)
    elif m == "code":
        COL_CYAN.setRgb(74, 222, 128)         # Light emerald green (#4ade80)
        COL_CYAN_BRIGHT.setRgb(134, 239, 172) # Soft mint-green highlight (#86efac)
        COL_STEEL.setRgb(6, 95, 70)           # Deep forest green edge (#065f46)
        COL_AMBER.setRgb(52, 211, 153)        # Jade green complement (#34d399)
        COL_EMERALD.setRgb(34, 197, 94)       # Vibrant green (#22c55e)
        COL_RED.setRgb(22, 163, 74)
        COL_BG_DARK.setRgb(4, 24, 16, 224)    # Deep green glass
        COL_BG_DEEP.setRgb(3, 16, 11, 238)    # Darker forest-obsidian glass
        STATE_GLOW_COLORS["NOMINAL"].setRgb(74, 222, 128)
        STATE_GLOW_COLORS["THINKING"].setRgb(134, 239, 172)
        STATE_GLOW_COLORS["EXECUTING"].setRgb(34, 197, 94)
        STATE_GLOW_COLORS["LISTENING"].setRgb(52, 211, 153)
        STATE_GLOW_COLORS["SPEAKING"].setRgb(110, 231, 183)
    else:
        COL_CYAN.setRgb(0, 212, 255)
        COL_CYAN_BRIGHT.setRgb(120, 238, 255)
        COL_STEEL.setRgb(58, 138, 198)
        COL_AMBER.setRgb(246, 200, 95)
        COL_EMERALD.setRgb(0, 245, 160)
        COL_RED.setRgb(255, 88, 102)
        COL_BG_DARK.setRgb(5, 14, 26, 216)
        COL_BG_DEEP.setRgb(4, 11, 20, 234)
        STATE_GLOW_COLORS["NOMINAL"].setRgb(24, 168, 255)
        STATE_GLOW_COLORS["THINKING"].setRgb(78, 224, 255)
        STATE_GLOW_COLORS["EXECUTING"].setRgb(0, 245, 160)
        STATE_GLOW_COLORS["LISTENING"].setRgb(80, 185, 255)
        STATE_GLOW_COLORS["SPEAKING"].setRgb(0, 255, 210)


def set_hud_agent_mode(enabled: bool) -> None:
    """Backward-compatible helper delegating to set_hud_mode."""
    set_hud_mode("agent" if enabled else "normal")


def make_chamfer_path(rect: QRectF, cut: float = 12.0) -> QPainterPath:
    """Create a sleek octagonal/chamfered rectangle path."""
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    c = min(cut, w * 0.25, h * 0.25)
    p = QPainterPath()
    p.moveTo(x + c, y)
    p.lineTo(x + w - c, y)
    p.lineTo(x + w, y + c)
    p.lineTo(x + w, y + h - c)
    p.lineTo(x + w - c, y + h)
    p.lineTo(x + c, y + h)
    p.lineTo(x, y + h - c)
    p.lineTo(x, y + c)
    p.closeSubpath()
    return p


class ChamferPanel(QFrame):
    """Dark-glass chamfered panel with neon steel-blue rim and crisp uppercase title header."""

    def __init__(
        self,
        title: str,
        right_text: str = "",
        parent: QWidget | None = None,
        cut: float = 12.0,
        accent: QColor | None = None,
        closable: bool = False,
    ) -> None:
        super().__init__(parent)
        self._cut = cut
        self._accent = accent or QColor(72, 168, 232)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.on_visibility_changed = None  # optional callback(bool) used by the dock toggles

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(14, 10, 14, 10)
        self._root.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet(
            "color: #d8f2ff; font-family: 'Segoe UI'; font-size: 11px; font-weight: 700; letter-spacing: 1.4px;"
        )
        hdr.addWidget(self.title_label)
        hdr.addStretch()
        self.right_label = QLabel(right_text)
        self.right_label.setStyleSheet(
            "color: #7eb8d6; font-family: 'Consolas', 'Segoe UI'; font-size: 10px;"
        )
        hdr.addWidget(self.right_label)
        self.close_btn = None
        if closable:
            self.close_btn = QPushButton("✕")
            self.close_btn.setFixedSize(18, 18)
            self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.close_btn.setToolTip("Hide panel (re-open it from the bottom dock)")
            self.close_btn.setStyleSheet(
                "QPushButton { background: transparent; color: #7eb8d6; border: none; "
                "font-size: 10px; padding: 0px; min-height: 0px; }"
                "QPushButton:hover { color: #ff7a88; }"
            )
            self.close_btn.clicked.connect(lambda: self.set_panel_visible(False))
            hdr.addWidget(self.close_btn)
        self._root.addLayout(hdr)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 2, 0, 0)
        self.body_layout.setSpacing(5)
        self._root.addLayout(self.body_layout, stretch=1)

    def set_right_text(self, text: str) -> None:
        self.right_label.setText(text)

    def set_panel_visible(self, visible: bool) -> None:
        target = bool(visible)
        eff = self.graphicsEffect()
        if not isinstance(eff, QGraphicsOpacityEffect):
            eff = QGraphicsOpacityEffect(self)
            self.setGraphicsEffect(eff)

        prev_anim = getattr(self, "_panel_anim", None)
        if prev_anim is not None:
            try:
                prev_anim.stop()
            except Exception:
                pass

        if target:
            eff.setOpacity(0.0)
            self.setVisible(True)
            anim = QPropertyAnimation(eff, b"opacity", self)
            anim.setDuration(200)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._panel_anim = anim
            anim.start()
        else:
            if not self.isVisible():
                return
            anim = QPropertyAnimation(eff, b"opacity", self)
            anim.setDuration(160)
            anim.setStartValue(eff.opacity())
            anim.setEndValue(0.0)
            anim.setEasingCurve(QEasingCurve.Type.InCubic)
            anim.finished.connect(lambda: self.setVisible(False))
            self._panel_anim = anim
            anim.start()

        if callable(self.on_visibility_changed):
            try:
                self.on_visibility_changed(target)
            except Exception:
                pass

    def toggle_panel(self) -> None:
        self.set_panel_visible(not self.isVisible())

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        path = make_chamfer_path(rect, self._cut)

        # Dynamic translucent glass fill matched to active mode (Blue / Deep Crimson / Emerald Green)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(min(255, COL_BG_DARK.red() + 8), min(255, COL_BG_DARK.green() + 10), min(255, COL_BG_DARK.blue() + 12), 224))
        grad.setColorAt(0.28, QColor(COL_BG_DARK.red(), COL_BG_DARK.green(), COL_BG_DARK.blue(), 218))
        grad.setColorAt(1.0, QColor(COL_BG_DEEP.red(), COL_BG_DEEP.green(), COL_BG_DEEP.blue(), 232))
        p.fillPath(path, grad)

        # Outer chamfer border follows live mode accent
        p.setPen(QPen(QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 195), 1.4))
        p.drawPath(path)

        # Inner subtle corner hairline accent
        inner_path = make_chamfer_path(rect.adjusted(3.5, 3.5, -3.5, -3.5), max(4.0, self._cut - 2.5))
        p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 58), 0.9))
        p.drawPath(inner_path)

        # Top glowing underline bar
        top_w = min(self.width() * 0.42, 110.0)
        p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 210), 2.0))
        p.drawLine(QPointF(rect.x() + self._cut + 2, rect.y() + 1.0), QPointF(rect.x() + self._cut + top_w, rect.y() + 1.0))

        # Divider under header
        div_y = 31.0
        div_grad = QLinearGradient(12, div_y, self.width() - 12, div_y)
        div_grad.setColorAt(0.0, QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 160))
        div_grad.setColorAt(0.7, QColor(COL_STEEL.red(), COL_STEEL.green(), COL_STEEL.blue(), 65))
        div_grad.setColorAt(1.0, QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 0))
        p.setPen(QPen(div_grad, 1.0))
        p.drawLine(QPointF(12, div_y), QPointF(self.width() - 12, div_y))


class SegmentedBarWidget(QWidget):
    """Crisp segmented LED telemetry bar (Processor, Memory, Graphics, Drive)."""

    def __init__(
        self,
        label: str,
        value_text: str = "0%",
        segments: int = 24,
        warn_amber: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label = label
        self._value_text = value_text
        self._pct = 0.0
        self._segments = segments
        self._warn_amber = warn_amber
        self.setFixedHeight(32)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_value(self, pct: float, value_text: str, warn_amber: bool | None = None) -> None:
        self._pct = max(0.0, min(100.0, float(pct)))
        self._value_text = value_text
        if warn_amber is not None:
            self._warn_amber = warn_amber
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = self.width()

        # Top text row
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        p.setPen(QColor(238, 245, 255))
        p.drawText(QRectF(0, 0, w * 0.55, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        p.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        p.setPen(COL_AMBER if self._warn_amber else COL_CYAN_BRIGHT)
        p.drawText(QRectF(w * 0.45, 0, w * 0.55, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._value_text)

        # Segmented bar
        y = 19.0
        bh = 8.0
        gap = 2.0
        seg_w = max(2.0, (w - gap * (self._segments - 1)) / self._segments)
        active = int(round((self._pct / 100.0) * self._segments))
        base_col = COL_AMBER if self._warn_amber else COL_CYAN
        dim_col = QColor(COL_STEEL.red(), COL_STEEL.green(), COL_STEEL.blue(), 88)
        for i in range(self._segments):
            x = i * (seg_w + gap)
            r = QRectF(x, y, seg_w, bh)
            if i < active:
                c = QColor(base_col)
                if not self._warn_amber and i > self._segments * 0.8:
                    c = COL_CYAN_BRIGHT
                p.fillRect(r, c)
            else:
                p.fillRect(r, dim_col)


class CpuCores3DWidget(QWidget):
    """Isometric 3D-perspective bar graph showing live CPU core loads."""

    def __init__(self, num_cores: int = 8, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cores = max(4, min(12, num_cores))
        self._loads: List[float] = [18.0 + (i * 7 % 28) for i in range(self._cores)]
        self.setMinimumHeight(112)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_loads(self, loads: List[float]) -> None:
        if loads:
            vals = [max(4.0, min(100.0, float(v))) for v in loads[:12]]
            self._cores = max(4, len(vals))
            self._loads = vals
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        if w < 60 or h < 50:
            return

        # Isometric floor grid
        base_left = QPointF(w * 0.08, h * 0.72)
        base_right = QPointF(w * 0.90, h * 0.62)
        depth_vec = QPointF(-w * 0.05, h * 0.14)
        p.setPen(QPen(QColor(82, 162, 224, 58), 0.8))
        for t in range(5):
            frac = t / 4.0
            a = QPointF(base_left.x() + depth_vec.x() * frac, base_left.y() + depth_vec.y() * frac)
            b = QPointF(base_right.x() + depth_vec.x() * frac, base_right.y() + depth_vec.y() * frac)
            p.drawLine(a, b)
        for i in range(self._cores + 1):
            frac = i / max(1, self._cores)
            sx = base_left.x() + (base_right.x() - base_left.x()) * frac
            sy = base_left.y() + (base_right.y() - base_left.y()) * frac
            p.drawLine(QPointF(sx, sy), QPointF(sx + depth_vec.x(), sy + depth_vec.y()))

        # Draw each core bar with subtle 3D side + glowing front
        n = len(self._loads)
        max_bar_h = h * 0.56
        slot_dx = (base_right.x() - base_left.x()) / max(1, n)
        slot_dy = (base_right.y() - base_left.y()) / max(1, n)
        bar_w = max(6.0, slot_dx * 0.56)

        for i, val in enumerate(self._loads):
            bx = base_left.x() + slot_dx * (i + 0.22)
            by = base_left.y() + slot_dy * (i + 0.22) + depth_vec.y() * 0.45
            bh = max(8.0, (val / 100.0) * max_bar_h)

            # Glass outer cage
            cage = QRectF(bx, by - max_bar_h, bar_w, max_bar_h)
            p.setPen(QPen(QColor(115, 196, 245, 78), 0.8))
            p.setBrush(QColor(14, 34, 54, 70))
            p.drawRect(cage)

            # Glowing core fill
            fill_rect = QRectF(bx + 1, by - bh, bar_w - 2, bh)
            grad = QLinearGradient(bx, by - bh, bx, by)
            is_hot = val >= 80.0
            c_top = QColor(255, 224, 130, 235) if is_hot else QColor(125, 232, 255, 238)
            c_bot = QColor(210, 150, 42, 200) if is_hot else QColor(18, 118, 224, 210)
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)
            p.fillRect(fill_rect, grad)

            # Top cap highlight
            p.fillRect(QRectF(bx, by - bh - 1.5, bar_w, 2.2), QColor(235, 252, 255, 240))


class Storage3DBarsWidget(QWidget):
    """Isometric 3D glowing storage pillars matching the right-side STORAGE panel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._drives: List[Tuple[str, float, float]] = [("C", 45.0, 50.0)]  # (letter, used_pct, free_gb)
        self.setMinimumHeight(112)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_drives(self, drives: List[Tuple[str, float, float]]) -> None:
        if drives:
            self._drives = drives[:6]
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        n = max(1, len(self._drives))
        spacing = w / n
        pillar_w = min(28.0, max(16.0, spacing * 0.44))
        pillar_h = h - 38.0
        top_y = 8.0
        skew_x = 5.0
        skew_y = -4.0

        for i, (letter, used_pct, free_gb) in enumerate(self._drives):
            cx = spacing * (i + 0.5)
            x = cx - pillar_w / 2.0
            y = top_y

            low_space = free_gb < 20.0 or used_pct >= 85.0
            col_main = COL_AMBER if low_space else QColor(42, 184, 255)
            col_hi = QColor(255, 236, 175) if low_space else QColor(150, 238, 255)

            # Empty glass prism cage
            p.setPen(QPen(QColor(140, 212, 248, 125), 1.0))
            p.setBrush(QColor(16, 36, 56, 75))
            p.drawRect(QRectF(x, y, pillar_w, pillar_h))

            # Top perspective face
            top_poly = QPolygonF(
                [
                    QPointF(x, y),
                    QPointF(x + skew_x, y + skew_y),
                    QPointF(x + pillar_w + skew_x, y + skew_y),
                    QPointF(x + pillar_w, y),
                ]
            )
            p.drawPolygon(top_poly)

            # Right perspective side
            side_poly = QPolygonF(
                [
                    QPointF(x + pillar_w, y),
                    QPointF(x + pillar_w + skew_x, y + skew_y),
                    QPointF(x + pillar_w + skew_x, y + pillar_h + skew_y),
                    QPointF(x + pillar_w, y + pillar_h),
                ]
            )
            p.drawPolygon(side_poly)

            # Filled luminous liquid level
            fh = max(6.0, pillar_h * (max(5.0, min(100.0, used_pct)) / 100.0))
            fy = y + pillar_h - fh
            grad = QLinearGradient(x, fy, x, y + pillar_h)
            grad.setColorAt(0.0, col_hi)
            grad.setColorAt(0.35, col_main)
            grad.setColorAt(1.0, QColor(col_main.red(), col_main.green(), col_main.blue(), 175))
            p.fillRect(QRectF(x + 1.5, fy, pillar_w - 3.0, fh - 1.0), grad)

            # Drive letter & free GB
            p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            p.setPen(QColor(224, 246, 255))
            p.drawText(QRectF(cx - spacing / 2, h - 26, spacing, 14), Qt.AlignmentFlag.AlignCenter, letter)
            p.setFont(QFont("Consolas", 8))
            p.setPen(COL_AMBER if low_space else QColor(145, 206, 232))
            gb_txt = f"{int(free_gb)}G" if free_gb < 1000 else f"{free_gb / 1024:.1f}T"
            p.drawText(QRectF(cx - spacing / 2, h - 13, spacing, 12), Qt.AlignmentFlag.AlignCenter, gb_txt)


class VoiceWaveWidget(QWidget):
    """Circular pulsing voice orb + animated dot waveform line for Voice Assistant panel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "NOMINAL"
        self._phase = 0.0
        self._mic_level = 0.0
        self.setFixedHeight(44)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_state(self, state: str) -> None:
        self._state = (state or "NOMINAL").upper()
        if self.isVisible():
            self.update()

    def set_mic_level(self, level: float) -> None:
        self._mic_level = max(0.0, min(1.0, float(level)))
        if self.isVisible():
            self.update()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        active = self._state in ("LISTENING", "SPEAKING", "THINKING", "SCANNING")
        self._phase += (0.28 + self._mic_level * 0.25) if active else 0.07
        if self._state != "LISTENING" and self._mic_level > 0.0:
            self._mic_level = max(0.0, self._mic_level - 0.1)
        if active or int(self._phase * 10) % 2 == 0:
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        h = float(self.height())
        w = float(self.width())
        cy = h / 2.0
        cx = 22.0
        col = STATE_GLOW_COLORS.get(self._state, COL_CYAN)
        active = self._state in ("LISTENING", "SPEAKING", "THINKING", "SCANNING")
        lvl = self._mic_level if self._state == "LISTENING" else (0.45 if self._state == "SPEAKING" else 0.0)

        # Glowing outer circle mic badge
        r = 16.0 + (math.sin(self._phase) * 1.8 + lvl * 3.5 if active else 0.0)
        glow = QRadialGradient(QPointF(cx, cy), r + 6.0)
        glow.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), int(110 + lvl * 110)))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r + 6.0, r + 6.0)

        p.setBrush(QColor(10, 30, 52, 235))
        p.setPen(QPen(col, 1.8))
        p.drawEllipse(QPointF(cx, cy), 15.0, 15.0)
        p.setPen(QPen(QColor(220, 250, 255), 1.4))
        p.drawEllipse(QPointF(cx, cy), 11.5, 11.5)

        # Tiny mic glyph
        p.setBrush(QColor(225, 252, 255))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(cx - 2.6, cy - 6.0, 5.2, 8.2), 2.5, 2.5)
        p.setPen(QPen(QColor(225, 252, 255), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(cx - 5.2, cy - 3.0, 10.4, 8.0), 180 * 16, 180 * 16)
        p.drawLine(QPointF(cx, cy + 5.0), QPointF(cx, cy + 7.5))

        # Horizontal waveform bars
        start_x = 48.0
        end_x = w - 6.0
        bars = max(12, int((end_x - start_x) / 6.0))
        for i in range(bars):
            x = start_x + i * 6.0
            env = math.sin((i / max(1, bars - 1)) * math.pi)
            amp = (1.5 + abs(math.sin(self._phase + i * 0.48)) * 12.0 * env) if active else 1.4
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 220 if active else 115), 2.2))
            p.drawLine(QPointF(x, cy - amp), QPointF(x, cy + amp))


class HolographicCoreWidget(QWidget):
    """Stunning concentric Blue Iris / Stark Core centerpiece with corner targeting brackets."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "NOMINAL"
        self._watching = False
        self._agent_on = False
        self._angle = 0.0
        self._pulse = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(260, 260)

        self._timer = QTimer(self)
        self._timer.setInterval(110)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_state(self, state: str) -> None:
        self._state = (state or "NOMINAL").upper()
        target_ms = 110 if self._state == "NOMINAL" else 50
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
        speed = 0.65
        if self._state in ("THINKING", "EXECUTING", "SPEAKING"):
            speed = 2.1
        elif self._state == "SCANNING":
            speed = 3.2
        elif self._state == "LISTENING":
            speed = 1.65
        elif self._agent_on:
            speed = 1.15
        self._angle = (self._angle + speed * dt_scale) % 360.0
        self._pulse = (self._pulse + 0.065 * dt_scale * (1.4 if speed > 1.5 else 1.0)) % (math.pi * 2)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) * 0.36
        if r < 40:
            return

        base = STATE_GLOW_COLORS.get(self._state, STATE_GLOW_COLORS["NOMINAL"])
        if self._state == "NOMINAL" and self._agent_on:
            base = STATE_GLOW_COLORS["AGENT"]
        pulse = (math.sin(self._pulse) + 1.0) * 0.5

        # Outer radial holographic haze
        halo = QRadialGradient(QPointF(cx, cy), r * 1.48)
        halo.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), int(72 + pulse * 38)))
        halo.setColorAt(0.55, QColor(base.red(), base.green(), base.blue(), 22))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), r * 1.48, r * 1.48)

        # Horizontal tactical hairline connectors out to side panels
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 75), 1.0))
        p.drawLine(QPointF(0, cy), QPointF(cx - r * 1.08, cy))
        p.drawLine(QPointF(cx + r * 1.08, cy), QPointF(w, cy))

        # Square corner targeting brackets (┌ ┐ └ ┘)
        b_rad = r * 1.16
        b_len = r * 0.16
        p.setPen(QPen(QColor(195, 238, 255, 195), 1.8))
        for sx in (-1, 1):
            for sy in (-1, 1):
                bx = cx + sx * b_rad
                by = cy + sy * b_rad
                p.drawLine(QPointF(bx, by), QPointF(bx - sx * b_len, by))
                p.drawLine(QPointF(bx, by), QPointF(bx, by - sy * b_len))

        # Outermost thin technical measurement rings
        p.setBrush(Qt.BrushStyle.NoBrush)
        for scale, alpha in ((1.06, 95), (0.98, 120), (0.89, 75)):
            p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), alpha), 1.0))
            p.drawEllipse(QPointF(cx, cy), r * scale, r * scale)

        # Outer segmented rotating telemetry arcs
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 0.55)
        arc_pen = QPen(QColor(125, 224, 255, 175), max(1.6, r * 0.018))
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(arc_pen)
        outer_rect = QRectF(-r * 1.02, -r * 1.02, r * 2.04, r * 2.04)
        for i in range(4):
            p.drawArc(outer_rect, int((i * 90 + 18) * 16), int(52 * 16))
        p.restore()

        # Deep armored iris housing
        iris_bg = QRadialGradient(QPointF(cx, cy), r * 0.72)
        iris_bg.setColorAt(0.0, QColor(4, 8, 18, 248))
        iris_bg.setColorAt(0.58, QColor(12, 46, 98, 242))
        iris_bg.setColorAt(0.82, QColor(24, 148, 255, 210))
        iris_bg.setColorAt(1.0, QColor(6, 18, 36, 238))
        p.setBrush(iris_bg)
        p.setPen(QPen(QColor(135, 228, 255, 210), 2.2))
        p.drawEllipse(QPointF(cx, cy), r * 0.68, r * 0.68)

        # Precision radial compass ticks around the iris rim
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 0.4)
        for i in range(60):
            p.save()
            p.rotate(i * 6)
            major = i % 5 == 0
            p.setPen(QPen(QColor(168, 236, 255, 195 if major else 85), 1.5 if major else 0.9))
            p.drawLine(QPointF(0, -r * (0.61 if major else 0.64)), QPointF(0, -r * 0.68))
            p.restore()
        p.restore()

        # Counter-rotating inner holographic iris turbine arcs
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 1.1)
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 230), max(2.8, r * 0.042)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        tur_rect = QRectF(-r * 0.56, -r * 0.56, r * 1.12, r * 1.12)
        for i in range(8):
            p.drawArc(tur_rect, int((i * 45 + 6) * 16), int(26 * 16))
        p.restore()

        # Radiant iris fiber filaments
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 0.2)
        for i in range(42):
            ang = math.radians(i * (360.0 / 42.0))
            inner_r = r * (0.20 + (0.04 if i % 2 == 0 else 0.0))
            outer_r = r * (0.43 + pulse * 0.028 + (0.05 if i % 3 == 0 else 0.0))
            alpha = 185 if i % 3 == 0 else 95
            p.setPen(QPen(QColor(115, 226, 255, alpha), 1.2 if i % 3 == 0 else 0.7))
            p.drawLine(
                QPointF(math.cos(ang) * inner_r, math.sin(ang) * inner_r),
                QPointF(math.cos(ang) * outer_r, math.sin(ang) * outer_r),
            )
        p.restore()

        # Bright inner aperture ring + deep black pupil
        pupil_r = r * (0.22 + pulse * 0.018)
        p.setBrush(QColor(3, 7, 14, 255))
        p.setPen(QPen(QColor(195, 245, 255, 235), max(1.8, r * 0.022)))
        p.drawEllipse(QPointF(cx, cy), pupil_r, pupil_r)

        # Tiny specular core glint
        p.setBrush(QColor(210, 248, 255, 225))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx - pupil_r * 0.34, cy - pupil_r * 0.34), max(2.0, pupil_r * 0.14), max(2.0, pupil_r * 0.14))

        # Smart Screen Watch amber arc
        if self._watching:
            p.save()
            p.translate(cx, cy)
            p.rotate(self._angle * 1.55)
            wp = QPen(QColor(246, 200, 95, int(170 + pulse * 70)), max(2.0, r * 0.025))
            wp.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(wp)
            p.setBrush(Qt.BrushStyle.NoBrush)
            wr = QRectF(-r * 0.80, -r * 0.80, r * 1.60, r * 1.60)
            p.drawArc(wr, 20 * 16, 55 * 16)
            p.drawArc(wr, 200 * 16, 55 * 16)
            p.restore()

        # Agent mode emerald pulse arcs
        if self._agent_on:
            p.save()
            p.translate(cx, cy)
            p.rotate(-self._angle * 1.25)
            ap = QPen(QColor(0, 245, 160, int(155 + pulse * 85)), max(2.0, r * 0.024))
            ap.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(ap)
            p.setBrush(Qt.BrushStyle.NoBrush)
            ar = QRectF(-r * 0.85, -r * 0.85, r * 1.70, r * 1.70)
            p.drawArc(ar, 110 * 16, 50 * 16)
            p.drawArc(ar, 290 * 16, 50 * 16)
            p.restore()

        # Subtle state tag right under brackets
        label_text = "AGENT READY" if (self._state == "NOMINAL" and self._agent_on) else self._state
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.setPen(QColor(base.red(), base.green(), base.blue(), 220))
        p.drawText(QRectF(0, cy + b_rad + 6, w, 18), Qt.AlignmentFlag.AlignCenter, label_text)


class SystemTelemetrySampler:
    """Lightweight live system metrics reader (works with or without psutil)."""

    def __init__(self) -> None:
        self._last_net: Tuple[float, float] | None = None
        self._last_net_ts: float = 0.0
        self._tick = 0
        self.core_history: Deque[float] = deque([12.0] * 8, maxlen=8)

    def sample(self) -> dict:
        import time

        self._tick += 1
        cpu_pct = 0.0
        mem_pct = 0.0
        cores: List[float] = []
        down_kbs = 0.0
        up_kbs = 0.0
        drives: List[Tuple[str, float, float]] = []

        try:
            import psutil  # type: ignore

            cpu_pct = float(psutil.cpu_percent(interval=None))
            mem_pct = float(psutil.virtual_memory().percent)
            per_cpu = psutil.cpu_percent(interval=None, percpu=True)
            cores = [float(x) for x in per_cpu[:10]] if per_cpu else [cpu_pct] * 6

            now = time.time()
            nio = psutil.net_io_counters()
            if self._last_net is not None and now > self._last_net_ts:
                dt = max(0.1, now - self._last_net_ts)
                down_kbs = max(0.0, (nio.bytes_recv - self._last_net[0]) / dt / 1024.0)
                up_kbs = max(0.0, (nio.bytes_sent - self._last_net[1]) / dt / 1024.0)
            self._last_net = (float(nio.bytes_recv), float(nio.bytes_sent))
            self._last_net_ts = now

            if sys.platform.startswith("win"):
                for part in psutil.disk_partitions(all=False):
                    try:
                        usage = psutil.disk_usage(part.mountpoint)
                        letter = part.device.replace(":\\", "").replace(":", "")[:2] or part.mountpoint[:2]
                        drives.append((letter, float(usage.percent), float(usage.free) / (1024**3)))
                    except Exception:
                        continue
            else:
                usage = shutil.disk_usage("/")
                used_pct = (usage.used / usage.total * 100.0) if usage.total else 0.0
                drives.append(("/", used_pct, float(usage.free) / (1024**3)))
        except Exception:
            cpu_pct = 8.0 + (math.sin(self._tick * 0.4) + 1.0) * 6.0
            mem_pct = 42.0
            cores = [max(5.0, cpu_pct + (i * 3 - 6)) for i in range(max(4, min(8, os.cpu_count() or 6)))]
            try:
                usage = shutil.disk_usage(os.path.abspath(os.sep))
                used_pct = (usage.used / usage.total * 100.0) if usage.total else 0.0
                drives.append(("C" if sys.platform.startswith("win") else "/", used_pct, float(usage.free) / (1024**3)))
            except Exception:
                drives = [("C", 50.0, 50.0)]

        if not drives:
            drives = [("C", 50.0, 50.0)]
        primary_drive = drives[0]
        return {
            "cpu_pct": cpu_pct,
            "mem_pct": mem_pct,
            "cores": cores,
            "down_kbs": down_kbs,
            "up_kbs": up_kbs,
            "drives": drives,
            "primary_drive_pct": primary_drive[1],
            "primary_drive_free_gb": primary_drive[2],
            "primary_drive_name": primary_drive[0],
        }


class ReactorFrameWidget(QWidget):
    """Holographic targeting frame wrapped around the ORIGINAL Iron Man Arc Reactor.

    Paints corner brackets, thin compass rings, degree ticks and long hairline
    connectors that reach out towards the side panels (as in the reference HUD),
    while the classic ``ArcReactorWidget`` stays as the centrepiece (no eyeball).
    """

    def __init__(self, reactor_size: int = 300, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from .hud_widgets import ArcReactorWidget  # local import avoids cycles

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(reactor_size + 120, reactor_size + 40)
        self.reactor = ArcReactorWidget(self, size=reactor_size, show_label=True)
        self.reactor.setFixedSize(reactor_size, reactor_size)
        self._reactor_size = reactor_size
        self._angle = 0.0
        self._flow = 0.0

        self._last_tick_ts = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)  # 60 FPS surrounding HUD frame rotation
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # Forward the reactor API so the frame can be used directly too
    def set_state(self, state: str) -> None:
        self.reactor.set_state(state)
        self.update()

    def set_watching(self, watching: bool) -> None:
        self.reactor.set_watching(watching)

    def set_agent_mode(self, enabled: bool) -> None:
        self.reactor.set_agent_mode(enabled)

    def set_code_mode(self, enabled: bool) -> None:
        if hasattr(self.reactor, "set_code_mode"):
            self.reactor.set_code_mode(enabled)

    def replay_agent_rift(self) -> None:
        if hasattr(self.reactor, "replay_agent_rift"):
            self.reactor.replay_agent_rift()

    def replay_code_rift(self) -> None:
        if hasattr(self.reactor, "replay_code_rift"):
            self.reactor.replay_code_rift()

    def set_voice_chat_active(self, active: bool) -> None:
        if hasattr(self.reactor, "set_voice_chat_active"):
            self.reactor.set_voice_chat_active(active)

    def set_theme_colors(self, normal_start: str, normal_end: str, agent_start: str, agent_end: str) -> None:
        if hasattr(self.reactor, "set_theme_colors"):
            self.reactor.set_theme_colors(normal_start, normal_end, agent_start, agent_end)

    def set_fps(self, fps: int) -> None:
        clamped = max(30, min(165, int(fps or 60)))
        ms = max(6, int(round(1000.0 / clamped)))
        if self._timer.interval() != ms:
            self._timer.setInterval(ms)
        if hasattr(self.reactor, "set_fps"):
            self.reactor.set_fps(clamped)

    def set_mic_level(self, level: float) -> None:
        self.reactor.set_mic_level(level)

    def state(self) -> str:
        return self.reactor.state()

    def resizeEvent(self, event) -> None:  # keep reactor centred
        super().resizeEvent(event)
        s = min(self._reactor_size, max(120, min(self.width() - 40, self.height() - 20)))
        self.reactor.setFixedSize(s, s)
        self.reactor.move(int((self.width() - s) / 2), int((self.height() - s) / 2))

    def _tick(self) -> None:
        if not self.isVisible():
            self._last_tick_ts = 0.0
            return
        import time as _t

        now = _t.monotonic()
        dt_sec = 0.033 if self._last_tick_ts <= 0.0 else min(0.08, max(0.008, now - self._last_tick_ts))
        self._last_tick_ts = now
        dt_scale = dt_sec / 0.033
        st = self.reactor.state()
        fast = st in ("THINKING", "EXECUTING", "SPEAKING", "SCANNING", "LISTENING")
        self._angle = (self._angle + (0.95 if fast else 0.35) * dt_scale) % 360.0
        self._flow = (self._flow + (0.020 if fast else 0.008) * dt_scale) % 1.0
        self.update()

    def _color(self) -> QColor:
        st = self.reactor.state()
        if st == "NOMINAL" and getattr(self.reactor, "_agent_on", False):
            st = "AGENT"
        return QColor(STATE_GLOW_COLORS.get(st, STATE_GLOW_COLORS["NOMINAL"]))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        geo = self.reactor.geometry()
        cx, cy = geo.center().x() + 0.5, geo.center().y() + 0.5
        R = geo.width() * 0.5
        col = self._color()

        def c(alpha: int) -> QColor:
            return QColor(col.red(), col.green(), col.blue(), alpha)

        p.setBrush(Qt.BrushStyle.NoBrush)

        # Thin static outer rings
        p.setPen(QPen(c(90), 1.0))
        p.drawEllipse(QPointF(cx, cy), R * 1.08, R * 1.08)
        p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 52), 0.9))
        p.drawEllipse(QPointF(cx, cy), R * 1.34, R * 1.34)

        # Slowly rotating dashed compass ring with degree ticks
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle)
        for i in range(72):
            major = i % 6 == 0
            p.setPen(QPen(c(175 if major else 65), 1.4 if major else 0.85))
            ang = math.radians(i * 5)
            r1 = R * (1.15 if major else 1.18)
            r2 = R * 1.22
            p.drawLine(QPointF(math.cos(ang) * r1, math.sin(ang) * r1), QPointF(math.cos(ang) * r2, math.sin(ang) * r2))
        arc_pen = QPen(c(210), 2.3)
        arc_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(arc_pen)
        rr = R * 1.27
        for k in range(3):
            p.drawArc(QRectF(-rr, -rr, rr * 2, rr * 2), int((k * 120 + 10) * 16), int(46 * 16))
        p.restore()

        # Counter-rotating inner hairline arcs
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 1.6)
        p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 110), 1.1))
        r3 = R * 1.40
        for k in range(4):
            p.drawArc(QRectF(-r3, -r3, r3 * 2, r3 * 2), int((k * 90 + 20) * 16), int(30 * 16))
        p.restore()

        # Degree labels (static)
        font = QFont("Consolas", 7)
        p.setFont(font)
        p.setPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 185))
        for deg in (0, 90, 180, 270):
            a = math.radians(deg - 90)
            tx = cx + math.cos(a) * R * 1.50
            ty = cy + math.sin(a) * R * 1.50
            p.drawText(QRectF(tx - 16, ty - 7, 32, 14), Qt.AlignmentFlag.AlignCenter, f"{deg:03d}")

        # Corner brackets
        half = R * 1.62
        bl = R * 0.22
        p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 195), 1.7))
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = cx + sx * half, cy + sy * half * 0.86
                p.drawLine(QPointF(x0, y0), QPointF(x0 - sx * bl, y0))
                p.drawLine(QPointF(x0, y0), QPointF(x0, y0 - sy * bl))

        # Long hairline connectors reaching to the side panels
        conn_pen = QPen(QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 115), 1.1)
        for sx in (-1, 1):
            for sy in (-1, 1):
                a = math.radians(-40 if sy < 0 else 40)
                sxp = cx + sx * math.cos(a) * R * 1.34
                syp = cy + math.sin(a) * R * 1.34
                kx = cx + sx * R * 1.78
                ky = cy + sy * R * 0.98
                ex = 2.0 if sx < 0 else w - 2.0
                pts = [QPointF(sxp, syp), QPointF(kx, ky), QPointF(ex, ky)]
                p.setPen(conn_pen)
                p.drawPolyline(QPolygonF(pts))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c(220))
                p.drawEllipse(QPointF(sxp, syp), 2.2, 2.2)
                p.drawRect(QRectF(ex - 2.5, ky - 2.5, 5, 5))
                # Travelling data pulse along the horizontal run
                t = (self._flow + (0.5 if sy > 0 else 0.0)) % 1.0
                px = kx + (ex - kx) * t
                pulse = QRadialGradient(QPointF(px, ky), 6)
                pulse.setColorAt(0.0, QColor(220, 250, 255, 230))
                pulse.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setBrush(pulse)
                p.drawEllipse(QPointF(px, ky), 6, 6)
                p.setBrush(Qt.BrushStyle.NoBrush)

        # Small readouts next to brackets
        p.setFont(QFont("Consolas", 8))
        p.setPen(QColor(150, 215, 245, 190))
        st = self.reactor.state()
        p.drawText(QRectF(cx - half, cy - half * 0.86 - 18, 200, 14), Qt.AlignmentFlag.AlignLeft, "ARC REACTOR // MK-85")
        p.drawText(QRectF(cx + half - 200, cy - half * 0.86 - 18, 200, 14), Qt.AlignmentFlag.AlignRight, f"CORE {st}")
        p.drawText(QRectF(cx - half, cy + half * 0.86 + 4, 200, 14), Qt.AlignmentFlag.AlignLeft, "PWR 100%  •  OUTPUT 3 GJ/s")
        p.drawText(QRectF(cx + half - 200, cy + half * 0.86 + 4, 200, 14), Qt.AlignmentFlag.AlignRight, f"AZ {int(self._angle):03d}°")


class AccountsGridWidget(QWidget):
    """Compact two-column ACCOUNTS list (Calendar / Drive / GitHub / Gmail ...) with status dots."""

    DEFAULT_ITEMS = ("Calendar", "Drive", "GitHub", "Gmail", "Phone", "Sheets", "YouTube", "Ollama")

    def __init__(self, items=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(3)
        self._labels: dict = {}
        for i, name in enumerate(items or self.DEFAULT_ITEMS):
            lbl = QLabel()
            lbl.setTextFormat(Qt.TextFormat.RichText)
            self._labels[name] = lbl
            grid.addWidget(lbl, i // 2, i % 2)
            self.set_status(name, "Not set up", False)

    def set_status(self, name: str, text: str, ok: bool) -> None:
        lbl = self._labels.get(name)
        if lbl is None:
            return
        dot = "#00f5a0" if ok else "#5b7f99"
        txt_col = "#9ff5d4" if ok else "#6f97b2"
        lbl.setText(
            f"<span style='color:{dot}; font-size:9px;'>●</span> "
            f"<span style='color:#d8f2ff; font-size:10px;'>{name}</span> "
            f"<span style='color:{txt_col}; font-size:9px;'>{text}</span>"
        )


class ClickRippleOverlay(QWidget):
    """Transparent click-through overlay rendering holographic click ripples and open/close scan sweeps."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._ripples: List[list] = []  # [x, y, progress 0..1]
        self._sweeps: List[list] = []   # [opening: bool, progress 0..1]

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # 60 FPS while active, 0% CPU when idle
        self._timer.timeout.connect(self._tick)

    def spawn(self, pos: QPointF | object) -> None:
        pt = QPointF(pos)
        self._ripples.append([pt.x(), pt.y(), 0.0])
        if len(self._ripples) > 12:
            self._ripples.pop(0)
        self.raise_()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def trigger_sweep(self, opening: bool = True) -> None:
        self._sweeps.append([bool(opening), 0.0])
        self.raise_()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _tick(self) -> None:
        next_ripples: List[list] = []
        for r in self._ripples:
            r[2] += 0.055  # ~300 ms
            if r[2] < 1.0:
                next_ripples.append(r)
        self._ripples = next_ripples

        next_sweeps: List[list] = []
        for s in self._sweeps:
            s[1] += 0.048  # ~330 ms
            if s[1] < 1.0:
                next_sweeps.append(s)
        self._sweeps = next_sweeps

        if not self._ripples and not self._sweeps:
            self._timer.stop()
        self.update()

    def paintEvent(self, _event) -> None:
        if not self._ripples and not self._sweeps:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())

        # Holographic open/close scan-sweep + expanding center ring
        for opening, t in self._sweeps:
            ease = 1.0 - (1.0 - t) ** 3
            alpha = int((1.0 - t) * 165)
            y = (h * ease) if opening else (h * (1.0 - ease))
            grad = QLinearGradient(0, y - 28, 0, y + 28)
            grad.setColorAt(0.0, QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 0))
            grad.setColorAt(0.5, QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), alpha))
            grad.setColorAt(1.0, QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 0))
            p.fillRect(QRectF(0, y - 28, w, 56), grad)
            p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), min(255, alpha + 50)), 1.6))
            p.drawLine(QPointF(0, y), QPointF(w, y))
            # Subtle pixel accent squares riding along the sweep line
            p.setPen(Qt.PenStyle.NoPen)
            step = max(48.0, w / 16.0)
            px_x = step * 0.5
            while px_x < w:
                sq = 5.0 if int(px_x / step) % 2 == 0 else 3.5
                p.setBrush(QColor(240, 248, 255, alpha))
                p.drawRect(QRectF(px_x - sq / 2.0, y - sq / 2.0, sq, sq))
                px_x += step

            # Center iris ring
            cx, cy = w * 0.5, h * 0.5
            max_r = min(w, h) * 0.42
            rad = (max_r * ease) if opening else (max_r * (1.0 - ease))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), alpha), 2.0))
            p.drawEllipse(QPointF(cx, cy), rad, rad)

        # Glowing particle-burst click animation (replaces plain line rings)
        import math as _math

        for x, y, t in self._ripples:
            ease = 1.0 - (1.0 - t) ** 3
            alpha = int((1.0 - t) * 240)
            p_start = getattr(self, "_theme_start", QColor(56, 189, 248))
            p_end = getattr(self, "_theme_end", QColor(13, 71, 161))

            # Soft radial burst flash
            if t < 0.5:
                f_alpha = int((1.0 - t / 0.5) * 145)
                glow = QRadialGradient(QPointF(x, y), 22.0 + ease * 18.0)
                glow.setColorAt(0.0, QColor(255, 255, 255, f_alpha))
                glow.setColorAt(0.45, QColor(p_start.red(), p_start.green(), p_start.blue(), int(f_alpha * 0.75)))
                glow.setColorAt(1.0, QColor(p_end.red(), p_end.green(), p_end.blue(), 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(x, y), 22.0 + ease * 18.0, 22.0 + ease * 18.0)

            # Subtle fading halo ring
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(p_start.red(), p_start.green(), p_start.blue(), int(alpha * 0.55)), 1.4))
            r1 = 4.0 + ease * 26.0
            p.drawEllipse(QPointF(x, y), r1, r1)

            # 16 radiating glowing particles
            p.setPen(Qt.PenStyle.NoPen)
            seed = (int(x * 7 + y * 13) % 360) * 0.0174533
            for i in range(16):
                ang = seed + (i / 16.0) * _math.pi * 2.0 + ((i % 3) - 1) * 0.14
                spd = 18.0 + (i % 5) * 9.0
                px = x + _math.cos(ang) * (ease * spd)
                py = y + _math.sin(ang) * (ease * spd)
                pr = max(1.0, (1.0 - t) * (2.6 + (i % 3) * 1.1))
                mix = i / 15.0
                cr = int(p_start.red() * (1 - mix) + p_end.red() * mix)
                cg = int(p_start.green() * (1 - mix) + p_end.green() * mix)
                cb = int(p_start.blue() * (1 - mix) + p_end.blue() * mix)
                p.setBrush(QColor(cr, cg, cb, int(alpha * 0.45)))
                p.drawEllipse(QPointF(px, py), pr * 2.1, pr * 2.1)
                p.setBrush(QColor(min(255, cr + 70), min(255, cg + 70), min(255, cb + 70), alpha))
                if i % 2 == 0:
                    # Crisp pixel square spark
                    sq = pr * 2.0
                    p.drawRect(QRectF(px - sq / 2.0, py - sq / 2.0, sq, sq))
                else:
                    p.drawEllipse(QPointF(px, py), pr, pr)

    def set_theme_colors(self, start_hex: str, end_hex: str) -> None:
        self._theme_start = QColor(start_hex)
        self._theme_end = QColor(end_hex)

    def set_fps(self, fps: int) -> None:
        clamped = max(30, min(165, int(fps or 60)))
        ms = max(6, int(round(1000.0 / clamped)))
        if self._timer.interval() != ms:
            self._timer.setInterval(ms)


class AgentTaskBarWidget(ChamferPanel):
    """Live holographic Agent Mode Task Bar showing the goal, progress, and step checklist."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("AGENT MIND & TASK BAR", "READY", parent=parent, cut=10.0, accent=COL_EMERALD, closable=True)
        self._mind_label = QLabel("Mind: Ready — autonomous SEE → THINK → WONDER → DO loop.")
        self._mind_label.setWordWrap(True)
        self.body_layout.addWidget(self._mind_label)

        self._goal_label = QLabel("Agent Mode active — K.A.U.L. will plan, think, and loop until done.")
        self._goal_label.setWordWrap(True)
        self.body_layout.addWidget(self._goal_label)

        self._progress_bar = SegmentedBarWidget("Progress", "0%", segments=24)
        self.body_layout.addWidget(self._progress_bar)

        self._steps_label = QLabel("Waiting for task...")
        self._steps_label.setWordWrap(True)
        self._steps_label.setTextFormat(Qt.TextFormat.RichText)
        self.body_layout.addWidget(self._steps_label)
        self.apply_mode_theme("normal")

    def apply_mode_theme(self, mode: str) -> None:
        m = (mode or "normal").lower()
        if m == "agent":
            bg, bd, fg, sub, mut = "rgba(62, 10, 14, 175)", "rgba(255, 107, 107, 0.50)", "#ffe4e0", "#ffd0c8", "#ff9e92"
        elif m == "code":
            bg, bd, fg, sub, mut = "rgba(6, 46, 28, 175)", "rgba(74, 222, 128, 0.50)", "#dcfce7", "#bbf7d0", "#86efac"
        else:
            bg, bd, fg, sub, mut = "rgba(0, 42, 64, 150)", "rgba(0, 229, 255, 0.35)", "#a8f5ff", "#cceeff", "#9ad0ec"
        self._mind_label.setStyleSheet(
            f"color: {fg}; background: {bg}; border: 1px solid {bd}; border-radius: 4px; "
            "padding: 4px 7px; font-family: Consolas, 'Microsoft YaHei UI'; font-size: 10px;"
        )
        self._goal_label.setStyleSheet(f"color: {sub}; font-size: 10px; font-weight: 600;")
        self._steps_label.setStyleSheet(f"color: {mut}; font-size: 10px; line-height: 1.35;")
        self.update()

    def set_thinking(self, text: str) -> None:
        clean = (text or "").strip().replace("\n", " ")
        if len(clean) > 220:
            clean = clean[:217] + "..."
        self._mind_label.setText(clean or "Thinking...")

    def reset_idle(self, planning: bool = False) -> None:
        acc_hex = COL_CYAN_BRIGHT.name()
        if planning:
            self.set_right_text("THINKING...")
            self._mind_label.setText("Planning how to complete your goal autonomously...")
            self._goal_label.setText("Analyzing request & building task checklist...")
            self._progress_bar.set_value(8.0, "PLAN")
            self._steps_label.setText(f"<span style='color:{acc_hex};'>▶ Planning steps...</span>")
        else:
            self.set_right_text("READY")
            self._mind_label.setText("Mind: Ready — autonomous SEE → THINK → WONDER → DO loop.")
            self._goal_label.setText("Agent Mode active — K.A.U.L. will plan, think, and loop until done.")
            self._progress_bar.set_value(0.0, "0%")
            self._steps_label.setText(f"<span style='color:{acc_hex};'>Waiting for task...</span>")

    def set_plan(self, goal: str, steps: list) -> None:
        if not steps:
            self.reset_idle(planning=False)
            return
        total = len(steps)
        done = sum(1 for s in steps if str(s.get("status", "")).lower() == "done")
        pct = (done / total) * 100.0 if total else 0.0
        self.set_right_text(f"{done} / {total} DONE")
        self._goal_label.setText(goal or "Autonomous Task")
        self._progress_bar.set_value(pct, f"{int(pct)}%", warn_amber=False)

        rows = []
        for idx, s in enumerate(steps[:8], 1):
            st = str(s.get("status", "pending")).lower()
            title = str(s.get("title", "")).replace("<", "&lt;").replace(">", "&gt;")
            if st == "done":
                rows.append(f"<span style='color:#00f5a0;'>✓</span> <span style='color:#9ff5d4;'>{idx}. {title}</span>")
            elif st == "in_progress":
                rows.append(f"<span style='color:#7ae2ff;'><b>▶ {idx}. {title}</b></span>")
            elif st == "failed":
                rows.append(f"<span style='color:#ff6b7a;'>✕ {idx}. {title}</span>")
            else:
                rows.append(f"<span style='color:#6f97b2;'>○ {idx}. {title}</span>")
        if len(steps) > 8:
            rows.append(f"<span style='color:#7eb8d6;'>... +{len(steps) - 8} more</span>")
        self._steps_label.setText("<br>".join(rows))


class BracketPanel(QFrame):
    """Minimalist dark-teal glass panel with glowing cyan L-shaped corner brackets (photo-2.png style)."""

    def __init__(
        self,
        title: str,
        right_text: str = "",
        parent: QWidget | None = None,
        accent: QColor | None = None,
        closable: bool = False,
    ) -> None:
        super().__init__(parent)
        self._accent = accent or QColor(0, 224, 255)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.on_visibility_changed = None

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(11, 8, 11, 9)
        self._root.setSpacing(5)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet(
            "color: #bceeff; font-family: 'Consolas', 'Segoe UI'; font-size: 10px; font-weight: 700; letter-spacing: 1.5px;"
        )
        hdr.addWidget(self.title_label)
        hdr.addStretch()
        self.right_label = QLabel(right_text)
        self.right_label.setStyleSheet(
            "color: #79cce8; font-family: 'Consolas'; font-size: 9px;"
        )
        hdr.addWidget(self.right_label)
        if closable:
            cb = QPushButton("✕")
            cb.setFixedSize(16, 16)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.setStyleSheet(
                "QPushButton { background: transparent; color: #79cce8; border: none; font-size: 10px; padding: 0px; }"
                "QPushButton:hover { color: #ff7a88; }"
            )
            cb.clicked.connect(lambda: self.set_panel_visible(False))
            hdr.addWidget(cb)
        self._root.addLayout(hdr)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 2, 0, 0)
        self.body_layout.setSpacing(4)
        self._root.addLayout(self.body_layout, stretch=1)

    def set_right_text(self, text: str) -> None:
        self.right_label.setText(text)

    def set_panel_visible(self, visible: bool) -> None:
        target = bool(visible)
        eff = self.graphicsEffect()
        if not isinstance(eff, QGraphicsOpacityEffect):
            eff = QGraphicsOpacityEffect(self)
            self.setGraphicsEffect(eff)
        prev = getattr(self, "_panel_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        if target:
            eff.setOpacity(0.0)
            self.setVisible(True)
            anim = QPropertyAnimation(eff, b"opacity", self)
            anim.setDuration(190)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._panel_anim = anim
            anim.start()
        else:
            if not self.isVisible():
                return
            anim = QPropertyAnimation(eff, b"opacity", self)
            anim.setDuration(150)
            anim.setStartValue(eff.opacity())
            anim.setEndValue(0.0)
            anim.setEasingCurve(QEasingCurve.Type.InCubic)
            anim.finished.connect(lambda: self.setVisible(False))
            self._panel_anim = anim
            anim.start()

    def toggle_panel(self) -> None:
        self.set_panel_visible(not self.isVisible())

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        r = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        p.fillRect(r, QColor(4, 15, 26, 168))
        p.setPen(QPen(QColor(self._accent.red(), self._accent.green(), self._accent.blue(), 68), 1.0))
        p.drawRect(r)

        # Glowing cyan L-shaped corner brackets
        bl = 10.0
        p.setPen(QPen(QColor(self._accent.red(), self._accent.green(), self._accent.blue(), 230), 1.7))
        for sx, x0 in ((1, r.left()), (-1, r.right())):
            for sy, y0 in ((1, r.top()), (-1, r.bottom())):
                p.drawLine(QPointF(x0, y0), QPointF(x0 + sx * bl, y0))
                p.drawLine(QPointF(x0, y0), QPointF(x0, y0 + sy * bl))

        # Subtle header divider
        p.setPen(QPen(QColor(self._accent.red(), self._accent.green(), self._accent.blue(), 55), 1.0))
        p.drawLine(QPointF(10, 26), QPointF(w - 10, 26))


class MiniRingGaugeWidget(QWidget):
    """Row of 4 small glowing circular telemetry rings (top-left of photo-2.png)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(58)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._items = [("CPU", 0.0), ("MEM", 0.0), ("CORE", 85.0), ("DISK", 0.0)]

    def set_values(self, cpu: float, mem: float, core: float, disk: float) -> None:
        self._items = [("CPU", cpu), ("MEM", mem), ("CORE", core), ("DISK", disk)]
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        n = len(self._items)
        step = w / n
        for i, (lbl, val) in enumerate(self._items):
            cx = step * (i + 0.5)
            cy = 24.0
            rad = 17.0
            rect = QRectF(cx - rad, cy - rad, rad * 2, rad * 2)
            p.setPen(QPen(QColor(COL_STEEL.red(), COL_STEEL.green(), COL_STEEL.blue(), 130), 2.8))
            p.drawEllipse(rect)

            col = COL_AMBER if val >= 85.0 else COL_CYAN
            arc_pen = QPen(col, 3.0)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(arc_pen)
            span = int(-360.0 * max(0.05, min(1.0, val / 100.0)) * 16)
            p.drawArc(rect, 90 * 16, span)

            p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            p.setPen(QColor(238, 248, 255))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{int(val)}")

            p.setFont(QFont("Consolas", 7))
            p.setPen(COL_CYAN_BRIGHT)
            p.drawText(QRectF(cx - 24, 44, 48, 12), Qt.AlignmentFlag.AlignCenter, lbl)


class BigCoreRingWidget(QWidget):
    """Large glowing circular INTEGRITY / CORE gauge (top-right)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(114, 114)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._value = 96.0
        self._label = "INTEGRITY"
        self._angle = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(140)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_value(self, pct: float, label: str = "INTEGRITY") -> None:
        self._value = max(0.0, min(100.0, float(pct)))
        self._label = label
        if self.isVisible():
            self.update()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        self._angle = (self._angle + 0.9) % 360.0
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        rad = 44.0
        rect = QRectF(cx - rad, cy - rad, rad * 2, rad * 2)

        # Outer halo
        halo = QRadialGradient(QPointF(cx, cy), rad + 12)
        halo.setColorAt(0.65, QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 48))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), rad + 12, rad + 12)

        p.setBrush(QColor(COL_BG_DEEP.red(), COL_BG_DEEP.green(), COL_BG_DEEP.blue(), 205))
        p.setPen(QPen(QColor(COL_STEEL.red(), COL_STEEL.green(), COL_STEEL.blue(), 155), 3.0))
        p.drawEllipse(rect)

        arc_pen = QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 240), 4.0)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(arc_pen)
        p.drawArc(rect, int((90 - self._angle * 0.25) * 16), int(-360.0 * (self._value / 100.0) * 16))

        p.setFont(QFont("Consolas", 18, QFont.Weight.Bold))
        p.setPen(QColor(240, 250, 255))
        p.drawText(QRectF(cx - 34, cy - 18, 68, 24), Qt.AlignmentFlag.AlignCenter, f"{int(self._value)}")

        p.setFont(QFont("Consolas", 7, QFont.Weight.Bold))
        p.setPen(COL_CYAN_BRIGHT)
        p.drawText(QRectF(cx - 38, cy + 8, 76, 14), Qt.AlignmentFlag.AlignCenter, self._label)


class RadarWidget(QWidget):
    """Animated rotating radar sweep synced to active mode colors."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(168)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._angle = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        self._angle = (self._angle + 2.2) % 360.0
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        cx, cy = w * 0.5, (h - 18.0) * 0.5
        R = min(w * 0.36, (h - 24.0) * 0.45)

        p.setBrush(QColor(COL_BG_DEEP.red(), COL_BG_DEEP.green(), COL_BG_DEEP.blue(), 170))
        p.setPen(QPen(QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 135), 1.1))
        for f in (1.0, 0.66, 0.33):
            p.drawEllipse(QPointF(cx, cy), R * f, R * f)
            p.setBrush(Qt.BrushStyle.NoBrush)

        p.setPen(QPen(QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 75), 0.8))
        p.drawLine(QPointF(cx - R, cy), QPointF(cx + R, cy))
        p.drawLine(QPointF(cx, cy - R), QPointF(cx, cy + R))

        # Rotating sweep cone
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle)
        cone = QPainterPath()
        cone.moveTo(0, 0)
        cone.arcTo(QRectF(-R, -R, R * 2, R * 2), 0, 42)
        cone.closeSubpath()
        p.fillPath(cone, QColor(COL_CYAN.red(), COL_CYAN.green(), COL_CYAN.blue(), 46))
        p.setPen(QPen(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 215), 1.5))
        p.drawLine(QPointF(0, 0), QPointF(R, 0))
        p.restore()

        # Subtle target blips
        p.setPen(Qt.PenStyle.NoPen)
        for bx, by in ((-0.42, -0.25), (0.38, -0.35), (-0.22, 0.48)):
            p.setBrush(QColor(COL_CYAN_BRIGHT.red(), COL_CYAN_BRIGHT.green(), COL_CYAN_BRIGHT.blue(), 210))
            p.drawEllipse(QPointF(cx + bx * R, cy + by * R), 2.3, 2.3)

        p.setFont(QFont("Consolas", 7))
        p.setPen(QColor(115, 198, 226, 195))
        p.drawText(QRectF(4, h - 15, w - 8, 14), Qt.AlignmentFlag.AlignLeft, "RADAR // LOCAL GRID")
        p.drawText(QRectF(4, h - 15, w - 8, 14), Qt.AlignmentFlag.AlignRight, "CONTACTS: 3")


class TimelineStripWidget(QWidget):
    """Top-center horizontal day strip (01..31 with active day glowing, matching photo-2.png)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(22)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, _event) -> None:
        from datetime import datetime

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        today = datetime.now().day
        days = range(max(1, today - 11), min(32, today + 12))
        items = list(days)
        w = float(self.width())
        step = min(22.0, w / max(1, len(items)))
        start_x = (w - step * len(items)) * 0.5
        p.setFont(QFont("Consolas", 7, QFont.Weight.Bold))
        for i, d in enumerate(items):
            rx = QRectF(start_x + i * step, 2, step - 2, 16)
            if d == today:
                p.fillRect(rx, QColor(165, 245, 255, 235))
                p.setPen(QColor(4, 18, 30))
            else:
                p.setPen(QColor(72, 148, 182, 165))
                p.drawRect(rx)
            p.drawText(rx, Qt.AlignmentFlag.AlignCenter, f"{d:02d}")


class EcgWaveWidget(QWidget):
    """Bottom-right animated cyan ECG / neural pulse waveform (matching photo-2.png)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(38)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._phase = 0.0
        self._boost = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_boost(self, level: float) -> None:
        self._boost = max(0.0, min(1.0, float(level)))

    def _tick(self) -> None:
        if not self.isVisible():
            return
        self._phase = (self._phase + 0.14 + self._boost * 0.18) % (math.pi * 20)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        mid = h * 0.52
        pts = []
        n = 54
        for i in range(n):
            x = (i / (n - 1)) * w
            t = (i * 0.42 - self._phase) % (math.pi * 2)
            spike = 0.0
            if 0.6 < t < 1.1:
                spike = -math.sin((t - 0.6) / 0.5 * math.pi) * (0.65 + self._boost * 0.35)
            elif 1.1 <= t < 1.45:
                spike = math.sin((t - 1.1) / 0.35 * math.pi) * (0.45 + self._boost * 0.3)
            elif 1.55 < t < 1.95:
                spike = -math.sin((t - 1.55) / 0.4 * math.pi) * 0.25
            y = mid + spike * (h * 0.38)
            pts.append(QPointF(x, y))
        p.setPen(QPen(QColor(80, 232, 255, 220), 1.6))
        p.drawPolyline(QPolygonF(pts))


class StarfieldBackdrop(QWidget):
    """Drifting deep-space cyan bokeh starfield backdrop (matching photo-2.png)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        import random

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        rng = random.Random(42)
        self._stars = [
            [rng.random(), rng.random(), rng.uniform(0.8, 3.6), rng.uniform(0.0004, 0.0012), rng.randint(45, 165)]
            for _ in range(28)
        ]
        self._timer = QTimer(self)
        self._timer.setInterval(110)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        for s in self._stars:
            s[1] -= s[3]
            if s[1] < 0.0:
                s[1] = 1.0
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor(0, 120, 210, 26))
        bg.setColorAt(0.5, QColor(0, 140, 230, 34))
        bg.setColorAt(1.0, QColor(0, 100, 195, 38))
        p.fillRect(QRectF(0, 0, w, h), bg)

        p.setPen(Qt.PenStyle.NoPen)
        for sx, sy, rad, _spd, alpha in self._stars:
            p.setBrush(QColor(115, 235, 255, alpha))
            p.drawEllipse(QPointF(sx * w, sy * h), rad, rad)
