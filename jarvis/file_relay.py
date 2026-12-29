"""K.A.U.L. File Relay Station (文件中轉站).

Provides:
- FileRelayStore: C:\\KAUL_Relay\\ (fallback %LOCALAPPDATA%\\KAUL_Relay\\) with manifest.json,
  max 10 temporary files, Move-in / Restore-to-original / Recycle-Bin delete.
- get_file_thumbnail: QImageReader for images, Windows IShellItemImageFactory for all other
  files (matches Explorer thumbnails), with QFileIconProvider fallback.
- KaulFileSwallowSplash / KaulDeleteShatterSplash: pixel space-rift swallow & shatter overlays.
- TopRightDeleteZone: floating top-right drop zone visible only while dragging a relay card.
- FileRelayWindow: anchored below FloatingOrbWindow showing thumbnails, filenames & N/10 count.
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional

try:
    from PySide6.QtCore import QMimeData, QPoint, QPointF, QRectF, Qt, QTimer, QUrl, Signal
    from PySide6.QtGui import (
        QColor,
        QDrag,
        QFont,
        QImageReader,
        QLinearGradient,
        QPainter,
        QPainterPath,
        QPen,
        QPixmap,
        QRadialGradient,
    )
    from PySide6.QtWidgets import (
        QApplication,
        QFileIconProvider,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QVBoxLayout,
        QWidget,
    )
    _HAS_QT = True
except ImportError:  # pragma: no cover - headless unit test environment
    _HAS_QT = False
    QWidget = object  # type: ignore[misc,assignment]
    QFrame = object  # type: ignore[misc,assignment]

    def Signal(*_a, **_kw):  # type: ignore[misc]
        return None

MAX_RELAY_FILES = 10
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".ico", ".tif", ".tiff"}


def default_relay_dir() -> Path:
    """Resolve C:\\KAUL_Relay\\ on Windows (fallback %LOCALAPPDATA%\\KAUL_Relay\\ if restricted)."""
    if sys.platform.startswith("win"):
        primary = Path("C:\\KAUL_Relay")
        try:
            primary.mkdir(parents=True, exist_ok=True)
            probe = primary / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return primary
        except Exception:
            local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
            fb = Path(local) / "KAUL_Relay"
            fb.mkdir(parents=True, exist_ok=True)
            return fb
    p = Path.home() / ".kaul_relay"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _unique_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    parent = dest.parent
    for i in range(1, 999):
        cand = parent / f"{stem}_restored{'' if i == 1 else f'_{i}'}{suffix}"
        if not cand.exists():
            return cand
    return parent / f"{stem}_{uuid.uuid4().hex[:6]}{suffix}"


def move_to_recycle_bin(path: Path) -> bool:
    """Safely send a file to the Windows Recycle Bin (FOF_ALLOWUNDO). Falls back to unlink."""
    if not path.exists():
        return True
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import wintypes

            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR),
                    ("fFlags", wintypes.WORD),
                    ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wintypes.LPCWSTR),
                ]

            FO_DELETE = 3
            FOF_ALLOWUNDO = 0x0040
            FOF_NOCONFIRMATION = 0x0010
            FOF_SILENT = 0x0004
            FOF_NOERRORUI = 0x0400

            op = SHFILEOPSTRUCTW()
            op.hwnd = None
            op.wFunc = FO_DELETE
            op.pFrom = str(path.resolve()) + "\0\0"
            op.pTo = None
            op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
            res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))  # type: ignore[attr-defined]
            return res == 0 and not path.exists()
        except Exception:
            return False
    try:
        path.unlink(missing_ok=True)
        return True
    except Exception:
        return False


class FileRelayStore:
    """Persistent manifest-backed temporary file relay folder (max 10 files)."""

    def __init__(self, relay_dir: Optional[Path] = None, max_files: int = MAX_RELAY_FILES) -> None:
        self.relay_dir = Path(relay_dir) if relay_dir is not None else default_relay_dir()
        self.relay_dir.mkdir(parents=True, exist_ok=True)
        self.max_files = int(max_files)
        self.manifest_path = self.relay_dir / "manifest.json"
        self._items: List[Dict] = []
        self.load()

    def load(self) -> List[Dict]:
        if not self.manifest_path.exists():
            self._items = []
            return self._items
        try:
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raw = []
        except Exception:
            raw = []
        # Keep only entries whose relay file still exists
        valid = []
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            rp = Path(str(entry.get("relay_path", "")))
            if rp.exists():
                valid.append(entry)
        self._items = valid[: self.max_files]
        if len(valid) != len(raw):
            self.save()
        return self._items

    def save(self) -> None:
        try:
            self.manifest_path.write_text(json.dumps(self._items, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def items(self) -> List[Dict]:
        return list(self._items)

    def count(self) -> int:
        return len(self._items)

    def is_full(self) -> bool:
        return len(self._items) >= self.max_files

    def is_relay_file(self, path: str | Path) -> bool:
        try:
            p = Path(path).resolve()
            rd = self.relay_dir.resolve()
            return p.parent == rd and p.name != "manifest.json"
        except Exception:
            return False

    def find_by_relay_path(self, path: str | Path) -> Optional[Dict]:
        try:
            target = str(Path(path).resolve()).lower()
        except Exception:
            target = str(path).lower()
        for entry in self._items:
            try:
                cur = str(Path(entry.get("relay_path", "")).resolve()).lower()
            except Exception:
                cur = str(entry.get("relay_path", "")).lower()
            if cur == target:
                return entry
        return None

    def add_file(self, src_path: str | Path) -> tuple[bool, str, Optional[Dict]]:
        """Move a file into the relay folder and record its original path."""
        src = Path(src_path)
        if not src.exists() or not src.is_file():
            return False, "File not found.", None
        if self.is_relay_file(src):
            return False, "Already in relay.", self.find_by_relay_path(src)
        if self.is_full():
            return False, f"文件中轉站已滿 ({self.max_files}/{self.max_files})", None

        item_id = uuid.uuid4().hex[:8]
        dest = self.relay_dir / f"{item_id}_{src.name}"
        try:
            size = src.stat().st_size
            shutil.move(str(src), str(dest))
        except Exception as exc:
            return False, f"無法移動檔案: {exc}", None

        entry = {
            "id": item_id,
            "filename": src.name,
            "relay_path": str(dest),
            "original_path": str(src.resolve()),
            "size": size,
            "added_at": int(time.time()),
        }
        self._items.append(entry)
        self.save()
        return True, f"已收納 {src.name}", entry

    def restore_file(self, item_id: str) -> tuple[bool, str]:
        """Move a relay file back to its original path (adds _restored if target exists)."""
        entry = next((x for x in self._items if x.get("id") == item_id), None)
        if entry is None:
            return False, "Item not found in relay."
        rp = Path(str(entry.get("relay_path", "")))
        op = Path(str(entry.get("original_path", "")))
        if not rp.exists():
            self._items = [x for x in self._items if x.get("id") != item_id]
            self.save()
            return False, "Relay file missing."

        op.parent.mkdir(parents=True, exist_ok=True)
        final_dest = _unique_dest(op)
        try:
            shutil.move(str(rp), str(final_dest))
        except Exception as exc:
            return False, f"還原失敗: {exc}"

        self._items = [x for x in self._items if x.get("id") != item_id]
        self.save()
        return True, f"已還原 {final_dest.name}"

    def delete_file(self, item_id: str) -> tuple[bool, str]:
        """Send relay file to Windows Recycle Bin and remove from manifest."""
        entry = next((x for x in self._items if x.get("id") == item_id), None)
        if entry is None:
            return False, "Item not found."
        rp = Path(str(entry.get("relay_path", "")))
        name = str(entry.get("filename", rp.name))
        ok = move_to_recycle_bin(rp)
        if ok:
            self._items = [x for x in self._items if x.get("id") != item_id]
            self.save()
            return True, f"已刪除 {name}"
        return False, f"刪除失敗: {name}"

    def prune_missing(self) -> bool:
        before = len(self._items)
        self._items = [x for x in self._items if Path(str(x.get("relay_path", ""))).exists()]
        if len(self._items) != before:
            self.save()
            return True
        return False


def _win_shell_thumbnail(path: Path, size: int = 64) -> Optional[QPixmap]:
    """Fetch native Windows Explorer thumbnail via IShellItemImageFactory (optional best-effort)."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        from ctypes import wintypes

        # Simple GUID helper for IShellItemImageFactory
        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class SIZE(ctypes.Structure):
            _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]

        IID_IShellItemImageFactory = GUID(
            0xBCC18B79, 0xBA16, 0x442F, (ctypes.c_ubyte * 8)(0x80, 0xC4, 0x8A, 0x59, 0xC3, 0x0C, 0x46, 0x3B)
        )
        shell32 = ctypes.windll.shell32  # type: ignore[attr-defined]
        ole32 = ctypes.windll.ole32  # type: ignore[attr-defined]
        gdi32 = ctypes.windll.gdi32  # type: ignore[attr-defined]
        ole32.CoInitialize(None)
        ptr = ctypes.c_void_p()
        hr = shell32.SHCreateItemFromParsingName(
            str(path.resolve()), None, ctypes.byref(IID_IShellItemImageFactory), ctypes.byref(ptr)
        )
        if hr != 0 or not ptr.value:
            return None
        try:
            vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            get_image = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, SIZE, ctypes.c_int, ctypes.POINTER(wintypes.HBITMAP))(vtbl[3])
            hbmp = wintypes.HBITMAP()
            # SIIGBF_RESIZETOFIT (0x00) | SIIGBF_BIGGERSIZEOK (0x01)
            hr = get_image(ptr, SIZE(size, size), 0x01, ctypes.byref(hbmp))
            if hr == 0 and hbmp.value:
                try:
                    from PySide6.QtGui import QImage

                    # Convert HBITMAP cleanly via QtGui.QImage.fromHBITMAP if available
                    if hasattr(QImage, "fromHBITMAP"):
                        img = QImage.fromHBITMAP(hbmp.value)  # type: ignore[attr-defined]
                        if not img.isNull():
                            return QPixmap.fromImage(img).scaled(
                                size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                            )
                finally:
                    gdi32.DeleteObject(hbmp)
        finally:
            vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
            release(ptr)
    except Exception:
        return None
    return None


