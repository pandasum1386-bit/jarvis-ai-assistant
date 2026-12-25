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


def _win32_send_inputs(inputs: list) -> int:
    """Call Win32 SendInput with a properly sized INPUT struct (x86/x64 safe)."""
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    if not inputs:
        return 0
    arr = (type(inputs[0]) * len(inputs))(*inputs)
    return int(user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(inputs[0])))


def _make_win32_input_types():
    import ctypes
    from ctypes import wintypes

    ULONG_PTR = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]

    return INPUT, _INPUT_UNION, MOUSEINPUT, KEYBDINPUT


def click_mouse(
    x: Optional[int] = None,
    y: Optional[int] = None,
    button: str = "left",
    double: bool = False,
) -> str:
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor control is only available on Windows.")

    INPUT, _INPUT_UNION, MOUSEINPUT, _ = _make_win32_input_types()
    INPUT_MOUSE = 0

    if x is not None and y is not None:
        tx, ty = move_mouse_smooth(int(x), int(y))
        time.sleep(0.03)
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
    for i in range(clicks):
        inp_down = INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, down, 0, 0)))
        inp_up = INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, up, 0, 0)))
        _win32_send_inputs([inp_down])
        time.sleep(0.035)
        _win32_send_inputs([inp_up])
        if clicks == 2 and i == 0:
            time.sleep(0.07)

    kind = "Double-clicked" if double else "Clicked"
    return f"{kind} {btn} mouse button at ({tx}, {ty})."


def drag_mouse_smooth(
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
    duration_sec: float = 0.48,
    steps: int = 24,
) -> str:
    """Smoothly press left mouse at (start_x, start_y), glide to (end_x, end_y), and release."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor drag control is only available on Windows.")

    INPUT, _INPUT_UNION, MOUSEINPUT, _ = _make_win32_input_types()
    INPUT_MOUSE = 0

    sx, sy = move_mouse_smooth(int(start_x), int(start_y), duration_sec=0.22, steps=12)
    time.sleep(0.03)
    _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, 0x0002, 0, 0)))])
    time.sleep(0.05)
    ex, ey = move_mouse_smooth(int(end_x), int(end_y), duration_sec=duration_sec, steps=steps)
    time.sleep(0.05)
    _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, 0x0004, 0, 0)))])
    return f"Dragged mouse from ({sx}, {sy}) to ({ex}, {ey})."


def click_mouse_virtual(
    x: Optional[int] = None,
    y: Optional[int] = None,
    button: str = "left",
    double: bool = False,
) -> str:
    """Click at (x, y) via real Win32 SendInput while immediately restoring the user's real mouse cursor."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor control is only available on Windows.")
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    INPUT, _INPUT_UNION, MOUSEINPUT, _ = _make_win32_input_types()
    INPUT_MOUSE = 0

    orig_x, orig_y = get_cursor_pos()
    if x is not None and y is not None:
        sw, sh = get_screen_size()
        tx = max(0, min(int(x), sw - 1))
        ty = max(0, min(int(y), sh - 1))
    else:
        tx, ty = orig_x, orig_y

    btn = (button or "left").lower().strip()
    if btn == "right":
        down, up = 0x0008, 0x0010
    elif btn == "middle":
        down, up = 0x0020, 0x0040
    else:
        down, up = 0x0002, 0x0004
        btn = "left"

    try:
        user32.SetCursorPos(tx, ty)
        time.sleep(0.015)
        clicks = 2 if double else 1
        for i in range(clicks):
            _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, down, 0, 0)))])
            time.sleep(0.02)
            _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, up, 0, 0)))])
            if clicks == 2 and i == 0:
                time.sleep(0.05)
        time.sleep(0.015)
    finally:
        user32.SetCursorPos(orig_x, orig_y)

    kind = "Double-clicked" if double else "Clicked"
    return f"Blue virtual mouse {kind.lower()} {btn} at ({tx}, {ty}) (real mouse kept free)."


