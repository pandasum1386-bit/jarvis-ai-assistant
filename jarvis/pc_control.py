"""PC Cursor / Keyboard Control & App/Website Permissions Guard for J.A.R.V.I.S.

Uses native Win32 ctypes on Windows (zero extra dependencies) with:
- Strict allowlist / blocklist rules for apps and website domains.
- Smooth cursor glide so the user can visually follow J.A.R.V.I.S. actions.
- Unicode-friendly typing (supports English & Chinese).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.parse
from typing import Dict, List, Optional, Tuple

# Default safe app aliases mapped to Windows commands
COMMON_APP_ALIASES: Dict[str, str] = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "firefox": "firefox",
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "vscode": "code",
    "vs code": "code",
    "code": "code",
    "paint": "mspaint.exe",
    "spotify": "spotify",
    "discord": "discord",
    "telegram": "telegram",
    "whatsapp": "whatsapp",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "settings": "ms-settings:",
}

DEFAULT_BLOCKED_APPS = "cmd, powershell, pwsh, regedit, taskmgr, diskpart, format, wscript, cscript"
DEFAULT_ALLOWED_APPS = "chrome, edge, firefox, notepad, calc, explorer, code, spotify, paint, word, excel"

# Virtual-key codes for common keys on Windows
_VK_MAP: Dict[str, int] = {
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "del": 0x2E,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pgup": 0x21,
    "pagedown": 0x22,
    "pgdn": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "shift": 0x10,
    "win": 0x5B,
    "windows": 0x5B,
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
}


def parse_rule_list(raw: str) -> List[str]:
    """Parse comma- or newline-separated allow/block rules into lowercase tokens."""
    if not raw:
        return []
    tokens: List[str] = []
    for part in raw.replace("\n", ",").split(","):
        t = part.strip().lower()
        if t and t not in tokens:
            tokens.append(t)
    return tokens


def check_app_permission(
    app_name: str,
    allowed_raw: str = "",
    blocked_raw: str = "",
) -> Tuple[bool, str]:
    """Evaluate whether J.A.R.V.I.S. is permitted to launch `app_name`."""
    cleaned = (app_name or "").strip().lower()
    if not cleaned:
        return False, "App name cannot be empty."

    blocked = parse_rule_list(blocked_raw)
    for rule in blocked:
        if rule in cleaned or cleaned in rule:
            return False, f"Blocked by your rules: '{app_name}' matches blocked app '{rule}'."

    allowed = parse_rule_list(allowed_raw)
    if allowed:
        for rule in allowed:
            if rule in cleaned or cleaned in rule:
                return True, f"Allowed by rule '{rule}'."
        return (
            False,
            f"Not in your Allowed Apps list: '{app_name}'. Add it in Settings → PC CONTROL & PERMISSIONS.",
        )
    return True, "Allowed (no allowlist restriction set)."


def check_domain_permission(
    url: str,
    allowed_raw: str = "",
    blocked_raw: str = "",
) -> Tuple[bool, str]:
    """Evaluate whether J.A.R.V.I.S. is permitted to open or fetch `url`."""
    parsed = urllib.parse.urlparse((url or "").strip().lower())
    host = (parsed.netloc or url).lower()
    if host.startswith("www."):
        host = host[4:]

    blocked = parse_rule_list(blocked_raw)
    for rule in blocked:
        r = rule.removeprefix("https://").removeprefix("http://").removeprefix("www.").strip("/")
        if r and (r in host or host.endswith(r)):
            return False, f"Blocked website: '{host}' matches your blocked rule '{rule}'."

    allowed = parse_rule_list(allowed_raw)
    if allowed:
        for rule in allowed:
            r = rule.removeprefix("https://").removeprefix("http://").removeprefix("www.").strip("/")
            if r and (r in host or host.endswith(r)):
                return True, f"Allowed website matching '{rule}'."
        return (
            False,
            f"Website '{host}' is not in your Allowed Websites list. Update Settings → PC CONTROL & PERMISSIONS.",
        )
    return True, "Allowed."


def get_screen_size() -> Tuple[int, int]:
    """Return primary screen (width, height)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes

            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))
        except Exception:
            pass
    return (1920, 1080)


def get_cursor_pos() -> Tuple[int, int]:
    if not sys.platform.startswith("win"):
        return (0, 0)
    import ctypes
    from ctypes import wintypes

    pt = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))  # type: ignore[attr-defined]
    return int(pt.x), int(pt.y)


