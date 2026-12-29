"""Modular HUD widgets & pop-out windows: PC Spec & Usage, 5-Day Yuen Long Weather, Network, Notes, Chrono."""

from __future__ import annotations

import platform
import subprocess
import sys
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .config import APP_DIR

NOTES_FILE = APP_DIR / "hud_notes.txt"

_POPOUT_QSS = """
QFrame#popShell {
    background: rgba(4, 16, 28, 240);
    border: 1px solid rgba(0, 229, 255, 155);
    border-radius: 10px;
}
QLabel { color: #d8f6ff; font: 11px 'Segoe UI'; }
QLabel#popTitle { color: #8ff3ff; font: bold 12px 'Segoe UI'; letter-spacing: 2px; }
QPushButton {
    background: rgba(0, 229, 255, 28);
    color: #bff6ff;
    border: 1px solid rgba(0, 229, 255, 130);
    border-radius: 4px;
    padding: 3px 9px;
    font: bold 10px 'Segoe UI';
}
QPushButton:hover { background: rgba(0, 229, 255, 68); }
QProgressBar {
    background: rgba(0, 35, 52, 180);
    border: 1px solid rgba(0, 229, 255, 70);
    border-radius: 3px;
    height: 10px;
    text-align: right;
    color: #bff6ff;
    font: bold 9px 'Consolas';
}
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0099ff, stop:1 #00f5d4); }
"""

_WMO_CODES: Dict[int, Tuple[str, str]] = {
    0: ("☀", "Clear"),
    1: ("🌤", "Mainly Clear"),
    2: ("⛅", "Partly Cloudy"),
    3: ("☁", "Overcast"),
    45: ("🌫", "Fog"),
    48: ("🌫", "Rime Fog"),
    51: ("🌦", "Light Drizzle"),
    53: ("🌦", "Drizzle"),
    55: ("🌧", "Heavy Drizzle"),
    61: ("🌧", "Light Rain"),
    63: ("🌧", "Rain"),
    65: ("⛈", "Heavy Rain"),
    80: ("🌦", "Showers"),
    81: ("🌧", "Mod Showers"),
    82: ("⛈", "Heavy Showers"),
    95: ("⛈", "Thunderstorm"),
    96: ("⛈", "T-Storm Hail"),
    99: ("⛈", "Severe Storm"),
}


def detect_pc_specs() -> Dict[str, str]:
    """Detect CPU, RAM, GPU, OS, and Primary Disk specs."""
    cpu_name = platform.processor() or platform.machine() or "CPU"
    gpu_name = "Integrated / Standard GPU"
    ram_total_gb = 0.0
    disk_summary = ""
    try:
        import psutil  # type: ignore

        ram_total_gb = psutil.virtual_memory().total / (1024 ** 3)
        du = psutil.disk_usage("C:\\" if sys.platform.startswith("win") else "/")
        disk_summary = f"{du.free / (1024**3):.0f} GB free / {du.total / (1024**3):.0f} GB"
    except Exception:
        pass

    if sys.platform.startswith("win"):
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                timeout=3,
                creationflags=0x08000000,
            ).decode("utf-8", errors="ignore").strip()
            if out:
                cpu_name = out.splitlines()[0].strip()
        except Exception:
            pass
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController | Select-Object -First 1 -ExpandProperty Name)"],
                timeout=3,
                creationflags=0x08000000,
            ).decode("utf-8", errors="ignore").strip()
            if out:
                gpu_name = out.splitlines()[0].strip()
        except Exception:
            pass

    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            timeout=2,
            creationflags=0x08000000 if sys.platform.startswith("win") else 0,
        ).decode("utf-8", errors="ignore").strip()
        if out:
            gpu_name = out.splitlines()[0].strip()
    except Exception:
        pass

    return {
        "os": f"{platform.system()} {platform.release()}",
        "cpu": cpu_name[:44],
        "ram": f"{ram_total_gb:.1f} GB" if ram_total_gb else "Unknown",
        "gpu": gpu_name[:44],
        "disk": disk_summary or "N/A",
    }