def get_file_thumbnail(path: str | Path, size: int = 56) -> QPixmap:
    """Return a crisp thumbnail for any file (image, PDF, video, Office, EXE, etc.)."""
    p = Path(path)
    if p.suffix.lower() in _IMAGE_EXTS and p.exists():
        reader = QImageReader(str(p))
        reader.setAutoTransform(True)
        img = reader.read()
        if not img.isNull():
            return QPixmap.fromImage(img).scaled(
                size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
    if p.exists():
        pm = _win_shell_thumbnail(p, size=size)
        if pm is not None and not pm.isNull():
            return pm
    from PySide6.QtCore import QFileInfo

    provider = QFileIconProvider()
    ico = provider.icon(QFileInfo(str(p)))
    pm = ico.pixmap(size, size)
    if not pm.isNull():
        return pm
    blank = QPixmap(size, size)
    blank.fill(QColor(22, 34, 52))
    return blank


class KaulFileSwallowSplash(QWidget):
    """Opens a pixel space rift at the Small Orb center and sucks particles inward."""

    TOTAL_SEC = 0.65

    def __init__(
        self,
        orb_center: QPointF,
        drop_pt: QPointF,
        theme_start: str = "#38bdf8",
        theme_end: str = "#0d47a1",
        on_finished: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(None)
        self._on_finished = on_finished
        self._done = False
        self._c_light = QColor(theme_start or "#38bdf8")
        self._c_deep = QColor(theme_end or "#0d47a1")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen()
        geo = screen.virtualGeometry() if screen is not None else QRectF(0, 0, 1280, 720).toRect()
        self.setGeometry(geo)
        ox, oy = float(geo.x()), float(geo.y())
        self._cx = orb_center.x() - ox
        self._cy = orb_center.y() - oy
        dx, dy = drop_pt.x() - ox, drop_pt.y() - oy

        rng = random.Random(int(time.monotonic() * 1000) & 0xFFFF)
        self._shards: List[list] = []
        for _ in range(44):
            ang = rng.random() * math.pi * 2.0
            dist = 36.0 + rng.random() * 84.0
            sx = dx + math.cos(ang) * dist
            sy = dy + math.sin(ang) * dist
            self._shards.append([sx, sy, rng.choice((6.0, 9.0, 12.0, 15.0)), rng.random(), rng.uniform(0.0, 0.12)])
        self._rift_pts = [(-1.0 + i * 0.125, (rng.random() - 0.5) * 14.0) for i in range(17)]
        self._start_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _tick(self) -> None:
        if (time.monotonic() - self._start_ts) >= self.TOTAL_SEC:
            self._timer.stop()
            self.close()
            if not self._done:
                self._done = True
                if self._on_finished is not None:
                    try:
                        self._on_finished()
                    except Exception:
                        pass
            return
        self.update()

    def paintEvent(self, _event) -> None:
        t = min(1.0, (time.monotonic() - self._start_ts) / self.TOTAL_SEC)
        cx, cy = self._cx, self._cy
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)

        # Space rift tears open then seals shut
        rift_env = math.sin(t * math.pi)
        half_w = 88.0 * rift_env
        half_h = 28.0 * rift_env
        for nx, jy in self._rift_pts:
            px = cx + nx * half_w
            py = cy + jy * rift_env
            bh = max(3.0, half_h * (1.0 - abs(nx) * 0.72))
            p.setBrush(QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), int(205 * rift_env)))
            p.drawRect(QRectF(px - 5, py - bh, 10, bh * 2))
            p.setBrush(QColor(12, 4, 8, int(240 * rift_env)))
            p.drawRect(QRectF(px - 4, py - bh * 0.68, 8, bh * 1.36))

        # Pixel shards sucked into the center rift
        for sx, sy, sz, mix, delay in self._shards:
            lt = max(0.0, min(1.0, (t - delay) / max(0.2, 1.0 - delay)))
            ease = lt ** 2.1
            x = sx + (cx - sx) * ease
            y = sy + (cy - sy) * ease
            cur_sz = max(3.0, sz * (1.0 - ease * 0.72))
            alpha = int(245 * (1.0 - ease * 0.45))
            r = int(self._c_light.red() * (1 - mix) + self._c_deep.red() * mix)
            g = int(self._c_light.green() * (1 - mix) + self._c_deep.green() * mix)
            b = int(self._c_light.blue() * (1 - mix) + self._c_deep.blue() * mix)
            p.setBrush(QColor(r, g, b, alpha))
            p.drawRect(QRectF(x - cur_sz / 2, y - cur_sz / 2, cur_sz, cur_sz))
            p.setBrush(QColor(255, 250, 240, int(alpha * 0.72)))
            p.drawRect(QRectF(x - cur_sz / 4, y - cur_sz / 4, cur_sz / 2, cur_sz / 2))


