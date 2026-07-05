from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import BASE_DIR
from logger import get_app_logger, get_error_logger
import app_paths


SETTINGS_PATH = app_paths.get_settings_path()
PROACTIVE_INTERVAL_OPTIONS = (30000, 60000, 300000, 600000)
PET_SIZE_OPTIONS = ("small", "medium", "large")
PERSONALITY_OPTIONS = ("normal", "chuunibyou", "tsundere", "cold", "crazy")

DEFAULT_SETTINGS: dict[str, Any] = {
    "pet_name": "乱码兽",
    "enable_proactive_comment": True,
    "proactive_interval_ms": 300000,
    "always_on_top": True,
    "opacity": 1.0,
    "pet_size": "medium",
    "fallback_only": False,
    "enable_behavior_engine": True,
    "personality_growth_enabled": True,
    "memory_enabled": True,
    "weekly_report_llm_enabled": True,
    "default_personality": "normal",
    "rebirth_enabled": True,
    "decay_reminder_enabled": True,
    "memory_archive_enabled": True,
    "memory_recovery_tasks_enabled": True,
    "skin_id": "default",
    "animations_enabled": True,
    "interaction_effects_enabled": True,
    "idle_animation_enabled": True,
    "first_run_completed": False,
    "setup_mode": "fallback_only",
}


def _coerce_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return default


def _normalize_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
    settings = DEFAULT_SETTINGS.copy()
    if isinstance(raw, dict):
        settings.update(raw)

    pet_name = str(settings.get("pet_name") or DEFAULT_SETTINGS["pet_name"]).strip()
    if "\ufffd" in pet_name:
        pet_name = DEFAULT_SETTINGS["pet_name"]
    settings["pet_name"] = pet_name or DEFAULT_SETTINGS["pet_name"]
    settings["enable_proactive_comment"] = _coerce_bool(
        settings.get("enable_proactive_comment"),
        bool(DEFAULT_SETTINGS["enable_proactive_comment"]),
    )
    settings["always_on_top"] = _coerce_bool(
        settings.get("always_on_top"),
        bool(DEFAULT_SETTINGS["always_on_top"]),
    )
    settings["fallback_only"] = _coerce_bool(
        settings.get("fallback_only"),
        bool(DEFAULT_SETTINGS["fallback_only"]),
    )
    settings["enable_behavior_engine"] = _coerce_bool(
        settings.get("enable_behavior_engine"),
        bool(DEFAULT_SETTINGS["enable_behavior_engine"]),
    )
    settings["personality_growth_enabled"] = _coerce_bool(
        settings.get("personality_growth_enabled"),
        bool(DEFAULT_SETTINGS["personality_growth_enabled"]),
    )
    settings["memory_enabled"] = _coerce_bool(
        settings.get("memory_enabled"),
        bool(DEFAULT_SETTINGS["memory_enabled"]),
    )
    settings["weekly_report_llm_enabled"] = _coerce_bool(
        settings.get("weekly_report_llm_enabled"),
        bool(DEFAULT_SETTINGS["weekly_report_llm_enabled"]),
    )
    settings["rebirth_enabled"] = _coerce_bool(
        settings.get("rebirth_enabled"),
        bool(DEFAULT_SETTINGS["rebirth_enabled"]),
    )
    settings["decay_reminder_enabled"] = _coerce_bool(
        settings.get("decay_reminder_enabled"),
        bool(DEFAULT_SETTINGS["decay_reminder_enabled"]),
    )
    settings["memory_archive_enabled"] = _coerce_bool(
        settings.get("memory_archive_enabled"),
        bool(DEFAULT_SETTINGS["memory_archive_enabled"]),
    )
    settings["memory_recovery_tasks_enabled"] = _coerce_bool(
        settings.get("memory_recovery_tasks_enabled"),
        bool(DEFAULT_SETTINGS["memory_recovery_tasks_enabled"]),
    )
    settings["animations_enabled"] = _coerce_bool(
        settings.get("animations_enabled"),
        bool(DEFAULT_SETTINGS["animations_enabled"]),
    )
    settings["interaction_effects_enabled"] = _coerce_bool(
        settings.get("interaction_effects_enabled"),
        bool(DEFAULT_SETTINGS["interaction_effects_enabled"]),
    )
    settings["idle_animation_enabled"] = _coerce_bool(
        settings.get("idle_animation_enabled"),
        bool(DEFAULT_SETTINGS["idle_animation_enabled"]),
    )
    # skin_id is a string, not bool; always allow a valid-looking value
    raw_skin = str(settings.get("skin_id") or DEFAULT_SETTINGS["skin_id"])
    settings["skin_id"] = raw_skin.strip() or DEFAULT_SETTINGS["skin_id"]

    try:
        interval = int(settings.get("proactive_interval_ms", 300000))
    except (TypeError, ValueError):
        interval = 300000
    if interval not in PROACTIVE_INTERVAL_OPTIONS:
        interval = 300000
    settings["proactive_interval_ms"] = interval

    try:
        opacity = float(settings.get("opacity", 1.0))
    except (TypeError, ValueError):
        opacity = 1.0
    settings["opacity"] = max(0.7, min(1.0, opacity))

    pet_size = str(settings.get("pet_size") or "medium")
    settings["pet_size"] = pet_size if pet_size in PET_SIZE_OPTIONS else "medium"

    personality = str(settings.get("default_personality") or "normal")
    settings["default_personality"] = (
        personality if personality in PERSONALITY_OPTIONS else "normal"
    )
    return settings


