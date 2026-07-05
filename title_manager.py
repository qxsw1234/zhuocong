
"""V0.8 title/称号 system.

Fully local. Evaluates titles from sanitized ReportStats data. Title definitions
live here as a static list and are synced into the user_titles table. Unlock events
are recorded in title_history and behavior_events.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from logger import get_app_logger, get_error_logger


HIDDEN_TITLE_MASK = "\uff1f\uff1f\uff1f"
HIDDEN_DESC_MASK = "\u9690\u85cf\u79f0\u53f7\uff0c\u7ee7\u7eed\u89c2\u5bdf"


@dataclass(slots=True)
class UserTitle:
    title_id: str
    title_name: str
    description: str
    category: str
    is_hidden: bool = False


# Title definitions: title_id, name, description, category, is_hidden, evaluator
# evaluator is a callable(stats: dict) -> bool
TITLE_DEFINITIONS: list[dict[str, Any]] = [
    {
        "title_id": "five_min_liar",
        "title_name": "\u4e94\u5206\u949f\u9a97\u5b50",
        "description": "game/video \u65f6\u95f4\u8f83\u591a\uff0c\u5c31\u50cf\u90a3\u4e2a\u201c\u53ea\u73a9\u4e94\u5206\u949f\u201d\u7684\u4f60",
        "category": "game",
        "is_hidden": False,
        "evaluator": lambda s: (s.game_minutes + s.video_minutes) >= 30,
    },
    {
        "title_id": "late_night_warrior",
        "title_name": "\u51cc\u6668\u6218\u795e",
        "description": "\u51cc\u6668\u6d3b\u8dc3\u6b21\u6570\u8f83\u591a",
        "category": "night",
        "is_hidden": False,
        "evaluator": lambda s: s.late_night_active_count >= 3,
    },
    {
        "title_id": "code_alchemist",
        "title_name": "\u4ee3\u7801\u70bc\u91d1\u672f\u58eb",
        "description": "coding \u65f6\u95f4\u8f83\u591a",
        "category": "coding",
        "is_hidden": False,
        "evaluator": lambda s: s.coding_minutes >= 60,
    },
    {
        "title_id": "doc_ascetic",
        "title_name": "\u6587\u6863\u82e6\u884c\u50e7",
        "description": "document/study \u65f6\u95f4\u8f83\u591a",
        "category": "study",
        "is_hidden": False,
        "evaluator": lambda s: s.document_minutes >= 60,
    },
    {
        "title_id": "bilibili_patrol",
        "title_name": "B\u7ad9\u5de1\u903b\u5458",
        "description": "video \u65f6\u95f4\u8f83\u591a",
        "category": "game",
        "is_hidden": False,
        "evaluator": lambda s: s.video_minutes >= 60,
    },
    {
        "title_id": "social_lurker",
        "title_name": "\u793e\u4ea4\u6f5c\u4f0f\u8005",
        "description": "social \u65f6\u95f4\u8f83\u591a",
        "category": "mixed",
        "is_hidden": False,
        "evaluator": lambda s: s.social_minutes >= 30,
    },
    {
        "title_id": "self_control_lost",
        "title_name": "\u81ea\u63a7\u529b\u5931\u8e2a\u4eba\u53e3",
        "description": "\u81ea\u63a7\u529b\u8bc4\u5206\u4f4e",
        "category": "mixed",
        "is_hidden": False,
        "evaluator": lambda s: s.self_control_score <= 45,
    },
    {
        "title_id": "still_human_today",
        "title_name": "\u4eca\u5929\u8fd8\u7b97\u4e2a\u4eba",
        "description": "\u81ea\u63a7\u529b\u8bc4\u5206\u9ad8",
        "category": "mixed",
        "is_hidden": False,
        "evaluator": lambda s: s.self_control_score >= 85,
    },
    {
        "title_id": "observation_sample",
        "title_name": "\u89c2\u5bdf\u6837\u672c",
        "description": "\u65e5\u8bb0\u6570\u91cf\u8f83\u591a",
        "category": "diary",
        "is_hidden": False,
        "evaluator": lambda s: s.diary_count >= 3,
    },
    {
        "title_id": "achievement_hunter",
        "title_name": "\u6210\u5c31\u730e\u4eba",
        "description": "\u672c\u5468\u6210\u5c31\u89e3\u9501\u8f83\u591a",
        "category": "achievement",
        "is_hidden": False,
        "evaluator": lambda s: s.achievement_count >= 2,
    },
    {
        "title_id": "memory_collector",
        "title_name": "\u8bb0\u5fc6\u6536\u85cf\u5bb6",
        "description": "\u957f\u671f\u8bb0\u5fc6\u6570\u91cf\u8f83\u591a",
        "category": "memory",
        "is_hidden": False,
        "evaluator": lambda s: s.memory_count >= 5,
    },
    {
        "title_id": "personality_polluter",
        "title_name": "\u4eba\u683c\u6c61\u67d3\u6e90",
        "description": "\u6df7\u4e71\u6216\u6bd2\u820c\u503e\u5411\u660e\u663e",
        "category": "personality",
        "is_hidden": False,
        "evaluator": lambda s: s.chat_count >= 10,
    },
    # -- hidden titles --
    {
        "title_id": "deep_night_anomaly",
        "title_name": "\u6df1\u591c\u5f02\u5e38\u4e2a\u4f53",
        "description": "\u591a\u6b21 0-5 \u70b9\u6d3b\u8dc3",
        "category": "night",
        "is_hidden": True,
        "evaluator": lambda s: s.late_night_active_count >= 7,
    },
    {
        "title_id": "db_feeder",
        "title_name": "\u6570\u636e\u5e93\u9972\u517b\u5458",
        "description": "\u9891\u7e41\u7ba1\u7406\u8bb0\u5fc6",
        "category": "memory",
        "is_hidden": True,
        "evaluator": lambda s: s.memory_count >= 20,
    },
    {
        "title_id": "glitch_sync",
        "title_name": "\u4e71\u7801\u540c\u6b65\u8005",
        "description": "\u6210\u5c31 + \u65e5\u8bb0 + \u8bb0\u5fc6\u5747\u6d3b\u8dc3",
        "category": "mixed",
        "is_hidden": True,
        "evaluator": lambda s: (
            s.achievement_count >= 1 and s.diary_count >= 2 and s.memory_count >= 3
        ),
    },
]


class TitleManager:
    def __init__(self, db: Any) -> None:
        self.db = db
        self._definitions = TITLE_DEFINITIONS
        self._by_id = {item["title_id"]: item for item in self._definitions}

    def sync_title_definitions(self) -> None:
        payload = [
            {
                "title_id": item["title_id"],
                "title_name": item["title_name"],
                "description": item["description"],
                "category": item["category"],
                "is_hidden": item["is_hidden"],
            }
            for item in self._definitions
        ]
        self.db.sync_title_definitions(payload)
        get_app_logger().info(f"synced {len(payload)} title definitions")

    def evaluate_titles(self, stats: Any) -> list[UserTitle]:
        titles: list[UserTitle] = []
        for item in self._definitions:
            try:
                matched = item["evaluator"](stats)
            except Exception:
                continue
            if matched:
                titles.append(UserTitle(
                    title_id=str(item["title_id"]),
                    title_name=str(item["title_name"]),
                    description=str(item["description"]),
                    category=str(item["category"]),
                    is_hidden=bool(item["is_hidden"]),
                ))
        return titles

    def unlock_title(
        self,
        title_id: str,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> UserTitle | None:
        definition = self._by_id.get(title_id)
        if definition is None:
            return None

        # Deduplicate
        unlocked = self.db.unlock_title(title_id)
        if not unlocked:
            return None

        # Record history
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        self.db.add_title_history(
            title_id=title_id,
            reason=reason or title_id,
            metadata_json=meta_json,
        )

        # Record behavior event
        try:
            self.db.save_behavior_event(
                event_type="title_unlocked",
                action_name="notice_user",
                speech_category="title",
                reason=title_id,
                state_delta={},
                state_snapshot=self.db.load_pet_state() or {},
                metadata={
                    "title_id": title_id,
                    "title_name": str(definition["title_name"]),
                },
            )
        except Exception as exc:
            get_error_logger().error(
                f"title_unlocked behavior event failed: {title_id}, {type(exc).__name__}: {exc}"
            )

        get_app_logger().info(f"title unlocked: {title_id}")
        return UserTitle(
            title_id=title_id,
            title_name=str(definition["title_name"]),
            description=str(definition["description"]),
            category=str(definition["category"]),
            is_hidden=bool(definition["is_hidden"]),
        )

    def eval_and_unlock(self, stats: Any) -> list[UserTitle]:
        titles = self.evaluate_titles(stats)
        unlocked: list[UserTitle] = []
        for t in titles:
            result = self.unlock_title(t.title_id, reason=f"weekly:{t.title_id}")
            if result is not None:
                unlocked.append(result)
        return unlocked

    def get_current_titles(self) -> list[dict[str, Any]]:
        return self.db.get_all_titles()

    def get_visible_titles_for_ui(self) -> list[dict[str, Any]]:
        return self.db.get_visible_titles_for_ui()

    def get_unlocked_count(self) -> int:
        titles = self.db.get_all_titles()
        return sum(1 for t in titles if t["unlocked"])

    def get_total_count(self) -> int:
        return len(self._definitions)

    def get_hidden_count(self) -> int:
        return sum(1 for item in self._definitions if item["is_hidden"])
