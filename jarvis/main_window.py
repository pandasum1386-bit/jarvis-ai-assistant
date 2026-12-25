"""Main Iron Man J.A.R.V.I.S. HUD Window and Mini Arc Reactor Orb."""

from __future__ import annotations

import html
import os
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeyEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSystemTrayIcon,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__, __version__
from .ai_client import JarvisAIClient
from .ai_cursor import AICursorOverlay
from .companion import FloatingOrbWindow, GlobalHotkeyListener, QuickAskBar
from .config import JarvisConfig, load_config, save_config
from .gemini_live import GeminiLiveSession
from .hud_widgets import ArcReactorWidget
from .screen_capture import capture_screen, load_image_file
from .screen_watcher import ScreenWatcher
from .settings_dialog import SettingsDialog
from .tools import ToolExecutor, validate_http_url
from .voice import VoiceEngine, listen_once

MAIN_QSS = """
QWidget#rootFrame {
    background-color: rgba(5, 12, 20, 246);
    border: 1.5px solid rgba(0, 229, 255, 0.72);
    border-radius: 16px;
}
QWidget#titleBar {
    background-color: rgba(8, 22, 36, 238);
    border-top-left-radius: 15px;
    border-top-right-radius: 15px;
    border-bottom: 1px solid rgba(0, 229, 255, 0.24);
}
QFrame#sidePanel {
    background-color: rgba(7, 18, 30, 228);
    border: 1px solid rgba(0, 212, 240, 0.26);
    border-radius: 12px;
}
QFrame#card {
    background-color: rgba(11, 27, 43, 198);
    border: 1px solid rgba(0, 200, 230, 0.22);
    border-radius: 10px;
}
QLabel {
    color: #dff7ff;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
}
QLabel#titleText {
    color: #00e5ff;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 3.5px;
}
QLabel#subtle {
    color: #78bfd1;
    font-size: 11px;
}
QLabel#sectionTitle {
    color: #00d8f5;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.8px;
}
QPushButton {
    background-color: rgba(14, 38, 56, 220);
    color: #c8f5ff;
    border: 1px solid rgba(0, 200, 230, 0.36);
    border-radius: 7px;
    padding: 7px 10px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(20, 64, 92, 240);
    border-color: #00e5ff;
    color: #ffffff;
}
QPushButton:disabled {
    color: #4f7887;
    border-color: rgba(40, 82, 98, 0.45);
    background-color: rgba(8, 22, 32, 160);
}
QPushButton#winBtn {
    background-color: transparent;
    border: none;
    color: #96e3f5;
    font-size: 13px;
    padding: 5px 10px;
    border-radius: 6px;
}
QPushButton#winBtn:hover {
    background-color: rgba(0, 229, 255, 40);
    color: #ffffff;
}
QPushButton#closeBtn {
    background-color: transparent;
    border: none;
    color: #96e3f5;
    font-size: 13px;
    padding: 5px 11px;
    border-radius: 6px;
}
QPushButton#closeBtn:hover {
    background-color: #d62839;
    color: #ffffff;
}
QPushButton#sendBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #00d4f5, stop:1 #00a9d6);
    color: #04111b;
    border: none;
    border-radius: 9px;
    padding: 10px 18px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1.2px;
}
QPushButton#sendBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #55f0ff, stop:1 #00d4f5);
}
QPushButton#sendBtn:disabled {
    background-color: #163d4d;
    color: #5b8796;
}
QTextBrowser#chatView {
    background-color: rgba(4, 11, 19, 220);
    border: 1px solid rgba(0, 212, 240, 0.24);
    border-radius: 12px;
    padding: 12px;
    color: #eafbff;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
}
QTextBrowser#toolLog {
    background-color: rgba(3, 10, 17, 210);
    border: 1px solid rgba(0, 180, 210, 0.2);
    border-radius: 8px;
    color: #82e3f5;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 10px;
    padding: 6px;
}
QPlainTextEdit#inputBox {
    background-color: rgba(9, 24, 38, 235);
    color: #f0fdff;
    border: 1.5px solid rgba(0, 200, 230, 0.42);
    border-radius: 10px;
    padding: 9px 11px;
    font-size: 13px;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
}
QPlainTextEdit#inputBox:focus {
    border-color: #00e5ff;
    background-color: rgba(11, 30, 46, 245);
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: rgba(0, 212, 240, 0.35);
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(0, 229, 255, 0.72);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


class ChatInputEdit(QPlainTextEdit):
    """Input box where Enter sends and Shift+Enter inserts a newline."""

    submit_requested = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.submit_requested.emit()
                return
        else:
            super().keyPressEvent(event)


class JarvisMainWindow(QMainWindow):
    """Main J.A.R.V.I.S. personal AI companion & desktop HUD window."""

    # Signals emitted from background worker threads to GUI thread
    status_changed = Signal(str)
    tool_logged = Signal(str, str)
    assistant_replied = Signal(str)
    assistant_failed = Signal(str)
    voice_transcribed = Signal(str)
    voice_failed = Signal(str)
    confirm_requested = Signal(str, str)
    capture_requested = Signal(int)
    live_transcript = Signal(str, str)
    live_closed = Signal()
    hotkey_triggered = Signal()
    watch_snapshot_logged = Signal(str)
    cursor_action = Signal(int, int, str, str)
    password_requested = Signal(str, str)
    tts_finished = Signal()

    def __init__(self, icon_path: Optional[Path] = None) -> None:
        super().__init__()
        self._icon_path = icon_path
        self._quitting = False
        self.config: JarvisConfig = load_config()
        self.voice = VoiceEngine()
        self._voice_chat_active = False
        from .memory import load_chat_history

        self.history: List[Dict[str, str]] = (
            load_chat_history() if self.config.memory_enabled else []
        )
        self._live_session: Optional[GeminiLiveSession] = None
        self._live_screen_on = bool(self.config.live_share_screen)
        self._attached_image_b64: Optional[str] = None
        self._attached_image_desc: str = ""
        self._drag_offset: Optional[QPoint] = None
        self._busy = False
        self._start_time = time.time()

        # Thread synchronization primitives for GUI-thread callbacks
        self._confirm_event = threading.Event()
        self._confirm_answer = False
        self._password_event = threading.Event()
        self._password_answer = ""
        self._capture_event = threading.Event()
        self._capture_result: Tuple[str, str] = ("", "")
        self._capture_error: Optional[str] = None

        self.setWindowTitle(f"{__app_name__} v{__version__}")
        self._app_icon = QIcon(str(icon_path)) if (icon_path and icon_path.exists()) else QIcon()
        if not self._app_icon.isNull():
            self.setWindowIcon(self._app_icon)
        self.resize(1080, 720)
        self.setMinimumSize(820, 560)
        self._apply_window_flags()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # Dedicated large glowing BLUE AI cursor overlay (never hijacks real mouse)
        self.ai_cursor = AICursorOverlay()

        # Always-on low-CPU Smart Screen Watcher
        self.screen_watcher = ScreenWatcher(
            get_interval_sec=lambda: self.config.screen_watch_interval_sec,
            get_mode=lambda: self.config.screen_watch_mode,
            should_extract_ocr=lambda: not self.config.expects_image_vision(),
            on_snapshot=lambda snap: self.watch_snapshot_logged.emit(
                snap.window_info.splitlines()[0] if snap.window_info else f"Frame {snap.width}x{snap.height}"
            ),
        )

        # Floating Arc Reactor Companion Orb + Spotlight Quick Ask Bar
        self.quick_bar = QuickAskBar(
            on_submit=self._send_quick_command,
            on_open_hud=self._restore_from_orb,
            on_toggle_watch=self._toggle_screen_watch,
            on_toggle_live=self._toggle_live_session,
            on_toggle_voice_chat=self._toggle_voice_chat,
            on_toggle_listen=self._toggle_listen,
            on_toggle_sound=self._toggle_sound,
        )
        self.mini_orb = FloatingOrbWindow(
            on_quick_ask=self._toggle_quick_bar,
            on_open_hud=self._restore_from_orb,
            on_toggle_watch=self._toggle_screen_watch,
            on_toggle_live=self._toggle_live_session,
            on_mount_folder=self._choose_workspace,
            on_open_settings=self._open_settings,
            on_quit=self._quit_app,
            is_watching_cb=lambda: self.screen_watcher.is_watching(),
            is_live_cb=lambda: bool(self._live_session and self._live_session.is_running()),
            on_toggle_voice_chat=self._toggle_voice_chat,
            on_toggle_listen=self._toggle_listen,
            on_toggle_sound=self._toggle_sound,
            is_voice_chat_cb=lambda: self._voice_chat_active,
            is_listen_cb=lambda: bool(self.config.listen_enabled),
            is_sound_cb=lambda: bool(self.config.voice_enabled),
        )

        self._build_ui()
        self._setup_system_tray()
        self._connect_signals()
        self._refresh_workspace_card()
        self._refresh_model_badge()

        # Start Always-On Screen Watch if enabled
        if self.config.screen_watch_enabled:
            self.screen_watcher.start()
        self._sync_watch_ui()

        # Start Windows global hotkey (Ctrl+Shift+J)
        self._hotkey = GlobalHotkeyListener(callback=lambda: self.hotkey_triggered.emit())
        self._hotkey.start()

        greeting_name = f" {self.config.user_name}" if self.config.user_name.strip() else ""
        self._append_system_banner(
            f"Online{greeting_name}. Always-on Screen Watch is "
            f"{'ACTIVE' if self.screen_watcher.is_watching() else 'PAUSED'}. "
            "Click ◉ anytime to collapse into a small floating Arc Reactor icon, or press Ctrl+Shift+J from any app."
        )

        # Clock + system telemetry timer
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_telemetry)
        self._clock_timer.start()
        self._update_telemetry()

        self.executor = ToolExecutor(
            get_workspace_dir=lambda: self.config.workspace_dir,
            capture_screen_cb=self._capture_from_worker,
            confirm_cb=self._confirm_from_worker,
            confirm_writes=lambda: self.config.confirm_file_writes,
            confirm_deletes=lambda: self.config.confirm_file_deletes,
            get_config=lambda: self.config,
            on_cursor_action=lambda x, y, lbl, clk: self.cursor_action.emit(x, y, lbl, clk),
            password_cb=self._password_from_worker,
        )

        # Auto-start Ollama server & preload selected model if configured
        self._maybe_autostart_ollama()

    def _maybe_autostart_ollama(self) -> None:
        if not self.config.auto_start_ollama or self.config.provider != "ollama":
            return
        base_url = self.config.base_url
        model_name = self.config.model

        def _worker() -> None:
            from .ollama_manager import ensure_ollama_ready

            ensure_ollama_ready(
                base_url=base_url,
                model_name=model_name,
                on_log=lambda msg: self.tool_logged.emit("ollama", msg),
            )

        threading.Thread(target=_worker, name="JarvisOllamaBoot", daemon=True).start()

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if self.config.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    # ------------------------------------------------------------------
    # UI Layout
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        outer = QWidget()
        outer.setObjectName("rootFrame")
        outer.setStyleSheet(MAIN_QSS)
        self.setCentralWidget(outer)

        root_layout = QVBoxLayout(outer)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Title bar ---
        title_bar = QWidget()
        title_bar.setObjectName("titleBar")
        title_bar.setFixedHeight(44)
        title_bar.installEventFilter(self)
        tb = QHBoxLayout(title_bar)
        tb.setContentsMargins(16, 0, 10, 0)

        dot = QLabel("●")
        dot.setStyleSheet("color: #00e5ff; font-size: 12px;")
        tb.addWidget(dot)

        title = QLabel("J.A.R.V.I.S.")
        title.setObjectName("titleText")
        tb.addWidget(title)

        sub = QLabel(f"STARK HUD // v{__version__}")
        sub.setObjectName("subtle")
        sub.setStyleSheet("color: #4db8cc; font-size: 10px; letter-spacing: 1px; margin-left: 8px;")
        tb.addWidget(sub)

        tb.addStretch()

        self.model_badge = QLabel("")
        self.model_badge.setStyleSheet(
            "background-color: #0c2638; color: #5ce1ff; border: 1px solid #165e75; "
            "border-radius: 10px; padding: 3px 10px; font-size: 10px; font-weight: bold;"
        )
        tb.addWidget(self.model_badge)

        settings_btn = QPushButton("⚙ SETTINGS")
        settings_btn.setObjectName("winBtn")
        settings_btn.clicked.connect(self._open_settings)
        tb.addWidget(settings_btn)

        orb_btn = QPushButton("◉")
        orb_btn.setObjectName("winBtn")
        orb_btn.setToolTip("Collapse to floating Arc Reactor Orb")
        orb_btn.clicked.connect(self._collapse_to_orb)
        tb.addWidget(orb_btn)

        min_btn = QPushButton("─")
        min_btn.setObjectName("winBtn")
        min_btn.clicked.connect(self.showMinimized)
        tb.addWidget(min_btn)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("closeBtn")
        close_btn.clicked.connect(self.close)
        tb.addWidget(close_btn)

        root_layout.addWidget(title_bar)

        # --- Main Body ---
        body = QHBoxLayout()
        body.setContentsMargins(14, 14, 14, 10)
        body.setSpacing(14)

        # Left HUD Sidebar
        side = QFrame()
        side.setObjectName("sidePanel")
        side.setFixedWidth(268)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 12, 12, 12)
        sl.setSpacing(10)

        self.reactor = ArcReactorWidget(size=185, show_label=True)
        sl.addWidget(self.reactor, alignment=Qt.AlignmentFlag.AlignCenter)

        self.telemetry_label = QLabel("TIME --:--:--  |  UP 00:00")
        self.telemetry_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.telemetry_label.setStyleSheet("color: #6bc8db; font-family: Consolas; font-size: 10px;")
        sl.addWidget(self.telemetry_label)

        # Workspace folder card
        ws_card = QFrame()
        ws_card.setObjectName("card")
        wl = QVBoxLayout(ws_card)
        wl.setContentsMargins(10, 8, 10, 8)
        wl.setSpacing(5)
        ws_hdr = QLabel("MOUNTED WORKSPACE")
        ws_hdr.setObjectName("sectionTitle")
        wl.addWidget(ws_hdr)
        self.workspace_label = QLabel("No folder selected")
        self.workspace_label.setWordWrap(True)
        self.workspace_label.setStyleSheet("color: #d9f7ff; font-size: 11px;")
        wl.addWidget(self.workspace_label)
        ws_btn_row = QHBoxLayout()
        mount_btn = QPushButton("MOUNT FOLDER")
        mount_btn.clicked.connect(self._choose_workspace)
        open_ws_btn = QPushButton("OPEN")
        open_ws_btn.setFixedWidth(56)
        open_ws_btn.clicked.connect(self._open_workspace_folder)
        ws_btn_row.addWidget(mount_btn)
        ws_btn_row.addWidget(open_ws_btn)
        wl.addLayout(ws_btn_row)
        sl.addWidget(ws_card)

        # Voice Chat (ANY AI — no Gemini Live needed) & optional Gemini Live card
        live_card = QFrame()
        live_card.setObjectName("card")
        ll = QVBoxLayout(live_card)
        ll.setContentsMargins(10, 8, 10, 8)
        ll.setSpacing(6)
        live_hdr = QLabel("VOICE & LIVE CHAT")
        live_hdr.setObjectName("sectionTitle")
        ll.addWidget(live_hdr)

        voice_row = QHBoxLayout()
        self.voice_chat_btn = QPushButton("VOICE CHAT: OFF")
        self.voice_chat_btn.setToolTip(
            "Hands-free talk with ANY AI (Ollama, DeepSeek, LM Studio, OpenAI, Claude) using JARVIS voice — no Gemini Live needed!"
        )
        self.voice_chat_btn.clicked.connect(self._toggle_voice_chat)
        self.interrupt_btn = QPushButton("STOP TALK")
        self.interrupt_btn.setToolTip("Interrupt JARVIS mid-sentence (works for Neural Voice & Gemini Live)")
        self.interrupt_btn.setEnabled(False)
        self.interrupt_btn.setFixedWidth(82)
        self.interrupt_btn.clicked.connect(self._interrupt_live)
        voice_row.addWidget(self.voice_chat_btn)
        voice_row.addWidget(self.interrupt_btn)
        ll.addLayout(voice_row)

        audio_row = QHBoxLayout()
        self.listen_btn = QPushButton("MIC LISTEN: ON")
        self.listen_btn.setToolTip("Enable / disable JARVIS listening to your microphone")
        self.listen_btn.clicked.connect(self._toggle_listen)
        self.sound_btn = QPushButton("SOUND: OFF")
        self.sound_btn.setToolTip("Speak every reply JARVIS sends out loud (JARVIS neural voice)")
        self.sound_btn.clicked.connect(self._toggle_sound)
        audio_row.addWidget(self.listen_btn)
        audio_row.addWidget(self.sound_btn)
        ll.addLayout(audio_row)

        live_row1 = QHBoxLayout()
        self.live_toggle_btn = QPushButton("GEMINI LIVE")
        self.live_toggle_btn.setToolTip("Optional real-time Gemini Live WebSocket voice session")
        self.live_toggle_btn.setStyleSheet(
            "background-color: #0e3346; color: #00f5a0; border: 1px solid #00c896;"
        )
        self.live_toggle_btn.clicked.connect(self._toggle_live_session)
        self.live_screen_btn = QPushButton("LIVE SCR: OFF")
        self.live_screen_btn.setCheckable(True)
        self.live_screen_btn.setChecked(self._live_screen_on)
        self.live_screen_btn.clicked.connect(self._toggle_live_screen)
        live_row1.addWidget(self.live_toggle_btn)
        live_row1.addWidget(self.live_screen_btn)
        ll.addLayout(live_row1)
        sl.addWidget(live_card)

        # Quick actions card
        qa_card = QFrame()
        qa_card.setObjectName("card")
        ql = QVBoxLayout(qa_card)
        ql.setContentsMargins(10, 8, 10, 8)
        ql.setSpacing(6)
        qa_hdr = QLabel("QUICK SYSTEMS")
        qa_hdr.setObjectName("sectionTitle")
        ql.addWidget(qa_hdr)

        row_agent = QHBoxLayout()
        self.agent_mode_btn = QPushButton("AGENT: OFF")
        self.agent_mode_btn.setToolTip("Autonomous Agent Mode: observes screen, plans steps, and operates PC like a human")
        self.agent_mode_btn.clicked.connect(self._toggle_agent_mode)
        self.scope_btn = QPushButton("SCOPE: FOLDER")
        self.scope_btn.setToolTip("Toggle between Mounted Folder only vs FULL PC Access (Delete always asks!)")
        self.scope_btn.clicked.connect(self._toggle_full_pc_scope)
        row_agent.addWidget(self.agent_mode_btn)
        row_agent.addWidget(self.scope_btn)
        ql.addLayout(row_agent)

        self.watch_btn = QPushButton("SMART WATCH: ON")
        self.watch_btn.setToolTip("Low-CPU Smart Watch tracks active window and captures on demand when you ask")
        self.watch_btn.clicked.connect(self._toggle_screen_watch)
        ql.addWidget(self.watch_btn)

        row_pc = QHBoxLayout()
        self.pc_control_btn = QPushButton("PC CURSOR: OFF")
        self.pc_control_btn.setToolTip("Allow J.A.R.V.I.S. to move cursor, click, type, and use hotkeys")
        self.pc_control_btn.clicked.connect(self._toggle_pc_control)
        test_cur_btn = QPushButton("TEST FX")
        test_cur_btn.setFixedWidth(68)
        test_cur_btn.setToolTip("Preview the blue AI cursor glide, click ripple, and live typing animation")
        test_cur_btn.clicked.connect(self._demo_blue_cursor)
        row_pc.addWidget(self.pc_control_btn)
        row_pc.addWidget(test_cur_btn)
        ql.addLayout(row_pc)

        row1 = QHBoxLayout()
        self.scan_btn = QPushButton("SCAN SCREEN")
        self.scan_btn.clicked.connect(self._scan_screen_now)
        attach_btn = QPushButton("IMAGE")
        attach_btn.setFixedWidth(68)
        attach_btn.clicked.connect(self._attach_image_file)
        row1.addWidget(self.scan_btn)
        row1.addWidget(attach_btn)
        ql.addLayout(row1)

        row2 = QHBoxLayout()
        web_btn = QPushButton("OPEN WEB")
        web_btn.clicked.connect(self._quick_open_web)
        clear_btn = QPushButton("CLEAR")
        clear_btn.setFixedWidth(68)
        clear_btn.clicked.connect(self._clear_chat)
        row2.addWidget(web_btn)
        row2.addWidget(clear_btn)
        ql.addLayout(row2)

        sl.addWidget(qa_card)

        # Tool log
        log_hdr = QLabel("ACTIVITY LOG")
        log_hdr.setObjectName("sectionTitle")
        sl.addWidget(log_hdr)
        self.tool_log = QTextBrowser()
        self.tool_log.setObjectName("toolLog")
        self.tool_log.setMinimumHeight(110)
        sl.addWidget(self.tool_log, stretch=1)

        body.addWidget(side)

        # Right Chat Panel
        right = QVBoxLayout()
        right.setSpacing(8)

        self.chat_view = QTextBrowser()
        self.chat_view.setObjectName("chatView")
        self.chat_view.setOpenExternalLinks(True)
        right.addWidget(self.chat_view, stretch=1)

        # Attachment preview bar (hidden when no image attached)
        self.attach_bar = QFrame()
        self.attach_bar.setObjectName("card")
        self.attach_bar.setVisible(False)
        al = QHBoxLayout(self.attach_bar)
        al.setContentsMargins(8, 6, 8, 6)
        self.attach_thumb = QLabel()
        self.attach_thumb.setFixedSize(96, 54)
        self.attach_thumb.setStyleSheet("border: 1px solid #00c8e6; border-radius: 4px;")
        al.addWidget(self.attach_thumb)
        self.attach_info = QLabel("Screen capture attached")
        self.attach_info.setStyleSheet("color: #ffb800; font-size: 11px;")
        al.addWidget(self.attach_info, stretch=1)
        rm_btn = QPushButton("REMOVE")
        rm_btn.clicked.connect(self._clear_attachment)
        al.addWidget(rm_btn)
        right.addWidget(self.attach_bar)

        # Input row
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_box = ChatInputEdit()
        self.input_box.setObjectName("inputBox")
        self.input_box.setFixedHeight(68)
        self.input_box.setPlaceholderText(
            "Ask J.A.R.V.I.S. anything... (Enter to send, Shift+Enter for new line)"
        )
        self.input_box.submit_requested.connect(self._send_message)
        input_row.addWidget(self.input_box, stretch=1)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(6)
        self.mic_btn = QPushButton("MIC")
        self.mic_btn.setToolTip("Speak a command (requires SpeechRecognition + PyAudio)")
        self.mic_btn.setFixedWidth(88)
        self.mic_btn.clicked.connect(self._voice_listen)
        self.send_btn = QPushButton("SEND")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.setFixedWidth(88)
        self.send_btn.clicked.connect(self._send_message)
        btn_col.addWidget(self.mic_btn)
        btn_col.addWidget(self.send_btn)
        input_row.addLayout(btn_col)

        right.addLayout(input_row)
        body.addLayout(right, stretch=1)
        root_layout.addLayout(body, stretch=1)

        # Subtle bottom resize grip
        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(14, 0, 6, 4)
        self.status_footer = QLabel("READY // Enter a command or click SCAN SCREEN")
        self.status_footer.setStyleSheet("color: #4f9cb0; font-size: 10px; font-family: Consolas;")
        grip_row.addWidget(self.status_footer)
        grip_row.addStretch()
        grip_row.addWidget(QSizeGrip(self))
        root_layout.addLayout(grip_row)

    def _connect_signals(self) -> None:
        self.status_changed.connect(self._set_status)
        self.tool_logged.connect(self._append_tool_log)
        self.assistant_replied.connect(self._on_assistant_reply)
        self.assistant_failed.connect(self._on_assistant_error)
        self.voice_transcribed.connect(self._on_voice_text)
        self.voice_failed.connect(self._on_voice_error)
        self.confirm_requested.connect(self._show_confirm_dialog)
        self.capture_requested.connect(self._perform_gui_capture)
        self.live_transcript.connect(self._on_live_transcript)
        self.live_closed.connect(self._on_live_closed)
        self.hotkey_triggered.connect(self._on_hotkey_pressed)
        self.watch_snapshot_logged.connect(self._on_watch_snapshot)
        self.cursor_action.connect(lambda x, y, lbl, clk: self.ai_cursor.show_action(x, y, lbl, clk))
        self.tts_finished.connect(self._on_tts_finished)

    def _setup_system_tray(self) -> None:
        self.tray_icon: Optional[QSystemTrayIcon] = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self._app_icon if not self._app_icon.isNull() else self.windowIcon(), self)
        tray.setToolTip("J.A.R.V.I.S. Personal AI Companion")

        menu = QMenu(self)
        act_quick = QAction("Quick Ask  (Ctrl+Shift+J)", menu)
        act_quick.triggered.connect(self._on_hotkey_pressed)
        menu.addAction(act_quick)

        act_orb = QAction("Show Floating Orb", menu)
        act_orb.triggered.connect(self._collapse_to_orb)
        menu.addAction(act_orb)

        act_hud = QAction("Open Full HUD", menu)
        act_hud.triggered.connect(self._restore_from_orb)
        menu.addAction(act_hud)

        menu.addSeparator()

        self._tray_watch_action = QAction("Always Watch Screen", menu)
        self._tray_watch_action.setCheckable(True)
        self._tray_watch_action.setChecked(self.config.screen_watch_enabled)
        self._tray_watch_action.triggered.connect(self._toggle_screen_watch)
        menu.addAction(self._tray_watch_action)

        act_settings = QAction("Settings...", menu)
        act_settings.triggered.connect(self._open_settings)
        menu.addAction(act_settings)

        menu.addSeparator()

        act_quit = QAction("Quit J.A.R.V.I.S.", menu)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)

        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self.tray_icon = tray

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._restore_from_orb()
        elif reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_quick_bar()

    def _on_hotkey_pressed(self) -> None:
        if not self.isVisible() and not self.mini_orb.isVisible():
            self.mini_orb.show()
        anchor = self.mini_orb.pos() if self.mini_orb.isVisible() else None
        self.quick_bar.show_near(anchor)

    def _toggle_quick_bar(self) -> None:
        if self.quick_bar.isVisible():
            self.quick_bar.hide()
        else:
            anchor = self.mini_orb.pos() if self.mini_orb.isVisible() else None
            self.quick_bar.show_near(anchor)

    def _toggle_screen_watch(self) -> None:
        if self.screen_watcher.is_watching():
            self.screen_watcher.pause()
            self.config.screen_watch_enabled = False
            self._append_tool_log("screen_watch", "Paused screen watching")
        else:
            self.config.screen_watch_enabled = True
            if self.config.screen_watch_mode == "off":
                self.config.screen_watch_mode = "smart"
            self.screen_watcher.start()
            self._append_tool_log("screen_watch", f"Watch ACTIVE ({self.config.screen_watch_mode} low-CPU mode)")
        save_config(self.config)
        self._sync_watch_ui()

    def _toggle_agent_mode(self) -> None:
        self.config.agent_mode = not self.config.agent_mode
        if self.config.agent_mode and not self.config.allow_pc_control:
            self.config.allow_pc_control = True
        save_config(self.config)
        state = "ON" if self.config.agent_mode else "OFF"
        self._append_tool_log("agent_mode", f"Autonomous Agent Mode set to {state}")
        self._sync_watch_ui()

    def _toggle_full_pc_scope(self) -> None:
        if not self.config.full_pc_access:
            ans = QMessageBox.question(
                self,
                "Enable Full PC Access?",
                "Allow J.A.R.V.I.S. to find, read, create, edit, and move files anywhere on your PC?\n\n"
                "Hard safety locks remain ON:\n"
                "• Deleting ANY file ALWAYS asks confirmation.\n"
                "• Sending ANY file/message to a human or bot ALWAYS requires your Security Password.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
            self.config.full_pc_access = True
        else:
            self.config.full_pc_access = False
        save_config(self.config)
        self._append_tool_log("scope", "FULL PC ACCESS" if self.config.full_pc_access else "WORKSPACE FOLDER ONLY")
        self._sync_watch_ui()

    def _password_from_worker(self, title: str, message: str) -> str:
        self._password_event.clear()
        self._password_answer = ""
        self.password_requested.emit(title, message)
        self._password_event.wait(timeout=180)
        return self._password_answer

    def _show_password_dialog(self, title: str, message: str) -> None:
        pw, ok = QInputDialog.getText(
            self,
            f"J.A.R.V.I.S. // {title}",
            message,
            QLineEdit.EchoMode.Password,
        )
        self._password_answer = pw if ok else ""
        self._password_event.set()

    def _toggle_pc_control(self) -> None:
        self.config.allow_pc_control = not self.config.allow_pc_control
        save_config(self.config)
        state = "ON" if self.config.allow_pc_control else "OFF"
        self._append_tool_log("pc_control", f"PC cursor & keyboard control set to {state}")
        self._sync_watch_ui()

    def _demo_blue_cursor(self) -> None:
        """Preview the dedicated blue AI cursor glide, click ripples, and live typing pill."""
        from .pc_control import get_screen_size

        sw, sh = get_screen_size()
        cx, cy = int(sw * 0.52), int(sh * 0.42)
        self.cursor_action.emit(cx - 120, cy - 60, "正在移動到測試目標...", "")
        QTimer.singleShot(650, lambda: self.cursor_action.emit(cx, cy, "點擊：Chrome 搜尋欄", "left"))
        QTimer.singleShot(1450, lambda: self.cursor_action.emit(cx, cy, "正在輸入(搜尋欄)：h", "type"))
        QTimer.singleShot(1650, lambda: self.cursor_action.emit(cx, cy, "正在輸入(搜尋欄)：hi", "type"))
        QTimer.singleShot(1900, lambda: self.cursor_action.emit(cx, cy, "正在輸入(搜尋欄)：hi!", "type"))
        QTimer.singleShot(2500, lambda: self.cursor_action.emit(cx + 120, cy + 75, "正在拖曳：移動檔案...", "drag"))
        QTimer.singleShot(3350, lambda: self.cursor_action.emit(cx + 120, cy + 75, "右鍵開啟內容...", "right"))

    def _sync_watch_ui(self) -> None:
        watching = self.screen_watcher.is_watching()
        agent_on = bool(self.config.agent_mode)
        full_pc = bool(self.config.full_pc_access)
        live_on = bool(self._live_session and self._live_session.is_running())
        voice_on = bool(self._voice_chat_active)
        listen_on = bool(self.config.listen_enabled)
        sound_on = bool(self.config.voice_enabled)
        self.reactor.set_watching(watching)
        self.reactor.set_agent_mode(agent_on)
        self.mini_orb.reactor.set_watching(watching)
        self.mini_orb.reactor.set_agent_mode(agent_on)
        self.mini_orb.update_tooltip()
        self.quick_bar.set_status(
            self.reactor.state(),
            watching,
            live_on,
            voice_chat_on=voice_on,
            listen_on=listen_on,
            sound_on=sound_on,
        )
        if getattr(self, "voice_chat_btn", None) is not None:
            self.voice_chat_btn.setText("VOICE CHAT: ON" if voice_on else "VOICE CHAT: OFF")
            self.voice_chat_btn.setStyleSheet(
                "background-color: rgba(6, 48, 38, 235); color: #00f5a0; border: 1px solid rgba(0, 245, 160, 0.85);"
                if voice_on
                else ""
            )
        if getattr(self, "listen_btn", None) is not None:
            self.listen_btn.setText("MIC LISTEN: ON" if listen_on else "MIC LISTEN: OFF")
            self.listen_btn.setStyleSheet(
                "background-color: rgba(6, 36, 48, 225); color: #00e5ff; border: 1px solid rgba(0, 229, 255, 0.7);"
                if listen_on
                else "background-color: rgba(48, 16, 24, 225); color: #ff8599; border: 1px solid rgba(255, 77, 109, 0.55);"
            )
        if getattr(self, "sound_btn", None) is not None:
            self.sound_btn.setText("SOUND: ON" if sound_on else "SOUND: OFF")
            self.sound_btn.setStyleSheet(
                "background-color: rgba(6, 48, 38, 235); color: #00f5a0; border: 1px solid rgba(0, 245, 160, 0.78);"
                if sound_on
                else ""
            )
        if getattr(self, "mic_btn", None) is not None:
            self.mic_btn.setEnabled(listen_on and not self._busy)
        mode_lbl = self.config.screen_watch_mode.upper()
        self.watch_btn.setText(f"{mode_lbl} WATCH: ON" if watching else "WATCH: OFF")
        self.watch_btn.setStyleSheet(
            "background-color: rgba(48, 36, 8, 220); color: #ffd147; border: 1px solid rgba(255, 190, 26, 0.72);"
            if watching
            else ""
        )
        if getattr(self, "agent_mode_btn", None) is not None:
            self.agent_mode_btn.setText("AGENT: ON" if agent_on else "AGENT: OFF")
            self.agent_mode_btn.setStyleSheet(
                "background-color: rgba(6, 48, 38, 235); color: #00f5a0; border: 1px solid rgba(0, 245, 160, 0.85);"
                if agent_on
                else ""
            )
        if getattr(self, "scope_btn", None) is not None:
            self.scope_btn.setText("SCOPE: FULL PC" if full_pc else "SCOPE: FOLDER")
            self.scope_btn.setStyleSheet(
                "background-color: rgba(54, 28, 8, 235); color: #ffab40; border: 1px solid rgba(255, 171, 64, 0.82);"
                if full_pc
                else ""
            )
        if getattr(self, "pc_control_btn", None) is not None:
            pc_on = bool(self.config.allow_pc_control)
            self.pc_control_btn.setText("PC CURSOR: ON" if pc_on else "PC CURSOR: OFF")
            self.pc_control_btn.setStyleSheet(
                "background-color: rgba(8, 46, 36, 220); color: #00f5a0; border: 1px solid rgba(0, 245, 160, 0.72);"
                if pc_on
                else ""
            )
        if getattr(self, "_tray_watch_action", None) is not None:
            self._tray_watch_action.setChecked(watching)

    def _on_watch_snapshot(self, label: str) -> None:
        if not self._busy:
            self.status_footer.setText(f"WATCHING // {label[:70]}")

    # ------------------------------------------------------------------
    # Frameless dragging
    # ------------------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if event.button() == Qt.MouseButton.LeftButton:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return False
        elif event.type() == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
            if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
                self.move(event.globalPosition().toPoint() - self._drag_offset)
                return False
        elif event.type() == QEvent.Type.MouseButtonRelease:
            self._drag_offset = None
        return super().eventFilter(obj, event)

    def _collapse_to_orb(self) -> None:
        self.hide()
        self.mini_orb.reactor.set_state(self.reactor.state())
        self.mini_orb.reactor.set_watching(self.screen_watcher.is_watching())
        self.mini_orb.show()
        self.mini_orb.raise_()

    def _restore_from_orb(self) -> None:
        self.quick_bar.hide()
        self.mini_orb.hide()
        self.setWindowOpacity(0.0)
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(220)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.start()

    def _quit_app(self) -> None:
        self._quitting = True
        self.close()
        QApplication.quit()

    # ------------------------------------------------------------------
    # Telemetry & Badges
    # ------------------------------------------------------------------
    def _update_telemetry(self) -> None:
        now = datetime.now().strftime("%H:%M:%S")
        elapsed = int(time.time() - self._start_time)
        mins, secs = divmod(elapsed, 60)
        hrs, mins = divmod(mins, 60)
        up = f"{hrs:02d}:{mins:02d}:{secs:02d}" if hrs else f"{mins:02d}:{secs:02d}"
        extra = ""
        try:
            import psutil  # type: ignore

            extra = f" | CPU {psutil.cpu_percent(interval=None):.0f}%"
        except Exception:
            pass
        self.telemetry_label.setText(f"{now} | UP {up}{extra}")

    def _set_status(self, state: str) -> None:
        self.reactor.set_state(state)
        self.mini_orb.reactor.set_state(state)
        self.quick_bar.set_status(
            state,
            self.screen_watcher.is_watching(),
            bool(self._live_session and self._live_session.is_running()),
            voice_chat_on=self._voice_chat_active,
            listen_on=bool(self.config.listen_enabled),
            sound_on=bool(self.config.voice_enabled),
        )
        self.status_footer.setText(f"SYSTEM STATE // {state}")

    def _refresh_model_badge(self) -> None:
        if self._live_session and self._live_session.is_running():
            self.model_badge.setText(f"LIVE • {self.config.gemini_voice.upper()} • CONNECTED")
            return
        if self.config.is_local_provider():
            key_state = "LOCAL"
        else:
            key_state = "KEY OK" if self.config.api_key else "NO KEY"
        mode_tag = "LIVE READY" if self.config.mode == "live" else self.config.provider.upper()
        self.model_badge.setText(f"{mode_tag} • {self.config.model} • {key_state}")

    def _refresh_workspace_card(self) -> None:
        ws = self.config.workspace_dir
        if not ws:
            self.workspace_label.setText("No folder selected.\nClick MOUNT FOLDER to give JARVIS access.")
            return
        p = Path(ws)
        if not p.exists():
            self.workspace_label.setText(f"Missing folder:\n{ws}")
            return
        try:
            count = sum(1 for _ in p.iterdir())
            self.workspace_label.setText(f"{p.name}\n{ws}\n({count} top-level items)")
        except OSError:
            self.workspace_label.setText(ws)

    # ------------------------------------------------------------------
    # Chat rendering
    # ------------------------------------------------------------------
    def _append_chat(self, sender: str, text: str, color: str, bg: str, align: str = "left") -> None:
        escaped = html.escape(text).replace("\n", "<br>")
        block = (
            f'<div style="margin:8px 0; text-align:{align};">'
            f'<div style="font-size:10px; font-weight:bold; color:{color}; letter-spacing:1px; margin-bottom:2px;">'
            f'{html.escape(sender)}</div>'
            f'<div style="display:inline-block; background-color:{bg}; border:1px solid {color}; '
            f'border-radius:8px; padding:8px 12px; color:#e6fbff; text-align:left;">'
            f'{escaped}</div></div>'
        )
        self.chat_view.append(block)
        sb = self.chat_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _append_system_banner(self, text: str) -> None:
        escaped = html.escape(text)
        self.chat_view.append(
            f'<div style="margin:6px 0; padding:8px 12px; border-left:3px solid #00e5ff; '
            f'background-color:rgba(0,180,210,0.08); color:#8de4f5; font-size:12px;">'
            f'<b>J.A.R.V.I.S. //</b> {escaped}</div>'
        )

    def _append_tool_log(self, tool_name: str, summary: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        safe_sum = html.escape(summary.replace("\n", " "))
        self.tool_log.append(
            f'<span style="color:#4b9fb5;">[{ts}]</span> '
            f'<span style="color:#00f5a0;"><b>{html.escape(tool_name)}</b></span>: {safe_sum}'
        )
        if self.config.memory_enabled:
            from .memory import record_action

            record_action(self.config, tool_name, summary)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _open_settings(self) -> None:
        was_hud_visible = self.isVisible()
        dlg = SettingsDialog(self.config, parent=self if was_hud_visible else None, icon_path=self._icon_path)
        if dlg.exec():
            self.config = dlg.result_config()
            save_config(self.config)
            from .windows_integration import set_startup_enabled

            ok_startup, msg_startup = set_startup_enabled(self.config.launch_at_startup)
            if ok_startup:
                self._append_tool_log("startup", msg_startup)
            self._apply_window_flags()
            if was_hud_visible:
                self.show()
            if self.config.screen_watch_enabled:
                self.screen_watcher.start()
            else:
                self.screen_watcher.pause()
            self._sync_watch_ui()
            self._refresh_workspace_card()
            self._refresh_model_badge()
            self._maybe_autostart_ollama()
            self._append_system_banner(
                f"Configuration updated: {self.config.provider} / {self.config.model}."
            )

    def _choose_workspace(self) -> None:
        start = self.config.workspace_dir or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Select Folder for J.A.R.V.I.S.", start)
        if folder:
            self.config.workspace_dir = os.path.abspath(folder)
            self.config.add_recent_folder(self.config.workspace_dir)
            save_config(self.config)
            self._refresh_workspace_card()
            self._append_tool_log("mount_folder", self.config.workspace_dir)
            self._append_system_banner(f"Workspace mounted: {self.config.workspace_dir}")

    def _open_workspace_folder(self) -> None:
        if not self.config.workspace_dir:
            self._choose_workspace()
            return
        from .tools import open_path_with_os

        try:
            open_path_with_os(Path(self.config.workspace_dir))
        except Exception as exc:
            QMessageBox.warning(self, "Cannot Open Folder", str(exc))

    def _quick_open_web(self) -> None:
        url, ok = QInputDialog.getText(
            self, "Open Website", "Enter URL or website (e.g. youtube.com):"
        )
        if not ok or not url.strip():
            return
        try:
            safe_url = validate_http_url(url.strip())
            webbrowser.open(safe_url, new=2)
            self._append_tool_log("open_website", safe_url)
        except Exception as exc:
            QMessageBox.warning(self, "Invalid URL", str(exc))

    def _capture_screen_sync(self, monitor_index: int = 1) -> Tuple[str, str, bytes]:
        was_visible = self.isVisible()
        if self.config.hide_on_capture and was_visible:
            self.hide()
            QApplication.processEvents()
            time.sleep(0.28)
        try:
            cap = capture_screen(monitor_index=monitor_index)
            return cap.base64_jpeg, cap.summary(), cap.jpeg_bytes
        finally:
            if self.config.hide_on_capture and was_visible:
                self.show()
                QApplication.processEvents()

    def _scan_screen_now(self) -> None:
        self._set_status("SCANNING")
        try:
            b64, summary, jpeg_bytes = self._capture_screen_sync(1)
            self._set_attachment(b64, summary, jpeg_bytes)
            self._append_tool_log("capture_screen", summary)
            self._set_status("NOMINAL")
        except Exception as exc:
            self._set_status("ERROR")
            QMessageBox.warning(self, "Screen Scan Failed", str(exc))
            self._set_status("NOMINAL")

    def _attach_image_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image",
            self.config.workspace_dir or str(Path.home()),
            "Images (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not path:
            return
        try:
            cap = load_image_file(path)
            self._set_attachment(cap.base64_jpeg, f"Image: {Path(path).name}", cap.jpeg_bytes)
            self._append_tool_log("attach_image", path)
        except Exception as exc:
            QMessageBox.warning(self, "Image Load Failed", str(exc))

    def _set_attachment(self, b64: str, summary: str, jpeg_bytes: bytes) -> None:
        self._attached_image_b64 = b64
        self._attached_image_desc = summary
        pix = QPixmap()
        pix.loadFromData(jpeg_bytes, "JPEG")
        self.attach_thumb.setPixmap(
            pix.scaled(
                self.attach_thumb.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.attach_info.setText(f"ATTACHED: {summary}")
        self.attach_bar.setVisible(True)

    def _clear_attachment(self) -> None:
        self._attached_image_b64 = None
        self._attached_image_desc = ""
        self.attach_bar.setVisible(False)

    def _clear_chat(self) -> None:
        from .memory import clear_action_journal, clear_chat_history_file, clear_task_memory

        self.history.clear()
        clear_chat_history_file()
        clear_task_memory(self.config)
        clear_action_journal(self.config)
        self.chat_view.clear()
        self._clear_attachment()
        self._append_system_banner("Conversation, task memory, and recent action journal cleared.")

    def _toggle_listen(self) -> None:
        self.config.listen_enabled = not self.config.listen_enabled
        if not self.config.listen_enabled:
            self._voice_chat_active = False
            if self._live_session and self._live_session.is_running():
                self._live_session.stop()
            if not self._busy and not self.voice.is_speaking():
                self._set_status("NOMINAL")
            self._append_tool_log("mic_listen", "Microphone listening DISABLED (muted)")
        else:
            self._append_tool_log("mic_listen", "Microphone listening ENABLED")
        save_config(self.config)
        self._sync_watch_ui()

    def _toggle_sound(self) -> None:
        self.config.voice_enabled = not self.config.voice_enabled
        if not self.config.voice_enabled:
            self.voice.stop()
            self._append_tool_log("sound", "Speak Every Reply DISABLED (silent mode)")
        else:
            self._append_tool_log(
                "sound",
                f"Speak Every Reply ENABLED (voice: {self.config.jarvis_voice})",
            )
        save_config(self.config)
        self._sync_watch_ui()

    def _toggle_voice_chat(self) -> None:
        if self._voice_chat_active:
            self._voice_chat_active = False
            self.voice.stop()
            self.interrupt_btn.setEnabled(bool(self._live_session and self._live_session.is_running()))
            self._set_status("NOMINAL")
            self._append_tool_log("voice_chat", "Hands-free Voice Chat stopped")
            self._sync_watch_ui()
            return

        # Re-enable mic listen & speak replies when user explicitly starts Voice Chat
        self.config.listen_enabled = True
        self.config.voice_enabled = True
        save_config(self.config)

        # Stop Gemini Live if it's currently active so mic doesn't conflict
        if self._live_session and self._live_session.is_running():
            self._live_session.stop()

        self._voice_chat_active = True
        self._sync_watch_ui()
        self._append_tool_log(
            "voice_chat",
            f"Hands-free Voice Chat ON ({self.config.provider}/{self.config.model}, voice: {self.config.jarvis_voice})",
        )
        self._append_system_banner(
            f"Voice Chat ON — speaking with {self.config.provider} / {self.config.model} "
            f"using JARVIS voice ({self.config.jarvis_voice}). No Gemini Live needed!"
        )
        self._voice_listen()

    def _voice_listen(self) -> None:
        if not self.config.listen_enabled:
            self._append_system_banner("Microphone listening is OFF. Click MIC LISTEN: OFF to enable it.")
            return
        if self._busy or self.voice.is_speaking():
            return
        self._set_status("LISTENING")
        self.mic_btn.setEnabled(False)
        lang = self.config.voice_chat_lang

        def _worker() -> None:
            try:
                text = listen_once(language=lang)
                self.voice_transcribed.emit(text)
            except Exception as exc:
                self.voice_failed.emit(str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_voice_text(self, text: str) -> None:
        self.mic_btn.setEnabled(bool(self.config.listen_enabled) and not self._busy)
        self._set_status("NOMINAL")
        if text:
            self.input_box.setPlainText(text)
            self._send_message()
        elif self._voice_chat_active and self.config.listen_enabled and not self._busy:
            QTimer.singleShot(350, self._voice_listen)

    def _on_voice_error(self, message: str) -> None:
        self.mic_btn.setEnabled(bool(self.config.listen_enabled) and not self._busy)
        self._set_status("NOMINAL")
        if self._voice_chat_active and self.config.listen_enabled and "timeout" in message.lower():
            # Silence timeout during hands-free chat: simply keep listening
            QTimer.singleShot(400, self._voice_listen)
            return
        if self._voice_chat_active and (
            "no module named" in message.lower()
            or "requires speechrecognition" in message.lower()
            or "pyaudio" in message.lower()
        ):
            self._voice_chat_active = False
            self._sync_watch_ui()
        self._append_system_banner(f"Voice input unavailable: {message}")

    def _on_tts_finished(self) -> None:
        live_on = bool(self._live_session and self._live_session.is_running())
        self.interrupt_btn.setEnabled(live_on or self.voice.is_speaking())
        if not self._busy:
            self._set_status("NOMINAL")
        if self._voice_chat_active and self.config.listen_enabled and not self._busy and not live_on:
            QTimer.singleShot(350, self._voice_listen)

    # ------------------------------------------------------------------
    # Thread-safe callbacks for ToolExecutor
    # ------------------------------------------------------------------
    def _confirm_from_worker(self, title: str, message: str) -> bool:
        self._confirm_event.clear()
        self._confirm_answer = False
        self.confirm_requested.emit(title, message)
        self._confirm_event.wait(timeout=120)
        return self._confirm_answer

    def _show_confirm_dialog(self, title: str, message: str) -> None:
        reply = QMessageBox.question(
            self,
            f"J.A.R.V.I.S. // {title}",
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        self._confirm_answer = reply == QMessageBox.StandardButton.Yes
        self._confirm_event.set()

    def _capture_from_worker(self, monitor_index: int) -> Tuple[str, str]:
        self._capture_event.clear()
        self._capture_error = None
        self.capture_requested.emit(monitor_index)
        self._capture_event.wait(timeout=30)
        if self._capture_error:
            raise RuntimeError(self._capture_error)
        return self._capture_result

    def _perform_gui_capture(self, monitor_index: int) -> None:
        try:
            b64, summary, _raw = self._capture_screen_sync(monitor_index)
            self._capture_result = (b64, summary)
        except Exception as exc:
            self._capture_error = str(exc)
        finally:
            self._capture_event.set()

    # ------------------------------------------------------------------
    # Chat send & background AI worker
    # ------------------------------------------------------------------
    def _send_quick_command(self, text: str) -> None:
        """Handle a prompt typed into the floating Quick Ask Bar beside the orb."""
        self._dispatch_user_prompt(text)

    def _send_message(self) -> None:
        text = self.input_box.toPlainText().strip()
        if not text and not self._attached_image_b64:
            return
        if not text and self._attached_image_b64:
            text = "Analyze what is on my screen and help me with it."
        self.input_box.clear()
        self._dispatch_user_prompt(text)

    def _dispatch_user_prompt(self, text: str) -> None:
        if self._busy:
            return
        img_b64 = self._attached_image_b64
        img_desc = self._attached_image_desc
        self._clear_attachment()

        # Low-CPU Smart Watch: only take fresh screenshot / cached OCR right when asking a question
        want_smart_capture = (
            self.screen_watcher.is_watching()
            and self.config.screen_watch_mode in ("smart", "periodic")
            and not img_b64
        )
        display_user = text + (f"\n[Attached: {img_desc}]" if img_b64 else "")
        self._append_chat("YOU", display_user, "#ffb800", "rgba(255,184,0,0.08)", align="right")

        # If Gemini Live session is running, send straight into the live stream!
        if self._live_session and self._live_session.is_running():
            if not img_b64 and want_smart_capture:
                snap = self.screen_watcher.capture_for_query(need_ocr=False)
                if snap and snap.jpeg_b64:
                    img_b64 = snap.jpeg_b64
            if img_b64:
                self._live_session.send_screen_frame(img_b64)
            self._live_session.send_text(text)
            self.history.append({"role": "user", "content": text})
            return

        self._busy = True
        self.send_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self._set_status("THINKING")

        history_snapshot = list(self.history)
        cfg_snapshot = JarvisConfig.from_dict(self.config.to_dict())

        def _worker() -> None:
            try:
                active_img = img_b64
                watch_context = ""
                if want_smart_capture:
                    need_ocr = not cfg_snapshot.expects_image_vision()
                    snap = self.screen_watcher.capture_for_query(need_ocr=need_ocr)
                    watch_context = self.screen_watcher.build_watch_context(include_latest_ocr=need_ocr)
                    if snap and snap.jpeg_b64 and cfg_snapshot.expects_image_vision():
                        active_img = snap.jpeg_b64
                elif self.screen_watcher.is_watching():
                    watch_context = self.screen_watcher.build_watch_context(
                        include_latest_ocr=not cfg_snapshot.expects_image_vision()
                    )

                client = JarvisAIClient(cfg_snapshot)
                reply = client.run_turn(
                    history=history_snapshot,
                    user_text=text,
                    image_b64_jpeg=active_img,
                    executor=self.executor,
                    on_status=lambda s: self.status_changed.emit(s),
                    on_tool_log=lambda n, r: self.tool_logged.emit(n, r),
                    extra_context=watch_context,
                )
                self.history.append({"role": "user", "content": text})
                self.history.append({"role": "assistant", "content": reply})
                self.assistant_replied.emit(reply)
            except Exception as exc:
                self.assistant_failed.emit(str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_assistant_reply(self, reply: str) -> None:
        self._busy = False
        self.send_btn.setEnabled(True)
        self.scan_btn.setEnabled(True)
        self._set_status("NOMINAL")
        self._append_chat("J.A.R.V.I.S.", reply, "#00e5ff", "rgba(0,229,255,0.09)")
        if self.config.memory_enabled:
            from .memory import save_chat_history

            save_chat_history(self.history)
        if self.quick_bar.isVisible() or not self.isVisible():
            self.quick_bar.show_reply(reply)
            if not self.quick_bar.isVisible():
                self.quick_bar.show_near(self.mini_orb.pos() if self.mini_orb.isVisible() else None)
        if self.config.voice_enabled or self._voice_chat_active:
            self._set_status("SPEAKING")
            self.interrupt_btn.setEnabled(True)
            pref_cn = "zh" if ("mandarin" in self.config.preferred_language.lower() or self.config.voice_chat_lang.startswith("zh-")) else "yue"
            self.voice.speak_async(
                reply,
                voice_name=self.config.jarvis_voice,
                engine=self.config.tts_engine,
                auto_lang=self.config.voice_auto_lang,
                cantonese_voice=self.config.jarvis_voice_zh_hk,
                mandarin_voice=self.config.jarvis_voice_zh_cn,
                preferred_chinese=pref_cn,
                on_done=lambda: self.tts_finished.emit(),
            )

    def _on_assistant_error(self, error_msg: str) -> None:
        self._busy = False
        self.send_btn.setEnabled(True)
        self.scan_btn.setEnabled(True)
        self._set_status("ERROR")
        self._append_chat("SYSTEM ALERT", error_msg, "#ff5c5c", "rgba(255,77,77,0.12)")
        if self.quick_bar.isVisible() or not self.isVisible():
            self.quick_bar.show_reply(f"Alert: {error_msg}")
        QTimer.singleShot(2500, lambda: self._set_status("NOMINAL") if not self._busy else None)

    # ------------------------------------------------------------------
    # Gemini Live real-time voice handlers
    # ------------------------------------------------------------------
    def _toggle_live_session(self) -> None:
        if self._live_session and self._live_session.is_running():
            self._live_session.stop()
            self.live_toggle_btn.setText("STOPPING...")
            self.live_toggle_btn.setEnabled(False)
            return

        if not self.config.effective_gemini_key():
            QMessageBox.warning(
                self,
                "Gemini API Key Needed",
                "Gemini Live requires a Gemini API key.\n"
                "Open SETTINGS → API & LOCAL MODELS and paste your Google AI Studio Gemini key.",
            )
            return

        cfg_copy = JarvisConfig.from_dict(self.config.to_dict())
        cfg_copy.live_share_screen = self._live_screen_on or self.screen_watcher.is_watching()
        self._live_session = GeminiLiveSession(
            config=cfg_copy,
            executor=self.executor,
            on_status=lambda s: self.status_changed.emit(s),
            on_transcript=lambda who, txt: self.live_transcript.emit(who, txt),
            on_tool_log=lambda n, r: self.tool_logged.emit(n, r),
            on_error=lambda err: self.assistant_failed.emit(err),
            on_closed=lambda: self.live_closed.emit(),
            capture_screen_cb=self._capture_from_worker,
        )
        self._live_session.start()
        self.live_toggle_btn.setText("STOP LIVE")
        self.live_toggle_btn.setStyleSheet(
            "background-color: #4a1520; color: #ff8599; border: 1px solid #ff4d6d;"
        )
        self.interrupt_btn.setEnabled(True)
        self._sync_watch_ui()
        self._refresh_model_badge()
        self._append_system_banner(
            f"Gemini Live session started (voice: {cfg_copy.gemini_voice}). "
            "Speak naturally or click STOP TALK anytime to interrupt."
        )

    def _interrupt_live(self) -> None:
        if self.voice.is_speaking():
            self.voice.stop()
            self.interrupt_btn.setEnabled(bool(self._live_session and self._live_session.is_running()))
            if not self._busy:
                self._set_status("NOMINAL")
        if self._live_session and self._live_session.is_running():
            self._live_session.interrupt()

    def _toggle_live_screen(self) -> None:
        self._live_screen_on = self.live_screen_btn.isChecked()
        self.live_screen_btn.setText(
            "LIVE SCR: ON" if self._live_screen_on else "LIVE SCR: OFF"
        )
        if self._live_session and self._live_session.is_running():
            self._live_session.set_screen_share(self._live_screen_on)

    def _on_live_transcript(self, speaker: str, text: str) -> None:
        if speaker == "YOU":
            self._append_chat("YOU (LIVE)", text, "#ffb800", "rgba(255,184,0,0.08)", align="right")
            self.history.append({"role": "user", "content": text})
        else:
            self._append_chat("J.A.R.V.I.S. (LIVE)", text, "#00ffca", "rgba(0,255,202,0.09)")
            self.history.append({"role": "assistant", "content": text})
            if self.quick_bar.isVisible():
                self.quick_bar.show_reply(text)

    def _on_live_closed(self) -> None:
        self._live_session = None
        self.live_toggle_btn.setEnabled(True)
        self.live_toggle_btn.setText("GEMINI LIVE")
        self.live_toggle_btn.setStyleSheet(
            "background-color: #0e3346; color: #00f5a0; border: 1px solid #00c896;"
        )
        self.interrupt_btn.setEnabled(self.voice.is_speaking())
        self._set_status("NOMINAL")
        self._sync_watch_ui()
        self._refresh_model_badge()

    def closeEvent(self, event) -> None:
        # Stay alive as small floating Arc Reactor companion orb unless explicitly quitting!
        if not self._quitting and self.config.keep_in_tray_on_close:
            event.ignore()
            self._collapse_to_orb()
            return
        self._voice_chat_active = False
        self.voice.stop()
        self._hotkey.stop()
        self.screen_watcher.stop()
        if self._live_session and self._live_session.is_running():
            self._live_session.stop()
        self.ai_cursor.close()
        self.quick_bar.close()
        self.mini_orb.close()
        if getattr(self, "tray_icon", None) is not None:
            self.tray_icon.hide()
        super().closeEvent(event)