class KaulDeleteShatterSplash(QWidget):
    """Crimson/orange pixel shatter burst played when a file is dropped in the top-right delete zone."""

    TOTAL_SEC = 0.52

    def __init__(self, center_pt: QPointF) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        screen = QApplication.primaryScreen()
        geo = screen.virtualGeometry() if screen is not None else QRectF(0, 0, 1280, 720).toRect()
        self.setGeometry(geo)
        self._cx = center_pt.x() - geo.x()
        self._cy = center_pt.y() - geo.y()

        rng = random.Random(int(time.monotonic() * 1000) & 0xFFFF)
        self._shards = [
            [rng.random() * math.pi * 2.0, 42.0 + rng.random() * 125.0, rng.choice((7.0, 10.0, 13.0, 16.0)), rng.random()]
            for _ in range(42)
        ]
        self._start_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _tick(self) -> None:
        if (time.monotonic() - self._start_ts) >= self.TOTAL_SEC:
            self._timer.stop()
            self.close()
            return
        self.update()

    def paintEvent(self, _event) -> None:
        t = min(1.0, (time.monotonic() - self._start_ts) / self.TOTAL_SEC)
        ease = 1.0 - (1.0 - t) ** 2.4
        alpha = int(248 * (1.0 - t ** 1.5))
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        for ang, max_d, sz, mix in self._shards:
            x = self._cx + math.cos(ang) * max_d * ease
            y = self._cy + math.sin(ang) * max_d * ease + (t * t) * 28.0
            cur_sz = max(3.0, sz * (1.0 - t * 0.5))
            p.setBrush(QColor(255, int(62 + mix * 105), int(38 + mix * 25), alpha))
            p.drawRect(QRectF(x - cur_sz / 2, y - cur_sz / 2, cur_sz, cur_sz))
            p.setBrush(QColor(255, 240, 210, int(alpha * 0.65)))
            p.drawRect(QRectF(x - cur_sz / 4, y - cur_sz / 4, cur_sz / 2, cur_sz / 2))


