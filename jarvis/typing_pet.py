"""Typing Friend — 98-Key 3D Metallic Keyboard + Recent Typed + Clipboard & Quick Note.

No cat mascot. When enabled:
- Listens to global keystrokes in-memory via Win32 WH_KEYBOARD_LL (never sent anywhere).
- Renders a sleek 98-key compact mechanical keyboard with 3D beveled keycaps and metallic frame.
- Shows live typed text preview at top and compact semi-transparent Clipboard (last 2 copies) + 1 manual note underneath.
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QObject, QPoint, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .ui_icons import load_kaul_font


def _vk_to_token(vk: int) -> str:
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x7B:
        return f"F{vk - 0x6F}"
    if 0x60 <= vk <= 0x69:
        return f"N{vk - 0x60}"
    mapping = {
        0x20: "SPACE",
        0x0D: "ENTER",
        0x08: "BACK",
        0x09: "TAB",
        0x1B: "ESC",
        0x14: "CAPS",
        0x10: "SHIFT",
        0xA0: "SHIFT",
        0xA1: "SHIFT",
        0x11: "CTRL",
        0xA2: "CTRL",
        0xA3: "CTRL",
        0x12: "ALT",
        0xA4: "ALT",
        0xA5: "ALT",
        0x26: "UP",
        0x28: "DN",
        0x25: "LT",
        0x27: "RT",
        0x2E: "DEL",
        0xBD: "-",
        0xBB: "=",
        0xDB: "[",
        0xDD: "]",
        0xBA: ";",
        0xDE: "'",
        0xBC: ",",
        0xBE: ".",
        0xBF: "/",
    }
    return mapping.get(vk, f"VK_{vk}")


class GlobalKeyboardPetListener(QObject):
    """Windows-native low-level keyboard hook (WH_KEYBOARD_LL) for live Typing Friend animation."""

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
        if not sys.platform.startswith("win") or self.is_running():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="KaulTypingFriendHook", daemon=True)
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
            self._thread_id = kernel32.GetCurrentThreadId()

            class KBDLLHOOKSTRUCT(ctypes.Structure):
                _fields_ = [
                    ("vkCode", wintypes.DWORD),
                    ("scanCode", wintypes.DWORD),
                    ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
                ]

            CMPFUNC = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

            def _hook_proc(nCode: int, wParam: int, lParam: int) -> int:
                if nCode >= 0 and wParam in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
                    kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    vk = int(kb.vkCode)
                    tok = _vk_to_token(vk)
                    ch = ""
                    if 0x41 <= vk <= 0x5A:
                        shift_down = bool(user32.GetAsyncKeyState(0x10) & 0x8000)
                        ch = chr(vk) if shift_down else chr(vk).lower()
                    elif 0x30 <= vk <= 0x39:
                        ch = chr(vk)
                    elif vk == 0x20:
                        ch = " "
                    elif vk == 0x08:
                        ch = "\b"
                    elif vk == 0x0D:
                        ch = "\n"
                    self.key_pressed.emit(tok, ch)
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            cb = CMPFUNC(_hook_proc)
            hook = user32.SetWindowsHookExW(self.WH_KEYBOARD_LL, cb, None, 0)
            if not hook:
                return
            msg = wintypes.MSG()
            while not self._stop.is_set() and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            user32.UnhookWindowsHookEx(hook)
        except Exception:
            pass


# 98-key compact layout (row of (token, label, width_units))
_KB98_ROWS: List[List[Tuple[str, str, float]]] = [
    [("ESC", "Esc", 1.0), ("F1", "F1", 1.0), ("F2", "F2", 1.0), ("F3", "F3", 1.0), ("F4", "F4", 1.0),
     ("F5", "F5", 1.0), ("F6", "F6", 1.0), ("F7", "F7", 1.0), ("F8", "F8", 1.0),
     ("F9", "F9", 1.0), ("F10", "F10", 1.0), ("F11", "F11", 1.0), ("F12", "F12", 1.0),
     ("DEL", "Del", 1.0), ("HOME", "Hm", 1.0), ("END", "End", 1.0), ("PGUP", "Pu", 1.0), ("PGDN", "Pd", 1.0)],
    [("`", "`", 1.0), ("1", "1", 1.0), ("2", "2", 1.0), ("3", "3", 1.0), ("4", "4", 1.0),
     ("5", "5", 1.0), ("6", "6", 1.0), ("7", "7", 1.0), ("8", "8", 1.0), ("9", "9", 1.0),
     ("0", "0", 1.0), ("-", "-", 1.0), ("=", "=", 1.0), ("BACK", "Bk", 1.8),
     ("NML", "Num", 0.8), ("/", "/", 0.8), ("*", "*", 0.8), ("N-", "-", 0.8)],
    [("TAB", "Tab", 1.4), ("Q", "Q", 1.0), ("W", "W", 1.0), ("E", "E", 1.0), ("R", "R", 1.0),
     ("T", "T", 1.0), ("Y", "Y", 1.0), ("U", "U", 1.0), ("I", "I", 1.0), ("O", "O", 1.0),
     ("P", "P", 1.0), ("[", "[", 1.0), ("]", "]", 1.0), ("\\", "\\", 1.4),
     ("N7", "7", 0.8), ("N8", "8", 0.8), ("N9", "9", 0.8), ("N+", "+", 0.8)],
    [("CAPS", "Cap", 1.6), ("A", "A", 1.0), ("S", "S", 1.0), ("D", "D", 1.0), ("F", "F", 1.0),
     ("G", "G", 1.0), ("H", "H", 1.0), ("J", "J", 1.0), ("K", "K", 1.0), ("L", "L", 1.0),
     (";", ";", 1.0), ("'", "'", 1.0), ("ENTER", "Enter", 2.2),
     ("N4", "4", 0.8), ("N5", "5", 0.8), ("N6", "6", 0.8), ("NE", "E", 0.8)],
    [("SHIFT", "Shift", 2.0), ("Z", "Z", 1.0), ("X", "X", 1.0), ("C", "C", 1.0), ("V", "V", 1.0),
     ("B", "B", 1.0), ("N", "N", 1.0), ("M", "M", 1.0), (",", ",", 1.0), (".", ".", 1.0),
     ("/", "/", 1.0), ("SHIFT", "Shift", 1.8), ("UP", "^", 1.0),
     ("N1", "1", 0.8), ("N2", "2", 0.8), ("N3", "3", 0.8), ("N0", "0", 0.8)],
    [("CTRL", "Ctrl", 1.25), ("WIN", "Win", 1.05), ("ALT", "Alt", 1.05),
     ("SPACE", "KAUL", 6.25),
     ("ALT", "Alt", 1.0), ("FN", "Fn", 1.0), ("CTRL", "Ctrl", 1.2),
     ("LT", "<", 1.0), ("DN", "v", 1.0), ("RT", ">", 1.0),
     ("N.", ".", 0.8), ("N00", "00", 1.6), ("NE2", "Ent", 0.8)],
]


class _Keyboard98Canvas(QWidget):
    """3D metallic 98-key mechanical keyboard visualizer with live press animation."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(138)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._key_flash: Dict[str, float] = {}
        self._recent_text: str = ""
        self._font_fam = load_kaul_font()

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def press_key(self, token: str, typed_char: str = "") -> None:
        tok = (token or "").upper()
        if tok:
            self._key_flash[tok] = 1.0
        if typed_char == "\b":
            self._recent_text = self._recent_text[:-1]
        elif typed_char == "\n":
            self._recent_text = ""
        elif typed_char:
            self._recent_text = (self._recent_text + typed_char)[-44:]
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _tick(self) -> None:
        next_map: Dict[str, float] = {}
        for k, v in self._key_flash.items():
            nv = v - 0.08
            if nv > 0.02:
                next_map[k] = nv
        self._key_flash = next_map
        if not self._key_flash:
            self._timer.stop()
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())

        # Brushed metallic aluminum/titanium outer chassis
        frame_grad = QLinearGradient(0, 0, 0, h)
        frame_grad.setColorAt(0.0, QColor(92, 106, 126, 225))
        frame_grad.setColorAt(0.06, QColor(58, 70, 88, 225))
        frame_grad.setColorAt(0.5, QColor(34, 42, 56, 232))
        frame_grad.setColorAt(1.0, QColor(20, 26, 36, 238))
        p.setBrush(frame_grad)
        p.setPen(QPen(QColor(180, 206, 235, 130), 1.4))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 12.0, 12.0)

        # Recessed dark inner plate
        p.setBrush(QColor(10, 14, 22, 220))
        p.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
        p.drawRoundedRect(QRectF(6.0, 24.0, w - 12.0, h - 30.0), 8.0, 8.0)

        # Header: title + recent typed preview
        p.setFont(QFont(self._font_fam, 8, QFont.Weight.Bold))
        p.setPen(QColor(215, 234, 255, 230))
        p.drawText(QRectF(10, 4, 110, 17), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "TYPING FRIEND 98")
        preview = self._recent_text if self._recent_text else "Listening..."
        p.setFont(QFont(self._font_fam, 8))
        p.setPen(QColor(122, 204, 255, 215))
        p.drawText(QRectF(122, 4, w - 132, 17), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, preview)

        # Draw 98-key 3D beveled keycaps
        pad_x, pad_y = 10.0, 28.0
        usable_w = w - pad_x * 2
        usable_h = h - pad_y - 9.0
        rows = len(_KB98_ROWS)
        row_gap = 2.6
        key_h = (usable_h - row_gap * (rows - 1)) / rows

        for r_idx, row in enumerate(_KB98_ROWS):
            total_u = sum(u for _, _, u in row)
            gap = 2.0
            unit_w = (usable_w - gap * (len(row) - 1)) / total_u
            cur_x = pad_x
            y = pad_y + r_idx * (key_h + row_gap)
            for tok, lbl, u in row:
                kw = unit_w * u
                flash = self._key_flash.get(tok, 0.0)
                press_off = flash * 1.8

                # 3D bottom keycap skirt (shadow)
                skirt = QRectF(cur_x, y + 1.5, kw, key_h - 0.5)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(6, 10, 18, 230) if flash < 0.1 else QColor(10, 132, 255, int(130 * flash)))
                p.drawRoundedRect(skirt, 3.5, 3.5)

                # 3D top keycap face
                cap = QRectF(cur_x, y + press_off, kw, key_h - 2.0)
                cap_grad = QLinearGradient(cap.left(), cap.top(), cap.left(), cap.bottom())
                if flash > 0.05:
                    a = int(175 + 80 * flash)
                    cap_grad.setColorAt(0.0, QColor(90, 185, 255, a))
                    cap_grad.setColorAt(1.0, QColor(10, 120, 245, a))
                    border = QColor(220, 244, 255, 240)
                else:
                    cap_grad.setColorAt(0.0, QColor(62, 74, 94, 235))
                    cap_grad.setColorAt(1.0, QColor(36, 44, 58, 240))
                    border = QColor(150, 172, 200, 75)
                p.setBrush(cap_grad)
                p.setPen(QPen(border, 0.8))
                p.drawRoundedRect(cap, 3.2, 3.2)

                # Crisp label
                p.setFont(QFont(self._font_fam, 6 if len(lbl) > 2 else 7, QFont.Weight.DemiBold))
                p.setPen(QColor(255, 255, 255, 240) if flash > 0.05 else QColor(226, 238, 252, 215))
                p.drawText(cap, Qt.AlignmentFlag.AlignCenter, lbl)
                cur_x += kw + gap


