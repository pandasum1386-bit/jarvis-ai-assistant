"""Lightweight Windows User-Input Interrupt & Double-Esc Killswitch (adapted from FreeFall).

Strictly listen-only: low-level hooks always call CallNextHookEx and never modify
or block real user input. Events tagged with JARVIS_INPUT_TAG in dwExtraInfo are
ignored so JARVIS never interrupts itself.
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Callable, Optional

from .pc_control import JARVIS_INPUT_TAG

VK_ESCAPE = 0x1B
DOUBLE_ESC_WINDOW_SEC = 1.0


class UserInterruptState:
    """Pure-Python state tracker for double-Esc and user-takeover detection (testable on any OS)."""

    def __init__(
        self,
        on_interrupt: Callable[[str], None],
        yield_on_user_input: bool = False,
        double_esc_window: float = DOUBLE_ESC_WINDOW_SEC,
    ) -> None:
        self._on_interrupt = on_interrupt
        self._yield_on_user_input = bool(yield_on_user_input)
        self._double_esc_window = float(double_esc_window)
        self._last_esc_ts = 0.0
        self._fired = False

    def reset(self) -> None:
        self._last_esc_ts = 0.0
        self._fired = False

    def handle(self, kind: str, vk_code: Optional[int], tagged: bool, now: Optional[float] = None) -> bool:
        """Process a hook event. Returns True if an interrupt was triggered."""
        if tagged or self._fired:
            return False
        ts = time.monotonic() if now is None else float(now)

        if kind == "key_down" and vk_code == VK_ESCAPE:
            if self._last_esc_ts > 0.0 and (ts - self._last_esc_ts) <= self._double_esc_window:
                self._fired = True
                self._on_interrupt("double_esc")
                return True
            self._last_esc_ts = ts
            return False

        if self._yield_on_user_input and kind in ("key_down", "mouse_down", "scroll"):
            self._fired = True
            self._on_interrupt(f"user_{kind}")
            return True

        return False


class UserInterruptMonitor:
    """Background listen-only Win32 hook active only while an agent turn runs."""

    def __init__(
        self,
        on_interrupt: Callable[[str], None],
        yield_on_user_input: bool = False,
    ) -> None:
        self.state = UserInterruptState(on_interrupt=on_interrupt, yield_on_user_input=yield_on_user_input)
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self.error: Optional[str] = None

    def start(self) -> None:
        if not sys.platform.startswith("win"):
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                self.state.reset()
                return
            self.state.reset()
            self.error = None
            self._ready.clear()
            self._thread = threading.Thread(target=self._run, name="JarvisInputInterrupt", daemon=True)
            self._thread.start()
        self._ready.wait(timeout=1.0)

    def stop(self) -> None:
        with self._lock:
            tid = self._thread_id
            t = self._thread
            self._thread = None
            self._thread_id = None
        if sys.platform.startswith("win") and tid:
            try:
                import ctypes

                ctypes.windll.user32.PostThreadMessageW(tid, 0x0012, 0, 0)  # WM_QUIT
            except Exception:
                pass
        if t is not None and t.is_alive():
            t.join(timeout=0.5)

    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes

        WH_KEYBOARD_LL = 13
        WH_MOUSE_LL = 14
        WM_KEYDOWN = 0x0100
        WM_SYSKEYDOWN = 0x0104
        MOUSE_DOWN_MSGS = {0x0201: "mouse_down", 0x0204: "mouse_down", 0x0207: "mouse_down", 0x020A: "scroll", 0x020E: "scroll"}

        LRESULT = ctypes.c_ssize_t
        ULONG_PTR = ctypes.c_size_t

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ("vkCode", wintypes.DWORD),
                ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR),
            ]

        class MSLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ("pt", wintypes.POINT),
                ("mouseData", wintypes.DWORD),
                ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR),
            ]

        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HANDLE
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
        user32.UnhookWindowsHookEx.restype = wintypes.BOOL
        user32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        user32.GetMessageW.restype = ctypes.c_int
        user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        user32.PeekMessageW.restype = wintypes.BOOL
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HANDLE

        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)

        def kb_proc(n_code, wparam, lparam):
            if n_code >= 0 and int(wparam) in (WM_KEYDOWN, WM_SYSKEYDOWN):
                try:
                    info = KBDLLHOOKSTRUCT.from_address(int(lparam))
                    self.state.handle("key_down", int(info.vkCode), int(info.dwExtraInfo) == JARVIS_INPUT_TAG)
                except Exception:
                    pass
            return user32.CallNextHookEx(None, n_code, wparam, lparam)

        def ms_proc(n_code, wparam, lparam):
            if n_code >= 0:
                kind = MOUSE_DOWN_MSGS.get(int(wparam))
                if kind is not None:
                    try:
                        info = MSLLHOOKSTRUCT.from_address(int(lparam))
                        self.state.handle(kind, None, int(info.dwExtraInfo) == JARVIS_INPUT_TAG)
                    except Exception:
                        pass
            return user32.CallNextHookEx(None, n_code, wparam, lparam)

        kb_cb = HOOKPROC(kb_proc)
        ms_cb = HOOKPROC(ms_proc)
        hmod = kernel32.GetModuleHandleW(None)
        hk = user32.SetWindowsHookExW(WH_KEYBOARD_LL, kb_cb, hmod, 0)
        if not hk:
            self.error = f"keyboard hook error {ctypes.get_last_error()}"
            self._ready.set()
            return
        hm = user32.SetWindowsHookExW(WH_MOUSE_LL, ms_cb, hmod, 0)
        if not hm:
            user32.UnhookWindowsHookEx(hk)
            self.error = f"mouse hook error {ctypes.get_last_error()}"
            self._ready.set()
            return

        self._thread_id = int(kernel32.GetCurrentThreadId())
        self._ready.set()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            user32.UnhookWindowsHookEx(hm)
            user32.UnhookWindowsHookEx(hk)
            self._thread_id = None
