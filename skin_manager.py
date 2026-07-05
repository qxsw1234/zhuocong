from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import BASE_DIR
import app_paths
from logger import get_app_logger, get_error_logger


SKINS_DIR = app_paths.get_skins_dir()
DEFAULT_SKIN_ID = "default"

FALLBACK_EMOJI: dict[str, str] = {
    "idle": "\U0001f47e",
    "happy": "\U0001f608",
    "angry": "\U0001f4a2",
    "sleep": "\U0001f634",
    "cold": "\U0001f9ca",
    "crazy": "\U0001f92f",
    "fading": "\U0001f32b\ufe0f",
    "reborn": "\u2728",
    "hungry": "\U0001f631",
}


class SkinManager:
    """Manage lightweight pet skins with emoji fallback."""

    def __init__(self, skin_id: str = DEFAULT_SKIN_ID) -> None:
        self._logger = get_app_logger()
        self._error_logger = get_error_logger()
        self._skin_id = skin_id
        self._manifest: dict[str, Any] = {}
        self._states: dict[str, str] = {}
        self._skin_type: str = "emoji"
        self._loaded = False
        self._load_manifest(skin_id)

    @property
    def skin_id(self) -> str:
        return self._skin_id

    @property
    def skin_type(self) -> str:
        return self._skin_type

    @property
    def skin_name(self) -> str:
        return str(self._manifest.get("name", self._skin_id))

    def _load_manifest(self, skin_id: str) -> None:
        manifest_path = SKINS_DIR / skin_id / "manifest.json"
        if not manifest_path.exists():
            self._logger.info(f"skin manifest not found: {manifest_path}, using emoji fallback")
            self._setup_emoji_fallback()
            return
        try:
            raw = manifest_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            states = data.get("states", {})
            if not isinstance(states, dict):
                raise ValueError("states must be a dict")
            self._manifest = data
            self._skin_type = str(data.get("type", "emoji"))
            self._states = {k: str(v) for k, v in states.items()}
            self._logger.info(f"skin loaded: {skin_id} ({self._skin_type})")
        except Exception as exc:
            self._error_logger.error(f"failed to load skin {skin_id}: {type(exc).__name__}: {exc}")
            self._setup_emoji_fallback()

    def _setup_emoji_fallback(self) -> None:
        self._skin_type = "emoji"
        self._states = dict(FALLBACK_EMOJI)
        self._manifest = {
            "skin_id": DEFAULT_SKIN_ID,
            "name": "默认乱码兽 (fallback)",
            "type": "emoji",
            "states": dict(FALLBACK_EMOJI),
        }

    def get_emoji(self, state: str) -> str:
        try:
            return self._states.get(state, self._states.get("idle", "\U0001f47e"))
        except Exception:
            return "\U0001f47e"

    def reload(self, skin_id: str | None = None) -> None:
        if skin_id:
            self._skin_id = skin_id
        self._manifest = {}
        self._states = {}
        self._loaded = False
        self._load_manifest(self._skin_id)

    def list_available_skins(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        if not SKINS_DIR.exists():
            results.append({"skin_id": DEFAULT_SKIN_ID, "name": "默认乱码兽", "type": "emoji"})
            return results
        for entry in sorted(SKINS_DIR.iterdir()):
            if not entry.is_dir():
                continue
            manifest_path = entry / "manifest.json"
            if not manifest_path.exists():
                continue
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
                results.append({
                    "skin_id": str(data.get("skin_id", entry.name)),
                    "name": str(data.get("name", entry.name)),
                    "type": str(data.get("type", "emoji")),
                })
            except Exception:
                continue
        if not any(s["skin_id"] == DEFAULT_SKIN_ID for s in results):
            results.insert(0, {"skin_id": DEFAULT_SKIN_ID, "name": "默认乱码兽", "type": "emoji"})
        return results


def resolve_skin_emoji(skin_manager: SkinManager, state: str,
                       pet_state: dict, lifecycle_stage: str | None = None) -> str:
    if lifecycle_stage in ("fading", "decaying", "archived", "reborn"):
        if lifecycle_stage == "reborn":
            return skin_manager.get_emoji("reborn")
        if lifecycle_stage in ("fading", "decaying"):
            return skin_manager.get_emoji("fading")
    if pet_state.get("personality") in ("sleep",) or state == "sleep":
        return skin_manager.get_emoji("sleep")
    if int(pet_state.get("madness", 0)) >= 80:
        return skin_manager.get_emoji("crazy")
    if int(pet_state.get("mood", 50)) >= 75:
        return skin_manager.get_emoji("happy")
    if int(pet_state.get("mood", 50)) <= 25:
        return skin_manager.get_emoji("cold")
    if int(pet_state.get("hunger", 0)) >= 80:
        return skin_manager.get_emoji("hungry")
    if pet_state.get("personality") == "cold":
        return skin_manager.get_emoji("cold")
    if pet_state.get("personality") == "crazy":
        return skin_manager.get_emoji("crazy")
    return skin_manager.get_emoji(state or "idle")
