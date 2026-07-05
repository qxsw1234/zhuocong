import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timedelta

from memory_db import MemoryDB
from rebirth_manager import RebirthManager, get_stage_description


class TestRebirthManager(unittest.TestCase):
    def setUp(self):
        self.tmpdir = TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        self.db = MemoryDB(self.db_path)
        self.mgr = RebirthManager(self.db, thresholds={"quiet": 2, "fading": 5, "decaying": 7, "archived": 10})

    def tearDown(self):
        try:
            self.tmpdir.cleanup()
        except Exception:
            pass

    def _ensure_pet_state_and_seed(self, days_ago):
        now = datetime.now().isoformat(timespec="seconds")
        past = (datetime.now() - timedelta(days=days_ago)).isoformat(timespec="seconds")
        with self.db._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO pet_state (id, hunger, mood, affection, madness, updated_at) VALUES (1, 50, 50, 50, 50, ?)",
                (now,),
            )
            conn.execute("UPDATE pet_state SET last_interaction_at = ? WHERE id = 1", (past,))

    def test_stage_normal_0_days(self):
        self.mgr.get_or_create_current_life()
        self._ensure_pet_state_and_seed(0)
        stage = self.mgr.get_lifecycle_stage(now=datetime.now())
        self.assertEqual(stage, "normal")

    def test_stage_normal_no_interaction(self):
        self.mgr.get_or_create_current_life()
        stage = self.mgr.get_lifecycle_stage(now=datetime.now())
        self.assertEqual(stage, "normal")

    def test_stage_quiet_2_days(self):
        self.mgr.get_or_create_current_life()
        self._ensure_pet_state_and_seed(2)
        stage = self.mgr.get_lifecycle_stage(now=datetime.now())
        self.assertEqual(stage, "quiet")

    def test_stage_fading_5_days(self):
        self.mgr.get_or_create_current_life()
        self._ensure_pet_state_and_seed(5)
        stage = self.mgr.get_lifecycle_stage(now=datetime.now())
        self.assertEqual(stage, "fading")

    def test_stage_decaying_7_days(self):
        self.mgr.get_or_create_current_life()
        self._ensure_pet_state_and_seed(7)
        stage = self.mgr.get_lifecycle_stage(now=datetime.now())
        self.assertEqual(stage, "decaying")

    def test_stage_archived_10_days(self):
        self.mgr.get_or_create_current_life()
        self._ensure_pet_state_and_seed(10)
        stage = self.mgr.get_lifecycle_stage(now=datetime.now())
        self.assertEqual(stage, "archived")

    def test_get_or_create_creates_life(self):
        life = self.mgr.get_or_create_current_life()
        self.assertIsNotNone(life)
        self.assertIn("life_id", life)

    def test_archive_does_not_delete_memories(self):
        self.mgr.get_or_create_current_life()
        self.db.add_long_term_memory("event", "test memory", 50, "test", "1")
        self.mgr.archive_current_life(reason="test")
        memories = self.db.list_long_term_memories(include_archived=True, limit=100)
        self.assertGreaterEqual(len(memories), 1)
        archived = [m for m in memories if m.get("archived")]
        self.assertGreaterEqual(len(archived), 1)

    def test_create_new_life_increases_generation(self):
        self.mgr.get_or_create_current_life()
        self.mgr.archive_current_life(reason="test")
        new_life = self.mgr.create_new_life(reason="test")
        self.assertIsNotNone(new_life)
        self.assertGreater(new_life["generation"], 0)

    def test_rebirth_if_needed_force(self):
        self.mgr.get_or_create_current_life()
        result = self.mgr.rebirth_if_needed(force=True)
        self.assertTrue(result)

    def test_list_lives(self):
        self.mgr.get_or_create_current_life()
        lives = self.mgr.list_lives()
        self.assertGreaterEqual(len(lives), 1)

    def test_get_stage_description(self):
        desc = get_stage_description("normal")
        self.assertTrue(len(desc) > 0)
        desc = get_stage_description("unknown")
        self.assertEqual(desc, "未知状态。")


if __name__ == "__main__":
    unittest.main()
