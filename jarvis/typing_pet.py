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

            LRESULT = ctypes.c_ssize_t
            CMPFUNC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
            user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
            user32.CallNextHookEx.restype = LRESULT

            def _hook_proc(nCode: int, wParam: int, lParam: int) -> int:
                try:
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
                except Exception:
                    pass
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            cb = CMPFUNC(_hook_proc)
            self._cb_ref = cb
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
        self._mode = "normal"  # "normal" (blue metallic), "agent" (red metallic), "code" (green metallic)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def set_mode(self, mode: str) -> None:
        m = (mode or "normal").lower()
        if m not in ("normal", "agent", "code"):
            m = "normal"
        if m != self._mode:
            self._mode = m
            self.update()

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

        # Mode-matched brushed metallic chassis (Blue Metallic / Red Metallic / Green Metallic)
        if self._mode == "agent":
            c0, c1, c2, c3 = QColor(142, 46, 52, 232), QColor(96, 26, 32, 232), QColor(58, 14, 18, 236), QColor(34, 8, 10, 240)
            rim_col = QColor(255, 118, 96, 165)
            plate_col = QColor(22, 6, 8, 224)
            title_col, prev_col = QColor(255, 224, 212, 235), QColor(255, 142, 92, 225)
            cap_hi, cap_lo, cap_bdr = QColor(98, 34, 40, 238), QColor(56, 18, 22, 242), QColor(235, 112, 96, 95)
            fl_hi, fl_lo, fl_bdr, fl_skirt = QColor(255, 118, 72), QColor(178, 16, 24), QColor(255, 226, 198, 245), QColor(255, 72, 48)
        elif self._mode == "code":
            c0, c1, c2, c3 = QColor(42, 128, 86, 232), QColor(22, 86, 56, 232), QColor(12, 54, 36, 236), QColor(6, 30, 20, 240)
            rim_col = QColor(110, 231, 162, 170)
            plate_col = QColor(6, 20, 14, 224)
            title_col, prev_col = QColor(220, 252, 231, 235), QColor(74, 222, 128, 225)
            cap_hi, cap_lo, cap_bdr = QColor(24, 84, 56, 238), QColor(12, 48, 32, 242), QColor(74, 222, 128, 95)
            fl_hi, fl_lo, fl_bdr, fl_skirt = QColor(134, 239, 172), QColor(6, 95, 70), QColor(236, 253, 245, 245), QColor(34, 197, 94)
        else:
            c0, c1, c2, c3 = QColor(78, 118, 158, 232), QColor(44, 76, 112, 232), QColor(24, 46, 74, 236), QColor(12, 24, 42, 240)
            rim_col = QColor(148, 212, 255, 160)
            plate_col = QColor(8, 16, 28, 224)
            title_col, prev_col = QColor(218, 238, 255, 235), QColor(96, 200, 255, 225)
            cap_hi, cap_lo, cap_bdr = QColor(44, 72, 106, 238), QColor(24, 40, 62, 242), QColor(120, 188, 245, 90)
            fl_hi, fl_lo, fl_bdr, fl_skirt = QColor(96, 204, 255), QColor(13, 71, 161), QColor(224, 246, 255, 245), QColor(56, 189, 248)

        frame_grad = QLinearGradient(0, 0, 0, h)
        frame_grad.setColorAt(0.0, c0)
        frame_grad.setColorAt(0.08, c1)
        frame_grad.setColorAt(0.5, c2)
        frame_grad.setColorAt(1.0, c3)
        p.setBrush(frame_grad)
        p.setPen(QPen(rim_col, 1.4))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 12.0, 12.0)

        # Recessed dark inner plate
        p.setBrush(plate_col)
        p.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
        p.drawRoundedRect(QRectF(6.0, 24.0, w - 12.0, h - 30.0), 8.0, 8.0)

        # Header: title + recent typed preview
        p.setFont(QFont(self._font_fam, 8, QFont.Weight.Bold))
        p.setPen(title_col)
        p.drawText(QRectF(10, 4, 110, 17), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "TYPING FRIEND 98")
        preview = self._recent_text if self._recent_text else "Listening..."
        p.setFont(QFont(self._font_fam, 8))
        p.setPen(prev_col)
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
                p.setBrush(QColor(6, 10, 18, 230) if flash < 0.1 else QColor(fl_skirt.red(), fl_skirt.green(), fl_skirt.blue(), int(150 * flash)))
                p.drawRoundedRect(skirt, 3.5, 3.5)

                # 3D top keycap face
                cap = QRectF(cur_x, y + press_off, kw, key_h - 2.0)
                cap_grad = QLinearGradient(cap.left(), cap.top(), cap.left(), cap.bottom())
                if flash > 0.05:
                    a = int(175 + 80 * flash)
                    cap_grad.setColorAt(0.0, QColor(fl_hi.red(), fl_hi.green(), fl_hi.blue(), a))
                    cap_grad.setColorAt(1.0, QColor(fl_lo.red(), fl_lo.green(), fl_lo.blue(), a))
                    border = fl_bdr
                else:
                    cap_grad.setColorAt(0.0, cap_hi)
                    cap_grad.setColorAt(1.0, cap_lo)
                    border = cap_bdr
                p.setBrush(cap_grad)
                p.setPen(QPen(border, 0.8))
                p.drawRoundedRect(cap, 3.2, 3.2)

                # Crisp label
                p.setFont(QFont(self._font_fam, 6 if len(lbl) > 2 else 7, QFont.Weight.DemiBold))
                p.setPen(QColor(255, 255, 255, 245) if flash > 0.05 else title_col)
                p.drawText(cap, Qt.AlignmentFlag.AlignCenter, lbl)
                cur_x += kw + gap