class FloatingModuleWindow(QWidget):
    """Standalone draggable frameless window for PC Spec or 5-Day Yuen Long Weather."""

    def __init__(self, title: str, content_widget: QWidget) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(_POPOUT_QSS)
        self.resize(370, 300)
        self._drag_pos = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        shell = QFrame(self)
        shell.setObjectName("popShell")
        outer.addWidget(shell)

        lay = QVBoxLayout(shell)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setObjectName("popTitle")
        hdr.addWidget(t_lbl)
        hdr.addStretch(1)
        close_btn = QPushButton("✕")
        close_btn.setFixedWidth(30)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)
        lay.addWidget(content_widget, 1)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def show_animated(self) -> None:
        if not self.isVisible():
            screen = QApplication.primaryScreen()
            if screen is not None:
                geo = screen.availableGeometry()
                self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)
            self.setWindowOpacity(0.0)
            self.show()
            anim = QPropertyAnimation(self, b"windowOpacity", self)
            anim.setDuration(200)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim = anim
            anim.start()
        self.raise_()


class PcSpecWidget(QWidget):
    """Detects hardware specs and displays live CPU/RAM/Disk usage bars."""

    specs_ready = Signal(object)

    def __init__(self, parent: QWidget | None = None, on_popout: Optional[Callable[[], None]] = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)

        self.spec_lbl = QLabel("Scanning hardware...")
        self.spec_lbl.setWordWrap(True)
        self.spec_lbl.setStyleSheet("color: #9de8ff; font: 10px 'Consolas';")
        lay.addWidget(self.spec_lbl)

        self.cpu_bar = self._make_bar(lay, "CPU")
        self.ram_bar = self._make_bar(lay, "RAM")
        self.disk_bar = self._make_bar(lay, "DISK")

        if on_popout is not None:
            btn = QPushButton("OPEN SPEC WINDOW")
            btn.clicked.connect(on_popout)
            lay.addWidget(btn)

        self.specs_ready.connect(self._apply_specs)
        threading.Thread(target=self._load_specs, daemon=True).start()

        self._timer = QTimer(self)
        self._timer.setInterval(1800)
        self._timer.timeout.connect(self._refresh_usage)
        self._timer.start()
        self._refresh_usage()

    def _make_bar(self, parent_lay: QVBoxLayout, name: str) -> QProgressBar:
        row = QHBoxLayout()
        lbl = QLabel(name)
        lbl.setFixedWidth(36)
        lbl.setStyleSheet("color: #6bc8e0; font: bold 9px 'Consolas';")
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setFormat("%p%")
        row.addWidget(lbl)
        row.addWidget(bar, 1)
        parent_lay.addLayout(row)
        return bar

    def _load_specs(self) -> None:
        self.specs_ready.emit(detect_pc_specs())

    def _apply_specs(self, info: object) -> None:
        if not isinstance(info, dict):
            return
        self.spec_lbl.setText(
            f"OS: {info.get('os')}\nCPU: {info.get('cpu')}\nGPU: {info.get('gpu')}\nRAM: {info.get('ram')} | {info.get('disk')}"
        )

    def _refresh_usage(self) -> None:
        if not self.isVisible():
            return
        try:
            import psutil  # type: ignore

            self.cpu_bar.setValue(int(psutil.cpu_percent(interval=None)))
            self.ram_bar.setValue(int(psutil.virtual_memory().percent))
            du = psutil.disk_usage("C:\\" if sys.platform.startswith("win") else "/")
            self.disk_bar.setValue(int(du.percent))
        except Exception:
            pass


