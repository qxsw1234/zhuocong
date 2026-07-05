import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from skin_manager import SkinManager, FALLBACK_EMOJI


class TestSkinManager(unittest.TestCase):
    def setUp(self):
        self.sm = SkinManager("default")

    def test_default_skin_loaded(self):
        self.assertEqual(self.sm.skin_id, "default")
        self.assertEqual(self.sm.skin_type, "emoji")

    def test_get_emoji_idle_exists(self):
        emoji = self.sm.get_emoji("idle")
        self.assertTrue(len(emoji) > 0)

    def test_get_emoji_unknown_falls_to_idle(self):
        emoji = self.sm.get_emoji("nonexistent_state")
        self.assertTrue(len(emoji) > 0)

    def test_fallback_emoji_all_states(self):
        for state in ("idle", "happy", "angry", "sleep", "cold", "crazy", "fading", "reborn", "hungry"):
            emoji = self.sm.get_emoji(state)
            self.assertTrue(len(emoji) > 0, f"empty emoji for state {state}")

    def test_list_available_skins_contains_default(self):
        skins = self.sm.list_available_skins()
        ids = [s["skin_id"] for s in skins]
        self.assertIn("default", ids)

    def test_skin_manager_handles_missing_dir(self):
        import skin_manager as sm
        orig = sm.SKINS_DIR
        sm.SKINS_DIR = Path("C:\\nonexistent_path_xyz_12345")
        try:
            mgr = SkinManager("default")
            self.assertEqual(mgr.skin_id, "default")
            emoji = mgr.get_emoji("idle")
            self.assertTrue(len(emoji) > 0)
        finally:
            sm.SKINS_DIR = orig

    def test_reload_changes_skin(self):
        self.sm.reload("default")
        self.assertEqual(self.sm.skin_id, "default")

    def test_FALLBACK_EMOJI_all_states(self):
        for state in ("idle", "happy", "angry", "sleep", "cold", "crazy", "fading", "reborn", "hungry"):
            self.assertIn(state, FALLBACK_EMOJI, f"state {state} not in FALLBACK_EMOJI")


if __name__ == "__main__":
    unittest.main()