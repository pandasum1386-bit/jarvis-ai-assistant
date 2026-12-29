"""K.A.U.L. Custom Vector Icons (No Emoji), Bundled Font Loader & One-UI Theme Helpers.

K.A.U.L. — Keeping All Users Lazy
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFontDatabase,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

KAUL_FULL_NAME = "K.A.U.L. — Keeping All Users Lazy"
KAUL_SHORT_NAME = "KAUL"
KAUL_WAKE_WORDS = ["kaul", "高爾", "call", "koul"]

MODE_ACCENT_COLORS: Dict[str, str] = {
    "nominal": "#0a84ff",
    "standard": "#0a84ff",
    "agent": "#00d98b",
    "skydive": "#00d98b",
    "ptc": "#a855f7",
    "minimal": "#94a3b8",
    "creator": "#f59e0b",
    "voice": "#06b6d4",
    "danger": "#ff4d6d",
}

_LOADED_FONT_FAMILY: Optional[str] = None
_ICON_CACHE: Dict[tuple, QIcon] = {}


def load_kaul_font() -> str:
    """Load bundled AaYuanWeiTuSi rounded font and return its family name."""
    global _LOADED_FONT_FAMILY
    if _LOADED_FONT_FAMILY is not None:
        return _LOADED_FONT_FAMILY

    font_path = Path(__file__).resolve().parent / "assets" / "fonts" / "AaYuanWeiTuSi-2.ttf"
    if font_path.exists():
        try:
            fid = QFontDatabase.addApplicationFont(str(font_path))
            if fid >= 0:
                fams = QFontDatabase.applicationFontFamilies(fid)
                if fams:
                    _LOADED_FONT_FAMILY = fams[0]
                    return _LOADED_FONT_FAMILY
        except Exception:
            pass
    _LOADED_FONT_FAMILY = "Segoe UI"
    return _LOADED_FONT_FAMILY


def kaul_mode_color(mode: str) -> str:
    return MODE_ACCENT_COLORS.get((mode or "nominal").lower().strip(), "#0a84ff")


def is_kaul_wake_word(text: str) -> bool:
    """Return True if user speech contains any K.A.U.L. Cantonese/English wake word."""
    low = (text or "").lower().strip()
    return any(w in low for w in KAUL_WAKE_WORDS)


def _draw_icon(p: QPainter, name: str, s: float, col: QColor) -> None:
    pen = QPen(col, max(1.4, s * 0.1), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    cx, cy = s / 2.0, s / 2.0
    pad = s * 0.2

    if name == "mic":
        p.drawRoundedRect(QRectF(cx - s * 0.14, pad, s * 0.28, s * 0.4), s * 0.14, s * 0.14)
        p.drawArc(QRectF(cx - s * 0.26, s * 0.24, s * 0.52, s * 0.42), 180 * 16, 180 * 16)
        p.drawLine(QPointF(cx, s * 0.66), QPointF(cx, s * 0.82))
        p.drawLine(QPointF(cx - s * 0.16, s * 0.82), QPointF(cx + s * 0.16, s * 0.82))
    elif name == "mic_off":
        p.drawRoundedRect(QRectF(cx - s * 0.14, pad, s * 0.28, s * 0.4), s * 0.14, s * 0.14)
        p.drawLine(QPointF(pad, pad), QPointF(s - pad, s - pad))
    elif name == "upload":
        p.drawLine(QPointF(cx, s * 0.68), QPointF(cx, pad))
        p.drawLine(QPointF(cx - s * 0.2, s * 0.4), QPointF(cx, pad))
        p.drawLine(QPointF(cx + s * 0.2, s * 0.4), QPointF(cx, pad))
        p.drawLine(QPointF(pad, s * 0.78), QPointF(s - pad, s * 0.78))
    elif name == "file":
        path = QPainterPath()
        path.moveTo(s * 0.28, pad)
        path.lineTo(s * 0.6, pad)
        path.lineTo(s * 0.74, s * 0.34)
        path.lineTo(s * 0.74, s * 0.82)
        path.lineTo(s * 0.28, s * 0.82)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.38, s * 0.52), QPointF(s * 0.64, s * 0.52))
        p.drawLine(QPointF(s * 0.38, s * 0.66), QPointF(s * 0.58, s * 0.66))
    elif name == "skills":
        # 4-point star / spark
        path = QPainterPath()
        for i in range(8):
            ang = i * math.pi / 4.0 - math.pi / 2.0
            r = s * 0.34 if i % 2 == 0 else s * 0.12
            pt = QPointF(cx + math.cos(ang) * r, cy + math.sin(ang) * r)
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        path.closeSubpath()
        p.setBrush(col)
        p.drawPath(path)
    elif name == "grid":
        g = s * 0.24
        for dx in (-s * 0.16, s * 0.16):
            for dy in (-s * 0.16, s * 0.16):
                p.drawRoundedRect(QRectF(cx + dx - g / 2, cy + dy - g / 2, g, g), 2.0, 2.0)
    elif name == "layers":
        for dy in (-s * 0.18, 0.0, s * 0.18):
            p.drawLine(QPointF(pad, cy + dy), QPointF(s - pad, cy + dy))
    elif name == "clock":
        p.drawEllipse(QPointF(cx, cy), s * 0.31, s * 0.31)
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy - s * 0.18))
        p.drawLine(QPointF(cx, cy), QPointF(cx + s * 0.14, cy + s * 0.06))
    elif name == "cpu":
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.28, s * 0.44, s * 0.44), 2.5, 2.5)
        for off in (0.38, 0.5, 0.62):
            p.drawLine(QPointF(s * off, pad), QPointF(s * off, s * 0.28))
            p.drawLine(QPointF(s * off, s * 0.72), QPointF(s * off, s - pad))
            p.drawLine(QPointF(pad, s * off), QPointF(s * 0.28, s * off))
            p.drawLine(QPointF(s * 0.72, s * off), QPointF(s - pad, s * off))
    elif name == "cloud":
        p.drawArc(QRectF(s * 0.22, s * 0.34, s * 0.34, s * 0.32), 60 * 16, 200 * 16)
        p.drawArc(QRectF(s * 0.44, s * 0.38, s * 0.34, s * 0.28), -90 * 16, 220 * 16)
        p.drawLine(QPointF(s * 0.32, s * 0.66), QPointF(s * 0.68, s * 0.66))
    elif name == "window":
        p.drawRoundedRect(QRectF(pad, s * 0.24, s * 0.6, s * 0.52), 2.5, 2.5)
        p.drawLine(QPointF(pad, s * 0.38), QPointF(s - pad, s * 0.38))
    elif name == "orb":
        p.drawEllipse(QPointF(cx, cy), s * 0.3, s * 0.3)
        p.setBrush(col)
        p.drawEllipse(QPointF(cx, cy), s * 0.11, s * 0.11)
    elif name == "settings":
        p.drawEllipse(QPointF(cx, cy), s * 0.15, s * 0.15)
        for i in range(6):
            ang = i * math.pi / 3.0
            p.drawLine(
                QPointF(cx + math.cos(ang) * s * 0.22, cy + math.sin(ang) * s * 0.22),
                QPointF(cx + math.cos(ang) * s * 0.34, cy + math.sin(ang) * s * 0.34),
            )
    elif name == "fullscreen":
        l = s * 0.18
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = cx + sx * s * 0.28, cy + sy * s * 0.28
                p.drawLine(QPointF(x0, y0), QPointF(x0 - sx * l, y0))
                p.drawLine(QPointF(x0, y0), QPointF(x0, y0 - sy * l))
    elif name == "minimize":
        p.drawLine(QPointF(s * 0.26, cy + s * 0.14), QPointF(s * 0.74, cy + s * 0.14))
    elif name == "close":
        p.drawLine(QPointF(s * 0.28, s * 0.28), QPointF(s * 0.72, s * 0.72))
        p.drawLine(QPointF(s * 0.72, s * 0.28), QPointF(s * 0.28, s * 0.72))
    elif name == "stop":
        p.setBrush(col)
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.28, s * 0.44, s * 0.44), 3.0, 3.0)
    elif name == "send":
        path = QPainterPath()
        path.moveTo(s * 0.2, s * 0.24)
        path.lineTo(s * 0.82, cy)
        path.lineTo(s * 0.2, s * 0.76)
        path.lineTo(s * 0.34, cy)
        path.closeSubpath()
        p.setBrush(col)
        p.drawPath(path)
    elif name == "play":
        path = QPainterPath()
        path.moveTo(s * 0.34, s * 0.24)
        path.lineTo(s * 0.76, cy)
        path.lineTo(s * 0.34, s * 0.76)
        path.closeSubpath()
        p.setBrush(col)
        p.drawPath(path)
    elif name == "pause":
        p.setBrush(col)
        p.drawRoundedRect(QRectF(s * 0.3, s * 0.24, s * 0.14, s * 0.52), 2.0, 2.0)
        p.drawRoundedRect(QRectF(s * 0.56, s * 0.24, s * 0.14, s * 0.52), 2.0, 2.0)
    elif name == "prev":
        p.setBrush(col)
        p.drawLine(QPointF(s * 0.28, s * 0.26), QPointF(s * 0.28, s * 0.74))
        path = QPainterPath()
        path.moveTo(s * 0.72, s * 0.26)
        path.lineTo(s * 0.36, cy)
        path.lineTo(s * 0.72, s * 0.74)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "next":
        p.setBrush(col)
        p.drawLine(QPointF(s * 0.72, s * 0.26), QPointF(s * 0.72, s * 0.74))
        path = QPainterPath()
        path.moveTo(s * 0.28, s * 0.26)
        path.lineTo(s * 0.64, cy)
        path.lineTo(s * 0.28, s * 0.74)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "shuffle":
        p.drawLine(QPointF(s * 0.22, s * 0.34), QPointF(s * 0.76, s * 0.66))
        p.drawLine(QPointF(s * 0.22, s * 0.66), QPointF(s * 0.76, s * 0.34))
        p.drawLine(QPointF(s * 0.66, s * 0.28), QPointF(s * 0.78, s * 0.34))
        p.drawLine(QPointF(s * 0.66, s * 0.72), QPointF(s * 0.78, s * 0.66))
    elif name == "repeat":
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.3, s * 0.56, s * 0.4), s * 0.14, s * 0.14)
        p.drawLine(QPointF(s * 0.62, s * 0.24), QPointF(s * 0.72, s * 0.3))
        p.drawLine(QPointF(s * 0.28, s * 0.7), QPointF(s * 0.38, s * 0.76))
    elif name == "eye":
        p.drawArc(QRectF(s * 0.18, s * 0.28, s * 0.64, s * 0.44), 0, 180 * 16)
        p.drawArc(QRectF(s * 0.18, s * 0.28, s * 0.64, s * 0.44), 180 * 16, 180 * 16)
        p.setBrush(col)
        p.drawEllipse(QPointF(cx, cy), s * 0.1, s * 0.1)
    elif name == "chat":
        p.drawRoundedRect(QRectF(pad, s * 0.24, s * 0.6, s * 0.42), 4.0, 4.0)
        p.drawLine(QPointF(s * 0.34, s * 0.66), QPointF(s * 0.24, s * 0.8))
    elif name == "agent":
        p.drawEllipse(QPointF(cx, cy), s * 0.3, s * 0.3)
        p.drawEllipse(QPointF(cx, cy), s * 0.14, s * 0.14)
        p.setBrush(col)
        p.drawEllipse(QPointF(cx, cy), s * 0.05, s * 0.05)
    elif name == "check":
        p.drawLine(QPointF(s * 0.24, cy + s * 0.02), QPointF(s * 0.43, s * 0.68))
        p.drawLine(QPointF(s * 0.43, s * 0.68), QPointF(s * 0.78, s * 0.32))
    elif name == "copy":
        p.drawRoundedRect(QRectF(s * 0.34, s * 0.34, s * 0.42, s * 0.44), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.26, s * 0.62), QPointF(s * 0.26, s * 0.24))
        p.drawLine(QPointF(s * 0.26, s * 0.24), QPointF(s * 0.62, s * 0.24))
    elif name == "note":
        p.drawRoundedRect(QRectF(s * 0.24, s * 0.2, s * 0.52, s * 0.6), 3.0, 3.0)
        p.drawLine(QPointF(s * 0.35, s * 0.38), QPointF(s * 0.65, s * 0.38))
        p.drawLine(QPointF(s * 0.35, s * 0.52), QPointF(s * 0.65, s * 0.52))
        p.drawLine(QPointF(s * 0.35, s * 0.66), QPointF(s * 0.54, s * 0.66))
    else:
        p.setBrush(col)
        p.drawEllipse(QPointF(cx, cy), s * 0.16, s * 0.16)


def make_vector_icon(name: str, color: str = "#ffffff", size: int = 18) -> QIcon:
    """Create a crisp anti-aliased QIcon drawn with QPainter (zero emojis)."""
    key = (name, color, size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    _draw_icon(p, name, float(size * 2), QColor(color))
    p.end()
    pm.setDevicePixelRatio(2.0)
    ic = QIcon(pm)
    _ICON_CACHE[key] = ic
    return ic


def one_ui_button_qss(accent: str = "#0a84ff", radius: int = 14) -> str:
    """Return rounded One-UI inspired QSS stylesheet with smooth hover/press states and white text."""
    return (
        f"QPushButton {{ background-color: rgba(18, 34, 58, 205); color: #f4f8ff; "
        f"border: 1.2px solid rgba(255, 255, 255, 0.18); border-radius: {radius}px; "
        f"padding: 5px 12px; font-weight: 600; }}"
        f"QPushButton:hover {{ background-color: rgba(10, 132, 255, 165); "
        f"border-color: {accent}; color: #ffffff; }}"
        f"QPushButton:pressed {{ background-color: {accent}; color: #ffffff; "
        f"border-color: #ffffff; padding-top: 6px; padding-bottom: 4px; }}"
    )
