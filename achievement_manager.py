"""V0.5 achievement system.

Fully local. Evaluates achievements from aggregated, privacy-safe local counts
(no window titles, browser bodies, chat bodies, or raw private text). Achievement
data is never sent to the LLM.

Definitions live here as a static list and are synced into the ``achievements``
table. Progress and unlock state live in ``achievement_progress``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from logger import get_app_logger, get_error_logger


HIDDEN_MASK_TITLE = "？？？"
HIDDEN_MASK_CONDITION = "隐藏成就，继续观察"
HIDDEN_MASK_DESCRIPTION = "？？？"


@dataclass(slots=True)
class AchievementUnlock:
    achievement_id: str
    title: str
    description: str
    is_hidden: bool
    unlocked_at: str


# Each definition: id, title, description, condition_text, category, is_hidden,
# target_value, and a metric key resolved against the stats dict from
# MemoryDB.get_achievement_stats(). ``metric`` is a callable(stats) -> int.
def _interaction(kind: str) -> Callable[[dict[str, Any]], int]:
    return lambda stats: int(stats.get("interaction_by_type", {}).get(kind, 0))


# fmt: off
ACHIEVEMENT_DEFINITIONS: list[dict[str, Any]] = [
    # ---- visible: firsts ----
    {"achievement_id": "first_launch", "title": "初次召唤", "description": "第一次启动乱码兽。",
     "condition_text": "第一次启动桌宠", "category": "starter", "is_hidden": False,
     "target_value": 1, "metric": lambda s: 1},
    {"achievement_id": "first_chat", "title": "第一次对话", "description": "你终于开口和它说话了。",
     "condition_text": "第一次聊天", "category": "chat", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("chat_user_count", 0)},
    {"achievement_id": "first_auto_comment", "title": "第一次被吐槽", "description": "它主动开火了。",
     "condition_text": "第一次触发主动吐槽", "category": "behavior", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("auto_comment_count", 0)},
    {"achievement_id": "first_diary", "title": "观察日记", "description": "它开始记录你了。",
     "condition_text": "第一次生成日记", "category": "diary", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("diary_count", 0)},
    {"achievement_id": "first_feed", "title": "你还知道喂我", "description": "第一次投喂。",
     "condition_text": "第一次喂它", "category": "activity", "is_hidden": False,
     "target_value": 1, "metric": _interaction("feed")},
    {"achievement_id": "first_pat", "title": "摸头许可证", "description": "第一次摸摸头。",
     "condition_text": "第一次摸摸头", "category": "activity", "is_hidden": False,
     "target_value": 1, "metric": _interaction("pat")},
    {"achievement_id": "first_comfort", "title": "临时和解", "description": "第一次安抚它。",
     "condition_text": "第一次安抚它", "category": "activity", "is_hidden": False,
     "target_value": 1, "metric": _interaction("comfort")},
    {"achievement_id": "first_annoy", "title": "你故意的吧", "description": "第一次惹它。",
     "condition_text": "第一次惹它一下", "category": "activity", "is_hidden": False,
     "target_value": 1, "metric": _interaction("annoy")},
    {"achievement_id": "first_sleep", "title": "强制下班", "description": "第一次让它睡觉。",
     "condition_text": "第一次让它睡觉", "category": "activity", "is_hidden": False,
     "target_value": 1, "metric": _interaction("sleep")},
    {"achievement_id": "first_wake", "title": "起床失败", "description": "第一次叫醒它。",
     "condition_text": "第一次叫醒它", "category": "activity", "is_hidden": False,
     "target_value": 1, "metric": _interaction("wake")},
    # ---- visible: counters ----
    {"achievement_id": "chat_10", "title": "话有点多", "description": "累计聊天 10 次。",
     "condition_text": "累计聊天 10 次", "category": "chat", "is_hidden": False,
     "target_value": 10, "metric": lambda s: s.get("chat_user_count", 0)},
    {"achievement_id": "comment_10", "title": "吐槽启动器", "description": "累计被主动吐槽 10 次。",
     "condition_text": "累计主动吐槽 10 次", "category": "behavior", "is_hidden": False,
     "target_value": 10, "metric": lambda s: s.get("auto_comment_count", 0)},
    {"achievement_id": "diary_3", "title": "观察样本", "description": "累计生成 3 篇日记。",
     "condition_text": "累计生成 3 篇日记", "category": "diary", "is_hidden": False,
     "target_value": 3, "metric": lambda s: s.get("diary_count", 0)},
    {"achievement_id": "interaction_20", "title": "桌宠驯养员", "description": "累计互动 20 次。",
     "condition_text": "累计互动 20 次", "category": "activity", "is_hidden": False,
     "target_value": 20, "metric": lambda s: s.get("interaction_total", 0)},
    {"achievement_id": "coding_60min", "title": "今天没报废", "description": "coding/document 累计 60 分钟。",
     "condition_text": "coding/document 累计 60 分钟", "category": "activity", "is_hidden": False,
     "target_value": 60, "metric": lambda s: s.get("coding_minutes", 0)},
    {"achievement_id": "game_30min", "title": "五分钟骗子", "description": "video/game 累计 30 分钟。",
     "condition_text": "video/game 累计达到 30 分钟", "category": "activity", "is_hidden": False,
     "target_value": 30, "metric": lambda s: s.get("play_minutes", 0)},
    {"achievement_id": "madness_80", "title": "轻微发疯", "description": "madness 超过 80。",
     "condition_text": "madness 超过 80", "category": "behavior", "is_hidden": False,
     "target_value": 80, "metric": lambda s: s.get("madness", 0)},
    {"achievement_id": "mood_low_30", "title": "第一次冷战", "description": "mood 低于 30。",
     "condition_text": "mood 低于 30", "category": "behavior", "is_hidden": False,
     "target_value": 1, "metric": lambda s: 1 if s.get("mood", 100) < 30 else 0},
    {"achievement_id": "use_7_days", "title": "互相折磨七天", "description": "累计使用 7 天。",
     "condition_text": "累计使用 7 天", "category": "activity", "is_hidden": False,
     "target_value": 7, "metric": lambda s: s.get("distinct_days", 0)},
    # ---- hidden ----
    {"achievement_id": "forgotten_return", "title": "被遗忘者", "description": "沉默 7 天后你又回来了。",
     "condition_text": "7 天未互动后重新打开", "category": "hidden", "is_hidden": True,
     "target_value": 7, "metric": lambda s: s.get("max_gap_days", 0)},
    {"achievement_id": "late_night_active", "title": "坏掉的作息表", "description": "凌晨时段反复活跃。",
     "condition_text": "凌晨时段活跃达到一定次数", "category": "hidden", "is_hidden": True,
     "target_value": 3, "metric": lambda s: s.get("late_night_minutes", 0)},
    {"achievement_id": "api_failure_5", "title": "不是我坏了", "description": "真实 API 失败累计 5 次。",
     "condition_text": "API 失败累计 5 次", "category": "hidden", "is_hidden": True,
     "target_value": 5, "metric": lambda s: s.get("api_failed_real", 0)},
    {"achievement_id": "fallback_only_user", "title": "离线饲养员", "description": "在 fallback only 下完成互动。",
     "condition_text": "开启 fallback only 后完成一次互动", "category": "hidden", "is_hidden": True,
     "target_value": 1, "metric": lambda s: s.get("fallback_only_count", 0)},
    {"achievement_id": "chaos_trigger", "title": "乱码共振", "description": "crazy/madness 行为多次触发。",
     "condition_text": "crazy / madness 相关行为多次触发", "category": "hidden", "is_hidden": True,
     "target_value": 3, "metric": lambda s: s.get("chaos_count", 0)},
    {"achievement_id": "memory_seed", "title": "数据库里的幽灵", "description": "生成过长期记忆。",
     "condition_text": "生成过长期记忆", "category": "hidden", "is_hidden": True,
     "target_value": 1, "metric": lambda s: s.get("memory_count", 0)},
    {"achievement_id": "empty_content_once", "title": "空心模型", "description": "遇到一次 empty_content fallback。",
     "condition_text": "遇到一次 empty_content fallback", "category": "hidden", "is_hidden": True,
     "target_value": 1, "metric": lambda s: s.get("empty_content_count", 0)},
    {"achievement_id": "timeout_once", "title": "你网不行", "description": "遇到一次 timeout fallback。",
     "condition_text": "遇到一次 timeout fallback", "category": "hidden", "is_hidden": True,
     "target_value": 1, "metric": lambda s: s.get("timeout_count", 0)},
    {"achievement_id": "first_weekly_report", "title": "第一次观察报告", "description": "第一次生成周报。",
     "condition_text": "第一次生成周报", "category": "report", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("report_count", 0)},
    {"achievement_id": "first_title_unlocked", "title": "获得称号", "description": "第一次获得称号。",
     "condition_text": "第一次解锁称号", "category": "report", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("title_unlock_count", 0)},
    {"achievement_id": "report_exported", "title": "报告流出", "description": "第一次导出报告。",
     "condition_text": "第一次导出报告", "category": "report", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("report_export_count", 0)},
    {"achievement_id": "diary_exported_md", "title": "日记外流", "description": "第一次导出 Markdown 日记。",
     "condition_text": "第一次导出 Markdown 日记", "category": "report", "is_hidden": False,
     "target_value": 1, "metric": lambda s: s.get("diary_export_md_count", 0)},

]
# fmt: on


# Optional pop-up lines for specific unlocks; others use a generic template.
ACHIEVEMENT_POP_LINES: dict[str, str] = {
    "first_chat": "你终于想起来我不是桌面贴纸了。",
    "game_30min": "我就知道你那个“五分钟”有问题。",
    "madness_80": "很好，我们之中至少有一个开始不正常了。",
    "forgotten_return": "哦，你还记得我啊。",
    "late_night_active": "凌晨了。你的作息表已经报废。",
    "coding_60min": "居然真在干活。我先记一笔，以防你反悔。",
}


class AchievementManager:
    def __init__(self, db: Any) -> None:
        self.db = db
        self._definitions = ACHIEVEMENT_DEFINITIONS
        self._by_id = {item["achievement_id"]: item for item in self._definitions}

    # -- setup ---------------------------------------------------------
    def sync_definitions(self) -> None:
        payload = [
            {
                "achievement_id": item["achievement_id"],
                "title": item["title"],
                "description": item["description"],
                "condition_text": item["condition_text"],
                "category": item["category"],
                "is_hidden": item["is_hidden"],
                "target_value": item["target_value"],
            }
            for item in self._definitions
        ]
        self.db.sync_achievement_definitions(payload)

    # -- evaluation ----------------------------------------------------
    def evaluate_all(self) -> list[AchievementUnlock]:
        """Recompute progress from local data and unlock anything now earned.

        Any failure is logged and swallowed so it never breaks the caller.
        """
        unlocks: list[AchievementUnlock] = []
        try:
            stats = self.db.get_achievement_stats()
        except Exception as exc:  # noqa: BLE001
            get_error_logger().error(
                f"achievement evaluate_all failed to read stats: {type(exc).__name__}: {exc}"
            )
            return unlocks

        for item in self._definitions:
            achievement_id = item["achievement_id"]
            try:
                current = int(item["metric"](stats))
            except Exception as exc:  # noqa: BLE001
                get_error_logger().error(
                    f"achievement metric failed for {achievement_id}: {type(exc).__name__}: {exc}"
                )
                continue
            target = int(item["target_value"])
            progress = self.db.get_achievement_progress(achievement_id)
            already_unlocked = bool(progress and progress.get("unlocked"))
            stored_current = min(current, target)
            try:
                self.db.update_achievement_progress(achievement_id, stored_current, target)
            except Exception as exc:  # noqa: BLE001
                get_error_logger().error(
                    f"achievement progress update failed for {achievement_id}: "
                    f"{type(exc).__name__}: {exc}"
                )
                continue
            if not already_unlocked and current >= target:
                unlock = self._unlock(achievement_id, source="evaluate_all")
                if unlock is not None:
                    unlocks.append(unlock)
        return unlocks

    def evaluate_on_event(
        self, event_type: str, metadata: dict[str, Any] | None = None
    ) -> list[AchievementUnlock]:
        # Event-driven checks reuse the full evaluation (a handful of COUNT
        # queries); this is not a polling timer.
        return self.evaluate_all()

    def unlock(
        self, achievement_id: str, metadata: dict[str, Any] | None = None
    ) -> AchievementUnlock | None:
        return self._unlock(achievement_id, metadata=metadata, source="manual")

    def _unlock(
        self,
        achievement_id: str,
        metadata: dict[str, Any] | None = None,
        source: str = "evaluate_all",
    ) -> AchievementUnlock | None:
        definition = self._by_id.get(achievement_id)
        if definition is None:
            return None
        meta = {"achievement_id": achievement_id, "source_event": source}
        if metadata:
            # keep only short, non-private scalar values
            for key, value in metadata.items():
                if isinstance(value, (str, int, float, bool)) and len(str(value)) <= 64:
                    meta[str(key)] = value
        try:
            newly = self.db.unlock_achievement(achievement_id, meta)
        except Exception as exc:  # noqa: BLE001
            get_error_logger().error(
                f"achievement unlock failed for {achievement_id}: {type(exc).__name__}: {exc}"
            )
            return None
        if not newly:
            return None
        progress = self.db.get_achievement_progress(achievement_id) or {}
        unlocked_at = str(progress.get("unlocked_at") or datetime.now().isoformat(timespec="seconds"))
        is_hidden = bool(definition["is_hidden"])
        # Record the unlock as a behavior event (self-contained so it always
        # happens, even outside the GUI). metadata_json stays short + non-private.
        try:
            self.db.save_behavior_event(
                event_type="achievement_unlocked",
                action_name="notice_user" if is_hidden else "happy_bounce",
                speech_category="achievement",
                reason=achievement_id,
                state_delta={},
                state_snapshot=self.db.load_pet_state() or {},
                metadata={"achievement_id": achievement_id, "title": str(definition["title"])},
            )
        except Exception as exc:  # noqa: BLE001
            get_error_logger().error(
                f"achievement behavior event failed for {achievement_id}: "
                f"{type(exc).__name__}: {exc}"
            )
        get_app_logger().info(f"achievement unlocked: {achievement_id}")
        return AchievementUnlock(
            achievement_id=achievement_id,
            title=str(definition["title"]),
            description=str(definition["description"]),
            is_hidden=is_hidden,
            unlocked_at=unlocked_at,
        )

    # -- queries -------------------------------------------------------
    def get_all_achievements(self) -> list[dict[str, Any]]:
        return self.db.get_all_achievements()

    def get_unlocked_achievements(self) -> list[dict[str, Any]]:
        return [a for a in self.db.get_all_achievements() if a.get("unlocked")]

    def get_progress(self, achievement_id: str) -> dict[str, Any]:
        return self.db.get_achievement_progress(achievement_id) or {}

    def get_counts(self) -> dict[str, int]:
        return self.db.count_achievements()

    def get_visible_for_ui(self) -> list[dict[str, Any]]:
        """Return achievements for display, masking still-locked hidden ones."""
        result: list[dict[str, Any]] = []
        for row in self.db.get_all_achievements():
            display = dict(row)
            is_hidden = bool(row.get("is_hidden"))
            unlocked = bool(row.get("unlocked"))
            if is_hidden and not unlocked:
                display["title"] = HIDDEN_MASK_TITLE
                display["condition_text"] = HIDDEN_MASK_CONDITION
                display["description"] = HIDDEN_MASK_DESCRIPTION
                display["masked"] = True
            else:
                display["masked"] = False
            result.append(display)
        return result

    @staticmethod
    def pop_line(unlock: AchievementUnlock) -> str:
        specific = ACHIEVEMENT_POP_LINES.get(unlock.achievement_id)
        tail = specific or "又解锁了一个。你的行为正在被本兽默默记录。"
        return f"成就解锁：{unlock.title}\n乱码兽：{tail}"