class VirtualKeyboardPetWidget(QWidget):
    """Floating translucent Typing Friend: 98-key 3D metallic keyboard + 2 recent clipboard items + 1 quick note."""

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
        self._font_fam = load_kaul_font()
        self._drag_pos: Optional[QPoint] = None
        self._clip_history: List[str] = []
        self._mode = "normal"

        self.setFixedSize(468, 218)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 6)
        root.setSpacing(5)

        self.kb_canvas = _Keyboard98Canvas(self)
        root.addWidget(self.kb_canvas)

        # Compact semi-transparent Clipboard (2 most recent copies) + 1 manual Quick Note
        self._bar = QWidget(self)
        bl = QVBoxLayout(self._bar)
        bl.setContentsMargins(8, 5, 8, 5)
        bl.setSpacing(4)

        clip_row = QHBoxLayout()
        clip_row.setSpacing(6)
        self._clip_lbl = QLabel("CLIP")
        clip_row.addWidget(self._clip_lbl)
        self._clip_btns: List[QPushButton] = []
        for idx in range(2):
            btn = QPushButton(f"Copy {idx + 1}: (empty)")
            btn.setFixedHeight(22)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._copy_back(i))
            self._clip_btns.append(btn)
            clip_row.addWidget(btn, 1)
        bl.addLayout(clip_row)

        note_row = QHBoxLayout()
        note_row.setSpacing(6)
        self._note_lbl = QLabel("NOTE")
        note_row.addWidget(self._note_lbl)
        self.quick_note_edit = QLineEdit()
        self.quick_note_edit.setPlaceholderText("Click to write a quick note (Esc/Enter releases focus)...")
        self.quick_note_edit.setFixedHeight(22)
        self.quick_note_edit.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.quick_note_edit.returnPressed.connect(self.quick_note_edit.clearFocus)
        note_row.addWidget(self.quick_note_edit, 1)
        bl.addLayout(note_row)

        root.addWidget(self._bar)
        self.set_mode("normal")

        cb = QApplication.clipboard()
        if cb is not None:
            try:
                cb.dataChanged.connect(self._on_clipboard_changed)
            except Exception:
                pass

    def set_mode(self, mode: str) -> None:
        m = (mode or "normal").lower()
        if m not in ("normal", "agent", "code"):
            m = "normal"
        self._mode = m
        self.kb_canvas.set_mode(m)
        if m == "agent":
            self._bar.setStyleSheet(
                f"QWidget {{ background-color: rgba(36, 8, 12, 185); border: 1px solid rgba(255, 92, 64, 0.45); "
                f"border-radius: 10px; font-family: '{self._font_fam}'; }}"
            )
            self._clip_lbl.setStyleSheet("color: #ff9c6e; font-size: 9px; font-weight: bold; border: none; background: transparent;")
            self._note_lbl.setStyleSheet("color: #ffbe6b; font-size: 9px; font-weight: bold; border: none; background: transparent;")
            btn_css = (
                "QPushButton { background-color: rgba(62, 12, 18, 185); color: #ffebe4; "
                "border: 1px solid rgba(255, 96, 68, 0.35); border-radius: 11px; padding: 1px 8px; "
                "font-size: 9px; text-align: left; }"
                "QPushButton:hover { background-color: rgba(176, 28, 32, 195); border-color: #ff9c42; }"
            )
            edit_css = (
                "QLineEdit { background-color: rgba(42, 8, 12, 195); color: #fff2ec; "
                "border: 1px solid rgba(255, 96, 68, 0.38); border-radius: 11px; padding: 0 10px; font-size: 10px; }"
                "QLineEdit:focus { border-color: #ff8c3a; }"
            )
        elif m == "code":
            self._bar.setStyleSheet(
                f"QWidget {{ background-color: rgba(6, 28, 18, 185); border: 1px solid rgba(74, 222, 128, 0.45); "
                f"border-radius: 10px; font-family: '{self._font_fam}'; }}"
            )
            self._clip_lbl.setStyleSheet("color: #86efac; font-size: 9px; font-weight: bold; border: none; background: transparent;")
            self._note_lbl.setStyleSheet("color: #4ade80; font-size: 9px; font-weight: bold; border: none; background: transparent;")
            btn_css = (
                "QPushButton { background-color: rgba(10, 48, 30, 185); color: #ecfdf5; "
                "border: 1px solid rgba(74, 222, 128, 0.35); border-radius: 11px; padding: 1px 8px; "
                "font-size: 9px; text-align: left; }"
                "QPushButton:hover { background-color: rgba(22, 101, 52, 200); border-color: #86efac; }"
            )
            edit_css = (
                "QLineEdit { background-color: rgba(6, 32, 20, 195); color: #ecfdf5; "
                "border: 1px solid rgba(74, 222, 128, 0.38); border-radius: 11px; padding: 0 10px; font-size: 10px; }"
                "QLineEdit:focus { border-color: #4ade80; }"
            )
        else:
            self._bar.setStyleSheet(
                f"QWidget {{ background-color: rgba(10, 24, 44, 178); border: 1px solid rgba(56, 189, 248, 0.38); "
                f"border-radius: 10px; font-family: '{self._font_fam}'; }}"
            )
            self._clip_lbl.setStyleSheet("color: #7ccbff; font-size: 9px; font-weight: bold; border: none; background: transparent;")
            self._note_lbl.setStyleSheet("color: #5ecbff; font-size: 9px; font-weight: bold; border: none; background: transparent;")
            btn_css = (
                "QPushButton { background-color: rgba(18, 42, 74, 185); color: #eef6ff; "
                "border: 1px solid rgba(56, 189, 248, 0.32); border-radius: 11px; padding: 1px 8px; "
                "font-size: 9px; text-align: left; }"
                "QPushButton:hover { background-color: rgba(10, 132, 255, 175); border-color: #7ee8ff; }"
            )
            edit_css = (
                "QLineEdit { background-color: rgba(14, 30, 54, 190); color: #f4f8ff; "
                "border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 11px; padding: 0 10px; font-size: 10px; }"
                "QLineEdit:focus { border-color: #38bdf8; }"
            )
        for btn in self._clip_btns:
            btn.setStyleSheet(btn_css)
        self.quick_note_edit.setStyleSheet(edit_css)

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
