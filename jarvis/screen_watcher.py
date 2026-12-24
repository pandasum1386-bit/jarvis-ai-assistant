"""Always-on background Screen Watcher for J.A.R.V.I.S. personal AI companion.

Quietly monitors screen changes at a low interval, deduplicates unchanged frames,
tracks active window history, and maintains a rolling visual/OCR context buffer so
J.A.R.V.I.S. always knows what you are looking at without manual screenshots.
"""

from __future__ import annotations

import io
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Deque, List, Optional

from .screen_capture import (
    capture_screen,
    extract_text_from_jpeg_b64,
    get_active_window_info,
)


@dataclass
class ScreenSnapshot:
    timestamp: str
    window_info: str
    jpeg_b64: str
    ocr_text: str = ""
    width: int = 0
    height: int = 0


def compute_frame_signature(jpeg_bytes: bytes) -> Optional[List[int]]:
    """Compute a fast 16x16 grayscale signature to detect whether the screen changed."""
    try:
        from PIL import Image  # type: ignore

        img = Image.open(io.BytesIO(jpeg_bytes)).convert("L").resize((16, 16))
        return list(img.getdata())
    except Exception:
        return None


def frame_diff_ratio(sig_a: Optional[List[int]], sig_b: Optional[List[int]]) -> float:
    """Return normalized mean absolute pixel difference in [0.0, 1.0]."""
    if not sig_a or not sig_b or len(sig_a) != len(sig_b):
        return 1.0
    total = sum(abs(a - b) for a, b in zip(sig_a, sig_b))
    return total / (len(sig_a) * 255.0)


class ScreenWatcher:
    """Daemon thread that watches the screen and maintains a rolling context buffer."""

    def __init__(
        self,
        get_interval_sec: Callable[[], float] = lambda: 4.0,
        should_extract_ocr: Callable[[], bool] = lambda: False,
        on_snapshot: Optional[Callable[[ScreenSnapshot], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        max_history: int = 6,
        change_threshold: float = 0.015,
        capture_fn: Optional[Callable[[], tuple[bytes, str, int, int]]] = None,
    ) -> None:
        self.get_interval_sec = get_interval_sec
        self.should_extract_ocr = should_extract_ocr
        self.on_snapshot = on_snapshot
        self.on_error = on_error
        self.change_threshold = change_threshold
        self._capture_fn = capture_fn

        self._lock = threading.Lock()
        self._history: Deque[ScreenSnapshot] = deque(maxlen=max_history)
        self._last_sig: Optional[List[int]] = None
        self._stop_event = threading.Event()
        self._paused = True
        self._thread: Optional[threading.Thread] = None

    def is_watching(self) -> bool:
        return not self._paused and self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        self._paused = False
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="JarvisScreenWatcher", daemon=True)
        self._thread.start()

    def pause(self) -> None:
        self._paused = True

    def stop(self) -> None:
        self._paused = True
        self._stop_event.set()

    def latest_snapshot(self) -> Optional[ScreenSnapshot]:
        with self._lock:
            return self._history[-1] if self._history else None

    def latest_image_b64(self) -> Optional[str]:
        snap = self.latest_snapshot()
        return snap.jpeg_b64 if snap else None

    def clear(self) -> None:
        with self._lock:
            self._history.clear()
            self._last_sig = None

    def capture_once(self, force: bool = False) -> Optional[ScreenSnapshot]:
        """Capture one frame and append to rolling history if the screen changed."""
        if self._capture_fn is not None:
            jpeg_bytes, b64, w, h = self._capture_fn()
        else:
            cap = capture_screen(monitor_index=1, max_dim=1280, quality=72)
            jpeg_bytes, b64, w, h = cap.jpeg_bytes, cap.base64_jpeg, cap.width, cap.height

        sig = compute_frame_signature(jpeg_bytes)
        if not force and self._last_sig is not None:
            if frame_diff_ratio(self._last_sig, sig) < self.change_threshold:
                return None

        self._last_sig = sig
        win_info = get_active_window_info()
        ocr_text = ""
        if self.should_extract_ocr():
            try:
                ocr_text = extract_text_from_jpeg_b64(b64)
            except Exception:
                ocr_text = ""

        snap = ScreenSnapshot(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            window_info=win_info,
            jpeg_b64=b64,
            ocr_text=ocr_text,
            width=w,
            height=h,
        )
        with self._lock:
            self._history.append(snap)
        if self.on_snapshot:
            try:
                self.on_snapshot(snap)
            except Exception:
                pass
        return snap

    def build_watch_context(self, include_latest_ocr: bool = True) -> str:
        """Format a compact timeline of recent screen observations for the AI."""
        with self._lock:
            snaps = list(self._history)
        if not snaps:
            return ""
        lines: List[str] = ["[Live Screen Watch Context]"]
        for s in snaps[-4:]:
            first_win = s.window_info.splitlines()[0] if s.window_info else f"Screen {s.width}x{s.height}"
            lines.append(f"- {s.timestamp}: {first_win}")
        latest = snaps[-1]
        if include_latest_ocr and latest.ocr_text:
            snippet = latest.ocr_text[:4500]
            lines.append(f"\n[Latest Watched Screen Details ({latest.timestamp})]\n{snippet}")
        elif latest.window_info:
            lines.append(f"\n[Current Windows ({latest.timestamp})]\n{latest.window_info}")
        return "\n".join(lines)

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            if not self._paused:
                try:
                    self.capture_once(force=False)
                except Exception as exc:
                    if self.on_error:
                        try:
                            self.on_error(str(exc))
                        except Exception:
                            pass
            interval = max(1.5, float(self.get_interval_sec() or 4.0))
            # Sleep in short slices so stop/pause responds quickly
            waited = 0.0
            while waited < interval and not self._stop_event.is_set():
                step = min(0.25, interval - waited)
                time.sleep(step)
                waited += step
