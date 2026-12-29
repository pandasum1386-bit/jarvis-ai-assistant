"""Unit tests for K.A.U.L. Coding Agent Mode detection helpers."""

from __future__ import annotations

import unittest

from jarvis.code_mode import default_coding_apps, is_coding_window_title


class TestCodeMode(unittest.TestCase):
    def test_builtin_apps(self) -> None:
        apps = default_coding_apps()
        names = [a["name"] for a in apps]
        self.assertIn("VS Code", names)
        self.assertIn("Arduino IDE", names)
        self.assertIn("Python IDLE", names)

    def test_window_title_detection(self) -> None:
        self.assertTrue(is_coding_window_title("main.py - jarvis_ai - Visual Studio Code"))
        self.assertTrue(is_coding_window_title("sketch_dec29a | Arduino IDE 2.3.2"))
        self.assertTrue(is_coding_window_title("app.py - PyCharm"))
        self.assertFalse(is_coding_window_title("Google Chrome - YouTube"))
        self.assertFalse(is_coding_window_title(""))

    def test_custom_app_detection(self) -> None:
        custom = [{"name": "MyStudio", "path": "C:\\Apps\\MyStudio\\studio_ide.exe"}]
        self.assertTrue(is_coding_window_title("Untitled - MyStudio", custom))
        self.assertTrue(is_coding_window_title("project - studio_ide", custom))
        self.assertFalse(is_coding_window_title("Notepad", custom))


if __name__ == "__main__":
    unittest.main()
