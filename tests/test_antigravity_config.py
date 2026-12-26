"""Unit tests for Antigravity Edition configuration and multi-API profiles."""

from __future__ import annotations

import unittest

from jarvis.config import JarvisConfig


class TestAntigravityConfig(unittest.TestCase):
    def test_defaults_and_roundtrip(self) -> None:
        cfg = JarvisConfig()
        self.assertEqual(cfg.provider, "deepseek")
        self.assertEqual(cfg.model, "deepseek-chat")
        self.assertEqual(cfg.surface_layout, "engineering")
        self.assertTrue(cfg.queue_messages)
        self.assertFalse(cfg.send_with_ctrl_enter)

        restored = JarvisConfig.from_dict(cfg.to_dict())
        self.assertEqual(restored.surface_layout, "engineering")
        self.assertEqual(restored.ui_language, "zh-TW")

    def test_switch_provider_preserves_keys(self) -> None:
        cfg = JarvisConfig()
        cfg.provider = "deepseek"
        cfg.api_key = "sk-deepseek-test"
        cfg.model = "deepseek-reasoner"

        cfg.switch_provider_profile("ollama")
        self.assertEqual(cfg.provider, "ollama")
        self.assertEqual(cfg.base_url, "http://localhost:11434/v1")
        self.assertEqual(cfg.api_key, "")

        cfg.model = "deepseek-r1:8b"
        cfg.switch_provider_profile("deepseek")
        self.assertEqual(cfg.provider, "deepseek")
        self.assertEqual(cfg.api_key, "sk-deepseek-test")
        self.assertEqual(cfg.model, "deepseek-reasoner")

    def test_harness_session_store_api(self) -> None:
        import sys
        import types
        import tempfile
        from pathlib import Path

        if "requests" not in sys.modules:
            try:
                import requests  # noqa: F401
            except ImportError:
                sys.modules["requests"] = types.ModuleType("requests")

        from jarvis.harness import SessionStore, TaskScheduler

        with tempfile.TemporaryDirectory() as tmp:
            store = SessionStore(db_path=Path(tmp) / "test.db")
            sid = store.create_session(title="Test Chat", mode="standard", workspace=tmp)
            self.assertIsNotNone(store.get_session(sid))
            store.rename_session(sid, "Renamed Chat")
            self.assertEqual(store.get_session(sid)["title"], "Renamed Chat")
            store.append_event(sid, "message", "user", "hello")
            hist = store.to_chat_history(sid)
            self.assertEqual(len(hist), 1)
            self.assertIn("hello", store.export_session(sid))
            store.delete_session(sid)
            self.assertIsNone(store.get_session(sid))

        sched = TaskScheduler()
        self.assertEqual(sched.list_jobs(), [])


if __name__ == "__main__":
    unittest.main()
