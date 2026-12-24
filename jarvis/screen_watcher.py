"""Low-CPU Smart Screen Watcher for J.A.R.V.I.S.

Modes:
- "smart" (default, ~0% idle CPU): Only tracks the active window title in the background.
  Screenshots and OCR run *on demand* right when you ask a question, cached by frame hash
  so follow-up questions reuse the same result with zero wasted CPU.
- "periodic": Optionally captures a tiny thumbnail every N seconds and only compresses /
  runs OCR when the screen actually changes by more than the threshold.
- "off": Manual SCAN SCREEN only.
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
    sig: Optional[List[int]] = None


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
    """Low-CPU background screen & active-window watcher with on-demand OCR caching."""

    def __init__(
        self,
        get_interval_sec: Callable[[], float] = lambda: 10.0,
        get_mode: Callable[[], str] = lambda: "smart",
        should_extract_ocr: Callable[[], bool] = lambda: False,
        on_snapshot: Optional[Callable[[ScreenSnapshot], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        max_history: int = 6,
        change_threshold: float = 0.02,
        capture_fn: Optional[Callable[[], tuple[bytes, str, int, int]]] = None,
    ) -> None:
        self.get_interval_sec = get_interval_sec
        self.get_mode = get_mode
        self.should_extract_ocr = should_extract_ocr
        self.on_snapshot = on_snapshot
        self.on_error = on_error
        self.change_threshold = change_threshold
        self._capture_fn = capture_fn

        self._lock = threading.Lock()
        self._history: Deque[ScreenSnapshot] = deque(maxlen=max_history)
        self._window_history: Deque[str] = deque(maxlen=8)
        self._last_window_title: str = ""
        self._last_sig: Optional[List[int]] = None
        self._cached_ocr_sig: Optional[List[int]] = None
        self._cached_ocr_text: str = ""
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
            self._window_history.clear()
            self._last_window_title = ""
            self._last_sig = None
            self._cached_ocr_sig = None
            self._cached_ocr_text = ""

    def poll_window_only(self) -> Optional[str]:
        """Ultra-cheap active window tracker (~0% CPU, no screenshot or OCR)."""
        win_info = get_active_window_info()
        if not win_info:
            return None
        first_line = win_info.splitlines()[0].strip()
        if first_line and first_line != self._last_window_title:
            self._last_window_title = first_line
            ts = datetime.now().strftime("%H:%M:%S")
            with self._lock:
                self._window_history.append(f"- {ts}: {first_line}")
            if self.on_snapshot:
                try:
                    self.on_snapshot(
                        ScreenSnapshot(timestamp=ts, window_info=win_info, jpeg_b64="")
                    )
                except Exception:
                    pass
            return first_line
        return None

    def capture_once(self, force: bool = False, run_ocr: Optional[bool] = None) -> Optional[ScreenSnapshot]:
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
        should_ocr = self.should_extract_ocr() if run_ocr is None else bool(run_ocr)
        ocr_text = ""
        if should_ocr:
            if sig is not None and self._cached_ocr_sig is not None and frame_diff_ratio(self._cached_ocr_sig, sig) < 0.01:
                ocr_text = self._cached_ocr_text
            else:
                try:
                    ocr_text = extract_text_from_jpeg_b64(b64)
                    self._cached_ocr_sig = sig
                    self._cached_ocr_text = ocr_text
                except Exception:
                    ocr_text = ""

        snap = ScreenSnapshot(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            window_info=win_info,
            jpeg_b64=b64,
            ocr_text=ocr_text,
            width=w,
            height=h,
            sig=sig,
        )
        with self._lock:
            self._history.append(snap)
        if self.on_snapshot:
            try:
                self.on_snapshot(snap)
            except Exception:
                pass
        return snap

    def capture_for_query(self, need_ocr: bool) -> Optional[ScreenSnapshot]:
        """Smart low-CPU capture invoked ONLY right when the user asks a question."""
        try:
            snap = self.capture_once(force=True, run_ocr=need_ocr)
            return snap or self.latest_snapshot()
        except Exception as exc:
            if self.on_error:
                try:
                    self.on_error(str(exc))
                except Exception:
                    pass
            return self.latest_snapshot()

    def build_watch_context(self, include_latest_ocr: bool = True) -> str:
        """Format a compact timeline of recent windows and latest watched screen for the AI."""
        with self._lock:
            win_lines = list(self._window_history)
            snaps = list(self._history)
        if not win_lines and not snaps:
            return ""

        lines: List[str] = ["[Live Screen Watch Context]"]
        if win_lines:
            lines.extend(win_lines[-5:])
        else:
            for s in snaps[-4:]:
                first_win = s.window_info.splitlines()[0] if s.window_info else f"Screen {s.width}x{s.height}"
                lines.append(f"- {s.timestamp}: {first_win}")

        if snaps:
            latest = snaps[-1]
            if include_latest_ocr and latest.ocr_text:
                snippet = latest.ocr_text[:4500]
                lines.append(f"\n[Latest Watched Screen Details ({latest.timestamp})]\n{snippet}")
            elif latest.window_info:
                lines.append(f"\n[Current Windows ({latest.timestamp})]\n{latest.window_info}")
        return "\n".join(lines)

    def _loop(self) -> None:
        last_periodic_ts = 0.0
        while not self._stop_event.is_set():
            if not self._paused:
                mode = (self.get_mode() or "smart").lower()
                try:
                    # Cheap active-window tracking uses nearly 0% CPU
                    if mode in ("smart", "periodic"):
                        self.poll_window_only()
                    # Heavy screenshot capture ONLY runs in explicit "periodic" mode, never "smart"
                    if mode == "periodic":
                        interval = max(4.0, float(self.get_interval_sec() or 10.0))
                        now = time.time()
                        if now - last_periodic_ts >= interval:
                            last_periodic_ts = now
                            # Never burn CPU running OCR during idle background loop!
                            self.capture_once(force=False, run_ocr=False)
                except Exception as exc:
                    if self.on_error:
                        try:
                            self.on_error(str(exc))
                        except Exception:
                            pass

            sleep_sec = 2.0
            waited = 0.0
            while waited < sleep_sec and not self._stop_event.is_set():
                step = min(0.25, sleep_sec - waited)
                time.sleep(step)
                waited += step
