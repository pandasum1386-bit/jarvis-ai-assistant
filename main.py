"""Entry point for J.A.R.V.I.S. AI Desktop Assistant."""

from __future__ import annotations

import sys
from pathlib import Path


def _resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def main() -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from jarvis.windows_integration import set_app_user_model_id

    # Must run before QApplication so Windows lets the user pin JARVIS to the taskbar
    set_app_user_model_id()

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
    if "--orb" in sys.argv or window.config.start_as_floating_orb:
        window._collapse_to_orb()
    else:
        window.showFullScreen()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
