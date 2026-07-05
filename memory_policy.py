"""Memory policy engine for V0.7 long-term memory management.

Provides deduplication, trimming, privacy safety checks, and prompt-level
memory filtering. All content is stored and checked locally; no external
AI/vector call is made for deduplication.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from logger import get_app_logger, get_error_logger


VALID_MEMORY_TYPES = frozenset({
    "habit",
    "preference",
    "relationship",
    "event",
    "diary_summary",
    "achievement",
    "personality",
    "system",
    "rebirth_fragment",
})

MAX_CONTENT_LENGTH = 160
MAX_METADATA_JSON_LENGTH = 512


@dataclass(slots=True)
class MemoryPolicyResult:
    """Result summary for a policy operation (dedupe, trim, add)."""
    added: int = 0
    updated: int = 0
    deduped: int = 0
    archived: int = 0
    deleted: int = 0
    skipped: int = 0


class MemoryPolicy:
    """Local rule-based memory policy engine."""

    def __init__(self, db: Any, max_active_memories: int = 100) -> None:
        self.db = db
        self.max_active_memories = max(1, int(max_active_memories))
        self._logger = get_app_logger()
        self._error_logger = get_error_logger()

    @staticmethod
    def normalize_content(content: str) -> str:
        return " ".join(str(content).split())

    @staticmethod
    def normalize_type(memory_type: str | None) -> str:
        if memory_type is None:
            return "event"
        t = str(memory_type).strip().lower()
        if t in VALID_MEMORY_TYPES:
            return t
        if t in ("pet_event", "activity_pattern", "chat_summary", "memory"):
            return "event"
        return "event"

    @staticmethod
    def is_safe_memory_content(content: str) -> bool:
        text = str(content).strip()
        if not text:
            return False
        if len(text) > MAX_CONTENT_LENGTH:
            return False
        if re.search(r"sk-[A-Za-z0-9_\-]{8,}", text, re.IGNORECASE):
            return False
        if re.search(r"(api[_\- ]?key|api_secret)", text, re.IGNORECASE):
            return False
        if " - " in text and len(text) > 100:
            return False
        chat_indicators = [":“", "”}", "”}"]
        indicator_count = sum(1 for ind in chat_indicators if ind in text)
        if indicator_count >= 2:
            return False
        return True

    @staticmethod
    def sanitize_metadata(metadata: dict[str, Any] | None) -> str:
        if not metadata:
            return "{}"
        safe: dict[str, Any] = {}
        unsafe_prefixes = ("window_title", "raw_title", "full_", "api_", "secret_")
        for key, value in metadata.items():
            key_lower = key.lower()
            if any(key_lower.startswith(p) for p in unsafe_prefixes):
                continue
            try:
                serialized = json.dumps(value, ensure_ascii=False)
            except (TypeError, ValueError):
                serialized = json.dumps(str(value)[:80], ensure_ascii=False)
            if len(serialized) > MAX_METADATA_JSON_LENGTH:
                safe[key] = str(value)[:80]
            else:
                safe[key] = json.loads(serialized)
        result = json.dumps(safe, ensure_ascii=False)
        if len(result) > MAX_METADATA_JSON_LENGTH:
            return "{}"
        return result

    def dedupe_memories(self) -> MemoryPolicyResult:
        result = MemoryPolicyResult()
        try:
            rows = self.db.list_long_term_memories(include_archived=True, limit=None)
        except Exception as exc:
            self._error_logger.error(f"memory dedupe list failed: {type(exc).__name__}: {exc}")
            return result
        seen: dict[str, int] = {}
        doomed: list[int] = []
        for row in rows:
            mid = int(row["id"])
            normalized = self.normalize_content(str(row.get("content", "")))
            mtype = str(row.get("memory_type", "event"))
            if normalized in seen:
                doomed.append(mid)
                continue
            composite = f"{mtype}||{normalized}"
            if composite in seen:
                doomed.append(mid)
                continue
            seen[normalized] = mid
            seen[composite] = mid
        if not doomed:
            return result
        try:
            for mid in doomed:
                self.db.delete_long_term_memory(mid)
            result.deduped = len(doomed)
        except Exception as exc:
            self._error_logger.error(f"memory dedupe delete failed: {type(exc).__name__}: {exc}")
        return result

    def trim_memories(self, max_active_memories: int | None = None) -> MemoryPolicyResult:
        result = MemoryPolicyResult()
        max_active = max_active_memories or self.max_active_memories
        max_active = max(1, int(max_active))
        try:
            active_rows = self.db.list_long_term_memories(include_archived=False, limit=None)
        except Exception as exc:
            self._error_logger.error(f"memory trim list failed: {type(exc).__name__}: {exc}")
            return result
        active_non_pinned = [r for r in active_rows if not r.get("pinned")]
        if len(active_non_pinned) <= max_active:
            return result
        to_archive = sorted(
            active_non_pinned,
            key=lambda r: (int(r.get("importance", 0)), str(r.get("updated_at", "")), int(r.get("id", 0))),
        )
        excess = len(active_non_pinned) - max_active
        candidates = to_archive[:excess]
        archive_count = 0
        for row in candidates:
            mid = int(row["id"])
            try:
                self.db.archive_long_term_memory(mid, archived=True)
                archive_count += 1
            except Exception as exc:
                self._error_logger.error(f"memory trim archive failed: id={mid}, {type(exc).__name__}: {exc}")
        result.archived = archive_count
        return result

    def get_prompt_memories(self, limit: int = 5) -> list[dict[str, Any]]:
        limit = max(1, int(limit))
        try:
            memories = self.db.get_high_value_memories(limit=limit)
        except Exception as exc:
            self._error_logger.error(f"get_prompt_memories failed: {type(exc).__name__}: {exc}")
            return []
        result = [m for m in memories if not m.get("archived")]
        return result[:limit]

    def should_create_memory(self, memory_type: str, content: str) -> bool:
        normalized = self.normalize_content(content)
        if not normalized:
            return False
        if not self.is_safe_memory_content(normalized):
            return False
        mtype = self.normalize_type(memory_type)
        if mtype != memory_type:
            return False
        try:
            existing = self.db.get_high_value_memories(limit=10)
        except Exception as exc:
            self._error_logger.error(f"should_create_memory read failed: {type(exc).__name__}: {exc}")
            return True
        for mem in existing:
            existing_normalized = self.normalize_content(str(mem.get("content", "")))
            if existing_normalized == normalized:
                return False
            if str(mem.get("memory_type", "")) == mtype and existing_normalized.startswith(normalized[:30]):
                return False
        return True

    def add_memory_safely(
        self,
        memory_type: str,
        content: str,
        importance: int = 50,
        source_type: str | None = None,
        source_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> int | None:
        if not self.should_create_memory(memory_type, content):
            return None
        mtype = self.normalize_type(memory_type)
        safe_content = self.normalize_content(content)[:MAX_CONTENT_LENGTH]
        safe_importance = max(0, min(100, int(importance)))
        safe_metadata = self.sanitize_metadata(metadata)
        try:
            mid = self.db.add_long_term_memory(
                memory_type=mtype,
                content=safe_content,
                importance=safe_importance,
                source_type=source_type,
                source_id=source_id,
                metadata_json=safe_metadata,
            )
            return mid
        except Exception as exc:
            self._error_logger.error(
                f"add_memory_safely failed: type={mtype}, {type(exc).__name__}: {exc}"
            )
            return None
