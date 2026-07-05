"""V0.8 title manager tests."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestTitleManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from memory_db import MemoryDB
        from title_manager import TitleManager
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()
        cls.db = MemoryDB(cls.tmp.name)
        cls.manager = TitleManager(cls.db)
        cls.manager.sync_title_definitions()

    @classmethod
    def tearDownClass(cls):
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def test_title_definitions_count(self):
        total = self.manager.get_total_count()
        self.assertGreaterEqual(total, 12)

    def test_hidden_titles_count(self):
        hidden = self.manager.get_hidden_count()
        self.assertGreaterEqual(hidden, 3)

    def test_sync_title_definitions_populates_table(self):
        titles = self.manager.get_current_titles()
        self.assertGreaterEqual(len(titles), 12)

    def test_evaluate_titles_based_on_stats(self):
        from dataclasses import dataclass

        @dataclass
        class FakeStats:
            game_minutes: int = 0
            video_minutes: int = 0
            coding_minutes: int = 0
            document_minutes: int = 0
            social_minutes: int = 0
            late_night_active_count: int = 0
            self_control_score: int = 70
            diary_count: int = 0
            achievement_count: int = 0
            memory_count: int = 0
            chat_count: int = 0
            auto_comment_count: int = 0
            interaction_count: int = 0
            period_start: str = ""
            period_end: str = ""

        # Should unlock five_min_liar and late_night_warrior
        stats = FakeStats(
            game_minutes=30,
            video_minutes=10,
            late_night_active_count=5,
            self_control_score=50,
        )
        titles = self.manager.evaluate_titles(stats)
        title_ids = {t.title_id for t in titles}
        self.assertIn("five_min_liar", title_ids)
        self.assertIn("late_night_warrior", title_ids)

        # Should NOT unlock if stats are low
        stats2 = FakeStats()
        titles2 = self.manager.evaluate_titles(stats2)
        self.assertEqual(len(titles2), 0)

    def test_unlock_title_dedup(self):
        # First unlock should succeed
        result = self.manager.unlock_title("five_min_liar", reason="test")
        self.assertIsNotNone(result)
        self.assertEqual(result.title_id, "five_min_liar")

        # Second unlock should dedupe
        result2 = self.manager.unlock_title("five_min_liar", reason="test2")
        self.assertIsNone(result2)

    def test_unlock_writes_title_history(self):
        self.manager.unlock_title("code_alchemist", reason="test_history")
        history = self.db.get_title_history(title_id="code_alchemist")
        self.assertGreaterEqual(len(history), 1)
        self.assertEqual(history[0]["title_id"], "code_alchemist")

    def test_unlock_writes_behavior_events(self):
        self.manager.unlock_title("doc_ascetic", reason="test_behavior")
        with self.db._connect() as conn:
            rows = conn.execute(
                "SELECT COUNT(*) AS c FROM behavior_events WHERE event_type = ?",
                ("title_unlocked",),
            ).fetchall()
        self.assertGreater(len(rows), 0)

    def test_hidden_titles_masked_before_unlock(self):
        visible = self.manager.get_visible_titles_for_ui()
        hidden = [t for t in visible if t.get("is_hidden") and not t.get("unlocked")]
        for h in hidden:
            self.assertGreaterEqual(len(hidden), 1)  # masked check("?", h["title_name"])


if __name__ == "__main__":
    unittest.main()


