"""Unit tests for FreeFall/OpenSky-inspired mouse, keyboard, and double-Esc interrupt upgrades."""

import unittest

from jarvis.input_interrupt import VK_ESCAPE, UserInterruptState
from jarvis.pc_control import (
    JARVIS_INPUT_TAG,
    TYPE_GAP_SEC,
    _EXTENDED_VKS,
    _vk_for_key,
    normalize_virtual_absolute,
)


class TestSkydiveInputUpgrades(unittest.TestCase):
    def test_virtual_absolute_normalization_single_and_multi_monitor(self) -> None:
        self.assertEqual(normalize_virtual_absolute(0, 0, 0, 0, 1920, 1080), (0, 0))
        self.assertEqual(normalize_virtual_absolute(1919, 1079, 0, 0, 1920, 1080), (65535, 65535))
        # Secondary monitor placed to the left of primary (-1920..1919)
        self.assertEqual(normalize_virtual_absolute(-1920, 0, -1920, 0, 3840, 1080), (0, 0))
        self.assertEqual(normalize_virtual_absolute(1919, 1079, -1920, 0, 3840, 1080), (65535, 65535))
        # Out-of-bounds values clamp cleanly
        self.assertEqual(normalize_virtual_absolute(-5000, 99999, 0, 0, 1920, 1080), (0, 65535))

    def test_tag_gap_and_extended_keys(self) -> None:
        self.assertEqual(JARVIS_INPUT_TAG, 0x4A415256)
        self.assertAlmostEqual(TYPE_GAP_SEC, 0.015, places=4)
        for key in ("left", "right", "up", "down", "home", "end", "delete", "win"):
            self.assertIn(_vk_for_key(key), _EXTENDED_VKS)

    def test_punctuation_and_media_keys(self) -> None:
        self.assertEqual(_vk_for_key("="), 0xBB)
        self.assertEqual(_vk_for_key("-"), 0xBD)
        self.assertEqual(_vk_for_key("/"), 0xBF)
        self.assertEqual(_vk_for_key("volumeup"), 0xAF)
        self.assertEqual(_vk_for_key("mute"), 0xAD)
        self.assertEqual(_vk_for_key("playpause"), 0xB3)

    def test_double_esc_interrupt_ignores_tagged_and_slow_presses(self) -> None:
        reasons = []
        state = UserInterruptState(on_interrupt=reasons.append, yield_on_user_input=False, double_esc_window=1.0)

        # Tagged (JARVIS's own) Esc presses must never interrupt
        self.assertFalse(state.handle("key_down", VK_ESCAPE, tagged=True, now=1.0))
        self.assertFalse(state.handle("key_down", VK_ESCAPE, tagged=True, now=1.2))
        self.assertEqual(reasons, [])

        # Single real Esc does not trigger
        self.assertFalse(state.handle("key_down", VK_ESCAPE, tagged=False, now=2.0))
        # Slow second Esc (>1.0s later) resets window without triggering
        self.assertFalse(state.handle("key_down", VK_ESCAPE, tagged=False, now=3.5))
        # Fast second Esc (<=1.0s) triggers immediately
        self.assertTrue(state.handle("key_down", VK_ESCAPE, tagged=False, now=4.1))
        self.assertEqual(reasons, ["double_esc"])

        # Subsequent presses don't double-fire until reset()
        self.assertFalse(state.handle("key_down", VK_ESCAPE, tagged=False, now=4.2))
        self.assertEqual(reasons, ["double_esc"])

    def test_yield_on_real_user_input(self) -> None:
        reasons = []
        state = UserInterruptState(on_interrupt=reasons.append, yield_on_user_input=True)
        # Tagged mouse click ignored
        self.assertFalse(state.handle("mouse_down", None, tagged=True, now=1.0))
        # Real user click yields control immediately
        self.assertTrue(state.handle("mouse_down", None, tagged=False, now=1.1))
        self.assertEqual(reasons, ["user_mouse_down"])


if __name__ == "__main__":
    unittest.main()
