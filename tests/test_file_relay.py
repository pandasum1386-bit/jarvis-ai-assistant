"""Unit tests for FileRelayStore (move, max 10 limit, restore with collision safety, delete, persistence)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from jarvis.file_relay import FileRelayStore


class TestFileRelayStore(unittest.TestCase):
    def test_move_restore_and_collision_safety(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            relay_dir = base / "relay"
            src_dir = base / "src"
            src_dir.mkdir()
            src = src_dir / "note.txt"
            src.write_text("hello kaul", encoding="utf-8")

            store = FileRelayStore(relay_dir=relay_dir, max_files=10)
            ok, _msg, entry = store.add_file(src)
            self.assertTrue(ok)
            self.assertIsNotNone(entry)
            self.assertFalse(src.exists(), "Source file should be moved into relay")
            self.assertTrue(Path(entry["relay_path"]).exists())
            self.assertTrue(store.is_relay_file(entry["relay_path"]))

            # Reload persists manifest across restarts
            store2 = FileRelayStore(relay_dir=relay_dir, max_files=10)
            self.assertEqual(store2.count(), 1)

            # Create colliding file at original location before restoring
            src.write_text("new occupant", encoding="utf-8")
            ok_r, msg_r = store2.restore_file(entry["id"])
            self.assertTrue(ok_r, msg_r)
            self.assertEqual(store2.count(), 0)
            restored = src_dir / "note_restored.txt"
            self.assertTrue(restored.exists())
            self.assertEqual(restored.read_text(encoding="utf-8"), "hello kaul")
            self.assertEqual(src.read_text(encoding="utf-8"), "new occupant")

    def test_max_ten_limit_and_delete(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            relay_dir = base / "relay"
            src_dir = base / "src"
            src_dir.mkdir()
            store = FileRelayStore(relay_dir=relay_dir, max_files=10)

            ids = []
            for i in range(10):
                f = src_dir / f"f{i}.txt"
                f.write_text(f"data {i}", encoding="utf-8")
                ok, _msg, entry = store.add_file(f)
                self.assertTrue(ok)
                ids.append(entry["id"])

            extra = src_dir / "f10.txt"
            extra.write_text("overflow", encoding="utf-8")
            ok_x, _msg_x, entry_x = store.add_file(extra)
            self.assertFalse(ok_x)
            self.assertIsNone(entry_x)
            self.assertTrue(extra.exists(), "11th file must not be moved when relay is full")

            ok_d, _msg_d = store.delete_file(ids[0])
            self.assertTrue(ok_d)
            self.assertEqual(store.count(), 9)

            ok_after, _msg_a, _entry_a = store.add_file(extra)
            self.assertTrue(ok_after)
            self.assertEqual(store.count(), 10)


if __name__ == "__main__":
    unittest.main()
