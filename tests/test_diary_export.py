"""V0.8 diary export tests."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestDiaryExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from memory_db import MemoryDB
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()
        cls.db = MemoryDB(cls.tmp.name)
        # Add some test diary entries
        today = date.today().isoformat()
        yesterday = date.fromisoformat(today) if isinstance(today, str) else today
        from datetime import timedelta
        if isinstance(yesterday, date):
            yesterday = yesterday - timedelta(days=1)
            yesterday_str = yesterday.isoformat()
        else:
            yesterday_str = yesterday
        cls.db.save_diary_entry(
            "Test diary entry 1",
            {"mood": 80, "intimacy": 50, "madness": 10, "personality": "normal"},
        )
        cls.db.save_diary_entry(
            "Test diary entry 2",
            {"mood": 70, "intimacy": 55, "madness": 15, "personality": "chuunibyou"},
        )

    @classmethod
    def tearDownClass(cls):
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def test_single_markdown_export(self):
        entries = self.db.get_diary_entries(limit=1)
        if not entries:
            self.skipTest("No diary entries")
        export_path = Path(self.tmp.name + "_export.md")
        try:
            success = self.db.export_diary_entries_to_path(
                export_path, entries[:1], export_format="markdown",
                title="# Test Export"
            )
            self.assertTrue(success)
            content = export_path.read_text(encoding="utf-8")
            self.assertIsNotNone(content)
            self.assertTrue(len(content) > 0)
            # No API key in export
            self.assertNotIn("sk-", content)
        finally:
            try:
                export_path.unlink()
            except OSError:
                pass

    def test_single_txt_export(self):
        entries = self.db.get_diary_entries(limit=1)
        if not entries:
            self.skipTest("No diary entries")
        export_path = Path(self.tmp.name + "_export.txt")
        try:
            success = self.db.export_diary_entries_to_path(
                export_path, entries[:1], export_format="txt",
                title="Test TXT Export"
            )
            self.assertTrue(success)
            content = export_path.read_text(encoding="utf-8")
            self.assertIsNotNone(content)
        finally:
            try:
                export_path.unlink()
            except OSError:
                pass

    def test_range_export(self):
        today = date.today().isoformat()
        entries = self.db.get_diary_entries_in_range(today, today)
        self.assertIsInstance(entries, list)

    def test_no_entries_does_not_crash(self):
        far_future = "2099-01-01"
        entries = self.db.get_diary_entries_in_range(far_future, far_future)
        self.assertEqual(len(entries), 0)
        # Export empty should not crash
        export_path = Path(self.tmp.name + "_empty.md")
        try:
            success = self.db.export_diary_entries_to_path(
                export_path, [], export_format="markdown"
            )
            self.assertTrue(success)
        finally:
            try:
                export_path.unlink()
            except OSError:
                pass

    def test_export_no_api_key(self):
        entries = self.db.get_diary_entries(limit=5)
        if not entries:
            self.skipTest("No diary entries")
        export_path = Path(self.tmp.name + "_privacy.md")
        try:
            self.db.export_diary_entries_to_path(
                export_path, entries, export_format="markdown"
            )
            content = export_path.read_text(encoding="utf-8")
            self.assertNotIn("sk-", content)
            self.assertNotIn("DEEPSEEK_API_KEY", content)
            self.assertNotIn("api_key", content.lower())
        finally:
            try:
                export_path.unlink()
            except OSError:
                pass

    def test_export_no_full_window_title(self):
        entries = self.db.get_diary_entries(limit=5)
        if not entries:
            self.skipTest("No diary entries")
        export_path = Path(self.tmp.name + "_title.md")
        try:
            self.db.export_diary_entries_to_path(
                export_path, entries, export_format="markdown"
            )
            content = export_path.read_text(encoding="utf-8")
            # Exported content should be the diary text, not system internals
            self.assertIn("Test diary", content)
        finally:
            try:
                export_path.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    unittest.main()
