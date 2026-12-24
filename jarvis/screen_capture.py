"""Cross-platform screen capture + local OCR screen reader for J.A.R.V.I.S."""

from __future__ import annotations

import base64
import io
import sys
from dataclasses import dataclass
from typing import List, Optional, Tuple

_OCR_ENGINE = None


@dataclass
class CapturedScreen:
    jpeg_bytes: bytes
    width: int
    height: int
    original_width: int
    original_height: int
    monitor_index: int = 1

    @property
    def base64_jpeg(self) -> str:
        return base64.b64encode(self.jpeg_bytes).decode("ascii")

    @property
    def data_url(self) -> str:
        return f"data:image/jpeg;base64,{self.base64_jpeg}"

    def summary(self) -> str:
        kb = len(self.jpeg_bytes) / 1024
        return (
            f"Screen captured (monitor {self.monitor_index}: "
            f"{self.original_width}x{self.original_height} -> "
            f"{self.width}x{self.height}, {kb:.1f} KB JPEG)"
        )


def _resize_and_encode(img, max_dim: int = 1440, quality: int = 80) -> Tuple[bytes, int, int]:
    """Convert PIL Image to RGB, cap max dimension, and encode as JPEG."""
    orig_w, orig_h = img.size
    rgb = img.convert("RGB")
    if max(orig_w, orig_h) > max_dim:
        scale = max_dim / float(max(orig_w, orig_h))
        new_size = (max(1, int(orig_w * scale)), max(1, int(orig_h * scale)))
        rgb = rgb.resize(new_size)
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue(), rgb.size[0], rgb.size[1]


def list_monitors() -> list[dict]:
    """Return available monitor descriptors using mss when available."""
    try:
        import mss  # type: ignore

        with mss.mss() as sct:
            return [dict(m) for m in sct.monitors]
    except Exception:
        return []


def get_active_window_info() -> str:
    """Return active window title and visible window titles on Windows (no extra deps)."""
    if not sys.platform.startswith("win"):
        return ""
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        active_title = buf.value.strip()

        visible_titles: List[str] = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _enum_cb(h, _lparam):
            if user32.IsWindowVisible(h):
                n = user32.GetWindowTextLengthW(h)
                if n > 0:
                    b = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(h, b, n + 1)
                    t = b.value.strip()
                    if t and t != "J.A.R.V.I.S." and t not in visible_titles:
                        visible_titles.append(t)
            return True

        user32.EnumWindows(_enum_cb, 0)
        lines: List[str] = []
        if active_title:
            lines.append(f"Active Window: {active_title}")
        if visible_titles:
            lines.append("Open Windows: " + " | ".join(visible_titles[:12]))
        return "\n".join(lines)
    except Exception:
        return ""


def extract_text_from_jpeg_b64(jpeg_b64: str) -> str:
    """Run local offline OCR on a base64 JPEG screenshot (for DeepSeek & text-only local LLMs)."""
    global _OCR_ENGINE
    raw = base64.b64decode(jpeg_b64)
    win_info = get_active_window_info()
    ocr_lines: List[str] = []
    ocr_note = ""

    # Engine 1: RapidOCR (fast offline ONNX OCR, supports English + Chinese, no Tesseract needed)
    try:
        if _OCR_ENGINE is None:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            _OCR_ENGINE = RapidOCR()
        result, _elapse = _OCR_ENGINE(raw)
        if result:
            for item in result:
                if len(item) >= 2 and item[1]:
                    ocr_lines.append(str(item[1]).strip())
    except ImportError:
        # Engine 2: pytesseract fallback if installed
        try:
            from PIL import Image  # type: ignore
            import pytesseract  # type: ignore

            txt = pytesseract.image_to_string(Image.open(io.BytesIO(raw))).strip()
            if txt:
                ocr_lines = [line.strip() for line in txt.splitlines() if line.strip()]
        except Exception:
            ocr_note = (
                "(Local OCR package not installed. Install 'rapidocr-onnxruntime' for full "
                "screen text reading with DeepSeek/text-only local models, or use a vision "
                "model like Ollama qwen2.5vl:7b.)"
            )
    except Exception as exc:
        ocr_note = f"(OCR error: {exc})"

    sections: List[str] = []
    if win_info:
        sections.append(win_info)
    if ocr_lines:
        joined = "\n".join(ocr_lines)
        if len(joined) > 12_000:
            joined = joined[:12_000] + "\n...[OCR text truncated]"
        sections.append("[Screen Text (OCR)]\n" + joined)
    elif ocr_note:
        sections.append(ocr_note)
    else:
        sections.append("[Screen Text (OCR)] No readable text detected on screen.")
    return "\n\n".join(sections)


def capture_screen(
    monitor_index: int = 1,
    max_dim: int = 1440,
    quality: int = 80,
) -> CapturedScreen:
    """Capture the user's screen using mss (preferred) or Pillow ImageGrab."""
    from PIL import Image  # type: ignore

    # Primary fast path: mss
    try:
        import mss  # type: ignore

        with mss.mss() as sct:
            monitors = sct.monitors
            idx = monitor_index if 0 <= monitor_index < len(monitors) else (1 if len(monitors) > 1 else 0)
            raw = sct.grab(monitors[idx])
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            orig_w, orig_h = img.size
            data, w, h = _resize_and_encode(img, max_dim=max_dim, quality=quality)
            return CapturedScreen(
                jpeg_bytes=data,
                width=w,
                height=h,
                original_width=orig_w,
                original_height=orig_h,
                monitor_index=idx,
            )
    except Exception as mss_err:
        # Fallback: Pillow ImageGrab
        try:
            from PIL import ImageGrab  # type: ignore

            img = ImageGrab.grab()
            orig_w, orig_h = img.size
            data, w, h = _resize_and_encode(img, max_dim=max_dim, quality=quality)
            return CapturedScreen(
                jpeg_bytes=data,
                width=w,
                height=h,
                original_width=orig_w,
                original_height=orig_h,
                monitor_index=1,
            )
        except Exception as pil_err:
            raise RuntimeError(
                f"Screen capture failed. mss error: {mss_err}; ImageGrab error: {pil_err}"
            ) from pil_err


def load_image_file(path: str, max_dim: int = 1440, quality: int = 82) -> CapturedScreen:
    """Load a local image file and encode it for vision API calls."""
    from PIL import Image  # type: ignore

    img = Image.open(path)
    orig_w, orig_h = img.size
    data, w, h = _resize_and_encode(img, max_dim=max_dim, quality=quality)
    return CapturedScreen(
        jpeg_bytes=data,
        width=w,
        height=h,
        original_width=orig_w,
        original_height=orig_h,
        monitor_index=0,
    )