def drag_mouse_virtual(
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
) -> str:
    """Drag from (start_x, start_y) to (end_x, end_y) via SendInput and restore the user's real cursor."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor drag control is only available on Windows.")
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    INPUT, _INPUT_UNION, MOUSEINPUT, _ = _make_win32_input_types()
    INPUT_MOUSE = 0
    sw, sh = get_screen_size()
    sx = max(0, min(int(start_x), sw - 1))
    sy = max(0, min(int(start_y), sh - 1))
    ex = max(0, min(int(end_x), sw - 1))
    ey = max(0, min(int(end_y), sh - 1))

    orig_x, orig_y = get_cursor_pos()
    try:
        user32.SetCursorPos(sx, sy)
        time.sleep(0.02)
        _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, 0x0002, 0, 0)))])
        time.sleep(0.03)
        user32.SetCursorPos(ex, ey)
        time.sleep(0.03)
        _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, 0x0004, 0, 0)))])
        time.sleep(0.015)
    finally:
        user32.SetCursorPos(orig_x, orig_y)
    return f"Blue virtual mouse dragged from ({sx}, {sy}) to ({ex}, {ey}) (real mouse kept free)."


def scroll_screen(amount: int) -> str:
    """Scroll vertically: positive = up, negative = down (e.g. -5 or 5)."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC cursor control is only available on Windows.")

    INPUT, _INPUT_UNION, MOUSEINPUT, _ = _make_win32_input_types()
    INPUT_MOUSE = 0
    MOUSEEVENTF_WHEEL = 0x0800
    wheel_delta = int(amount) * 120
    _win32_send_inputs([INPUT(type=INPUT_MOUSE, u=_INPUT_UNION(mi=MOUSEINPUT(0, 0, wheel_delta & 0xFFFFFFFF, MOUSEEVENTF_WHEEL, 0, 0)))])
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
    """Press a key or hotkey combo like 'ctrl+t', 'alt+tab', or 'enter' via SendInput."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC keyboard control is only available on Windows.")

    INPUT, _INPUT_UNION, _, KEYBDINPUT = _make_win32_input_types()
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002

    parts = [p.strip() for p in (keys or "").split("+") if p.strip()]
    if not parts:
        raise ValueError("Hotkey cannot be empty.")
    vks = [_vk_for_key(p) for p in parts]

    for vk in vks:
        _win32_send_inputs([INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(vk, 0, 0, 0, 0)))])
        time.sleep(0.02)
    for vk in reversed(vks):
        _win32_send_inputs([INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)))])
        time.sleep(0.02)
    return f"Pressed hotkey: {'+'.join(parts)}"


def type_text_unicode(text: str) -> str:
    """Type arbitrary Unicode text (English, Chinese, symbols) via properly-sized Win32 SendInput."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("PC keyboard control is only available on Windows.")

    INPUT, _INPUT_UNION, _, KEYBDINPUT = _make_win32_input_types()
    INPUT_KEYBOARD = 1
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002

    for ch in text:
        if ch == "\r":
            continue
        if ch == "\n":
            press_hotkey("enter")
            continue
        if ch == "\t":
            press_hotkey("tab")
            continue
        utf16 = ch.encode("utf-16-le")
        for i in range(0, len(utf16), 2):
            code = int.from_bytes(utf16[i : i + 2], "little")
            down = INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, 0)))
            up = INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)))
            _win32_send_inputs([down, up])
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


# ------------------------------------------------------------------
# OpenClaw-style File Explorer automation (no real-mouse hijacking)
# ------------------------------------------------------------------
_SKIP_SEARCH_DIRS = {
    "$recycle.bin",
    "system volume information",
    "windows.old",
    "winsxs",
    "__pycache__",
    "node_modules",
}


def resolve_search_directory(search_dir: str, fallback_workspace: str = "") -> str:
    """Resolve friendly Chinese/English folder names (e.g. '下載', '桌面', 'D:\\') to real paths."""
    raw = (search_dir or "").strip()
    if not raw:
        return fallback_workspace or str(os.path.expanduser("~"))

    low = raw.lower()
    home = os.path.expanduser("~")
    aliases = {
        "desktop": os.path.join(home, "Desktop"),
        "桌面": os.path.join(home, "Desktop"),
        "downloads": os.path.join(home, "Downloads"),
        "download": os.path.join(home, "Downloads"),
        "下載": os.path.join(home, "Downloads"),
        "下载": os.path.join(home, "Downloads"),
        "documents": os.path.join(home, "Documents"),
        "docs": os.path.join(home, "Documents"),
        "文件": os.path.join(home, "Documents"),
        "文档": os.path.join(home, "Documents"),
        "pictures": os.path.join(home, "Pictures"),
        "圖片": os.path.join(home, "Pictures"),
        "图片": os.path.join(home, "Pictures"),
        "videos": os.path.join(home, "Videos"),
        "影片": os.path.join(home, "Videos"),
        "music": os.path.join(home, "Music"),
        "音樂": os.path.join(home, "Music"),
        "home": home,
        "workspace": fallback_workspace or home,
    }
    if low in aliases:
        return aliases[low]
    # Drive letter like "C", "C:", "D:"
    if len(raw) in (1, 2) and raw[0].isalpha() and (len(raw) == 1 or raw[1] == ":"):
        return f"{raw[0].upper()}:\\"
    return os.path.abspath(os.path.expanduser(raw))


