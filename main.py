"""Entry point for J.A.R.V.I.S. AI Desktop Assistant."""

from __future__ import annotations

import sys
from pathlib import Path


def _resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def main() -> int:
    from PySide6.QtCore import QLockFile
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from jarvis.windows_integration import set_app_user_model_id

    # Must run before QApplication so Windows lets the user pin JARVIS to the taskbar
    set_app_user_model_id()

    # Single-instance guard: never allow two JARVIS processes to run, talk, or consume double RAM
    if sys.platform.startswith("win"):
        try:
            import ctypes

            _mutex = ctypes.windll.kernel32.CreateMutexW(None, True, "Global\\JARVIS_AI_SINGLE_INSTANCE_MUTEX")
            if _mutex and ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                return 0
        except Exception:
            pass

    _lock_path = Path.home() / ".jarvis_ai" / "jarvis.lock"
    _lock_path.parent.mkdir(parents=True, exist_ok=True)
    _instance_lock = QLockFile(str(_lock_path))
    _instance_lock.setStaleLockTime(0)
    if not _instance_lock.tryLock(100):
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName("J.A.R.V.I.S.")
    app.setOrganizationName("StarkHUD")
    app.setQuitOnLastWindowClosed(False)

    icon_path = _resource_path("assets/jarvis.ico")
    if not icon_path.exists():
        icon_path = _resource_path("assets/jarvis.png")

    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    if "--antigravity" in sys.argv:
        from jarvis.antigravity_window import AntigravityMainWindow

        window = AntigravityMainWindow(icon_path=icon_path if icon_path.exists() else None)
        window.show()
        return app.exec()

    from jarvis.main_window import JarvisMainWindow

    window = JarvisMainWindow(icon_path=icon_path if icon_path.exists() else None)
    start_as_orb = ("--orb" in sys.argv) or bool(window.config.start_as_floating_orb)

    def _reveal_app() -> None:
        if start_as_orb:
            window._collapse_to_orb()
        else:
            window.showFullScreen()

    if "--no-splash" in sys.argv:
        _reveal_app()
    else:
        from jarvis.startup_splash import KaulStartupSplash

        splash = KaulStartupSplash(
            on_finished=_reveal_app,
            theme_start=getattr(window.config, "normal_theme_start", "#38bdf8"),
            theme_end=getattr(window.config, "normal_theme_end", "#0d47a1"),
        )
        # Keep strong reference on app/window so GC doesn't collect it mid-animation
        window._startup_splash = splash
        splash.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
