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
QPushButton:pressed {
    background-color: rgba(34, 108, 166, 255);
    border-color: #bff2ff;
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
        hide_btn.clicked.connect(self.animate_hide)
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
        on_toggle_typing_pet: Optional[Callable[[], None]] = None,
        is_typing_pet_cb: Optional[Callable[[], bool]] = None,
        on_orb_moved: Optional[Callable[[QPoint], None]] = None,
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
        self._on_toggle_typing_pet = on_toggle_typing_pet
        self._is_typing_pet_cb = is_typing_pet_cb or (lambda: False)
        self._on_orb_moved = on_orb_moved

        self._drag_pos: Optional[QPoint] = None
        self._moved = False
        self._hovered = False
        self._angle = 0.0
        self._pulse = 0.0
        self._click_ripples: list = []

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(112, 124)

        # Classic Iron Man Arc Reactor centered inside the new holographic orb bezel
        self.reactor = ArcReactorWidget(self, size=74, show_label=False)
        self.reactor.setFixedSize(74, 74)
        self.reactor.move(19, 13)
        self.update_tooltip()

        self._orb_timer = QTimer(self)
        self._orb_timer.setInterval(36)
        self._orb_timer.timeout.connect(self._tick_orb)
        self._orb_timer.start()

        # Default to bottom-right corner of primary screen
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(geo.right() - 132, geo.bottom() - 148)

    def _tick_orb(self) -> None:
        if not self.isVisible():
            return
        st = self.reactor.state()
        fast = st in ("THINKING", "EXECUTING", "SPEAKING", "SCANNING", "LISTENING")
        self._angle = (self._angle + (1.8 if fast else 0.55)) % 360.0
        self._pulse = (self._pulse + (0.14 if fast else 0.06)) % (math.pi * 2.0)
        if self._click_ripples:
            self._click_ripples = [t + 0.085 for t in self._click_ripples if t + 0.085 < 1.0]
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
        base = QColor(STATE_COLORS.get(st, STATE_COLORS["NOMINAL"]))
        if st == "NOMINAL" and getattr(self.reactor, "_agent_on", False):
            base = QColor(STATE_COLORS["AGENT"])
        pulse = (math.sin(self._pulse) + 1.0) * 0.5

        cx, cy = 56.0, 50.0
        outer_r = 45.0

        # Subtle outer holographic aura
        aura = QRadialGradient(QPointF(cx, cy), outer_r * 1.18)
        aura.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), int(46 + pulse * 30)))
        aura.setColorAt(0.68, QColor(base.red(), base.green(), base.blue(), 20 if not self._hovered else 42))
        aura.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(aura)
        p.drawEllipse(QPointF(cx, cy), outer_r * 1.18, outer_r * 1.18)

        # Octagonal dark-glass bezel behind the Arc Reactor
        oct_path = QPainterPath()
        for i in range(8):
            ang = math.radians(i * 45.0 + 22.5)
            px = cx + math.cos(ang) * outer_r
            py = cy + math.sin(ang) * outer_r
            if i == 0:
                oct_path.moveTo(px, py)
            else:
                oct_path.lineTo(px, py)
        oct_path.closeSubpath()

        glass = QLinearGradient(cx, cy - outer_r, cx, cy + outer_r)
        glass.setColorAt(0.0, QColor(12, 30, 50, 224))
        glass.setColorAt(0.5, QColor(6, 16, 30, 218))
        glass.setColorAt(1.0, QColor(4, 10, 20, 232))
        p.fillPath(oct_path, glass)

        rim_alpha = 235 if self._hovered else 175
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), rim_alpha), 1.5 if self._hovered else 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(oct_path)

        # Rotating orbital telemetry ticks + 3 glowing arc segments
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle)
        for i in range(24):
            major = i % 3 == 0
            a = math.radians(i * 15.0)
            r1 = 36.5 if major else 38.0
            r2 = 40.5
            p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 165 if major else 65), 1.2 if major else 0.8))
            p.drawLine(QPointF(math.cos(a) * r1, math.sin(a) * r1), QPointF(math.cos(a) * r2, math.sin(a) * r2))
        arc_pen = QPen(QColor(base.red(), base.green(), base.blue(), 215), 2.0)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(arc_pen)
        arc_rect = QRectF(-41.5, -41.5, 83.0, 83.0)
        for k in range(3):
            p.drawArc(arc_rect, int((k * 120 + 12) * 16), int(42 * 16))
        p.restore()

        # Crisp micro corner brackets framing the orb
        b_col = QColor(150, 230, 255, 225 if self._hovered else 145)
        p.setPen(QPen(b_col, 1.3))
        bx, by, bl = 48.0, 44.0, 8.0
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = cx + sx * bx, cy + sy * by
                p.drawLine(QPointF(x0, y0), QPointF(x0 - sx * bl, y0))
                p.drawLine(QPointF(x0, y0), QPointF(x0, y0 - sy * bl))

        # Bottom chamfered status pill with J.A.R.V.I.S. / state + 3 live LED dots
        pill = QRectF(12.0, 96.0, 88.0, 22.0)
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

        p.fillPath(pp, QColor(6, 17, 30, 232))
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 190 if self._hovered else 145), 1.1))
        p.drawPath(pp)

        # Tiny vertical connector from orb to pill
        p.drawLine(QPointF(cx, cy + outer_r - 2.0), QPointF(cx, pill.top()))

        # Live status text
        label = "J.A.R.V.I.S." if st == "NOMINAL" else st[:10]
        p.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        p.setPen(QColor(220, 246, 255, 240))
        p.drawText(QRectF(pill.left() + 6, pill.top() + 1, pill.width() - 34, pill.height() - 2), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

        # 3 micro LED indicators: Mic Listen | Voice Chat | Sound
        led_states = [
            (self._is_listen_cb(), QColor(72, 208, 255)),
            (self._is_voice_chat_cb(), QColor(0, 245, 160)),
            (self._is_sound_cb(), QColor(246, 200, 95)),
        ]
        p.setPen(Qt.PenStyle.NoPen)
        for idx, (on, led_col) in enumerate(led_states):
            lx = pill.right() - 24.0 + idx * 8.0
            ly = pill.center().y()
            if on:
                p.setBrush(QColor(led_col.red(), led_col.green(), led_col.blue(), 90))
                p.drawEllipse(QPointF(lx, ly), 4.2, 4.2)
                p.setBrush(led_col)
                p.drawEllipse(QPointF(lx, ly), 2.3, 2.3)
            else:
                p.setBrush(QColor(58, 90, 112, 160))
                p.drawEllipse(QPointF(lx, ly), 2.0, 2.0)

        # Expanding holographic click ripple around the orb
        if self._click_ripples:
            p.setBrush(Qt.BrushStyle.NoBrush)
            for t in self._click_ripples:
                ease = 1.0 - (1.0 - t) ** 3
                rad = 24.0 + ease * 30.0
                alpha = int((1.0 - t) * 230)
                p.setPen(QPen(QColor(135, 240, 255, alpha), 1.8))
                p.drawEllipse(QPointF(cx, cy), rad, rad)

    def animate_show(self) -> None:
        prev = getattr(self, "_fade_anim", None)
        if prev is not None:
            try:
                prev.stop()
            except Exception:
                pass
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
        anim.setDuration(150)
        anim.setStartValue(self.windowOpacity())
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        anim.finished.connect(self.hide)
        self._fade_anim = anim
        anim.start()

    def update_tooltip(self) -> None:
        w = "WATCHING SCREEN" if self._is_watching_cb() else "WATCH PAUSED"
        vc = "ON" if self._is_voice_chat_cb() else "OFF"
        mic = "ON" if self._is_listen_cb() else "MUTED"
        snd = "ON" if self._is_sound_cb() else "OFF"
        tip = (
            f"J.A.R.V.I.S. ({w})\n"
            f"Voice Chat: {vc}  |  Mic: {mic}  |  Sound: {snd}\n"
            "• Click: Quick Ask Bar (Ctrl+Shift+J)\n"
            "• Double-Click: Open Full HUD\n"
            "• Right-Click: Companion Menu\n"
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
            self._moved = False
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            self._moved = True
            if self._on_orb_moved:
                self._on_orb_moved(self.pos())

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
