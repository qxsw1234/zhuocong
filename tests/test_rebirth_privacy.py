import unittest

from rebirth_manager import validate_rebirth_copy, FORBIDDEN_KEYWORDS


class TestRebirthPrivacy(unittest.TestCase):
    def test_safe_copy_passes(self):
        safe_lines = [
            "乱码兽进入了低功耗模式。",
            "它好像把一些记忆压缩成了碎片。",
            "旧世代已经封存。新的乱码兽正在加载中。",
            "有些记忆被锁进了缓存区。",
            "数据归档完成了。",
        ]
        for line in safe_lines:
            self.assertTrue(validate_rebirth_copy(line), f"safe line failed: {line}")

    def test_forbidden_keyword_you_harm(self):
        self.assertFalse(validate_rebirth_copy("你害死了我"))

    def test_forbidden_keyword_abandon(self):
        self.assertFalse(validate_rebirth_copy("抛弃了我"))

    def test_forbidden_keyword_dont_want_me(self):
        self.assertFalse(validate_rebirth_copy("你不要我了"))

    def test_forbidden_keyword_your_fault(self):
        self.assertFalse(validate_rebirth_copy("都是你的错"))

    def test_forbidden_keyword_must_accompany(self):
        self.assertFalse(validate_rebirth_copy("你必须陪我"))

    def test_all_forbidden_keywords_are_blocked(self):
        for kw in FORBIDDEN_KEYWORDS:
            self.assertFalse(validate_rebirth_copy(kw), f"keyword not blocked: {kw}")

    def test_empty_string_passes(self):
        self.assertTrue(validate_rebirth_copy(""))

    def test_stage_descriptions_are_safe(self):
        from rebirth_manager import FORBIDDEN_KEYWORDS, STAGE_DESCRIPTIONS
        for stage, desc in STAGE_DESCRIPTIONS.items():
            for kw in FORBIDDEN_KEYWORDS:
                self.assertNotIn(kw, desc, f"forbidden word '{kw}' found in stage '{stage}' description")


if __name__ == "__main__":
    unittest.main()