class VirtualKeyboardPetWidget(QWidget):
    """Floating translucent Typing Friend: 98-key 3D keyboard + 2 recent clipboard items + 1 quick note."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._font_fam = load_kaul_font()
        self._drag_pos: Optional[QPoint] = None
        self._clip_history: List[str] = []

        self.setFixedSize(468, 218)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 6)
        root.setSpacing(5)

        self.kb_canvas = _Keyboard98Canvas(self)
        root.addWidget(self.kb_canvas)

        # Compact semi-transparent Clipboard (2 most recent copies) + 1 manual Quick Note
        bar = QWidget(self)
        bar.setStyleSheet(
            f"QWidget {{ background-color: rgba(14, 24, 40, 168); border: 1px solid rgba(255,255,255,0.16); "
            f"border-radius: 10px; font-family: '{self._font_fam}'; }}"
        )
        bl = QVBoxLayout(bar)
        bl.setContentsMargins(8, 5, 8, 5)
        bl.setSpacing(4)

        clip_row = QHBoxLayout()
        clip_row.setSpacing(6)
        clip_lbl = QLabel("CLIP")
        clip_lbl.setStyleSheet("color: #7ccbff; font-size: 9px; font-weight: bold; border: none; background: transparent;")
        clip_row.addWidget(clip_lbl)
        self._clip_btns: List[QPushButton] = []
        for idx in range(2):
            btn = QPushButton(f"Copy {idx + 1}: (empty)")
            btn.setFixedHeight(22)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background-color: rgba(24, 44, 72, 175); color: #eef6ff; "
                "border: 1px solid rgba(255,255,255,0.14); border-radius: 11px; padding: 1px 8px; "
                "font-size: 9px; text-align: left; }"
                "QPushButton:hover { background-color: rgba(10, 132, 255, 165); border-color: #38bdf8; }"
            )
            btn.clicked.connect(lambda _=False, i=idx: self._copy_back(i))
            self._clip_btns.append(btn)
            clip_row.addWidget(btn, 1)
        bl.addLayout(clip_row)

        note_row = QHBoxLayout()
        note_row.setSpacing(6)
        note_lbl = QLabel("NOTE")
        note_lbl.setStyleSheet("color: #9ff5d4; font-size: 9px; font-weight: bold; border: none; background: transparent;")
        note_row.addWidget(note_lbl)
        self.quick_note_edit = QLineEdit()
        self.quick_note_edit.setPlaceholderText("Paste or write a quick note here...")
        self.quick_note_edit.setFixedHeight(22)
        self.quick_note_edit.setStyleSheet(
            "QLineEdit { background-color: rgba(18, 34, 54, 180); color: #f4f8ff; "
            "border: 1px solid rgba(255,255,255,0.16); border-radius: 11px; padding: 0 10px; font-size: 10px; }"
            "QLineEdit:focus { border-color: #0a84ff; }"
        )
        note_row.addWidget(self.quick_note_edit, 1)
        bl.addLayout(note_row)

        root.addWidget(bar)

        cb = QApplication.clipboard()
        if cb is not None:
            try:
                cb.dataChanged.connect(self._on_clipboard_changed)
            except Exception:
                pass

    def _on_clipboard_changed(self) -> None:
        cb = QApplication.clipboard()
        if cb is None:
            return
        txt = (cb.text() or "").strip().replace("\r", " ").replace("\n", " ")
        if not txt:
            return
        if self._clip_history and self._clip_history[0] == txt:
            return
        self._clip_history.insert(0, txt)
        self._clip_history = self._clip_history[:2]
        for idx, btn in enumerate(self._clip_btns):
            if idx < len(self._clip_history):
                short = self._clip_history[idx][:28] + ("..." if len(self._clip_history[idx]) > 28 else "")
                btn.setText(short)
                btn.setToolTip(self._clip_history[idx])

    def _copy_back(self, idx: int) -> None:
        if idx < len(self._clip_history):
            cb = QApplication.clipboard()
            if cb is not None:
                cb.setText(self._clip_history[idx])

    def on_key_pressed(self, token: str, typed_char: str = "") -> None:
        self.kb_canvas.press_key(token, typed_char)

    def anchor_below(self, orb_pos: QPoint) -> None:
        target_x = orb_pos.x() - (self.width() - 168) // 2
        target_y = orb_pos.y() + 154
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            target_x = max(geo.left() + 8, min(target_x, geo.right() - self.width() - 8))
            target_y = max(geo.top() + 8, min(target_y, geo.bottom() - self.height() - 8))
        self.move(target_x, target_y)

    def animate_show(self) -> None:
        self.setWindowOpacity(0.0)
        self.show()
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
        try:
            anim = QPropertyAnimation(self, b"windowOpacity", self)
            anim.setDuration(150)
            anim.setStartValue(self.windowOpacity())
            anim.setEndValue(0.0)
            anim.setEasingCurve(QEasingCurve.Type.InCubic)
            anim.finished.connect(self.hide)
            self._fade_anim = anim
            anim.start()
        except Exception:
            self.hide()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, _event) -> None:
        self._drag_pos = None
