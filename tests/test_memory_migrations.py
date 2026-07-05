import gc
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import SCHEMA_VERSION, MemoryDB

V06_SCHEMA = """
CREATE TABLE IF NOT EXISTS long_term_memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_type TEXT NOT NULL,
    content TEXT NOT NULL,
    importance INTEGER NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

V06_TABLES = """
CREATE TABLE IF NOT EXISTS pet_state (id INTEGER PRIMARY KEY CHECK (id = 1), hunger INTEGER NOT NULL, mood INTEGER NOT NULL, affection INTEGER NOT NULL, madness INTEGER NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS activity_events (id INTEGER PRIMARY KEY AUTOINCREMENT, active_app TEXT NOT NULL, app_category TEXT NOT NULL, sanitized_title TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS behavior_events (id INTEGER PRIMARY KEY AUTOINCREMENT, action_name TEXT NOT NULL, speech_category TEXT NOT NULL, reason TEXT NOT NULL, state_delta TEXT NOT NULL, state_snapshot TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS schema_version (id INTEGER PRIMARY KEY CHECK (id = 1), version INTEGER NOT NULL, updated_at TEXT NOT NULL);
INSERT INTO schema_version (id, version, updated_at) VALUES (1, 3, '2026-01-01T00:00:00');
"""


class TestMemoryMigrations(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"

    def tearDown(self):
        gc.collect()
        self._tmp.cleanup()

    def _columns(self, table):
        conn = sqlite3.connect(self.db_path)
        try:
            return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        finally:
            conn.close()

    def test_fresh_db_reaches_schema_4(self):
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), 6)

    def test_v06_db_migrates_to_4(self):
        conn = sqlite3.connect(self.db_path)
        conn.executescript(V06_TABLES)
        conn.execute(V06_SCHEMA)
        conn.execute("INSERT INTO long_term_memories (memory_type, content, importance, source, created_at, updated_at) VALUES ('event', 'old memory', 3, 'test', '2026-01-01T00:00:00', '2026-01-01T00:00:00')")
        conn.commit()
        conn.close()

        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), 6)
        columns = self._columns("long_term_memories")
        for col in ("pinned", "archived", "source_type", "metadata_json"):
            self.assertIn(col, columns)

        rows = db.list_long_term_memories(include_archived=True, limit=None)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["content"], "old memory")

    def test_repeated_migration_is_idempotent(self):
        MemoryDB(self.db_path)
        MemoryDB(self.db_path)
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), 6)

    def test_new_columns_have_correct_defaults(self):
        conn = sqlite3.connect(self.db_path)
        conn.executescript(V06_TABLES)
        conn.execute(V06_SCHEMA)
        conn.execute("INSERT INTO long_term_memories (memory_type, content, importance, source, created_at, updated_at) VALUES ('event', 'test', 3, 'src', '2026-01-01T00:00:00', '2026-01-01T00:00:00')")
        conn.commit()
        conn.close()

        MemoryDB(self.db_path)
        conn = sqlite3.connect(self.db_path)
        row = conn.execute("SELECT pinned, archived FROM long_term_memories LIMIT 1").fetchone()
        conn.close()
        self.assertEqual(row[0], 0)
        self.assertEqual(row[1], 0)

    def test_existing_data_is_preserved(self):
        # Build a full V0.6 database before migration
        conn = sqlite3.connect(self.db_path)
        conn.executescript(V06_TABLES)
        conn.execute(V06_SCHEMA)
        conn.execute("CREATE TABLE IF NOT EXISTS achievements (achievement_id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL, condition_text TEXT NOT NULL, category TEXT NOT NULL, is_hidden INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)")
        conn.execute("INSERT OR IGNORE INTO achievements (achievement_id, title, description, condition_text, category, is_hidden, created_at) VALUES ('ach_1', 'Test', 'Desc', 'cond', 'general', 0, '2026-01-01T00:00:00')")
        conn.execute("CREATE TABLE IF NOT EXISTS personality_profile (id INTEGER PRIMARY KEY CHECK (id = 1), personality_seed TEXT NOT NULL, speech_style TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
        conn.execute("INSERT OR IGNORE INTO personality_profile (id, personality_seed, speech_style, created_at, updated_at) VALUES (1, 'seed123', 'sarcastic', '2026-01-01T00:00:00', '2026-01-01T00:00:00')")
        conn.execute("INSERT INTO long_term_memories (memory_type, content, importance, source, created_at, updated_at) VALUES ('event', 'preserved', 3, 'src', '2026-01-01T00:00:00', '2026-01-01T00:00:00')")
        conn.commit()
        conn.close()

        MemoryDB(self.db_path)
        conn = sqlite3.connect(self.db_path)
        ach_count = conn.execute("SELECT COUNT(*) FROM achievements").fetchone()[0]
        pp_count = conn.execute("SELECT COUNT(*) FROM personality_profile").fetchone()[0]
        mem_count = conn.execute("SELECT COUNT(*) FROM long_term_memories").fetchone()[0]
        conn.close()
        self.assertEqual(ach_count, 1)
        self.assertEqual(pp_count, 1)
        self.assertEqual(mem_count, 1)

    def test_behavior_events_preserved_after_migration(self):
        conn = sqlite3.connect(self.db_path)
        conn.executescript(V06_TABLES)
        conn.execute("INSERT INTO behavior_events (action_name, speech_category, reason, state_delta, state_snapshot, created_at) VALUES ('idle', 'ignored', 'test', '{}', '{}', '2026-01-01T00:00:00')")
        conn.commit()
        conn.close()

        MemoryDB(self.db_path)
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM behavior_events").fetchone()[0]
        conn.close()
        self.assertGreaterEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
