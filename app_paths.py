from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    """Detect if running from a PyInstaller bundle."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def _get_bundle_dir() -> Path:
    """Return the PyInstaller temporary bundle directory (_MEIPASS)."""
    return Path(sys._MEIPASS)  # noqa: SLF001 - PyInstaller internal, required for bundled paths


def get_project_root() -> Path:
    """Return the project or application root directory.

    Source mode: directory containing config.py (project root).
    Exe mode: directory containing the .exe.
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    # Source mode: __file__ is app_paths.py inside the project root
    return Path(__file__).resolve().parent


def get_resource_dir() -> Path:
    """Return the directory containing bundled resource files (assets/ etc.).

    Source mode: project root (same as get_project_root()).
    Exe mode: PyInstaller _MEIPASS directory.
    """
    if is_frozen():
        return _get_bundle_dir()
    return get_project_root()


def get_data_dir() -> Path:
    """Return the user data directory (data/).

    Source mode: project_root / data.
    Exe mode: app_root / data (next to the exe, never inside _MEIPASS).
    """
    return get_project_root() / "data"


def get_logs_dir() -> Path:
    """Return the log directory (logs/).

    Source mode: project_root / logs.
    Exe mode: app_root / logs (next to the exe, never inside _MEIPASS).
    """
    return get_project_root() / "logs"


def get_settings_path() -> Path:
    """Return the settings.json path.

    Source mode: project_root / data / settings.json.
    Exe mode: app_root / data / settings.json.
    """
    return get_data_dir() / "settings.json"


def get_database_path() -> Path:
    """Return the default database path.

    Source mode: project_root / data / pet.db.
    Exe mode: app_root / data / pet.db.
    """
    return get_data_dir() / "pet.db"


def get_assets_dir() -> Path:
    """Return the assets directory.

    Source mode: project_root / assets.
    Exe mode: _MEIPASS / assets (bundled inside the exe package).
    """
    return get_resource_dir() / "assets"


def get_skins_dir() -> Path:
    """Return the skins directory.

    Source mode: project_root / assets / skins.
    Exe mode: _MEIPASS / assets / skins.
    """
    return get_assets_dir() / "skins"


def get_docs_dir() -> Path:
    """Return the docs directory.

    Source mode: project_root / docs.
    Exe mode: _MEIPASS / docs.
    """
    return get_resource_dir() / "docs"


def ensure_data_dirs() -> None:
    """Create data/ and logs/ directories if they don't exist."""
    get_data_dir().mkdir(parents=True, exist_ok=True)
    get_logs_dir().mkdir(parents=True, exist_ok=True)
