import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from memory_db import MemoryDB
from memory_policy import MemoryPolicy


class TestRebirthPromptIsolation(unittest.TestCase):
    def setUp(self):
        self.tmpdir = TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_prompt.db"
        self.db = MemoryDB(self.db_path)
        self.db.add_long_term_memory("event", "active memory 1", 50, "test", "1")
        self.db.add_long_term_memory("event", "active memory 2", 50, "test", "2")

    def tearDown(self):
        try:
            self.tmpdir.cleanup()
        except Exception:
            pass

    def test_archived_memories_not_in_prompt(self):
        """Archived memories should be excluded from prompt."""
        policy = MemoryPolicy(self.db)
        prompt_memories = policy.get_prompt_memories(limit=5)

        # Archive all memories
        with self.db._connect() as conn:
            conn.execute("UPDATE long_term_memories SET archived = 1")
        prompt_memories = policy.get_prompt_memories(limit=5)
        for m in prompt_memories:
            self.assertFalse(m.get("archived"), "archived memory found in prompt")

    def test_memory_fragments_not_leaked(self):
        """memory_fragments table content should not appear in prompt memories."""
        from datetime import datetime
        now = datetime.now().isoformat(timespec="seconds")
        self.db.save_memory_fragment(
            fragment_id="test_frag_prompt",
            life_id="test_life",
            title="secret fragment content",
            content_summary="this should not leak into prompt",
            unlock_status="locked",
            created_at=now,
        )
        policy = MemoryPolicy(self.db)
        prompt_memories = policy.get_prompt_memories(limit=5)
        leaked = [m for m in prompt_memories if "secret fragment content" in str(m.get("content", ""))]
        self.assertEqual(len(leaked), 0, "fragment content leaked into prompt memories")


if __name__ == "__main__":
    unittest.main()