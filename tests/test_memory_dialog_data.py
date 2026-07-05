import gc
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import MemoryDB

class TestMemoryDialogData(unittest.TestCase):
    """Test the data layer used by MemoryDialog without launching a GUI."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = MemoryDB(self.db_path)

    def tearDown(self):
        self.db = None
        gc.collect()
        self._tmp.cleanup()

    def _add_memory(self, memory_type="event", content="test", importance=50, pinned=False, archived=False):
        mid = self.db.add_long_term_memory(
            memory_type=memory_type,
            content=content,
            importance=importance,
        )
        if pinned:
            self.db.pin_long_term_memory(mid, True)
        if archived:
            self.db.archive_long_term_memory(mid, True)
        return mid

    def test_get_memory_stats_returns_all_fields(self):
        stats = self.db.get_memory_stats()
        for key in ("total", "active", "archived", "pinned", "avg_importance"):
            self.assertIn(key, stats)

    def test_get_memory_stats_counts(self):
        self._add_memory("event", "mem1", importance=50)
        self._add_memory("event", "mem2", importance=60)
        self._add_memory("habit", "mem3", importance=70, archived=True)
        stats = self.db.get_memory_stats()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["active"], 2)
        self.assertEqual(stats["archived"], 1)
        self.assertEqual(stats["pinned"], 0)

    def test_list_long_term_memories_returns_required_fields(self):
        mid = self._add_memory("event", "test memory")
        rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        self.assertGreater(len(rows), 0)
        for row in rows:
            for key in ("id", "memory_type", "content", "importance", "pinned", "archived", "created_at", "updated_at"):
                self.assertIn(key, row, f"Missing key: {key}")

    def test_pin_long_term_memory_works(self):
        mid = self._add_memory("event", "pin test")
        self.db.pin_long_term_memory(mid, True)
        rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        mem = next(r for r in rows if int(r["id"]) == mid)
        self.assertTrue(mem["pinned"])

    def test_pin_unpin_works(self):
        mid = self._add_memory("event", "unpin test")
        self.db.pin_long_term_memory(mid, True)
        self.db.pin_long_term_memory(mid, False)
        rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        mem = next(r for r in rows if int(r["id"]) == mid)
        self.assertFalse(mem["pinned"])

    def test_archive_long_term_memory_works(self):
        mid = self._add_memory("event", "archive test")
        self.db.archive_long_term_memory(mid, True)
        rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        mem = next(r for r in rows if int(r["id"]) == mid)
        self.assertTrue(mem["archived"])

    def test_delete_long_term_memory_works(self):
        mid = self._add_memory("event", "delete test")
        self.db.delete_long_term_memory(mid)
        rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        ids = [int(r["id"]) for r in rows]
        self.assertNotIn(mid, ids)

    def test_clear_long_term_memories_preserves_pinned(self):
        mid1 = self._add_memory("event", "pinned mem", importance=50, pinned=True)
        mid2 = self._add_memory("event", "not pinned", importance=30)
        count = self.db.clear_long_term_memories(include_pinned=False)
        self.assertGreaterEqual(count, 1)
        rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        ids = [int(r["id"]) for r in rows]
        self.assertIn(mid1, ids)

    def test_export_includes_safe_fields(self):
        self._add_memory("habit", "export test", importance=60)
        exported = self.db.export_long_term_memories(include_archived=True)
        self.assertGreater(len(exported), 0)
        for mem in exported:
            for key in ("id", "type", "content", "importance", "pinned", "archived", "created_at", "updated_at"):
                self.assertIn(key, mem)
            self.assertNotIn("metadata_json", mem)

    def test_get_high_value_memories_excludes_archived(self):
        self._add_memory("event", "active high value", importance=90)
        self._add_memory("event", "archived high value", importance=80, archived=True)
        high = self.db.get_high_value_memories(limit=5)
        for m in high:
            self.assertFalse(m.get("archived"))


if __name__ == "__main__":
    unittest.main()