class WeatherYuenLongWidget(QWidget):
    """5-day weather forecast for Yuen Long, Hong Kong (Open-Meteo, no API key)."""

    weather_ready = Signal(object)

    def __init__(self, parent: QWidget | None = None, on_popout: Optional[Callable[[], None]] = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)

        top = QHBoxLayout()
        self.hdr_lbl = QLabel("YUEN LONG, HK // 5-DAY")
        self.hdr_lbl.setStyleSheet("color: #7fe9ff; font: bold 10px 'Consolas';")
        top.addWidget(self.hdr_lbl)
        top.addStretch(1)
        ref_btn = QPushButton("↻")
        ref_btn.setFixedWidth(26)
        ref_btn.clicked.connect(self.refresh)
        top.addWidget(ref_btn)
        if on_popout is not None:
            pop_btn = QPushButton("WINDOW")
            pop_btn.clicked.connect(on_popout)
            top.addWidget(pop_btn)
        lay.addLayout(top)

        self.body_lbl = QLabel("Loading Yuen Long 5-day forecast...")
        self.body_lbl.setWordWrap(True)
        self.body_lbl.setStyleSheet("color: #d8f6ff; font: 10px 'Consolas';")
        lay.addWidget(self.body_lbl)

        self.weather_ready.connect(self._apply_weather)
        self.refresh()

    def refresh(self) -> None:
        self.body_lbl.setText("Fetching Yuen Long weather...")
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self) -> None:
        try:
            import requests

            url = (
                "https://api.open-meteo.com/v1/forecast"
                "?latitude=22.4445&longitude=114.0222"
                "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
                "&current=temperature_2m,relative_humidity_2m,weather_code"
                "&timezone=Asia%2FHong_Kong&forecast_days=5"
            )
            r = requests.get(url, timeout=8)
            r.raise_for_status()
            self.weather_ready.emit(r.json())
        except Exception as exc:
            self.weather_ready.emit({"error": str(exc)})

    def _apply_weather(self, data: object) -> None:
        if not isinstance(data, dict) or data.get("error"):
            self.body_lbl.setText("Weather offline (check internet).")
            return
        cur = data.get("current") or {}
        cur_t = cur.get("temperature_2m", "--")
        cur_rh = cur.get("relative_humidity_2m", "--")
        cur_ico, cur_desc = _WMO_CODES.get(int(cur.get("weather_code", 0) or 0), ("🌤", "Fair"))
        lines = [f"Now: {cur_ico} {cur_t}°C  RH {cur_rh}% ({cur_desc})"]

        daily = data.get("daily") or {}
        dates = daily.get("time") or []
        codes = daily.get("weather_code") or []
        tmax = daily.get("temperature_2m_max") or []
        tmin = daily.get("temperature_2m_min") or []
        rain = daily.get("precipitation_probability_max") or []
        for d, c, hi, lo, rp in zip(dates[:5], codes, tmax, tmin, rain):
            ico, desc = _WMO_CODES.get(int(c or 0), ("🌤", "Fair"))
            lines.append(f"{str(d)[5:]}  {ico} {lo:.0f}~{hi:.0f}°C  💧{int(rp or 0)}%  {desc}")
        self.body_lbl.setText("\n".join(lines))


