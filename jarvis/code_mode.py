"""K.A.U.L. Coding Agent Mode (Code Mode).

Provides:
- Pure-Python helpers: default_coding_apps, detect_installed_coding_app,
  is_coding_window_title, get_foreground_window_title, launch_coding_app.
- CodeAppLauncherDialog: custom blue glass popup opened from a center pixel space rift
  to launch VS Code, Arduino IDE, or user-configured coding apps (with real thumbnails & X button).
- CodeReviewOverlay: read-only floating review window anchored above the Small Orb,
  updated every 60 seconds ONLY when Code Mode is ON and a coding app is focused.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional

try:
    from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
    from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
    from PySide6.QtWidgets import (
        QApplication,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QTextBrowser,
        QVBoxLayout,
        QWidget,
    )
    _HAS_QT = True
except ImportError:  # pragma: no cover - headless test env
    _HAS_QT = False
    QWidget = object  # type: ignore[misc,assignment]

    def Signal(*_a, **_kw):  # type: ignore[misc]
        return None


_BUILTIN_CODE_KEYWORDS = (
    "visual studio code",
    "vs code",
    "vscode",
    "arduino",
    "pycharm",
    "cursor",
    "sublime text",
    "visual studio",
    "intellij",
    "webstorm",
    "clion",
    "goland",
    "rider",
    "android studio",
    "notepad++",
    "code::blocks",
    "thonny",
    "idle",
    "neovim",
    "nvim",
    "windsurf",
    "zed",
    "xcode",
)


def default_coding_apps() -> List[Dict[str, str]]:
    """Built-in quick-launch coding app definitions."""
    return [
        {"name": "VS Code", "path": "", "kind": "vscode"},
        {"name": "Arduino IDE", "path": "", "kind": "arduino"},
        {"name": "Python IDLE", "path": "", "kind": "python"},
    ]


def _common_candidates(name: str, kind: str = "") -> List[Path]:
    local = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    pf = Path(os.environ.get("ProgramFiles") or "C:\\Program Files")
    pfx86 = Path(os.environ.get("ProgramFiles(x86)") or "C:\\Program Files (x86)")
    low = (kind or name).lower()
    if "vscode" in low or "vs code" in low or "visual studio code" in low:
        return [
            local / "Programs" / "Microsoft VS Code" / "Code.exe",
            pf / "Microsoft VS Code" / "Code.exe",
            pfx86 / "Microsoft VS Code" / "Code.exe",
        ]
    if "arduino" in low or "adreno" in low:
        return [
            local / "Programs" / "Arduino IDE" / "Arduino IDE.exe",
            pf / "Arduino IDE" / "Arduino IDE.exe",
            pfx86 / "Arduino" / "arduino.exe",
            pf / "Arduino" / "arduino.exe",
        ]
    if "python" in low or "idle" in low:
        cands: List[Path] = []
        for ver in ("Python313", "Python312", "Python311", "Python310", "Python39"):
            cands.append(local / "Programs" / "Python" / ver / "pythonw.exe")
            cands.append(pf / ver / "pythonw.exe")
            cands.append(Path(f"C:\\{ver}\\pythonw.exe"))
        return cands
    return []


def detect_installed_coding_app(name: str, configured_path: str = "", kind: str = "") -> str:
    """Resolve an executable path for a coding app (configured path -> common paths -> PATH)."""
    cp = (configured_path or "").strip().strip('"')
    if cp:
        p = Path(cp)
        if p.exists():
            return str(p)
        found = shutil.which(cp)
        if found:
            return found
    for cand in _common_candidates(name, kind):
        if cand.exists():
            return str(cand)
    low = (kind or name).lower()
    if "vscode" in low or "vs code" in low:
        found = shutil.which("code") or shutil.which("code.cmd")
        if found:
            return found
    if "arduino" in low:
        found = shutil.which("arduino") or shutil.which("arduino-ide")
        if found:
            return found
    if "python" in low or "idle" in low:
        found = shutil.which("pythonw") or shutil.which("python") or shutil.which("py")
        if found:
            return found
    return ""


def is_coding_window_title(title: str, custom_apps: Optional[List[Dict[str, str]]] = None) -> bool:
    """Return True if the active window title matches a recognized or custom coding app."""
    low = (title or "").strip().lower()
    if not low:
        return False
    for kw in _BUILTIN_CODE_KEYWORDS:
        if kw in low:
            return True
    for item in custom_apps or []:
        if not isinstance(item, dict):
            continue
        nm = str(item.get("name", "")).strip().lower()
        if nm and len(nm) >= 2 and nm in low:
            return True
        pth = str(item.get("path", "")).strip()
        if pth:
            from pathlib import PureWindowsPath

            stem = (PureWindowsPath(pth).stem if "\\" in pth else Path(pth).stem).lower()
            if stem and len(stem) >= 2 and stem in low:
                return True
    return False


def get_foreground_window_title() -> str:
    """Get the title of the currently focused desktop window (Windows)."""
    if not sys.platform.startswith("win"):
        return ""
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return (buf.value or "").strip()
    except Exception:
        return ""


def launch_coding_app(name: str, configured_path: str = "", kind: str = "") -> tuple[bool, str]:
    """Launch a coding app by resolved executable path or shell name."""
    target = detect_installed_coding_app(name, configured_path, kind)
    if not target:
        return False, f"找不到 {name} 路徑，請在 Settings 中手動指定執行檔。"
    try:
        low_kind = (kind or name).lower()
        cmd = [target]
        if ("python" in low_kind or "idle" in low_kind) and Path(target).stem.lower() in ("python", "pythonw", "py"):
            cmd = [target, "-m", "idlelib"]
        if sys.platform.startswith("win") and target.lower().endswith((".exe", ".bat", ".cmd")):
            subprocess.Popen(cmd, close_fds=True)
        elif sys.platform.startswith("win") and len(cmd) == 1:
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(cmd, close_fds=True)
        return True, f"正在開啟 {name}…"
    except Exception as exc:
        return False, f"開啟 {name} 失敗: {exc}"


class CodeAppLauncherDialog(QWidget):
    """Custom blue glass popup asking which coding app to launch (with thumbnails & X close)."""

    app_launched = Signal(str)

    def __init__(
        self,
        custom_apps: Optional[List[Dict[str, str]]] = None,
        on_open_settings: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(None)
        self._custom_apps = list(custom_apps or [])
        self._on_open_settings = on_open_settings
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        root = QFrame(self)
        root.setObjectName("codeLauncherRoot")
        root.setStyleSheet(
            "QFrame#codeLauncherRoot { "
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(6,52,34,244), stop:1 rgba(4,20,14,248)); "
            "border: 1.6px solid rgba(74, 222, 128, 0.85); border-radius: 18px; }"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)

        lay = QVBoxLayout(root)
        lay.setContentsMargins(18, 14, 18, 16)
        lay.setSpacing(12)

        self.setWindowTitle("CODE DESK")
        # Header + top-right X close button
        hdr = QHBoxLayout()
        title = QLabel("CODE DESK  ·  選擇要開啟的編程軟體")
        title.setStyleSheet("color: #ecfdf5; font-size: 13px; font-weight: bold; border: none; background: transparent;")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            "QPushButton { background: rgba(74,222,128,0.14); color: #dcfce7; border: 1px solid rgba(74,222,128,0.35); "
            "border-radius: 14px; font-size: 12px; font-weight: bold; }"
            "QPushButton:hover { background: #15803d; color: #ffffff; border-color: #86efac; }"
        )
        close_btn.clicked.connect(self.close)
        hdr.addWidget(title)
        hdr.addStretch(1)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        sub = QLabel("點選下方圖示直接啟動，或按右上角 ✕ 關閉（如果你已經打開了）")
        sub.setStyleSheet("color: #86efac; font-size: 11px; border: none; background: transparent;")
        lay.addWidget(sub)

        # App cards grid (VS Code, Arduino IDE, + custom apps from Settings)
        all_apps = default_coding_apps()
        for ca in self._custom_apps:
            if isinstance(ca, dict) and str(ca.get("name", "")).strip():
                all_apps.append({
                    "name": str(ca.get("name", "")).strip(),
                    "path": str(ca.get("path", "")).strip(),
                    "kind": "custom",
                })

        grid = QGridLayout()
        grid.setSpacing(10)
        from .file_relay import get_file_thumbnail
        from .ui_icons import make_vector_icon

        for idx, app_info in enumerate(all_apps[:8]):
            nm = app_info["name"]
            pth = app_info.get("path", "")
            kind = app_info.get("kind", "")
            resolved = detect_installed_coding_app(nm, pth, kind)

            card = QPushButton()
            card.setFixedSize(128, 108)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setStyleSheet(
                "QPushButton { background: rgba(8, 48, 30, 222); border: 1.2px solid rgba(74, 222, 128, 0.48); "
                "border-radius: 14px; color: #ecfdf5; }"
                "QPushButton:hover { background: rgba(16, 92, 56, 240); border-color: #86efac; }"
                "QPushButton:pressed { background: rgba(6, 95, 70, 235); }"
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(8, 10, 8, 8)
            cl.setSpacing(6)

            icon_lbl = QLabel()
            icon_lbl.setFixedSize(48, 48)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_lbl.setStyleSheet("border: none; background: transparent;")
            if resolved and Path(resolved).exists():
                icon_lbl.setPixmap(get_file_thumbnail(resolved, size=48))
            else:
                icon_lbl.setPixmap(make_vector_icon("code", "#4ade80", 36).pixmap(36, 36))
            cl.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignHCenter)

            lbl = QLabel(nm if len(nm) <= 14 else nm[:12] + "…")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color: #ffffff; font-size: 11px; font-weight: 700; border: none; background: transparent;")
            cl.addWidget(lbl)

            card.clicked.connect(lambda _=False, n=nm, p=pth, k=kind: self._launch(n, p, k))
            grid.addWidget(card, idx // 3, idx % 3)

        lay.addLayout(grid)

        # Bottom row: add more apps in Settings
        foot = QHBoxLayout()
        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet("color: #ffd166; font-size: 10px; border: none; background: transparent;")
        foot.addWidget(self._status_lbl, 1)

        if self._on_open_settings is not None:
            add_btn = QPushButton("+ 在設定新增其他軟體")
            add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            add_btn.setStyleSheet(
                "QPushButton { background: rgba(56, 189, 248, 36); color: #bfeaff; "
                "border: 1px solid rgba(56, 189, 248, 120); border-radius: 10px; padding: 5px 12px; font-size: 11px; }"
                "QPushButton:hover { background: rgba(56, 189, 248, 72); color: #ffffff; }"
            )
            add_btn.clicked.connect(self._open_settings_clicked)
            foot.addWidget(add_btn)
        lay.addLayout(foot)

        self.adjustSize()
        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)

    def _open_settings_clicked(self) -> None:
        cb = self._on_open_settings
        self.close()
        if callable(cb):
            cb()

    def _launch(self, name: str, path: str, kind: str) -> None:
        ok, msg = launch_coding_app(name, path, kind)
        self._status_lbl.setText(msg)
        if ok:
            self.app_launched.emit(name)
            self.close()


class CodeReviewOverlay(QWidget):
    """Independent read-only CODE WINDOW (separate from Small Orb) with on-demand SCAN button."""

    scan_requested = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self._drag_pos: Optional[QPoint] = None
        self._last_text: str = ""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(316)

        root = QFrame(self)
        root.setObjectName("codeReviewRoot")
        root.setStyleSheet(
            "QFrame#codeReviewRoot { background-color: rgba(4, 24, 16, 238); "
            "border: 1.5px solid rgba(74, 222, 128, 0.80); border-radius: 14px; }"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)

        lay = QVBoxLayout(root)
        lay.setContentsMargins(10, 8, 10, 9)
        lay.setSpacing(6)

        hdr = QHBoxLayout()
        self._title_lbl = QLabel("CODE WINDOW")
        self._title_lbl.setStyleSheet("color: #86efac; font-size: 11px; font-weight: bold; border: none; background: transparent;")
        self._time_lbl = QLabel("")
        self._time_lbl.setStyleSheet("color: #4ade80; font-size: 9px; border: none; background: transparent;")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            "QPushButton { background: rgba(74,222,128,0.14); color: #dcfce7; border: none; border-radius: 10px; font-size: 10px; }"
            "QPushButton:hover { background: #15803d; color: #ffffff; }"
        )
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(self._title_lbl)
        hdr.addStretch(1)
        hdr.addWidget(self._time_lbl)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        self._body = QTextBrowser()
        self._body.setReadOnly(True)
        self._body.setFixedHeight(124)
        self._body.setStyleSheet(
            "QTextBrowser { background: rgba(3, 14, 9, 212); border: 1px solid rgba(74, 222, 128, 0.32); "
            "border-radius: 8px; color: #ecfdf5; font-family: 'Microsoft YaHei UI', 'Segoe UI'; font-size: 10px; padding: 6px; }"
        )
        self._body.setPlainText("獨立 CODE WINDOW — 按下方 SCAN 掃描目前畫面程式碼並指出錯誤與修改建議。")
        lay.addWidget(self._body)

        self.scan_btn = QPushButton("SCAN 掃描程式碼")
        self.scan_btn.setFixedHeight(28)
        self.scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scan_btn.setStyleSheet(
            "QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #4ade80, stop:1 #065f46); "
            "color: #ffffff; border: 1px solid rgba(134, 239, 172, 0.85); border-radius: 9px; "
            "font-size: 11px; font-weight: bold; }"
            "QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #86efac, stop:1 #047857); }"
            "QPushButton:disabled { background: rgba(14, 42, 28, 180); color: #6ee7b7; }"
        )
        self.scan_btn.clicked.connect(self.scan_requested.emit)
        lay.addWidget(self.scan_btn)
        self.adjustSize()

    def set_scanning(self, scanning: bool) -> None:
        self.scan_btn.setEnabled(not scanning)
        self.scan_btn.setText("正在掃描中…" if scanning else "SCAN 掃描程式碼")
        if scanning:
            self._body.setPlainText("正在擷取目前畫面並分析程式碼，請稍候…")

    def set_review(self, text: str, app_name: str = "") -> None:
        now = datetime.now().strftime("%H:%M")
        self._time_lbl.setText(now)
        if app_name:
            self._title_lbl.setText(f"CODE WINDOW · {app_name[:14]}")
        else:
            self._title_lbl.setText("CODE WINDOW")
        clean = (text or "").strip() or "暫無異常，程式看起來正常。"
        self._last_text = clean
        self._body.setPlainText(clean)
        self.set_scanning(False)

    def latest_review_text(self) -> str:
        return self._last_text

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def anchor_above(self, orb_pos: QPoint, orb_w: int = 168) -> None:
        screen = QApplication.primaryScreen()
        x = orb_pos.x() + orb_w - self.width()
        y = orb_pos.y() - self.height() - 8
        if screen is not None:
            avail = screen.availableGeometry()
            x = max(avail.left() + 8, min(x, avail.right() - self.width() - 8))
            if y < avail.top() + 8:
                y = orb_pos.y() + 156
        self.move(x, y)
