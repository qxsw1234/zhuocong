import gc
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import MemoryDB  # noqa: E402


class TestMemoryDB(unittest.TestCase):
    def setUp(self) -> None:
        # ignore_cleanup_errors: on Windows, lingering sqlite handles can keep
        # the temp db locked until GC; do not fail the test on cleanup.
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = MemoryDB(self.db_path)

    def tearDown(self) -> None:
        self.db = None
        gc.collect()
        self._tmp.cleanup()

    def test_init_creates_base_tables(self):
        conn = sqlite3.connect(self.db_path)
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            conn.close()
        for table in (
            "pet_state",
            "chat_messages",
            "behavior_events",
            "long_term_memories",
            "schema_version",
        ):
            self.assertIn(table, tables)

    def test_save_behavior_event_with_event_type(self):
        self.db.save_behavior_event(
            event_type="api_success",
            action_name="happy_bounce",
            speech_category="ignored",
            reason="chat ok",
            state_delta={"mood": 2},
            state_snapshot={"mood": 52},
        )
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT event_type, action_name, metadata_json "
                "FROM behavior_events ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(row[0], "api_success")
        self.assertEqual(row[1], "happy_bounce")
        self.assertEqual(json.loads(row[2]), {})

    def test_save_behavior_event_with_metadata(self):
        self.db.save_behavior_event(
            event_type="user_interaction",
            action_name="jump",
            speech_category="user_interaction",
            reason="interaction:feed",
            state_delta={"hunger": -10},
            state_snapshot={},
            metadata={"interaction": "feed"},
        )
        conn = sqlite3.connect(self.db_path)
        try:
            metadata_json = conn.execute(
                "SELECT metadata_json FROM behavior_events ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(json.loads(metadata_json), {"interaction": "feed"})

    def test_event_type_defaults_when_blank(self):
        self.db.save_behavior_event(
            event_type="",
            action_name="idle",
            speech_category="ignored",
            reason="blank",
            state_delta={},
            state_snapshot={},
        )
        conn = sqlite3.connect(self.db_path)
        try:
            event_type = conn.execute(
                "SELECT event_type FROM behavior_events ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(event_type, "legacy")

    def test_high_value_memories_limit(self):
        for i in range(8):
            self.db.add_long_term_memory("relationship", f"memory number {i}", importance=3)
        high = self.db.get_high_value_memories(5)
        self.assertLessEqual(len(high), 5)
        self.assertGreaterEqual(len(high), 1)

    def test_dedupe_removes_exact_duplicates(self):
        conn = sqlite3.connect(self.db_path)
        try:
            for _ in range(3):
                conn.execute(
                    "INSERT INTO long_term_memories "
                    "(memory_type, content, importance, source, created_at, updated_at) "
                    "VALUES ('t', 'same text', 3, 'x', "
                    "'2026-01-01T00:00:00', '2026-01-01T00:00:00')"
                )
            conn.commit()
        finally:
            conn.close()
        removed = self.db.dedupe_long_term_memories()
        self.assertGreaterEqual(removed, 2)  # 3 identical -> keep 1, remove 2

    def test_trim_caps_memory_count(self):
        conn = sqlite3.connect(self.db_path)
        try:
            for i in range(120):
                conn.execute(
                    "INSERT INTO long_term_memories "
                    "(memory_type, content, importance, source, created_at, updated_at) "
                    "VALUES ('t', ?, 3, 'x', '2026-01-01T00:00:00', '2026-01-01T00:00:00')",
                    (f"distinct memory {i}",),
                )
            conn.commit()
        finally:
            conn.close()
        self.db.trim_long_term_memories(100)
        conn = sqlite3.connect(self.db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM long_term_memories").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count, 100)


if __name__ == "__main__":
    unittest.main()
