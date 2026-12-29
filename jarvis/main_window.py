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
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QKeyEvent, QKeySequence, QMouseEvent, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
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
from .holo_hud import (
    AccountsGridWidget,
    AgentTaskBarWidget,
    BigCoreRingWidget,
    BracketPanel,
    ChamferPanel,
    ClickRippleOverlay,
    CpuCores3DWidget,
    EcgWaveWidget,
    MiniRingGaugeWidget,
    RadarWidget,
    ReactorFrameWidget,
    SegmentedBarWidget,
    StarfieldBackdrop,
    Storage3DBarsWidget,
    SystemTelemetrySampler,
    TimelineStripWidget,
    VoiceWaveWidget,
)
from .screen_capture import capture_screen, load_image_file
from .screen_watcher import ScreenWatcher
from .settings_dialog import SettingsDialog
from .tools import ToolExecutor, validate_http_url
from .typing_pet import GlobalKeyboardPetListener, VirtualKeyboardPetWidget
from .voice import VoiceEngine, listen_once

MAIN_QSS = """
QWidget#rootFrame {
    background-color: rgba(4, 10, 20, 185);
    border: 1.2px solid rgba(56, 189, 248, 0.32);
    border-radius: 18px;
}
QWidget#topBezel {
    background-color: rgba(6, 14, 28, 228);
    border-bottom: 1px solid rgba(255, 255, 255, 0.14);
    border-top-left-radius: 16px;
    border-top-right-radius: 16px;
}
QFrame#clockCard {
    background-color: transparent;
    border: none;
}
QFrame#statusPill {
    background-color: rgba(8, 18, 34, 228);
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 14px;
}
QFrame#promptBar {
    background-color: rgba(8, 18, 34, 232);
    border: 1.4px solid rgba(10, 132, 255, 0.62);
    border-radius: 16px;
}
QFrame#chatOverlay {
    background-color: rgba(6, 14, 26, 235);
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 16px;
}
QFrame#card {
    background-color: rgba(8, 18, 34, 225);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 14px;
}
QLabel {
    color: #f4f8ff;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}
QLabel#titleText {
    color: #ffffff;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 2.0px;
}
QLabel#clockTime {
    color: #ffffff;
    font-size: 28px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#clockDate {
    color: #b8d8ff;
    font-size: 10px;
    letter-spacing: 0.6px;
}
QLabel#subtle {
    color: #b0cde8;
    font-size: 10px;
}
QLabel#sectionTitle {
    color: #8fd0ff;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1.2px;
}
QPushButton {
    background-color: rgba(16, 36, 66, 200);
    color: #f4f8ff;
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 13px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 600;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}
QPushButton:hover {
    background-color: rgba(10, 132, 255, 195);
    border-color: #8fd0ff;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #0a84ff;
    border-color: #ffffff;
}
QPushButton:disabled {
    color: #6b8fa3;
    border-color: rgba(40, 72, 96, 0.45);
    background-color: rgba(7, 17, 28, 140);
}
QPushButton#pillBtn {
    background-color: rgba(14, 34, 62, 205);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 14px;
    padding: 5px 13px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#pillBtn:hover {
    background-color: rgba(10, 132, 255, 205);
    border-color: #9ed4ff;
}
QPushButton#dockBtn {
    background-color: rgba(14, 34, 62, 205);
    color: #ffffff;
    border: 1.2px solid rgba(255, 255, 255, 0.22);
    border-radius: 17px;
    min-width: 34px;
    min-height: 34px;
    font-size: 12px;
    font-weight: 700;
    padding: 0px;
}
QPushButton#dockBtn:hover {
    background-color: #0a84ff;
    border-color: #c2e5ff;
    color: #ffffff;
}
QPushButton#dockBtn:pressed {
    background-color: #0066cc;
    border-color: #ffffff;
}
QPushButton#winBtn {
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 14px;
    color: #f4f8ff;
    min-width: 28px;
    min-height: 28px;
    padding: 0px;
}
QPushButton#winBtn:hover {
    background-color: rgba(72, 168, 232, 55);
    color: #ffffff;
}
QPushButton#closeBtn {
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 14px;
    color: #f4f8ff;
    min-width: 28px;
    min-height: 28px;
    padding: 0px;
}
QPushButton#closeBtn:hover {
    background-color: #e03131;
    border-color: #ff8787;
    color: #ffffff;
}
QPushButton#sendBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #0d47a1);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 14px;
    padding: 8px 18px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}
QPushButton#sendBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5ecbff, stop:1 #1565c0);
    border-color: #ffffff;
}
QPushButton#sendBtn:pressed {
    background-color: #0d47a1;
}
QPushButton#sendBtn:disabled {
    background-color: rgba(18, 34, 56, 175);
    color: #6b88a8;
    border-color: rgba(255, 255, 255, 0.10);
}
QTextBrowser#chatView {
    background-color: rgba(5, 12, 24, 232);
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 14px;
    padding: 12px 14px;
    color: #f4f8ff;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    selection-background-color: rgba(10, 132, 255, 0.38);
}
QTextBrowser#toolLog {
    background-color: rgba(4, 10, 20, 224);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 12px;
    color: #c8e3ff;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 10px;
    padding: 6px 8px;
}
QPlainTextEdit#inputBox {
    background-color: rgba(10, 22, 42, 225);
    color: #ffffff;
    border: 1.4px solid rgba(255, 255, 255, 0.22);
    border-radius: 14px;
    padding: 8px 14px;
    font-size: 13px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}
QPlainTextEdit#inputBox:focus {
    border: 1.6px solid #38bdf8;
    background-color: rgba(12, 28, 54, 238);
}
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 4px 2px;
}
QScrollBar::handle:vertical {
    background: rgba(56, 189, 248, 0.45);
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(56, 189, 248, 0.85);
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
    hotkey_triggered = Signal()
    watch_snapshot_logged = Signal(str)
    cursor_action = Signal(int, int, str, str)
    password_requested = Signal(str, str)
    tts_finished = Signal()
    task_plan_updated = Signal(str, object)
    mic_level_changed = Signal(float)
    web_results_ready = Signal(object)
    telemetry_updated = Signal(str)
    schedule_triggered = Signal(str, str)
    thinking_updated = Signal(str)
    thought_ready = Signal(str, str)

    def __init__(self, icon_path: Optional[Path] = None) -> None:
        super().__init__()
        self._icon_path = icon_path
        self._quitting = False
        self.config: JarvisConfig = load_config()
        self.voice = VoiceEngine()
        self._live_chat_active = False
        self._live_chat_stop = threading.Event()
        self._finish_speech_event = threading.Event()
        self._tts_done_event = threading.Event()
        self._tts_done_event.set()
        from .memory import load_chat_history

        self.history: List[Dict[str, str]] = (
            load_chat_history() if self.config.memory_enabled else []
        )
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

        # Floating J.A.R.V.I.S. Companion Orb + Spotlight Quick Ask Bar
        self.quick_bar = QuickAskBar(
            on_submit=self._send_quick_command,
            on_open_hud=self._restore_from_orb,
            on_toggle_watch=self._toggle_screen_watch,
            on_toggle_listen=self._toggle_listen,
            on_toggle_sound=self._toggle_sound,
            on_stop_and_listen=self._cancel_current_operation,
            on_done_speaking=self._finish_speaking_now,
            is_agent_mode_cb=lambda: bool(self.config.agent_mode),
            window_actions=self._get_window_actions(),
            on_file_dropped=self._on_quick_bar_file_dropped,
        )
        self.typing_pet = VirtualKeyboardPetWidget()
        self._key_pet_listener = GlobalKeyboardPetListener(self)
        self._key_pet_listener.key_pressed.connect(self.typing_pet.on_key_pressed)

        self.mini_orb = FloatingOrbWindow(
            on_quick_ask=self._toggle_quick_bar,
            on_open_hud=self._restore_from_orb,
            on_toggle_watch=self._toggle_screen_watch,
            on_mount_folder=self._choose_workspace,
            on_open_settings=self._open_settings,
            on_quit=self._quit_app,
            is_watching_cb=lambda: self.screen_watcher.is_watching(),
            on_toggle_listen=self._toggle_listen,
            on_toggle_sound=self._toggle_sound,
            is_listen_cb=lambda: bool(self.config.listen_enabled),
            is_sound_cb=lambda: bool(self.config.voice_enabled),
            on_toggle_typing_pet=self._toggle_typing_pet,
            is_typing_pet_cb=lambda: bool(getattr(self.config, "typing_pet_enabled", False)),
            on_orb_moved=lambda pos: self.typing_pet.anchor_below(pos) if self.typing_pet.isVisible() else None,
            on_stop_and_listen=self._cancel_current_operation,
            on_done_speaking=self._finish_speaking_now,
            on_toggle_agent=self._cycle_mode,
            is_agent_cb=lambda: bool(self.config.agent_mode),
            on_open_code_launcher=self._open_code_app_launcher,
            on_toggle_code_window=self._toggle_code_window,
            is_code_cb=lambda: bool(getattr(self.config, "code_mode", False)),
            window_actions=self._get_window_actions(),
        )

        self._code_review_busy = False
        self._code_review_last_ts = 0.0
        self._code_poll_timer = QTimer(self)
        self._code_poll_timer.setInterval(3000)
        self._code_poll_timer.timeout.connect(self._poll_code_app_visibility)
        self._code_poll_timer.start()

        from .thought_bubble import KaulThoughtBubble, THOUGHT_INTERVAL_MS

        self._thought_bubble = KaulThoughtBubble()
        self._thought_busy = False
        self._thought_timer = QTimer(self)
        self._thought_timer.setInterval(THOUGHT_INTERVAL_MS)
        self._thought_timer.timeout.connect(self._trigger_periodic_thought)
        self._thought_timer.start()
        self.thought_ready.connect(self._on_thought_ready)

        self._build_ui()
        self._setup_system_tray()
        self._connect_signals()
        self._refresh_workspace_card()
        self._refresh_model_badge()

        # Start Always-On Screen Watch if enabled
        if self.config.screen_watch_enabled:
            self.screen_watcher.start()
        self._apply_typing_pet_state()
        self._sync_watch_ui()

        # Ctrl+Shift+J Quick Ask typing window disabled per user request
        self._hotkey = None

        greeting_name = f" {self.config.user_name}" if self.config.user_name.strip() else ""
        self._append_system_banner(
            f"Online{greeting_name}. Always-on Screen Watch is "
            f"{'ACTIVE' if self.screen_watcher.is_watching() else 'PAUSED'}. "
            "Click ◉ anytime to collapse into a small floating Arc Reactor icon, or press Ctrl+Shift+J from any app."
        )

        # Clock + system telemetry timer
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(2000)
        self._clock_timer.timeout.connect(self._update_telemetry)
        self._clock_timer.start()
        QTimer.singleShot(600, self._update_telemetry)

        from .harness import SessionStore, TaskScheduler

        self.session_store = SessionStore()
        self.config.active_session_id = self.session_store.ensure_session(
            getattr(self.config, "active_session_id", ""),
            mode=getattr(self.config, "harness_mode", "standard"),
            workspace=self.config.workspace_dir,
        )
        self.scheduler = TaskScheduler(
            on_trigger=lambda job: self.schedule_triggered.emit(job.name, job.prompt)
        )
        self.telemetry_updated.connect(self._on_telemetry_updated)
        self.schedule_triggered.connect(self._on_schedule_triggered)
        self.thinking_updated.connect(self._on_thinking_updated)

        self.executor = ToolExecutor(
            get_workspace_dir=lambda: self.config.workspace_dir,
            capture_screen_cb=self._capture_from_worker,
            confirm_cb=self._confirm_from_worker,
            confirm_writes=lambda: self.config.confirm_file_writes,
            confirm_deletes=lambda: self.config.confirm_file_deletes,
            get_config=lambda: self.config,
            on_cursor_action=lambda x, y, lbl, clk: self.cursor_action.emit(x, y, lbl, clk),
            password_cb=self._password_from_worker,
            on_task_plan=lambda g, s: self.task_plan_updated.emit(g, s),
            on_web_results=lambda payload: self.web_results_ready.emit(payload),
            on_schedule_action=self._handle_schedule_action,
            on_subagent_run=self._run_subagent_sync,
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
        self._is_fullscreen = True
        self._telemetry_sampler = SystemTelemetrySampler()

        self._starfield = StarfieldBackdrop(self)
        self._starfield.setGeometry(self.rect())
        self._starfield.lower()

        outer = QWidget()
        outer.setObjectName("rootFrame")
        self._root_frame = outer
        outer.setStyleSheet(MAIN_QSS)
        self.setCentralWidget(outer)

        root_layout = QVBoxLayout(outer)
        root_layout.setContentsMargins(14, 6, 14, 8)
        root_layout.setSpacing(6)

        # --- Top Bar (ARTIFICIAL INTELLIGENCE + Mic | Day Timeline 01..31 | Digital Clock + Controls) ---
        top_bezel = QWidget()
        top_bezel.setObjectName("topBezel")
        top_bezel.installEventFilter(self)
        top_bezel.setFixedHeight(54)
        self._top_bezel = top_bezel
        tb = QHBoxLayout(top_bezel)
        tb.setContentsMargins(10, 2, 10, 2)
        tb.setSpacing(6)

        from .ui_icons import KAUL_FULL_NAME, load_kaul_font, make_vector_icon

        self._kaul_font = load_kaul_font()
        QApplication.setFont(QFont(self._kaul_font, 10))

        left_hdr = QHBoxLayout()
        left_hdr.setSpacing(8)
        ai_title = QLabel("K.A.U.L.")
        ai_title.setStyleSheet(
            f"color: #ffffff; font-family: '{self._kaul_font}', 'Segoe UI'; font-size: 13px; "
            "font-weight: 700; letter-spacing: 2.0px;"
        )
        left_hdr.addWidget(ai_title)
        self._top_mic_pill = QPushButton("Mic open")
        self._top_mic_pill.setObjectName("pillBtn")
        self._top_mic_pill.setIcon(make_vector_icon("mic", "#ffffff", 12))
        self._top_mic_pill.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._top_mic_pill.setToolTip("Click to enable / disable K.A.U.L. listening to your microphone")
        self._top_mic_pill.clicked.connect(self._toggle_listen)
        left_hdr.addWidget(self._top_mic_pill)
        tb.addLayout(left_hdr)

        tb.addStretch(1)

        # Top-center Day Timeline Strip (01..31) — capped so it never pushes left/right bars off alignment
        self._timeline_strip = TimelineStripWidget()
        self._timeline_strip.setMinimumWidth(240)
        self._timeline_strip.setMaximumWidth(400)
        tb.addWidget(self._timeline_strip, alignment=Qt.AlignmentFlag.AlignCenter)

        tb.addStretch(1)

        # Right Digital Clock + K.A.U.L. Full Name + Model badge + Circular Vector Window buttons
        right_top = QHBoxLayout()
        right_top.setSpacing(5)
        kaul_full_lbl = QLabel(KAUL_FULL_NAME)
        kaul_full_lbl.setStyleSheet(
            f"color: #ffffff; font-family: '{self._kaul_font}', 'Segoe UI'; font-size: 9px; "
            "font-weight: 600; background-color: rgba(10, 132, 255, 65); "
            "border: 1px solid rgba(56, 189, 248, 0.45); border-radius: 11px; padding: 3px 8px;"
        )
        right_top.addWidget(kaul_full_lbl)

        self.model_badge = QLabel("● Core")
        self.model_badge.setStyleSheet(
            "background-color: rgba(10, 22, 42, 220); color: #f4f8ff; "
            "border: 1px solid rgba(255, 255, 255, 0.18); border-radius: 11px; "
            "padding: 3px 8px; font-size: 9px; font-weight: bold;"
        )
        right_top.addWidget(self.model_badge)

        clock_col = QVBoxLayout()
        clock_col.setSpacing(0)
        self.clock_time_label = QLabel(datetime.now().strftime("%H:%M:%S"))
        self.clock_time_label.setStyleSheet(
            "color: #ffffff; font-family: 'Consolas'; font-size: 14px; font-weight: 700; letter-spacing: 1px;"
        )
        self.clock_time_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.clock_date_label = QLabel(datetime.now().strftime("%Y.%m.%d"))
        self.clock_date_label.setStyleSheet("color: #b8d8ff; font-family: 'Consolas'; font-size: 8px;")
        self.clock_date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock_col.addWidget(self.clock_time_label)
        clock_col.addWidget(self.clock_date_label)
        right_top.addLayout(clock_col)

        for icon_name, tip, cb, obj_name in (
            ("fullscreen", "Toggle Fullscreen / Windowed (F11)", self._toggle_fullscreen, "winBtn"),
            ("settings", "Open Settings", self._open_settings, "winBtn"),
            ("orb", "Collapse to floating K.A.U.L. Orb", self._collapse_to_orb, "winBtn"),
            ("minimize", "Minimize", self.showMinimized, "winBtn"),
            ("close", "Collapse to Orb / Close", self.close, "closeBtn"),
        ):
            btn = QPushButton()
            btn.setObjectName(obj_name)
            btn.setFixedSize(28, 28)
            btn.setIcon(make_vector_icon(icon_name, "#ffffff", 13))
            btn.setToolTip(tip)
            btn.clicked.connect(cb)
            right_top.addWidget(btn)

        tb.addLayout(right_top)
        root_layout.addWidget(top_bezel)

        # --- Main 3-Column Starry Holographic Body (Modular HUD) ---
        from .hud_modules import (
            BatteryStatusWidget,
            ChronoTimerWidget,
            DeviceInfoWidget,
            FloatingModuleWindow,
            QuickNotesWidget,
            VoiceChatHudWidget,
            WeatherYuenLongWidget,
        )

        self._mod_widgets: Dict[str, List[QWidget]] = {}
        self._mod_labels: Dict[str, str] = {
            "telemetry_radar": "Telemetry & Radar",
            "battery_mod": "Battery & Power (電量顯示)",
            "device_mod": "Device Info (設備顯示)",
            "weather_yuenlong": "5-Day Weather (Yuen Long)",
            "voice_chat_mod": "Live Voice Chat (粵語 → EN)",
            "chrono_mod": "Mission Chrono",
            "storage_alerts": "Storage & Alerts",
            "controls_ecg": "Systems & Controls + ECG",
            "notes_mod": "Quick Notes",
        }
        self._spec_pop_win: Optional[FloatingModuleWindow] = None
        self._weather_pop_win: Optional[FloatingModuleWindow] = None
        self._voice_chat_pop_win: Optional[FloatingModuleWindow] = None
        self._voice_chat_pop_widget: Optional[VoiceChatHudWidget] = None

        def _reg_mod(mod_id: str, *widgets: QWidget) -> None:
            self._mod_widgets.setdefault(mod_id, []).extend(widgets)
            for w in widgets:
                cb = getattr(w, "close_btn", None)
                if cb is not None:
                    cb.clicked.connect(lambda _=False, mid=mod_id: self._set_hud_module(mid, False))

        body = QHBoxLayout()
        body.setContentsMargins(2, 2, 2, 2)
        body.setSpacing(14)

        # ==================== LEFT COLUMN ====================
        left_col = QVBoxLayout()
        left_col.setSpacing(8)

        # Module 1: Telemetry & Radar (CPU, RAM, Drive C, Network Down/Up — consolidated, no duplicates)
        self.mini_rings = MiniRingGaugeWidget()
        self.mini_rings.setFixedWidth(286)
        left_col.addWidget(self.mini_rings)

        self.radar_widget = RadarWidget()
        self.radar_widget.setFixedWidth(286)
        left_col.addWidget(self.radar_widget)

        sys_panel = BracketPanel("SYSTEM TELEMETRY", "LIVE", closable=True)
        sys_panel.setFixedWidth(286)
        self._sys_panel = sys_panel
        self.cpu_bar = SegmentedBarWidget("Processor", "0%", segments=24)
        self.mem_bar = SegmentedBarWidget("Memory", "0%", segments=24)
        self.drive_bar = SegmentedBarWidget("Drive C", "-- GB free", segments=24, warn_amber=True)
        for bar in (self.cpu_bar, self.mem_bar, self.drive_bar):
            sys_panel.body_layout.addWidget(bar)
        self.telemetry_label = QLabel("Down 0 KB/s   |   Up 0 KB/s")
        self.telemetry_label.setStyleSheet("color: #7ccbe6; font-family: Consolas; font-size: 9px;")
        sys_panel.body_layout.addWidget(self.telemetry_label)
        left_col.addWidget(sys_panel)
        _reg_mod("telemetry_radar", self.mini_rings, self.radar_widget, sys_panel)

        # Module 2: Battery & Power (電量顯示)
        bat_panel = BracketPanel("BATTERY & POWER", "LIVE", closable=True)
        bat_panel.setFixedWidth(286)
        bat_panel.body_layout.addWidget(BatteryStatusWidget())
        left_col.addWidget(bat_panel)
        _reg_mod("battery_mod", bat_panel)

        # Module 3: Device Info (設備顯示 + pop-out full spec window button)
        dev_panel = BracketPanel("DEVICE INFO", "HARDWARE", closable=True)
        dev_panel.setFixedWidth(286)
        dev_panel.body_layout.addWidget(DeviceInfoWidget(on_popout=self._open_pc_spec_window))
        left_col.addWidget(dev_panel)
        _reg_mod("device_mod", dev_panel)

        # Module 4: Mission Chrono
        chrono_panel = BracketPanel("MISSION CHRONO", "TIMER", closable=True)
        chrono_panel.setFixedWidth(286)
        chrono_panel.body_layout.addWidget(ChronoTimerWidget())
        left_col.addWidget(chrono_panel)
        _reg_mod("chrono_mod", chrono_panel)

        # Voice & System Recognition Log (always available on left)
        voice_panel = BracketPanel("SYSTEM & AUDIO LOG", "WHISPER + PIPER", closable=False)
        voice_panel.setFixedWidth(286)
        self._voice_panel = voice_panel
        self.voice_wave = VoiceWaveWidget()
        voice_panel.body_layout.addWidget(self.voice_wave)
        self.voice_state_label = QLabel("Ready — Ctrl+Shift+J from any app")
        self.voice_state_label.setStyleSheet("color: #bdefff; font-family: Consolas; font-size: 9px;")
        voice_panel.body_layout.addWidget(self.voice_state_label)

        audio_row = QHBoxLayout()
        audio_row.setSpacing(4)
        self.listen_btn = QPushButton("MIC LISTEN: ON")
        self.listen_btn.clicked.connect(self._toggle_listen)
        self.sound_btn = QPushButton("SOUND: OFF")
        self.sound_btn.clicked.connect(self._toggle_sound)
        self.interrupt_btn = QPushButton("STOP")
        self.interrupt_btn.setEnabled(False)
        self.interrupt_btn.setFixedWidth(54)
        self.interrupt_btn.clicked.connect(self._interrupt_live)
        audio_row.addWidget(self.listen_btn)
        audio_row.addWidget(self.sound_btn)
        audio_row.addWidget(self.interrupt_btn)
        voice_panel.body_layout.addLayout(audio_row)

        self.live_chat_btn = QPushButton("LIVE CHAT: OFF")
        self.live_chat_btn.setToolTip("Hands-free Cantonese/Mandarin/English Live Voice Chat (SenseVoice -> EN)")
        self.live_chat_btn.clicked.connect(self._toggle_live_chat)
        voice_panel.body_layout.addWidget(self.live_chat_btn)

        vc_ctrl_row = QHBoxLayout()
        vc_ctrl_row.setSpacing(4)
        self.hud_stop_listen_btn = QPushButton("🛑 CANCEL")
        self.hud_stop_listen_btn.setToolTip("Cancel current JARVIS operation & stop talking")
        self.hud_stop_listen_btn.clicked.connect(self._cancel_current_operation)
        self.hud_done_speak_btn = QPushButton("✓ DONE SPEAKING")
        self.hud_done_speak_btn.setToolTip("Remind JARVIS you finished speaking right now")
        self.hud_done_speak_btn.clicked.connect(self._finish_speaking_now)
        vc_ctrl_row.addWidget(self.hud_stop_listen_btn)
        vc_ctrl_row.addWidget(self.hud_done_speak_btn)
        voice_panel.body_layout.addLayout(vc_ctrl_row)

        self.tool_log = QTextBrowser()
        self.tool_log.setObjectName("toolLog")
        self.tool_log.document().setMaximumBlockCount(200)
        self.tool_log.setMinimumHeight(76)
        self.tool_log.setMaximumHeight(120)
        voice_panel.body_layout.addWidget(self.tool_log, stretch=1)
        left_col.addWidget(voice_panel, stretch=1)

        body.addLayout(left_col)

        # ==================== CENTER STAGE (J.A.R.V.I.S. Core + Action Pills + Chat) ====================
        center_col = QVBoxLayout()
        center_col.setSpacing(6)

        self.holo_core = ReactorFrameWidget(reactor_size=268)
        self.reactor = self.holo_core
        center_col.addWidget(self.holo_core, stretch=3)

        # Row 1: DeepSeek Harness Runtime Bar (Mode | Sandbox | Sessions | Trajectory | Plugins | MCP | Telemetry)
        harness_bar = QHBoxLayout()
        harness_bar.setSpacing(5)
        harness_bar.addStretch()

        self.harness_mode_btn = QPushButton(f"MODE: {getattr(self.config, 'harness_mode', 'standard').upper()} ▾")
        self.harness_mode_btn.setFixedHeight(26)
        self.harness_mode_btn.setToolTip("Switch DeepSeek Harness preset: Standard, PTC (Code), Minimal, Creator")
        self.harness_mode_btn.clicked.connect(self._open_harness_mode_menu)

        self.sandbox_btn = QPushButton(f"SANDBOX: {getattr(self.config, 'sandbox_policy', 'workspace_write').replace('_write', '').upper()} ▾")
        self.sandbox_btn.setFixedHeight(26)
        self.sandbox_btn.setToolTip("Set session sandbox access policy: Read Only, Workspace Write, Full Access")
        self.sandbox_btn.clicked.connect(self._open_sandbox_menu)

        self.sessions_btn = QPushButton("SESSIONS ▾")
        self.sessions_btn.setFixedHeight(26)
        self.sessions_btn.setToolTip("New, Resume, Fork, Search, Export, or Compact session")
        self.sessions_btn.clicked.connect(self._open_sessions_menu)

        self.trajectory_btn = QPushButton("TRAJECTORY")
        self.trajectory_btn.setFixedHeight(26)
        self.trajectory_btn.setToolTip("Inspect step-by-step tool calls, arguments, results, and timings")
        self.trajectory_btn.clicked.connect(self._open_trajectory_dialog)

        self.plugins_btn = QPushButton("PLUGINS ▾")
        self.plugins_btn.setFixedHeight(26)
        self.plugins_btn.setToolTip("Enable or disable modular Harness plugin groups")
        self.plugins_btn.clicked.connect(self._open_plugins_menu)

        self.mcp_btn = QPushButton("MCP ▾")
        self.mcp_btn.setFixedHeight(26)
        self.mcp_btn.setToolTip("Configure & inspect external MCP servers (HTTP / stdio)")
        self.mcp_btn.clicked.connect(self._open_mcp_menu)

        self.telemetry_pill = QLabel("TURN 0 • 0.0 tok/s • CACHE 0%")
        self.telemetry_pill.setStyleSheet(
            "color: #7ee8ff; background: rgba(4,16,28,190); border: 1px solid rgba(0,229,255,0.35); "
            "border-radius: 4px; padding: 3px 8px; font-family: Consolas; font-size: 9px;"
        )

        for btn in (
            self.harness_mode_btn,
            self.sandbox_btn,
            self.sessions_btn,
            self.trajectory_btn,
            self.plugins_btn,
            self.mcp_btn,
        ):
            harness_bar.addWidget(btn)
        harness_bar.addWidget(self.telemetry_pill)
        harness_bar.addStretch()
        center_col.addLayout(harness_bar)

        # Row 2: Quick Workspace & HUD Dock
        center_pills = QHBoxLayout()
        center_pills.setSpacing(5)
        center_pills.addStretch()
        open_file_pill = QPushButton("OPEN FOLDER")
        open_file_pill.setFixedHeight(26)
        open_file_pill.setIcon(make_vector_icon("file", "#ffffff", 12))
        open_file_pill.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        open_file_pill.clicked.connect(self._choose_workspace)

        watch_doc_btn = QPushButton("UPLOAD DOC")
        watch_doc_btn.setFixedHeight(26)
        watch_doc_btn.setIcon(make_vector_icon("upload", "#ffffff", 12))
        watch_doc_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        watch_doc_btn.setToolTip("Upload & let K.A.U.L. read any PDF, TXT, MD, DOCX, CSV, JSON, or Image")
        watch_doc_btn.clicked.connect(self._attach_image_file)

        self.chat_toggle_btn = QPushButton("HIDE LOG")
        self.chat_toggle_btn.setFixedHeight(26)
        self.chat_toggle_btn.setIcon(make_vector_icon("chat", "#ffffff", 12))
        self.chat_toggle_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.chat_toggle_btn.clicked.connect(self._toggle_chat_overlay)

        self.modules_btn = QPushButton("MODULES")
        self.modules_btn.setFixedHeight(26)
        self.modules_btn.setIcon(make_vector_icon("grid", "#ffffff", 12))
        self.modules_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.modules_btn.setToolTip("Show / hide / swap HUD modules")
        self.modules_btn.clicked.connect(self._open_modules_menu)

        self.skills_btn = QPushButton("SKILLS")
        self.skills_btn.setFixedHeight(26)
        self.skills_btn.setIcon(make_vector_icon("skills", "#7ccbff", 12))
        self.skills_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.skills_btn.setToolTip("Enable, disable, or install K.A.U.L. skills")
        self.skills_btn.clicked.connect(self._open_skills_menu)

        self.google_btn = QPushButton("GOOGLE")
        self.google_btn.setFixedHeight(26)
        self.google_btn.setIcon(make_vector_icon("cloud", "#ffffff", 12))
        self.google_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.google_btn.setToolTip("Connect or check Gmail & Google Calendar")
        self.google_btn.clicked.connect(self._open_google_menu)

        spec_win_btn = QPushButton("PC SPEC")
        spec_win_btn.setFixedHeight(26)
        spec_win_btn.setIcon(make_vector_icon("cpu", "#ffffff", 12))
        spec_win_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        spec_win_btn.setToolTip("Open PC Spec & Usage Window")
        spec_win_btn.clicked.connect(self._open_pc_spec_window)

        weather_win_btn = QPushButton("WEATHER")
        weather_win_btn.setFixedHeight(26)
        weather_win_btn.setIcon(make_vector_icon("cloud", "#9ed4ff", 12))
        weather_win_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        weather_win_btn.setToolTip("Open 5-Day Yuen Long Weather Window")
        weather_win_btn.clicked.connect(self._open_weather_window)

        self.windows_btn = QPushButton("WINDOWS")
        self.windows_btn.setFixedHeight(26)
        self.windows_btn.setIcon(make_vector_icon("window", "#ffffff", 12))
        self.windows_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.windows_btn.setToolTip("Open multiple floating windows simultaneously")
        self.windows_btn.clicked.connect(self._open_windows_menu)

        orb_pill = QPushButton("ORB")
        orb_pill.setFixedHeight(26)
        orb_pill.setIcon(make_vector_icon("orb", "#7ccbff", 12))
        orb_pill.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        orb_pill.clicked.connect(self._collapse_to_orb)
        center_pills_r1 = QHBoxLayout()
        center_pills_r1.setSpacing(6)
        center_pills_r1.addStretch()
        for btn in (open_file_pill, watch_doc_btn, self.chat_toggle_btn, self.modules_btn, self.skills_btn):
            center_pills_r1.addWidget(btn)
        center_pills_r1.addStretch()
        center_col.addLayout(center_pills_r1)

        center_pills_r2 = QHBoxLayout()
        center_pills_r2.setSpacing(6)
        center_pills_r2.addStretch()
        for btn in (self.google_btn, spec_win_btn, weather_win_btn, self.windows_btn, orb_pill):
            center_pills_r2.addWidget(btn)
        center_pills_r2.addStretch()
        center_col.addLayout(center_pills_r2)

        self.agent_task_bar = AgentTaskBarWidget()
        self.agent_task_bar.setVisible(bool(self.config.agent_mode))
        center_col.addWidget(self.agent_task_bar)

        self.chat_overlay = QFrame()
        self.chat_overlay.setObjectName("chatOverlay")
        co_layout = QVBoxLayout(self.chat_overlay)
        co_layout.setContentsMargins(10, 6, 10, 8)
        co_layout.setSpacing(4)

        self.chat_view = QTextBrowser()
        self.chat_view.setObjectName("chatView")
        self.chat_view.setOpenExternalLinks(True)
        self.chat_view.setMinimumHeight(130)
        co_layout.addWidget(self.chat_view, stretch=1)

        self.attach_bar = QFrame()
        self.attach_bar.setObjectName("card")
        self.attach_bar.setVisible(False)
        al = QHBoxLayout(self.attach_bar)
        al.setContentsMargins(8, 5, 8, 5)
        self.attach_thumb = QLabel()
        self.attach_thumb.setFixedSize(80, 46)
        self.attach_thumb.setStyleSheet("border: 1px solid #48a8e8; border-radius: 4px;")
        al.addWidget(self.attach_thumb)
        self.attach_info = QLabel("Screen capture attached")
        self.attach_info.setStyleSheet("color: #f6c85f; font-size: 11px;")
        al.addWidget(self.attach_info, stretch=1)
        rm_btn = QPushButton("REMOVE")
        rm_btn.clicked.connect(self._clear_attachment)
        al.addWidget(rm_btn)
        co_layout.addWidget(self.attach_bar)

        center_col.addWidget(self.chat_overlay, stretch=2)
        body.addLayout(center_col, stretch=1)

        # ==================== RIGHT COLUMN ====================
        right_col = QVBoxLayout()
        right_col.setSpacing(8)

        ring_row = QHBoxLayout()
        ring_row.addStretch()
        self.big_core_ring = BigCoreRingWidget()
        ring_row.addWidget(self.big_core_ring)
        right_col.addLayout(ring_row)

        # Module 5: 5-Day Yuen Long Weather
        weather_panel = BracketPanel("YUEN LONG WEATHER", "5-DAY", closable=True)
        weather_panel.setFixedWidth(286)
        weather_panel.body_layout.addWidget(WeatherYuenLongWidget(on_popout=self._open_weather_window))
        right_col.addWidget(weather_panel)
        _reg_mod("weather_yuenlong", weather_panel)

        # Module 5b: Live Voice Chat (Cantonese Transcript -> English Reply)
        voice_chat_panel = BracketPanel("LIVE VOICE CHAT", "粵語 → EN", closable=True)
        voice_chat_panel.setFixedWidth(286)
        self.voice_chat_widget = VoiceChatHudWidget(
            on_toggle=self._toggle_live_chat,
            on_popout=self._open_voice_chat_window,
        )
        voice_chat_panel.body_layout.addWidget(self.voice_chat_widget)
        right_col.addWidget(voice_chat_panel)
        _reg_mod("voice_chat_mod", voice_chat_panel)

        # Module 6: Storage & Alerts
        today_panel = BracketPanel("TODAY & STORAGE", datetime.now().strftime("%a %d %b"), closable=True)
        today_panel.setFixedWidth(286)
        self._today_panel = today_panel
        self.today_alert_label = QLabel("● All primary systems nominal")
        self.today_alert_label.setWordWrap(True)
        self.today_alert_label.setStyleSheet(
            "color: #9ff5d4; background-color: rgba(8, 28, 44, 175); "
            "border: 1px solid rgba(0, 212, 255, 0.35); border-radius: 3px; "
            "padding: 3px 6px; font-size: 10px;"
        )
        today_panel.body_layout.addWidget(self.today_alert_label)
        self.workspace_label = QLabel("No folder selected")
        self.workspace_label.setWordWrap(True)
        self.workspace_label.setStyleSheet("color: #cdeeff; font-size: 9px;")
        today_panel.body_layout.addWidget(self.workspace_label)
        self.storage_3d = Storage3DBarsWidget()
        self.storage_3d.setFixedHeight(74)
        self._storage_panel = today_panel
        today_panel.body_layout.addWidget(self.storage_3d)
        right_col.addWidget(today_panel)
        _reg_mod("storage_alerts", today_panel)

        # Module 7: Systems & Controls + ECG
        ctrl_panel = BracketPanel("SYSTEMS & CONTROLS", "ACTIVE", closable=True)
        ctrl_panel.setFixedWidth(286)
        self._ctrl_panel = ctrl_panel
        grid = QGridLayout()
        grid.setSpacing(4)

        self.agent_mode_btn = QPushButton("AGENT MODE: OFF")
        self.agent_mode_btn.setToolTip(
            "Unified approval button: turns ON Agent Mode + Skydive visual mouse/keyboard + Full PC Access"
        )
        self.agent_mode_btn.clicked.connect(self._toggle_agent_mode)
        grid.addWidget(self.agent_mode_btn, 0, 0, 1, 2)

        self.watch_btn = QPushButton("SMART WATCH: ON")
        self.watch_btn.clicked.connect(self._toggle_screen_watch)
        test_cur_btn = QPushButton("TEST FX")
        test_cur_btn.clicked.connect(self._demo_blue_cursor)
        grid.addWidget(self.watch_btn, 1, 0)
        grid.addWidget(test_cur_btn, 1, 1)

        self.scope_btn = None
        self.pc_control_btn = None

        mount_btn = QPushButton("MOUNT FOLDER")
        mount_btn.clicked.connect(self._choose_workspace)
        open_ws_btn = QPushButton("OPEN FOLDER")
        open_ws_btn.clicked.connect(self._open_workspace_folder)
        grid.addWidget(mount_btn, 3, 0)
        grid.addWidget(open_ws_btn, 3, 1)

        self.scan_btn = QPushButton("SCAN SCREEN")
        self.scan_btn.clicked.connect(self._scan_screen_now)
        attach_btn = QPushButton("IMAGE")
        attach_btn.clicked.connect(self._attach_image_file)
        grid.addWidget(self.scan_btn, 4, 0)
        grid.addWidget(attach_btn, 4, 1)

        web_btn = QPushButton("OPEN WEB")
        web_btn.clicked.connect(self._quick_open_web)
        clear_btn = QPushButton("CLEAR CHAT")
        clear_btn.clicked.connect(self._clear_chat)
        grid.addWidget(web_btn, 5, 0)
        grid.addWidget(clear_btn, 5, 1)

        self.key_pet_btn = QPushButton("KEY PET: OFF")
        self.key_pet_btn.clicked.connect(self._toggle_typing_pet)
        mobile_sync_btn = QPushButton("MOBILE SYNC")
        mobile_sync_btn.setToolTip("Export or live-sync Home SQLite memory to iPhone J.A.R.V.I.S.")
        mobile_sync_btn.clicked.connect(self._open_mobile_sync_dialog)
        grid.addWidget(self.key_pet_btn, 6, 0)
        grid.addWidget(mobile_sync_btn, 6, 1)

        self.code_mode_btn = QPushButton("CODE MODE: OFF")
        self.code_mode_btn.setToolTip("Coding Agent Mode: collapses to Small Orb, launches VS Code / Arduino IDE / custom apps, and reviews code every 60s")
        self.code_mode_btn.clicked.connect(self._toggle_code_mode)
        grid.addWidget(self.code_mode_btn, 7, 0, 1, 2)

        ctrl_panel.body_layout.addLayout(grid)
        right_col.addWidget(ctrl_panel)

        # Module 8: Quick Notes
        notes_panel = BracketPanel("QUICK NOTES", "SCRATCHPAD", closable=True)
        notes_panel.setFixedWidth(286)
        notes_panel.body_layout.addWidget(QuickNotesWidget())
        right_col.addWidget(notes_panel)
        _reg_mod("notes_mod", notes_panel)

        right_col.addStretch()

        self.ecg_wave = EcgWaveWidget()
        self.ecg_wave.setFixedWidth(286)
        right_col.addWidget(self.ecg_wave)
        _reg_mod("controls_ecg", ctrl_panel, self.ecg_wave)

        self._apply_hud_modules()
        body.addLayout(right_col)
        root_layout.addLayout(body, stretch=1)

        # ==================== BOTTOM FULL-WIDTH PROMPT BAR (photo-2.png) ====================
        prompt_bar = QFrame()
        prompt_bar.setObjectName("promptBar")
        pl = QHBoxLayout(prompt_bar)
        pl.setContentsMargins(10, 5, 10, 5)
        pl.setSpacing(8)

        self.input_box = ChatInputEdit()
        self.input_box.setObjectName("inputBox")
        self.input_box.setFixedHeight(38)
        self.input_box.setPlaceholderText(
            "Ask J.A.R.V.I.S. anything or speak Cantonese / English / any language..."
        )
        self.input_box.submit_requested.connect(self._send_message)
        pl.addWidget(self.input_box, stretch=1)

        self.send_btn = QPushButton("SEND")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.setFixedSize(78, 36)
        self.send_btn.clicked.connect(self._send_message)
        pl.addWidget(self.send_btn)

        self.mic_btn = QPushButton("🎤")
        self.mic_btn.setToolTip("Speak a single command (faster-whisper auto language)")
        self.mic_btn.setFixedSize(44, 36)
        self.mic_btn.clicked.connect(self._voice_listen)
        pl.addWidget(self.mic_btn)

        root_layout.addWidget(prompt_bar)

        # Tiny status footer
        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(4, 0, 2, 0)
        self.status_footer = QLabel("SYSTEM STATE // NOMINAL  •  F11 Fullscreen  •  Ctrl+Shift+J Quick Ask")
        self.status_footer.setStyleSheet("color: #6ca6c4; font-size: 9px; font-family: Consolas;")
        grip_row.addWidget(self.status_footer)
        grip_row.addStretch()
        grip_row.addWidget(QSizeGrip(self))
        root_layout.addLayout(grip_row)

        # Keyboard shortcut F11 for toggling Fullscreen <-> Windowed
        self._fs_shortcut = QShortcut(QKeySequence("F11"), self)
        self._fs_shortcut.activated.connect(self._toggle_fullscreen)

        from .holo_hud import ClickRippleOverlay

        self._click_overlay = ClickRippleOverlay(self)
        self._click_overlay.setGeometry(self.rect())
        self._click_overlay.raise_()
        app_inst = QApplication.instance()
        if app_inst is not None:
            app_inst.installEventFilter(self)
        self._collapsing = False

    def _toggle_system_panels(self) -> None:
        self._sys_panel.set_panel_visible(not self._sys_panel.isVisible())

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self._is_fullscreen = False
            self.showNormal()
        else:
            self._is_fullscreen = True
            self.showFullScreen()

    def _toggle_chat_overlay(self) -> None:
        vis = not self.chat_overlay.isVisible()
        self.chat_overlay.setVisible(vis)
        self.chat_toggle_btn.setText("HIDE LOG" if vis else "SYSTEM LOG")

    def _apply_hud_modules(self) -> None:
        active = set(getattr(self.config, "hud_modules", []) or [])
        for mod_id, widgets in getattr(self, "_mod_widgets", {}).items():
            vis = mod_id in active
            for w in widgets:
                w.setVisible(vis)

    def _set_hud_module(self, mod_id: str, enabled: bool) -> None:
        mods = list(getattr(self.config, "hud_modules", []) or [])
        if enabled and mod_id not in mods:
            mods.append(mod_id)
        elif not enabled and mod_id in mods:
            mods.remove(mod_id)
        self.config.hud_modules = mods
        save_config(self.config)
        self._apply_hud_modules()

    def _open_modules_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        active = set(getattr(self.config, "hud_modules", []) or [])
        for mod_id, label in getattr(self, "_mod_labels", {}).items():
            act = QAction(label, menu)
            act.setCheckable(True)
            act.setChecked(mod_id in active)
            act.triggered.connect(lambda checked, mid=mod_id: self._set_hud_module(mid, checked))
            menu.addAction(act)
        menu.addSeparator()
        act_spec = QAction("Open PC Spec & Usage Window", menu)
        act_spec.triggered.connect(self._open_pc_spec_window)
        menu.addAction(act_spec)
        act_weather = QAction("Open 5-Day Yuen Long Weather Window", menu)
        act_weather.triggered.connect(self._open_weather_window)
        menu.addAction(act_weather)
        menu.exec(self.modules_btn.mapToGlobal(self.modules_btn.rect().bottomLeft()))

    def _open_skills_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu
        from .memory import discover_skills

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        disabled = {s.lower() for s in (getattr(self.config, "disabled_skills", None) or [])}
        skills = discover_skills(self.config, include_disabled=True)
        for sname, sdesc, _spath in skills:
            act = QAction(f"{sname}", menu)
            act.setToolTip(sdesc)
            act.setCheckable(True)
            act.setChecked(sname.lower() not in disabled)
            act.triggered.connect(lambda checked, nm=sname: self._toggle_skill(nm, checked))
            menu.addAction(act)
        if not skills:
            empty_act = QAction("(No skills installed)", menu)
            empty_act.setEnabled(False)
            menu.addAction(empty_act)
        menu.addSeparator()
        inst_act = QAction("+ Install Skill (.md)...", menu)
        inst_act.triggered.connect(self._install_skill_file)
        menu.addAction(inst_act)
        menu.exec(self.skills_btn.mapToGlobal(self.skills_btn.rect().bottomLeft()))

    def _toggle_skill(self, skill_name: str, enabled: bool) -> None:
        disabled = [s for s in (getattr(self.config, "disabled_skills", None) or []) if s.lower() != skill_name.lower()]
        if not enabled:
            disabled.append(skill_name)
        self.config.disabled_skills = disabled
        save_config(self.config)
        self._append_tool_log("skills", f"{'Enabled' if enabled else 'Disabled'} skill: {skill_name}")

    def _install_skill_file(self) -> None:
        import shutil
        from .config import APP_DIR

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Install JARVIS Skill Markdown",
            self.config.workspace_dir or str(Path.home()),
            "Markdown Skills (*.md)",
        )
        if not path:
            return
        dest_dir = Path(self.config.brain_skills_dir) if self.config.brain_skills_dir else (APP_DIR / "skills")
        dest_dir.mkdir(parents=True, exist_ok=True)
        src = Path(path)
        dest = dest_dir / src.name
        shutil.copy2(src, dest)
        self._toggle_skill(src.stem, True)
        self._append_system_banner(f"Installed skill '{src.stem}' into {dest_dir}")

    def _open_google_menu(self) -> None:
        import webbrowser
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        g_ok = bool(getattr(self.config, "gmail_address", "") and getattr(self.config, "gmail_app_password", ""))
        c_ok = bool(getattr(self.config, "gcal_ics_url", ""))

        act_conn = QAction(f"Connect Gmail & Google Calendar... ({'Connected' if (g_ok or c_ok) else 'Setup'})", menu)
        act_conn.triggered.connect(self._open_google_connect)
        menu.addAction(act_conn)
        menu.addSeparator()

        act_chk_mail = QAction("Check Unread Gmail Now", menu)
        act_chk_mail.triggered.connect(self._check_gmail_now)
        menu.addAction(act_chk_mail)

        act_chk_cal = QAction("Check Google Calendar (7 Days)", menu)
        act_chk_cal.triggered.connect(self._check_gcal_now)
        menu.addAction(act_chk_cal)
        menu.addSeparator()

        act_web_mail = QAction("Open Gmail in Browser", menu)
        act_web_mail.triggered.connect(lambda: webbrowser.open("https://mail.google.com", new=2))
        menu.addAction(act_web_mail)

        act_web_cal = QAction("Open Google Calendar in Browser", menu)
        act_web_cal.triggered.connect(lambda: webbrowser.open("https://calendar.google.com", new=2))
        menu.addAction(act_web_cal)

        menu.exec(self.google_btn.mapToGlobal(self.google_btn.rect().bottomLeft()))

    def _open_google_connect(self) -> None:
        from .google_connect import GoogleConnectDialog

        dlg = GoogleConnectDialog(self.config, self)
        if dlg.exec():
            save_config(self.config)
            self._append_system_banner("Saved Gmail / Google Calendar connection settings.")

    def _check_gmail_now(self) -> None:
        addr = getattr(self.config, "gmail_address", "").strip()
        pw = getattr(self.config, "gmail_app_password", "").strip()
        if not addr or not pw:
            self._open_google_connect()
            return

        def _worker() -> None:
            try:
                from .google_connect import fetch_gmail_unread

                items = fetch_gmail_unread(addr, pw, limit=8)
                txt = "\n".join(f"• [{m['date']}] {m['from']} — {m['subject']}" for m in items) or "No unread emails."
                self.web_results_ready.emit(
                    {
                        "kind": "page",
                        "query": f"Gmail Inbox ({addr})",
                        "url": "https://mail.google.com",
                        "results": [{"title": m["subject"], "url": "https://mail.google.com", "snippet": f"{m['from']} ({m['date']})"} for m in items],
                        "images": [],
                        "text": txt,
                    }
                )
            except Exception as exc:
                self.assistant_failed.emit(f"Gmail check failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    def _check_gcal_now(self) -> None:
        ics = getattr(self.config, "gcal_ics_url", "").strip()
        if not ics:
            self._open_google_connect()
            return

        def _worker() -> None:
            try:
                from .google_connect import fetch_gcal_events

                evs = fetch_gcal_events(ics, days=7)
                txt = "\n".join(
                    f"• {e['start']} — {e['summary']}" + (f" ({e['location']})" if e.get("location") else "")
                    for e in evs
                ) or "No upcoming events in the next 7 days."
                self.web_results_ready.emit(
                    {
                        "kind": "page",
                        "query": "Google Calendar (Next 7 Days)",
                        "url": "https://calendar.google.com",
                        "results": [{"title": e["summary"], "url": "https://calendar.google.com", "snippet": f"{e['start']} {e.get('location', '')}".strip()} for e in evs],
                        "images": [],
                        "text": txt,
                    }
                )
            except Exception as exc:
                self.assistant_failed.emit(f"Google Calendar check failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    def _open_mobile_sync_dialog(self) -> None:
        import json
        from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout
        from .memory_sync import HomeMemorySyncServer, export_memory_bundle, get_lan_ip

        if getattr(self, "_memory_sync_srv", None) is None:
            self._memory_sync_srv = HomeMemorySyncServer(lambda: self.config)
        srv: HomeMemorySyncServer = self._memory_sync_srv

        dlg = QDialog(self)
        dlg.setWindowTitle("iPhone Home Memory Sync")
        dlg.resize(480, 220)
        dlg.setStyleSheet(
            "QDialog { background: #061322; color: #dff4ff; font-family: 'Segoe UI'; }"
            "QLabel { color: #bceeff; font-size: 11px; }"
            "QLineEdit { background: #0a2036; color: #e8fbff; border: 1px solid #1e6288; border-radius: 4px; padding: 5px; font-family: Consolas; }"
            "QPushButton { background: rgba(0,229,255,32); color: #bff6ff; border: 1px solid rgba(0,229,255,140); border-radius: 4px; padding: 5px 12px; font-weight: bold; }"
        )
        lay = QVBoxLayout(dlg)
        info = QLabel("Sync your Home SQLite Memory & Profile to iPhone J.A.R.V.I.S. (via Live Sync Server or Export JSON).")
        info.setWordWrap(True)
        lay.addWidget(info)

        url_edit = QLineEdit(f"http://{get_lan_ip()}:{srv.port}/memory")
        url_edit.setReadOnly(True)
        tok_edit = QLineEdit(srv.token)
        tok_edit.setReadOnly(True)
        lay.addWidget(QLabel("Sync URL (use LAN IP or Tailscale/Tunnel URL):"))
        lay.addWidget(url_edit)
        lay.addWidget(QLabel("Bearer Token:"))
        lay.addWidget(tok_edit)

        row = QHBoxLayout()
        srv_btn = QPushButton("STOP SYNC SERVER" if srv.is_running() else "START SYNC SERVER")

        def _toggle_srv() -> None:
            if srv.is_running():
                srv.stop()
                srv_btn.setText("START SYNC SERVER")
            else:
                base = srv.start()
                url_edit.setText(f"{base}/memory")
                srv_btn.setText("STOP SYNC SERVER")

        srv_btn.clicked.connect(_toggle_srv)

        def _export_json() -> None:
            out_path, _ = QFileDialog.getSaveFileName(
                dlg,
                "Export Home Memory Bundle for iPhone",
                str(Path.home() / "jarvis_memory_bundle.json"),
                "JSON Files (*.json)",
            )
            if out_path:
                bundle = export_memory_bundle(self.config)
                Path(out_path).write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
                self._append_system_banner(f"Exported Home Memory bundle to {out_path}")

        exp_btn = QPushButton("EXPORT MEMORY JSON...")
        exp_btn.clicked.connect(_export_json)
        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(dlg.accept)
        row.addWidget(srv_btn)
        row.addWidget(exp_btn)
        row.addWidget(close_btn)
        lay.addLayout(row)
        dlg.exec()

    def _open_pc_spec_window(self) -> None:
        if getattr(self, "_spec_pop_win", None) is None:
            from .hud_modules import FloatingModuleWindow, PcSpecWidget

            self._spec_pop_win = FloatingModuleWindow("PC SPEC & USAGE // K.A.U.L.", PcSpecWidget())
        self._spec_pop_win.show_animated()
        self._play_pixel_assemble(self._spec_pop_win.geometry())

    def _open_weather_window(self) -> None:
        if getattr(self, "_weather_pop_win", None) is None:
            from .hud_modules import FloatingModuleWindow, WeatherYuenLongWidget

            self._weather_pop_win = FloatingModuleWindow("YUEN LONG 5-DAY WEATHER // HK", WeatherYuenLongWidget())
        self._weather_pop_win.show_animated()
        self._play_pixel_assemble(self._weather_pop_win.geometry())

    def _open_voice_chat_window(self) -> None:
        if getattr(self, "_voice_chat_pop_win", None) is None:
            from .hud_modules import FloatingModuleWindow, VoiceChatHudWidget

            w = VoiceChatHudWidget(on_toggle=self._toggle_live_chat, on_cancel=self._cancel_current_operation)
            w.set_live_active(self._live_chat_active)
            self._voice_chat_pop_widget = w
            self._voice_chat_pop_win = FloatingModuleWindow("LIVE VOICE CHAT // 粵語 → EN", w)
        self._voice_chat_pop_win.show_animated()
        self._play_pixel_assemble(self._voice_chat_pop_win.geometry())

    def _open_web_results_window(self) -> None:
        win = getattr(self, "_web_results_win", None)
        if win is None:
            from .web_results import WebResultsWindow

            win = WebResultsWindow(get_browser=lambda: getattr(self.config, "preferred_browser", "default"))
            self._web_results_win = win
        win.show()
        win.raise_()

    def _open_all_floating_windows(self) -> None:
        self._open_pc_spec_window()
        self._open_weather_window()
        self._open_voice_chat_window()
        self._open_web_results_window()
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            if self._spec_pop_win:
                self._spec_pop_win.move(geo.left() + 24, geo.top() + 60)
            if self._weather_pop_win:
                self._weather_pop_win.move(geo.left() + 24, geo.top() + 340)
            if self._voice_chat_pop_win:
                self._voice_chat_pop_win.move(geo.right() - self._voice_chat_pop_win.width() - 24, geo.top() + 60)
            if getattr(self, "_web_results_win", None):
                self._web_results_win.move(geo.center().x() - self._web_results_win.width() // 2, geo.top() + 90)

    def _get_window_actions(self):
        return [
            ("PC Spec & Usage Window", self._open_pc_spec_window),
            ("5-Day Yuen Long Weather", self._open_weather_window),
            ("Live Voice Chat (粵語 → EN)", self._open_voice_chat_window),
            ("Web Research Window", self._open_web_results_window),
            ("Quick Ask Floating Bar", self._toggle_quick_bar),
            ("---", lambda: None),
            ("Open All Floating Windows", self._open_all_floating_windows),
        ]

    def _open_windows_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        for label, cb in self._get_window_actions():
            if label == "---":
                menu.addSeparator()
            else:
                act = QAction(label, menu)
                act.triggered.connect(cb)
                menu.addAction(act)
        menu.exec(self.windows_btn.mapToGlobal(self.windows_btn.rect().bottomLeft()))

    def _focus_prompt_and_chat(self) -> None:
        if not self.chat_overlay.isVisible():
            self.chat_overlay.setVisible(True)
            self.chat_toggle_btn.setText("HIDE LOG")
        self.input_box.setFocus()

    def _connect_signals(self) -> None:
        self.status_changed.connect(self._set_status)
        self.tool_logged.connect(self._append_tool_log)
        self.assistant_replied.connect(self._on_assistant_reply)
        self.assistant_failed.connect(self._on_assistant_error)
        self.voice_transcribed.connect(self._on_voice_text)
        self.voice_failed.connect(self._on_voice_error)
        self.confirm_requested.connect(self._show_confirm_dialog)
        self.capture_requested.connect(self._perform_gui_capture)
        self.hotkey_triggered.connect(self._on_hotkey_pressed)
        self.watch_snapshot_logged.connect(self._on_watch_snapshot)
        self.cursor_action.connect(lambda x, y, lbl, clk: self.ai_cursor.show_action(x, y, lbl, clk))
        self.tts_finished.connect(self._on_tts_finished)
        self.task_plan_updated.connect(self._on_task_plan_updated)
        self.mic_level_changed.connect(self._on_mic_level)
        self.web_results_ready.connect(self._show_web_results)

    def _show_web_results(self, payload: object) -> None:
        """Open the holographic Web Results window with J.A.R.V.I.S. conclusion, graphs/images, and sources."""
        if not isinstance(payload, dict):
            return
        self._web_used_in_turn = True
        win = getattr(self, "_web_results_win", None)
        if win is None:
            from .web_results import WebResultsWindow

            win = WebResultsWindow(get_browser=lambda: getattr(self.config, "preferred_browser", "default"))
            self._web_results_win = win
        win.show_results(payload)

    def _on_mic_level(self, level: float) -> None:
        self.reactor.set_mic_level(level)
        if getattr(self, "voice_wave", None) is not None:
            self.voice_wave.set_mic_level(level)
        if getattr(self, "ecg_wave", None) is not None:
            self.ecg_wave.set_boost(level)
        if getattr(self, "mini_orb", None) is not None:
            self.mini_orb.reactor.set_mic_level(level)

    def _on_task_plan_updated(self, goal: str, steps: object) -> None:
        if getattr(self, "agent_task_bar", None) is None:
            return
        step_list = list(steps) if isinstance(steps, (list, tuple)) else []
        if not step_list and not self._busy:
            self.agent_task_bar.reset_idle(planning=False)
            return
        if not step_list and self._busy and self.config.agent_mode:
            self.agent_task_bar.reset_idle(planning=True)
            return
        self.agent_task_bar.set_plan(goal, step_list)
        if self.config.agent_mode and not self.agent_task_bar.isVisible():
            self.agent_task_bar.set_panel_visible(True)
        done = sum(1 for s in step_list if str(s.get("status", "")).lower() == "done")
        active = next((s.get("title", "") for s in step_list if str(s.get("status", "")).lower() == "in_progress"), "")
        if active:
            self.status_footer.setText(f"AGENT TASK [{done}/{len(step_list)}] // ▶ {active[:60]}")

    def _setup_system_tray(self) -> None:
        self.tray_icon: Optional[QSystemTrayIcon] = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self._app_icon if not self._app_icon.isNull() else self.windowIcon(), self)
        tray.setToolTip("K.A.U.L. — Keeping All Users Lazy")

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
            self.quick_bar.animate_hide()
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
        all_on = bool(self.config.agent_mode and self.config.full_pc_access and self.config.allow_pc_control)
        if not all_on:
            ans = QMessageBox.question(
                self,
                "Enable Agent Mode (Skydive + Full PC)?",
                "Allow J.A.R.V.I.S. to work autonomously like OpenAI Skydive?\n\n"
                "This enables together:\n"
                "• Autonomous Agent Mode (loop until task is done)\n"
                "• Skydive Visual Mouse & Keyboard Control\n"
                "• Full PC Access\n\n"
                "Press Cancel or hit Esc twice anytime to stop.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
            self._append_tool_log("agent_mode", "AGENT MODE (Skydive + Full PC) set to ON")
            prev_m = "code" if getattr(self.config, "code_mode", False) else "normal"
            self.config.code_mode = False
            self.config.agent_mode = True
            self.config.full_pc_access = True
            self.config.allow_pc_control = True
            self.config.virtual_cursor_only = False
            next_m = "agent"
        else:
            prev_m = "agent"
            self.config.agent_mode = False
            self.config.full_pc_access = False
            self.config.allow_pc_control = False
            self._append_tool_log("agent_mode", "AGENT MODE (Skydive + Full PC) set to OFF")
            next_m = "normal"
        save_config(self.config)

        def _apply() -> None:
            self._sync_watch_ui()
            if next_m == "agent":
                self._speak_any_text("Agent mode opened, Sir.")

        def _after_sweep() -> None:
            if next_m == "agent" and hasattr(self.reactor, "replay_agent_rift"):
                self.reactor.replay_agent_rift()
                if hasattr(self.mini_orb.reactor, "replay_agent_rift"):
                    self.mini_orb.reactor.replay_agent_rift()

        self._run_mode_transition(prev_m, next_m, _apply, on_finished=_after_sweep)

    def _toggle_full_pc_scope(self) -> None:
        self._toggle_agent_mode()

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
        self._toggle_agent_mode()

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
        listen_on = bool(self.config.listen_enabled)
        sound_on = bool(self.config.voice_enabled)
        code_on = bool(getattr(self.config, "code_mode", False))
        mode_name = "code" if code_on else ("agent" if agent_on else "normal")
        self.reactor.set_watching(watching)
        self.reactor.set_agent_mode(bool(agent_on and not code_on))
        if hasattr(self.reactor, "set_code_mode"):
            self.reactor.set_code_mode(code_on)
        n_start = getattr(self.config, "normal_theme_start", "#38bdf8")
        n_end = getattr(self.config, "normal_theme_end", "#0d47a1")
        a_start = getattr(self.config, "agent_theme_start", "#ff6b6b")
        a_end = getattr(self.config, "agent_theme_end", "#8e0000")
        if code_on:
            act_start, act_end = "#4ade80", "#065f46"
        elif agent_on:
            act_start, act_end = a_start, a_end
        else:
            act_start, act_end = n_start, n_end
        if hasattr(self.reactor, "set_theme_colors"):
            self.reactor.set_theme_colors(n_start, n_end, a_start, a_end)
        if hasattr(self.mini_orb.reactor, "set_theme_colors"):
            self.mini_orb.reactor.set_theme_colors(n_start, n_end, a_start, a_end)
        if hasattr(self.quick_bar, "set_theme_gradient"):
            self.quick_bar.set_theme_gradient(act_start, act_end)
        if getattr(self, "_click_overlay", None) is not None and hasattr(self._click_overlay, "set_theme_colors"):
            self._click_overlay.set_theme_colors(act_start, act_end)
        fps = int(getattr(self.config, "animation_fps", 60) or 60)
        if hasattr(self.reactor, "set_fps"):
            self.reactor.set_fps(fps)
        if hasattr(self.mini_orb, "set_fps"):
            self.mini_orb.set_fps(fps)
        if getattr(self, "_click_overlay", None) is not None and hasattr(self._click_overlay, "set_fps"):
            self._click_overlay.set_fps(fps)
        from .holo_hud import set_hud_mode

        set_hud_mode(mode_name)
        if getattr(self, "agent_task_bar", None) is not None and hasattr(self.agent_task_bar, "apply_mode_theme"):
            self.agent_task_bar.apply_mode_theme(mode_name)
        if getattr(self, "typing_pet", None) is not None and hasattr(self.typing_pet, "set_mode"):
            self.typing_pet.set_mode(mode_name)
        # Repaint all custom-drawn panels, bars, gauges, and radar immediately
        for _w in self.findChildren(QWidget):
            if _w.isVisible():
                _w.update()
        self.update()
        root_w = getattr(self, "_root_frame", None)
        if root_w is not None:
            is_default_blue = (
                mode_name == "normal"
                and act_start.lower() == "#38bdf8"
                and act_end.lower() == "#0d47a1"
            )
            if is_default_blue:
                next_qss = MAIN_QSS
            elif mode_name == "code":
                next_qss = MAIN_QSS + """