class TopRightDeleteZone(QWidget):
    """Floating top-right delete drop target shown ONLY while dragging a file card."""

    file_dropped_for_delete = Signal(str)  # item_id

    def __init__(self) -> None:
        super().__init__(None)
        self._hovered = False
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setFixedSize(164, 84)
        self._position_top_right()

    def _position_top_right(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.move(avail.right() - self.width() - 16, avail.top() + 16)

    def show_zone(self) -> None:
        self._position_top_right()
        self._hovered = False
        self.show()
        self.raise_()
        self.update()

    def hide_zone(self) -> None:
        self._hovered = False
        self.hide()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat("application/x-kaul-relay-id") or event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._hovered = True
            self.update()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasFormat("application/x-kaul-relay-id") or event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, _event) -> None:
        self._hovered = False
        self.update()

    def dropEvent(self, event) -> None:
        item_id = ""
        if event.mimeData().hasFormat("application/x-kaul-relay-id"):
            item_id = bytes(event.mimeData().data("application/x-kaul-relay-id")).decode("utf-8", errors="ignore").strip()
        self._hovered = False
        self.hide()
        if item_id:
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
            center = QPointF(self.x() + self.width() * 0.5, self.y() + self.height() * 0.5)
            burst = KaulDeleteShatterSplash(center)
            self._burst = burst
            burst.start()
            self.file_dropped_for_delete.emit(item_id)
        else:
            event.ignore()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(3, 3, self.width() - 6, self.height() - 6)
        bg = QColor(148, 18, 22, 232) if self._hovered else QColor(54, 8, 12, 218)
        border = QColor(255, 162, 68, 255) if self._hovered else QColor(255, 82, 58, 225)
        p.setBrush(bg)
        p.setPen(QPen(border, 2.2 if self._hovered else 1.5))
        p.drawRoundedRect(rect, 14.0, 14.0)

        # Crisp vector trash icon + label
        cx, cy = rect.center().x(), rect.top() + 28
        p.setPen(QPen(QColor(255, 226, 200), 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(cx - 11, cy - 7), QPointF(cx + 11, cy - 7))
        p.drawRect(QRectF(cx - 4, cy - 11, 8, 4))
        p.drawRoundedRect(QRectF(cx - 8, cy - 5, 16, 17), 2.5, 2.5)
        p.drawLine(QPointF(cx - 3, cy - 1), QPointF(cx - 3, cy + 8))
        p.drawLine(QPointF(cx + 3, cy - 1), QPointF(cx + 3, cy + 8))

        p.setFont(QFont("Microsoft YaHei UI", 9, QFont.Weight.Bold))
        p.setPen(QColor(255, 238, 226))
        p.drawText(
            QRectF(rect.left() + 6, rect.bottom() - 28, rect.width() - 12, 22),
            Qt.AlignmentFlag.AlignCenter,
            "放開移至垃圾桶" if self._hovered else "拖至垃圾桶",
        )


class _RelayCard(QFrame):
    """Single draggable file card displaying thumbnail + filename."""

    drag_started = Signal()
    drag_finished = Signal(str)  # item_id

    def __init__(self, entry: Dict, agent_on: bool = False, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self._agent_on = agent_on
        self._drag_start: Optional[QPoint] = None
        self.setFixedSize(76, 82)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip(f"{entry.get('filename', '')}\n拖出: 使用檔案 | 丟聊天框: 分析 | 丟回 Orb: 還原 | 丟右上角: 刪除")

        border = "rgba(255, 92, 58, 0.55)" if agent_on else "rgba(56, 189, 248, 0.45)"
        bg = "rgba(44, 8, 12, 225)" if agent_on else "rgba(10, 24, 44, 225)"
        hover = "rgba(92, 16, 20, 240)" if agent_on else "rgba(18, 42, 76, 240)"
        self.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border: 1px solid {border}; border-radius: 10px; }}"
            f"QFrame:hover {{ background-color: {hover}; }}"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 5, 4, 4)
        lay.setSpacing(3)

        thumb_lbl = QLabel()
        thumb_lbl.setFixedSize(48, 48)
        thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb_lbl.setStyleSheet("border: none; background: transparent;")
        pm = get_file_thumbnail(entry.get("relay_path", ""), size=48)
        thumb_lbl.setPixmap(pm)
        lay.addWidget(thumb_lbl, 0, Qt.AlignmentFlag.AlignHCenter)

        name = str(entry.get("filename", ""))
        short = name if len(name) <= 10 else name[:8] + "…"
        name_lbl = QLabel(short)
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setStyleSheet(
            "color: #ffeae0; font-size: 9px; font-weight: 600; border: none; background: transparent;"
            if agent_on
            else "color: #eaf6ff; font-size: 9px; font-weight: 600; border: none; background: transparent;"
        )
        lay.addWidget(name_lbl)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        if (event.position().toPoint() - self._drag_start).manhattanLength() < QApplication.startDragDistance():
            return
        self._drag_start = None
        rp = str(self.entry.get("relay_path", ""))
        if not rp or not Path(rp).exists():
            return

        self.drag_started.emit()
        drag = QDrag(self)
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(rp)])
        mime.setData("application/x-kaul-relay-id", str(self.entry.get("id", "")).encode("utf-8"))
        drag.setMimeData(mime)
        pm = get_file_thumbnail(rp, size=48)
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(pm.width() // 2, pm.height() // 2))
        drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction)
        self.drag_finished.emit(str(self.entry.get("id", "")))


