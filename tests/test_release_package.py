from __future__ import annotations

import unittest
from pathlib import Path


class TestReleasePackage(unittest.TestCase):

    def test_scripts_exist(self):
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        self.assertTrue((scripts / "check_release_package.py").is_file())
        self.assertTrue((scripts / "build_exe.ps1").is_file())
        self.assertTrue((scripts / "clean_build.ps1").is_file())

    def test_check_release_package_importable(self):
        import sys
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))
        import check_release_package
        self.assertTrue(hasattr(check_release_package, "scan_dir"))
        self.assertTrue(hasattr(check_release_package, "scan_zip"))
        self.assertTrue(hasattr(check_release_package, "check_missing_required"))

    def test_required_files_detection(self):
        import sys
        import tempfile
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))
        import check_release_package

        tmp = Path(tempfile.mkdtemp())
        (tmp / "DesktopPetAI.exe").write_text("")
        (tmp / "LICENSE").write_text("")
        (tmp / ".env.example").write_text("")
        (tmp / "assets" / "skins" / "default").mkdir(parents=True)
        (tmp / "assets" / "skins" / "default" / "manifest.json").write_text("{}")
        (tmp / "docs").mkdir()
        (tmp / "docs" / "privacy.md").write_text("")

        fb, req = check_release_package.scan_dir(str(tmp))
        self.assertEqual(len(fb), 0, f"Forbidden files: {fb}")
        missing = check_release_package.check_missing_required(req)
        self.assertEqual(len(missing), 0, f"Missing: {missing}")


if __name__ == "__main__":
    unittest.main()