QWidget#rootFrame {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(4, 34, 22, 228),
        stop:0.55 rgba(6, 56, 36, 226),
        stop:1 rgba(3, 22, 14, 236));
    border: 1.5px solid rgba(74, 222, 128, 0.78);
    border-radius: 18px;
}
QWidget#topBezel {
    background-color: rgba(4, 26, 18, 236);
    border-bottom: 1.4px solid rgba(74, 222, 128, 0.56);
}
QFrame#statusPill {
    background-color: rgba(6, 38, 26, 232);
    border: 1px solid rgba(74, 222, 128, 0.56);
}
QFrame#promptBar {
    background-color: rgba(4, 28, 18, 236);
    border: 1.5px solid rgba(74, 222, 128, 0.72);
}
QFrame#chatOverlay {
    background-color: rgba(4, 22, 15, 238);
    border: 1px solid rgba(74, 222, 128, 0.45);
}
QFrame#card {
    background-color: rgba(6, 32, 22, 232);
    border: 1px solid rgba(74, 222, 128, 0.48);
}
QPushButton {
    background-color: rgba(8, 48, 30, 212);
    color: #ecfdf5;
    border: 1px solid rgba(74, 222, 128, 0.52);
}
QPushButton:hover {
    background-color: rgba(22, 128, 72, 228);
    border-color: #86efac;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #065f46;
}
QPushButton#pillBtn {
    background-color: rgba(8, 44, 28, 212);
    color: #dcfce7;
    border: 1px solid rgba(74, 222, 128, 0.48);
}
QPushButton#pillBtn:hover {
    background-color: rgba(20, 118, 66, 224);
    border-color: #bbf7d0;
    color: #ffffff;
}
QPushButton#toolBtn {
    background-color: rgba(8, 48, 30, 216);
    color: #dcfce7;
    border: 1px solid rgba(74, 222, 128, 0.54);
}
QPushButton#toolBtn:hover {
    background-color: rgba(22, 132, 74, 226);
    border-color: #86efac;
    color: #ffffff;
}
QPushButton#sendBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4ade80, stop:1 #065f46);
    border: 1px solid rgba(134, 239, 172, 0.78);
    color: #ffffff;
}
QPushButton#sendBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #86efac, stop:1 #047857);
}
QTextBrowser#chatView {
    background-color: rgba(3, 18, 12, 238);
    border: 1.2px solid rgba(74, 222, 128, 0.52);
    color: #ecfdf5;
    selection-background-color: rgba(34, 197, 94, 0.45);
}
QTextBrowser#toolLog {
    background-color: rgba(3, 14, 9, 234);
    border: 1px solid rgba(74, 222, 128, 0.36);
    color: #bbf7d0;
}
QPlainTextEdit#inputBox {
    background-color: rgba(4, 26, 18, 234);
    color: #f0fdf4;
    border: 1.4px solid rgba(74, 222, 128, 0.52);
}
QPlainTextEdit#inputBox:focus {
    border: 1.6px solid #4ade80;
    background-color: rgba(6, 36, 24, 242);
}
QScrollBar::handle:vertical {
    background: rgba(74, 222, 128, 0.62);
}
QScrollBar::handle:vertical:hover {
    background: rgba(134, 239, 172, 0.92);
}
"""
            elif agent_on:
                next_qss = MAIN_QSS + """
