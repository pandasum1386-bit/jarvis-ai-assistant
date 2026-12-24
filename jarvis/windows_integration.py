"""Windows desktop integration helpers: Run-at-Startup, AppUserModelID, and Shortcuts."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Tuple

APP_USER_MODEL_ID = "StarkHUD.JARVIS.Desktop.1"
STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "JARVIS_AI_Assistant"


def set_app_user_model_id(app_id: str = APP_USER_MODEL_ID) -> bool:
    """Register a stable Windows AppUserModelID so the taskbar icon can be pinned cleanly."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


def build_startup_command(executable: str | None = None, main_script: str | None = None) -> str:
    """Build the command string written to the Windows Run registry key."""
    if getattr(sys, "frozen", False):
        exe = executable or sys.executable
        return f'"{exe}"'
    py = executable or sys.executable
    if main_script is None:
        main_script = str(Path(__file__).resolve().parent.parent / "main.py")
    # Prefer pythonw.exe on Windows so no console window flashes at login
    if sys.platform.startswith("win") and py.lower().endswith("python.exe"):
        pyw = py[:-10] + "pythonw.exe"
        if Path(pyw).exists():
            py = pyw
    return f'"{py}" "{main_script}"'


def is_startup_enabled() -> bool:
    """Check whether J.A.R.V.I.S. is currently registered to run on Windows login."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return True
    except Exception:
        return False


def set_startup_enabled(enabled: bool) -> Tuple[bool, str]:
    """Enable or disable launching J.A.R.V.I.S. when Windows starts."""
    if not sys.platform.startswith("win"):
        return False, "Run-at-startup is only available on Windows."
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                cmd = build_startup_command()
                winreg.SetValueEx(key, STARTUP_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return True, f"Enabled startup at Windows login ({cmd})."
            try:
                winreg.DeleteValue(key, STARTUP_VALUE_NAME)
            except FileNotFoundError:
                pass
            return True, "Disabled startup at Windows login."
    except Exception as exc:
        return False, f"Could not update Windows startup setting: {exc}"


def _shortcut_target_dir(location: str) -> Path:
    if location == "start_menu":
        appdata = os.environ.get("APPDATA", str(Path.home()))
        return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return Path.home() / "Desktop"


def create_app_shortcut(location: str = "desktop", icon_path: Path | None = None) -> Tuple[bool, str]:
    """Create a Windows .lnk shortcut (with Arc Reactor icon) for easy Pin to Taskbar."""
    if not sys.platform.startswith("win"):
        return False, "Shortcuts can only be created on Windows."

    target_dir = _shortcut_target_dir(location)
    target_dir.mkdir(parents=True, exist_ok=True)
    lnk_path = target_dir / "J.A.R.V.I.S..lnk"

    if getattr(sys, "frozen", False):
        target_exe = sys.executable
        arguments = ""
        working_dir = str(Path(sys.executable).resolve().parent)
    else:
        py = sys.executable
        if py.lower().endswith("python.exe"):
            pyw = py[:-10] + "pythonw.exe"
            if Path(pyw).exists():
                py = pyw
        target_exe = py
        main_script = Path(__file__).resolve().parent.parent / "main.py"
        arguments = f'"{main_script}"'
        working_dir = str(main_script.parent)

    ico_str = str(icon_path) if (icon_path and icon_path.exists()) else target_exe

    def _ps_escape(val: str) -> str:
        return val.replace("'", "''")

    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{_ps_escape(str(lnk_path))}'); "
        f"$s.TargetPath = '{_ps_escape(target_exe)}'; "
        f"$s.Arguments = '{_ps_escape(arguments)}'; "
        f"$s.WorkingDirectory = '{_ps_escape(working_dir)}'; "
        f"$s.IconLocation = '{_ps_escape(ico_str)},0'; "
        "$s.Description = 'J.A.R.V.I.S. Personal AI Companion'; "
        "$s.Save();"
    )
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=creationflags,
        )
        if res.returncode != 0:
            err = (res.stderr or res.stdout or "PowerShell error").strip()
            return False, f"Shortcut creation failed: {err}"
        return True, f"Shortcut created: {lnk_path}"
    except Exception as exc:
        return False, f"Shortcut creation failed: {exc}"