class NetworkMonitorWidget(QWidget):
    """Live network throughput (UL/DL KB/s) & online uplink status."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)
        self.net_lbl = QLabel("DL: 0.0 KB/s  |  UL: 0.0 KB/s\nHost: Online")
        self.net_lbl.setStyleSheet("color: #9de8ff; font: 10px 'Consolas';")
        lay.addWidget(self.net_lbl)
        self._last = None
        self._last_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        try:
            import psutil  # type: ignore

            now = time.monotonic()
            io = psutil.net_io_counters()
            if self._last is not None and now > self._last_ts:
                dt = now - self._last_ts
                dl = max(0.0, (io.bytes_recv - self._last.bytes_recv) / 1024.0 / dt)
                ul = max(0.0, (io.bytes_sent - self._last.bytes_sent) / 1024.0 / dt)
                self.net_lbl.setText(
                    f"DL: {dl:6.1f} KB/s  |  UL: {ul:6.1f} KB/s\n"
                    f"Total: {io.bytes_recv/(1024**2):.0f} MB RX / {io.bytes_sent/(1024**2):.0f} MB TX"
                )
            self._last = io
            self._last_ts = now
        except Exception:
            pass


class QuickNotesWidget(QWidget):
    """Persistent tactical scratchpad module directly on the HUD."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Quick HUD notes (auto-saved)...")
        self.edit.setFixedHeight(78)
        self.edit.setStyleSheet(
            "background: rgba(0,25,40,170); color: #dff6ff; border: 1px solid rgba(0,229,255,65); font: 10px 'Segoe UI';"
        )
        try:
            if NOTES_FILE.exists():
                self.edit.setPlainText(NOTES_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
        self.edit.textChanged.connect(self._save)
        lay.addWidget(self.edit)

    def _save(self) -> None:
        try:
            NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
            NOTES_FILE.write_text(self.edit.toPlainText(), encoding="utf-8")
        except Exception:
            pass


class ChronoTimerWidget(QWidget):
    """Holographic stopwatch / mission timer module."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(6)
        self._running = False
        self._elapsed = 0.0
        self._start_ts = 0.0

        self.time_lbl = QLabel("00:00.0")
        self.time_lbl.setStyleSheet("color: #8ff3ff; font: bold 15px 'Consolas';")
        lay.addWidget(self.time_lbl)
        lay.addStretch(1)
        self.toggle_btn = QPushButton("START")
        self.toggle_btn.clicked.connect(self._toggle)
        rst_btn = QPushButton("RESET")
        rst_btn.clicked.connect(self._reset)
        lay.addWidget(self.toggle_btn)
        lay.addWidget(rst_btn)

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._tick)

    def _toggle(self) -> None:
        if self._running:
            self._elapsed += time.monotonic() - self._start_ts
            self._running = False
            self._timer.stop()
            self.toggle_btn.setText("START")
        else:
            self._start_ts = time.monotonic()
            self._running = True
            self._timer.start()
            self.toggle_btn.setText("PAUSE")

    def _reset(self) -> None:
        self._running = False
        self._timer.stop()
        self._elapsed = 0.0
        self.time_lbl.setText("00:00.0")
        self.toggle_btn.setText("START")

    def _tick(self) -> None:
        tot = self._elapsed + (time.monotonic() - self._start_ts if self._running else 0.0)
        mins = int(tot // 60)
        secs = tot % 60.0
        self.time_lbl.setText(f"{mins:02d}:{secs:04.1f}")


class VoiceChatHudWidget(QWidget):
    """Modular HUD widget displaying live Cantonese speech transcription & J.A.R.V.I.S. English reply."""

    def __init__(self, on_toggle=None, on_popout=None, on_cancel=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_toggle = on_toggle
        self._on_popout = on_popout
        self._on_cancel = on_cancel

        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(4)
        self.status_lbl = QLabel("● IDLE • 粵語 / EN")
        self.status_lbl.setStyleSheet("color: #7ccbe6; font: bold 9px 'Consolas';")
        top.addWidget(self.status_lbl, 1)

        self.cancel_btn = QPushButton("🛑 CANCEL")
        self.cancel_btn.setFixedHeight(22)
        self.cancel_btn.setToolTip("Cancel current JARVIS operation & stop talking")
        if on_cancel is not None:
            self.cancel_btn.clicked.connect(on_cancel)
        top.addWidget(self.cancel_btn)

        self.toggle_btn = QPushButton("START")
        self.toggle_btn.setFixedHeight(22)
        if on_toggle is not None:
            self.toggle_btn.clicked.connect(on_toggle)
        top.addWidget(self.toggle_btn)

        if on_popout is not None:
            pop_btn = QPushButton("↗")
            pop_btn.setFixedSize(24, 22)
            pop_btn.setToolTip("Open Live Voice Chat in floating window")
            pop_btn.clicked.connect(on_popout)
            top.addWidget(pop_btn)
        lay.addLayout(top)

        self.you_box = QLabel("🎤 YOU (廣東話): Waiting for voice...")
        self.you_box.setWordWrap(True)
        self.you_box.setStyleSheet(
            "color: #ffe399; background: rgba(45, 32, 8, 175); "
            "border: 1px solid rgba(255, 184, 0, 95); border-radius: 5px; "
            "padding: 5px 7px; font: 11px 'Microsoft YaHei UI', 'Segoe UI';"
        )
        lay.addWidget(self.you_box)

        self.ai_box = QLabel("🤖 J.A.R.V.I.S. (EN): Ready.")
        self.ai_box.setWordWrap(True)
        self.ai_box.setStyleSheet(
            "color: #bff6ff; background: rgba(0, 32, 48, 185); "
            "border: 1px solid rgba(0, 229, 255, 95); border-radius: 5px; "
            "padding: 5px 7px; font: 11px 'Segoe UI';"
        )
        lay.addWidget(self.ai_box)

    def set_live_active(self, active: bool) -> None:
        from .holo_hud import COL_CYAN as _H_CYAN, COL_EMERALD as _H_GREEN

        _acc = _H_GREEN.name()
        _muted = _H_CYAN.name()
        if active:
            self.toggle_btn.setText("STOP")
            self.toggle_btn.setStyleSheet(f"color: {_acc}; border-color: {_acc};")
            self.status_lbl.setText("● LISTENING (粵語 / EN)")
            self.status_lbl.setStyleSheet(f"color: {_acc}; font: bold 9px 'Consolas';")
        else:
            self.toggle_btn.setText("START")
            self.toggle_btn.setStyleSheet("")
            self.status_lbl.setText("● IDLE • 粵語 / EN")
            self.status_lbl.setStyleSheet(f"color: {_muted}; font: bold 9px 'Consolas';")

    def set_user_speech(self, text: str) -> None:
        clean = (text or "").strip()
        if clean:
            self.you_box.setText(f"YOU (廣東話): {clean}")

    def set_ai_reply(self, text: str) -> None:
        clean = (text or "").strip()
        if clean:
            self.ai_box.setText(f"K.A.U.L. (EN): {clean}")


class BatteryStatusWidget(QWidget):
    """Live battery percentage, charging state, and remaining time display (電量顯示)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)

        from .holo_hud import COL_CYAN as _H_CYAN, COL_EMERALD as _H_GREEN

        top = QHBoxLayout()
        self.pct_lbl = QLabel("--%")
        self.pct_lbl.setStyleSheet(f"color: {_H_GREEN.name()}; font: bold 18px 'Consolas';")
        self.state_lbl = QLabel("CHECKING...")
        self.state_lbl.setStyleSheet(f"color: {_H_CYAN.name()}; font: bold 9px 'Consolas';")
        top.addWidget(self.pct_lbl)
        top.addStretch(1)
        top.addWidget(self.state_lbl)
        lay.addLayout(top)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        lay.addWidget(self.bar)

        self.detail_lbl = QLabel("Reading power sensor...")
        self.detail_lbl.setStyleSheet(f"color: {_H_CYAN.name()}; font: 9px 'Consolas';")
        lay.addWidget(self.detail_lbl)

        self._timer = QTimer(self)
        self._timer.setInterval(5000)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._refresh()

    def _refresh(self) -> None:
        if not self.isVisible() and self.pct_lbl.text() != "--%":
            return
        from .holo_hud import COL_CYAN as _H_CYAN, COL_EMERALD as _H_GREEN

        _c_cyan = _H_CYAN.name()
        _c_green = _H_GREEN.name()
        try:
            import psutil

            bat = psutil.sensors_battery()
        except Exception:
            bat = None
        if bat is None:
            self.pct_lbl.setText("AC")
            self.pct_lbl.setStyleSheet(f"color: {_c_cyan}; font: bold 18px 'Consolas';")
            self.state_lbl.setText("DESKTOP POWER")
            self.bar.setValue(100)
            self.bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {_c_cyan}; border-radius: 3px; }}")
            self.detail_lbl.setText("No battery detected • Direct AC")
            return
        pct = max(0, min(100, int(round(bat.percent))))
        self.pct_lbl.setText(f"{pct}%")
        self.bar.setValue(pct)
        if bat.power_plugged:
            state = "CHARGING" if pct < 100 else "PLUGGED IN"
            color = _c_green
        elif pct <= 20:
            state = "LOW BATTERY"
            color = "#ff5c77"
        elif pct <= 45:
            state = "ON BATTERY"
            color = "#ffb800"
        else:
            state = "ON BATTERY"
            color = _c_cyan
        self.pct_lbl.setStyleSheet(f"color: {color}; font: bold 18px 'Consolas';")
        self.state_lbl.setText(state)
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {color}; border-radius: 3px; }}")
        secs = getattr(bat, "secsleft", None)
        if not bat.power_plugged and isinstance(secs, (int, float)) and secs > 0 and secs < 86400 * 7:
            hrs = int(secs // 3600)
            mins = int((secs % 3600) // 60)
            self.detail_lbl.setText(f"Est. remaining: {hrs}h {mins:02d}m")
        else:
            self.detail_lbl.setText("External AC adapter connected" if bat.power_plugged else "Running on battery")


class DeviceInfoWidget(QWidget):
    """Compact device identity & hardware summary card (設備顯示)."""

    specs_ready = Signal(object)

    def __init__(self, parent: QWidget | None = None, on_popout: Optional[Callable[[], None]] = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)

        self.info_lbl = QLabel("Scanning device...")
        self.info_lbl.setWordWrap(True)
        self.info_lbl.setStyleSheet("color: #c8f2ff; font: 10px 'Consolas'; line-height: 1.35;")
        lay.addWidget(self.info_lbl)

        if on_popout is not None:
            btn = QPushButton("OPEN FULL SPEC WINDOW")
            btn.clicked.connect(on_popout)
            lay.addWidget(btn)

        self.specs_ready.connect(self._apply_specs)
        threading.Thread(target=self._load_specs, daemon=True).start()

    def _load_specs(self) -> None:
        info = detect_pc_specs()
        try:
            info["host"] = platform.node() or "PC"
            info["arch"] = platform.machine() or "x64"
        except Exception:
            info["host"] = "PC"
            info["arch"] = "x64"
        self.specs_ready.emit(info)

    def _apply_specs(self, info: object) -> None:
        if not isinstance(info, dict):
            return
        self.info_lbl.setText(
            f"HOST : {info.get('host', 'PC')} ({info.get('arch', '')})\n"
            f"OS   : {info.get('os', '')}\n"
            f"CPU  : {info.get('cpu', '')}\n"
            f"GPU  : {info.get('gpu', '')}\n"
            f"RAM  : {info.get('ram', '')}"
        )
