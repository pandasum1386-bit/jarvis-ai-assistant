"""Always-on Personal Companion UI: Floating Arc Reactor Orb, Quick Ask Bar, and Windows Global Hotkey."""

from __future__ import annotations

import sys
import threading
from typing import Callable, Optional

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QMouseEvent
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

from .hud_widgets import ArcReactorWidget

COMPANION_QSS = """
QFrame#pillFrame {
    background-color: rgba(5, 14, 26, 236);
    border: 1.5px solid #48a8e8;
    border-radius: 10px;
}
QLineEdit#quickInput {
    background-color: rgba(8, 22, 38, 235);
    color: #eefaff;
    border: 1px solid #2f7db5;
    border-radius: 6px;
    padding: 7px 10px;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QLineEdit#quickInput:focus {
    border-color: #7ae2ff;
}
QPushButton {
    background-color: rgba(11, 30, 50, 228);
    color: #c8ebfc;
    border: 1px solid #3580b5;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 10px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: rgba(18, 54, 86, 240);
    border-color: #7ae2ff;
    color: #ffffff;
}
QPushButton#askBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #28a6e8, stop:1 #1676c4);
    color: #ffffff;
    border: 1px solid #75dcff;
}
QPushButton#askBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4dc4ff, stop:1 #228be0);
}
QTextBrowser#replyPopup {
    background-color: rgba(4, 11, 20, 228);
    border: 1px solid #26608c;
    border-radius: 7px;
    color: #e4f7ff;
    font-family: "Segoe UI", sans-serif;
    font-size: 12px;
    padding: 6px 8px;
}
"""


