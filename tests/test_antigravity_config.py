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


if __name__ == "__main__":
    unittest.main()
