"""Always-on Personal Companion UI: Floating Arc Reactor Orb, Quick Ask Bar, and Windows Global Hotkey."""

from __future__ import annotations

import math
import sys
import threading
from typing import Callable, Optional

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .hud_widgets import STATE_COLORS, ArcReactorWidget
from .ui_icons import KAUL_SHORT_NAME, load_kaul_font, make_vector_icon


def _detect_media_or_browser_title() -> tuple[str, str]:
    """Detect active music playback (Apple Music, Spotify, YouTube Music, YouTube). Returns (app_label, track_title)."""
    if not sys.platform.startswith("win"):
        return ("", "")
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ("", "")
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ("", "")
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = (buf.value or "").strip()
        low = title.lower()
        for key, label in (
            ("apple music", "APPLE MUSIC"),
            ("spotify", "SPOTIFY"),
            ("youtube music", "YT MUSIC"),
            ("youtube", "YOUTUBE"),
        ):
            if key in low:
                clean = title
                for suffix in (" - YouTube Music", " - YouTube", " - Google Chrome", " - Microsoft Edge", " - Mozilla Firefox"):
                    clean = clean.replace(suffix, "")
                clean = clean.strip()
                if clean and clean.lower() not in ("youtube", "youtube music", "home", "spotify", "apple music"):
                    return (label, clean[:52])
    except Exception:
        pass
    return ("", "")


def _send_media_vk(vk: int) -> None:
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)
    except Exception:
        pass


class _MediaContextCard(QFrame):
    """Theme-matched dark rounded music control card (Apple Music, Spotify, YouTube Music, YouTube) with thumbnail."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._font_fam = load_kaul_font()
        self._playing = True
        self._accent_start = "#38bdf8"
        self._accent_end = "#0d47a1"
        self._apply_card_style()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 10, 14, 10)
        outer.setSpacing(8)

        # Top row: Thumbnail + Track/App info
        info_row = QHBoxLayout()
        info_row.setSpacing(10)

        self.thumb_lbl = QLabel()
        self.thumb_lbl.setFixedSize(44, 44)
        self.thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_lbl.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {self._accent_start}, stop:1 {self._accent_end}); "
            "border-radius: 10px; border: 1px solid rgba(255,255,255,0.22); color: #ffffff; font-weight: bold; font-size: 9px;"
        )
        self.thumb_lbl.setText("MUSIC")
        info_row.addWidget(self.thumb_lbl)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.app_lbl = QLabel("NOW PLAYING")
        self.app_lbl.setStyleSheet(
            f"color: {self._accent_start}; font-size: 9px; font-weight: 700; letter-spacing: 0.8px; "
            f"border: none; background: transparent; font-family: '{self._font_fam}';"
        )
        self.title_lbl = QLabel("")
        self.title_lbl.setStyleSheet(
            f"color: #ffffff; font-size: 12px; font-weight: 600; border: none; background: transparent; "
            f"font-family: '{self._font_fam}';"
        )
        text_col.addWidget(self.app_lbl)
        text_col.addWidget(self.title_lbl)
        info_row.addLayout(text_col, 1)
        outer.addLayout(info_row)

        # Sleek gradient progress bar track
        self.prog_bg = QFrame()
        self.prog_bg.setFixedHeight(4)
        self.prog_bg.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {self._accent_start}, stop:0.65 {self._accent_end}, stop:0.66 rgba(255,255,255,0.16), stop:1 rgba(255,255,255,0.16)); "
            "border-radius: 2px; border: none;"
        )
        outer.addWidget(self.prog_bg)

        # Row of 5 circular vector icon controls (Shuffle | Prev | Big White Play/Pause | Next | Repeat)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addStretch(1)

        def _round_btn(icon_name: str, sz: int, bg: str, fg: str, cb) -> QPushButton:
            b = QPushButton()
            b.setFixedSize(sz, sz)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setIcon(make_vector_icon(icon_name, fg, int(sz * 0.5)))
            b.setStyleSheet(
                f"QPushButton {{ background-color: {bg}; border: none; border-radius: {sz // 2}px; }}"
                f"QPushButton:hover {{ background-color: {self._accent_start}; }}"
                f"QPushButton:pressed {{ background-color: {self._accent_end}; }}"
            )
            b.clicked.connect(cb)
            return b

        row.addWidget(_round_btn("shuffle", 30, "transparent", "#e8eef5", lambda: None))
        row.addWidget(_round_btn("prev", 34, "transparent", "#ffffff", lambda: _send_media_vk(0xB1)))
        self.play_btn = _round_btn("play", 46, "#ffffff", "#0b0d12", self._toggle_play)
        self.play_btn.setStyleSheet(
            "QPushButton { background-color: #ffffff; border: none; border-radius: 23px; }"
            "QPushButton:hover { background-color: #dceeff; }"
            "QPushButton:pressed { background-color: #9ed0ff; }"
        )
        row.addWidget(self.play_btn)
        row.addWidget(_round_btn("next", 34, "transparent", "#ffffff", lambda: _send_media_vk(0xB0)))
        row.addWidget(_round_btn("repeat", 30, "transparent", "#e8eef5", lambda: None))
        row.addStretch(1)
        outer.addLayout(row)

    def _apply_card_style(self) -> None:
        self.setStyleSheet(
            f"QFrame {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(10,16,28,242), stop:1 rgba(6,10,18,245)); "
            f"border: 1.2px solid {self._accent_start}; border-radius: 18px; "
            f"font-family: '{self._font_fam}'; }}"
        )

    def set_theme_gradient(self, start_hex: str, end_hex: str) -> None:
        self._accent_start = start_hex
        self._accent_end = end_hex
        self._apply_card_style()
        self.thumb_lbl.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {start_hex}, stop:1 {end_hex}); "
            "border-radius: 10px; border: 1px solid rgba(255,255,255,0.25); color: #ffffff; font-weight: bold; font-size: 9px;"
        )
        self.app_lbl.setStyleSheet(
            f"color: {start_hex}; font-size: 9px; font-weight: 700; letter-spacing: 0.8px; border: none; background: transparent;"
        )
        self.prog_bg.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {start_hex}, stop:0.65 {end_hex}, stop:0.66 rgba(255,255,255,0.16), stop:1 rgba(255,255,255,0.16)); "
            "border-radius: 2px; border: none;"
        )

    def _toggle_play(self) -> None:
        _send_media_vk(0xB3)
        self._playing = not self._playing
        self.play_btn.setIcon(make_vector_icon("pause" if self._playing else "play", "#0b0d12", 23))

    def set_media_info(self, app_label: str, title: str) -> None:
        self.app_lbl.setText(app_label or "NOW PLAYING")
        self.thumb_lbl.setText((app_label or "MUSIC")[:5])
        self.title_lbl.setText((title or "").strip())


COMPANION_QSS = """
QFrame#pillFrame {
    background-color: rgba(6, 14, 28, 240);
    border: 1.5px solid rgba(56, 189, 248, 0.72);
    border-radius: 18px;
}
QLineEdit#quickInput {
    background-color: rgba(12, 28, 52, 215);
    color: #ffffff;
    border: 1.2px solid rgba(255, 255, 255, 0.22);
    border-radius: 14px;
    padding: 8px 14px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}
QLineEdit#quickInput:focus {
    border-color: #38bdf8;
    background-color: rgba(14, 34, 62, 238);
}
QPushButton {
    background-color: rgba(18, 40, 72, 215);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-radius: 12px;
    padding: 3px 10px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 10px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(10, 132, 255, 195);
    border-color: #7ccbff;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #0a84ff;
    border-color: #ffffff;
}
QPushButton#askBtn {
    background-color: #0a84ff;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 14px;
}
QPushButton#askBtn:hover {
    background-color: #369cff;
}
QTextBrowser#replyPopup {
    background-color: rgba(6, 12, 24, 235);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 14px;
    color: #f2f7ff;
    font-size: 12px;
    padding: 8px 10px;
}
"""

AGENT_COMPANION_QSS = """
QFrame#pillFrame {
    background-color: rgba(30, 4, 8, 242);
    border: 1.6px solid rgba(255, 82, 68, 0.85);
    border-radius: 18px;
}
QLineEdit#quickInput {
    background-color: rgba(44, 8, 12, 224);
    color: #fff2ee;
    border: 1.2px solid rgba(255, 96, 78, 0.45);
    border-radius: 14px;
    padding: 8px 14px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}