def find_files_fast(
    root_dir: str,
    query: str,
    max_results: int = 12,
    max_seconds: float = 8.0,
) -> List[str]:
    """Fast recursive file search supporting substring or wildcard (e.g. '*.exe', 'setup.exe')."""
    import fnmatch

    cleaned = (query or "").strip().lower()
    if not cleaned:
        return []
    is_glob = any(ch in cleaned for ch in ("*", "?"))
    deadline = time.time() + max(1.0, float(max_seconds))
    matches: List[str] = []

    if not os.path.isdir(root_dir):
        return []

    for dirpath, dirnames, filenames in os.walk(root_dir):
        if time.time() > deadline:
            break
        dirnames[:] = [d for d in dirnames if d.lower() not in _SKIP_SEARCH_DIRS]
        for fname in filenames:
            low_name = fname.lower()
            hit = fnmatch.fnmatch(low_name, cleaned) if is_glob else (cleaned in low_name)
            if hit:
                matches.append(os.path.join(dirpath, fname))
                if len(matches) >= max_results:
                    return matches
    return matches


def get_explorer_window_rect() -> Optional[Tuple[int, int, int, int]]:
    """Return (left, top, right, bottom) of the topmost File Explorer window on Windows."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        found: List[Tuple[int, int, int, int]] = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            cls_buf = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, cls_buf, 64)
            if cls_buf.value == "CabinetWClass":
                rect = wintypes.RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    if rect.right - rect.left > 250 and rect.bottom - rect.top > 200:
                        found.append((int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)))
                        return False
            return True

        user32.EnumWindows(_enum_cb, 0)
        return found[0] if found else None
    except Exception:
        return None


def open_explorer_folder(folder_path: str) -> None:
    """Open Windows File Explorer directly at `folder_path`."""
    if sys.platform.startswith("win"):
        subprocess.Popen(["explorer.exe", str(folder_path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder_path)])
    else:
        subprocess.Popen(["xdg-open", str(folder_path)])


def open_explorer_select(file_path: str) -> None:
    """Open Windows File Explorer and highlight `file_path` without touching the user's mouse."""
    if sys.platform.startswith("win"):
        subprocess.Popen(f'explorer.exe /select,"{file_path}"')
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(file_path)])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(file_path)])


def open_file_properties_windows(file_path: str) -> bool:
    """Open the genuine Windows File Properties (內容) dialog via ShellExecuteExW."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes
        from ctypes import wintypes

        SEE_MASK_INVOKEIDLIST = 0x0000000C
        SW_SHOW = 5

        class SHELLEXECUTEINFOW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("fMask", ctypes.c_ulong),
                ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR),
                ("lpFile", wintypes.LPCWSTR),
                ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR),
                ("nShow", ctypes.c_int),
                ("hInstApp", wintypes.HINSTANCE),
                ("lpIDList", ctypes.c_void_p),
                ("lpClass", wintypes.LPCWSTR),
                ("hkeyClass", wintypes.HKEY),
                ("dwHotKey", wintypes.DWORD),
                ("hIcon", wintypes.HANDLE),
                ("hProcess", wintypes.HANDLE),
            ]

        sei = SHELLEXECUTEINFOW()
        sei.cbSize = ctypes.sizeof(sei)
        sei.fMask = SEE_MASK_INVOKEIDLIST
        sei.lpVerb = "properties"
        sei.lpFile = str(file_path)
        sei.nShow = SW_SHOW
        return bool(ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)))  # type: ignore[attr-defined]
    except Exception:
        return False

