from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from config import PET_NAME
from logger import get_app_logger, get_error_logger


STAGE_THRESHOLDS_DAYS: dict[str, int] = {
    "quiet": 2,
    "fading": 5,
    "decaying": 7,
    "archived": 10,
}

STAGE_DESCRIPTIONS: dict[str, str] = {
    "normal": "乱码兽一切正常。它还在用日常的逻辑运行着。",
    "quiet": "乱码兽进入了低功耗模式。话变少了，好像在省电。",
    "fading": "它好像把一些记忆压缩成了碎片。有些数据正在被重新编码。",
    "decaying": "乱码兽的人格信号越来越弱。旧个体正在准备归档。",
    "archived": "旧世代已经封存。数据进入了缓存区。",
    "reborn": "新的乱码兽正在运行。旧世代的碎片可以通过小任务慢慢找回。",
}

FORBIDDEN_KEYWORDS = ["你害死", "抛弃", "不要我了", "都是你的错", "必须陪我"]


class RebirthManager:
    def __init__(self, db, thresholds=None):
        self.db = db
        self.thresholds = {**STAGE_THRESHOLDS_DAYS, **(thresholds or {})}
        self._logger = get_app_logger()
        self._error_logger = get_error_logger()

    def get_or_create_current_life(self):
        try:
            life = self.db.get_current_life()
            if life:
                return life
            return self._create_life(generation=1, status="normal")
        except Exception as exc:
            self._error_logger.error(f"get_or_create_current_life: {type(exc).__name__}: {exc}")
            return None

    def get_current_life(self):
        try:
            return self.db.get_current_life()
        except Exception as exc:
            self._error_logger.error(f"get_current_life: {type(exc).__name__}: {exc}")
            return None

    def get_lifecycle_stage(self, now=None):
        inactive_days = self.calculate_inactive_days(now)
        if inactive_days >= self.thresholds["archived"]:
            return "archived"
        if inactive_days >= self.thresholds["decaying"]:
            return "decaying"
        if inactive_days >= self.thresholds["fading"]:
            return "fading"
        if inactive_days >= self.thresholds["quiet"]:
            return "quiet"
        return "normal"

    def calculate_inactive_days(self, now=None):
        try:
            last_time = self.db.get_last_interaction_time()
            if not last_time:
                return 0
            now_dt = now or datetime.now()
            try:
                last_dt = datetime.fromisoformat(last_time)
            except ValueError:
                return 0
            delta = now_dt - last_dt
            return max(0, delta.days)
        except Exception as exc:
            self._error_logger.error(f"calculate_inactive_days: {type(exc).__name__}: {exc}")
            return 0

    def update_lifecycle_stage(self, now=None):
        try:
            life = self.get_current_life()
            if not life:
                return "normal"
            stage = self.get_lifecycle_stage(now)
            old_stage = str(life.get("status", "normal"))
            if stage != old_stage:
                self.db.update_pet_life_status(life["life_id"], stage)
                self.db.save_rebirth_event(life_id=life["life_id"], event_type="stage_changed", stage_from=old_stage, stage_to=stage, reason=f"auto: inactive_days={self.calculate_inactive_days(now)}")
                self._logger.info(f"lifecycle stage changed: {life['life_id']} {old_stage} -> {stage}")
            return stage
        except Exception as exc:
            self._error_logger.error(f"update_lifecycle_stage: {type(exc).__name__}: {exc}")
            return "normal"

    def archive_current_life(self, reason="timeout"):
        try:
            life = self.get_current_life()
            if not life:
                return False
            life_id = life["life_id"]
            now = datetime.now().isoformat(timespec="seconds")
            self.db.update_pet_life_status(life_id, "archived", archived_at=now, archived_reason=reason)
            archived_count = self.db.archive_old_memories(life_id)
            fragment_count = self.create_memory_fragments_for_life(life_id)
            self.db.save_rebirth_event(life_id=life_id, event_type="life_archived", stage_to="archived", reason=reason, metadata_json=f'{{"memories_archived":{archived_count},"fragments_created":{fragment_count}}}')
            self._logger.info(f"life archived: {life_id}, fragments={fragment_count}")
            return True
        except Exception as exc:
            self._error_logger.error(f"archive_current_life: {type(exc).__name__}: {exc}")
            return False

    def create_new_life(self, reason="reborn"):
        try:
            lives = self.db.list_pet_lives()
            next_gen = max((l.get("generation", 0) or 0 for l in lives), default=0) + 1
            life = self._create_life(generation=next_gen, status="reborn")
            if life:
                self.db.save_rebirth_event(life_id=life["life_id"], event_type="pet_reborn", stage_to="reborn", reason=reason)
                self._logger.info(f"new life created: {life['life_id']} gen={next_gen}")
            return life
        except Exception as exc:
            self._error_logger.error(f"create_new_life: {type(exc).__name__}: {exc}")
            return None

    def rebirth_if_needed(self, now=None, force=False):
        try:
            if force:
                self.archive_current_life(reason="manual_test")
                self.create_new_life(reason="manual_test")
                return True
            life = self.get_current_life()
            if not life:
                self.get_or_create_current_life()
                return False
            stage = self.get_lifecycle_stage(now)
            if stage == "archived":
                self.archive_current_life(reason="timeout")
                self.create_new_life(reason="timeout")
                return True
            return False
        except Exception as exc:
            self._error_logger.error(f"rebirth_if_needed: {type(exc).__name__}: {exc}")
            return False

    def create_memory_fragments_for_life(self, life_id, max_fragments=10):
        try:
            try:
                memories = self.db.list_long_term_memories(include_archived=True, limit=50)
            except Exception:
                memories = []
            candidates = [m for m in memories if str(m.get("content", "")).strip() and int(m.get("importance", 0)) >= 30]
            pinned = [m for m in candidates if m.get("pinned")]
            others = [m for m in candidates if not m.get("pinned")]
            ordered = pinned + others
            selected = ordered[:max_fragments]
            if not selected:
                self.db.save_memory_fragment(fragment_id=str(uuid.uuid4()), life_id=life_id, title="旧世代日志", content_summary="这是旧世代留下的少量数据。详细记录已被加密归档。")
                return 1
            count = 0
            for mem in selected:
                content = str(mem.get("content", ""))[:80]
                mem_type = str(mem.get("memory_type", "memory"))
                title = f"{mem_type}: {content[:50]}"
                fragment_id = str(uuid.uuid4())
                task_id = str(uuid.uuid4())
                self.db.save_memory_fragment(fragment_id=fragment_id, life_id=life_id, original_memory_id=int(mem["id"]), title=title[:80], content_summary=content[:160], unlock_status="locked", unlock_task_id=task_id)
                self.db.save_rebirth_task(task_id=task_id, life_id=life_id, task_type="chat_once", title="聊天一次", description="和乱码兽聊聊天，或许能找回这条记忆。", requirement_json=f'{{"memory_fragment":"{fragment_id}"}}')
                count += 1
                self.db.save_rebirth_event(life_id=life_id, event_type="fragment_created", metadata_json=f'{{"fragment_id":"{fragment_id}"}}')
            return count
        except Exception as exc:
            self._error_logger.error(f"create_memory_fragments_for_life: {type(exc).__name__}: {exc}")
            return 0

    def complete_task(self, task_id):
        try:
            result = self.db.complete_rebirth_task(task_id)
            if result:
                self.db.save_rebirth_event(life_id="", event_type="task_completed", reason=f"task_id={task_id}")
            return result
        except Exception as exc:
            self._error_logger.error(f"complete_task: {type(exc).__name__}: {exc}")
            return False

    def unlock_fragment(self, fragment_id):
        try:
            result = self.db.unlock_memory_fragment(fragment_id)
            if result:
                self.db.save_rebirth_event(life_id="", event_type="fragment_unlocked", reason=f"fragment_id={fragment_id}")
            return result
        except Exception as exc:
            self._error_logger.error(f"unlock_fragment: {type(exc).__name__}: {exc}")
            return False

    def list_lives(self):
        try:
            return self.db.list_pet_lives()
        except Exception as exc:
            self._error_logger.error(f"list_lives: {type(exc).__name__}: {exc}")
            return []

    def list_memory_fragments(self, life_id=None):
        try:
            return self.db.list_memory_fragments(life_id=life_id)
        except Exception as exc:
            self._error_logger.error(f"list_memory_fragments: {type(exc).__name__}: {exc}")
            return []

    def list_rebirth_tasks(self, life_id=None):
        try:
            return self.db.list_rebirth_tasks(life_id=life_id)
        except Exception as exc:
            self._error_logger.error(f"list_rebirth_tasks: {type(exc).__name__}: {exc}")
            return []

    def record_rebirth_event(self, life_id, event_type, stage_from=None, stage_to=None, reason=None):
        try:
            self.db.save_rebirth_event(life_id=life_id, event_type=event_type, stage_from=stage_from, stage_to=stage_to, reason=reason)
            return True
        except Exception as exc:
            self._error_logger.error(f"record_rebirth_event: {type(exc).__name__}: {exc}")
            return False

    def _create_life(self, generation, status="normal"):
        try:
            life_id = str(uuid.uuid4())
            now = datetime.now().isoformat(timespec="seconds")
            self.db.save_pet_life(life_id=life_id, generation=generation, pet_name=PET_NAME, status=status, created_at=now, personality_seed_preview=f"gen{generation}_{now[:10]}")
            self.db.save_rebirth_event(life_id=life_id, event_type="life_created", stage_to=status, reason=f"generation={generation}")
            return self.db.get_pet_life(life_id)
        except Exception as exc:
            self._error_logger.error(f"_create_life: {type(exc).__name__}: {exc}")
            return None


def get_stage_description(stage):
    return STAGE_DESCRIPTIONS.get(stage, "未知状态。")


def validate_rebirth_copy(copy_text):
    for kw in FORBIDDEN_KEYWORDS:
        if kw in copy_text:
            return False
    return True
