import json
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

from logger import get_app_logger, get_error_logger


# Schema versioning.
#   0 = V0.3.x original schema (no schema_version table, no behavior_events.event_type)
#   1 = V0.4 (schema_version table + behavior_events.event_type + metadata_json)
#   2 = V0.5 (achievements + achievement_progress tables)
#   3 = V0.6 (personality_profile + personality_events tables)
#   4 = V0.7 (long_term_memories pinned/archived columns)
#   5 = V0.8 (reports + user_titles + title_history tables)
#   6 = V0.9 (pet_lives + memory_fragments + rebirth_tasks + rebirth_events tables)
SCHEMA_VERSION = 6

# behavior_events event_type values (kept as constants for reuse).
# Rebirth / personality-growth types are reserved names only; not implemented yet.
BEHAVIOR_EVENT_TYPES = (
    "api_success",
    "api_failed",
    "user_interaction",
    "action_played",
    "state_changed",
    "diary_generated",
    "memory_generated",
    "settings_changed",
    "app_started",
    "app_exited",
    "achievement_unlocked",
    "legacy",
    "memory_generated",
    "memory_deleted",
    "memory_pinned",
    "memory_archived",
    "report_generated",
    "title_unlocked",
)

PERSONALITY_TRAIT_COLUMNS = (
    "sarcasm",
    "chuunibyou",
    "clinginess",
    "coldness",
    "kindness",
    "chaos",
)


def _max_day_gap(days: list[str]) -> int:
    """Largest gap in days between consecutive distinct YYYY-MM-DD strings."""
    parsed: list[date] = []
    for day in days:
        try:
            parsed.append(date.fromisoformat(day))
        except ValueError:
            continue
    if len(parsed) < 2:
        return 0
    parsed.sort()
    return max((parsed[i] - parsed[i - 1]).days for i in range(1, len(parsed)))