QLineEdit#quickInput:focus {
    border-color: #ff6b6b;
    background-color: rgba(58, 10, 14, 242);
}
QPushButton {
    background-color: rgba(64, 12, 16, 220);
    color: #ffe8e2;
    border: 1px solid rgba(255, 92, 72, 0.45);
    border-radius: 12px;
    padding: 3px 10px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 10px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(196, 36, 36, 224);
    border-color: #ff9c7a;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #9e141c;
    border-color: #ffd0c4;
}
QPushButton#askBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff5c5c, stop:1 #8e0000);
    color: #ffffff;
    border: 1px solid rgba(255, 160, 140, 0.65);
    border-radius: 14px;
}
QPushButton#askBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff7878, stop:1 #b00000);
}
QTextBrowser#replyPopup {
    background-color: rgba(24, 4, 7, 238);
    border: 1px solid rgba(255, 86, 68, 0.42);
    border-radius: 14px;
    color: #ffece6;
    font-size: 12px;
    padding: 8px 10px;
}
"""

CODE_COMPANION_QSS = """
QFrame#pillFrame {
    background-color: rgba(4, 24, 16, 242);
    border: 1.6px solid rgba(74, 222, 128, 0.85);
    border-radius: 18px;
}
QLineEdit#quickInput {
    background-color: rgba(6, 36, 24, 224);
    color: #ecfdf5;
    border: 1.2px solid rgba(74, 222, 128, 0.45);
    border-radius: 14px;
    padding: 8px 14px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}
