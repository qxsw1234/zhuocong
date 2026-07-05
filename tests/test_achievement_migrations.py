import gc
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import SCHEMA_VERSION, MemoryDB  # noqa: E402


# A V0.4-style database: schema_version = 1, behavior_events already has
# event_type + metadata_json, but no achievement/personality tables yet.
V04_BEHAVIOR_EVENTS = """
CREATE TABLE behavior_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_name TEXT NOT NULL,
    speech_category TEXT NOT NULL,
    reason TEXT NOT NULL,
    state_delta TEXT NOT NULL,
    state_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL,
    event_type TEXT,
    metadata_json TEXT
)
"""


class TestAchievementMigrations(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"

    def tearDown(self) -> None:
        gc.collect()
        self._tmp.cleanup()

    def _tables(self) -> set[str]:
        conn = sqlite3.connect(self.db_path)
        try:
            return {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            conn.close()

    def test_fresh_db_reaches_current_version(self):
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)
        self.assertGreaterEqual(SCHEMA_VERSION, 4)
        tables = self._tables()
        self.assertIn("achievements", tables)
        self.assertIn("achievement_progress", tables)
        self.assertIn("personality_profile", tables)
        self.assertIn("personality_events", tables)

    def test_v04_db_migrates_to_current_version(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "CREATE TABLE schema_version (id INTEGER PRIMARY KEY CHECK (id=1), "
            "version INTEGER NOT NULL, updated_at TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT INTO schema_version (id, version, updated_at) "
            "VALUES (1, 1, '2026-01-01T00:00:00')"
        )
        conn.execute(V04_BEHAVIOR_EVENTS)
        conn.execute(
            "INSERT INTO behavior_events "
            "(action_name, speech_category, reason, state_delta, state_snapshot, "
            "created_at, event_type, metadata_json) "
            "VALUES ('happy_bounce', 'ignored', 'chat ok', '{}', '{}', "
            "'2026-01-01T00:00:00', 'api_success', '{}')"
        )
        conn.commit()
        conn.close()

        db = MemoryDB(self.db_path)  # triggers migration 1 -> current
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)
        tables = self._tables()
        self.assertIn("achievements", tables)
        self.assertIn("achievement_progress", tables)
        self.assertIn("personality_profile", tables)
        self.assertIn("personality_events", tables)

        # Old behavior_events data must be preserved.
        conn = sqlite3.connect(self.db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM behavior_events").fetchone()[0]
            event_type = conn.execute(
                "SELECT event_type FROM behavior_events WHERE id = 1"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count, 1)
        self.assertEqual(event_type, "api_success")

    def test_repeated_migration_is_idempotent(self):
        MemoryDB(self.db_path)
        MemoryDB(self.db_path)  # must not raise
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)

    def test_achievement_tables_exist(self):
        MemoryDB(self.db_path)
        tables = self._tables()
        self.assertIn("achievements", tables)
        self.assertIn("achievement_progress", tables)


if __name__ == "__main__":
    unittest.main()
