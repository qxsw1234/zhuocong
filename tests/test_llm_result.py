import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from llm_result import LLMResult  # noqa: E402


class TestLLMResult(unittest.TestCase):
    def test_can_create(self):
        result = LLMResult(ok=True, content="hi", source="api")
        self.assertTrue(result.ok)
        self.assertEqual(result.source, "api")

    def test_content_is_always_string(self):
        result = LLMResult(ok=False, content=None, source="fallback")  # type: ignore[arg-type]
        self.assertIsInstance(result.content, str)
        self.assertEqual(result.content, "")

    def test_api_success_structure(self):
        result = LLMResult(
            ok=True,
            content="a reply",
            source="api",
            finish_reason="stop",
            used_tokens=42,
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.source, "api")
        self.assertIsNone(result.error_type)
        self.assertEqual(result.used_tokens, 42)
        self.assertEqual(result.finish_reason, "stop")

    def test_fallback_structure(self):
        result = LLMResult(
            ok=True,
            content="local fallback",
            source="fallback",
            error_type="timeout",
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.source, "fallback")
        self.assertEqual(result.error_type, "timeout")
        self.assertIsInstance(result.content, str)

    def test_error_type_can_be_none_or_str(self):
        ok_result = LLMResult(ok=True, content="x", source="api")
        self.assertIsNone(ok_result.error_type)
        err_result = LLMResult(
            ok=False, content="", source="fallback", error_type="api_error"
        )
        self.assertEqual(err_result.error_type, "api_error")
        self.assertEqual(err_result.content, "")


if __name__ == "__main__":
    unittest.main()
