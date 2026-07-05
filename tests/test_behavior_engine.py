import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from behavior_engine import BehaviorEngine  # noqa: E402
from llm_result import LLMResult  # noqa: E402


class TestBehaviorEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = BehaviorEngine()

    def test_api_success_triggers_happy(self):
        result = LLMResult(ok=True, content="hi", source="api")
        decision = self.engine.decide_from_llm_result(result, "chat")
        self.assertEqual(decision.action_name, "happy_bounce")
        self.assertEqual(self.engine.event_type_for_result(result), "api_success")

    def test_auto_comment_success_triggers_shake(self):
        result = LLMResult(ok=True, content="roast", source="api")
        decision = self.engine.decide_from_llm_result(result, "auto_comment")
        self.assertEqual(decision.action_name, "shake")

    def test_timeout_triggers_angry(self):
        result = LLMResult(
            ok=True, content="fb", source="fallback", error_type="timeout"
        )
        decision = self.engine.decide_from_llm_result(result, "chat")
        self.assertEqual(decision.action_name, "angry_shake")
        self.assertEqual(self.engine.event_type_for_result(result), "api_failed")

    def test_server_error_triggers_angry(self):
        result = LLMResult(
            ok=True, content="fb", source="fallback", error_type="server_error"
        )
        decision = self.engine.decide_from_llm_result(result, "chat")
        self.assertEqual(decision.action_name, "angry_shake")

    def test_fallback_only_is_not_serious_error(self):
        result = LLMResult(
            ok=True, content="fb", source="fallback", error_type="fallback_only"
        )
        decision = self.engine.decide_from_llm_result(result, "chat")
        self.assertNotEqual(decision.action_name, "angry_shake")
        self.assertEqual(decision.state_delta, {})  # no mood/madness penalty

    def test_missing_api_key_does_not_crash(self):
        result = LLMResult(
            ok=True, content="fb", source="fallback", error_type="missing_api_key"
        )
        decision = self.engine.decide_from_llm_result(result, "chat")
        self.assertIsNotNone(decision)
        self.assertNotEqual(decision.action_name, "angry_shake")

    def test_empty_content_notice_user(self):
        result = LLMResult(
            ok=True, content="fb", source="fallback", error_type="empty_content"
        )
        decision = self.engine.decide_from_llm_result(result, "chat")
        self.assertEqual(decision.action_name, "notice_user")


if __name__ == "__main__":
    unittest.main()
