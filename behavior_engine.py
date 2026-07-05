from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from llm_result import LLMResult
from logger import get_behavior_logger


@dataclass
class BehaviorDecision:
    action_name: str
    speech_category: str
    reason: str
    state_delta: dict[str, int] = field(default_factory=dict)


# Structured mapping from LLMResult.error_type to a behavior action.
# Not every fallback is a "serious" API failure: fallback_only and
# missing_api_key are intentional modes and must NOT force an angry reaction.
LLM_ERROR_ACTIONS: dict[str, tuple[str, str, dict[str, int]]] = {
    "timeout": ("angry_shake", "api_error", {"mood": -5, "madness": 5}),
    "server_error": ("angry_shake", "api_error", {"mood": -4, "madness": 4}),
    "network_error": ("angry_shake", "api_error", {"mood": -4, "madness": 4}),
    "api_error": ("angry_shake", "api_error", {"mood": -3, "madness": 3}),
    "unknown_error": ("angry_shake", "api_error", {"mood": -3, "madness": 3}),
    "empty_content": ("notice_user", "ignored", {}),
    "rate_limited": ("notice_user", "ignored", {}),
    "insufficient_quota": ("notice_user", "ignored", {}),
    "auth_error": ("notice_user", "ignored", {}),
    "missing_api_key": ("notice_user", "ignored", {}),
    "fallback_only": ("idle", "ignored", {}),
}


class BehaviorEngine:
    def __init__(self, cooldown_seconds: int = 90) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.cooldowns: dict[str, int] = {
            "crazy_high_madness": 300,
            "cold_low_mood": 240,
            "hungry": 180,
            "long_idle": 300,
        }
        self.last_triggered_at: dict[str, datetime] = {}

    def decide_from_state(
        self,
        pet_state: dict,
        now: datetime | None = None,
        allow_cooldown: bool = True,
    ) -> BehaviorDecision | None:
        now = now or datetime.now()
        rules = [
            (
                "crazy_high_madness",
                pet_state.get("madness", 0) >= 80,
                BehaviorDecision("crazy_spin", "crazy", "\u53d1\u75af\u503c\u8fc7\u9ad8"),
            ),
            (
                "cold_low_mood",
                pet_state.get("mood", 100) <= 25,
                BehaviorDecision("cold_freeze", "cold", "\u5fc3\u60c5\u8fc7\u4f4e"),
            ),
            (
                "hungry",
                pet_state.get("hunger", 0) >= 80,
                BehaviorDecision("notice_user", "ignored", "\u9965\u997f\u503c\u8fc7\u9ad8"),
            ),
        ]
        for key, matched, decision in rules:
            if matched and (not allow_cooldown or self._can_trigger(key, now)):
                self._mark_triggered(key, now)
                self._log(decision)
                return decision
        return None

    def decide_for_idle(self, idle_minutes: int, now: datetime | None = None) -> BehaviorDecision | None:
        now = now or datetime.now()
        if idle_minutes >= 60 and self._can_trigger("long_idle", now):
            action_name = "shake" if idle_minutes < 180 else "notice_user"
            decision = BehaviorDecision(action_name, "ignored", "\u7528\u6237\u957f\u65f6\u95f4\u6ca1\u6709\u4e92\u52a8")
            self._mark_triggered("long_idle", now)
            self._log(decision)
            return decision
        return None

    def decide_after_api_failure(self) -> BehaviorDecision:
        decision = BehaviorDecision(
            "angry_shake",
            "api_error",
            "API \u5931\u8d25",
            {"mood": -5, "madness": 5},
        )
        self._log(decision)
        return decision

    def decide_after_chat_success(self) -> BehaviorDecision:
        decision = BehaviorDecision(
            "happy_bounce",
            "ignored",
            "\u7528\u6237\u804a\u5929\u6210\u529f",
            {"intimacy": 3, "mood": 2},
        )
        self._log(decision)
        return decision

    def decide_after_auto_comment_success(self) -> BehaviorDecision:
        decision = BehaviorDecision(
            "shake",
            "proactive_roast",
            "\u4e3b\u52a8\u5410\u69fd\u6210\u529f",
            {"madness": 2},
        )
        self._log(decision)
        return decision

    def decide_from_llm_result(
        self,
        result: LLMResult,
        context: str = "chat",
    ) -> BehaviorDecision:
        """Structured behavior decision based on an LLMResult.

        No fragile string matching: the decision is driven by
        ``result.source``/``result.ok``/``result.error_type``.
        """
        if result.ok and result.source == "api":
            if context == "auto_comment":
                return self.decide_after_auto_comment_success()
            return self.decide_after_chat_success()

        error_type = result.error_type or "api_error"
        action, speech, delta = LLM_ERROR_ACTIONS.get(
            error_type, LLM_ERROR_ACTIONS["api_error"]
        )
        decision = BehaviorDecision(
            action,
            speech,
            f"llm_result:{error_type}",
            dict(delta),
        )
        self._log(decision)
        return decision

    @staticmethod
    def event_type_for_result(result: LLMResult) -> str:
        """Map an LLMResult to a behavior_events.event_type value."""
        if result.ok and result.source == "api":
            return "api_success"
        return "api_failed"

    def decide_for_achievement_unlock(
        self, is_hidden: bool = False
    ) -> BehaviorDecision:
        """Lightweight action when an achievement unlocks.

        Independent of decide_from_llm_result; hidden unlocks get a small
        notice, visible ones a happy bounce. No state penalty.
        """
        action = "notice_user" if is_hidden else "happy_bounce"
        decision = BehaviorDecision(
            action,
            "achievement",
            "achievement_unlocked",
            {},
        )
        self._log(decision)
        return decision

    def _can_trigger(self, key: str, now: datetime) -> bool:
        last = self.last_triggered_at.get(key)
        if last is None:
            return True
        cooldown = self.cooldowns.get(key, self.cooldown_seconds)
        return (now - last).total_seconds() >= cooldown

    def _mark_triggered(self, key: str, now: datetime) -> None:
        self.last_triggered_at[key] = now

    @staticmethod
    def _log(decision: BehaviorDecision) -> None:
        print(
            "[BehaviorEngine] "
            f"action={decision.action_name}, speech={decision.speech_category}, "
            f"reason={decision.reason}, delta={decision.state_delta}"
        )
        get_behavior_logger().info(
            "decision "
            f"action={decision.action_name}, speech={decision.speech_category}, "
            f"reason={decision.reason}, delta={decision.state_delta}"
        )
