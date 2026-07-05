import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:
    def load_dotenv(*args, **kwargs) -> bool:
        return False


import app_paths

BASE_DIR = app_paths.get_project_root()
load_dotenv(app_paths.get_resource_dir() / ".env")


def _get_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if not raw_value:
        return default
    try:
        return int(raw_value)
    except ValueError:
        return default


def _resolve_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return BASE_DIR / path


DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
PET_NAME = os.getenv("PET_NAME", "乱码兽").strip()
AUTO_COMMENT_INTERVAL_MS = _get_int("AUTO_COMMENT_INTERVAL_MS", 300000)
DATABASE_PATH = _resolve_path(os.getenv("DATABASE_PATH", str(app_paths.get_database_path())))
