import gc
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import SCHEMA_VERSION, MemoryDB  # noqa: E402


class TestPersonalityMigrations(unittest.TestCase):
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

    def test_fresh_db_migrates_to_schema_3(self):
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)
        self.assertGreaterEqual(SCHEMA_VERSION, 4)

    def test_v2_db_migrates_to_schema_3(self):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE schema_version (id INTEGER PRIMARY KEY CHECK (id = 1), "
                "version INTEGER NOT NULL, updated_at TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO schema_version (id, version, updated_at) "
                "VALUES (1, 2, '2026-01-01T00:00:00')"
            )
            conn.execute(
                "CREATE TABLE achievements (achievement_id TEXT PRIMARY KEY, "
                "title TEXT NOT NULL, description TEXT NOT NULL, condition_text TEXT NOT NULL, "
                "category TEXT NOT NULL, is_hidden INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE achievement_progress (achievement_id TEXT PRIMARY KEY, "
                "current_value INTEGER NOT NULL DEFAULT 0, target_value INTEGER NOT NULL DEFAULT 1, "
                "unlocked INTEGER NOT NULL DEFAULT 0, unlocked_at TEXT, metadata_json TEXT, "
                "updated_at TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO achievements VALUES "
                "('kept', 't', 'd', 'c', 'test', 0, '2026-01-01T00:00:00')"
            )
            conn.commit()
        finally:
            conn.close()

        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)
        tables = self._tables()
        self.assertIn("personality_profile", tables)
        self.assertIn("personality_events", tables)

        conn = sqlite3.connect(self.db_path)
        try:
            kept = conn.execute(
                "SELECT COUNT(*) FROM achievements WHERE achievement_id = 'kept'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(kept, 1)

    def test_repeated_migration_is_idempotent(self):
        MemoryDB(self.db_path)
        MemoryDB(self.db_path)
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()