QWidget#rootFrame {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(22, 4, 7, 232),
        stop:0.55 rgba(38, 6, 10, 228),
        stop:1 rgba(16, 3, 5, 238));
    border: 1.5px solid rgba(255, 86, 56, 0.78);
    border-radius: 18px;
}
QWidget#topBezel {
    background-color: rgba(28, 4, 8, 236);
    border-bottom: 1.4px solid rgba(255, 108, 52, 0.58);
}
QFrame#statusPill {
    background-color: rgba(44, 7, 11, 232);
    border: 1px solid rgba(255, 92, 62, 0.58);
}
QFrame#promptBar {
    background-color: rgba(34, 6, 10, 236);
    border: 1.5px solid rgba(255, 96, 48, 0.72);
}
QFrame#chatOverlay {
    background-color: rgba(26, 4, 8, 238);
    border: 1px solid rgba(255, 86, 60, 0.45);
}
QFrame#card {
    background-color: rgba(38, 6, 10, 232);
    border: 1px solid rgba(255, 96, 64, 0.48);
}
QPushButton {
    background-color: rgba(68, 11, 16, 212);
    color: #ffe8e0;
    border: 1px solid rgba(255, 98, 64, 0.52);
}
QPushButton:hover {
    background-color: rgba(196, 36, 36, 224);
    border-color: #ff9c42;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #b81922;
}
QPushButton#pillBtn {
    background-color: rgba(58, 10, 14, 210);
    color: #ffded4;
    border: 1px solid rgba(255, 108, 58, 0.48);
}
QPushButton#pillBtn:hover {
    background-color: rgba(176, 32, 34, 220);
    border-color: #ffaa4c;
    color: #ffffff;
}
QPushButton#toolBtn {
    background-color: rgba(66, 12, 16, 215);
    color: #ffded4;
    border: 1px solid rgba(255, 96, 56, 0.55);
}
QPushButton#toolBtn:hover {
    background-color: rgba(208, 46, 38, 225);
    border-color: #ffb24d;
    color: #ffffff;
}
QPushButton#sendBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff6d2e, stop:1 #a60a14);
    border: 1px solid rgba(255, 178, 86, 0.72);
    color: #ffffff;
}
QPushButton#sendBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff8838, stop:1 #cc1420);
}
QTextBrowser#chatView {
    background-color: rgba(22, 4, 7, 238);
    border: 1.2px solid rgba(255, 92, 58, 0.52);
    color: #ffece4;
    selection-background-color: rgba(255, 86, 48, 0.45);
}
QTextBrowser#toolLog {
    background-color: rgba(16, 3, 6, 234);
    border: 1px solid rgba(255, 82, 52, 0.36);
    color: #ffccb8;
}
QPlainTextEdit#inputBox {
    background-color: rgba(34, 6, 10, 234);
    color: #fff2ec;
    border: 1.4px solid rgba(255, 96, 58, 0.52);
}
QPlainTextEdit#inputBox:focus {
    border: 1.6px solid #ff8c3a;
    background-color: rgba(46, 8, 12, 242);
}
QScrollBar::handle:vertical {
    background: rgba(255, 92, 56, 0.62);
}
QScrollBar::handle:vertical:hover {
    background: rgba(255, 148, 56, 0.92);
}
"""
            else:
                from PySide6.QtGui import QColor as _QC

                cs = _QC(act_start)
                ce = _QC(act_end)
                next_qss = (
                    MAIN_QSS
                    + "\nQWidget#rootFrame { "
                    f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1, "
                    f"stop:0 rgba({cs.red()//3},{cs.green()//3},{cs.blue()//3},210), "
                    f"stop:1 rgba({ce.red()//2},{ce.green()//2},{ce.blue()//2},225)); "
                    f"border: 1.2px solid rgba({cs.red()},{cs.green()},{cs.blue()},115); "
                    "border-radius: 18px; }\n"
                )
            if getattr(self, "_last_root_qss", None) != next_qss:
                self._last_root_qss = next_qss
                root_w.setStyleSheet(next_qss)
                self.update()
                for child_w in root_w.findChildren(QWidget):
                    if child_w.isVisible():
                        child_w.update()
        self.mini_orb.reactor.set_watching(watching)
        self.mini_orb.reactor.set_agent_mode(bool(agent_on and not code_on))
        if hasattr(self.reactor, "set_code_mode"):
            self.reactor.set_code_mode(code_on)
        if hasattr(self.mini_orb.reactor, "set_code_mode"):
            self.mini_orb.reactor.set_code_mode(code_on)
        self.mini_orb.set_agent_active(agent_on, code_on=code_on)
        if getattr(self, "code_mode_btn", None) is not None:
            self.code_mode_btn.setText("CODE MODE: ON" if code_on else "CODE MODE: OFF")
            self.code_mode_btn.setStyleSheet(
                "background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #4ade80, stop:1 #065f46); color: #ffffff; border: 1px solid #86efac;"
                if code_on
                else ""
            )
        self.mini_orb.update_tooltip()
        if hasattr(self.quick_bar, "set_theme_mode"):
            self.quick_bar.set_theme_mode(mode_name)
        self.quick_bar.set_status(
            self.reactor.state(),
            watching,
            listen_on=listen_on,
            sound_on=sound_on,
        )
        if mode_name == "agent":
            _on_bg, _on_fg, _on_bdr = "rgba(92, 14, 18, 235)", "#ffbe8a", "#ff6b6b"
            _hi_bg, _hi_fg, _hi_bdr = "rgba(138, 20, 22, 238)", "#ffe2d8", "#ff8a5c"
        elif mode_name == "code":
            _on_bg, _on_fg, _on_bdr = "rgba(6, 56, 36, 235)", "#86efac", "#4ade80"
            _hi_bg, _hi_fg, _hi_bdr = "rgba(10, 82, 52, 238)", "#dcfce7", "#86efac"
        else:
            _on_bg, _on_fg, _on_bdr = "rgba(6, 36, 48, 225)", "#00e5ff", "rgba(0, 229, 255, 0.7)"
            _hi_bg, _hi_fg, _hi_bdr = "rgba(6, 48, 38, 235)", "#00f5a0", "rgba(0, 245, 160, 0.85)"

        if getattr(self, "listen_btn", None) is not None:
            self.listen_btn.setText("MIC LISTEN: ON" if listen_on else "MIC LISTEN: OFF")
            self.listen_btn.setStyleSheet(
                f"background-color: {_on_bg}; color: {_on_fg}; border: 1px solid {_on_bdr};"
                if listen_on
                else "background-color: rgba(48, 16, 24, 225); color: #ff8599; border: 1px solid rgba(255, 77, 109, 0.55);"
            )
        if getattr(self, "_top_mic_pill", None) is not None:
            from .ui_icons import make_vector_icon

            self._top_mic_pill.setText("Microphone open" if listen_on else "Microphone closed")
            self._top_mic_pill.setIcon(make_vector_icon("mic" if listen_on else "mic_off", "#ffffff" if listen_on else "#ff99a8", 13))
            self._top_mic_pill.setStyleSheet(
                f"background-color: {_on_bg}; color: #ffffff; border: 1px solid {_on_bdr}; border-radius: 14px;"
                if listen_on
                else "background-color: rgba(42, 16, 26, 220); color: #ff99a8; border: 1px solid rgba(255, 92, 112, 0.55); border-radius: 14px;"
            )
        if getattr(self, "sound_btn", None) is not None:
            self.sound_btn.setText("SOUND: ON" if sound_on else "SOUND: OFF")
            self.sound_btn.setStyleSheet(
                f"background-color: {_hi_bg}; color: {_hi_fg}; border: 1px solid {_hi_bdr};"
                if sound_on
                else ""
            )
        if getattr(self, "mic_btn", None) is not None:
            self.mic_btn.setEnabled(listen_on and not self._busy)
        mode_lbl = self.config.screen_watch_mode.upper()
        self.watch_btn.setText(f"{mode_lbl} WATCH: ON" if watching else "WATCH: OFF")
        self.watch_btn.setStyleSheet(
            (
                f"background-color: {_on_bg}; color: {_on_fg}; border: 1px solid {_on_bdr};"
                if mode_name in ("agent", "code")
                else "background-color: rgba(48, 36, 8, 220); color: #ffd147; border: 1px solid rgba(255, 190, 26, 0.72);"
            )
            if watching
            else ""
        )
        if getattr(self, "agent_mode_btn", None) is not None:
            all_on = bool(agent_on and full_pc and self.config.allow_pc_control)
            self.agent_mode_btn.setText("AGENT MODE: ON (SKYDIVE)" if all_on else ("AGENT MODE: ON" if agent_on else "AGENT MODE: OFF"))
            self.agent_mode_btn.setStyleSheet(
                "background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #ff6b6b, stop:1 #8e0000); color: #ffffff; border: 1px solid #ff9c8a;"
                if (all_on or agent_on)
                else ""
            )
        if getattr(self, "agent_task_bar", None) is not None:
            if agent_on and not self.agent_task_bar.isVisible():
                self.agent_task_bar.reset_idle(planning=self._busy)
                self.agent_task_bar.set_panel_visible(True)
            elif not agent_on and self.agent_task_bar.isVisible():
                self.agent_task_bar.set_panel_visible(False)
        if getattr(self, "scope_btn", None) is not None:
            self.scope_btn.setText("SCOPE: FULL PC" if full_pc else "SCOPE: FOLDER")
            self.scope_btn.setStyleSheet(
                f"background-color: {_on_bg}; color: {_on_fg}; border: 1px solid {_on_bdr};"
                if full_pc
                else ""
            )
        if getattr(self, "pc_control_btn", None) is not None:
            pc_on = bool(self.config.allow_pc_control)
            self.pc_control_btn.setText("PC CURSOR: ON" if pc_on else "PC CURSOR: OFF")
            self.pc_control_btn.setStyleSheet(
                f"background-color: {_hi_bg}; color: {_hi_fg}; border: 1px solid {_hi_bdr};"
                if pc_on
                else ""
            )
        pet_on = bool(getattr(self.config, "typing_pet_enabled", False))
        if getattr(self, "key_pet_btn", None) is not None:
            self.key_pet_btn.setText("KEY PET: ON" if pet_on else "KEY PET: OFF")
            self.key_pet_btn.setStyleSheet(
                f"background-color: {_on_bg}; color: {_on_fg}; border: 1px solid {_on_bdr};"
                if pet_on
                else ""
            )
        if getattr(self, "_tray_watch_action", None) is not None:
            self._tray_watch_action.setChecked(watching)

    def _toggle_typing_pet(self) -> None:
        self.config.typing_pet_enabled = not bool(getattr(self.config, "typing_pet_enabled", False))
        save_config(self.config)
        self._apply_typing_pet_state()
        self._sync_watch_ui()
        state = "ON" if self.config.typing_pet_enabled else "OFF"
        self._append_tool_log("typing_pet", f"Desktop Typing Pet & Virtual Keyboard set to {state}")

    def _apply_typing_pet_state(self) -> None:
        enabled = bool(getattr(self.config, "typing_pet_enabled", False))
        if enabled:
            self._key_pet_listener.start()
            if self.mini_orb.isVisible():
                self.typing_pet.animate_show(self.mini_orb.pos())
        else:
            self._key_pet_listener.stop()
            self.typing_pet.animate_hide()

    def _on_watch_snapshot(self, label: str) -> None:
        if not self._busy:
            self.status_footer.setText(f"WATCHING // {label[:70]}")

    # ------------------------------------------------------------------
    # Frameless dragging, click ripple & window open/close animations
    # ------------------------------------------------------------------
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        starfield = getattr(self, "_starfield", None)
        if starfield is not None:
            starfield.setGeometry(self.rect())
            starfield.lower()
        overlay = getattr(self, "_click_overlay", None)
        if overlay is not None:
            overlay.setGeometry(self.rect())
            overlay.raise_()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not getattr(self, "_shown_once", False):
            self._shown_once = True
            self._play_open_anim()

    def _play_open_anim(self) -> None:
        self._collapsing = False
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
        self.setWindowOpacity(0.0)
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(260)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = anim
        anim.start()
        overlay = getattr(self, "_click_overlay", None)
        if overlay is not None:
            overlay.setGeometry(self.rect())
            overlay.trigger_sweep(opening=True)

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            # Spawn holographic click ripple on any click inside the main HUD window
            overlay = getattr(self, "_click_overlay", None)
            if overlay is not None and self.isVisible() and isinstance(obj, QWidget) and obj.window() is self:
                local_pt = self.mapFromGlobal(event.globalPosition().toPoint())
                overlay.spawn(local_pt)

            if obj is getattr(self, "_top_bezel", None) and event.button() == Qt.MouseButton.LeftButton:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return False
        elif obj is getattr(self, "_top_bezel", None) and event.type() == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
            if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
                self.move(event.globalPosition().toPoint() - self._drag_offset)
                return False
        elif obj is getattr(self, "_top_bezel", None) and event.type() == QEvent.Type.MouseButtonRelease:
            self._drag_offset = None
        return super().eventFilter(obj, event)

    def _collapse_to_orb(self) -> None:
        if getattr(self, "_collapsing", False):
            return
        self._collapsing = True
        self.mini_orb.reactor.set_state(self.reactor.state())
        self.mini_orb.reactor.set_watching(self.screen_watcher.is_watching())

        from PySide6.QtCore import QPointF, QRectF

        src_rect = QRectF(self.geometry())
        orb_pos = self.mini_orb.pos()
        target_pt = QPointF(orb_pos.x() + 84.0, orb_pos.y() + 50.0)
        code_on = bool(getattr(self.config, "code_mode", False))
        agent_on = bool(getattr(self.config, "agent_mode", False))
        if code_on:
            ts, te = "#4ade80", "#065f46"
        else:
            ts = getattr(self.config, "agent_theme_start" if agent_on else "normal_theme_start", "#38bdf8")
            te = getattr(self.config, "agent_theme_end" if agent_on else "normal_theme_end", "#0d47a1")

        self.hide()

        def _finish_collapse() -> None:
            self._collapsing = False
            self.setWindowOpacity(1.0)
            self.mini_orb.animate_show()
            if getattr(self.config, "typing_pet_enabled", False):
                self._key_pet_listener.start()
                self.typing_pet.anchor_below(self.mini_orb.pos())
                self.typing_pet.animate_show()

        try:
            from .startup_splash import KaulCollapseToOrbSplash

            splash = KaulCollapseToOrbSplash(
                source_rect=src_rect,
                target_pt=target_pt,
                on_finished=_finish_collapse,
                theme_start=ts,
                theme_end=te,
            )
            self._collapse_splash = splash
            splash.start()
        except Exception:
            _finish_collapse()

    def _restore_from_orb(self) -> None:
        self.quick_bar.animate_hide()
        self.typing_pet.animate_hide()
        self.mini_orb.animate_hide()
        self._shown_once = True
        self.setWindowOpacity(0.0)
        if getattr(self, "_is_fullscreen", True):
            self.showFullScreen()
        else:
            self.showNormal()
        self.raise_()
        self.activateWindow()
        self._play_open_anim()

    def _quit_app(self) -> None:
        if getattr(self, "_shutting_down", False):
            return
        self._shutting_down = True
        self._quitting = True
        self.hide()
        if getattr(self, "mini_orb", None) is not None:
            self.mini_orb.hide()
        if getattr(self, "quick_bar", None) is not None:
            self.quick_bar.hide()
        if getattr(self, "typing_pet", None) is not None:
            self.typing_pet.hide()

        _did_quit = {"done": False}

        def _do_quit() -> None:
            if _did_quit["done"]:
                return
            _did_quit["done"] = True
            try:
                self.close()
            except Exception:
                pass
            app_inst = QApplication.instance()
            if app_inst is not None:
                rel = getattr(app_inst, "_release_single_instance", None)
                if callable(rel):
                    try:
                        rel()
                    except Exception:
                        pass
                try:
                    app_inst.processEvents()
                except Exception:
                    pass
                app_inst.quit()
            # Ensure no lingering background hook/audio thread keeps KAUL.exe alive on Windows
            os._exit(0)

        try:
            from .startup_splash import KaulShutdownSplash

            code_on = bool(getattr(self.config, "code_mode", False))
            agent_on = bool(getattr(self.config, "agent_mode", False))
            if code_on:
                ts, te = "#4ade80", "#065f46"
            else:
                ts = getattr(self.config, "agent_theme_start" if agent_on else "normal_theme_start", "#38bdf8")
                te = getattr(self.config, "agent_theme_end" if agent_on else "normal_theme_end", "#0d47a1")

            splash = KaulShutdownSplash(on_finished=_do_quit, theme_start=ts, theme_end=te)
            self._shutdown_splash = splash
            splash.start()
            # Safety fallback so the app can never stay hidden/stuck if the splash timer stalls
            QTimer.singleShot(2500, _do_quit)
        except Exception:
            _do_quit()

    # ------------------------------------------------------------------
    # Telemetry & Badges
    # ------------------------------------------------------------------
    def _update_telemetry(self) -> None:
        now_dt = datetime.now()
        if getattr(self, "clock_time_label", None) is not None:
            self.clock_time_label.setText(now_dt.strftime("%H:%M:%S"))
        if getattr(self, "clock_date_label", None) is not None:
            self.clock_date_label.setText(now_dt.strftime("%Y.%m.%d"))

        if not self.isVisible():
            return  # Keep CPU ~0% when collapsed to Orb!

        sampler = getattr(self, "_telemetry_sampler", None)
        if sampler is None:
            return
        data = sampler.sample()
        cpu = data["cpu_pct"]
        mem = data["mem_pct"]
        drv_pct = data["primary_drive_pct"]
        drv_free = data["primary_drive_free_gb"]
        drv_name = data["primary_drive_name"]
        state_str = self.reactor.state()
        core_load = 82.0 if state_str in ("THINKING", "SCANNING", "EXECUTING") else (48.0 if state_str in ("LISTENING", "SPEAKING") else max(12.0, cpu * 0.65))

        if getattr(self, "mini_rings", None) is not None:
            self.mini_rings.set_values(cpu, mem, core_load, drv_pct)
        if getattr(self, "big_core_ring", None) is not None:
            self.big_core_ring.set_value(max(10.0, 100.0 - cpu * 0.35), "INTEGRITY")
        if getattr(self, "cpu_bar", None) is not None:
            self.cpu_bar.set_value(cpu, f"{cpu:.0f}%", warn_amber=(cpu >= 85.0))
        if getattr(self, "mem_bar", None) is not None:
            self.mem_bar.set_value(mem, f"{mem:.0f}%", warn_amber=(mem >= 85.0))
        if getattr(self, "gpu_bar", None) is not None:
            self.gpu_bar.set_value(core_load, state_str, warn_amber=(state_str == "SCANNING"))
        if getattr(self, "drive_bar", None) is not None:
            self.drive_bar.set_value(drv_pct, f"{int(drv_free)} GB free", warn_amber=(drv_free < 20.0 or drv_pct >= 85.0))
        if getattr(self, "cores_3d", None) is not None:
            self.cores_3d.set_loads(data["cores"])
        if getattr(self, "storage_3d", None) is not None:
            self.storage_3d.set_drives(data["drives"])
        if getattr(self, "_storage_panel", None) is not None:
            total_free = sum(d[2] for d in data["drives"])
            self._storage_panel.set_right_text(f"{int(total_free)} GB free")
        if getattr(self, "today_alert_label", None) is not None:
            if drv_free < 25.0:
                self.today_alert_label.setText(f"⚠ Only {int(drv_free)} GB free on Drive {drv_name}")
                self.today_alert_label.setStyleSheet(
                    "color: #ffd479; background-color: rgba(54, 34, 10, 185); "
                    "border: 1px solid rgba(246, 200, 95, 0.72); border-radius: 4px; "
                    "padding: 4px 7px; font-size: 10px;"
                )
            else:
                self.today_alert_label.setText(
                    f"● Drive {drv_name}: {int(drv_free)} GB free  •  CPU {cpu:.0f}%"
                )
                self.today_alert_label.setStyleSheet(
                    "color: #9ff5d4; background-color: rgba(12, 34, 52, 175); "
                    "border: 1px solid rgba(72, 168, 232, 0.45); border-radius: 4px; "
                    "padding: 4px 7px; font-size: 10px;"
                )
        if getattr(self, "accounts_grid", None) is not None:
            self.accounts_grid.set_status("Ollama", self.config.provider.upper(), True)
        self.telemetry_label.setText(
            f"Down {data['down_kbs']:.0f} KB/s   |   Up {data['up_kbs']:.0f} KB/s"
        )

    def _set_status(self, state: str) -> None:
        self.reactor.set_state(state)
        self.mini_orb.reactor.set_state(state)
        if getattr(self, "voice_wave", None) is not None:
            self.voice_wave.set_state(state)
        if getattr(self, "voice_state_label", None) is not None:
            friendly = {
                "NOMINAL": "Ready — Ctrl+Shift+J from any app",
                "LISTENING": "Listening to your voice...",
                "SPEAKING": "Speaking reply...",
                "THINKING": "Thinking...",
                "SCANNING": "Scanning screen...",
                "EXECUTING": "Executing tool action...",
                "ERROR": "Alert — check transcript",
            }.get(state.upper(), state)
            self.voice_state_label.setText(friendly)
        self.quick_bar.set_status(
            state,
            self.screen_watcher.is_watching(),
            listen_on=bool(self.config.listen_enabled),
            sound_on=bool(self.config.voice_enabled),
        )
        self.status_footer.setText(f"SYSTEM STATE // {state}  •  F11 Fullscreen  •  Ctrl+Shift+J Quick Ask")

    def _refresh_model_badge(self) -> None:
        if self.config.is_local_provider():
            key_state = "LOCAL"
        else:
            key_state = "KEY OK" if self.config.api_key else "NO KEY"
        self.model_badge.setText(f"{self.config.provider.upper()} • {self.config.model} • {key_state}")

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
        ts = datetime.now().strftime("%H:%M")
        is_right = align == "right"
        accent_border = f"border-right:3px solid {color};" if is_right else f"border-left:3px solid {color};"
        bubble_bg = "rgba(18, 42, 68, 0.72)" if is_right else "rgba(8, 22, 40, 0.78)"
        meta_align = "right" if is_right else "left"
        block = (
            f'<div style="margin:10px 4px; text-align:{align};">'
            f'<div style="font-size:10px; letter-spacing:0.8px; margin-bottom:4px; text-align:{meta_align};">'
            f'<span style="font-weight:bold; color:{color};">{html.escape(sender)}</span>'
            f'&nbsp;<span style="color:#5e8ca8; font-size:9px;">{ts}</span></div>'
            f'<div style="display:inline-block; background-color:{bubble_bg}; '
            f'border:1px solid rgba(110, 200, 245, 0.16); {accent_border} '
            f'border-radius:10px; padding:10px 14px; color:#eaf8ff; text-align:left; '
            f'line-height:1.48; font-size:13px;">'
            f'{escaped}</div></div>'
        )
        self.chat_view.append(block)
        sb = self.chat_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _append_system_banner(self, text: str) -> None:
        escaped = html.escape(text)
        self.chat_view.append(
            f'<div style="margin:8px 4px; padding:6px 12px; text-align:center; '
            f'border-radius:999px; border:1px solid rgba(56, 189, 248, 0.28); '
            f'background-color:rgba(10, 132, 255, 0.12); color:#e8f3ff; '
            f'font-size:11px; letter-spacing:0.4px;">'
            f'<span style="color:#38bdf8; font-weight:bold;">K.A.U.L.</span>'
            f'&nbsp;&bull;&nbsp;{escaped}</div>'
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
    def _play_pixel_assemble(self, target_rect, on_reveal=None, reveal_at: float = 0.62) -> bool:
        if not bool(getattr(self.config, "window_rift_anim_enabled", True)):
            return False
        try:
            from PySide6.QtCore import QPointF, QRectF
            from .startup_splash import KaulPixelAssembleSplash

            sender = self.sender()
            if isinstance(sender, QWidget):
                g = sender.mapToGlobal(sender.rect().center())
                origin = QPointF(g.x(), g.y())
            else:
                origin = QPointF(self.x() + self.width() * 0.5, self.y() + self.height() * 0.5)
            code_on = bool(getattr(self.config, "code_mode", False))
            agent_on = bool(getattr(self.config, "agent_mode", False))
            if code_on:
                ts, te = "#4ade80", "#065f46"
            else:
                ts = getattr(self.config, "agent_theme_start" if agent_on else "normal_theme_start", "#38bdf8")
                te = getattr(self.config, "agent_theme_end" if agent_on else "normal_theme_end", "#0d47a1")
            splash = KaulPixelAssembleSplash(
                origin,
                QRectF(target_rect),
                theme_start=ts,
                theme_end=te,
                on_reveal=on_reveal,
                reveal_at=reveal_at,
            )
            self._assemble_splash = splash
            splash.start()
            return True
        except Exception:
            return False

    def _open_settings(self) -> None:
        was_hud_visible = self.isVisible()
        dlg = SettingsDialog(self.config, parent=self if was_hud_visible else None, icon_path=self._icon_path)
        self._settings_dlg = dlg

        def _on_settings_accepted() -> None:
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

        dlg.accepted.connect(_on_settings_accepted)

        # Measure real rendered size so the space rift & particles cover the entire Settings window
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QApplication

        dlg.adjustSize()
        sh = dlg.sizeHint()
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 720)
        dw = min(max(sh.width(), 680), avail.width() - 40)
        dh = min(max(sh.height(), 560), avail.height() - 40)
        if was_hud_visible:
            cx = self.x() + (self.width() - dw) // 2
            cy = self.y() + (self.height() - dh) // 2
        else:
            cx = avail.x() + (avail.width() - dw) // 2
            cy = avail.y() + (avail.height() - dh) // 2
        cx = max(avail.left() + 8, min(cx, avail.right() - dw - 8))
        cy = max(avail.top() + 8, min(cy, avail.bottom() - dh - 8))
        target_rect = QRect(cx, cy, dw, dh)
        dlg.setGeometry(target_rect)

        def _reveal_dlg() -> None:
            dlg.open()
            dlg.raise_()
            dlg.activateWindow()

        if not self._play_pixel_assemble(target_rect, on_reveal=_reveal_dlg, reveal_at=0.62):
            _reveal_dlg()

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
            webbrowser.open(safe_url, new=0)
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
            "Upload PDF, Document, or Image for K.A.U.L.",
            self.config.workspace_dir or str(Path.home()),
            "All Supported (*.pdf *.txt *.md *.docx *.csv *.json *.py *.js *.ts *.html *.xml *.log *.yaml *.yml *.png *.jpg *.jpeg *.webp *.bmp);;"
            "PDF & Docs (*.pdf *.txt *.md *.docx *.csv *.json);;"
            "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*.*)",
        )
        if not path:
            return
        p = Path(path)
        suf = p.suffix.lower()
        if suf not in (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            try:
                if suf == ".docx":
                    import zipfile
                    import xml.etree.ElementTree as ET

                    with zipfile.ZipFile(str(p)) as zf:
                        xml_data = zf.read("word/document.xml")
                    root = ET.fromstring(xml_data)
                    doc_text = " ".join(t.text or "" for t in root.iter() if t.tag.endswith("}t"))
                else:
                    doc_text = p.read_text(encoding="utf-8", errors="replace")
                self._attached_doc_text = doc_text[:10000]
                self._attached_doc_name = p.name
                self.attach_thumb.setText(suf.lstrip(".").upper()[:4] or "DOC")
                self.attach_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.attach_info.setText(f"DOC: {p.name} ({len(doc_text)} chars)")
                self.attach_bar.setVisible(True)
                self._append_tool_log("upload_doc", f"{p.name} ({len(doc_text)} chars)")
            except Exception as exc:
                QMessageBox.warning(self, "Document Load Failed", str(exc))
            return
        if suf == ".pdf":
            try:
                from pypdf import PdfReader  # type: ignore

                reader = PdfReader(str(p))
                total_pages = len(reader.pages)
                chunks: List[str] = []
                extracted_imgs: List[Dict[str, Any]] = []
                for idx, page in enumerate(reader.pages[:25], start=1):
                    txt = (page.extract_text() or "").strip()
                    if txt:
                        chunks.append(f"--- Page {idx} ---\n{txt}")
                    if len(extracted_imgs) < 6:
                        try:
                            for img in getattr(page, "images", []) or []:
                                data = getattr(img, "data", None)
                                if data and len(data) < 4_000_000:
                                    extracted_imgs.append({"src": getattr(img, "name", f"page_{idx}"), "data": bytes(data)})
                                if len(extracted_imgs) >= 6:
                                    break
                        except Exception:
                            pass
                pdf_text = "\n\n".join(chunks).strip() or f"(PDF '{p.name}' has {total_pages} page(s) with no selectable text.)"
                self._attached_doc_text = pdf_text[:8000]
                self._attached_doc_name = p.name
                self.attach_thumb.setText("PDF")
                self.attach_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.attach_info.setText(f"WATCHING PDF: {p.name} ({total_pages} pages)")
                self.attach_bar.setVisible(True)
                self._show_web_results(
                    {
                        "kind": "page",
                        "query": f"PDF: {p.name} ({total_pages} pages)",
                        "url": p.as_uri(),
                        "results": [{"title": p.name, "url": p.as_uri(), "snippet": f"{total_pages} pages"}],
                        "images": extracted_imgs,
                        "text": pdf_text,
                    }
                )
                self._append_tool_log("watch_pdf", f"{p.name} ({total_pages} pages)")
            except Exception as exc:
                QMessageBox.warning(self, "PDF Load Failed", str(exc))
            return

        try:
            cap = load_image_file(path)
            self._set_attachment(cap.base64_jpeg, f"Image: {p.name}", cap.jpeg_bytes)
            self._show_web_results(
                {
                    "kind": "page",
                    "query": f"Image: {p.name}",
                    "url": p.as_uri(),
                    "results": [{"title": p.name, "url": p.as_uri(), "snippet": f"{cap.width}x{cap.height}"}],
                    "images": [{"src": p.name, "data": cap.jpeg_bytes}],
                    "text": f"Image file: {path} ({cap.width}x{cap.height})",
                }
            )
            self._append_tool_log("watch_image", path)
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
        self._attached_doc_text = ""
        self._attached_doc_name = ""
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
                f"Speak Every Reply ENABLED ({self.config.tts_engine}: {self.config.piper_voice_en})",
            )
        save_config(self.config)
        self._sync_watch_ui()

    def _voice_listen(self) -> None:
        if not self.config.listen_enabled:
            self._append_system_banner("Microphone listening is OFF. Click MIC LISTEN: OFF to enable it.")
            return
        if self._busy or self.voice.is_speaking():
            return
        self._set_status("LISTENING")
        self.mic_btn.setEnabled(False)
        lang = self.config.voice_chat_lang
        w_model = getattr(self.config, "whisper_model", "tiny")
        s_eng = getattr(self.config, "stt_engine", "sensevoice")
        self._finish_speech_event.clear()
        if getattr(self, "mini_orb", None) is not None:
            self.mini_orb.set_cantonese_caption("Listening (粵/普/EN)...")
        if getattr(self, "quick_bar", None) is not None:
            self.quick_bar.set_cantonese_caption("Listening (粵/普/EN)...")

        def _worker() -> None:
            try:
                text = listen_once(
                    language=lang,
                    whisper_model=w_model,
                    on_level=lambda lv: self.mic_level_changed.emit(lv),
                    finish_speech_event=self._finish_speech_event,
                    stt_engine=s_eng,
                )
                self.voice_transcribed.emit(text)
            except Exception as exc:
                self.voice_failed.emit(str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _stop_and_listen(self) -> None:
        """Stop JARVIS talking immediately, say 'At your service, Sir', and start listening."""
        self.voice.stop()
        self.interrupt_btn.setEnabled(False)
        self._tts_done_event.set()
        self.config.listen_enabled = True
        self._sync_watch_ui()

        def _say_and_listen() -> None:
            self._tts_done_event.clear()
            self.voice.speak_async(
                "At your service, Sir.",
                voice_name=self.config.jarvis_voice,
                engine=self.config.tts_engine,
                auto_lang=False,
                piper_voice_en=getattr(self.config, "piper_voice_en", "en_GB-alan-medium"),
                translate_to_en=False,
                config=self.config,
                on_done=lambda: self.tts_finished.emit(),
            )
            self._tts_done_event.wait(timeout=4.0)
            if not self._live_chat_active:
                QTimer.singleShot(50, self._voice_listen)

        threading.Thread(target=_say_and_listen, name="JarvisStopAndListen", daemon=True).start()

    def _run_mode_transition(self, prev_mode: str, next_mode: str, apply_cb, on_finished=None) -> None:
        """Play full-window space-rift pixel transition: expand into Agent/Code, absorb back for Normal."""
        try:
            from .startup_splash import KaulModeTransitionSplash

            splash = KaulModeTransitionSplash(
                target_mode=next_mode,
                prev_mode=prev_mode,
                on_midpoint=apply_cb,
                on_finished=on_finished,
            )
            self._mode_transition_splash = splash
            splash.start()
        except Exception:
            apply_cb()
            if on_finished is not None:
                try:
                    on_finished()
                except Exception:
                    pass

    def _schedule_code_launcher(self, delay_ms: int = 900) -> None:
        def _maybe_open() -> None:
            if bool(getattr(self.config, "code_mode", False)):
                self._open_code_app_launcher()

        QTimer.singleShot(max(0, int(delay_ms)), _maybe_open)

    def _cycle_mode(self) -> None:
        """3-way cycle on Small Orb: NORMAL -> AGENT -> CODE -> NORMAL."""
        agent_on = bool(getattr(self.config, "agent_mode", False))
        code_on = bool(getattr(self.config, "code_mode", False))
        if code_on:
            # CODE -> NORMAL (absorbs green particles back into rift)
            self.config.code_mode = False
            self.config.agent_mode = False
            save_config(self.config)
            if getattr(self.mini_orb, "code_review", None) is not None:
                self.mini_orb.code_review.hide()
            self._append_system_banner("Switched to NORMAL Mode.")
            self._run_mode_transition("code", "normal", self._sync_watch_ui)
        elif agent_on:
            # AGENT -> CODE (expands green particles across window + vertical sword rift)
            self.config.agent_mode = False
            self.config.code_mode = True
            save_config(self.config)
            self._append_system_banner("Switched to CODE MODE.")

            def _apply_code() -> None:
                self._sync_watch_ui()
                if hasattr(self.reactor, "replay_code_rift"):
                    self.reactor.replay_code_rift()
                if hasattr(self.mini_orb.reactor, "replay_code_rift"):
                    self.mini_orb.reactor.replay_code_rift()

            # Wait until transition + sword rift animation are clearly visible before opening launcher
            self._run_mode_transition(
                "agent",
                "code",
                _apply_code,
                on_finished=lambda: self._schedule_code_launcher(900),
            )
        else:
            # NORMAL -> AGENT (expands red particles across window + horizontal eye rift)
            self.config.code_mode = False
            self.config.agent_mode = True
            save_config(self.config)
            self._append_system_banner("Switched to AGENT Mode.")

            def _apply_agent() -> None:
                self._sync_watch_ui()
                if hasattr(self.reactor, "replay_agent_rift"):
                    self.reactor.replay_agent_rift()
                if hasattr(self.mini_orb.reactor, "replay_agent_rift"):
                    self.mini_orb.reactor.replay_agent_rift()

            self._run_mode_transition("normal", "agent", _apply_agent)

    def _toggle_code_mode(self) -> None:
        """Toggle Coding Agent Mode: full-window green rift transition, collapses to Small Orb, opens launcher."""
        if getattr(self.config, "code_mode", False):
            self.config.code_mode = False
            save_config(self.config)
            if getattr(self.mini_orb, "code_review", None) is not None:
                self.mini_orb.code_review.hide()
            self._append_system_banner("CODE MODE turned OFF.")
            self._run_mode_transition("code", "normal", self._sync_watch_ui)
            return

        prev_m = "agent" if getattr(self.config, "agent_mode", False) else "normal"
        self.config.agent_mode = False
        self.config.code_mode = True
        save_config(self.config)
        self._append_system_banner("CODE MODE ENABLED — switching to Small Orb Code Version.")

        was_hud_visible = self.isVisible()

        def _apply_code_on() -> None:
            self._sync_watch_ui()
            if hasattr(self.mini_orb.reactor, "replay_code_rift"):
                self.mini_orb.reactor.replay_code_rift()
            if was_hud_visible:
                self._collapse_to_orb()

        # Let green transition + HUD collapse + Small Orb vertical sword rift play before opening launcher
        delay_after = 1150 if was_hud_visible else 850
        self._run_mode_transition(
            prev_m,
            "code",
            _apply_code_on,
            on_finished=lambda: self._schedule_code_launcher(delay_after),
        )

    def _open_code_app_launcher(self) -> None:
        """Tear open a centered pixel space rift and reveal CodeAppLauncherDialog only after the rift opens."""
        from PySide6.QtCore import QPointF, QRectF
        from .code_mode import CodeAppLauncherDialog
        from .startup_splash import KaulPixelAssembleSplash

        dlg = CodeAppLauncherDialog(
            custom_apps=getattr(self.config, "coding_apps", []),
            on_open_settings=self._open_settings,
        )
        self._code_launcher = dlg
        dlg.adjustSize()

        def _reveal_code_dlg() -> None:
            dlg.show()
            dlg.raise_()
            dlg.activateWindow()

        if not bool(getattr(self.config, "window_rift_anim_enabled", True)):
            _reveal_code_dlg()
            return

        cx = dlg.x() + dlg.width() * 0.5
        cy = dlg.y() + dlg.height() * 0.5
        splash = KaulPixelAssembleSplash(
            QPointF(cx, cy),
            QRectF(dlg.geometry()),
            theme_start="#4ade80",
            theme_end="#065f46",
            on_reveal=_reveal_code_dlg,
            reveal_at=0.65,
        )
        self._code_rift_splash = splash
        splash.start()

    def _toggle_code_window(self) -> None:
        """Open or hide the independent CODE WINDOW from the tiny button beside CODE DESK on Small Orb."""
        orb = getattr(self, "mini_orb", None)
        if orb is None or getattr(orb, "code_review", None) is None:
            return
        cw = orb.code_review
        if not getattr(self, "_code_scan_connected", False):
            self._code_scan_connected = True
            cw.scan_requested.connect(self._on_code_window_scan)
        if cw.isVisible():
            cw.hide()
            return
        cw.anchor_above(orb.pos(), orb.width())
        cw.show()
        cw.raise_()

    def _poll_code_app_visibility(self) -> None:
        """Show/hide independent CODE WINDOW strictly when Code Mode is ON & a coding app is focused (independent of Small Orb)."""
        orb = getattr(self, "mini_orb", None)
        if orb is None or getattr(orb, "code_review", None) is None:
            return
        cw = orb.code_review
        if not getattr(self, "_code_scan_connected", False):
            self._code_scan_connected = True
            cw.scan_requested.connect(self._on_code_window_scan)
        if not bool(getattr(self.config, "code_mode", False)):
            cw.hide()
            return
        from .code_mode import get_foreground_window_title, is_coding_window_title

        title = get_foreground_window_title()
        # Keep visible if user is actively in a coding app OR interacting with CODE WINDOW itself
        if not is_coding_window_title(title, getattr(self.config, "coding_apps", [])) and title != "CODE WINDOW":
            return
        if not cw.isVisible():
            cw.anchor_above(orb.pos(), orb.width())
            cw.show()
            cw.raise_()

    def _on_code_window_scan(self) -> None:
        from .code_mode import get_foreground_window_title

        if self._code_review_busy:
            return
        title = get_foreground_window_title() or "Active Code App"
        orb = getattr(self, "mini_orb", None)
        if orb is not None and getattr(orb, "code_review", None) is not None:
            orb.code_review.set_scanning(True)
            orb.code_review.show()
            orb.code_review.raise_()
        self._run_code_review_async(title)

    def _run_code_review_async(self, app_title: str) -> None:
        self._code_review_busy = True

        def _worker() -> None:
            review_text = ""
            try:
                img_b64 = self.screen_watcher.capture_once() if getattr(self, "screen_watcher", None) is not None else None
                prompt = (
                    f"The user is currently coding in '{app_title}'. "
                    "Briefly review the visible code in 3 short bullet points (Traditional Chinese): "
                    "1) 正確的部分  2) 錯誤/問題位置  3) 需要修改的建議."
                )
                if img_b64:
                    resp = self.ai.chat_once(prompt, image_b64=img_b64)
                else:
                    resp = self.ai.chat_once(prompt)
                review_text = str(resp or "").strip()
            except Exception as exc:
                review_text = f"掃描暫時失敗: {exc}"
            finally:
                self._code_review_busy = False

            def _apply() -> None:
                orb = getattr(self, "mini_orb", None)
                if orb is not None and getattr(orb, "code_review", None) is not None:
                    orb.code_review.set_review(review_text, app_title)
                    orb.code_review.show()
                    orb.code_review.raise_()

            QTimer.singleShot(0, _apply)

        threading.Thread(target=_worker, name="KaulCodeReview", daemon=True).start()

    def _current_mode_key(self) -> str:
        if bool(getattr(self.config, "code_mode", False)):
            return "code"
        if bool(getattr(self.config, "agent_mode", False)):
            return "agent"
        return "normal"

    def _trigger_periodic_thought(self) -> None:
        """Every 10 minutes, pop a tiny <=20-char caring/focus thought from KAUL, Demon, or Sword Spirit."""
        if getattr(self, "_thought_busy", False):
            return
        self._thought_busy = True
        mode = self._current_mode_key()
        base_url = str(getattr(self.config, "base_url", "") or "").strip().rstrip("/")
        api_key = str(getattr(self.config, "api_key", "") or "").strip()
        model = str(getattr(self.config, "model", "") or "").strip()

        def _worker() -> None:
            text = ""
            try:
                from .code_mode import get_foreground_window_title
                from .thought_bubble import build_thought_prompt, clamp_thought_text, pick_fallback_thought

                win_title = get_foreground_window_title() or ""
                if base_url and model:
                    sys_p, usr_p = build_thought_prompt(mode, win_title)
                    headers = {"Content-Type": "application/json"}
                    if api_key:
                        headers["Authorization"] = f"Bearer {api_key}"
                    endpoint = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
                    payload = {
                        "model": model,
                        "messages": [
                            {"role": "system", "content": sys_p},
                            {"role": "user", "content": usr_p},
                        ],
                        "max_tokens": 48,
                        "temperature": 0.85,
                    }
                    import requests as _req

                    resp = _req.post(endpoint, headers=headers, json=payload, timeout=12)
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices") or []
                        if choices:
                            raw = (choices[0].get("message") or {}).get("content") or ""
                            text = clamp_thought_text(str(raw))
                if not text:
                    text = pick_fallback_thought(mode)
            except Exception:
                from .thought_bubble import pick_fallback_thought

                text = pick_fallback_thought(mode)
            finally:
                self._thought_busy = False

            if text:
                self.thought_ready.emit(mode, text)

        threading.Thread(target=_worker, name="KaulThoughtBubble", daemon=True).start()

    def _on_thought_ready(self, mode: str, text: str) -> None:
        bubble = getattr(self, "_thought_bubble", None)
        if bubble is None:
            return
        orb = getattr(self, "mini_orb", None)
        anchor = orb if (orb is not None and orb.isVisible()) else (self if self.isVisible() else orb)
        bubble.show_thought(mode, text, anchor_widget=anchor)

    def _cancel_current_operation(self) -> None:
        """One-click cancel: stop AI/thinking, voice, listening, web window, and say just 'Canceled.'"""
        self._cancelled_turn = True
        evt = getattr(self, "_turn_cancel_event", None)
        if evt is not None:
            evt.set()
        self.voice.stop()
        self._tts_done_event.set()
        self._finish_speech_event.set()
        self._busy = False
        self.send_btn.setEnabled(True)
        self.scan_btn.setEnabled(True)
        self.interrupt_btn.setEnabled(False)
        self._set_status("NOMINAL")

        # Hide/close Web Results window if open
        web_win = getattr(self, "_web_results_win", None)
        if web_win is not None:
            try:
                web_win.hide()
            except Exception:
                pass

        # Clear thinking / task bars & show "Canceled."
        if getattr(self, "agent_task_bar", None) is not None:
            try:
                self.agent_task_bar.reset_idle(planning=False)
            except Exception:
                pass
        if getattr(self, "quick_bar", None) is not None:
            try:
                self.quick_bar.set_thinking("")
                self.quick_bar.show_reply("Canceled.")
            except Exception:
                pass
        if getattr(self, "voice_chat_widget", None) is not None:
            self.voice_chat_widget.set_ai_reply("Canceled.")
        if getattr(self, "_voice_chat_pop_widget", None) is not None:
            self._voice_chat_pop_widget.set_ai_reply("Canceled.")

        self._append_chat("K.A.U.L.", "Canceled.", "#38bdf8", "rgba(10,132,255,0.14)")
        self._append_tool_log("cancel", "Canceled.")

        if self.config.voice_enabled:
            self.voice.speak_async(
                "Canceled.",
                voice_name=self.config.jarvis_voice,
                engine=self.config.tts_engine,
                auto_lang=False,
                piper_voice_en=getattr(self.config, "piper_voice_en", "en_GB-alan-medium"),
                translate_to_en=False,
                config=self.config,
                on_done=lambda: self.tts_finished.emit(),
            )

    def _finish_speaking_now(self) -> None:
        """Remind JARVIS that the user finished speaking so recording stops & transcribes immediately."""
        self._finish_speech_event.set()

    def _on_voice_text(self, text: str) -> None:
        self.mic_btn.setEnabled(bool(self.config.listen_enabled) and not self._busy)
        self._on_mic_level(0.0)
        self._set_status("NOMINAL")
        if text:
            if getattr(self, "voice_chat_widget", None) is not None:
                self.voice_chat_widget.set_user_speech(text)
            if getattr(self, "_voice_chat_pop_widget", None) is not None:
                self._voice_chat_pop_widget.set_user_speech(text)
            if getattr(self, "mini_orb", None) is not None:
                self.mini_orb.set_cantonese_caption(text)
            if getattr(self, "quick_bar", None) is not None:
                self.quick_bar.set_cantonese_caption(text)
            self.input_box.setPlainText(text)
            self._send_message()

    def _on_voice_error(self, message: str) -> None:
        self.mic_btn.setEnabled(bool(self.config.listen_enabled) and not self._busy)
        self._on_mic_level(0.0)
        self._set_status("NOMINAL")
        self._append_system_banner(f"Voice input unavailable: {message}")

    def _on_tts_finished(self) -> None:
        self._tts_done_event.set()
        self.interrupt_btn.setEnabled(self.voice.is_speaking())
        if not self._busy:
            self._set_status("NOMINAL")

    def _toggle_live_chat(self) -> None:
        if self._live_chat_active:
            self._live_chat_active = False
            self._live_chat_stop.set()
            self.live_chat_btn.setText("LIVE CHAT: OFF")
            self.live_chat_btn.setStyleSheet("")
            if getattr(self, "voice_chat_widget", None) is not None:
                self.voice_chat_widget.set_live_active(False)
            if getattr(self, "_voice_chat_pop_widget", None) is not None:
                self._voice_chat_pop_widget.set_live_active(False)
            if hasattr(self.reactor, "set_voice_chat_active"):
                self.reactor.set_voice_chat_active(False)
            if hasattr(self.mini_orb.reactor, "set_voice_chat_active"):
                self.mini_orb.reactor.set_voice_chat_active(False)
            self._append_system_banner("Live Voice Chat stopped.")
            return

        self._live_chat_active = True
        self._live_chat_stop.clear()
        self.config.listen_enabled = True
        self.config.voice_enabled = True
        self.config.speak_english_translate = True
        save_config(self.config)
        self._sync_watch_ui()
        self.live_chat_btn.setText("LIVE CHAT: ON")
        self.live_chat_btn.setStyleSheet("color: #ffffff; border-color: #38bdf8; background-color: rgba(10, 132, 255, 195);")
        if getattr(self, "voice_chat_widget", None) is not None:
            self.voice_chat_widget.set_live_active(True)
        if getattr(self, "_voice_chat_pop_widget", None) is not None:
            self._voice_chat_pop_widget.set_live_active(True)
        if hasattr(self.reactor, "set_voice_chat_active"):
            self.reactor.set_voice_chat_active(True)
        if hasattr(self.mini_orb.reactor, "set_voice_chat_active"):
            self.mini_orb.reactor.set_voice_chat_active(True)
        self._append_system_banner("Live Voice Chat ON (SenseVoice 粵/普/EN) — speak anytime; K.A.U.L. stops if you interrupt.")
        threading.Thread(target=self._live_chat_loop, name="KaulLiveChat", daemon=True).start()

    def _live_chat_loop(self) -> None:
        from .voice import wait_with_barge_in

        while self._live_chat_active and not self._live_chat_stop.is_set():
            if self.voice.is_speaking():
                # Barge-in: if user starts speaking while JARVIS talks, stop JARVIS immediately!
                wait_with_barge_in(
                    stop_event=self._live_chat_stop,
                    is_speaking_cb=self.voice.is_speaking,
                    on_barge_in=lambda: (self.voice.stop(), self._tts_done_event.set()),
                )
                continue
            if self._busy:
                self._live_chat_stop.wait(0.2)
                continue
            try:
                lang = self.config.voice_chat_lang or "yue-Hant-HK"
                if lang == "auto":
                    lang = "yue-Hant-HK"
                w_model = getattr(self.config, "whisper_model", "tiny")
                s_eng = getattr(self.config, "stt_engine", "sensevoice")
                self._finish_speech_event.clear()
                text = listen_once(
                    timeout=6,
                    phrase_time_limit=14,
                    language=lang,
                    whisper_model=w_model,
                    on_level=lambda lv: self.mic_level_changed.emit(lv),
                    stop_event=self._live_chat_stop,
                    prefer_google=True,
                    finish_speech_event=self._finish_speech_event,
                    stt_engine=s_eng,
                )
                if not self._live_chat_active or self._live_chat_stop.is_set():
                    break
                if text and text.strip():
                    self._tts_done_event.clear()
                    self.voice_transcribed.emit(text.strip())
                    # Wait briefly for AI reply, then monitor barge-in while speaking
                    self._live_chat_stop.wait(0.5)
                    while (self._busy or self.voice.is_speaking()) and self._live_chat_active and not self._live_chat_stop.is_set():
                        if self.voice.is_speaking():
                            wait_with_barge_in(
                                stop_event=self._live_chat_stop,
                                is_speaking_cb=self.voice.is_speaking,
                                on_barge_in=lambda: (self.voice.stop(), self._tts_done_event.set()),
                            )
                            break
                        self._live_chat_stop.wait(0.15)
            except Exception as exc:
                self.voice_failed.emit(str(exc))
                self._live_chat_active = False
                break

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
    def _on_quick_bar_file_dropped(self, file_path: str) -> None:
        p = Path(file_path)
        if not p.exists() or not p.is_file():
            return
        ext = p.suffix.lower()
        if ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}:
            try:
                import base64

                b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                self._attached_image_b64 = b64
                self._attached_image_desc = p.name
                self._append_tool_log("file_relay", f"Attached image from QuickAsk drop: {p.name}")
            except Exception as exc:
                self._append_tool_log("file_relay", f"Image read failed: {exc}")
            self._send_quick_command(f"Please analyze this image file: {p.name}")
            return
        # Document / text / code / PDF / generic file analysis
        self._append_tool_log("file_relay", f"Analyzing dropped file: {p.name}")
        snippet = ""
        try:
            if ext in {".txt", ".md", ".py", ".js", ".ts", ".json", ".csv", ".log", ".html", ".css", ".yml", ".yaml", ".xml", ".ini"}:
                snippet = p.read_text(encoding="utf-8", errors="ignore")[:3000]
            elif ext == ".pdf":
                try:
                    import pypdf  # type: ignore

                    reader = pypdf.PdfReader(str(p))
                    snippet = "\n".join((pg.extract_text() or "") for pg in reader.pages[:4])[:3000]
                except Exception:
                    snippet = ""
        except Exception:
            snippet = ""
        if snippet.strip():
            self._send_quick_command(f"Please analyze the file '{p.name}' ({p}):\n\n{snippet}")
        else:
            self._send_quick_command(f"Please inspect and summarize the file '{p.name}' located at {p}.")

    def _send_quick_command(self, text: str) -> None:
        """Handle a prompt typed into the floating Quick Ask Bar beside the orb."""
        self._dispatch_user_prompt(text)

    def _send_message(self) -> None:
        text = self.input_box.toPlainText().strip()
        has_doc = bool(getattr(self, "_attached_doc_text", ""))
        if not text and not self._attached_image_b64 and not has_doc:
            return
        if not text and self._attached_image_b64:
            text = "Analyze what is on my screen and help me with it."
        elif not text and has_doc:
            text = f"Summarize and explain {getattr(self, '_attached_doc_name', 'this PDF')}."
        self.input_box.clear()
        self._dispatch_user_prompt(text)

    def _dispatch_user_prompt(self, text: str) -> None:
        if self._busy:
            return
        self._web_used_in_turn = False
        self._last_user_prompt = text
        if text.startswith("/") and self._handle_slash_command(text):
            return
        if getattr(self, "agent_task_bar", None) is not None and self.config.agent_mode:
            self.agent_task_bar.reset_idle(planning=True)
            if not self.agent_task_bar.isVisible():
                self.agent_task_bar.set_panel_visible(True)
        if getattr(self, "chat_overlay", None) is not None and not self.chat_overlay.isVisible():
            self.chat_overlay.setVisible(True)
            self.chat_toggle_btn.setText("HIDE LOG")
        img_b64 = self._attached_image_b64
        img_desc = self._attached_image_desc
        doc_text = getattr(self, "_attached_doc_text", "")
        doc_name = getattr(self, "_attached_doc_name", "")
        self._clear_attachment()

        # Low-CPU Smart Watch: only take fresh screenshot / cached OCR right when asking a question
        want_smart_capture = (
            self.screen_watcher.is_watching()
            and self.config.screen_watch_mode in ("smart", "periodic")
            and not img_b64
            and not doc_text
        )
        badge = f"\n[Attached: {img_desc}]" if img_b64 else (f"\n[Attached PDF: {doc_name}]" if doc_text else "")
        display_user = text + badge
        self._append_chat("YOU", display_user, "#ffb800", "rgba(255,184,0,0.08)", align="right")
        if getattr(self, "session_store", None) is not None and getattr(self.config, "active_session_id", ""):
            self.session_store.append_event(self.config.active_session_id, "message", "user", display_user)

        prompt_for_ai = f"[Attached PDF: {doc_name}]\n{doc_text}\n\nUser request: {text}" if doc_text else text

        self._cancelled_turn = False
        self._busy = True
        self.send_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self._set_status("THINKING")

        history_snapshot = list(self.history)
        cfg_snapshot = JarvisConfig.from_dict(self.config.to_dict())

        if getattr(self, "_turn_cancel_event", None) is None:
            self._turn_cancel_event = threading.Event()
        self._turn_cancel_event.clear()
        cancel_evt = self._turn_cancel_event

        def _on_double_esc(_reason: str) -> None:
            cancel_evt.set()
            QTimer.singleShot(0, self._cancel_current_operation)

        def _worker() -> None:
            interrupt_mon = None
            try:
                from .input_interrupt import UserInterruptMonitor

                interrupt_mon = UserInterruptMonitor(on_interrupt=_on_double_esc, yield_on_user_input=False)
                interrupt_mon.start()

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

                client = JarvisAIClient(cfg_snapshot, cancel_event=cancel_evt)
                client.session_store = getattr(self, "session_store", None)
                client.on_telemetry = lambda s: self.telemetry_updated.emit(s)
                reply = client.run_turn(
                    history=history_snapshot,
                    user_text=prompt_for_ai,
                    image_b64_jpeg=active_img,
                    executor=self.executor,
                    on_status=lambda s: self.status_changed.emit(s),
                    on_tool_log=lambda n, r: self.tool_logged.emit(n, r),
                    extra_context=watch_context,
                    on_thinking=lambda t: self.thinking_updated.emit(t),
                )
                self.history.append({"role": "user", "content": text})
                self.history.append({"role": "assistant", "content": reply})
                if getattr(self, "session_store", None) is not None and getattr(self.config, "active_session_id", ""):
                    self.session_store.append_event(self.config.active_session_id, "message", "assistant", reply)
                self.assistant_replied.emit(reply)
            except Exception as exc:
                self.assistant_failed.emit(str(exc))
            finally:
                if interrupt_mon is not None:
                    interrupt_mon.stop()

        threading.Thread(target=_worker, daemon=True).start()

    def _split_first_sentence(self, text: str) -> Tuple[str, bool]:
        import re as _re

        clean = (text or "").strip()
        if not clean:
            return clean, False
        parts = [p.strip() for p in _re.split(r"(?<=[。！？.!?])\s+|\n+", clean) if p.strip()]
        if len(parts) > 1 or len(clean) > 165:
            first = parts[0] if parts else clean[:160]
            if len(first) > 165:
                first = first[:160].rstrip() + "..."
            return first, True
        return clean, False

    def _on_assistant_reply(self, reply: str) -> None:
        if getattr(self, "_cancelled_turn", False):
            self._busy = False
            self.send_btn.setEnabled(True)
            self.scan_btn.setEnabled(True)
            return
        self._busy = False
        self.send_btn.setEnabled(True)
        self.scan_btn.setEnabled(True)
        self._set_status("NOMINAL")

        short_reply, has_more = self._split_first_sentence(reply)
        if getattr(self, "_web_used_in_turn", False) and getattr(self, "_web_results_win", None) is not None:
            self._web_results_win.set_conclusion(reply)

        self._append_chat("K.A.U.L.", short_reply, "#38bdf8", "rgba(10,132,255,0.14)")
        if getattr(self, "voice_chat_widget", None) is not None:
            self.voice_chat_widget.set_ai_reply(short_reply)
        if getattr(self, "_voice_chat_pop_widget", None) is not None:
            self._voice_chat_pop_widget.set_ai_reply(short_reply)
        if self.config.memory_enabled:
            from .memory import save_chat_history

            save_chat_history(self.history)
        if self.quick_bar.isVisible() or not self.isVisible():
            self.quick_bar.show_reply(short_reply)
            if not self.quick_bar.isVisible():
                self.quick_bar.show_near(self.mini_orb.pos() if self.mini_orb.isVisible() else None)
        if self.config.voice_enabled:
            self._set_status("SPEAKING")
            self.interrupt_btn.setEnabled(True)
            pref_cn = "zh" if ("mandarin" in self.config.preferred_language.lower() or self.config.voice_chat_lang.startswith("zh-")) else "yue"
            self.voice.speak_async(
                short_reply,
                voice_name=self.config.jarvis_voice,
                engine=self.config.tts_engine,
                auto_lang=self.config.voice_auto_lang,
                cantonese_voice=self.config.jarvis_voice_zh_hk,
                mandarin_voice=self.config.jarvis_voice_zh_cn,
                preferred_chinese=pref_cn,
                piper_voice_en=getattr(self.config, "piper_voice_en", "en_GB-alan-medium"),
                piper_voice_zh=getattr(self.config, "piper_voice_zh", "zh_CN-huayan-medium"),
                translate_to_en=bool(getattr(self.config, "speak_english_translate", True)),
                config=self.config,
                on_done=lambda: self.tts_finished.emit(),
            )

    def _on_assistant_error(self, error_msg: str) -> None:
        if getattr(self, "_cancelled_turn", False):
            self._busy = False
            self._tts_done_event.set()
            self.send_btn.setEnabled(True)
            self.scan_btn.setEnabled(True)
            return
        self._busy = False
        self._tts_done_event.set()
        self.send_btn.setEnabled(True)
        self.scan_btn.setEnabled(True)
        self._set_status("ERROR")
        self._append_chat("SYSTEM ALERT", error_msg, "#ff5c5c", "rgba(255,77,77,0.12)")
        if self.quick_bar.isVisible() or not self.isVisible():
            self.quick_bar.show_reply(f"Alert: {error_msg}")
        QTimer.singleShot(2500, lambda: self._set_status("NOMINAL") if not self._busy else None)

    def _interrupt_live(self) -> None:
        if self.voice.is_speaking():
            self.voice.stop()
            self.interrupt_btn.setEnabled(False)
            if not self._busy:
                self._set_status("NOMINAL")

    def closeEvent(self, event) -> None:
        # Stay alive as small floating J.A.R.V.I.S. companion orb unless explicitly quitting!
        if not self._quitting and self.config.keep_in_tray_on_close:
            event.ignore()
            self._collapse_to_orb()
            return
        self._live_chat_active = False
        self._live_chat_stop.set()
        self.voice.stop()
        self._hotkey.stop()
        self._key_pet_listener.stop()
        self.screen_watcher.stop()
        if getattr(self, "scheduler", None) is not None:
            self.scheduler.stop()
        self.ai_cursor.close()
        self.quick_bar.close()
        self.typing_pet.close()
        self.mini_orb.close()
        if getattr(self, "tray_icon", None) is not None:
            self.tray_icon.hide()
        app_inst = QApplication.instance()
        if app_inst is not None:
            rel = getattr(app_inst, "_release_single_instance", None)
            if callable(rel):
                try:
                    rel()
                except Exception:
                    pass
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # DeepSeek Harness (dsh) UI Controls, Sessions, Trajectory, Plugins, MCP, Slash Commands
    # ------------------------------------------------------------------

    def _on_telemetry_updated(self, summary: str) -> None:
        if getattr(self, "telemetry_pill", None) is not None:
            self.telemetry_pill.setText(summary)

    def _on_thinking_updated(self, text: str) -> None:
        if not getattr(self.config, "agent_mode", False):
            if getattr(self, "quick_bar", None) is not None:
                self.quick_bar.set_thinking("")
            return
        if getattr(self, "agent_task_bar", None) is not None:
            self.agent_task_bar.set_thinking(text)
        if getattr(self, "quick_bar", None) is not None:
            self.quick_bar.set_thinking(text)

    def _speak_any_text(self, text: str) -> None:
        self._set_status("SPEAKING")
        self.interrupt_btn.setEnabled(True)
        pref_cn = "zh" if ("mandarin" in self.config.preferred_language.lower() or self.config.voice_chat_lang.startswith("zh-")) else "yue"
        self.voice.speak_async(
            text,
            voice_name=self.config.jarvis_voice,
            engine=self.config.tts_engine,
            auto_lang=self.config.voice_auto_lang,
            cantonese_voice=self.config.jarvis_voice_zh_hk,
            mandarin_voice=self.config.jarvis_voice_zh_cn,
            preferred_chinese=pref_cn,
            piper_voice_en=getattr(self.config, "piper_voice_en", "en_GB-alan-medium"),
            piper_voice_zh=getattr(self.config, "piper_voice_zh", "zh_CN-huayan-medium"),
            translate_to_en=bool(getattr(self.config, "speak_english_translate", True)),
            config=self.config,
            on_done=lambda: self.tts_finished.emit(),
        )

    def _on_schedule_triggered(self, name: str, prompt: str) -> None:
        self._append_system_banner(f"Scheduled job '{name}' triggered: {prompt}")
        if not self._busy:
            self._dispatch_user_prompt(prompt)

    def _handle_schedule_action(self, action: str, args: Dict[str, Any]) -> str:
        if action == "add":
            job = self.scheduler.add_job(
                name=str(args.get("name", "Scheduled Task")),
                prompt=str(args.get("prompt", "")),
                interval_sec=int(args.get("interval_sec", 300) or 300),
            )
            return f"Scheduled job '{job.name}' (id={job.id}) every {job.interval_sec}s."
        if action == "list":
            jobs = self.scheduler.list_jobs()
            if not jobs:
                return "No active scheduled jobs."
            return "\n".join(f"- [{j.id}] {j.name} (every {j.interval_sec}s, runs={j.runs}): {j.prompt}" for j in jobs)
        if action == "cancel":
            ok = self.scheduler.cancel_job(str(args.get("job_id", "")))
            return "Cancelled scheduled job." if ok else "Scheduled job ID not found."
        return "Unknown schedule action."

    def _run_subagent_sync(self, task: str, mode: str = "minimal") -> str:
        sub_cfg = JarvisConfig.from_dict(self.config.to_dict())
        sub_cfg.harness_mode = mode if mode in ("minimal", "standard") else "minimal"
        sub_cfg.agent_mode = True
        sub_cfg.active_session_id = ""
        sub_client = JarvisAIClient(sub_cfg)
        return sub_client.run_turn(
            history=[],
            user_text=task,
            image_b64_jpeg=None,
            executor=self.executor,
            on_tool_log=lambda n, r: self.tool_logged.emit(f"sub:{n}", r),
        )

    def _handle_slash_command(self, raw: str) -> bool:
        parts = raw.strip().split(None, 1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd == "/compact":
            self._compact_current_session()
            return True
        if cmd == "/fork":
            self._fork_current_session()
            return True
        if cmd == "/export":
            self._export_current_session(arg or "markdown")
            return True
        if cmd == "/trajectory":
            self._open_trajectory_dialog()
            return True
        if cmd == "/clear":
            self._clear_chat()
            return True
        if cmd == "/mode" and arg.lower() in ("standard", "ptc", "minimal", "creator"):
            self._set_harness_mode(arg.lower())
            return True
        if cmd == "/sandbox" and arg.lower() in ("read_only", "workspace_write", "full_access"):
            self._set_sandbox_policy(arg.lower())
            return True
        if cmd == "/say" and arg:
            self._append_system_banner(f"Speaking: {arg}")
            self._speak_any_text(arg)
            return True
        if cmd == "/goal" and arg:
            self.config.agent_mode = True
            self._sync_watch_ui()
            save_config(self.config)
            self._dispatch_user_prompt(arg)
            return True
        return False

    def _set_harness_mode(self, mode: str) -> None:
        self.config.harness_mode = mode
        save_config(self.config)
        self.harness_mode_btn.setText(f"MODE: {mode.upper()} ▾")
        self._append_system_banner(f"Harness mode switched to {mode.upper()}.")

    def _set_sandbox_policy(self, policy: str) -> None:
        self.config.sandbox_policy = policy
        if policy == "full_access":
            self.config.full_pc_access = True
        elif policy == "workspace_write":
            self.config.full_pc_access = False
        save_config(self.config)
        self.sandbox_btn.setText(f"SANDBOX: {policy.replace('_write', '').upper()} ▾")
        self._append_system_banner(f"Sandbox policy set to {policy}.")

    def _open_harness_mode_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu
        from .harness import HARNESS_MODES

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        cur = getattr(self.config, "harness_mode", "standard")
        for mid, meta in HARNESS_MODES.items():
            act = QAction(f"{'✓ ' if cur == mid else ''}{meta['label']} — {meta['desc'][:44]}", self)
            act.triggered.connect(lambda _=False, m=mid: self._set_harness_mode(m))
            menu.addAction(act)
        menu.exec(self.harness_mode_btn.mapToGlobal(self.harness_mode_btn.rect().bottomLeft()))

    def _open_sandbox_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu
        from .harness import SANDBOX_POLICIES

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        cur = getattr(self.config, "sandbox_policy", "workspace_write")
        for pid, meta in SANDBOX_POLICIES.items():
            act = QAction(f"{'✓ ' if cur == pid else ''}{meta['label']}", self)
            act.triggered.connect(lambda _=False, p=pid: self._set_sandbox_policy(p))
            menu.addAction(act)
        menu.exec(self.sandbox_btn.mapToGlobal(self.sandbox_btn.rect().bottomLeft()))

    def _open_plugins_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu
        from .harness import HARNESS_PLUGINS

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        disabled = set(getattr(self.config, "disabled_plugins", []) or [])
        for pid, meta in HARNESS_PLUGINS.items():
            act = QAction(f"{meta['label']} ({len(meta['tools'])} tools)", self)
            act.setCheckable(True)
            act.setChecked(pid not in disabled)
            act.triggered.connect(lambda checked, p=pid: self._toggle_harness_plugin(p, checked))
            menu.addAction(act)
        menu.exec(self.plugins_btn.mapToGlobal(self.plugins_btn.rect().bottomLeft()))

    def _toggle_harness_plugin(self, plugin_id: str, enabled: bool) -> None:
        disabled = list(getattr(self.config, "disabled_plugins", []) or [])
        if enabled and plugin_id in disabled:
            disabled.remove(plugin_id)
        elif not enabled and plugin_id not in disabled:
            disabled.append(plugin_id)
        self.config.disabled_plugins = disabled
        save_config(self.config)

    def _open_sessions_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        act_new = QAction("+ New Session", self)
        act_new.triggered.connect(self._new_harness_session)
        act_fork = QAction("⑂ Fork Current Session (/fork)", self)
        act_fork.triggered.connect(self._fork_current_session)
        act_cmp = QAction("🗜 Compact Context (/compact)", self)
        act_cmp.triggered.connect(self._compact_current_session)
        act_exp = QAction("📤 Export Markdown (/export)", self)
        act_exp.triggered.connect(lambda: self._export_current_session("markdown"))
        for a in (act_new, act_fork, act_cmp, act_exp):
            menu.addAction(a)
        menu.addSeparator()
        for sess in self.session_store.list_sessions(limit=10):
            sid = sess["id"]
            mark = "● " if sid == self.config.active_session_id else ""
            a = QAction(f"{mark}{sess['title'][:36]} ({sess.get('event_count', 0)} ev)", self)
            a.triggered.connect(lambda _=False, s=sid: self._resume_harness_session(s))
            menu.addAction(a)
        menu.exec(self.sessions_btn.mapToGlobal(self.sessions_btn.rect().bottomLeft()))

    def _new_harness_session(self) -> None:
        sid = self.session_store.create_session(
            mode=getattr(self.config, "harness_mode", "standard"),
            workspace=self.config.workspace_dir,
        )
        self.config.active_session_id = sid
        save_config(self.config)
        self.history.clear()
        self.chat_view.clear()
        self._append_system_banner(f"Started new Harness session: {sid}")

    def _resume_harness_session(self, sid: str) -> None:
        self.config.active_session_id = sid
        save_config(self.config)
        self.history = self.session_store.to_chat_history(sid)
        self.chat_view.clear()
        for m in self.history:
            who = "YOU" if m["role"] == "user" else "K.A.U.L."
            col = "#ffb800" if m["role"] == "user" else "#00e5ff"
            bg = "rgba(255,184,0,0.08)" if m["role"] == "user" else "rgba(0,229,255,0.09)"
            self._append_chat(who, m["content"], col, bg, align="right" if m["role"] == "user" else "left")
        self._append_system_banner(f"Resumed session {sid} ({len(self.history)} messages).")

    def _fork_current_session(self) -> None:
        new_id = self.session_store.fork_session(self.config.active_session_id)
        self.config.active_session_id = new_id
        save_config(self.config)
        self._append_system_banner(f"Forked into new session {new_id}.")

    def _compact_current_session(self) -> None:
        if len(self.history) <= 4:
            self._append_system_banner("Context is already compact.")
            return
        summary = " | ".join(f"{m['role']}: {m['content'][:90]}" for m in self.history[:-2])[:1500]
        self.session_store.compact_session(self.config.active_session_id, summary)
        self.history = [{"role": "assistant", "content": f"[COMPACTED CONTEXT]\n{summary}"}] + self.history[-2:]
        self._append_system_banner("Session context compacted (/compact).")

    def _export_current_session(self, fmt: str = "markdown") -> None:
        from PySide6.QtWidgets import QFileDialog

        ext = "json" if fmt == "json" else "md"
        path, _ = QFileDialog.getSaveFileName(self, "Export Harness Session", f"jarvis_session_{self.config.active_session_id}.{ext}")
        if not path:
            return
        content = self.session_store.export_session(self.config.active_session_id, fmt=fmt)
        Path(path).write_text(content, encoding="utf-8")
        self._append_system_banner(f"Exported session to {path}.")

    def _open_trajectory_dialog(self) -> None:
        from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Harness Trajectory — {self.config.active_session_id}")
        dlg.resize(740, 520)
        dlg.setStyleSheet("background: #061422; color: #dff6ff;")
        lay = QVBoxLayout(dlg)
        view = QTextBrowser()
        view.setStyleSheet("background: #030b14; color: #bceeff; font-family: Consolas; font-size: 11px; border: 1px solid #00e5ff;")
        events = self.session_store.get_events(self.config.active_session_id)
        lines = []
        for ev in events:
            ts = time.strftime("%H:%M:%S", time.localtime(ev["ts"]))
            if ev["event_type"] == "tool":
                lines.append(
                    f"[{ts}] TOOL {ev['tool_name']} ({ev['duration_ms']}ms)\n"
                    f"  args: {ev['tool_args'][:300]}\n"
                    f"  result: {ev['tool_result'][:400]}\n"
                )
            else:
                lines.append(f"[{ts}] {ev['role'].upper()} ({ev['event_type']}): {ev['content'][:500]}\n")
        view.setPlainText("\n".join(lines) if lines else "No trajectory events recorded in this session yet.")
        lay.addWidget(view)
        dlg.exec()

    def _open_mcp_menu(self) -> None:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QInputDialog, QMenu

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #071828; color: #d8f6ff; border: 1px solid #00e5ff; font: 11px 'Segoe UI'; }"
            "QMenu::item:selected { background: rgba(0, 229, 255, 65); }"
        )
        act_add = QAction("+ Add Streamable HTTP MCP Server...", self)
        def _add_http() -> None:
            name, ok1 = QInputDialog.getText(self, "Add MCP Server", "Server name (e.g. demo):")
            if not ok1 or not name.strip():
                return
            url, ok2 = QInputDialog.getText(self, "Add MCP Server", "Streamable HTTP endpoint URL:")
            if not ok2 or not url.strip():
                return
            servers = list(getattr(self.config, "mcp_servers", []) or [])
            servers.append({"name": name.strip(), "transport": "streamable-http", "url": url.strip()})
            self.config.mcp_servers = servers
            save_config(self.config)
            self._append_system_banner(f"Added MCP server '{name.strip()}' ({url.strip()}).")
        act_add.triggered.connect(_add_http)
        menu.addAction(act_add)
        servers = getattr(self.config, "mcp_servers", []) or []
        if servers:
            menu.addSeparator()
            for srv in servers:
                sname = str(srv.get("name", "unnamed"))
                a = QAction(f"Remove '{sname}' ({srv.get('url', srv.get('command', ''))})", self)
                def _rm(_=False, target=sname) -> None:
                    self.config.mcp_servers = [s for s in self.config.mcp_servers if s.get("name") != target]
                    save_config(self.config)
                a.triggered.connect(_rm)
                menu.addAction(a)
        menu.exec(self.mcp_btn.mapToGlobal(self.mcp_btn.rect().bottomLeft()))

