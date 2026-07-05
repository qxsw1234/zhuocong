from __future__ import annotations

import hashlib
import random
import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from logger import get_app_logger, get_error_logger


TRAITS = ("sarcasm", "chuunibyou", "clinginess", "coldness", "kindness", "chaos")
APP_CATEGORIES = ("coding", "document", "music", "study", "design", "browser")
HATED_CATEGORIES = ("game", "video", "social", "unknown", "idle")
SPEECH_STYLES = ("sarcastic", "cute", "cold", "chuunibyou", "chaotic", "gentle", "tsundere")
SECRET_TRAITS = (
    "afraid_of_being_ignored",
    "pretends_to_be_strong",
    "likes_quiet_nights",
    "hates_repetitive_clicks",
    "remembers_tiny_things",
    "easily_gets_excited",
)

STYLE_BY_TRAIT = {
    "sarcasm": "sarcastic",
    "chuunibyou": "chuunibyou",
    "clinginess": "tsundere",
    "coldness": "cold",
    "kindness": "gentle",
    "chaos": "chaotic",
}

INTERACTION_DELTAS = {
    "pat": {"kindness": 2, "clinginess": 1, "coldness": -1},
    "feed": {"kindness": 1, "clinginess": 1, "sarcasm": -1},
    "comfort": {"kindness": 2, "chaos": -2, "coldness": -1},
    "annoy": {"sarcasm": 2, "chaos": 2, "kindness": -1},
    "sleep": {"coldness": 1, "chaos": -1},
    "wake": {"sarcasm": 1, "chaos": 1},
}

ACTIVITY_DELTAS = {
    "coding": {"kindness": 1, "chuunibyou": 1},
    "document": {"kindness": 1, "chuunibyou": 1},
    "study": {"kindness": 1, "chuunibyou": 1},
    "game": {"sarcasm": 1, "chaos": 1},
    "video": {"sarcasm": 1, "chaos": 1},
    "social": {"clinginess": 1},
    "music": {"kindness": 1, "chuunibyou": 1},
    "design": {"kindness": 1, "chuunibyou": 1},
}

LLM_DELTAS = {
    "api_success": {"kindness": 1},
    "timeout": {"sarcasm": 1, "chaos": 1},
    "network_error": {"sarcasm": 1, "chaos": 1},
    "server_error": {"sarcasm": 1, "chaos": 1},
    "missing_api_key": {"coldness": 1},
    "fallback_only": {"sarcasm": 1},
    "empty_content": {"chaos": 1},
}


@dataclass(slots=True)
class PersonalityProfile:
    personality_seed: str
    favorite_app_category: str | None
    hated_app_category: str | None
    speech_style: str
    secret_trait: str | None
    sarcasm: int
    chuunibyou: int
    clinginess: int
    coldness: int
    kindness: int
    chaos: int
    created_at: str = ""
    updated_at: str = ""


