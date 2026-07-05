import gc
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from achievement_manager import (  # noqa: E402
    ACHIEVEMENT_DEFINITIONS,
    HIDDEN_MASK_TITLE,
    AchievementManager,
)
from memory_db import MemoryDB  # noqa: E402


class TestAchievementManager(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = MemoryDB(self.db_path)
        self.manager = AchievementManager(self.db)
        self.manager.sync_definitions()

    def tearDown(self) -> None:
        self.db = None
        self.manager = None
        gc.collect()
        self._tmp.cleanup()

    def test_definition_counts(self):
        self.assertGreaterEqual(len(ACHIEVEMENT_DEFINITIONS), 20)
        visible = [d for d in ACHIEVEMENT_DEFINITIONS if not d["is_hidden"]]
        hidden = [d for d in ACHIEVEMENT_DEFINITIONS if d["is_hidden"]]
        self.assertGreaterEqual(len(visible), 14)
        self.assertGreaterEqual(len(hidden), 6)

    def test_sync_populates_table(self):
        counts = self.db.count_achievements()
        self.assertEqual(counts["total"], len(ACHIEVEMENT_DEFINITIONS))
        self.assertGreaterEqual(counts["visible"], 14)
        self.assertGreaterEqual(counts["hidden"], 6)

    def test_unlock_sets_progress(self):
        unlock = self.manager.unlock("first_chat")
        self.assertIsNotNone(unlock)
        progress = self.db.get_achievement_progress("first_chat")
        self.assertEqual(int(progress["unlocked"]), 1)
        self.assertIsNotNone(progress["unlocked_at"])

    def test_unlock_is_deduplicated(self):
        first = self.manager.unlock("first_chat")
        second = self.manager.unlock("first_chat")
        self.assertIsNotNone(first)
        self.assertIsNone(second)
        conn = sqlite3.connect(self.db_path)
        try:
            count = conn.execute(
                "SELECT COUNT(*) FROM behavior_events "
                "WHERE event_type = 'achievement_unlocked' AND reason = 'first_chat'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count, 1)

    def test_hidden_masked_before_unlock(self):
        rows = {r["achievement_id"]: r for r in self.manager.get_visible_for_ui()}
        memory_seed = rows["memory_seed"]  # a hidden achievement
        self.assertTrue(memory_seed["masked"])
        self.assertEqual(memory_seed["title"], HIDDEN_MASK_TITLE)

    def test_hidden_reveals_after_unlock(self):
        self.manager.unlock("memory_seed")
        rows = {r["achievement_id"]: r for r in self.manager.get_visible_for_ui()}
        memory_seed = rows["memory_seed"]
        self.assertFalse(memory_seed["masked"])
        self.assertNotEqual(memory_seed["title"], HIDDEN_MASK_TITLE)
        self.assertEqual(memory_seed["title"], "数据库里的幽灵")

    def test_unlock_writes_behavior_event(self):
        self.manager.unlock("first_chat")
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT event_type, speech_category FROM behavior_events "
                "WHERE reason = 'first_chat' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "achievement_unlocked")
        self.assertEqual(row[1], "achievement")

    def test_evaluate_all_on_empty_db_does_not_crash(self):
        unlocks = self.manager.evaluate_all()
        ids = {u.achievement_id for u in unlocks}
        # first_launch unlocks unconditionally; nothing else on an empty db.
        self.assertIn("first_launch", ids)

    def test_evaluate_unlocks_first_chat_after_message(self):
        self.db.save_chat_message("user", "hi")
        unlocks = self.manager.evaluate_all()
        ids = {u.achievement_id for u in unlocks}
        self.assertIn("first_chat", ids)


if __name__ == "__main__":
    unittest.main()