class QuickAskBar(QWidget):
    """Compact always-on-top command pill that pops beside the floating orb (or on Ctrl+Shift+J)."""

    def __init__(
        self,
        on_submit: Callable[[str], None],
        on_open_hud: Callable[[], None],
        on_toggle_watch: Callable[[], None],
        on_toggle_live: Callable[[], None],
        on_toggle_voice_chat: Optional[Callable[[], None]] = None,
        on_toggle_listen: Optional[Callable[[], None]] = None,
        on_toggle_sound: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(None)
        self._on_submit = on_submit
        self._on_open_hud = on_open_hud
        self._on_toggle_watch = on_toggle_watch
        self._on_toggle_live = on_toggle_live
        self._on_toggle_voice_chat = on_toggle_voice_chat or on_toggle_live
        self._on_toggle_listen = on_toggle_listen
        self._on_toggle_sound = on_toggle_sound

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(560)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        frame = QFrame()
        frame.setObjectName("pillFrame")
        frame.setStyleSheet(COMPANION_QSS)
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(10, 8, 10, 8)
        fl.setSpacing(6)

        # Header micro-bar
        hdr = QHBoxLayout()
        hdr.setSpacing(5)
        self.badge = QLabel("● J.A.R.V.I.S.")
        self.badge.setStyleSheet(
            "color: #00e5ff; font-family: Consolas; font-size: 10px; font-weight: bold;"
        )
        hdr.addWidget(self.badge)
        hdr.addStretch()

        self.voice_btn = QPushButton("VOICE")
        self.voice_btn.setFixedHeight(24)
        self.voice_btn.setToolTip("Open / stop hands-free Voice Chat with JARVIS (no Gemini Live needed)")
        self.voice_btn.clicked.connect(self._on_toggle_voice_chat)
        hdr.addWidget(self.voice_btn)

        self.listen_btn = QPushButton("MIC: ON")
        self.listen_btn.setFixedHeight(24)
        self.listen_btn.setToolTip("Enable / disable JARVIS listening to your microphone")
        if self._on_toggle_listen:
            self.listen_btn.clicked.connect(self._on_toggle_listen)
        hdr.addWidget(self.listen_btn)

        self.sound_btn = QPushButton("SND: OFF")
        self.sound_btn.setFixedHeight(24)
        self.sound_btn.setToolTip("Enable / disable JARVIS speaking every reply out loud")
        if self._on_toggle_sound:
            self.sound_btn.clicked.connect(self._on_toggle_sound)
        hdr.addWidget(self.sound_btn)

        self.watch_btn = QPushButton("WATCH")
        self.watch_btn.setFixedHeight(24)
        self.watch_btn.clicked.connect(self._on_toggle_watch)
        hdr.addWidget(self.watch_btn)

        self.live_btn = QPushButton("LIVE")
        self.live_btn.setFixedHeight(24)
        self.live_btn.setToolTip("Optional Gemini Live real-time voice session")
        self.live_btn.clicked.connect(self._on_toggle_live)
        hdr.addWidget(self.live_btn)

        hud_btn = QPushButton("HUD")
        hud_btn.setFixedHeight(24)
        hud_btn.clicked.connect(self._on_open_hud)
        hdr.addWidget(hud_btn)

        hide_btn = QPushButton("✕")
        hide_btn.setFixedSize(26, 24)
        hide_btn.clicked.connect(self.hide)
        hdr.addWidget(hide_btn)
        fl.addLayout(hdr)

        # Command input row
        row = QHBoxLayout()
        row.setSpacing(6)
        self.input_edit = QLineEdit()
        self.input_edit.setObjectName("quickInput")
        self.input_edit.setPlaceholderText("Ask J.A.R.V.I.S. (already watching your screen)...")
        self.input_edit.returnPressed.connect(self._submit)
        row.addWidget(self.input_edit, stretch=1)

        ask_btn = QPushButton("ASK")
        ask_btn.setObjectName("askBtn")
        ask_btn.setFixedWidth(64)
        ask_btn.clicked.connect(self._submit)
        row.addWidget(ask_btn)
        fl.addLayout(row)

        # Compact inline reply popup (shown when JARVIS replies while in orb mode)
        self.reply_view = QTextBrowser()
        self.reply_view.setObjectName("replyPopup")
        self.reply_view.setMaximumHeight(175)
        self.reply_view.setVisible(False)
        fl.addWidget(self.reply_view)

        outer.addWidget(frame)

    def _submit(self) -> None:
        text = self.input_edit.text().strip()
        if not text:
            return
        self.input_edit.clear()
        self.show_reply("Thinking...")
        self._on_submit(text)

    def set_status(
        self,
        state: str,
        watching: bool,
        live_on: bool,
        voice_chat_on: bool = False,
        listen_on: bool = True,
        sound_on: bool = False,
    ) -> None:
        watch_tag = "WATCH" if watching else "IDLE"
        self.badge.setText(f"● {state} • {watch_tag}")
        self.voice_btn.setText("VOICE: ON" if voice_chat_on else "VOICE")
        self.voice_btn.setStyleSheet(
            "color: #00f5a0; border-color: #00f5a0; background-color: #08382c;" if voice_chat_on else ""
        )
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
        self.live_btn.setText("STOP LIVE" if live_on else "LIVE")
        self.live_btn.setStyleSheet(
            "color: #ff8599; border-color: #ff4d6d;" if live_on else ""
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
        self.show()
        self.raise_()
        self.activateWindow()
        self.input_edit.setFocus()


class FloatingOrbWindow(QWidget):
    """Draggable always-on-top Arc Reactor companion orb with Quick Ask + Context Menu."""

    def __init__(
        self,
        on_quick_ask: Callable[[], None],
        on_open_hud: Callable[[], None],
        on_toggle_watch: Callable[[], None],
        on_toggle_live: Callable[[], None],
        on_mount_folder: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_quit: Callable[[], None],
        is_watching_cb: Callable[[], bool],
        is_live_cb: Callable[[], bool],
        on_toggle_voice_chat: Optional[Callable[[], None]] = None,
        on_toggle_listen: Optional[Callable[[], None]] = None,
        on_toggle_sound: Optional[Callable[[], None]] = None,
        is_voice_chat_cb: Optional[Callable[[], bool]] = None,
        is_listen_cb: Optional[Callable[[], bool]] = None,
        is_sound_cb: Optional[Callable[[], bool]] = None,
    ) -> None:
        super().__init__(None)
        self._on_quick_ask = on_quick_ask
        self._on_open_hud = on_open_hud
        self._on_toggle_watch = on_toggle_watch
        self._on_toggle_live = on_toggle_live
        self._on_mount_folder = on_mount_folder
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit
        self._is_watching_cb = is_watching_cb
        self._is_live_cb = is_live_cb
        self._on_toggle_voice_chat = on_toggle_voice_chat
        self._on_toggle_listen = on_toggle_listen
        self._on_toggle_sound = on_toggle_sound
        self._is_voice_chat_cb = is_voice_chat_cb or (lambda: False)
        self._is_listen_cb = is_listen_cb or (lambda: True)
        self._is_sound_cb = is_sound_cb or (lambda: False)

        self._drag_pos: Optional[QPoint] = None
        self._moved = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(84, 84)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.reactor = ArcReactorWidget(self, size=84, show_label=False)
        self.update_tooltip()
        layout.addWidget(self.reactor)

        # Default to bottom-right corner of primary screen
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(geo.right() - 108, geo.bottom() - 120)

    def update_tooltip(self) -> None:
        w = "WATCHING SCREEN" if self._is_watching_cb() else "WATCH PAUSED"
        self.reactor.setToolTip(
            f"J.A.R.V.I.S. ({w})\n"
            "• Click: Quick Ask Bar (Ctrl+Shift+J)\n"
            "• Double-Click: Open Full HUD\n"
            "• Right-Click: Companion Menu\n"
            "• Drag: Move anywhere"
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved = False
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            self._moved = True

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
        menu.setStyleSheet(
            "QMenu { background-color: #081826; color: #dffaff; border: 1px solid #00c8e6; padding: 4px; }"
            "QMenu::item { padding: 6px 18px; }"
            "QMenu::item:selected { background-color: #12425c; color: #00e5ff; }"
        )
        act_quick = QAction("Quick Ask  (Ctrl+Shift+J)", menu)
        act_quick.triggered.connect(self._on_quick_ask)
        menu.addAction(act_quick)

        act_hud = QAction("Open Full HUD", menu)
        act_hud.triggered.connect(self._on_open_hud)
        menu.addAction(act_hud)

        menu.addSeparator()

        act_watch = QAction("Always Watch Screen", menu)
        act_watch.setCheckable(True)
        act_watch.setChecked(self._is_watching_cb())
        act_watch.triggered.connect(self._on_toggle_watch)
        menu.addAction(act_watch)

        if self._on_toggle_voice_chat:
            act_voice = QAction(
                "Stop Voice Chat (JARVIS Voice)" if self._is_voice_chat_cb() else "Start Voice Chat (JARVIS Voice)",
                menu,
            )
            act_voice.triggered.connect(self._on_toggle_voice_chat)
            menu.addAction(act_voice)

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

        act_live = QAction(
            "Stop Gemini Live Voice" if self._is_live_cb() else "Start Gemini Live Voice",
            menu,
        )
        act_live.triggered.connect(self._on_toggle_live)
        menu.addAction(act_live)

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
