"""Desktop Typing Pet (Kuro-Cat / JARVIS Holo-Pet) + Virtual Keyboard below the Floating Orb.

When enabled by the user:
- Listens to global keystrokes in-memory via Win32 WH_KEYBOARD_LL (never saved or sent anywhere).
- Shows a sleek holographic desktop pet + virtual keyboard right below the small Orb.
- Animates alternating paw taps, head-bob, glowing pressed keys, and live typed-word preview.
"""

from __future__ import annotations

import math
import sys
import threading
import time
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QObject, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget


def _vk_to_token(vk: int) -> str:
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    mapping = {
        0x20: "SPACE",
        0x0D: "ENTER",
        0x08: "BACK",
        0x09: "TAB",
        0x1B: "ESC",
        0x10: "SHIFT",
        0xA0: "SHIFT",
        0xA1: "SHIFT",
        0x11: "CTRL",
        0xA2: "CTRL",
        0xA3: "CTRL",
        0x12: "ALT",
        0xA4: "ALT",
        0xA5: "ALT",
    }
    return mapping.get(vk, f"VK_{vk}")


class GlobalKeyboardPetListener(QObject):
    """Windows-native low-level keyboard hook (WH_KEYBOARD_LL) for live desktop-pet animation."""

    key_pressed = Signal(str, str)  # (key_token, typed_char)

    WH_KEYBOARD_LL = 13
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104
    WM_QUIT = 0x0012

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._stop = threading.Event()

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self) -> None:
        if not sys.platform.startswith("win"):
            return
        if self.is_running():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="JarvisKeyPetHook", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if sys.platform.startswith("win") and self._thread_id:
            try:
                import ctypes

                ctypes.windll.user32.PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)  # type: ignore[attr-defined]
            except Exception:
                pass
        self._thread = None
        self._thread_id = None

    def _run(self) -> None:
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            self._thread_id = int(kernel32.GetCurrentThreadId())

            class KBDLLHOOKSTRUCT(ctypes.Structure):
                _fields_ = [
                    ("vkCode", wintypes.DWORD),
                    ("scanCode", wintypes.DWORD),
                    ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_size_t),
                ]

            LRESULT = ctypes.c_ssize_t
            HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

            user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
            user32.SetWindowsHookExW.restype = wintypes.HHOOK
            user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
            user32.CallNextHookEx.restype = LRESULT
            user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
            user32.UnhookWindowsHookEx.restype = wintypes.BOOL

            hook_id = None
            key_state = (ctypes.c_ubyte * 256)()
            buf = ctypes.create_unicode_buffer(8)

            def _low_level_proc(nCode: int, wParam: int, lParam: int) -> int:
                if nCode >= 0 and wParam in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
                    try:
                        kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                        vk = int(kb.vkCode)
                        scan = int(kb.scanCode)
                        token = _vk_to_token(vk)
                        typed = ""
                        if vk == 0x08:
                            typed = "\b"
                        elif vk == 0x0D:
                            typed = "\n"
                        elif vk == 0x20:
                            typed = " "
                        elif vk not in (0x10, 0xA0, 0xA1, 0x11, 0xA2, 0xA3, 0x12, 0xA4, 0xA5, 0x5B, 0x5C):
                            # Query shift/caps state cleanly for readable character display
                            for m_vk in (0x10, 0xA0, 0xA1, 0x14):
                                key_state[m_vk] = user32.GetAsyncKeyState(m_vk) & 0xFF
                            rc = user32.ToUnicode(vk, scan, key_state, buf, len(buf), 0)
                            if rc == 1 and buf.value and buf.value.isprintable():
                                typed = buf.value
                        self.key_pressed.emit(token, typed)
                    except Exception:
                        pass
                return int(user32.CallNextHookEx(hook_id, nCode, wParam, lParam))

            proc = HOOKPROC(_low_level_proc)
            hook_id = user32.SetWindowsHookExW(self.WH_KEYBOARD_LL, proc, None, 0)
            if not hook_id:
                return
            try:
                msg = wintypes.MSG()
                while not self._stop.is_set():
                    res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                    if res <= 0:
                        break
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
            finally:
                user32.UnhookWindowsHookEx(hook_id)
        except Exception:
            pass


