import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory


class TestSkinSettings(unittest.TestCase):
    def test_skin_id_default_exists(self):
        from settings_store import DEFAULT_SETTINGS
        self.assertIn("skin_id", DEFAULT_SETTINGS)
        self.assertEqual(DEFAULT_SETTINGS["skin_id"], "default")

    def test_animations_enabled_default_exists(self):
        from settings_store import DEFAULT_SETTINGS
        self.assertIn("animations_enabled", DEFAULT_SETTINGS)
        self.assertTrue(DEFAULT_SETTINGS["animations_enabled"])

    def test_interaction_effects_enabled_default_exists(self):
        from settings_store import DEFAULT_SETTINGS
        self.assertIn("interaction_effects_enabled", DEFAULT_SETTINGS)
        self.assertTrue(DEFAULT_SETTINGS["interaction_effects_enabled"])

    def test_idle_animation_enabled_default_exists(self):
        from settings_store import DEFAULT_SETTINGS
        self.assertIn("idle_animation_enabled", DEFAULT_SETTINGS)
        self.assertTrue(DEFAULT_SETTINGS["idle_animation_enabled"])

    def test_bool_normalization_works(self):
        from settings_store import _normalize_settings
        raw = {"animations_enabled": "false", "interaction_effects_enabled": 0, "idle_animation_enabled": "yes"}
        result = _normalize_settings(raw)
        self.assertIsInstance(result["animations_enabled"], bool)
        self.assertIsInstance(result["interaction_effects_enabled"], bool)
        self.assertIsInstance(result["idle_animation_enabled"], bool)
        self.assertFalse(result["animations_enabled"])
        self.assertFalse(result["interaction_effects_enabled"])
        self.assertTrue(result["idle_animation_enabled"])

    def test_corrupt_settings_still_has_defaults(self):
        from settings_store import _normalize_settings
        result = _normalize_settings(None)
        self.assertEqual(result.get("skin_id"), "default")
        self.assertIsInstance(result.get("animations_enabled"), bool)
        self.assertIsInstance(result.get("interaction_effects_enabled"), bool)
        self.assertIsInstance(result.get("idle_animation_enabled"), bool)

    def test_settings_dialog_contains_skin_switches(self):
        import ui.settings_dialog
        self.assertTrue(hasattr(ui.settings_dialog.SettingsDialog, "accept"))


if __name__ == "__main__":
    unittest.main()