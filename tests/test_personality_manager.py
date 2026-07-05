import gc
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory_db import MemoryDB  # noqa: E402
from personality_manager import PersonalityManager  # noqa: E402


class TestPersonalityManager(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "test.db"
        self.db = MemoryDB(self.db_path)
        self.manager = PersonalityManager(self.db)

    def tearDown(self) -> None:
        self.db = None
        gc.collect()
        self._tmp.cleanup()

    def test_ensure_profile_creates_profile(self):
        profile = self.manager.ensure_profile()
        self.assertTrue(profile.personality_seed)
        self.assertTrue(profile.speech_style)
        self.assertIsNotNone(self.db.get_personality_profile())

    def test_ensure_profile_does_not_reset_seed(self):
        first = self.manager.ensure_profile().personality_seed
        second = self.manager.ensure_profile().personality_seed
        self.assertEqual(first, second)

    def test_profile_values_are_in_range(self):
        profile = self.manager.ensure_profile()
        for trait in ("sarcasm", "chuunibyou", "clinginess", "coldness", "kindness", "chaos"):
            self.assertGreaterEqual(getattr(profile, trait), 0)
            self.assertLessEqual(getattr(profile, trait), 100)

    def test_apply_delta_changes_and_clamps(self):
        before = self.manager.ensure_profile()
        after = self.manager.apply_delta("test", {"sarcasm": 99, "kindness": -99})
        self.assertLessEqual(after.sarcasm, 100)
        self.assertGreaterEqual(after.kindness, 0)
        self.assertNotEqual(before.sarcasm, after.sarcasm)

    def test_update_from_user_interaction(self):
        before = self.manager.ensure_profile()
        after = self.manager.update_from_event(
            "user_interaction", {"interaction_type": "pat"}
        )
        self.assertGreaterEqual(after.kindness, before.kindness)
        self.assertGreaterEqual(after.clinginess, before.clinginess)

    def test_update_from_api_success(self):
        before = self.manager.ensure_profile()
        after = self.manager.update_from_event("api_success")
        self.assertGreaterEqual(after.kindness, before.kindness)

    def test_update_from_fallback_only(self):
        before = self.manager.ensure_profile()
        after = self.manager.update_from_event("fallback_only")
        self.assertGreaterEqual(after.sarcasm, before.sarcasm)

    def test_display_profile_masks_full_seed(self):
        profile = self.manager.ensure_profile()
        display = self.manager.get_display_profile()
        self.assertNotEqual(display["seed_preview"], profile.personality_seed)
        self.assertLessEqual(len(display["seed_preview"]), 8)

    def test_prompt_context_hides_seed_and_secret(self):
        profile = self.manager.ensure_profile()
        context = self.manager.build_prompt_context()
        serialized = json.dumps(context, ensure_ascii=False)
        self.assertNotIn(profile.personality_seed, serialized)
        if profile.secret_trait:
            self.assertNotIn(profile.secret_trait, serialized)

    def test_personality_events_are_sanitized(self):
        self.manager.apply_delta(
            "window_title: very private full title should not appear",
            {"chaos": 1},
        )
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT reason, delta_json, snapshot_json FROM personality_events "
                "ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(row[0], "window_title:redacted")
        self.assertNotIn("very private", row[0])
        self.assertLessEqual(len(row[0]), 120)
        self.assertIn("chaos", json.loads(row[1]))
        self.assertIn("chaos", json.loads(row[2]))


if __name__ == "__main__":
    unittest.main()