class VirtualKeyboardPetWidget(QWidget):
    """Kuro-Cat / JARVIS Holographic Desktop Pet + Live Virtual Keyboard anchored below the small Orb."""

    KEY_ROWS: List[List[Tuple[str, str, float]]] = [
        [(c, c, 1.0) for c in "QWERTYUIOP"],
        [(c, c, 1.0) for c in "ASDFGHJKL"],
        [(c, c, 1.0) for c in "ZXCVBNM"] + [("BACK", "⌫", 1.35)],
        [("SHIFT", "⇧", 1.5), ("SPACE", "SPACE", 5.2), ("ENTER", "↵", 1.8)],
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(236, 158)

        self._typed_buffer: str = ""
        self._key_glow: Dict[str, float] = {}  # key_token -> 1.0..0.0
        self._last_type_ts: float = 0.0
        self._paw_side: int = 0  # 0 = left paw tap, 1 = right paw tap
        self._paw_anim: float = 0.0
        self._bounce: float = 0.0
        self._blink_phase: float = 0.0
        self._cursor_blink: float = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(24)  # ~42 FPS when typing, slows to 150ms when idle
        self._timer.timeout.connect(self._tick)

    def on_key_pressed(self, key_token: str, typed_char: str) -> None:
        now = time.monotonic()
        self._last_type_ts = now
        self._paw_side = 1 - self._paw_side
        self._paw_anim = 1.0
        self._bounce = 1.0

        # Light up matching virtual key (or SPACE as fallback pulse for punctuation/numbers)
        target_key = key_token
        all_keys = {k for row in self.KEY_ROWS for k, _, _ in row}
        if target_key not in all_keys:
            target_key = "SPACE"
        self._key_glow[target_key] = 1.0

        if typed_char == "\b":
            self._typed_buffer = self._typed_buffer[:-1]
        elif typed_char == "\n":
            self._typed_buffer = (self._typed_buffer + " ↵")[-22:]
        elif typed_char:
            if self._typed_buffer.endswith(" ↵"):
                self._typed_buffer = ""
            self._typed_buffer = (self._typed_buffer + typed_char)[-22:]

        if self._timer.interval() != 24:
            self._timer.setInterval(24)
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def anchor_below(self, orb_pos: QPoint, orb_width: int = 112, orb_height: int = 124) -> None:
        x = orb_pos.x() + (orb_width - self.width()) // 2
        y = orb_pos.y() + orb_height + 4
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = max(geo.left() + 6, min(x, geo.right() - self.width() - 6))
            if y + self.height() > geo.bottom() - 6:
                y = max(geo.top() + 6, orb_pos.y() - self.height() - 4)
        self.move(x, y)

    def animate_show(self, orb_pos: Optional[QPoint] = None) -> None:
        if orb_pos is not None:
            self.anchor_below(orb_pos)
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        self.setWindowOpacity(0.0)
        self.show()
        if not self._timer.isActive():
            self._timer.start()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(200)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = anim
        anim.start()

    def animate_hide(self) -> None:
        if not self.isVisible():
            return
        self._timer.stop()
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(150)
        anim.setStartValue(self.windowOpacity())
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        anim.finished.connect(self.hide)
        self._fade_anim = anim
        anim.start()

    def _tick(self) -> None:
        if not self.isVisible():
            self._timer.stop()
            return
        now = time.monotonic()
        active = False

        if self._paw_anim > 0.0:
            self._paw_anim = max(0.0, self._paw_anim - 0.14)
            active = True
        if self._bounce > 0.0:
            self._bounce = max(0.0, self._bounce - 0.12)
            active = True

        expired = []
        for k, v in self._key_glow.items():
            nv = v - 0.085
            if nv <= 0.0:
                expired.append(k)
            else:
                self._key_glow[k] = nv
                active = True
        for k in expired:
            self._key_glow.pop(k, None)

        # Auto-clear old typed line after 8s of inactivity
        if self._typed_buffer and (now - self._last_type_ts) > 8.0:
            self._typed_buffer = ""

        self._blink_phase = (self._blink_phase + 0.06) % (math.pi * 2.0)
        self._cursor_blink = (self._cursor_blink + 0.12) % (math.pi * 2.0)

        target_interval = 24 if active else 140
        if self._timer.interval() != target_interval:
            self._timer.setInterval(target_interval)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())

        # Chamfered dark-glass housing
        c = 10.0
        rect = QRectF(1.5, 1.5, w - 3.0, h - 3.0)
        path = QPainterPath()
        path.moveTo(rect.left() + c, rect.top())
        path.lineTo(rect.right() - c, rect.top())
        path.lineTo(rect.right(), rect.top() + c)
        path.lineTo(rect.right(), rect.bottom() - c)
        path.lineTo(rect.right() - c, rect.bottom())
        path.lineTo(rect.left() + c, rect.bottom())
        path.lineTo(rect.left(), rect.bottom() - c)
        path.lineTo(rect.left(), rect.top() + c)
        path.closeSubpath()

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor(10, 25, 44, 232))
        bg.setColorAt(1.0, QColor(4, 11, 21, 240))
        p.fillPath(path, bg)
        p.setPen(QPen(QColor(72, 168, 232, 195), 1.3))
        p.drawPath(path)

        # ---- Top-Left: Kuro-Cat / Holographic JARVIS Desktop Pet ----
        is_typing = (time.monotonic() - self._last_type_ts) < 1.2
        bob_y = -math.sin(self._bounce * math.pi) * 3.0
        pet_cx, pet_cy = 34.0, 31.0 + bob_y

        # Soft cyan aura behind pet
        aura = QRadialGradient(QPointF(pet_cx, pet_cy), 26.0)
        aura.setColorAt(0.0, QColor(0, 212, 255, 58 if is_typing else 26))
        aura.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(aura)
        p.drawEllipse(QPointF(pet_cx, pet_cy), 26.0, 26.0)

        # Cat ears (Kuro-cat silhouette with cyan inner ear glow)
        p.setBrush(QColor(12, 22, 36, 248))
        p.setPen(QPen(QColor(86, 196, 250, 220), 1.2))
        for side in (-1, 1):
            ear = QPainterPath()
            ear.moveTo(pet_cx + side * 6.0, pet_cy - 11.0)
            ear.lineTo(pet_cx + side * 15.0, pet_cy - 22.0)
            ear.lineTo(pet_cx + side * 16.0, pet_cy - 6.0)
            ear.closeSubpath()
            p.drawPath(ear)
            # Glowing inner ear
            p.setBrush(QColor(0, 229, 255, 165))
            p.setPen(Qt.PenStyle.NoPen)
            inner_ear = QPainterPath()
            inner_ear.moveTo(pet_cx + side * 8.5, pet_cy - 11.0)
            inner_ear.lineTo(pet_cx + side * 13.5, pet_cy - 18.0)
            inner_ear.lineTo(pet_cx + side * 14.0, pet_cy - 9.0)
            inner_ear.closeSubpath()
            p.drawPath(inner_ear)
            p.setBrush(QColor(12, 22, 36, 248))
            p.setPen(QPen(QColor(86, 196, 250, 220), 1.2))

        # Cat head (round chibi obsidian head)
        p.drawEllipse(QPointF(pet_cx, pet_cy), 15.5, 13.0)

        # Eyes (blink occasionally, glow bright cyan when typing)
        blinking = math.sin(self._blink_phase) > 0.96 and not is_typing
        eye_col = QColor(120, 245, 255) if is_typing else QColor(72, 198, 245)
        for side in (-1, 1):
            ex = pet_cx + side * 5.6
            ey = pet_cy - 1.0
            if blinking:
                p.setPen(QPen(eye_col, 1.4))
                p.drawLine(QPointF(ex - 2.6, ey), QPointF(ex + 2.6, ey))
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(eye_col)
                p.drawEllipse(QPointF(ex, ey), 2.4, 2.8 if is_typing else 2.3)
                p.setBrush(QColor(245, 255, 255))
                p.drawEllipse(QPointF(ex - 0.6, ey - 0.8), 0.9, 0.9)

        # Tiny cat mouth + whiskers
        p.setPen(QPen(QColor(150, 225, 255, 190), 1.0))
        p.drawLine(QPointF(pet_cx - 2.0, pet_cy + 4.0), QPointF(pet_cx, pet_cy + 5.2))
        p.drawLine(QPointF(pet_cx, pet_cy + 5.2), QPointF(pet_cx + 2.0, pet_cy + 4.0))

        # Alternating animated paws tapping the keyboard!
        left_drop = (self._paw_anim * 5.5) if self._paw_side == 0 else 0.0
        right_drop = (self._paw_anim * 5.5) if self._paw_side == 1 else 0.0
        for side, drop in ((-1, left_drop), (1, right_drop)):
            px = pet_cx + side * 9.5
            py = 48.0 + drop
            p.setBrush(QColor(18, 34, 54, 248))
            p.setPen(QPen(QColor(120, 232, 255, 235 if drop > 0.5 else 170), 1.2))
            p.drawEllipse(QPointF(px, py), 4.6, 3.6)

        # ---- Top-Right: Live Typed-Word Preview Pill ----
        box = QRectF(62.0, 10.0, w - 72.0, 38.0)
        p.setBrush(QColor(5, 14, 26, 220))
        p.setPen(QPen(QColor(72, 168, 232, 145), 1.0))
        p.drawRoundedRect(box, 6.0, 6.0)

        p.setFont(QFont("Consolas", 7, QFont.Weight.Bold))
        p.setPen(QColor(0, 245, 160) if is_typing else QColor(126, 184, 214))
        p.drawText(
            QRectF(box.left() + 7, box.top() + 3, box.width() - 14, 12),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "TYPING LIVE" if is_typing else "KEYBOARD PET",
        )

        caret = "_" if math.sin(self._cursor_blink) > 0 else " "
        shown_txt = (self._typed_buffer + caret) if (self._typed_buffer or is_typing) else "Ready..."
        p.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        p.setPen(QColor(235, 250, 255) if self._typed_buffer else QColor(110, 155, 182))
        p.drawText(
            QRectF(box.left() + 7, box.top() + 16, box.width() - 14, 19),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            shown_txt,
        )

        # ---- Bottom: Compact Holographic Virtual Keyboard ----
        kb_top = 56.0
        kb_left = 10.0
        kb_w = w - 20.0
        row_h = 21.0
        gap = 2.6

        for r_idx, row in enumerate(self.KEY_ROWS):
            total_units = sum(item[2] for item in row)
            unit_w = (kb_w - gap * (len(row) - 1)) / total_units
            x = kb_left
            y = kb_top + r_idx * (row_h + gap)
            for key_tok, label, units in row:
                kw = unit_w * units
                glow = self._key_glow.get(key_tok, 0.0)
                press_y = glow * 1.8
                krect = QRectF(x, y + press_y, kw, row_h - 1.5)

                if glow > 0.05:
                    fill = QColor(
                        int(16 + glow * 28),
                        int(62 + glow * 165),
                        int(104 + glow * 151),
                        245,
                    )
                    border = QColor(165, 248, 255, int(180 + glow * 75))
                    txt_col = QColor(255, 255, 255)
                else:
                    fill = QColor(10, 24, 42, 225)
                    border = QColor(62, 142, 198, 125)
                    txt_col = QColor(186, 228, 248)

                p.setBrush(fill)
                p.setPen(QPen(border, 1.1 if glow > 0.1 else 0.8))
                p.drawRoundedRect(krect, 3.5, 3.5)

                p.setFont(QFont("Segoe UI", 7 if len(label) == 1 else 6, QFont.Weight.Bold))
                p.setPen(txt_col)
                p.drawText(krect, Qt.AlignmentFlag.AlignCenter, label)
                x += kw + gap
