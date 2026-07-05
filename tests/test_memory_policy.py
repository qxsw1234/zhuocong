import gc
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import MemoryDB
from memory_policy import MemoryPolicy, MemoryPolicyResult

class TestMemoryPolicy(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = MemoryDB(self.db_path)
        self.policy = MemoryPolicy(self.db)

    def tearDown(self):
        self.db = None
        self.policy = None
        gc.collect()
        self._tmp.cleanup()

    def test_normalize_content_whitespace(self):
        self.assertEqual(self.policy.normalize_content("  hello   world  "), "hello world")

    def test_normalize_content_lowercase(self):
        self.assertEqual(self.policy.normalize_content("  Hello   World  "), "Hello World")

    def test_normalize_type_empty(self):
        self.assertEqual(self.policy.normalize_type(None), "event")
        self.assertEqual(self.policy.normalize_type(""), "event")

    def test_normalize_type_valid(self):
        self.assertEqual(self.policy.normalize_type("habit"), "habit")
        self.assertEqual(self.policy.normalize_type("preference"), "preference")

    def test_normalize_type_legacy(self):
        self.assertEqual(self.policy.normalize_type("pet_event"), "event")
        self.assertEqual(self.policy.normalize_type("activity_pattern"), "event")

    def test_is_safe_empty(self):
        self.assertFalse(self.policy.is_safe_memory_content(""))

    def test_is_safe_too_long(self):
        self.assertFalse(self.policy.is_safe_memory_content("x" * 200))

    def test_is_safe_api_key(self):
        self.assertFalse(self.policy.is_safe_memory_content("sk-abc123def456ghi789"))

    def test_is_safe_api_key_keyword(self):
        self.assertFalse(self.policy.is_safe_memory_content("my api_key is secret"))

    def test_is_safe_okay(self):
        self.assertTrue(self.policy.is_safe_memory_content("User likes coding at night"))

    def test_add_memory_safely_writes(self):
        mid = self.policy.add_memory_safely("relationship", "test memory content", importance=50)
        self.assertIsNotNone(mid)
        self.assertGreater(mid, 0)

    def test_add_memory_safely_skips_empty(self):
        mid = self.policy.add_memory_safely("event", "")
        self.assertIsNone(mid)

    def test_add_memory_safely_skips_unsafe(self):
        mid = self.policy.add_memory_safely("event", "x" * 200)
        self.assertIsNone(mid)

    def test_add_memory_safely_skips_unknown_type(self):
        mid = self.policy.add_memory_safely("unknown_type", "some content")
        self.assertIsNone(mid)

    def test_dedupe_no_duplicates(self):
        self.policy.add_memory_safely("event", "first memory", importance=50)
        self.policy.add_memory_safely("event", "second memory", importance=30)
        result = self.policy.dedupe_memories()
        self.assertEqual(result.deduped, 0)

    def test_dedupe_finds_identical(self):
        self.db.add_long_term_memory("event", "duplicate content", importance=50)
        self.db.add_long_term_memory("event", "duplicate content", importance=60)
        result = self.policy.dedupe_memories()
        self.assertGreater(result.deduped, 0)

    def test_trim_protects_pinned(self):
        self.policy.add_memory_safely("event", "pinned memory", importance=10)
        conn = sqlite3.connect(self.db_path)
        conn.execute("UPDATE long_term_memories SET pinned = 1 WHERE pinned = 0")
        conn.commit()
        conn.close()
        for i in range(5):
            self.policy.add_memory_safely("event", f"low value {i}", importance=10)
        result = self.policy.trim_memories(max_active_memories=3)
        self.assertEqual(result.archived, 2)
        row = self.db.list_long_term_memories(include_archived=True, limit=None)
        pinned = [r for r in row if r.get("pinned")]
        self.assertGreaterEqual(len(pinned), 1)

    def test_get_prompt_memories_excludes_archived(self):
        self.policy.add_memory_safely("event", "active memory", importance=80)
        self.policy.add_memory_safely("event", "archived memory", importance=70)
        conn = sqlite3.connect(self.db_path)
        conn.execute("UPDATE long_term_memories SET archived = 1 WHERE content LIKE 'archived%'")
        conn.commit()
        conn.close()
        prompt_mems = self.policy.get_prompt_memories(limit=5)
        for m in prompt_mems:
            self.assertFalse(m.get("archived"))

    def test_get_prompt_memories_limits(self):
        for i in range(10):
            self.policy.add_memory_safely("event", f"memory {i}", importance=50)
        prompt_mems = self.policy.get_prompt_memories(limit=3)
        self.assertLessEqual(len(prompt_mems), 3)

    def test_sanitize_metadata_strips_unsafe(self):
        result = self.policy.sanitize_metadata({"window_title": "full title here", "api_key": "secret"})
        parsed = json.loads(result)
        self.assertNotIn("window_title", parsed)
        self.assertNotIn("api_key", parsed)

    def test_sanitize_metadata_preserves_safe(self):
        result = self.policy.sanitize_metadata({"source_event": "chat", "summary_level": "short"})
        parsed = json.loads(result)
        self.assertEqual(parsed.get("source_event"), "chat")


if __name__ == "__main__":
    unittest.main()