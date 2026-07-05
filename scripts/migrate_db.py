r"""Manual database migration entry point for DesktopPetAI.

Opening MemoryDB(DATABASE_PATH) automatically runs the lightweight, idempotent
migration system. This script makes that explicit and reports the resulting
schema version. It never drops tables or deletes user data.

Usage:
    .\.venv\Scripts\python.exe .\scripts\migrate_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    from achievement_manager import AchievementManager
    from config import DATABASE_PATH
    from logger import log_app, log_error
    from memory_db import SCHEMA_VERSION, MemoryDB
    from personality_manager import PersonalityManager

    print(f"database path: {DATABASE_PATH}")
    try:
        db = MemoryDB(DATABASE_PATH)  # constructing auto-runs migrations
        # Sync static achievement definitions (idempotent) so the achievements
        # table is populated after migration.
        AchievementManager(db).sync_definitions()
        PersonalityManager(db).ensure_profile()
        from title_manager import TitleManager
        TitleManager(db).sync_title_definitions()
        version = db.get_schema_version()
    except Exception as exc:  # noqa: BLE001 - surface any migration failure clearly
        log_error(f"manual migration failed: {type(exc).__name__}: {exc}")
        print(f"[FAIL] database migration failed: {type(exc).__name__}: {exc}")
        return 1

    if version != SCHEMA_VERSION:
        print(
            f"[FAIL] schema version is {version}, expected {SCHEMA_VERSION}"
        )
        return 1

    log_app(f"manual migration completed: schema version {version}")
    print(f"[OK] database migrated to schema version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
