"""Compact 10-minute persona thought bubble for K.A.U.L., Demon (Agent), and Sword Spirit (Code)."""

from __future__ import annotations

import random
import re
from typing import Optional

THOUGHT_INTERVAL_MS = 10 * 60 * 1000  # 10 minutes
MAX_THOUGHT_CHARS = 20

_PERSONA_META = {
    "normal": ("K.A.U.L.", "#38bdf8", "#0d47a1", "#e0f2fe"),
    "agent": ("惡魔", "#ff6b6b", "#8e0000", "#ffe4e6"),
    "code": ("劍靈", "#4ade80", "#065f46", "#dcfce7"),
}

_FALLBACK_THOUGHTS = {
    "normal": [
        "記得飲啖水，唔好太攰呀。",
        "專心做眼前嘢，我陪住你。",
        "望吓遠處，俾隻眼抖十秒。",
        "坐直啲，放鬆下膊頭先啦。",
        "慢慢嚟唔使急，有我喺度。",
        "做完呢步記得飲杯暖水。",
        "你做得好好，繼續專注呀。",
        "深呼吸一下，保持好狀態。",
    ],
    "agent": [
        "喂，唔好掛住望，飲啖水先。",
        "專心啲！搞掂再慢慢休息。",
        "隻眼咁攰？快啲閉目十秒。",
        "本惡魔睇住你，唔准偷懶。",
        "坐直少少，個頸唔好咁痛。",
        "做完呢件事，賞你飲杯水。",
        "收起雜念，專注眼前任務。",
        "哼，記得照顧好自己呀。",
    ],
    "code": [
        "心靜則明，專注眼前之事。",
        "久視傷目，暫歇飲水潤喉。",
        "莫急莫躁，一步一步解開。",
        "端坐調息，劍靈伴君前行。",
        "凝神聚氣，雜念盡皆退散。",
        "小憩片刻，再戰更添靈感。",
        "清茶一杯，勝過千行思量。",
        "勿忘歇目，長久方能致遠。",
    ],
}

_PREFIX_RE = re.compile(r"^(?:K\.?A\.?U\.?L\.?|KAUL|惡魔|魔靈|劍靈|高爾)\s*[:：\-—]\s*", re.IGNORECASE)


def get_persona_for_mode(mode: str) -> tuple[str, str, str, str]:
    """Return (persona_name, theme_start, theme_end, text_tint) for 'normal' | 'agent' | 'code'."""
    key = (mode or "normal").strip().lower()
    if key not in _PERSONA_META:
        key = "normal"
    return _PERSONA_META[key]


def clamp_thought_text(text: str, max_chars: int = MAX_THOUGHT_CHARS) -> str:
    """Clean and hard-clamp a thought message to at most max_chars characters."""
    s = (text or "").strip()
    if not s:
        return ""
    # Use first non-empty line only
    for line in s.splitlines():
        line = line.strip()
        if line:
            s = line
            break
    s = s.replace("**", "").replace("`", "")
    s = _PREFIX_RE.sub("", s).strip()
    s = s.strip("\"'“”‘’「」『』()（） ")
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_chars:
        s = s[:max_chars].rstrip("，、, .。")
    return s


def pick_fallback_thought(mode: str, rng: Optional[random.Random] = None) -> str:
    """Pick a concise (<= 20 char) persona-matched fallback thought."""
    key = (mode or "normal").strip().lower()
    pool = _FALLBACK_THOUGHTS.get(key) or _FALLBACK_THOUGHTS["normal"]
    chooser = rng if rng is not None else random
    return clamp_thought_text(chooser.choice(pool), MAX_THOUGHT_CHARS)


def build_thought_prompt(mode: str, window_title: str = "") -> tuple[str, str]:
    """Build (system_prompt, user_prompt) asking for a <=20 char caring/focus thought (not screen description)."""
    key = (mode or "normal").strip().lower()
    if key == "agent":
        persona = "你是「惡魔」（紅眼惡魔形態的AI夥伴），語氣略帶傲嬌霸氣但其實非常關心用家。"
    elif key == "code":
        persona = "你是「劍靈」（古風綠色像素劍靈），語氣沉穩清雅、簡練溫柔地陪伴用家。"
    else:
        persona = "你是「K.A.U.L.」（溫柔貼心的廣東話/中文AI管家），語氣輕鬆自然、關心用家。"

    system_prompt = (
        f"{persona}\n"
        "任務：說一句你現在腦海裡的短念頭。\n"
        "嚴格規則：\n"
        "1. 絕對不可以描述螢幕內容或重複視窗名稱！\n"
        "2. 只說一句關心用家、提醒專注眼前事情、提醒喝水或休息眼睛的話。\n"
        f"3. 最多 {MAX_THOUGHT_CHARS} 個字（含標點），只輸出一句話，不要引號、不要前綴、不要解釋。"
    )
    title_hint = (window_title or "").strip()[:80]
    if title_hint:
        user_prompt = f"（用家正在看著的視窗氛圍參考，切勿直接說出內容：{title_hint}）請給一句 ≤{MAX_THOUGHT_CHARS} 字的念頭。"
    else:
        user_prompt = f"請給一句 ≤{MAX_THOUGHT_CHARS} 字的關心、專注或飲水提醒念頭。"
    return system_prompt, user_prompt


try:
    from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
    from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
    from PySide6.QtWidgets import QApplication, QWidget

    _HAS_QT = True
except ImportError:
    _HAS_QT = False


