from __future__ import annotations

import unittest
from pathlib import Path


class TestFirstRunSettings(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        import sys
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))

    def test_default_settings_have_first_run_fields(self):
        from settings_store import DEFAULT_SETTINGS
        self.assertIn("first_run_completed", DEFAULT_SETTINGS)
        self.assertFalse(DEFAULT_SETTINGS["first_run_completed"])
        self.assertIn("setup_mode", DEFAULT_SETTINGS)
        self.assertEqual(DEFAULT_SETTINGS["setup_mode"], "fallback_only")

    def test_save_and_load_first_run_settings(self):
        import tempfile
        import app_paths
        from settings_store import load_settings, save_settings, SETTINGS_PATH

        tmp = Path(tempfile.mkdtemp())
        orig = SETTINGS_PATH
        try:
            # Override at the module level since SETTINGS_PATH is resolved at import time
            import settings_store as ss
            test_path = tmp / "test_settings.json"
            ss.SETTINGS_PATH = test_path

            # Fresh load should have defaults
            s = load_settings()
            self.assertFalse(s["first_run_completed"])
            self.assertEqual(s["setup_mode"], "fallback_only")

            # Save completed state
            s["first_run_completed"] = True
            s["setup_mode"] = "api"
            save_settings(s)

            # Reload should persist
            s2 = load_settings()
            self.assertTrue(s2["first_run_completed"])
            self.assertEqual(s2["setup_mode"], "api")
        finally:
            ss.SETTINGS_PATH = orig


if __name__ == "__main__":
    unittest.main()