QLineEdit#quickInput:focus {
    border-color: #4ade80;
    background-color: rgba(8, 46, 30, 242);
}
QPushButton {
    background-color: rgba(8, 48, 30, 220);
    color: #dcfce7;
    border: 1px solid rgba(74, 222, 128, 0.45);
    border-radius: 12px;
    padding: 3px 10px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 10px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(22, 128, 72, 228);
    border-color: #86efac;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #065f46;
    border-color: #bbf7d0;
}
QPushButton#askBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4ade80, stop:1 #065f46);
    color: #ffffff;
    border: 1px solid rgba(134, 239, 172, 0.72);
    border-radius: 14px;
}
QPushButton#askBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #86efac, stop:1 #047857);
}
QTextBrowser#replyPopup {
    background-color: rgba(3, 16, 11, 238);
    border: 1px solid rgba(74, 222, 128, 0.42);
    border-radius: 14px;
    color: #ecfdf5;
    font-size: 12px;
    padding: 8px 10px;
}
"""


class QuickAskBar(QWidget):
    """Compact always-on-top command pill that pops beside the floating orb (or on Ctrl+Shift+J)."""

    def __init__(
        self,
        on_submit: Callable[[str], None],
        on_open_hud: Callable[[], None],
        on_toggle_watch: Callable[[], None],
        on_toggle_voice_chat: Optional[Callable[[], None]] = None,
        on_toggle_listen: Optional[Callable[[], None]] = None,
        on_toggle_sound: Optional[Callable[[], None]] = None,
        on_stop_and_listen: Optional[Callable[[], None]] = None,
        on_done_speaking: Optional[Callable[[], None]] = None,
        is_agent_mode_cb: Optional[Callable[[], bool]] = None,
        window_actions: Optional[list] = None,
        on_file_dropped: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(None)
        self._on_submit = on_submit
        self._on_open_hud = on_open_hud
        self._on_toggle_watch = on_toggle_watch
        self._on_toggle_voice_chat = on_toggle_voice_chat or (lambda: None)
        self._on_toggle_listen = on_toggle_listen
        self._on_toggle_sound = on_toggle_sound
        self._on_stop_and_listen = on_stop_and_listen
        self._on_done_speaking = on_done_speaking
        self._is_agent_mode_cb = is_agent_mode_cb or (lambda: False)
        self._window_actions = list(window_actions or [])
        self._on_file_dropped = on_file_dropped

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setFixedWidth(740)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        # Auto-shown Media / Browser context card (matches photo-2.jpg)
        self.media_card = _MediaContextCard(self)
        self.media_card.setVisible(False)
        outer.addWidget(self.media_card)

        self._ctx_timer = QTimer(self)
        self._ctx_timer.setInterval(3000)
        self._ctx_timer.timeout.connect(self._refresh_media_context)
        self._ctx_timer.start()

        frame = QFrame()
        frame.setObjectName("pillFrame")
        self._frame = frame
        self._theme_mode = "normal"
        frame.setStyleSheet(COMPANION_QSS)
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(12, 9, 12, 9)
        fl.setSpacing(7)

        # Header micro-bar (rounded One-UI buttons, custom vector icons, NO emojis)
        hdr = QHBoxLayout()
        hdr.setSpacing(5)
        self.badge = QLabel(f"● {KAUL_SHORT_NAME}")
        self.badge.setStyleSheet(
            "color: #38bdf8; font-size: 11px; font-weight: bold;"
        )
        hdr.addWidget(self.badge)
        hdr.addStretch()

        self.stop_listen_btn = QPushButton("CANCEL")
        self.stop_listen_btn.setFixedHeight(24)
        self.stop_listen_btn.setIcon(make_vector_icon("stop", "#ff6b81", 12))
        self.stop_listen_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.stop_listen_btn.setToolTip("Cancel current K.A.U.L. operation & stop talking")
        if self._on_stop_and_listen:
            self.stop_listen_btn.clicked.connect(self._on_stop_and_listen)
        hdr.addWidget(self.stop_listen_btn)

        self.done_speak_btn = QPushButton("DONE")
        self.done_speak_btn.setFixedHeight(24)
        self.done_speak_btn.setIcon(make_vector_icon("check", "#5dffb8", 12))
        self.done_speak_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.done_speak_btn.setToolTip("Remind K.A.U.L. you finished speaking right now")
        if self._on_done_speaking:
            self.done_speak_btn.clicked.connect(self._on_done_speaking)
        hdr.addWidget(self.done_speak_btn)

        self.listen_btn = QPushButton("MIC: ON")
        self.listen_btn.setFixedHeight(24)
        self.listen_btn.setIcon(make_vector_icon("mic", "#f4f8ff", 12))
        self.listen_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.listen_btn.setToolTip("Enable / disable K.A.U.L. listening to your microphone")
        if self._on_toggle_listen:
            self.listen_btn.clicked.connect(self._on_toggle_listen)
        hdr.addWidget(self.listen_btn)

        self.sound_btn = QPushButton("SND: OFF")
        self.sound_btn.setFixedHeight(24)
        self.sound_btn.setToolTip("Enable / disable K.A.U.L. speaking every reply out loud")
        if self._on_toggle_sound:
            self.sound_btn.clicked.connect(self._on_toggle_sound)
        hdr.addWidget(self.sound_btn)

        self.watch_btn = QPushButton("WATCH")
        self.watch_btn.setFixedHeight(24)
        self.watch_btn.setIcon(make_vector_icon("eye", "#f4f8ff", 12))
        self.watch_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.watch_btn.clicked.connect(self._on_toggle_watch)
        hdr.addWidget(self.watch_btn)

        self.win_btn = QPushButton("WIN")
        self.win_btn.setFixedHeight(24)
        self.win_btn.setIcon(make_vector_icon("window", "#f4f8ff", 12))
        self.win_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.win_btn.setToolTip("Open multiple floating windows (PC Spec, Weather, Voice Chat, Web)")
        self.win_btn.clicked.connect(self._open_windows_menu)
        hdr.addWidget(self.win_btn)

        hud_btn = QPushButton("HUD")
        hud_btn.setFixedHeight(24)
        hud_btn.clicked.connect(self._on_open_hud)
        hdr.addWidget(hud_btn)

        # Circular icon-only close button
        hide_btn = QPushButton()
        hide_btn.setFixedSize(24, 24)
        hide_btn.setIcon(make_vector_icon("close", "#ffffff", 11))
        hide_btn.setStyleSheet("QPushButton { border-radius: 12px; padding: 0; }")
        hide_btn.clicked.connect(self.animate_hide)
        hdr.addWidget(hide_btn)
        fl.addLayout(hdr)

        # Command input row
        row = QHBoxLayout()
        row.setSpacing(6)
        self.input_edit = QLineEdit()
        self.input_edit.setObjectName("quickInput")
        self.input_edit.setPlaceholderText("Ask K.A.U.L. (高爾) anything or speak Cantonese / English...")
        self.input_edit.returnPressed.connect(self._submit)
        row.addWidget(self.input_edit, stretch=1)

        ask_btn = QPushButton("ASK")
        ask_btn.setObjectName("askBtn")
        ask_btn.setFixedWidth(72)
        ask_btn.setIcon(make_vector_icon("send", "#ffffff", 13))
        ask_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        ask_btn.clicked.connect(self._submit)
        row.addWidget(ask_btn)
        fl.addLayout(row)

        # Live Agent Thinking & Doing Bar (ONLY shown when Agent Mode is ON)
        self.mind_bar = QLabel("")
        self.mind_bar.setWordWrap(True)
        self.mind_bar.setVisible(False)
        self.mind_bar.setStyleSheet(
            "color: #9ff5d4; background-color: rgba(4, 24, 36, 220); "
            "border: 1px solid rgba(0, 245, 160, 0.45); border-radius: 6px; "
            "padding: 5px 8px; font-family: Consolas, 'Microsoft YaHei UI'; font-size: 11px;"
        )
        fl.addWidget(self.mind_bar)

        # Compact inline reply popup (shown when JARVIS replies while in orb mode)
        self.reply_view = QTextBrowser()
        self.reply_view.setObjectName("replyPopup")
        self.reply_view.setMaximumHeight(175)
        self.reply_view.setVisible(False)
        fl.addWidget(self.reply_view)

        # Bottom Live Cantonese Caption Bar
        self.cantonese_bar = QLabel("🎤 廣東話: Waiting for voice...")
        self.cantonese_bar.setWordWrap(True)
        self.cantonese_bar.setVisible(False)
        self.cantonese_bar.setStyleSheet(
            "color: #ffe399; background-color: rgba(42, 28, 6, 215); "
            "border: 1px solid rgba(255, 184, 0, 110); border-radius: 6px; "
            "padding: 4px 8px; font-family: 'Microsoft YaHei UI', 'Segoe UI'; font-size: 11px;"
        )
        fl.addWidget(self.cantonese_bar)

        outer.addWidget(frame)

    def _open_windows_menu(self) -> None:
        if not self._window_actions:
            return
        menu = QMenu(self)
        tm = getattr(self, "_theme_mode", "normal")
        if tm == "agent":
            menu.setStyleSheet(
                "QMenu { background-color: #200508; color: #ffe8e2; border: 1.5px solid #ff5c5c; border-radius: 6px; padding: 4px; }"
                "QMenu::item { padding: 6px 16px; border-radius: 4px; }"
                "QMenu::item:selected { background-color: #6b1218; color: #ffd4c4; }"
                "QMenu::separator { height: 1px; background: rgba(255, 92, 68, 0.38); margin: 4px 8px; }"
            )
        elif tm == "code":
            menu.setStyleSheet(
                "QMenu { background-color: #051c12; color: #ecfdf5; border: 1.5px solid #4ade80; border-radius: 6px; padding: 4px; }"
                "QMenu::item { padding: 6px 16px; border-radius: 4px; }"
                "QMenu::item:selected { background-color: #0e5034; color: #bbf7d0; }"
                "QMenu::separator { height: 1px; background: rgba(74, 222, 128, 0.38); margin: 4px 8px; }"
            )
        else:
            menu.setStyleSheet(
                "QMenu { background-color: #061322; color: #dff4ff; border: 1.5px solid #48a8e8; border-radius: 6px; padding: 4px; }"
                "QMenu::item { padding: 6px 16px; border-radius: 4px; }"
                "QMenu::item:selected { background-color: #143d63; color: #8ee8ff; }"
                "QMenu::separator { height: 1px; background: rgba(72, 168, 232, 0.35); margin: 4px 8px; }"
            )
        for label, cb in self._window_actions:
            if label == "---":
                menu.addSeparator()
            else:
                act = QAction(label, menu)
                act.triggered.connect(cb)
                menu.addAction(act)
        menu.exec(self.win_btn.mapToGlobal(self.win_btn.rect().bottomLeft()))

    def set_theme_gradient(self, start_hex: str, end_hex: str) -> None:
        if hasattr(self, "media_card"):
            self.media_card.set_theme_gradient(start_hex, end_hex)

    def set_theme_mode(self, mode: str) -> None:
        m = (mode or "normal").lower()
        if m not in ("normal", "agent", "code"):
            m = "normal"
        self._theme_mode = m
        fr = getattr(self, "_frame", None)
        if fr is not None:
            if m == "agent":
                fr.setStyleSheet(AGENT_COMPANION_QSS)
            elif m == "code":
                fr.setStyleSheet(CODE_COMPANION_QSS)
            else:
                fr.setStyleSheet(COMPANION_QSS)
        if m == "agent":
            self.badge.setStyleSheet("color: #ff7a70; font-size: 11px; font-weight: bold;")
            self.mind_bar.setStyleSheet(
                "color: #ffd8cf; background-color: rgba(44, 8, 12, 228); "
                "border: 1px solid rgba(255, 92, 68, 0.55); border-radius: 6px; "
                "font-size: 10px; padding: 3px 6px;"
            )
            self.cantonese_bar.setStyleSheet(
                "color: #ffbe8a; background-color: rgba(48, 10, 12, 224); "
                "border: 1px solid rgba(255, 118, 68, 0.52); border-radius: 6px; "
                "font-size: 10px; padding: 3px 6px;"
            )
            self.set_theme_gradient("#ff6b6b", "#8e0000")
        elif m == "code":
            self.badge.setStyleSheet("color: #86efac; font-size: 11px; font-weight: bold;")
            self.mind_bar.setStyleSheet(
                "color: #dcfce7; background-color: rgba(6, 36, 24, 228); "
                "border: 1px solid rgba(74, 222, 128, 0.55); border-radius: 6px; "
                "font-size: 10px; padding: 3px 6px;"
            )
            self.cantonese_bar.setStyleSheet(
                "color: #bbf7d0; background-color: rgba(6, 32, 22, 224); "
                "border: 1px solid rgba(52, 211, 153, 0.52); border-radius: 6px; "
                "font-size: 10px; padding: 3px 6px;"
            )
            self.set_theme_gradient("#4ade80", "#065f46")
        else:
            self.badge.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold;")
            self.mind_bar.setStyleSheet(
                "color: #9ff5d4; background-color: rgba(4, 24, 36, 220); "
                "border: 1px solid rgba(0, 245, 160, 0.45); border-radius: 6px; "
                "font-size: 10px; padding: 3px 6px;"
            )
            self.cantonese_bar.setStyleSheet(
                "color: #ffe399; background-color: rgba(42, 28, 6, 215); "
                "border: 1px solid rgba(255, 184, 0, 110); border-radius: 6px; "
                "font-size: 10px; padding: 3px 6px;"
            )
            self.set_theme_gradient("#38bdf8", "#0d47a1")

    def _refresh_media_context(self) -> None:
        if not self.isVisible():
            return
        app_label, title = _detect_media_or_browser_title()
        if title:
            self.media_card.set_media_info(app_label, title)
            if not self.media_card.isVisible():
                self.media_card.setVisible(True)
                self.adjustSize()
        elif self.media_card.isVisible():
            self.media_card.setVisible(False)
            self.adjustSize()

    def _submit(self) -> None:
        text = self.input_edit.text().strip()
        if not text:
            return
        self.input_edit.clear()
        if self._is_agent_mode_cb():
            self.set_thinking("🧠 Planning & inspecting screen...")
        else:
            self.set_thinking("")
        self.show_reply("Thinking...")
        self._on_submit(text)

    def set_thinking(self, text: str) -> None:
        if not self._is_agent_mode_cb():
            self.mind_bar.setVisible(False)
            return
        clean = (text or "").strip().replace("\n", " ")
        if not clean:
            self.mind_bar.setVisible(False)
            return
        if len(clean) > 200:
            clean = clean[:197] + "..."
        self.mind_bar.setText(clean)
        self.mind_bar.setVisible(True)
        self.adjustSize()

    def set_cantonese_caption(self, text: str) -> None:
        clean = (text or "").strip()
        if not clean:
            self.cantonese_bar.setVisible(False)
            return
        self.cantonese_bar.setText(f"🎤 廣東話: {clean}")
        self.cantonese_bar.setVisible(True)
        self.adjustSize()

    def set_status(
        self,
        state: str,
        watching: bool,
        voice_chat_on: bool = False,
        listen_on: bool = True,
        sound_on: bool = False,
    ) -> None:
        watch_tag = "WATCH" if watching else "IDLE"
        self.badge.setText(f"● {state} • {watch_tag}")
        tm = getattr(self, "_theme_mode", "normal")
        if tm == "agent":
            self.listen_btn.setText("MIC: ON" if listen_on else "MIC: OFF")
            self.listen_btn.setStyleSheet(
                "color: #ff9c7a; border-color: #ff6b6b;" if listen_on else "color: #b87878; border-color: #5a2228;"
            )
            self.sound_btn.setText("SND: ON" if sound_on else "SND: OFF")
            self.sound_btn.setStyleSheet(
                "color: #ffbe6b; border-color: #ff8c3a;" if sound_on else "color: #b87878; border-color: #5a2228;"
            )
            self.watch_btn.setText("WATCH: ON" if watching else "WATCH")
            self.watch_btn.setStyleSheet(
                "color: #ff7a70; border-color: #ff4d4d;" if watching else ""
            )
        elif tm == "code":
            self.listen_btn.setText("MIC: ON" if listen_on else "MIC: OFF")
            self.listen_btn.setStyleSheet(
                "color: #86efac; border-color: #4ade80;" if listen_on else "color: #6b9e84; border-color: #164e38;"
            )
            self.sound_btn.setText("SND: ON" if sound_on else "SND: OFF")
            self.sound_btn.setStyleSheet(
                "color: #6ee7b7; border-color: #34d399;" if sound_on else "color: #6b9e84; border-color: #164e38;"
            )
            self.watch_btn.setText("WATCH: ON" if watching else "WATCH")
            self.watch_btn.setStyleSheet(
                "color: #4ade80; border-color: #22c55e;" if watching else ""
            )
        else:
            self.listen_btn.setText("MIC: ON" if listen_on else "MIC: OFF")
            self.listen_btn.setStyleSheet(
                "color: #00e5ff; border-color: #00e5ff;" if listen_on else "color: #ff8599; border-color: #8a3344;"
            )
            self.sound_btn.setText("SND: ON" if sound_on else "SND: OFF")
            self.sound_btn.setStyleSheet(
                "color: #00f5a0; border-color: #00f5a0;" if sound_on else "color: #8a9fb0; border-color: #294557;"
            )
            self.watch_btn.setText("WATCH: ON" if watching else "WATCH")
            self.watch_btn.setStyleSheet(
                "color: #ffb800; border-color: #ffb800;" if watching else ""
            )

    def show_reply(self, text: str) -> None:
        self.reply_view.setPlainText(text)
        self.reply_view.setVisible(True)
        self.adjustSize()

    def show_near(self, anchor_pos: Optional[QPoint] = None) -> None:
        screen = QApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else None
        self.adjustSize()
        if anchor_pos is not None and geo is not None:
            x = anchor_pos.x() - self.width() - 12
            if x < geo.left() + 12:
                x = anchor_pos.x() + 90
            y = max(geo.top() + 16, min(anchor_pos.y(), geo.bottom() - self.height() - 16))
            self.move(x, y)
        elif geo is not None:
            self.move(geo.center().x() - self.width() // 2, geo.top() + 80)
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(180)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = anim
        anim.start()
        self.input_edit.setFocus()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        if not urls:
            event.ignore()
            return
        local = urls[0].toLocalFile()
        if local and callable(self._on_file_dropped):
            event.acceptProposedAction()
            try:
                self._on_file_dropped(local)
            except Exception:
                pass
        else:
            event.ignore()

    def animate_hide(self) -> None:
        if not self.isVisible():
            return
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(140)
        anim.setStartValue(self.windowOpacity())
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        anim.finished.connect(self.hide)
        self._fade_anim = anim
        anim.start()


class _OrbPixelTrailOverlay(QWidget):
    """Click-through overlay emitting subtle constellation / mind-map stars around a dragged Small Orb (0% CPU when idle)."""

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._particles: list = []  # [x, y, size, alpha, QColor]
        self._last_spawn: Optional[tuple] = None
        self._timer = QTimer(self)
        self._timer.setInterval(20)
        self._timer.timeout.connect(self._tick)

    def spawn(self, gx: float, gy: float, c_start: QColor, c_end: QColor) -> None:
        import random as _rnd

        screen = QApplication.primaryScreen()
        if screen is not None and not self.isVisible():
            self.setGeometry(screen.virtualGeometry())
        geo = self.geometry()
        lx = gx - geo.x()
        ly = gy - geo.y()

        prev = self._last_spawn
        if prev is not None and math.hypot(lx - prev[0], ly - prev[1]) < 16.0:
            return
        self._last_spawn = (lx, ly)

        for _ in range(_rnd.randint(1, 2)):
            ang = _rnd.random() * math.pi * 2.0
            rad = _rnd.uniform(24.0, 68.0)
            mix = _rnd.random()
            col = QColor(
                int(c_start.red() * (1 - mix) + c_end.red() * mix),
                int(c_start.green() * (1 - mix) + c_end.green() * mix),
                int(c_start.blue() * (1 - mix) + c_end.blue() * mix),
            )
            self._particles.append([lx + math.cos(ang) * rad, ly + math.sin(ang) * rad, _rnd.choice((3.0, 4.0, 5.0)), 220.0, col])

        if len(self._particles) > 44:
            self._particles = self._particles[-44:]
        if not self.isVisible():
            self.show()
        if not self._timer.isActive():
            self._timer.start()

    def _tick(self) -> None:
        nxt = []
        for pt in self._particles:
            pt[3] -= 5.2
            if pt[3] > 6.0:
                nxt.append(pt)
        self._particles = nxt
        if not self._particles:
            self._last_spawn = None
            self._timer.stop()
            self.hide()
            return
        self.update()

    def paintEvent(self, _event) -> None:
        if not self._particles:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 1) Delicate constellation / mind-map connecting lines between nearby stars
        n = len(self._particles)
        max_dist = 82.0
        for i in range(n):
            x0, y0, _s0, a0, c0 = self._particles[i]
            for j in range(i + 1, n):
                x1, y1, _s1, a1, _c1 = self._particles[j]
                d = math.hypot(x1 - x0, y1 - y0)
                if d > max_dist:
                    continue
                strength = (1.0 - d / max_dist) * min(a0, a1) / 220.0
                la = int(125 * strength)
                if la <= 3:
                    continue
                p.setPen(QPen(QColor(c0.red(), c0.green(), c0.blue(), la), 1.0))
                p.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        # 2) Subtle glowing star nodes
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, sz, alpha, col in self._particles:
            ai = int(max(0.0, min(255.0, alpha)))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), int(ai * 0.42)))
            p.drawEllipse(QPointF(x, y), sz * 1.45, sz * 1.45)
            p.setBrush(QColor(245, 252, 255, ai))
            p.drawRect(QRectF(x - sz * 0.45, y - sz * 0.45, sz * 0.9, sz * 0.9))



class FloatingOrbWindow(QWidget):
    """Draggable always-on-top Arc Reactor companion orb with Quick Ask + Context Menu."""

    def __init__(
        self,
        on_quick_ask: Callable[[], None],
        on_open_hud: Callable[[], None],
        on_toggle_watch: Callable[[], None],
        on_mount_folder: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_quit: Callable[[], None],
        is_watching_cb: Callable[[], bool],
        on_toggle_voice_chat: Optional[Callable[[], None]] = None,
        on_toggle_listen: Optional[Callable[[], None]] = None,
        on_toggle_sound: Optional[Callable[[], None]] = None,
        is_voice_chat_cb: Optional[Callable[[], bool]] = None,
        is_listen_cb: Optional[Callable[[], bool]] = None,
        is_sound_cb: Optional[Callable[[], bool]] = None,
        on_toggle_typing_pet: Optional[Callable[[], None]] = None,
        is_typing_pet_cb: Optional[Callable[[], bool]] = None,
        on_orb_moved: Optional[Callable[[QPoint], None]] = None,
        on_stop_and_listen: Optional[Callable[[], None]] = None,
        on_done_speaking: Optional[Callable[[], None]] = None,
        on_toggle_agent: Optional[Callable[[], None]] = None,
        is_agent_cb: Optional[Callable[[], bool]] = None,
        on_open_code_launcher: Optional[Callable[[], None]] = None,
        on_toggle_code_window: Optional[Callable[[], None]] = None,
        is_code_cb: Optional[Callable[[], bool]] = None,
        window_actions: Optional[list] = None,
    ) -> None:
        super().__init__(None)
        self._on_quick_ask = on_quick_ask
        self._on_open_hud = on_open_hud
        self._on_toggle_watch = on_toggle_watch
        self._on_mount_folder = on_mount_folder
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit
        self._is_watching_cb = is_watching_cb
        self._on_toggle_voice_chat = on_toggle_voice_chat
        self._on_toggle_listen = on_toggle_listen
        self._on_toggle_sound = on_toggle_sound
        self._is_voice_chat_cb = is_voice_chat_cb or (lambda: False)
        self._is_listen_cb = is_listen_cb or (lambda: True)
        self._is_sound_cb = is_sound_cb or (lambda: False)
        self._on_toggle_typing_pet = on_toggle_typing_pet
        self._is_typing_pet_cb = is_typing_pet_cb or (lambda: False)
        self._on_orb_moved = on_orb_moved
        self._on_stop_and_listen = on_stop_and_listen
        self._on_done_speaking = on_done_speaking
        self._on_toggle_agent = on_toggle_agent
        self._is_agent_cb = is_agent_cb or (lambda: False)
        self._on_open_code_launcher = on_open_code_launcher
        self._on_toggle_code_window = on_toggle_code_window
        self._is_code_cb = is_code_cb or (lambda: False)
        self._code_on = False
        self._window_actions = list(window_actions or [])

        self._drag_pos: Optional[QPoint] = None
        self._moved = False
        self._hovered = False
        self._hover_t = 0.0
        self._angle = 0.0
        self._pulse = 0.0
        self._click_ripples: list = []

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(172, 150)

        from .code_mode import CodeReviewOverlay
        from .file_relay import FileRelayWindow

        self.file_relay = FileRelayWindow()
        self.code_review = CodeReviewOverlay()
        self._drop_hover = False

        # J.A.R.V.I.S..webp-matched holographic core centered inside the circular Orb
        self.reactor = ArcReactorWidget(self, size=84, show_label=False)
        self.reactor.setFixedSize(84, 84)
        self.reactor.move(44, 8)

        # 3-way mode cycle button (NORMAL -> AGENT -> CODE) + CODE DESK launcher + CODE WINDOW toggle
        self.orb_agent_btn = QPushButton("NORMAL", self)
        self.orb_agent_btn.setGeometry(14, 124, 92, 20)
        self.orb_agent_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.orb_agent_btn.setToolTip("Click to cycle: NORMAL -> AGENT -> CODE MODE")
        if self._on_toggle_agent:
            self.orb_agent_btn.clicked.connect(self._on_toggle_agent)

        self.code_launch_btn = QPushButton("", self)
        self.code_launch_btn.setGeometry(110, 124, 22, 20)
        self.code_launch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.code_launch_btn.setIcon(make_vector_icon("code", "#7ee8ff", 11))
        self.code_launch_btn.setToolTip("Open CODE DESK (VS Code / Arduino IDE / Python IDLE / Custom)")
        self.code_launch_btn.setStyleSheet(
            "QPushButton { background-color: rgba(8, 32, 58, 210); border: 1px solid rgba(56, 189, 248, 0.72); border-radius: 10px; }"
            "QPushButton:hover { background-color: rgba(18, 86, 148, 235); border-color: #aef2ff; }"
        )
        if self._on_open_code_launcher:
            self.code_launch_btn.clicked.connect(self._on_open_code_launcher)

        self.code_win_btn = QPushButton("", self)
        self.code_win_btn.setGeometry(136, 124, 22, 20)
        self.code_win_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.code_win_btn.setIcon(make_vector_icon("terminal", "#7ee8ff", 10))
        self.code_win_btn.setToolTip("Open / Toggle CODE WINDOW")
        self.code_win_btn.setStyleSheet(
            "QPushButton { background-color: rgba(8, 32, 58, 210); border: 1px solid rgba(56, 189, 248, 0.72); border-radius: 10px; }"
            "QPushButton:hover { background-color: rgba(18, 86, 148, 235); border-color: #aef2ff; }"
        )
        if self._on_toggle_code_window:
            self.code_win_btn.clicked.connect(self._on_toggle_code_window)

        self.set_agent_active(bool(self._is_agent_cb()))

        self.update_tooltip()

        self._orb_timer = QTimer(self)
        self._orb_timer.setInterval(80)
        self._orb_timer.timeout.connect(self._tick_orb)
        self._orb_timer.start()

        # Default to bottom-right corner of primary screen
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(geo.right() - 186, geo.bottom() - 146)

    def set_cantonese_caption(self, text: str) -> None:
        # Caption & buttons are kept in the separate floating Voice Chat window, not below Small Orb
        return

    def set_agent_active(self, active: bool, code_on: bool = False) -> None:
        self._code_on = bool(code_on)
        btn = getattr(self, "orb_agent_btn", None)
        if btn is None:
            return
        if code_on:
            btn.setText("CODE: ON")
            btn.setStyleSheet(
                "QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #4ade80, stop:1 #065f46); "
                "color: #ffffff; border: 1px solid rgba(134, 239, 172, 0.95); border-radius: 10px; "
                "font-size: 9px; font-weight: bold; letter-spacing: 0.6px; }"
                "QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #86efac, stop:1 #047857); }"
            )
        elif active:
            btn.setText("AGENT: ON")
            btn.setStyleSheet(
                "QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #ff6b6b, stop:1 #8e0000); "
                "color: #ffffff; border: 1px solid rgba(255, 160, 160, 0.9); border-radius: 10px; "
                "font-size: 9px; font-weight: bold; letter-spacing: 0.6px; }"
                "QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #ff8787, stop:1 #b00000); }"
            )
        else:
            btn.setText("NORMAL")
            btn.setStyleSheet(
                "QPushButton { background-color: rgba(8, 30, 52, 185); color: #bcecff; "
                "border: 1px solid rgba(72, 192, 245, 0.62); border-radius: 10px; "
                "font-size: 9px; font-weight: bold; letter-spacing: 0.8px; }"
                "QPushButton:hover { background-color: rgba(14, 48, 82, 220); border-color: #7ee4ff; }"
            )
        cb_btn = getattr(self, "code_launch_btn", None)
        cw_btn = getattr(self, "code_win_btn", None)
        if code_on:
            btn.setGeometry(14, 124, 92, 20)
            ico_c = "#86efac"
            s_css = (
                "QPushButton { background-color: rgba(6, 48, 30, 225); border: 1px solid rgba(74, 222, 128, 0.85); border-radius: 10px; }"
                "QPushButton:hover { background-color: rgba(22, 101, 52, 238); border-color: #bbf7d0; }"
            )
        elif active:
            btn.setGeometry(40, 124, 92, 20)
            ico_c = "#ff9c6e"
            s_css = (
                "QPushButton { background-color: rgba(58, 10, 14, 225); border: 1px solid rgba(255, 96, 68, 0.80); border-radius: 10px; }"
                "QPushButton:hover { background-color: rgba(168, 28, 32, 238); border-color: #ffbe8a; }"
            )
        else:
            btn.setGeometry(40, 124, 92, 20)
            ico_c = "#7ee8ff"
            s_css = (
                "QPushButton { background-color: rgba(8, 32, 58, 210); border: 1px solid rgba(56, 189, 248, 0.72); border-radius: 10px; }"
                "QPushButton:hover { background-color: rgba(18, 86, 148, 235); border-color: #aef2ff; }"
            )
        if cb_btn is not None:
            cb_btn.setIcon(make_vector_icon("code", ico_c, 11))
            cb_btn.setStyleSheet(s_css)
            cb_btn.setVisible(bool(code_on))
        if cw_btn is not None:
            cw_btn.setIcon(make_vector_icon("terminal", ico_c, 10))
            cw_btn.setStyleSheet(s_css)
            cw_btn.setVisible(bool(code_on))
        relay = getattr(self, "file_relay", None)
        if relay is not None and hasattr(relay, "set_theme"):
            relay.set_theme(bool(active and not code_on), code_on=bool(code_on))
        cr = getattr(self, "code_review", None)
        if cr is not None and not code_on:
            cr.hide()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        try:
            self.setWindowOpacity(0.0)
            anim = QPropertyAnimation(self, b"windowOpacity", self)
            anim.setDuration(220)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._orb_fade_anim = anim
            anim.start()
        except Exception:
            self.setWindowOpacity(1.0)

    def set_fps(self, fps: int) -> None:
        clamped = max(30, min(165, int(fps or 60)))
        self._fps_ms = max(6, int(round(1000.0 / clamped)))
        if self._orb_timer.interval() != self._fps_ms:
            self._orb_timer.setInterval(self._fps_ms)
        if hasattr(self.reactor, "set_fps"):
            self.reactor.set_fps(clamped)
        trail = getattr(self, "_pixel_trail_overlay", None)
        if trail is not None and hasattr(trail, "_timer"):
            trail._timer.setInterval(self._fps_ms)

    def _tick_orb(self) -> None:
        if not self.isVisible():
            return
        st = self.reactor.state()
        fast = st in ("THINKING", "EXECUTING", "SPEAKING", "SCANNING", "LISTENING") or self._hovered or bool(self._click_ripples)
        target_ms = getattr(self, "_fps_ms", 16)
        if self._orb_timer.interval() != target_ms:
            self._orb_timer.setInterval(target_ms)
        dt = target_ms / 33.0
        self._angle = (self._angle + (1.8 if fast else 0.55) * dt) % 360.0
        self._pulse = (self._pulse + (0.14 if fast else 0.06) * dt) % (math.pi * 2.0)
        target_h = 1.0 if self._hovered else 0.0
        self._hover_t += (target_h - self._hover_t) * min(1.0, 0.22 * dt)
        if self._click_ripples:
            self._click_ripples = [t + 0.06 * dt for t in self._click_ripples if t + 0.06 * dt < 1.0]
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        st = self.reactor.state()
        agent_on = bool(getattr(self.reactor, "_agent_on", False))
        code_on = bool(getattr(self, "_code_on", False))
        base = QColor("#4ade80") if code_on else (QColor("#ff4238") if agent_on else QColor(STATE_COLORS.get(st, STATE_COLORS["NOMINAL"])))
        pulse = (math.sin(self._pulse) + 1.0) * 0.5
        mic_lvl = getattr(self.reactor, "_smooth_lvl", 0.0)

        cx, cy = 84.0, 50.0
        outer_r = 45.0 + self._hover_t * 2.2 + mic_lvl * 3.5 + (2.5 if (agent_on or code_on) else 0.0)

        # Subtle outer holographic aura (blue normal -> crimson-orange agent -> emerald green code)
        aura = QRadialGradient(QPointF(cx, cy), outer_r * 1.28)
        if code_on:
            aura.setColorAt(0.0, QColor(74, 222, 128, int(40 + pulse * 18 + self._hover_t * 22 + mic_lvl * 34)))
            aura.setColorAt(0.68, QColor(6, 95, 70, int(22 + self._hover_t * 16 + mic_lvl * 18)))
        elif agent_on:
            aura.setColorAt(0.0, QColor(255, 76, 40, int(42 + pulse * 18 + self._hover_t * 22 + mic_lvl * 36)))
            aura.setColorAt(0.68, QColor(180, 18, 22, int(22 + self._hover_t * 16 + mic_lvl * 18)))
        else:
            aura.setColorAt(0.0, QColor(0, 195, 255, int(18 + pulse * 10 + self._hover_t * 18 + mic_lvl * 32)))
            aura.setColorAt(0.68, QColor(0, 165, 255, int(8 + self._hover_t * 12 + mic_lvl * 16)))
        aura.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(aura)
        p.drawEllipse(QPointF(cx, cy), outer_r * 1.28, outer_r * 1.28)

        # Circular glass housing behind the K.A.U.L. core
        glass = QRadialGradient(QPointF(cx, cy), outer_r)
        if code_on:
            glass.setColorAt(0.0, QColor(10, 82, 48, 62))
            glass.setColorAt(1.0, QColor(4, 34, 22, 88))
        elif agent_on:
            glass.setColorAt(0.0, QColor(96, 12, 18, 62))
            glass.setColorAt(1.0, QColor(42, 4, 8, 88))
        else:
            glass.setColorAt(0.0, QColor(0, 160, 255, 28))
            glass.setColorAt(1.0, QColor(0, 110, 210, 44))
        p.setBrush(glass)
        rim_alpha = int((125 if (agent_on or code_on) else 90) + self._hover_t * 50 + mic_lvl * 30)
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), min(220, rim_alpha)), (1.3 if (agent_on or code_on) else 1.0) + self._hover_t * 0.35))
        p.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        # Crisp micro corner brackets framing the orb
        if code_on:
            b_col = QColor(134, 239, 172, int(135 + self._hover_t * 65))
        elif agent_on:
            b_col = QColor(255, 148, 72, int(135 + self._hover_t * 65))
        else:
            b_col = QColor(150, 230, 255, int(85 + self._hover_t * 65))
        p.setPen(QPen(b_col, 1.2 if (agent_on or code_on) else 1.1))
        bx, by, bl = 48.0, 44.0, 8.0
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = cx + sx * bx, cy + sy * by
                p.drawLine(QPointF(x0, y0), QPointF(x0 - sx * bl, y0))
                p.drawLine(QPointF(x0, y0), QPointF(x0, y0 - sy * bl))

        # Bottom chamfered status pill with K.A.U.L. / state + 3 live LED dots
        pill = QRectF(40.0, 96.0, 88.0, 22.0)
        c = 5.0
        pp = QPainterPath()
        pp.moveTo(pill.left() + c, pill.top())
        pp.lineTo(pill.right() - c, pill.top())
        pp.lineTo(pill.right(), pill.top() + c)
        pp.lineTo(pill.right(), pill.bottom() - c)
        pp.lineTo(pill.right() - c, pill.bottom())
        pp.lineTo(pill.left() + c, pill.bottom())
        pp.lineTo(pill.left(), pill.bottom() - c)
        pp.lineTo(pill.left(), pill.top() + c)
        pp.closeSubpath()

        pill_bg = QColor(6, 48, 30, 170) if code_on else (QColor(58, 8, 12, 165) if agent_on else QColor(0, 140, 220, 46))
        p.fillPath(pp, pill_bg)
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 195 if (code_on or agent_on or self._hovered) else 95), 1.1))
        p.drawPath(pp)

        # Tiny vertical connector from orb to pill
        p.drawLine(QPointF(cx, cy + outer_r - 2.0), QPointF(cx, pill.top()))

        # Live status text
        label = "CODE" if (code_on and st == "NOMINAL") else ("AGENT" if (agent_on and st == "NOMINAL") else (KAUL_SHORT_NAME if st == "NOMINAL" else st[:10]))
        p.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        txt_col = QColor(220, 252, 231, 248) if code_on else (QColor(255, 224, 198, 248) if agent_on else QColor(220, 246, 255, 240))
        p.setPen(txt_col)
        p.drawText(QRectF(pill.left() + 6, pill.top() + 1, pill.width() - 34, pill.height() - 2), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

        # 3 micro LED indicators: Mic Listen | Voice Chat | Sound
        led_states = [
            (self._is_listen_cb(), QColor(134, 239, 172) if code_on else (QColor(255, 118, 62) if agent_on else QColor(72, 208, 255))),
            (self._is_voice_chat_cb(), QColor(74, 222, 128) if code_on else (QColor(255, 190, 68) if agent_on else QColor(0, 245, 160))),
            (self._is_sound_cb(), QColor(52, 211, 153) if code_on else (QColor(255, 76, 56) if agent_on else QColor(246, 200, 95))),
        ]
        p.setPen(Qt.PenStyle.NoPen)
        for idx, (on, led_col) in enumerate(led_states):
            lx = pill.right() - 24.0 + idx * 8.0
            ly = pill.center().y()
            if on:
                p.setBrush(QColor(led_col.red(), led_col.green(), led_col.blue(), 95))
                p.drawEllipse(QPointF(lx, ly), 4.2, 4.2)
                p.setBrush(led_col)
                p.drawEllipse(QPointF(lx, ly), 2.3, 2.3)
            else:
                p.setBrush(QColor(24, 62, 44, 165) if code_on else (QColor(92, 42, 46, 165) if agent_on else QColor(58, 90, 112, 160)))
                p.drawEllipse(QPointF(lx, ly), 2.0, 2.0)

        # Expanding holographic click ripple + 8 pixel sparks around the orb
        if self._click_ripples:
            for t in self._click_ripples:
                ease = 1.0 - (1.0 - t) ** 3
                rad = 24.0 + ease * 30.0
                alpha = int((1.0 - t) * 230)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), alpha), 1.8))
                p.drawEllipse(QPointF(cx, cy), rad, rad)
                p.setPen(Qt.PenStyle.NoPen)
                sq = max(2.0, (1.0 - t) * 5.0)
                for k in range(8):
                    ang = (k / 8.0) * math.pi * 2.0 + t * 0.9
                    px = cx + math.cos(ang) * (rad + 4.0)
                    py = cy + math.sin(ang) * (rad + 4.0)
                    p.setBrush(QColor(240, 255, 245, alpha) if (code_on and k % 2 == 0) else (QColor(240, 250, 255, alpha) if k % 2 == 0 else QColor(base.red(), base.green(), base.blue(), alpha)))
                    p.drawRect(QRectF(px - sq / 2.0, py - sq / 2.0, sq, sq))

    def animate_show(self) -> None:
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        if getattr(self, "_code_on", False) and hasattr(self.reactor, "replay_code_rift"):
            self.reactor.replay_code_rift()
        elif getattr(self.reactor, "_agent_on", False) and hasattr(self.reactor, "replay_agent_rift"):
            self.reactor.replay_agent_rift()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(220)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = anim
        anim.start()
        if getattr(self, "file_relay", None) is not None and self.file_relay.store.count() > 0:
            self.file_relay.anchor_below(self.pos(), self.width(), self.height())
            self.file_relay.show()

    def animate_hide(self) -> None:
        if getattr(self, "file_relay", None) is not None:
            self.file_relay.hide()
            self.file_relay.delete_zone.hide_zone()
        if not self.isVisible():
            return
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

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._drop_hover = True
            self.update()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, _event) -> None:
        self._drop_hover = False
        self.update()

    def dropEvent(self, event) -> None:
        self._drop_hover = False
        self.update()
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        local_paths = [u.toLocalFile() for u in urls if u.toLocalFile()]
        if not local_paths:
            event.ignore()
            return
        event.acceptProposedAction()
        relay = getattr(self, "file_relay", None)
        if relay is None:
            return
        from .file_relay import KaulFileSwallowSplash

        agent_on = bool(getattr(self.reactor, "_agent_on", False))
        code_on = bool(getattr(self, "_code_on", False))
        if code_on:
            ts, te = "#4ade80", "#065f46"
        elif agent_on:
            ts, te = "#ff6b6b", "#8e0000"
        else:
            ts, te = "#38bdf8", "#0d47a1"
        orb_center = QPointF(self.x() + 84.0, self.y() + 50.0)
        drop_g = self.mapToGlobal(event.position().toPoint())
        drop_pt = QPointF(drop_g.x(), drop_g.y())

        def _process_files() -> None:
            for lp in local_paths:
                if relay.store.is_relay_file(lp):
                    entry = relay.store.find_by_relay_path(lp)
                    if entry is not None:
                        _ok, msg = relay.store.restore_file(str(entry.get("id", "")))
                        relay.toast_requested.emit(msg)
                else:
                    _ok, msg, _entry = relay.store.add_file(lp)
                    relay.toast_requested.emit(msg)
            relay.refresh()
            if relay.store.count() > 0:
                relay.anchor_below(self.pos(), self.width(), self.height())
                relay.show()
                relay.raise_()

        splash = KaulFileSwallowSplash(orb_center, drop_pt, theme_start=ts, theme_end=te, on_finished=_process_files)
        self._swallow_splash = splash
        splash.start()

    def update_tooltip(self) -> None:
        w = "WATCHING SCREEN" if self._is_watching_cb() else "WATCH PAUSED"
        vc = "ON" if self._is_voice_chat_cb() else "OFF"
        mic = "ON" if self._is_listen_cb() else "MUTED"
        snd = "ON" if self._is_sound_cb() else "OFF"
        tip = (
            f"K.A.U.L. ({w})\n"
            f"Voice Chat: {vc}  |  Mic: {mic}  |  Sound: {snd}\n"
            "• Click: Quick Ask Bar\n"
            "• Double-Click: Open Full HUD\n"
            "• Right-Click: Companion Menu\n"
            "• Drop File: Move into File Relay (max 10)\n"
            "• Drag: Move anywhere"
        )
        self.setToolTip(tip)
        self.reactor.setToolTip(tip)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._click_ripples.append(0.0)
        self.update()
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._last_orb_pos = self.pos()
            self._moved = False
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            prev = getattr(self, "_last_orb_pos", self.pos())
            nxt = event.globalPosition().toPoint() - self._drag_pos
            dx = nxt.x() - prev.x()
            dy = nxt.y() - prev.y()
            self.move(nxt)
            self._last_orb_pos = nxt
            self._moved = True
            self._emit_drag_pixel_trail(dx, dy)
            if getattr(self, "file_relay", None) is not None and self.file_relay.isVisible():
                self.file_relay.anchor_below(self.pos(), self.width(), self.height())
            if getattr(self, "code_review", None) is not None and self.code_review.isVisible():
                self.code_review.anchor_above(self.pos(), self.width())
            if self._on_orb_moved:
                self._on_orb_moved(self.pos())

    def _emit_drag_pixel_trail(self, dx: float = 0.0, dy: float = 0.0) -> None:
        import random as _rnd

        overlay = getattr(self, "_pixel_trail_overlay", None)
        if overlay is None:
            overlay = _OrbPixelTrailOverlay()
            self._pixel_trail_overlay = overlay
        agent_on = bool(getattr(self.reactor, "_agent_on", False))
        code_on = bool(getattr(self, "_code_on", False))
        if code_on:
            c1 = QColor("#4ade80")
            c2 = QColor("#065f46")
        elif agent_on:
            c1 = getattr(self.reactor, "_agent_start", QColor("#ff6b6b"))
            c2 = getattr(self.reactor, "_agent_end", QColor("#8e0000"))
        else:
            c1 = getattr(self.reactor, "_theme_start", QColor("#38bdf8"))
            c2 = getattr(self.reactor, "_theme_end", QColor("#0d47a1"))

        dist = math.hypot(dx, dy)
        if dist < 1.5:
            return
        # Spawn centered behind the orb so the 90px black calligraphy stroke matches Small Orb diameter
        ux, uy = -dx / dist, -dy / dist
        cx = self.x() + 84.0 + ux * 10.0
        cy = self.y() + 50.0 + uy * 10.0
        overlay.spawn(cx + _rnd.uniform(-16, 16), cy + _rnd.uniform(-16, 16), c1, c2)
        overlay.stackUnder(self)
        self.raise_()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._moved:
                self._on_quick_ask()
            self._drag_pos = None

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_open_hud()

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        agent_on = bool(getattr(self.reactor, "_agent_on", False))
        code_on = bool(getattr(self, "_code_on", False))
        if agent_on and not code_on:
            menu.setStyleSheet(
                "QMenu { background-color: #200508; color: #ffe8e2; border: 1.5px solid #ff5c5c; "
                "border-radius: 6px; padding: 4px; }"
                "QMenu::item { padding: 6px 18px; border-radius: 4px; }"
                "QMenu::item:selected { background-color: #6b1218; color: #ffd4c4; }"
                "QMenu::separator { height: 1px; background: rgba(255, 92, 68, 0.38); margin: 4px 8px; }"
            )
        elif code_on:
            menu.setStyleSheet(
                "QMenu { background-color: #051c12; color: #ecfdf5; border: 1.5px solid #4ade80; "
                "border-radius: 6px; padding: 4px; }"
                "QMenu::item { padding: 6px 18px; border-radius: 4px; }"
                "QMenu::item:selected { background-color: #0e5034; color: #bbf7d0; }"
                "QMenu::separator { height: 1px; background: rgba(74, 222, 128, 0.38); margin: 4px 8px; }"
            )
        else:
            menu.setStyleSheet(
                "QMenu { background-color: #061322; color: #dff4ff; border: 1.5px solid #48a8e8; "
                "border-radius: 6px; padding: 4px; }"
                "QMenu::item { padding: 6px 18px; border-radius: 4px; }"
                "QMenu::item:selected { background-color: #143d63; color: #8ee8ff; }"
                "QMenu::separator { height: 1px; background: rgba(72, 168, 232, 0.35); margin: 4px 8px; }"
            )
        act_quick = QAction("Quick Ask  (Ctrl+Shift+J)", menu)
        act_quick.triggered.connect(self._on_quick_ask)
        menu.addAction(act_quick)

        act_hud = QAction("Open Full HUD", menu)
        act_hud.triggered.connect(self._on_open_hud)
        menu.addAction(act_hud)

        if self._window_actions:
            win_menu = menu.addMenu("Open Windows")
            win_menu.setStyleSheet(menu.styleSheet())
            for label, cb in self._window_actions:
                if label == "---":
                    win_menu.addSeparator()
                else:
                    act = QAction(label, win_menu)
                    act.triggered.connect(cb)
                    win_menu.addAction(act)

        menu.addSeparator()

        act_watch = QAction("Always Watch Screen", menu)
        act_watch.setCheckable(True)
        act_watch.setChecked(self._is_watching_cb())
        act_watch.triggered.connect(self._on_toggle_watch)
        menu.addAction(act_watch)

        if self._on_toggle_typing_pet:
            act_pet = QAction("Desktop Typing Pet (Virtual Keyboard)", menu)
            act_pet.setCheckable(True)
            act_pet.setChecked(self._is_typing_pet_cb())
            act_pet.triggered.connect(self._on_toggle_typing_pet)
            menu.addAction(act_pet)

        if self._on_toggle_listen:
            act_listen = QAction("Listen to Me (Microphone)", menu)
            act_listen.setCheckable(True)
            act_listen.setChecked(self._is_listen_cb())
            act_listen.triggered.connect(self._on_toggle_listen)
            menu.addAction(act_listen)

        if self._on_toggle_sound:
            act_sound = QAction("Speak Every Reply (Sound)", menu)
            act_sound.setCheckable(True)
            act_sound.setChecked(self._is_sound_cb())
            act_sound.triggered.connect(self._on_toggle_sound)
            menu.addAction(act_sound)

        menu.addSeparator()

        act_mount = QAction("Mount Workspace Folder...", menu)
        act_mount.triggered.connect(self._on_mount_folder)
        menu.addAction(act_mount)

        act_settings = QAction("Settings...", menu)
        act_settings.triggered.connect(self._on_open_settings)
        menu.addAction(act_settings)

        menu.addSeparator()

        act_quit = QAction("Quit J.A.R.V.I.S.", menu)
        act_quit.triggered.connect(self._on_quit)
        menu.addAction(act_quit)

        menu.exec(global_pos)


class GlobalHotkeyListener:
    """Windows-native global hotkey listener (Ctrl+Shift+J) using Win32 RegisterHotKey."""

    HOTKEY_ID = 0x4A52  # "JR"
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    VK_J = 0x4A
    WM_HOTKEY = 0x0312
    WM_QUIT = 0x0012

    def __init__(self, callback: Callable[[], None]) -> None:
        self._callback = callback
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._stop = threading.Event()

    def start(self) -> None:
        if not sys.platform.startswith("win"):
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="JarvisHotkey", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if sys.platform.startswith("win") and self._thread_id:
            try:
                import ctypes

                ctypes.windll.user32.PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)  # type: ignore[attr-defined]
            except Exception:
                pass

    def _run(self) -> None:
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            self._thread_id = int(kernel32.GetCurrentThreadId())

            if not user32.RegisterHotKey(None, self.HOTKEY_ID, self.MOD_CONTROL | self.MOD_SHIFT, self.VK_J):
                return
            try:
                msg = wintypes.MSG()
                while not self._stop.is_set():
                    res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                    if res <= 0:
                        break
                    if msg.message == self.WM_HOTKEY and msg.wParam == self.HOTKEY_ID:
                        try:
                            self._callback()
                        except Exception:
                            pass
            finally:
                user32.UnregisterHotKey(None, self.HOTKEY_ID)
        except Exception:
            pass
