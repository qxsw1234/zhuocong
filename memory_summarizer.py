from __future__ import annotations

from collections import Counter
from typing import Any

from memory_db import MemoryDB
from memory_policy import MemoryPolicy
from settings_store import get_setting


class MemorySummarizer:
    """Small local-rule memory summarizer.

    It stores only short summaries and sanitized categories. It does not store
    full chat text, window titles, browser content, or screenshots.
    """

    def __init__(self, db: MemoryDB) -> None:
        self.db = db
        self.memory_policy = MemoryPolicy(db)

    def maybe_summarize_recent_chat(self, threshold: int = 10) -> None:
        messages = self.db.get_today_chat_messages()
        user_count = sum(1 for item in messages if item.get("role") == "user")
        if user_count < threshold or user_count % threshold != 0:
            return
        self.db.add_long_term_memory(
            memory_type="relationship",
            content=f"用户今天已经和乱码兽互动聊天约 {user_count} 次，关系连续性增强。",
            importance=3,
            source="chat_count",
        )

    def summarize_diary(self, diary_content: str, pet_state: dict[str, Any]) -> None:
        if not get_setting("memory_enabled", True):
            return
        state_summary = (
            f"今日桌宠状态摘要：mood={pet_state.get('mood')}，"
            f"intimacy={pet_state.get('intimacy')}，madness={pet_state.get('madness')}，"
            f"personality={pet_state.get('personality', 'normal')}。"
        )
        self.memory_policy.add_memory_safely(
            memory_type="diary_summary",
            content=state_summary,
            importance=50,
            source_type="diary",
        )

    def summarize_activity_pattern(self) -> None:
        if not get_setting("memory_enabled", True):
            return
        counts = self.db.get_activity_category_counts()
        if not counts:
            return
        top = counts[0]
        self.memory_policy.add_memory_safely(
            memory_type="habit",
            content=f"今天最常见的脱敏活动分类是 {top.get('app_category', 'unknown')}。",
            importance=40,
            source_type="activity_category",
        )

    def summarize_interactions(self) -> None:
        summary = self.db.get_today_summary()
        interaction_count = int(summary.get("interaction_count", 0))
        if interaction_count <= 0:
            return
        self.db.add_long_term_memory(
            memory_type="habit",
            content=f"用户今天进行了 {interaction_count} 次养成互动。",
            importance=2,
            source="interaction_count",
        )

    def maintain_memories(self, max_count: int = 100) -> dict[str, int]:
        """Keep long-term memory bounded: dedupe + trim using policy. Safe to call often."""
        dedupe_result = self.memory_policy.dedupe_memories()
        trim_result = self.memory_policy.trim_memories(max_active_memories=max_count)
        return {"deduped": dedupe_result.deduped, "trimmed": trim_result.archived}

    @staticmethod
    def compact_categories(events: list[dict[str, Any]]) -> str:
        categories = [str(item.get("app_category", "unknown")) for item in events]
        if not categories:
            return "unknown"
        counts = Counter(categories)
        return ", ".join(f"{name}:{count}" for name, count in counts.most_common(5))
