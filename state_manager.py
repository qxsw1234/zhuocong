from __future__ import annotations

import random
from datetime import datetime

from memory_db import MemoryDB


DEFAULT_STATE = {
    "hunger": 30,
    "mood": 60,
    "intimacy": 20,
    "madness": 10,
    "personality": "normal",
    "last_interaction_at": "",
    "last_update_at": "",
}


class StateManager:
    def __init__(self, db: MemoryDB) -> None:
        self.db = db
        self.state = self._normalize_state(self.db.load_pet_state())
        now = datetime.now()
        self._apply_time_effects(now)
        self._touch(now)
        self.save()

    @staticmethod
    def _clamp(value: int) -> int:
        return max(0, min(100, int(value)))

    @staticmethod
    def _now_text(now: datetime | None = None) -> str:
        return (now or datetime.now()).isoformat(timespec="seconds")

    @staticmethod
    def _parse_time(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None

    def _normalize_state(self, raw_state: dict | None) -> dict:
        now_text = self._now_text()
        state = DEFAULT_STATE.copy()
        if raw_state:
            state.update(raw_state)

        if "intimacy" not in state and "affection" in state:
            state["intimacy"] = state["affection"]
        if not state.get("last_interaction_at"):
            state["last_interaction_at"] = state.get("last_update_at") or now_text
        if not state.get("last_update_at"):
            state["last_update_at"] = state.get("updated_at") or now_text

        for key in ("hunger", "mood", "intimacy", "madness"):
            state[key] = self._clamp(state.get(key, DEFAULT_STATE[key]))
        state["personality"] = self._calculate_personality(state)
        return state

    def _set(self, key: str, value: int) -> None:
        self.state[key] = self._clamp(value)

    def _touch(self, now: datetime | None = None, interacted: bool = False) -> None:
        now_text = self._now_text(now)
        if interacted:
            self.state["last_interaction_at"] = now_text
        self.state["last_update_at"] = now_text
        self.state["personality"] = self._calculate_personality(self.state)

    def _apply_time_effects(self, now: datetime) -> None:
        last_update = self._parse_time(self.state.get("last_update_at"))
        if last_update:
            elapsed_minutes = max(0, int((now - last_update).total_seconds() // 60))
            if elapsed_minutes >= 30:
                self._set("hunger", self.state["hunger"] + min(6, elapsed_minutes // 30))

        last_interaction = self._parse_time(self.state.get("last_interaction_at"))
        if last_interaction:
            idle_minutes = max(0, int((now - last_interaction).total_seconds() // 60))
            if idle_minutes >= 60:
                idle_hours = min(8, idle_minutes // 60)
                self._set("intimacy", self.state["intimacy"] - idle_hours)
                self._set("mood", self.state["mood"] - idle_hours)

    def update_by_activity(
        self, app_category: str, current_time: datetime | None = None
    ) -> None:
        now = current_time or datetime.now()
        category = app_category or "unknown"
        self._apply_time_effects(now)

        self._set("hunger", self.state["hunger"] + 1)

        if category == "coding":
            self._set("mood", self.state["mood"] + 4)
            self._set("madness", self.state["madness"] - 3)
        elif category in {"video", "game"}:
            self._set("mood", self.state["mood"] - 3)
            self._set("madness", self.state["madness"] + 5)
        elif category == "document":
            self._set("mood", self.state["mood"] + 2)
            self._set("madness", self.state["madness"] - 1)
        elif category == "chat_app":
            self._set("madness", self.state["madness"] + 1)

        if 0 <= now.hour < 3 and category != "unknown":
            self._set("madness", self.state["madness"] + 6)
            self._set("mood", self.state["mood"] - 2)

        self._touch(now)
        self.save()

    def update_by_chat(self) -> None:
        now = datetime.now()
        self._apply_time_effects(now)
        self._set("intimacy", self.state["intimacy"] + 4)
        self._set("mood", self.state["mood"] + 2)
        self._set("hunger", self.state["hunger"] - 2)
        self._touch(now, interacted=True)
        self.save()

    def update_by_auto_comment(self) -> None:
        now = datetime.now()
        self._apply_time_effects(now)
        self._set("madness", self.state["madness"] + 1)
        self._touch(now)
        self.save()

    def update_by_api_failure(self) -> None:
        now = datetime.now()
        self._apply_time_effects(now)
        self._set("mood", self.state["mood"] - 4)
        self._set("madness", self.state["madness"] + 4)
        self._touch(now)
        self.save()

    def apply_delta(
        self,
        delta: dict[str, int],
        interacted: bool = False,
    ) -> dict[str, int]:
        now = datetime.now()
        self._apply_time_effects(now)
        applied: dict[str, int] = {}
        for key, change in delta.items():
            if key not in {"hunger", "mood", "intimacy", "madness"}:
                continue
            before = int(self.state.get(key, 0))
            self._set(key, before + int(change))
            applied[key] = int(self.state[key]) - before
        self._touch(now, interacted=interacted)
        self.save()
        return applied

    def apply_interaction(self, interaction_type: str) -> dict:
        normalized = (interaction_type or "").strip().lower()
        wake_mood_delta = random.randint(-5, 3)
        interactions = {
            "feed": {
                "state_delta": {"hunger": -20, "mood": 5},
                "action_name": "happy_bounce",
                "message": "你终于想起来投喂本兽了。",
            },
            "pat": {
                "state_delta": {"intimacy": 8, "mood": 5, "madness": -2},
                "action_name": "happy_bounce",
                "message": "哼，也不是很舒服……再来一下。",
            },
            "comfort": {
                "state_delta": {"madness": -15, "mood": 5, "intimacy": 2},
                "action_name": "notice_user",
                "message": "本兽暂时停止暴走。",
            },
            "annoy": {
                "state_delta": {"madness": 15, "mood": -10},
                "action_name": "angry_shake",
                "message": "你最好知道自己在做什么。",
            },
            "sleep": {
                "state_delta": {"mood": 3, "madness": -5},
                "action_name": "sleep",
                "message": "本兽进入低功耗怨念模式。",
            },
            "wake": {
                "state_delta": {"mood": wake_mood_delta, "madness": 3},
                "action_name": "shake",
                "message": "谁允许你重启本兽意识的？",
            },
        }
        spec = interactions.get(
            normalized,
            {
                "state_delta": {},
                "action_name": "notice_user",
                "message": "本兽没理解这个互动，但先记你一笔。",
            },
        )
        applied_delta = self.apply_delta(spec["state_delta"], interacted=True)
        return {
            "interaction_type": normalized or "unknown",
            "state_delta": applied_delta,
            "state": self.get_state_dict(),
            "action_name": spec["action_name"],
            "message": spec["message"],
        }

    def get_state_dict(self) -> dict:
        state = self.state.copy()
        state["personality"] = self._calculate_personality(state)
        return state

    def get_last_update(self) -> str:
        return str(self.state.get("last_update_at") or self.db.get_pet_state_updated_at())

    def save(self) -> None:
        self.state["personality"] = self._calculate_personality(self.state)
        self.db.save_pet_state(self.state)

    @staticmethod
    def _calculate_personality(state: dict) -> str:
        madness = StateManager._clamp(state.get("madness", 0))
        mood = StateManager._clamp(state.get("mood", 0))
        intimacy = StateManager._clamp(state.get("intimacy", 0))

        if madness >= 80:
            return "crazy"
        if mood <= 25:
            return "cold"
        if intimacy >= 60 and mood <= 50:
            return "tsundere"
        if madness >= 50:
            return "chuunibyou"
        return "normal"