class MemoryDB:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(self.db_path)
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"database open failed: path={self.db_path.name}, type={type(exc).__name__}, error={exc}"
            )
            raise
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS pet_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    hunger INTEGER NOT NULL,
                    mood INTEGER NOT NULL,
                    affection INTEGER NOT NULL,
                    madness INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._ensure_pet_state_columns(conn)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS activity_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    active_app TEXT NOT NULL,
                    app_category TEXT NOT NULL,
                    sanitized_title TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS diaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    diary_date TEXT NOT NULL UNIQUE,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS diary_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    content TEXT NOT NULL,
                    mood INTEGER NOT NULL,
                    intimacy INTEGER NOT NULL,
                    madness INTEGER NOT NULL,
                    personality TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS proactive_comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    app_category TEXT NOT NULL,
                    personality TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS interaction_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    interaction_type TEXT NOT NULL,
                    state_delta TEXT NOT NULL,
                    state_snapshot TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS behavior_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action_name TEXT NOT NULL,
                    speech_category TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    state_delta TEXT NOT NULL,
                    state_snapshot TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS long_term_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    memory_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    importance INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._run_migrations(conn)

    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        """Lightweight, idempotent schema migration runner.

        Migrations never drop tables or delete user data. Running twice is safe.
        """
        # 001: ensure schema_version table exists (a DB without it is legacy/fresh).
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_version (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                version INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        row = conn.execute("SELECT version FROM schema_version WHERE id = 1").fetchone()
        current = int(row["version"]) if row is not None else 0
        if row is None:
            self._set_schema_version(conn, 0)

        target = SCHEMA_VERSION
        if current >= target:
            return

        try:
            if current < 1:
                self._migration_002_behavior_event_type(conn)
                current = 1
            if current < 2:
                self._migration_003_achievements(conn)
                current = 2
            if current < 3:
                self._migration_004_personality(conn)
                current = 3
            if current < 4:
                self._migration_005_long_term_memories_v4(conn)
                current = 4
            if current < 5:
                self._migration_006_reports_and_titles_v5(conn)
                current = 5
            if current < 6:
                self._migration_007_rebirth_v6(conn)
                current = 6
            self._set_schema_version(conn, current)
            get_app_logger().info(f"database migrated to schema version {current}")
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"database migration failed: type={type(exc).__name__}, error={exc}"
            )
            raise

    def _set_schema_version(self, conn: sqlite3.Connection, version: int) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            """
            INSERT INTO schema_version (id, version, updated_at)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                version = excluded.version,
                updated_at = excluded.updated_at
            """,
            (int(version), now),
        )

    def _migration_007_rebirth_v6(self, conn: sqlite3.Connection) -> None:
        """Create V0.9 rebirth tables. Idempotent; never drops data."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pet_lives (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                life_id TEXT NOT NULL UNIQUE,
                generation INTEGER NOT NULL,
                pet_name TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                archived_at TEXT,
                archived_reason TEXT,
                personality_seed_preview TEXT,
                metadata_json TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_fragments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fragment_id TEXT NOT NULL UNIQUE,
                life_id TEXT NOT NULL,
                original_memory_id INTEGER,
                title TEXT NOT NULL,
                content_summary TEXT NOT NULL,
                unlock_status TEXT NOT NULL DEFAULT 'locked',
                unlock_task_id TEXT,
                created_at TEXT NOT NULL,
                unlocked_at TEXT,
                metadata_json TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rebirth_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL UNIQUE,
                life_id TEXT NOT NULL,
                task_type TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                requirement_json TEXT,
                status TEXT NOT NULL DEFAULT 'active',
                progress INTEGER NOT NULL DEFAULT 0,
                target INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                metadata_json TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rebirth_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                life_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                stage_from TEXT,
                stage_to TEXT,
                reason TEXT,
                created_at TEXT NOT NULL,
                metadata_json TEXT
            )
            """
        )
        # Add life_id and archive_reason columns to long_term_memories if not present
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(long_term_memories)").fetchall()
        }
        if "life_id" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN life_id TEXT")
        if "archive_reason" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN archive_reason TEXT")

    def _migration_002_behavior_event_type(self, conn: sqlite3.Connection) -> None:
        """Add behavior_events.event_type and metadata_json; backfill old rows."""
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(behavior_events)").fetchall()
        }
        if "event_type" not in columns:
            conn.execute("ALTER TABLE behavior_events ADD COLUMN event_type TEXT")
        if "metadata_json" not in columns:
            conn.execute("ALTER TABLE behavior_events ADD COLUMN metadata_json TEXT")

        # Backfill event_type for legacy rows, inferring from speech_category.
        # Idempotent: only touches rows where event_type is still NULL/empty.
        conn.execute(
            """
            UPDATE behavior_events
            SET event_type = CASE
                WHEN speech_category = 'api_error' THEN 'api_failed'
                WHEN speech_category = 'user_interaction' THEN 'user_interaction'
                WHEN speech_category = 'action_played' THEN 'action_played'
                ELSE 'legacy'
            END
            WHERE event_type IS NULL OR event_type = ''
            """
        )
        conn.execute(
            "UPDATE behavior_events SET metadata_json = '{}' "
            "WHERE metadata_json IS NULL OR metadata_json = ''"
        )

    def _migration_003_achievements(self, conn: sqlite3.Connection) -> None:
        """Create V0.5 achievement tables. Idempotent; never drops data."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS achievements (
                achievement_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                condition_text TEXT NOT NULL,
                category TEXT NOT NULL,
                is_hidden INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )

    def _migration_004_personality(self, conn: sqlite3.Connection) -> None:
        """Create V0.6 personality tables. Idempotent; never drops data."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS personality_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                personality_seed TEXT NOT NULL,
                favorite_app_category TEXT,
                hated_app_category TEXT,
                speech_style TEXT NOT NULL,
                secret_trait TEXT,
                sarcasm INTEGER NOT NULL DEFAULT 30,
                chuunibyou INTEGER NOT NULL DEFAULT 30,
                clinginess INTEGER NOT NULL DEFAULT 30,
                coldness INTEGER NOT NULL DEFAULT 30,
                kindness INTEGER NOT NULL DEFAULT 30,
                chaos INTEGER NOT NULL DEFAULT 30,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS personality_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                reason TEXT,
                delta_json TEXT,
                snapshot_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS achievement_progress (
                achievement_id TEXT PRIMARY KEY,
                current_value INTEGER NOT NULL DEFAULT 0,
                target_value INTEGER NOT NULL DEFAULT 1,
                unlocked INTEGER NOT NULL DEFAULT 0,
                unlocked_at TEXT,
                metadata_json TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (achievement_id) REFERENCES achievements(achievement_id)
            )
            """
        )

    def _migration_005_long_term_memories_v4(self, conn: sqlite3.Connection) -> None:
        """Add V0.7 columns to long_term_memories. Idempotent; never drops data."""
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(long_term_memories)").fetchall()
        }
        if "pinned" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
        if "archived" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN archived INTEGER NOT NULL DEFAULT 0")
        if "source_type" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN source_type TEXT")
        if "source_id" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN source_id TEXT")
        if "metadata_json" not in columns:
            conn.execute("ALTER TABLE long_term_memories ADD COLUMN metadata_json TEXT")
        # Backfill: ensure pinned, archived have defaults for old rows
        conn.execute("UPDATE long_term_memories SET pinned = 0 WHERE pinned IS NULL")
        conn.execute("UPDATE long_term_memories SET archived = 0 WHERE archived IS NULL")
        conn.execute("UPDATE long_term_memories SET importance = 50 WHERE importance IS NULL")
        # Populate source_type from source for old rows where source_type IS NULL
        conn.execute("UPDATE long_term_memories SET source_type = source WHERE source_type IS NULL AND source IS NOT NULL AND source != ''")

    def _migration_006_reports_and_titles_v5(self, conn: sqlite3.Connection) -> None:
        """Create V0.8 reports, user_titles, and title_history tables. Idempotent."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_type TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                title TEXT NOT NULL,
                content_markdown TEXT NOT NULL,
                summary TEXT,
                title_id TEXT,
                metadata_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_titles (
                title_id TEXT PRIMARY KEY,
                title_name TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                is_hidden INTEGER NOT NULL DEFAULT 0,
                unlocked INTEGER NOT NULL DEFAULT 0,
                unlocked_at TEXT,
                current_level INTEGER NOT NULL DEFAULT 1,
                metadata_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS title_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title_id TEXT NOT NULL,
                reason TEXT,
                source_report_id INTEGER,
                metadata_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )

    # ------------------------------------------------------------------
    # V0.9 rebirth CRUD helpers
    # ------------------------------------------------------------------
    def save_pet_life(self, life_id: str, generation: int, pet_name: str,
                      status: str, created_at: str, archived_at: str = None,
                      archived_reason: str = None,
                      personality_seed_preview: str = None,
                      metadata_json: str = None) -> bool:
        try:
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO pet_lives
                    (life_id, generation, pet_name, status,
                     created_at, archived_at, archived_reason,
                     personality_seed_preview, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (life_id, generation, pet_name, status,
                     created_at, archived_at, archived_reason,
                     personality_seed_preview, metadata_json),
                )
                return True
        except sqlite3.Error as exc:
            get_error_logger().error(f"save_pet_life failed: {type(exc).__name__}: {exc}")
            return False

    def update_pet_life_status(self, life_id: str, status: str,
                               archived_at: str = None,
                               archived_reason: str = None) -> bool:
        try:
            with self._connect() as conn:
                conn.execute(
                    """UPDATE pet_lives SET status = ?,
                        archived_at = COALESCE(?, archived_at),
                        archived_reason = COALESCE(?, archived_reason)
                    WHERE life_id = ?""",
                    (status, archived_at, archived_reason, life_id),
                )
                return True
        except sqlite3.Error as exc:
            get_error_logger().error(f"update_pet_life_status failed: {type(exc).__name__}: {exc}")
            return False

    def get_pet_life(self, life_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pet_lives WHERE life_id = ?", (life_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_current_life(self) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pet_lives WHERE status NOT IN ('archived') ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    def list_pet_lives(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM pet_lives ORDER BY generation ASC"
            ).fetchall()
            return [dict(row) for row in rows]

    def save_memory_fragment(self, fragment_id: str, life_id: str,
                             original_memory_id: int = None,
                             title: str = "", content_summary: str = "",
                             unlock_status: str = "locked",
                             unlock_task_id: str = None,
                             created_at: str = None,
                             metadata_json: str = None) -> bool:
        try:
            now = created_at or datetime.now().isoformat(timespec="seconds")
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO memory_fragments
                    (fragment_id, life_id, original_memory_id,
                     title, content_summary, unlock_status,
                     unlock_task_id, created_at, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (fragment_id, life_id, original_memory_id,
                     title, content_summary, unlock_status,
                     unlock_task_id, now, metadata_json or "{}"),
                )
                return True
        except sqlite3.Error as exc:
            get_error_logger().error(f"save_memory_fragment failed: {type(exc).__name__}: {exc}")
            return False

    def list_memory_fragments(self, life_id: str = None) -> list[dict]:
        with self._connect() as conn:
            if life_id:
                rows = conn.execute(
                    "SELECT * FROM memory_fragments WHERE life_id = ? ORDER BY created_at DESC",
                    (life_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memory_fragments ORDER BY created_at DESC"
                ).fetchall()
            return [dict(row) for row in rows]

    def unlock_memory_fragment(self, fragment_id: str) -> bool:
        try:
            now = datetime.now().isoformat(timespec="seconds")
            with self._connect() as conn:
                c = conn.execute(
                    """UPDATE memory_fragments
                    SET unlock_status = 'unlocked', unlocked_at = ?
                    WHERE fragment_id = ? AND unlock_status = 'locked'""",
                    (now, fragment_id),
                )
                return c.rowcount > 0
        except sqlite3.Error as exc:
            get_error_logger().error(f"unlock_memory_fragment failed: {type(exc).__name__}: {exc}")
            return False

    def save_rebirth_task(self, task_id: str, life_id: str, task_type: str,
                          title: str, description: str,
                          requirement_json: str = None, status: str = "active",
                          progress: int = 0, target: int = 1,
                          created_at: str = None,
                          metadata_json: str = None) -> bool:
        try:
            now = created_at or datetime.now().isoformat(timespec="seconds")
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO rebirth_tasks
                    (task_id, life_id, task_type, title, description,
                     requirement_json, status, progress, target,
                     created_at, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (task_id, life_id, task_type, title, description,
                     requirement_json, status, progress, target,
                     now, metadata_json or "{}"),
                )
                return True
        except sqlite3.Error as exc:
            get_error_logger().error(f"save_rebirth_task failed: {type(exc).__name__}: {exc}")
            return False

    def complete_rebirth_task(self, task_id: str) -> bool:
        try:
            now = datetime.now().isoformat(timespec="seconds")
            with self._connect() as conn:
                c = conn.execute(
                    """UPDATE rebirth_tasks
                    SET status = 'completed', progress = target, completed_at = ?
                    WHERE task_id = ? AND status = 'active'""",
                    (now, task_id),
                )
                return c.rowcount > 0
        except sqlite3.Error as exc:
            get_error_logger().error(f"complete_rebirth_task failed: {type(exc).__name__}: {exc}")
            return False

    def list_rebirth_tasks(self, life_id: str = None,
                           status: str = None) -> list[dict]:
        with self._connect() as conn:
            if life_id and status:
                rows = conn.execute(
                    "SELECT * FROM rebirth_tasks WHERE life_id = ? AND status = ? ORDER BY created_at ASC",
                    (life_id, status),
                ).fetchall()
            elif life_id:
                rows = conn.execute(
                    "SELECT * FROM rebirth_tasks WHERE life_id = ? ORDER BY created_at ASC",
                    (life_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM rebirth_tasks ORDER BY created_at ASC"
                ).fetchall()
            return [dict(row) for row in rows]

    def save_rebirth_event(self, life_id: str, event_type: str,
                           stage_from: str = None, stage_to: str = None,
                           reason: str = None,
                           metadata_json: str = None) -> bool:
        try:
            now = datetime.now().isoformat(timespec="seconds")
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO rebirth_events
                    (life_id, event_type, stage_from, stage_to,
                     reason, created_at, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (life_id, event_type, stage_from, stage_to,
                     reason, now, metadata_json or "{}"),
                )
                return True
        except sqlite3.Error as exc:
            get_error_logger().error(f"save_rebirth_event failed: {type(exc).__name__}: {exc}")
            return False

    def list_rebirth_events(self, life_id: str = None,
                            limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            if life_id:
                rows = conn.execute(
                    "SELECT * FROM rebirth_events WHERE life_id = ? ORDER BY created_at DESC LIMIT ?",
                    (life_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM rebirth_events ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(row) for row in rows]

    def get_last_interaction_time(self) -> str | None:
        """Most recent user interaction timestamp from all relevant tables."""
        with self._connect() as conn:
            queries = [
                "SELECT MAX(created_at) AS max_ts FROM chat_messages WHERE role='user'",
                "SELECT MAX(created_at) AS max_ts FROM interaction_events",
                "SELECT MAX(date) AS max_ts FROM diary_entries",
                "SELECT MAX(created_at) AS max_ts FROM diaries",
                "SELECT MAX(created_at) AS max_ts FROM behavior_events WHERE event_type='user_interaction'",
            ]
            latest: str | None = None
            for q in queries:
                try:
                    row = conn.execute(q).fetchone()
                    if row and row["max_ts"]:
                        ts = str(row["max_ts"])
                        if latest is None or ts > latest:
                            latest = ts
                except sqlite3.Error:
                    continue
            try:
                row = conn.execute(
                    "SELECT last_interaction_at FROM pet_state WHERE id=1"
                ).fetchone()
                if row and row["last_interaction_at"]:
                    ts = str(row["last_interaction_at"])
                    if latest is None or ts > latest:
                        latest = ts
            except sqlite3.Error:
                pass
            return latest

    def archive_old_memories(self, life_id: str) -> int:
        """Mark all non-archived memories as archived for the given life."""
        try:
            with self._connect() as conn:
                c = conn.execute(
                    """UPDATE long_term_memories
                    SET archived = 1,
                        life_id = COALESCE(life_id, ?),
                        archive_reason = 'life_archived'
                    WHERE archived = 0""",
                    (life_id,),
                )
                return c.rowcount
        except sqlite3.Error as exc:
            get_error_logger().error(f"archive_old_memories failed: {type(exc).__name__}: {exc}")
            return 0
    def get_schema_version(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT version FROM schema_version WHERE id = 1"
            ).fetchone()
        return int(row["version"]) if row is not None else 0

    def _ensure_pet_state_columns(self, conn: sqlite3.Connection) -> None:
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(pet_state)").fetchall()
        }
        migrations = {
            "intimacy": "ALTER TABLE pet_state ADD COLUMN intimacy INTEGER",
            "personality": "ALTER TABLE pet_state ADD COLUMN personality TEXT",
            "last_interaction_at": "ALTER TABLE pet_state ADD COLUMN last_interaction_at TEXT",
            "last_update_at": "ALTER TABLE pet_state ADD COLUMN last_update_at TEXT",
        }
        for column_name, sql in migrations.items():
            if column_name not in columns:
                conn.execute(sql)

    def save_pet_state(self, state: dict[str, int]) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        last_update_at = str(state.get("last_update_at") or now)
        last_interaction_at = str(state.get("last_interaction_at") or last_update_at)
        intimacy = int(state.get("intimacy", state.get("affection", 20)))
        personality = str(state.get("personality", "normal"))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pet_state (
                    id, hunger, mood, affection, madness, updated_at,
                    intimacy, personality, last_interaction_at, last_update_at
                )
                VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    hunger = excluded.hunger,
                    mood = excluded.mood,
                    affection = excluded.affection,
                    madness = excluded.madness,
                    updated_at = excluded.updated_at,
                    intimacy = excluded.intimacy,
                    personality = excluded.personality,
                    last_interaction_at = excluded.last_interaction_at,
                    last_update_at = excluded.last_update_at
                """,
                (
                    state["hunger"],
                    state["mood"],
                    intimacy,
                    state["madness"],
                    last_update_at,
                    intimacy,
                    personality,
                    last_interaction_at,
                    last_update_at,
                ),
            )

    def load_pet_state(self) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT hunger, mood, affection, madness, updated_at,
                       intimacy, personality, last_interaction_at, last_update_at
                FROM pet_state
                WHERE id = 1
                """
            ).fetchone()
        if row is None:
            return None
        intimacy = row["intimacy"]
        if intimacy is None:
            intimacy = row["affection"]
        return {
            "hunger": int(row["hunger"]),
            "mood": int(row["mood"]),
            "intimacy": int(intimacy),
            "madness": int(row["madness"]),
            "personality": row["personality"] or "normal",
            "last_interaction_at": row["last_interaction_at"] or row["updated_at"],
            "last_update_at": row["last_update_at"] or row["updated_at"],
        }

    def get_pet_state_updated_at(self) -> str:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(last_update_at, updated_at) AS last_update_at
                FROM pet_state
                WHERE id = 1
                """
            ).fetchone()
        if row is None:
            return "unknown"
        return str(row["last_update_at"])

    def save_chat_message(self, role: str, content: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (role, content, created_at)
                VALUES (?, ?, ?)
                """,
                (role, content, datetime.now().isoformat(timespec="seconds")),
            )

    def save_activity_event(
        self, active_app: str, app_category: str, sanitized_title: str
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO activity_events
                    (active_app, app_category, sanitized_title, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    active_app or "unknown",
                    app_category or "unknown",
                    sanitized_title or app_category or "unknown",
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def get_recent_events(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT active_app, app_category, sanitized_title, created_at
                FROM activity_events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_today_events(self) -> list[dict[str, Any]]:
        today_prefix = date.today().isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT active_app, app_category, sanitized_title, created_at
                FROM activity_events
                WHERE created_at LIKE ?
                ORDER BY id ASC
                """,
                (f"{today_prefix}%",),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_today_chat_messages(self) -> list[dict[str, Any]]:
        today_prefix = date.today().isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, created_at
                FROM chat_messages
                WHERE created_at LIKE ?
                ORDER BY id ASC
                """,
                (f"{today_prefix}%",),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_recent_chat_messages(self, limit: int = 12) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, created_at
                FROM chat_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def save_proactive_comment(
        self, content: str, app_category: str, personality: str
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO proactive_comments
                    (content, app_category, personality, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    content,
                    app_category or "unknown",
                    personality or "normal",
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def get_recent_proactive_comments(self, limit: int = 8) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT content, app_category, personality, created_at
                FROM proactive_comments
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def save_interaction_event(
        self,
        interaction_type: str,
        state_delta: dict[str, Any],
        state_snapshot: dict[str, Any],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO interaction_events
                    (interaction_type, state_delta, state_snapshot, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    interaction_type,
                    json.dumps(state_delta, ensure_ascii=False),
                    json.dumps(state_snapshot, ensure_ascii=False),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def save_behavior_event(
        self,
        event_type: str,
        action_name: str,
        speech_category: str,
        reason: str,
        state_delta: dict[str, Any],
        state_snapshot: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        event_type = str(event_type or "legacy")
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO behavior_events
                        (event_type, action_name, speech_category, reason,
                         state_delta, state_snapshot, metadata_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event_type,
                        action_name,
                        speech_category,
                        reason,
                        json.dumps(state_delta, ensure_ascii=False),
                        json.dumps(state_snapshot, ensure_ascii=False),
                        json.dumps(metadata or {}, ensure_ascii=False),
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"database write failed: table=behavior_events, type={type(exc).__name__}, error={exc}"
            )
            raise

    # ------------------------------------------------------------------
    # V0.6 personality growth storage
    # ------------------------------------------------------------------
    def get_personality_profile(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT personality_seed, favorite_app_category, hated_app_category,
                       speech_style, secret_trait, sarcasm, chuunibyou,
                       clinginess, coldness, kindness, chaos, created_at, updated_at
                FROM personality_profile
                WHERE id = 1
                """
            ).fetchone()
        return dict(row) if row else None

    def upsert_personality_profile(self, profile: dict[str, Any]) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        created_at = str(profile.get("created_at") or now)
        updated_at = str(profile.get("updated_at") or now)
        values = {
            "personality_seed": str(profile.get("personality_seed") or ""),
            "favorite_app_category": profile.get("favorite_app_category"),
            "hated_app_category": profile.get("hated_app_category"),
            "speech_style": str(profile.get("speech_style") or "sarcastic"),
            "secret_trait": profile.get("secret_trait"),
            "sarcasm": self._clamp_personality_value(profile.get("sarcasm", 30)),
            "chuunibyou": self._clamp_personality_value(profile.get("chuunibyou", 30)),
            "clinginess": self._clamp_personality_value(profile.get("clinginess", 30)),
            "coldness": self._clamp_personality_value(profile.get("coldness", 30)),
            "kindness": self._clamp_personality_value(profile.get("kindness", 30)),
            "chaos": self._clamp_personality_value(profile.get("chaos", 30)),
        }
        if not values["personality_seed"]:
            raise ValueError("personality_seed must not be empty")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO personality_profile (
                    id, personality_seed, favorite_app_category,
                    hated_app_category, speech_style, secret_trait,
                    sarcasm, chuunibyou, clinginess, coldness, kindness,
                    chaos, created_at, updated_at
                )
                VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    favorite_app_category = excluded.favorite_app_category,
                    hated_app_category = excluded.hated_app_category,
                    speech_style = excluded.speech_style,
                    secret_trait = excluded.secret_trait,
                    sarcasm = excluded.sarcasm,
                    chuunibyou = excluded.chuunibyou,
                    clinginess = excluded.clinginess,
                    coldness = excluded.coldness,
                    kindness = excluded.kindness,
                    chaos = excluded.chaos,
                    updated_at = excluded.updated_at
                """,
                (
                    values["personality_seed"],
                    values["favorite_app_category"],
                    values["hated_app_category"],
                    values["speech_style"],
                    values["secret_trait"],
                    values["sarcasm"],
                    values["chuunibyou"],
                    values["clinginess"],
                    values["coldness"],
                    values["kindness"],
                    values["chaos"],
                    created_at,
                    updated_at,
                ),
            )

    def record_personality_event(
        self,
        event_type: str,
        reason: str,
        delta: dict[str, int],
        snapshot: dict[str, Any],
    ) -> None:
        safe_delta = {
            str(key): int(value)
            for key, value in delta.items()
            if isinstance(value, int) and key in PERSONALITY_TRAIT_COLUMNS
        }
        safe_snapshot = {
            str(key): self._clamp_personality_value(value)
            for key, value in snapshot.items()
            if key in PERSONALITY_TRAIT_COLUMNS
        }
        safe_reason = " ".join(str(reason).split())[:120]
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO personality_events
                    (event_type, reason, delta_json, snapshot_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(event_type or "unknown")[:64],
                    safe_reason,
                    json.dumps(safe_delta, ensure_ascii=False, sort_keys=True),
                    json.dumps(safe_snapshot, ensure_ascii=False, sort_keys=True),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def count_personality_events_today(self, event_type: str) -> int:
        today_prefix = date.today().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS count FROM personality_events
                WHERE event_type = ? AND created_at LIKE ?
                """,
                (str(event_type), f"{today_prefix}%"),
            ).fetchone()
        return int(row["count"]) if row else 0

    @staticmethod
    def _clamp_personality_value(value: Any) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            number = 30
        return max(0, min(100, number))

    def save_diary(self, diary_date: str, content: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO diaries (diary_date, content, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(diary_date) DO UPDATE SET
                    content = excluded.content,
                    created_at = excluded.created_at
                """,
                (diary_date, content, datetime.now().isoformat(timespec="seconds")),
            )

    def save_diary_entry(self, content: str, state: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO diary_entries
                    (date, content, mood, intimacy, madness, personality, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    date.today().isoformat(),
                    content,
                    int(state.get("mood", 0)),
                    int(state.get("intimacy", state.get("affection", 0))),
                    int(state.get("madness", 0)),
                    str(state.get("personality", "normal")),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def get_diary_entries(
        self,
        limit: int = 50,
        diary_date: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if diary_date:
                rows = conn.execute(
                    """
                    SELECT id, date, content, mood, intimacy, madness, personality, created_at
                    FROM diary_entries
                    WHERE date = ?
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                    """,
                    (diary_date, limit),
                ).fetchall()
                return [dict(row) for row in rows]
            rows = conn.execute(
                """
                SELECT id, date, content, mood, intimacy, madness, personality, created_at
                FROM diary_entries
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_diary_entry(self, entry_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM diary_entries WHERE id = ?", (int(entry_id),))

    def export_diary_entries(self, path: Path | str, diary_date: str | None = None) -> None:
        entries = self.get_diary_entries(limit=1000, diary_date=diary_date)
        parts = []
        for entry in entries:
            parts.append(
                "\n".join(
                    [
                        f"{entry.get('created_at', '')}  {entry.get('personality', 'normal')}",
                        (
                            f"mood={entry.get('mood')} intimacy={entry.get('intimacy')} "
                            f"madness={entry.get('madness')}"
                        ),
                        str(entry.get("content", "")),
                    ]
                )
            )
        Path(path).write_text("\n\n---\n\n".join(parts), encoding="utf-8")

    def get_activity_category_counts(
        self,
        event_date: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        day = event_date or date.today().isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT app_category, COUNT(*) AS count
                FROM activity_events
                WHERE created_at LIKE ?
                GROUP BY app_category
                ORDER BY count DESC, app_category ASC
                LIMIT ?
                """,
                (f"{day}%", limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_today_summary(self) -> dict[str, Any]:
        today_prefix = date.today().isoformat()
        with self._connect() as conn:
            chat_count = conn.execute(
                "SELECT COUNT(*) AS count FROM chat_messages WHERE created_at LIKE ? AND role = 'user'",
                (f"{today_prefix}%",),
            ).fetchone()["count"]
            roast_count = conn.execute(
                "SELECT COUNT(*) AS count FROM proactive_comments WHERE created_at LIKE ?",
                (f"{today_prefix}%",),
            ).fetchone()["count"]
            diary_count = conn.execute(
                "SELECT COUNT(*) AS count FROM diary_entries WHERE created_at LIKE ?",
                (f"{today_prefix}%",),
            ).fetchone()["count"]
            interaction_count = conn.execute(
                "SELECT COUNT(*) AS count FROM interaction_events WHERE created_at LIKE ?",
                (f"{today_prefix}%",),
            ).fetchone()["count"]
        category_counts = self.get_activity_category_counts(today_prefix)
        top_category = category_counts[0]["app_category"] if category_counts else "unknown"
        return {
            "date": today_prefix,
            "chat_count": int(chat_count),
            "roast_count": int(roast_count),
            "diary_count": int(diary_count),
            "interaction_count": int(interaction_count),
            "top_activity_category": top_category,
            "activity_category_counts": category_counts,
        }

    def add_long_term_memory(
        self,
        memory_type: str,
        content: str,
        importance: int = 50,
        source: str = "local_rule",
        source_type: str | None = None,
        source_id: str | None = None,
        metadata_json: str | None = None,
    ) -> int | None:
        clean_content = " ".join(str(content).split())[:160]
        if not clean_content:
            return None
        safe_importance = max(0, min(100, int(importance)))
        now = datetime.now().isoformat(timespec="seconds")
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO long_term_memories
                        (memory_type, content, importance, pinned, archived,
                         source_type, source_id, metadata_json, source,
                         created_at, updated_at)
                    VALUES (?, ?, ?, 0, 0, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        memory_type,
                        clean_content,
                        safe_importance,
                        source_type,
                        source_id,
                        metadata_json,
                        source,
                        now,
                        now,
                    ),
                )
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"database write failed: table=long_term_memories, type={type(exc).__name__}, error={exc}"
            )
            return None

    def get_recent_important_memories(self, limit: int = 5) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, memory_type, content, importance, source, created_at, updated_at
                FROM long_term_memories
                ORDER BY importance DESC, updated_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_high_value_memories(self, limit: int = 5) -> list[dict[str, Any]]:
        """Return only a few high-value, non-archived memories for prompt context.

        Ordered by importance then recency. Excludes archived memories.
        This is a read-only helper; it does no vector similarity and never
        returns privacy-sensitive raw text (the stored content is already
        short and sanitized on write).
        """
        limit = max(1, int(limit))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, memory_type, content, importance, pinned, archived,
                       source_type, source_id, metadata_json, source,
                       created_at, updated_at
                FROM long_term_memories
                WHERE archived = 0
                ORDER BY importance DESC, updated_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def dedupe_long_term_memories(self) -> int:
        """Remove simple duplicate long-term memories. Returns rows removed.

        Duplicate rules (no vector similarity):
          - identical content, or
          - content equal after collapsing whitespace, or
          - identical (memory_type, content).
        Keeps the highest-importance / most-recently-updated row of each group.
        Pinned memories are never removed.
        Diaries live in a separate table and are never touched here.
        """
        removed = 0
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, memory_type, content, importance, updated_at, pinned
                FROM long_term_memories
                ORDER BY importance DESC, updated_at DESC, id DESC
                """
            ).fetchall()
            seen: set[str] = set()
            doomed: list[int] = []
            for row in rows:
                if row["pinned"]:
                    continue
                normalized = " ".join(str(row["content"]).split())
                keys = (normalized, f"{row['memory_type']}||{normalized}")
                if any(key in seen for key in keys):
                    doomed.append(int(row["id"]))
                    continue
                for key in keys:
                    seen.add(key)
            if doomed:
                conn.executemany(
                    "DELETE FROM long_term_memories WHERE id = ?",
                    [(mid,) for mid in doomed],
                )
                removed = len(doomed)
        return removed

    def trim_long_term_memories(self, max_count: int = 100) -> int:
        """Keep at most ``max_count`` long-term memories. Returns rows removed.

        Retention priority: higher importance and more recent updates are kept.
        Does not touch diaries. Does not store or expose privacy raw text.
        """
        max_count = max(1, int(max_count))
        removed = 0
        with self._connect() as conn:
            total = int(
                conn.execute(
                    "SELECT COUNT(*) AS count FROM long_term_memories"
                ).fetchone()["count"]
            )
            if total <= max_count:
                return 0
            doomed = conn.execute(
                """
                SELECT id FROM long_term_memories
                ORDER BY importance DESC, updated_at DESC, id DESC
                LIMIT -1 OFFSET ?
                """,
                (max_count,),
            ).fetchall()
            if doomed:
                conn.executemany(
                    "DELETE FROM long_term_memories WHERE id = ?",
                    [(int(row["id"]),) for row in doomed],
                )
                removed = len(doomed)
        return removed

    def maintain_long_term_memories(self, max_count: int = 100) -> dict[str, int]:
        """Convenience maintenance: dedupe then trim. Safe to call repeatedly."""
        deduped = self.dedupe_long_term_memories()
        trimmed = self.trim_long_term_memories(max_count)
        return {"deduped": deduped, "trimmed": trimmed}

    # ------------------------------------------------------------------
    # V0.5 achievements (storage only; evaluation lives in AchievementManager)
    # ------------------------------------------------------------------
    def sync_achievement_definitions(self, definitions: list[dict[str, Any]]) -> None:
        """Upsert achievement definitions and ensure a progress row for each.

        Keeps existing created_at and never resets current_value/unlocked.
        All SQL is parameterized.
        """
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            for item in definitions:
                achievement_id = str(item["achievement_id"])
                conn.execute(
                    """
                    INSERT INTO achievements
                        (achievement_id, title, description, condition_text,
                         category, is_hidden, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(achievement_id) DO UPDATE SET
                        title = excluded.title,
                        description = excluded.description,
                        condition_text = excluded.condition_text,
                        category = excluded.category,
                        is_hidden = excluded.is_hidden
                    """,
                    (
                        achievement_id,
                        str(item["title"]),
                        str(item["description"]),
                        str(item["condition_text"]),
                        str(item["category"]),
                        1 if item.get("is_hidden") else 0,
                        now,
                    ),
                )
                target = int(item.get("target_value", 1))
                conn.execute(
                    """
                    INSERT INTO achievement_progress
                        (achievement_id, current_value, target_value,
                         unlocked, unlocked_at, metadata_json, updated_at)
                    VALUES (?, 0, ?, 0, NULL, '{}', ?)
                    ON CONFLICT(achievement_id) DO UPDATE SET
                        target_value = excluded.target_value,
                        updated_at = excluded.updated_at
                    """,
                    (achievement_id, target, now),
                )

    def get_all_achievements(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT a.achievement_id, a.title, a.description, a.condition_text,
                       a.category, a.is_hidden,
                       COALESCE(p.current_value, 0) AS current_value,
                       COALESCE(p.target_value, 1) AS target_value,
                       COALESCE(p.unlocked, 0) AS unlocked,
                       p.unlocked_at AS unlocked_at
                FROM achievements a
                LEFT JOIN achievement_progress p
                    ON a.achievement_id = p.achievement_id
                ORDER BY a.is_hidden ASC, a.category ASC, a.achievement_id ASC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_achievement_progress(self, achievement_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT achievement_id, current_value, target_value,
                       unlocked, unlocked_at, metadata_json, updated_at
                FROM achievement_progress
                WHERE achievement_id = ?
                """,
                (str(achievement_id),),
            ).fetchone()
        return dict(row) if row else None

    def update_achievement_progress(
        self, achievement_id: str, current_value: int, target_value: int
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE achievement_progress
                SET current_value = ?, target_value = ?, updated_at = ?
                WHERE achievement_id = ?
                """,
                (int(current_value), int(target_value), now, str(achievement_id)),
            )

    def unlock_achievement(
        self, achievement_id: str, metadata: dict[str, Any] | None = None
    ) -> bool:
        """Mark an achievement unlocked. Returns False if already unlocked.

        Deduplicated at the DB level: the UPDATE only affects a still-locked row.
        """
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE achievement_progress
                SET unlocked = 1,
                    unlocked_at = ?,
                    metadata_json = ?,
                    current_value = MAX(current_value, target_value),
                    updated_at = ?
                WHERE achievement_id = ? AND unlocked = 0
                """,
                (
                    now,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    now,
                    str(achievement_id),
                ),
            )
            return cursor.rowcount > 0

    def count_achievements(self) -> dict[str, int]:
        with self._connect() as conn:
            total = int(
                conn.execute("SELECT COUNT(*) AS c FROM achievements").fetchone()["c"]
            )
            hidden = int(
                conn.execute(
                    "SELECT COUNT(*) AS c FROM achievements WHERE is_hidden = 1"
                ).fetchone()["c"]
            )
            unlocked = int(
                conn.execute(
                    "SELECT COUNT(*) AS c FROM achievement_progress WHERE unlocked = 1"
                ).fetchone()["c"]
            )
        return {"total": total, "hidden": hidden, "visible": total - hidden, "unlocked": unlocked}

    def get_achievement_stats(self) -> dict[str, Any]:
        """Collect only aggregated, privacy-safe local counts for evaluators.

        No window titles, chat/browser bodies, or raw private text are read.
        """
        def scalar(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
            row = conn.execute(sql, params).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

        with self._connect() as conn:
            stats: dict[str, Any] = {}
            stats["chat_user_count"] = scalar(
                conn, "SELECT COUNT(*) FROM chat_messages WHERE role = 'user'"
            )
            stats["auto_comment_count"] = scalar(
                conn, "SELECT COUNT(*) FROM proactive_comments"
            )
            stats["diary_count"] = scalar(conn, "SELECT COUNT(*) FROM diary_entries")
            stats["interaction_total"] = scalar(
                conn, "SELECT COUNT(*) FROM interaction_events"
            )
            interaction_rows = conn.execute(
                "SELECT interaction_type, COUNT(*) AS c FROM interaction_events "
                "GROUP BY interaction_type"
            ).fetchall()
            stats["interaction_by_type"] = {
                str(r["interaction_type"]): int(r["c"]) for r in interaction_rows
            }
            stats["memory_count"] = scalar(
                conn, "SELECT COUNT(*) FROM long_term_memories"
            )
            stats["coding_minutes"] = scalar(
                conn,
                "SELECT COUNT(DISTINCT substr(created_at, 1, 16)) FROM activity_events "
                "WHERE app_category IN ('coding', 'document')",
            )
            stats["play_minutes"] = scalar(
                conn,
                "SELECT COUNT(DISTINCT substr(created_at, 1, 16)) FROM activity_events "
                "WHERE app_category IN ('video', 'game')",
            )
            stats["late_night_minutes"] = scalar(
                conn,
                "SELECT COUNT(DISTINCT substr(created_at, 1, 16)) FROM activity_events "
                "WHERE substr(created_at, 12, 2) IN ('00','01','02','03','04','05')",
            )
            stats["api_failed_real"] = scalar(
                conn,
                "SELECT COUNT(*) FROM behavior_events WHERE event_type = 'api_failed' "
                "AND reason NOT LIKE '%fallback_only%' "
                "AND reason NOT LIKE '%missing_api_key%'",
            )
            stats["empty_content_count"] = scalar(
                conn,
                "SELECT COUNT(*) FROM behavior_events WHERE reason LIKE '%empty_content%'",
            )
            stats["timeout_count"] = scalar(
                conn,
                "SELECT COUNT(*) FROM behavior_events WHERE reason LIKE '%timeout%'",
            )
            stats["chaos_count"] = scalar(
                conn,
                "SELECT COUNT(*) FROM behavior_events "
                "WHERE action_name = 'crazy_spin' OR speech_category = 'crazy'",
            )
            stats["fallback_only_count"] = scalar(
                conn,
                "SELECT COUNT(*) FROM behavior_events WHERE reason LIKE '%fallback_only%'",
            )
            day_rows = conn.execute(
                "SELECT DISTINCT substr(created_at, 1, 10) AS day FROM activity_events "
                "WHERE created_at IS NOT NULL AND created_at != '' ORDER BY day ASC"
            ).fetchall()
            days = [str(r["day"]) for r in day_rows if r["day"]]

        stats["distinct_days"] = len(days)
        stats["max_gap_days"] = _max_day_gap(days)
        state = self.load_pet_state() or {}
        stats["madness"] = int(state.get("madness", 0))
        # V0.8 report and title stats for achievements
        stats["report_count"] = scalar(conn, "SELECT COUNT(*) FROM reports")
        stats["title_unlock_count"] = scalar(
            conn, "SELECT COUNT(*) FROM user_titles WHERE unlocked = 1"
        )
        stats["report_export_count"] = scalar(
            conn, "SELECT COUNT(*) FROM behavior_events WHERE event_type = 'report_generated' AND reason LIKE '%export%'"
        )
        stats["diary_export_md_count"] = scalar(
            conn, "SELECT COUNT(*) FROM behavior_events WHERE event_type = 'report_generated' AND metadata_json LIKE '%diary_export_md%'"
        )
        stats["mood"] = int(state.get("mood", 100))
        return stats

    def find_similar_memory(self, content: str) -> dict[str, Any] | None:
        key = " ".join(str(content).split())[:60]
        if not key:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, memory_type, content, importance, source, created_at, updated_at
                FROM long_term_memories
                WHERE content = ? OR content LIKE ?
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                (content, f"%{key}%"),
            ).fetchone()
        return dict(row) if row else None

    def update_long_term_memory(
        self,
        memory_id: int,
        content: str,
        importance: int | None = None,
    ) -> None:
        clean_content = " ".join(str(content).split())[:160]
        if not clean_content:
            return
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            if importance is None:
                conn.execute(
                    """
                    UPDATE long_term_memories
                    SET content = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (clean_content, now, int(memory_id)),
                )
            else:
                conn.execute(
                    """
                    UPDATE long_term_memories
                    SET content = ?, importance = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        clean_content,
                        max(1, min(5, int(importance))),
                        now,
                        int(memory_id),
                    ),
                )

    # ------------------------------------------------------------------
    # V0.7 memory management methods
    # ------------------------------------------------------------------

    def list_long_term_memories(self, include_archived: bool = False, limit: int | None = None) -> list[dict[str, Any]]:
        """List long-term memories with optional archived inclusion."""
        with self._connect() as conn:
            if include_archived:
                rows = conn.execute(
                    """
                    SELECT id, memory_type, content, importance, pinned, archived,
                           source_type, source_id, metadata_json, source,
                           created_at, updated_at
                    FROM long_term_memories
                    ORDER BY importance DESC, updated_at DESC, id DESC
                    """
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, memory_type, content, importance, pinned, archived,
                           source_type, source_id, metadata_json, source,
                           created_at, updated_at
                    FROM long_term_memories
                    WHERE archived = 0
                    ORDER BY importance DESC, updated_at DESC, id DESC
                    """
                ).fetchall()
        result = [dict(row) for row in rows]
        if limit is not None and limit > 0:
            result = result[:limit]
        return result

    def delete_long_term_memory(self, memory_id: int) -> bool:
        """Delete a single long-term memory by ID. Returns True if deleted."""
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "DELETE FROM long_term_memories WHERE id = ?",
                    (int(memory_id),),
                )
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"delete_long_term_memory failed: id={memory_id}, {type(exc).__name__}: {exc}"
            )
            return False

    def pin_long_term_memory(self, memory_id: int, pinned: bool = True) -> bool:
        """Set pinned status. Returns True if updated."""
        now = datetime.now().isoformat(timespec="seconds")
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "UPDATE long_term_memories SET pinned = ?, updated_at = ? WHERE id = ?",
                    (1 if pinned else 0, now, int(memory_id)),
                )
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"pin_long_term_memory failed: id={memory_id}, {type(exc).__name__}: {exc}"
            )
            return False

    def archive_long_term_memory(self, memory_id: int, archived: bool = True) -> bool:
        """Set archived status. Returns True if updated."""
        now = datetime.now().isoformat(timespec="seconds")
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "UPDATE long_term_memories SET archived = ?, updated_at = ? WHERE id = ?",
                    (1 if archived else 0, now, int(memory_id)),
                )
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"archive_long_term_memory failed: id={memory_id}, {type(exc).__name__}: {exc}"
            )
            return False

    def clear_long_term_memories(self, include_pinned: bool = False) -> int:
        """Clear all non-pinned (or all if include_pinned) memories. Returns count removed."""
        try:
            with self._connect() as conn:
                if include_pinned:
                    cursor = conn.execute("DELETE FROM long_term_memories")
                else:
                    cursor = conn.execute("DELETE FROM long_term_memories WHERE pinned = 0")
                return cursor.rowcount
        except sqlite3.Error as exc:
            get_error_logger().error(
                f"clear_long_term_memories failed: {type(exc).__name__}: {exc}"
            )
            return 0

    def export_long_term_memories(self, include_archived: bool = False) -> list[dict[str, Any]]:
        """Export memories for file output. Returns list of dicts with safe fields."""
        memories = self.list_long_term_memories(include_archived=include_archived, limit=None)
        result = []
        for m in memories:
            result.append({
                "id": m["id"],
                "type": m["memory_type"],
                "content": m["content"],
                "importance": m["importance"],
                "pinned": bool(m.get("pinned", 0)),
                "archived": bool(m.get("archived", 0)),
                "source_type": m.get("source_type") or m.get("source") or "",
                "source_id": m.get("source_id") or "",
                "created_at": m["created_at"],
                "updated_at": m["updated_at"],
            })
        return result

    def get_memory_stats(self) -> dict[str, Any]:
        """Return aggregated memory statistics. No privacy-sensitive data."""
        with self._connect() as conn:
            total = int(
                conn.execute("SELECT COUNT(*) AS count FROM long_term_memories").fetchone()["count"]
            )
            active = int(
                conn.execute("SELECT COUNT(*) AS count FROM long_term_memories WHERE archived = 0").fetchone()["count"]
            )
            archived_count = int(
                conn.execute("SELECT COUNT(*) AS count FROM long_term_memories WHERE archived = 1").fetchone()["count"]
            )
            pinned = int(
                conn.execute("SELECT COUNT(*) AS count FROM long_term_memories WHERE pinned = 1").fetchone()["count"]
            )
            avg_importance = conn.execute(
                "SELECT COALESCE(ROUND(AVG(importance), 1), 0) AS avg_importance FROM long_term_memories"
            ).fetchone()["avg_importance"]
        return {
            "total": total,
            "active": active,
            "archived": archived_count,
            "pinned": pinned,
            "avg_importance": float(avg_importance),
        }



    # ------------------------------------------------------------------
    # V0.8 reports CRUD
    # ------------------------------------------------------------------
    def save_report(
        self,
        report_type: str,
        period_start: str,
        period_end: str,
        title: str,
        content_markdown: str,
        summary: str = "",
        title_id: str | None = None,
        metadata_json: str = "{}",
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO reports
                    (report_type, period_start, period_end, title,
                     content_markdown, summary, title_id,
                     metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(report_type),
                    str(period_start),
                    str(period_end),
                    str(title),
                    str(content_markdown),
                    str(summary or ""),
                    title_id,
                    str(metadata_json),
                    now,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def list_reports(self, report_type: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if report_type:
                rows = conn.execute(
                    """
                    SELECT id, report_type, period_start, period_end,
                           title, summary, title_id, metadata_json,
                           created_at, updated_at
                    FROM reports
                    WHERE report_type = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (str(report_type), int(limit)),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, report_type, period_start, period_end,
                           title, summary, title_id, metadata_json,
                           created_at, updated_at
                    FROM reports
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                ).fetchall()
        return [dict(row) for row in rows]

    def get_report(self, report_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, report_type, period_start, period_end,
                       title, content_markdown, summary, title_id,
                       metadata_json, created_at, updated_at
                FROM reports
                WHERE id = ?
                """,
                (int(report_id),),
            ).fetchone()
        return dict(row) if row else None

    def delete_report(self, report_id: int) -> bool:
        try:
            with self._connect() as conn:
                cursor = conn.execute(
                    "DELETE FROM reports WHERE id = ?",
                    (int(report_id),),
                )
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False

    def count_reports(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM reports").fetchone()
        return int(row["c"]) if row else 0

    # ------------------------------------------------------------------
    # V0.8 title system CRUD
    # ------------------------------------------------------------------
    def sync_title_definitions(self, definitions: list[dict[str, Any]]) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            for item in definitions:
                conn.execute(
                    """
                    INSERT INTO user_titles
                        (title_id, title_name, description, category,
                         is_hidden, unlocked, unlocked_at, current_level,
                         metadata_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 0, NULL, 1, '{}', ?, ?)
                    ON CONFLICT(title_id) DO UPDATE SET
                        title_name = excluded.title_name,
                        description = excluded.description,
                        category = excluded.category,
                        is_hidden = excluded.is_hidden,
                        updated_at = excluded.updated_at
                    """,
                    (
                        str(item["title_id"]),
                        str(item["title_name"]),
                        str(item["description"]),
                        str(item["category"]),
                        1 if item.get("is_hidden") else 0,
                        now,
                        now,
                    ),
                )

    def unlock_title(
        self, title_id: str, unlocked_at: str | None = None
    ) -> bool:
        now = unlocked_at or datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE user_titles
                SET unlocked = 1,
                    unlocked_at = ?,
                    updated_at = ?
                WHERE title_id = ? AND unlocked = 0
                """,
                (now, now, str(title_id)),
            )
            return cursor.rowcount > 0

    def get_title(self, title_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT title_id, title_name, description, category,
                       is_hidden, unlocked, unlocked_at, current_level,
                       metadata_json, created_at, updated_at
                FROM user_titles
                WHERE title_id = ?
                """,
                (str(title_id),),
            ).fetchone()
        return dict(row) if row else None

    def get_all_titles(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT title_id, title_name, description, category,
                       is_hidden, unlocked, unlocked_at, current_level,
                       metadata_json, created_at, updated_at
                FROM user_titles
                ORDER BY is_hidden ASC, category ASC, title_id ASC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_visible_titles_for_ui(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT title_id, title_name, description, category,
                       is_hidden, unlocked, unlocked_at, current_level,
                       metadata_json, created_at, updated_at
                FROM user_titles
                ORDER BY is_hidden ASC, category ASC, title_id ASC
                """
            ).fetchall()
        result = []
        for row in rows:
            d = dict(row)
            if d["is_hidden"] and not d["unlocked"]:
                d["title_name"] = "？？？"
                d["description"] = "隐藏称号，继续观察"
                d["masked"] = True
            else:
                d["masked"] = False
            result.append(d)
        return result

    def add_title_history(
        self,
        title_id: str,
        reason: str | None = None,
        source_report_id: int | None = None,
        metadata_json: str = "{}",
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO title_history
                    (title_id, reason, source_report_id, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(title_id),
                    reason,
                    source_report_id,
                    str(metadata_json),
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def get_title_history(self, title_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if title_id:
                rows = conn.execute(
                    """
                    SELECT id, title_id, reason, source_report_id,
                           metadata_json, created_at
                    FROM title_history
                    WHERE title_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (str(title_id), int(limit)),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, title_id, reason, source_report_id,
                           metadata_json, created_at
                    FROM title_history
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                ).fetchall()
        return [dict(row) for row in rows]

    def get_recent_title_history(self, period_start: str, period_end: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT th.id, th.title_id, th.reason, th.source_report_id,
                       th.metadata_json, th.created_at,
                       ut.title_name
                FROM title_history th
                LEFT JOIN user_titles ut ON th.title_id = ut.title_id
                WHERE th.created_at >= ? AND th.created_at <= ?
                ORDER BY th.created_at DESC
                """,
                (str(period_start), str(period_end)),
            ).fetchall()
        return [dict(row) for row in rows]

    # ------------------------------------------------------------------
    # V0.8 diary export enhancements
    # ------------------------------------------------------------------
    def get_diary_entries_in_range(
        self, start_date: str, end_date: str, limit: int = 500
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, date, content, mood, intimacy, madness,
                       personality, created_at
                FROM diary_entries
                WHERE date >= ? AND date <= ?
                ORDER BY date ASC, id ASC
                LIMIT ?
                """,
                (str(start_date), str(end_date), int(limit)),
            ).fetchall()
        return [dict(row) for row in rows]

    def count_diary_entries_in_range(self, start_date: str, end_date: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS c FROM diary_entries
                WHERE date >= ? AND date <= ?
                """,
                (str(start_date), str(end_date)),
            ).fetchone()
        return int(row["c"]) if row else 0

    def export_diary_entries_to_path(
        self, path, entries: list[dict[str, Any]],
        export_format: str = "markdown",
        title: str = "",
    ) -> bool:
        try:
            import json as _json
            now = datetime.now().isoformat(timespec="seconds")
            safe = []
            for e in entries:
                safe.append({
                    "date": str(e.get("date", "")),
                    "content": str(e.get("content", "")),
                    "mood": int(e.get("mood", 0)),
                    "intimacy": int(e.get("intimacy", 0)),
                    "madness": int(e.get("madness", 0)),
                    "personality": str(e.get("personality", "normal")),
                    "created_at": str(e.get("created_at", "")),
                })
            path_obj = Path(str(path))
            if export_format == "markdown":
                lines = [title or "# 乱码兽观察日记", ""]
                for e in safe:
                    lines.append(f"## {e['date']}")
                    lines.append(f"> 今日观察对象状态：疑似还活着。")
                    lines.append("")
                    lines.append(e["content"])
                    lines.append("")
                    lines.append("---")
                    lines.append("")
                lines.append(f"生成时间：{now}")
                path_obj.write_text("\n".join(lines), encoding="utf-8")
            else:
                lines = [title or "乱码兽观察日记", ""]
                for e in safe:
                    lines.append(f"--- {e['date']} ---")
                    lines.append(e["content"])
                    lines.append("")
                lines.append(f"生成时间：{now}")
                path_obj.write_text("\n".join(lines), encoding="utf-8")
            return True
        except OSError:
            return False

    # ------------------------------------------------------------------
    # V0.8 weekly activity stats for reports
    # ------------------------------------------------------------------
    def get_period_activity_stats(
        self, period_start: str, period_end: str
    ) -> dict[str, Any]:
        def scalar(sql: str, params: tuple = ()) -> int:
            with self._connect() as conn:
                row = conn.execute(sql, params).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

        ps = str(period_start)
        pe = str(period_end)
        # Append end-of-day for period_end
        pe_full = pe + " 23:59:59"

        stats: dict[str, Any] = {}
        stats["chat_count"] = scalar(
            "SELECT COUNT(*) FROM chat_messages WHERE role = 'user' AND created_at >= ? AND created_at <= ?",
            (ps, pe_full),
        )
        stats["auto_comment_count"] = scalar(
            "SELECT COUNT(*) FROM proactive_comments WHERE created_at >= ? AND created_at <= ?",
            (ps, pe_full),
        )
        stats["interaction_count"] = scalar(
            "SELECT COUNT(*) FROM interaction_events WHERE created_at >= ? AND created_at <= ?",
            (ps, pe_full),
        )
        stats["diary_count"] = scalar(
            "SELECT COUNT(*) FROM diary_entries WHERE date >= ? AND date <= ?",
            (ps, pe),
        )
        stats["achievement_count"] = scalar(
            "SELECT COUNT(*) FROM achievement_progress WHERE unlocked = 1 AND unlocked_at >= ? AND unlocked_at <= ?",
            (ps, pe_full),
        )
        stats["memory_count"] = scalar(
            "SELECT COUNT(*) FROM long_term_memories WHERE created_at >= ? AND created_at <= ?",
            (ps, pe_full),
        )
        # Activity minutes by category
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT app_category, COUNT(DISTINCT substr(created_at, 1, 16)) AS minutes
                FROM activity_events
                WHERE created_at >= ? AND created_at <= ?
                GROUP BY app_category
                """,
                (ps, pe_full),
            ).fetchall()
        for r in rows:
            cat = str(r["app_category"] or "unknown")
            minutes = int(r["minutes"])
            key_mapping = {
                "coding": "coding_minutes",
                "document": "document_minutes",
                "study": "document_minutes",
                "game": "game_minutes",
                "video": "video_minutes",
                "social": "social_minutes",
            }
            mapped = key_mapping.get(cat, cat + "_minutes")
            stats[mapped] = stats.get(mapped, 0) + minutes

        # Default zeros for expected categories
        for key in ("coding_minutes", "document_minutes", "game_minutes", "video_minutes", "social_minutes"):
            stats.setdefault(key, 0)

        # Late night active count
        stats["late_night_active_count"] = scalar(
            "SELECT COUNT(DISTINCT substr(created_at, 1, 16)) FROM activity_events "
            "WHERE substr(created_at, 12, 2) IN ('00','01','02','03','04','05') "
            "AND created_at >= ? AND created_at <= ?",
            (ps, pe_full),
        )

        # Top activity categories
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT app_category, COUNT(*) AS c
                FROM activity_events
                WHERE created_at >= ? AND created_at <= ?
                GROUP BY app_category
                ORDER BY c DESC
                LIMIT 5
                """,
                (ps, pe_full),
            ).fetchall()
        stats["top_activity_categories"] = [(str(r["app_category"]), int(r["c"])) for r in rows]

        return stats
