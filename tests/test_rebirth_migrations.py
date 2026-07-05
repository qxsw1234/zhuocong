import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from memory_db import MemoryDB


class TestRebirthMigrations(unittest.TestCase):
    def setUp(self):
        self.tmpdir = TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"

    def tearDown(self):
        try:
            self.tmpdir.cleanup()
        except Exception:
            pass

    def _get_tables(self, conn):
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {str(r["name"]) for r in rows}

    def test_schema_version_is_6(self):
        db = MemoryDB(self.db_path)
        self.assertEqual(db.get_schema_version(), 6)

    def test_pet_lives_table_exists(self):
        db = MemoryDB(self.db_path)
        with db._connect() as conn:
            tables = self._get_tables(conn)
        self.assertIn("pet_lives", tables)

    def test_memory_fragments_table_exists(self):
        db = MemoryDB(self.db_path)
        with db._connect() as conn:
            tables = self._get_tables(conn)
        self.assertIn("memory_fragments", tables)

    def test_rebirth_tasks_table_exists(self):
        db = MemoryDB(self.db_path)
        with db._connect() as conn:
            tables = self._get_tables(conn)
        self.assertIn("rebirth_tasks", tables)

    def test_rebirth_events_table_exists(self):
        db = MemoryDB(self.db_path)
        with db._connect() as conn:
            tables = self._get_tables(conn)
        self.assertIn("rebirth_events", tables)

    def test_old_tables_not_dropped(self):
        db = MemoryDB(self.db_path)
        with db._connect() as conn:
            tables = self._get_tables(conn)
        for tbl in ("pet_state", "chat_messages", "behavior_events",
                     "long_term_memories", "achievements", "reports", "user_titles"):
            self.assertIn(tbl, tables)

    def test_repeat_migration_is_safe(self):
        db1 = MemoryDB(self.db_path)
        self.assertEqual(db1.get_schema_version(), 6)
        db2 = MemoryDB(self.db_path)
        self.assertEqual(db2.get_schema_version(), 6)
        with db2._connect() as conn:
            tables = self._get_tables(conn)
        self.assertIn("pet_lives", tables)


if __name__ == "__main__":
    unittest.main()
