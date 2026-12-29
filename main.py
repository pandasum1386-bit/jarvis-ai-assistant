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
    app.setApplicationName("K.A.U.L.")
    app.setOrganizationName("KAUL")
    app.setQuitOnLastWindowClosed(False)

    icon_path = _resource_path("assets/kaul.ico")
    if not icon_path.exists():
        icon_path = _resource_path("assets/jarvis.ico")
    if not icon_path.exists():
        icon_path = _resource_path("assets/kaul.png")

    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    if "--antigravity" in sys.argv:
        from jarvis.antigravity_window import AntigravityMainWindow

        window = AntigravityMainWindow(icon_path=icon_path if icon_path.exists() else None)
        window.show()
        return app.exec()

    from PySide6.QtCore import QTimer
    from jarvis.config import load_config

    cfg_fast = load_config()
    start_as_orb = ("--orb" in sys.argv) or bool(cfg_fast.start_as_floating_orb)
    state = {"window": None, "splash_done": False}

    def _reveal_if_ready() -> None:
        win = state["window"]
        if win is None or not state["splash_done"]:
            return
        if start_as_orb:
            win._collapse_to_orb()
        else:
            win.showFullScreen()

    def _build_main_window() -> None:
        if state["window"] is not None:
            return
        from jarvis.main_window import JarvisMainWindow

        state["window"] = JarvisMainWindow(icon_path=icon_path if icon_path.exists() else None)
        _reveal_if_ready()

    if "--no-splash" in sys.argv:
        state["splash_done"] = True
        _build_main_window()
    else:
        from jarvis.startup_splash import KaulStartupSplash

        def _on_splash_done() -> None:
            state["splash_done"] = True
            if state["window"] is None:
                _build_main_window()
            else:
                _reveal_if_ready()

        splash = KaulStartupSplash(
            on_finished=_on_splash_done,
            theme_start=getattr(cfg_fast, "normal_theme_start", "#38bdf8"),
            theme_end=getattr(cfg_fast, "normal_theme_end", "#0d47a1"),
        )
        splash.start()
        app.processEvents()
        # Construct heavy main window right after splash renders frame 1
        QTimer.singleShot(80, _build_main_window)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
