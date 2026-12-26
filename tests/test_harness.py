"""Unit tests for DeepSeek Harness (dsh) parity in J.A.R.V.I.S."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from jarvis.config import JarvisConfig
from jarvis.harness import (
    HARNESS_MODES,
    HARNESS_PLUGINS,
    SANDBOX_POLICIES,
    HarnessTelemetry,
    HarnessWatchdog,
    SessionStore,
    TaskScheduler,
    check_sandbox_permission,
    is_tool_enabled,
)
from jarvis.tools import ToolExecutor


class TestDeepSeekHarness(unittest.TestCase):
    def test_modes_and_plugin_filtering(self) -> None:
        self.assertEqual(set(HARNESS_MODES.keys()), {"standard", "ptc", "minimal", "creator"})
        self.assertEqual(set(SANDBOX_POLICIES.keys()), {"read_only", "workspace_write", "full_access"})
        self.assertTrue(len(HARNESS_PLUGINS) >= 8)

        # PTC tool only enabled in ptc & creator
        self.assertFalse(is_tool_enabled("run_python_ptc", "standard"))
        self.assertTrue(is_tool_enabled("run_python_ptc", "ptc"))
        self.assertTrue(is_tool_enabled("run_python_ptc", "creator"))

        # Creator tools only enabled in creator
        self.assertFalse(is_tool_enabled("create_skill_plugin", "standard"))
        self.assertTrue(is_tool_enabled("create_skill_plugin", "creator"))

        # Minimal mode restricts to core shell/file/screen/plan tools
        self.assertTrue(is_tool_enabled("run_shell", "minimal"))
        self.assertFalse(is_tool_enabled("launch_app", "minimal"))

        # Plugin disabling works
        self.assertFalse(is_tool_enabled("run_shell", "standard", disabled_plugins=["terminal"]))

    def test_sandbox_policy_enforcement(self) -> None:
        ok, _ = check_sandbox_permission("read_file", {"path": "a.txt"}, "read_only")
        self.assertTrue(ok)
        ok_w, msg_w = check_sandbox_permission("write_file", {"path": "a.txt"}, "read_only")
        self.assertFalse(ok_w)
        self.assertIn("Read-Only", msg_w)
        ok_sh, msg_sh = check_sandbox_permission("run_shell", {"command": "rm -rf foo"}, "read_only")
        self.assertFalse(ok_sh)
        self.assertIn("Read-Only", msg_sh)
        ok_sh2, _ = check_sandbox_permission("run_shell", {"command": "ls -la"}, "read_only")
        self.assertTrue(ok_sh2)

    def test_session_store_trajectory_fork_compact_export(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            store = SessionStore(Path(td) / "sessions.db")
            sid = store.create_session("Test Run", mode="ptc", workspace=td)
            store.append_event(sid, "message", "user", "Check files")
            store.append_event(sid, "tool", "tool", "grep_search", tool_name="grep_search", tool_args={"pattern": "def"}, tool_result="a.py:1", duration_ms=12)
            store.append_event(sid, "message", "assistant", "Sir, found 1 match.")

            events = store.get_events(sid)
            self.assertEqual(len(events), 3)

            fork_id = store.fork_session(sid, new_title="Branch B")
            self.assertNotEqual(fork_id, sid)
            self.assertEqual(len(store.get_events(fork_id)), 3)

            md = store.export_session(sid, fmt="markdown")
            self.assertIn("grep_search", md)
            js = store.export_session(sid, fmt="json")
            self.assertIn("Branch B" if False else "grep_search", js)

            store.compact_session(sid, "Summary of earlier turns")
            hist = store.to_chat_history(sid)
            self.assertEqual(len(hist), 1)
            self.assertIn("[COMPACTED CONTEXT]", hist[0]["content"])

    def test_telemetry_and_watchdog(self) -> None:
        tel = HarnessTelemetry()
        tel.record(100, 50, 80, 2.0)
        self.assertEqual(tel.turns, 1)
        self.assertAlmostEqual(tel.last_tok_per_sec, 25.0)
        self.assertAlmostEqual(tel.cache_hit_pct, 80.0)
        self.assertIn("CACHE 80%", tel.format_summary())

        wd = HarnessWatchdog(max_repeat=3, max_errors=3)
        self.assertIsNone(wd.observe("read_file", {"path": "x"}, "ok"))
        self.assertIsNone(wd.observe("read_file", {"path": "x"}, "ok"))
        hint = wd.observe("read_file", {"path": "x"}, "ok")
        self.assertIsNotNone(hint)
        self.assertIn("WATCHDOG", hint or "")

    def test_tools_edit_grep_glob_ptc_and_shell(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "demo.py"
            p.write_text("alpha = 1\nbeta = 2\n", encoding="utf-8")
            cfg = JarvisConfig(
                workspace_dir=td,
                harness_mode="ptc",
                sandbox_policy="workspace_write",
                approval_policy="allow",
                confirm_file_writes=False,
            )
            ex = ToolExecutor(
                get_workspace_dir=lambda: td,
                capture_screen_cb=lambda m: ("", "ok"),
                confirm_cb=lambda t, b: True,
                confirm_writes=lambda: False,
                get_config=lambda: cfg,
            )
            self.assertIn("demo.py", ex.execute("glob_files", {"pattern": "*.py"}))
            self.assertIn("demo.py:2:", ex.execute("grep_search", {"pattern": "beta"}))
            self.assertIn("Edited", ex.execute("edit_file", {"path": "demo.py", "old_string": "beta = 2", "new_string": "beta = 99"}))
            self.assertIn("beta = 99", p.read_text(encoding="utf-8"))

            ptc_out = ex.execute("run_python_ptc", {"code": "print(read_file('demo.py').splitlines()[1])"})
            self.assertIn("beta = 99", ptc_out)

            sh_out = ex.execute("run_shell", {"command": "echo HARNESS_OK"})
            self.assertIn("HARNESS_OK", sh_out)

            # Switch to read_only and verify write is blocked
            cfg.sandbox_policy = "read_only"
            blocked = ex.execute("edit_file", {"path": "demo.py", "old_string": "alpha", "new_string": "z"})
            self.assertIn("Read-Only", blocked)

    def test_scheduler_add_list_cancel(self) -> None:
        sched = TaskScheduler()
        job = sched.add_job("Ping", "check status", interval_sec=60)
        self.assertEqual(len(sched.list_jobs()), 1)
        self.assertTrue(sched.cancel_job(job.id))
        self.assertEqual(len(sched.list_jobs()), 0)
        sched.stop()


if __name__ == "__main__":
    unittest.main()
