import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from prompt_builder import build_chat_prompt  # noqa: E402


class TestPromptPersonality(unittest.TestCase):
    def test_prompt_accepts_personality_context_without_raw_secret(self):
        prompt = build_chat_prompt(
            user_message="hello",
            app_category="coding",
            pet_state={"hunger": 10, "mood": 50, "intimacy": 20, "madness": 5},
            recent_events_summary="coding only",
            personality_context={
                "speech_style": "tsundere",
                "dominant_traits": ["sarcasm", "kindness"],
                "sarcasm_level": "medium",
                "favorite_app_category": "coding",
                "hated_app_category": "video",
                "personality_seed": "FULL-SEED-SHOULD-NOT-APPEAR",
                "secret_trait": "RAW-SECRET-SHOULD-NOT-APPEAR",
            },
        )
        self.assertIn("personality_profile", prompt)
        self.assertIn("tsundere", prompt)
        self.assertNotIn("FULL-SEED-SHOULD-NOT-APPEAR", prompt)
        self.assertNotIn("RAW-SECRET-SHOULD-NOT-APPEAR", prompt)


if __name__ == "__main__":
    unittest.main()
