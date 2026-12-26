"""Entry point for Google Antigravity — DeepSeek Edition (Antigravity.exe)."""

from __future__ import annotations

import sys
from pathlib import Path


def _resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def main() -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from jarvis.antigravity_window import AntigravityMainWindow
    from jarvis.windows_integration import set_app_user_model_id

    set_app_user_model_id()

    app = QApplication(sys.argv)
    app.setApplicationName("Antigravity")
    app.setOrganizationName("AntigravityDeepSeek")

    icon_path = _resource_path("assets/jarvis.ico")
    if not icon_path.exists():
        icon_path = _resource_path("assets/jarvis.png")

    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = AntigravityMainWindow(icon_path=icon_path if icon_path.exists() else None)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
