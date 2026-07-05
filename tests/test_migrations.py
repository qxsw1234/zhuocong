import gc
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import SCHEMA_VERSION, MemoryDB  # noqa: E402


LEGACY_BEHAVIOR_EVENTS = """
CREATE TABLE behavior_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_name TEXT NOT NULL,
    speech_category TEXT NOT NULL,
    reason TEXT NOT NULL,
    state_delta TEXT NOT NULL,
    state_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""


class TestMigrations(unittest.TestCase):
    def setUp(self) -> None:
        # ignore_cleanup_errors: on Windows, lingering sqlite handles can keep
        # the temp db locked until GC; do not fail the test on cleanup.
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"

    def tearDown(self) -> None:
        gc.collect()
        self._tmp.cleanup()

    def _behavior_columns(self) -> set[str]:
        conn = sqlite3.connect(self.db_path)
        try:
            return {row[1] for row in conn.execute("PRAGMA table_info(behavior_events)")}
        finally:
            conn.close()

    def test_fresh_db_initializes(self):
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)
        self.assertIn("event_type", self._behavior_columns())

    def test_legacy_db_migrates_and_backfills(self):
        # Build a V0.3-style database: old behavior_events, no schema_version.
        conn = sqlite3.connect(self.db_path)
        conn.execute(LEGACY_BEHAVIOR_EVENTS)
        conn.execute(
            "INSERT INTO behavior_events "
            "(action_name, speech_category, reason, state_delta, state_snapshot, created_at) "
            "VALUES ('angry_shake', 'api_error', 'x', '{}', '{}', '2026-01-01T00:00:00')"
        )
        conn.execute(
            "INSERT INTO behavior_events "
            "(action_name, speech_category, reason, state_delta, state_snapshot, created_at) "
            "VALUES ('jump', 'user_interaction', 'feed', '{}', '{}', '2026-01-01T00:00:01')"
        )
        conn.commit()
        conn.close()

        db = MemoryDB(self.db_path)  # constructing triggers migration
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)
        self.assertIn("event_type", self._behavior_columns())
        self.assertIn("metadata_json", self._behavior_columns())

        conn = sqlite3.connect(self.db_path)
        try:
            null_count = conn.execute(
                "SELECT COUNT(*) FROM behavior_events "
                "WHERE event_type IS NULL OR event_type = ''"
            ).fetchone()[0]
            row_count = conn.execute("SELECT COUNT(*) FROM behavior_events").fetchone()[0]
            inferred = conn.execute(
                "SELECT event_type FROM behavior_events WHERE speech_category='api_error'"
            ).fetchone()[0]
            interaction = conn.execute(
                "SELECT event_type FROM behavior_events WHERE speech_category='user_interaction'"
            ).fetchone()[0]
        finally:
            conn.close()

        self.assertEqual(row_count, 2)  # no data lost
        self.assertEqual(null_count, 0)  # all backfilled
        self.assertEqual(inferred, "api_failed")
        self.assertEqual(interaction, "user_interaction")

    def test_repeated_migration_is_idempotent(self):
        MemoryDB(self.db_path)
        MemoryDB(self.db_path)  # must not raise
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)

    def test_schema_version_table_exists(self):
        MemoryDB(self.db_path)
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
        self.assertIn("schema_version", tables)


if __name__ == "__main__":
    unittest.main()