def _backup_corrupt_settings() -> None:
    if not SETTINGS_PATH.exists():
        return
    backup_path = SETTINGS_PATH.with_suffix(".corrupt.json")
    index = 1
    while backup_path.exists():
        backup_path = SETTINGS_PATH.with_name(f"{SETTINGS_PATH.stem}.corrupt.{index}.json")
        index += 1
    try:
        SETTINGS_PATH.rename(backup_path)
        print(f"[settings_store] Corrupt settings backed up to: {backup_path}")
        get_app_logger().warning(f"corrupt settings backed up to {backup_path.name}")
    except OSError as exc:
        print(f"[settings_store] Could not back up corrupt settings: {type(exc).__name__}: {exc}")
        get_error_logger().error(f"could not back up corrupt settings: {type(exc).__name__}: {exc}")


def load_settings() -> dict[str, Any]:
    if not SETTINGS_PATH.exists():
        settings = _normalize_settings({})
        save_settings(settings)
        get_app_logger().info("settings created from defaults")
        return settings
    try:
        raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        _backup_corrupt_settings()
        settings = _normalize_settings({})
        save_settings(settings)
        get_app_logger().warning("settings rebuilt after JSON decode error")
        return settings
    except OSError as exc:
        print(f"[settings_store] Could not read settings: {type(exc).__name__}: {exc}")
        get_error_logger().error(f"could not read settings: {type(exc).__name__}: {exc}")
        return _normalize_settings({})

    settings = _normalize_settings(raw)
    if settings != raw:
        save_settings(settings)
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    normalized = _normalize_settings(settings)
    try:
        SETTINGS_PATH.write_text(
            json.dumps(normalized, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        get_app_logger().info("settings saved")
    except OSError as exc:
        get_error_logger().error(f"could not save settings: {type(exc).__name__}: {exc}")
        raise


def get_setting(key: str, default: Any = None) -> Any:
    settings = load_settings()
    if default is None:
        default = DEFAULT_SETTINGS.get(key)
    return settings.get(key, default)


def set_setting(key: str, value: Any) -> dict[str, Any]:
    settings = load_settings()
    settings[key] = value
    save_settings(settings)
    return load_settings()


def update_settings(values: dict[str, Any]) -> dict[str, Any]:
    settings = load_settings()
    settings.update(values)
    save_settings(settings)
    return load_settings()


def save_window_position(x: int, y: int) -> None:
    settings = load_settings()
    settings["window_position"] = {"x": int(x), "y": int(y)}
    save_settings(settings)


def load_window_position() -> tuple[int, int] | None:
    position = load_settings().get("window_position")
    if not isinstance(position, dict):
        return None
    try:
        return int(position["x"]), int(position["y"])
    except (KeyError, TypeError, ValueError):
        return None
