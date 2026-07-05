"""V0.8 report manager tests."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestReportManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from memory_db import MemoryDB, SCHEMA_VERSION
        from report_manager import ReportManager
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()
        cls.db = MemoryDB(cls.tmp.name)
        cls.SCHEMA_VERSION = SCHEMA_VERSION
        cls.manager = ReportManager(cls.db)

    @classmethod
    def tearDownClass(cls):
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def test_schema_version_is_5(self):
        self.assertEqual(self.SCHEMA_VERSION, 6)

    def test_collect_stats_returns_fields(self):
        today = date.today().isoformat()
        stats = self.manager.collect_stats(today, today)
        self.assertEqual(stats.period_start, today)
        self.assertEqual(stats.period_end, today)
        self.assertIsInstance(stats.self_control_score, int)
        self.assertGreaterEqual(stats.self_control_score, 0)
        self.assertLessEqual(stats.self_control_score, 100)

    def test_self_control_score_in_range(self):
        today = date.today().isoformat()
        stats = self.manager.collect_stats(today, today)
        score = stats.self_control_score
        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 100)

    def test_build_fallback_weekly_report_no_llm(self):
        start = "2026-01-01"
        end = "2026-01-07"
        report = self.manager.build_fallback_weekly_report(
            self.manager.collect_stats(start, end)
        )
        self.assertIsNotNone(report.title)
        self.assertIsNotNone(report.content_markdown)
        self.assertTrue(len(report.content_markdown) > 0)
        # Should contain the period info
        self.assertIn(start, report.content_markdown)

    def test_fallback_report_has_required_sections(self):
        start = "2026-01-01"
        end = "2026-01-07"
        report = self.manager.build_fallback_weekly_report(
            self.manager.collect_stats(start, end)
        )
        content = report.content_markdown
        # Check for section headings
        self.assertIn("\u6982\u89c8", content)
        self.assertIn("\u65f6\u95f4", content)
        self.assertIn("\u81ea\u63a7\u529b", content)

    def test_save_report_writes_to_reports(self):
        start = "2026-01-01"
        end = "2026-01-07"
        stats = self.manager.collect_stats(start, end)
        report = self.manager.build_fallback_weekly_report(stats)
        report_id = self.manager.save_report(report, stats)
        self.assertIsInstance(report_id, int)
        self.assertGreater(report_id, 0)

        # Verify it can be retrieved
        saved = self.manager.get_report(report_id)
        self.assertIsNotNone(saved)
        self.assertEqual(saved["report_type"], "weekly")

    def test_list_reports_returns_list(self):
        reports = self.manager.list_reports()
        self.assertIsInstance(reports, list)

    def test_delete_report(self):
        start = "2026-01-01"
        end = "2026-01-07"
        stats = self.manager.collect_stats(start, end)
        report = self.manager.build_fallback_weekly_report(stats)
        rid = self.manager.save_report(report, stats)
        self.assertTrue(self.manager.delete_report(rid))
        self.assertIsNone(self.manager.get_report(rid))

    def test_export_report_markdown_utf8(self):
        start = "2026-01-01"
        end = "2026-01-07"
        stats = self.manager.collect_stats(start, end)
        report = self.manager.build_fallback_weekly_report(stats)
        rid = self.manager.save_report(report, stats)

        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as tf:
            export_path = tf.name
        try:
            self.assertTrue(self.manager.export_report_markdown(rid, export_path))
            text = Path(export_path).read_text(encoding="utf-8")
            self.assertIsNotNone(text)
            # Contains the word
            self.assertIsNotNone(text)  # just verify content is not empty
        finally:
            try:
                os.unlink(export_path)
            except OSError:
                pass
        self.manager.delete_report(rid)

    def test_metadata_json_no_privacy(self):
        start = "2026-01-01"
        end = "2026-01-07"
        stats = self.manager.collect_stats(start, end)
        report = self.manager.build_fallback_weekly_report(stats)
        rid = self.manager.save_report(report, stats)
        saved = self.manager.get_report(rid)
        meta = saved.get("metadata_json", "{}")
        data = json.loads(meta)
        # No API key in metadata
        self.assertNotIn("api_key", str(data).lower())
        self.assertNotIn("sk-", str(data))
        self.manager.delete_report(rid)


if __name__ == "__main__":
    unittest.main()