def move_mouse_smooth(x: int, y: int, duration_sec: float = 0.25, steps: int = 18) -> Tuple[int, int]:
    """Glide the cursor smoothly so the user can visually track AI cursor movement."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor control is only available on Windows.")
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    sw, sh = get_screen_size()
    tx = max(0, min(int(x), sw - 1))
    ty = max(0, min(int(y), sh - 1))
    sx, sy = get_cursor_pos()

    n = max(1, int(steps))
    dt = max(0.0, duration_sec / n)
    for i in range(1, n + 1):
        t = i / n
        # Smooth ease-out cubic
        ease = 1.0 - (1.0 - t) ** 3
        cx = int(sx + (tx - sx) * ease)
        cy = int(sy + (ty - sy) * ease)
        user32.SetCursorPos(cx, cy)
        if dt:
            time.sleep(dt)
    return tx, ty


def click_mouse(
    x: Optional[int] = None,
    y: Optional[int] = None,
    button: str = "left",
    double: bool = False,
) -> str:
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor control is only available on Windows.")
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    if x is not None and y is not None:
        tx, ty = move_mouse_smooth(int(x), int(y))
    else:
        tx, ty = get_cursor_pos()

    btn = (button or "left").lower().strip()
    if btn == "right":
        down, up = 0x0008, 0x0010
    elif btn == "middle":
        down, up = 0x0020, 0x0040
    else:
        down, up = 0x0002, 0x0004
        btn = "left"

    clicks = 2 if double else 1
    for _ in range(clicks):
        user32.mouse_event(down, 0, 0, 0, 0)
        time.sleep(0.03)
        user32.mouse_event(up, 0, 0, 0, 0)
        if clicks == 2:
            time.sleep(0.06)

    kind = "Double-clicked" if double else "Clicked"
    return f"{kind} {btn} mouse button at ({tx}, {ty})."


def scroll_screen(amount: int) -> str:
    """Scroll vertically: positive = up, negative = down (e.g. -5 or 5)."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor control is only available on Windows.")
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    wheel_delta = int(amount) * 120
    user32.mouse_event(0x0800, 0, 0, wheel_delta, 0)
    direction = "up" if wheel_delta >= 0 else "down"
    return f"Scrolled {direction} by {abs(int(amount))} step(s)."


def _vk_for_key(key_name: str) -> int:
    k = key_name.strip().lower()
    if k in _VK_MAP:
        return _VK_MAP[k]
    if len(k) == 1:
        return ord(k.upper())
    raise ValueError(f"Unsupported key: '{key_name}'")


def press_hotkey(keys: str) -> str:
    """Press a key or hotkey combo like 'ctrl+t', 'alt+tab', or 'enter'."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC keyboard control is only available on Windows.")
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    parts = [p.strip() for p in (keys or "").split("+") if p.strip()]
    if not parts:
        raise ValueError("Hotkey cannot be empty.")
    vks = [_vk_for_key(p) for p in parts]
    KEYEVENTF_KEYUP = 0x0002
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.02)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.02)
    return f"Pressed hotkey: {'+'.join(parts)}"


def type_text_unicode(text: str) -> str:
    """Type arbitrary Unicode text (English & Chinese) via Windows SendInput KEYEVENTF_UNICODE."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC keyboard control is only available on Windows.")
    import ctypes
    from ctypes import wintypes

    INPUT_KEYBOARD = 1
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    for ch in text:
        if ch == "\n":
            press_hotkey("enter")
            continue
        code = ord(ch)
        for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
            inp = INPUT(
                type=INPUT_KEYBOARD,
                u=_INPUT_UNION(ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=flags, time=0, dwExtraInfo=None)),
            )
            user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))
        time.sleep(0.008)
    return f"Typed {len(text)} character(s)."


def launch_application(app_name: str) -> str:
    """Launch an application by alias, command, or path (call check_app_permission first!)."""
    cleaned = (app_name or "").strip()
    key = cleaned.lower()
    target = COMMON_APP_ALIASES.get(key, cleaned)

    if sys.platform.startswith("win"):
        try:
            os.startfile(target)  # type: ignore[attr-defined]
        except Exception:
            subprocess.Popen(target, shell=True)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-a", target])
    else:
        subprocess.Popen([target])
    return f"Launched application: {cleaned} ({target})"
