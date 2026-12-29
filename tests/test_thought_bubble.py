"""Unit tests for K.A.U.L. 10-minute persona thought bubble helpers."""

from __future__ import annotations

import random
import unittest

from jarvis.thought_bubble import (
    MAX_THOUGHT_CHARS,
    THOUGHT_INTERVAL_MS,
    _FALLBACK_THOUGHTS,
    build_thought_prompt,
    clamp_thought_text,
    get_persona_for_mode,
    pick_fallback_thought,
)


class TestThoughtBubble(unittest.TestCase):
    def test_interval_is_ten_minutes(self) -> None:
        self.assertEqual(THOUGHT_INTERVAL_MS, 10 * 60 * 1000)

    def test_persona_mapping_and_colors(self) -> None:
        name_n, ts_n, te_n, _ = get_persona_for_mode("normal")
        name_a, ts_a, te_a, _ = get_persona_for_mode("agent")
        name_c, ts_c, te_c, _ = get_persona_for_mode("code")
        self.assertEqual(name_n, "K.A.U.L.")
        self.assertEqual(name_a, "惡魔")
        self.assertEqual(name_c, "劍靈")
        self.assertEqual((ts_n, te_n), ("#38bdf8", "#0d47a1"))
        self.assertEqual((ts_a, te_a), ("#ff6b6b", "#8e0000"))
        self.assertEqual((ts_c, te_c), ("#4ade80", "#065f46"))

    def test_clamp_strips_prefixes_and_limits_length(self) -> None:
        self.assertEqual(clamp_thought_text("劍靈：「記得飲水休息一下啦！」\n第二行"), "記得飲水休息一下啦！")
        self.assertEqual(clamp_thought_text("惡魔: 專心啲唔准偷懶"), "專心啲唔准偷懶")
        long_text = "呢句係一句超級超級超級長超過二十個字嘅測試訊息應該要被截短"
        clamped = clamp_thought_text(long_text)
        self.assertLessEqual(len(clamped), MAX_THOUGHT_CHARS)
        self.assertTrue(len(clamped) > 0)

    def test_all_fallback_thoughts_within_limit(self) -> None:
        for mode, pool in _FALLBACK_THOUGHTS.items():
            self.assertTrue(len(pool) >= 4, mode)
            for item in pool:
                self.assertLessEqual(len(clamp_thought_text(item)), MAX_THOUGHT_CHARS, (mode, item))
        rng = random.Random(1)
        for mode in ("normal", "agent", "code"):
            picked = pick_fallback_thought(mode, rng=rng)
            self.assertTrue(0 < len(picked) <= MAX_THOUGHT_CHARS)

    def test_prompt_forbids_screen_description(self) -> None:
        for mode, label in (("normal", "K.A.U.L."), ("agent", "惡魔"), ("code", "劍靈")):
            sys_p, usr_p = build_thought_prompt(mode, "VS Code - main.py")
            self.assertIn(label, sys_p)
            self.assertIn("20", sys_p)
            self.assertIn("不可以描述螢幕內容", sys_p)
            self.assertIn("VS Code", usr_p)


if __name__ == "__main__":
    unittest.main()