class PersonalityManager:
    def __init__(self, db: Any) -> None:
        self.db = db

    def ensure_profile(self) -> PersonalityProfile:
        existing = self.db.get_personality_profile()
        if existing:
            return self._profile_from_row(existing)
        profile = self._new_profile()
        self.db.upsert_personality_profile(self._profile_to_row(profile))
        self.db.record_personality_event(
            event_type="profile_created",
            reason="initial_seed",
            delta={},
            snapshot=self._trait_snapshot(profile),
        )
        get_app_logger().info("personality profile created")
        return profile

    def get_profile(self) -> PersonalityProfile:
        return self.ensure_profile()

    def update_from_event(
        self, event_type: str, metadata: dict[str, Any] | None = None
    ) -> PersonalityProfile:
        metadata = metadata or {}
        event_type = str(event_type or "unknown")
        if self.db.count_personality_events_today(event_type) >= 12:
            return self.get_profile()

        delta: dict[str, int] = {}
        reason = event_type
        if event_type == "user_interaction":
            interaction = str(metadata.get("interaction_type") or "")
            delta = dict(INTERACTION_DELTAS.get(interaction, {}))
            reason = f"user_interaction:{interaction or 'unknown'}"
        elif event_type == "activity_category":
            category = str(metadata.get("app_category") or "unknown")
            delta = dict(ACTIVITY_DELTAS.get(category, {}))
            reason = f"activity_category:{category}"
        elif event_type == "late_night_active":
            delta = {"chuunibyou": 1, "chaos": 1, "coldness": 1}
        elif event_type == "long_idle":
            delta = {"coldness": 1, "clinginess": 1}
        elif event_type == "frequent_interaction":
            delta = {"clinginess": 1, "kindness": 1}
        elif event_type in LLM_DELTAS:
            delta = dict(LLM_DELTAS[event_type])
        elif event_type == "achievement_unlocked":
            delta = {"kindness": 1, "chuunibyou": 1}
        elif event_type == "app_started":
            delta = self._startup_compensation_delta()
        else:
            return self.get_profile()

        return self.apply_delta(reason=reason, delta=delta, event_type=event_type)

    def apply_delta(
        self,
        reason: str,
        delta: dict[str, int],
        event_type: str = "manual_delta",
    ) -> PersonalityProfile:
        profile = self.ensure_profile()
        safe_delta = self._sanitize_delta(delta)
        if not safe_delta:
            return profile

        row = self._profile_to_row(profile)
        changed = False
        for trait, amount in safe_delta.items():
            before = int(row[trait])
            after = self._clamp(before + amount)
            if after != before:
                row[trait] = after
                changed = True
        if not changed:
            return profile

        row["speech_style"] = self._choose_speech_style(row)
        row["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self.db.upsert_personality_profile(row)
        updated = self._profile_from_row(row)
        self.db.record_personality_event(
            event_type=event_type,
            reason=self._sanitize_reason(reason),
            delta=safe_delta,
            snapshot=self._trait_snapshot(updated),
        )
        get_app_logger().info(f"personality updated: event={event_type}, reason={reason}, delta={safe_delta}")
        return updated

    def build_prompt_context(self) -> dict[str, Any]:
        profile = self.get_profile()
        dominant = self._dominant_traits(profile)
        return {
            "speech_style": profile.speech_style,
            "dominant_traits": dominant,
            "sarcasm_level": self._level(profile.sarcasm),
            "chuunibyou_level": self._level(profile.chuunibyou),
            "clinginess_level": self._level(profile.clinginess),
            "coldness_level": self._level(profile.coldness),
            "kindness_level": self._level(profile.kindness),
            "chaos_level": self._level(profile.chaos),
            "favorite_app_category": profile.favorite_app_category,
            "hated_app_category": profile.hated_app_category,
        }

    def get_display_profile(self) -> dict[str, Any]:
        profile = self.get_profile()
        return {
            "seed_preview": self._seed_preview(profile.personality_seed),
            "favorite_app_category": profile.favorite_app_category or "unknown",
            "hated_app_category": profile.hated_app_category or "unknown",
            "speech_style": profile.speech_style,
            "secret_trait_hint": "它好像有点不愿意说",
            "summary": self._summary(profile),
            "updated_at": profile.updated_at,
            **self._trait_snapshot(profile),
        }

    def clamp_profile(self) -> None:
        profile = self.ensure_profile()
        row = self._profile_to_row(profile)
        changed = False
        for trait in TRAITS:
            clamped = self._clamp(row[trait])
            if clamped != row[trait]:
                row[trait] = clamped
                changed = True
        if changed:
            row["updated_at"] = datetime.now().isoformat(timespec="seconds")
            self.db.upsert_personality_profile(row)

    def _new_profile(self) -> PersonalityProfile:
        seed = secrets.token_hex(16)
        rng = random.Random(seed)
        values = {trait: rng.randint(20, 60) for trait in TRAITS}
        favorite = rng.choice(APP_CATEGORIES)
        hated = rng.choice(HATED_CATEGORIES)
        secret = rng.choice(SECRET_TRAITS)
        speech_style = self._choose_speech_style(values)
        now = datetime.now().isoformat(timespec="seconds")
        return PersonalityProfile(
            personality_seed=seed,
            favorite_app_category=favorite,
            hated_app_category=hated,
            speech_style=speech_style,
            secret_trait=secret,
            created_at=now,
            updated_at=now,
            **values,
        )

    def _startup_compensation_delta(self) -> dict[str, int]:
        hour = datetime.now().hour
        if 0 <= hour <= 5:
            return {"chuunibyou": 1, "chaos": 1, "coldness": 1}
        return {}

    @staticmethod
    def _profile_from_row(row: dict[str, Any]) -> PersonalityProfile:
        return PersonalityProfile(
            personality_seed=str(row.get("personality_seed") or ""),
            favorite_app_category=row.get("favorite_app_category"),
            hated_app_category=row.get("hated_app_category"),
            speech_style=str(row.get("speech_style") or "sarcastic"),
            secret_trait=row.get("secret_trait"),
            sarcasm=PersonalityManager._clamp(row.get("sarcasm", 30)),
            chuunibyou=PersonalityManager._clamp(row.get("chuunibyou", 30)),
            clinginess=PersonalityManager._clamp(row.get("clinginess", 30)),
            coldness=PersonalityManager._clamp(row.get("coldness", 30)),
            kindness=PersonalityManager._clamp(row.get("kindness", 30)),
            chaos=PersonalityManager._clamp(row.get("chaos", 30)),
            created_at=str(row.get("created_at") or ""),
            updated_at=str(row.get("updated_at") or ""),
        )

    @staticmethod
    def _profile_to_row(profile: PersonalityProfile) -> dict[str, Any]:
        return {
            "personality_seed": profile.personality_seed,
            "favorite_app_category": profile.favorite_app_category,
            "hated_app_category": profile.hated_app_category,
            "speech_style": profile.speech_style,
            "secret_trait": profile.secret_trait,
            "sarcasm": profile.sarcasm,
            "chuunibyou": profile.chuunibyou,
            "clinginess": profile.clinginess,
            "coldness": profile.coldness,
            "kindness": profile.kindness,
            "chaos": profile.chaos,
            "created_at": profile.created_at,
            "updated_at": profile.updated_at,
        }

    @staticmethod
    def _trait_snapshot(profile: PersonalityProfile) -> dict[str, int]:
        return {trait: int(getattr(profile, trait)) for trait in TRAITS}

    @staticmethod
    def _sanitize_delta(delta: dict[str, int]) -> dict[str, int]:
        safe: dict[str, int] = {}
        for trait, raw in delta.items():
            if trait not in TRAITS:
                continue
            try:
                amount = int(raw)
            except (TypeError, ValueError):
                continue
            amount = max(-3, min(3, amount))
            if amount:
                safe[trait] = amount
        return safe

    @staticmethod
    def _sanitize_reason(reason: str) -> str:
        text = " ".join(str(reason).split())[:120]
        lowered = text.lower()
        for marker in ("window_title", "raw_title", "prompt", "api_key", ".env"):
            if marker in lowered:
                return f"{marker}:redacted"
        return text

    @staticmethod
    def _clamp(value: Any) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            number = 30
        return max(0, min(100, number))

    @staticmethod
    def _choose_speech_style(values: dict[str, Any]) -> str:
        ranked = sorted(
            ((trait, int(values.get(trait, 0))) for trait in TRAITS),
            key=lambda item: item[1],
            reverse=True,
        )
        return STYLE_BY_TRAIT.get(ranked[0][0], "sarcastic")

    @staticmethod
    def _dominant_traits(profile: PersonalityProfile) -> list[str]:
        ranked = sorted(
            ((trait, int(getattr(profile, trait))) for trait in TRAITS),
            key=lambda item: item[1],
            reverse=True,
        )
        return [trait for trait, _ in ranked[:3]]

    @staticmethod
    def _level(value: int) -> str:
        if value >= 75:
            return "high"
        if value >= 55:
            return "medium_high"
        if value >= 35:
            return "medium"
        if value >= 20:
            return "low"
        return "very_low"

    @staticmethod
    def _seed_preview(seed: str) -> str:
        if not seed:
            return "unknown"
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
        return digest[:6]

    @staticmethod
    def _summary(profile: PersonalityProfile) -> str:
        dominant = PersonalityManager._dominant_traits(profile)
        return (
            "这只乱码兽当前偏 "
            + " / ".join(dominant)
            + f"，说话风格是 {profile.speech_style}。"
        )


def safe_update_from_event(
    manager: PersonalityManager | None,
    event_type: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    if manager is None:
        return
    try:
        manager.update_from_event(event_type, metadata)
    except Exception as exc:  # noqa: BLE001
        get_error_logger().error(
            f"personality update failed: event={event_type}, type={type(exc).__name__}, error={exc}"
        )
