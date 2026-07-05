from __future__ import annotations

import sys
import unittest
from pathlib import Path


class TestAppPaths(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        import app_paths
        cls.app_paths = app_paths

    def test_import_app_paths(self):
        for name in ("get_project_root", "get_data_dir", "get_logs_dir",
                      "get_settings_path", "get_database_path",
                      "get_assets_dir", "get_skins_dir",
                      "get_resource_dir", "is_frozen", "ensure_data_dirs"):
            self.assertTrue(hasattr(self.app_paths, name),
                            f"Missing: {name}")

    def test_not_frozen_in_source(self):
        self.assertFalse(self.app_paths.is_frozen())

    def test_project_root_exists(self):
        root = self.app_paths.get_project_root()
        self.assertIsInstance(root, Path)
        self.assertTrue(root.exists())

    def test_data_dir(self):
        d = self.app_paths.get_data_dir()
        self.assertTrue(str(d).endswith("data"))

    def test_logs_dir(self):
        d = self.app_paths.get_logs_dir()
        self.assertTrue(str(d).endswith("logs"))

    def test_settings_path(self):
        p = self.app_paths.get_settings_path()
        self.assertTrue(str(p).endswith("settings.json"))
        self.assertTrue("data" in str(p))

    def test_database_path(self):
        p = self.app_paths.get_database_path()
        self.assertTrue(str(p).endswith("pet.db"))
        self.assertTrue("data" in str(p))

    def test_assets_dir(self):
        d = self.app_paths.get_assets_dir()
        self.assertTrue(str(d).endswith("assets"))

    def test_skins_dir(self):
        d = self.app_paths.get_skins_dir()
        self.assertTrue(str(d).endswith("skins"))

    def test_resource_dir_equals_root_in_source(self):
        self.assertEqual(
            self.app_paths.get_resource_dir(),
            self.app_paths.get_project_root(),
        )

    def test_ensure_data_dirs(self):
        import tempfile
        import app_paths as ap
        tmp = Path(tempfile.mkdtemp())
        orig_data = ap.get_data_dir
        orig_logs = ap.get_logs_dir
        try:
            ap.get_data_dir = lambda: tmp / "test_data"
            ap.get_logs_dir = lambda: tmp / "test_logs"
            ap.ensure_data_dirs()
            self.assertTrue((tmp / "test_data").is_dir())
            self.assertTrue((tmp / "test_logs").is_dir())
        finally:
            ap.get_data_dir = orig_data
            ap.get_logs_dir = orig_logs


if __name__ == "__main__":
    unittest.main()