class FileRelayWindow(QWidget):
    """Independent floating File Relay Station window anchored below the Small Orb."""

    toast_requested = Signal(str)

    def __init__(self, store: Optional[FileRelayStore] = None) -> None:
        super().__init__(None)
        self.store = store if store is not None else FileRelayStore()
        self._agent_on = False
        self._theme_start = "#38bdf8"
        self._theme_end = "#0d47a1"
        self.delete_zone = TopRightDeleteZone()
        self.delete_zone.file_dropped_for_delete.connect(self._on_delete_dropped)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._root = QFrame(self)
        self._root.setObjectName("relayRoot")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._root)

        rl = QVBoxLayout(self._root)
        rl.setContentsMargins(10, 8, 10, 8)
        rl.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self._title_lbl = QLabel("文件中轉站")
        self._count_lbl = QLabel(f"0/{self.store.max_files}")
        hdr.addWidget(self._title_lbl)
        hdr.addStretch(1)
        hdr.addWidget(self._count_lbl)
        rl.addLayout(hdr)

        self._grid = QGridLayout()
        self._grid.setSpacing(6)
        rl.addLayout(self._grid)

        self._apply_style()
        self.refresh()

    def set_theme(self, agent_on: bool, start_hex: str = "#38bdf8", end_hex: str = "#0d47a1", code_on: bool = False) -> None:
        self._agent_on = bool(agent_on)
        self._code_on = bool(code_on)
        self._theme_start = start_hex or "#38bdf8"
        self._theme_end = end_hex or "#0d47a1"
        self._apply_style()
        self.refresh()

    def _apply_style(self) -> None:
        if getattr(self, "_code_on", False):
            self._root.setStyleSheet(
                "QFrame#relayRoot { background-color: rgba(4, 24, 16, 232); "
                "border: 1.4px solid rgba(74, 222, 128, 0.78); border-radius: 14px; }"
            )
            self._title_lbl.setStyleSheet("color: #dcfce7; font-size: 11px; font-weight: bold; border: none; background: transparent;")
            self._count_lbl.setStyleSheet("color: #4ade80; font-size: 10px; font-weight: bold; border: none; background: transparent;")
        elif self._agent_on:
            self._root.setStyleSheet(
                "QFrame#relayRoot { background-color: rgba(26, 4, 8, 228); "
                "border: 1.4px solid rgba(255, 86, 56, 0.72); border-radius: 14px; }"
            )
            self._title_lbl.setStyleSheet("color: #ffddcf; font-size: 11px; font-weight: bold; border: none; background: transparent;")
            self._count_lbl.setStyleSheet("color: #ff9c42; font-size: 10px; font-weight: bold; border: none; background: transparent;")
        else:
            self._root.setStyleSheet(
                "QFrame#relayRoot { background-color: rgba(6, 16, 32, 226); "
                "border: 1.4px solid rgba(56, 189, 248, 0.58); border-radius: 14px; }"
            )
            self._title_lbl.setStyleSheet("color: #dff4ff; font-size: 11px; font-weight: bold; border: none; background: transparent;")
            self._count_lbl.setStyleSheet("color: #38bdf8; font-size: 10px; font-weight: bold; border: none; background: transparent;")

    def _on_delete_dropped(self, item_id: str) -> None:
        ok, msg = self.store.delete_file(item_id)
        self.refresh()
        self.toast_requested.emit(msg)

    def _on_card_drag_finished(self, _item_id: str) -> None:
        self.delete_zone.hide_zone()
        self.store.prune_missing()
        self.refresh()

    def refresh(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        items = self.store.items()
        self._count_lbl.setText(f"{len(items)}/{self.store.max_files}")
        if not items:
            self.hide()
            return

        cols = min(5, max(1, len(items)))
        for idx, entry in enumerate(items):
            card = _RelayCard(entry, agent_on=self._agent_on, parent=self._root)
            card.drag_started.connect(self.delete_zone.show_zone)
            card.drag_finished.connect(self._on_card_drag_finished)
            self._grid.addWidget(card, idx // 5, idx % 5)

        rows = (len(items) + 4) // 5
        self.setFixedSize(cols * 82 + 22, rows * 88 + 40)
        self.adjustSize()

    def anchor_below(self, orb_pos: QPoint, orb_w: int = 168, orb_h: int = 128) -> None:
        if self.store.count() == 0:
            self.hide()
            return
        screen = QApplication.primaryScreen()
        x = orb_pos.x() + (orb_w - self.width()) // 2
        y = orb_pos.y() + orb_h + 6
        if screen is not None:
            avail = screen.availableGeometry()
            x = max(avail.left() + 8, min(x, avail.right() - self.width() - 8))
            if y + self.height() > avail.bottom() - 8:
                y = max(avail.top() + 8, orb_pos.y() - self.height() - 8)
        self.move(x, y)