if _HAS_QT:

    class KaulThoughtBubble(QWidget):
        """Tiny floating glass speech bubble above the Small Orb (or HUD) showing a <=20-char thought."""

        SHOW_MS = 8500
        FADE_STEP_MS = 40

        def __init__(self, parent: Optional[QWidget] = None) -> None:
            super().__init__(parent)
            self._mode = "normal"
            self._persona = "K.A.U.L."
            self._text = ""
            self._opacity = 0.0
            self._fading_in = False
            self._fading_out = False

            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
                | Qt.WindowType.WindowDoesNotAcceptFocus
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            self.setCursor(Qt.CursorShape.PointingHandCursor)

            self._auto_hide_timer = QTimer(self)
            self._auto_hide_timer.setSingleShot(True)
            self._auto_hide_timer.setInterval(self.SHOW_MS)
            self._auto_hide_timer.timeout.connect(self._begin_fade_out)

            self._fade_timer = QTimer(self)
            self._fade_timer.setInterval(self.FADE_STEP_MS)
            self._fade_timer.timeout.connect(self._tick_fade)

        def mousePressEvent(self, _event) -> None:
            self._begin_fade_out()

        def show_thought(self, mode: str, text: str, anchor_widget: Optional[QWidget] = None) -> None:
            """Display a compact mode-themed thought bubble above anchor_widget (Small Orb or HUD)."""
            clean = clamp_thought_text(text, MAX_THOUGHT_CHARS)
            if not clean:
                return
            self._mode = (mode or "normal").strip().lower()
            persona, _ts, _te, _tc = get_persona_for_mode(self._mode)
            self._persona = persona
            self._text = clean

            # Compact tight sizing based on short text
            body_font = QFont("Microsoft YaHei UI", 10, QFont.Weight.DemiBold)
            self.setFont(body_font)
            fm = self.fontMetrics()
            text_w = fm.horizontalAdvance(self._text)
            w = max(136, min(256, text_w + 34))
            h = 62  # compact bubble + 8px tail
            self.setFixedSize(w, h)

            self._reposition(anchor_widget)
            self._opacity = 0.0
            self._fading_in = True
            self._fading_out = False
            self.setWindowOpacity(0.0)
            self.show()
            self.raise_()
            self.update()
            self._fade_timer.start()
            self._auto_hide_timer.start()

        def _reposition(self, anchor_widget: Optional[QWidget]) -> None:
            screen = QApplication.primaryScreen()
            avail = screen.availableGeometry() if screen is not None else self.geometry()
            w, h = self.width(), self.height()
            if anchor_widget is not None and anchor_widget.isVisible():
                ag = anchor_widget.geometry()
                x = ag.x() + (ag.width() - w) // 2
                y = ag.y() - h - 6
                if y < avail.top() + 8:
                    y = ag.top() + 14
            else:
                x = avail.right() - w - 24
                y = avail.bottom() - h - 132
            x = max(avail.left() + 8, min(x, avail.right() - w - 8))
            y = max(avail.top() + 8, min(y, avail.bottom() - h - 8))
            self.move(x, y)

        def _begin_fade_out(self) -> None:
            self._auto_hide_timer.stop()
            self._fading_in = False
            self._fading_out = True
            if not self._fade_timer.isActive():
                self._fade_timer.start()

        def _tick_fade(self) -> None:
            if self._fading_in:
                self._opacity = min(1.0, self._opacity + 0.16)
                self.setWindowOpacity(self._opacity)
                if self._opacity >= 1.0:
                    self._fading_in = False
                    self._fade_timer.stop()
            elif self._fading_out:
                self._opacity = max(0.0, self._opacity - 0.12)
                self.setWindowOpacity(self._opacity)
                if self._opacity <= 0.0:
                    self._fading_out = False
                    self._fade_timer.stop()
                    self.hide()
            else:
                self._fade_timer.stop()

        def paintEvent(self, _event) -> None:
            _persona, ts, te, tc = get_persona_for_mode(self._mode)
            c_light = QColor(ts)
            c_deep = QColor(te)
            c_text = QColor(tc)

            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            w, h = float(self.width()), float(self.height())
            body_h = h - 9.0
            rect = QRectF(1.5, 1.5, w - 3.0, body_h - 2.0)

            # Speech bubble path with small centered bottom tail
            path = QPainterPath()
            path.addRoundedRect(rect, 13.0, 13.0)
            cx = w * 0.5
            tail = QPainterPath()
            tail.moveTo(cx - 7.0, body_h - 1.5)
            tail.lineTo(cx, h - 1.5)
            tail.lineTo(cx + 7.0, body_h - 1.5)
            tail.closeSubpath()
            bubble = path.united(tail)

            # Mode-matched dark glass fill
            bg_grad = QLinearGradient(QPointF(0, 0), QPointF(w, body_h))
            bg_top = QColor(c_deep.red() // 4 + 6, c_deep.green() // 4 + 8, c_deep.blue() // 4 + 12, 234)
            bg_bot = QColor(max(4, c_deep.red() // 6), max(6, c_deep.green() // 6), max(10, c_deep.blue() // 6), 240)
            bg_grad.setColorAt(0.0, bg_top)
            bg_grad.setColorAt(1.0, bg_bot)

            p.setBrush(bg_grad)
            p.setPen(QPen(QColor(c_light.red(), c_light.green(), c_light.blue(), 220), 1.6))
            p.drawPath(bubble)

            # Tiny persona badge dot + name at top-left
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c_light)
            p.drawRect(QRectF(12.0, 10.0, 6.0, 6.0))

            p.setPen(c_light)
            p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Weight.Bold))
            p.drawText(QRectF(22.0, 5.0, w - 32.0, 16.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._persona)

            # Short <=20 char thought text
            p.setPen(c_text)
            p.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.DemiBold))
            p.drawText(
                QRectF(12.0, 21.0, w - 24.0, body_h - 25.0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self._text,
            )
