from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = PROJECT_ROOT / "data" / "settings.json"

CANONICAL_OR_LEGACY_KEYS = {
    "pet_name": ("pet_name",),
    "auto_comment_enabled": ("auto_comment_enabled", "enable_proactive_comment"),
    "auto_comment_interval_ms": ("auto_comment_interval_ms", "proactive_interval_ms"),
    "always_on_top": ("always_on_top",),
    "opacity": ("opacity",),
    "pet_size": ("pet_size",),
    "fallback_only": ("fallback_only",),
    "behavior_engine_enabled": ("behavior_engine_enabled", "enable_behavior_engine"),
    "personality_growth_enabled": ("personality_growth_enabled",),
    "default_personality": ("default_personality",),
    "memory_enabled": ("memory_enabled",),
    "weekly_report_llm_enabled": ("weekly_report_llm_enabled",),
    "rebirth_enabled": ("rebirth_enabled",),
    "decay_reminder_enabled": ("decay_reminder_enabled",),
    "memory_archive_enabled": ("memory_archive_enabled",),
    "memory_recovery_tasks_enabled": ("memory_recovery_tasks_enabled",),
    "skin_id": ("skin_id",),
    "animations_enabled": ("animations_enabled",),
    "interaction_effects_enabled": ("interaction_effects_enabled",),
    "idle_animation_enabled": ("idle_animation_enabled",),
}


def ok(message: str) -> None:
    print(f"[OK] {message}")


def fail(message: str) -> None:
    print(f"[FAIL] {message}")


def _get(data: dict[str, Any], logical_key: str) -> tuple[str | None, Any]:
    for key in CANONICAL_OR_LEGACY_KEYS[logical_key]:
        if key in data:
            return key, data[key]
    return None, None


def _load_or_create_settings() -> dict[str, Any] | None:
    sys.path.insert(0, str(PROJECT_ROOT))
    try:
        from settings_store import load_settings
    except Exception as exc:
        fail(f"cannot import settings_store: {type(exc).__name__}")
        return None
    try:
        return load_settings()
    except Exception as exc:
        fail(f"settings_store could not load settings: {type(exc).__name__}")
        return None


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    data = _load_or_create_settings()
    if data is None:
        return 1
    if not SETTINGS_PATH.exists():
        ok("data/settings.json was created from project defaults")

    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = _load_or_create_settings()
        if data is None:
            return 1
        ok("corrupt settings were backed up and rebuilt by settings_store")
    except OSError as exc:
        fail(f"cannot read settings.json: {type(exc).__name__}")
        return 1

    if not isinstance(data, dict):
        fail("settings.json root must be an object")
        return 1

    ok("settings.json parsed")
    exit_code = 0

    for logical_key in CANONICAL_OR_LEGACY_KEYS:
        actual_key, value = _get(data, logical_key)
        if actual_key is None:
            fail(f"{logical_key} is missing")
            exit_code = 1
        else:
            ok(f"{actual_key} exists")

    _, opacity = _get(data, "opacity")
    if isinstance(opacity, (int, float)) and 0.7 <= float(opacity) <= 1.0:
        ok(f"opacity = {opacity}")
    else:
        fail("opacity must be between 0.7 and 1.0")
        exit_code = 1

    _, interval = _get(data, "auto_comment_interval_ms")
    if isinstance(interval, int) and interval >= 30000:
        ok(f"auto_comment_interval_ms = {interval}")
    else:
        fail("auto_comment_interval_ms/proactive_interval_ms must be >= 30000")
        exit_code = 1

    _, pet_size = _get(data, "pet_size")
    if pet_size in {"small", "medium", "large"}:
        ok(f"pet_size = {pet_size}")
    else:
        fail("pet_size must be small, medium, or large")
        exit_code = 1

    for logical_key in (
        "fallback_only",
        "behavior_engine_enabled",
        "personality_growth_enabled",
        "memory_enabled",
        "weekly_report_llm_enabled",
        "rebirth_enabled",
        "decay_reminder_enabled",
        "memory_archive_enabled",
        "memory_recovery_tasks_enabled",
        "animations_enabled",
        "interaction_effects_enabled",
        "idle_animation_enabled",
        "always_on_top",
        "auto_comment_enabled",
    ):
        actual_key, value = _get(data, logical_key)
        if isinstance(value, bool):
            ok(f"{actual_key} = {str(value).lower()}")
        else:
            fail(f"{logical_key} must be bool")
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
