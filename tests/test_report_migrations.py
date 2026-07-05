"""V0.8 report migrations tests."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestReportMigrations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from memory_db import MemoryDB
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()

    @classmethod
    def tearDownClass(cls):
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def _connect(self):
        import sqlite3
        conn = sqlite3.connect(self.tmp.name)
        conn.row_factory = sqlite3.Row
        return conn

    def test_empty_db_migrates_to_schema_v5(self):
        from memory_db import MemoryDB
        db = MemoryDB(self.tmp.name)
        version = db.get_schema_version()
        self.assertEqual(version, 6)

    def test_reports_table_exists(self):
        from memory_db import MemoryDB
        db = MemoryDB(self.tmp.name)
        with db._connect() as conn:
            tables = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        self.assertIn("reports", tables)

    def test_user_titles_table_exists(self):
        from memory_db import MemoryDB
        db = MemoryDB(self.tmp.name)
        with db._connect() as conn:
            tables = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        self.assertIn("user_titles", tables)

    def test_title_history_table_exists(self):
        from memory_db import MemoryDB
        db = MemoryDB(self.tmp.name)
        with db._connect() as conn:
            tables = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        self.assertIn("title_history", tables)

    def test_repeat_migration_idempotent(self):
        from memory_db import MemoryDB
        db = MemoryDB(self.tmp.name)
        v1 = db.get_schema_version()
        # Re-init should not change version
        db2 = MemoryDB(self.tmp.name)
        v2 = db2.get_schema_version()
        self.assertEqual(v1, v2)
        self.assertEqual(v2, 6)

    def test_old_tables_preserved(self):
        from memory_db import MemoryDB
        db = MemoryDB(self.tmp.name)
        with db._connect() as conn:
            tables = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        for table in (
            "achievements", "personality_profile",
            "long_term_memories", "behavior_events",
        ):
            self.assertIn(table, tables, f"{table} should exist")


if __name__ == "__main__":
    unittest.main()

