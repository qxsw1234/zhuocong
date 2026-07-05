from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "pet.db"

# Expected schema version after V0.6 migrations.
EXPECTED_SCHEMA_VERSION = 6

# Minimum achievement definition counts (V0.5).
MIN_ACHIEVEMENTS = 24
MIN_HIDDEN_ACHIEVEMENTS = 6
MIN_VISIBLE_ACHIEVEMENTS = 18

REQUIRED_TABLES = {
    "pet_state",
    "chat_messages",
    "activity_events",
    "diaries",
    "diary_entries",
    "proactive_comments",
    "interaction_events",
    "behavior_events",
    "long_term_memories",
    "schema_version",
    "achievements",
    "achievement_progress",
    "personality_profile",
    "personality_events",
    "reports",
    "user_titles",
    "title_history",
    "pet_lives",
    "memory_fragments",
    "rebirth_tasks",
    "rebirth_events",
}

BEHAVIOR_COLUMNS = {
    "event_type",
    "speech_category",
    "action_name",
    "reason",
    "metadata_json",
    "created_at",
}


def ok(message: str) -> None:
    print(f"[OK] {message}")


def warn(message: str) -> None:
    print(f"[WARN] {message}")


def fail(message: str) -> None:
    print(f"[FAIL] {message}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    if not DB_PATH.exists():
        fail("data/pet.db does not exist yet; start the app once to create it")
        return 1

    ok("data/pet.db exists")
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error as exc:
        fail(f"cannot open data/pet.db: {type(exc).__name__}")
        return 1

    exit_code = 0
    with conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        tables = {str(row["name"]) for row in rows}

        for table in sorted(REQUIRED_TABLES):
            if table in tables:
                ok(f"table {table} exists")
            else:
                fail(f"table {table} is missing")
                exit_code = 1

        if "schema_version" in tables:
            row = conn.execute(
                "SELECT version FROM schema_version WHERE id = 1"
            ).fetchone()
            version = int(row["version"]) if row is not None else -1
            if version == EXPECTED_SCHEMA_VERSION:
                ok(f"schema_version = {version}")
            else:
                fail(
                    f"schema_version = {version}, expected {EXPECTED_SCHEMA_VERSION}; "
                    "run scripts/migrate_db.py"
                )
                exit_code = 1

        if "behavior_events" in tables:
            columns = {
                str(row["name"])
                for row in conn.execute("PRAGMA table_info(behavior_events)").fetchall()
            }
            for column in sorted(BEHAVIOR_COLUMNS):
                if column in columns:
                    ok(f"behavior_events.{column} exists")
                else:
                    fail(f"behavior_events.{column} is missing")
                    exit_code = 1

            # event_type must never be NULL (old rows should be backfilled).
            if "event_type" in columns:
                null_count = int(
                    conn.execute(
                        "SELECT COUNT(*) AS count FROM behavior_events "
                        "WHERE event_type IS NULL OR event_type = ''"
                    ).fetchone()["count"]
                )
                if null_count == 0:
                    ok("behavior_events.event_type has no NULL/empty values")
                else:
                    fail(
                        f"behavior_events.event_type has {null_count} NULL/empty rows; "
                        "run scripts/migrate_db.py"
                    )
                    exit_code = 1

        if "achievements" in tables:
            total = int(
                conn.execute("SELECT COUNT(*) AS c FROM achievements").fetchone()["c"]
            )
            hidden = int(
                conn.execute(
                    "SELECT COUNT(*) AS c FROM achievements WHERE is_hidden = 1"
                ).fetchone()["c"]
            )
            visible = total - hidden
            if total >= MIN_ACHIEVEMENTS:
                ok(f"achievements defined = {total}")
            else:
                fail(f"achievements defined = {total}, expected >= {MIN_ACHIEVEMENTS}")
                exit_code = 1
            if visible >= MIN_VISIBLE_ACHIEVEMENTS:
                ok(f"visible achievements = {visible}")
            else:
                fail(f"visible achievements = {visible}, expected >= {MIN_VISIBLE_ACHIEVEMENTS}")
                exit_code = 1
            if hidden >= MIN_HIDDEN_ACHIEVEMENTS:
                ok(f"hidden achievements = {hidden}")
            else:
                fail(f"hidden achievements = {hidden}, expected >= {MIN_HIDDEN_ACHIEVEMENTS}")
                exit_code = 1

        if "personality_profile" in tables:
            rows = conn.execute(
                """
                SELECT personality_seed, speech_style, sarcasm, chuunibyou,
                       clinginess, coldness, kindness, chaos
                FROM personality_profile
                """
            ).fetchall()
            if len(rows) == 1:
                ok("personality_profile row count = 1")
                row = rows[0]
                if str(row["personality_seed"]).strip():
                    ok("personality_seed is non-empty")
                else:
                    fail("personality_seed is empty")
                    exit_code = 1
                if str(row["speech_style"]).strip():
                    ok("speech_style is non-empty")
                else:
                    fail("speech_style is empty")
                    exit_code = 1
                for column in (
                    "sarcasm",
                    "chuunibyou",
                    "clinginess",
                    "coldness",
                    "kindness",
                    "chaos",
                ):
                    value = int(row[column])
                    if 0 <= value <= 100:
                        ok(f"{column} = {value}")
                    else:
                        fail(f"{column} = {value}, expected 0-100")
                        exit_code = 1
            elif len(rows) == 0:
                fail("personality_profile has no row; start app or run personality ensure")
                exit_code = 1
            else:
                fail(f"personality_profile row count = {len(rows)}, expected 1")
                exit_code = 1

        if "long_term_memories" in tables:
            count = int(
                conn.execute("SELECT COUNT(*) AS count FROM long_term_memories").fetchone()[
                    "count"
                ]
            )
            active = int(
                conn.execute("SELECT COUNT(*) AS count FROM long_term_memories WHERE archived = 0").fetchone()[
                    "count"
                ]
            )
            if count <= 200:
                ok(f"long_term_memories count = {count}, active = {active}")
            else:
                warn(f"long_term_memories count = {count}, active = {active}")
            if active > 120:
                warn(f"active memories = {active}; expected <= 120")
            if count > 500:
                fail(f"long_term_memories count = {count}; expected <= 500")
                exit_code = 1
            # Check V0.7 columns
            columns = {
                str(row["name"])
                for row in conn.execute("PRAGMA table_info(long_term_memories)").fetchall()
            }
            for col in ("pinned", "archived", "source_type", "metadata_json"):
                if col in columns:
                    ok(f"long_term_memories.{col} exists")
                else:
                    fail(f"long_term_memories.{col} is missing")
                    exit_code = 1

        if "user_titles" in tables:
            total = int(
                conn.execute("SELECT COUNT(*) AS c FROM user_titles").fetchone()["c"]
            )
            hidden = int(
                conn.execute(
                    "SELECT COUNT(*) AS c FROM user_titles WHERE is_hidden = 1"
                ).fetchone()["c"]
            )
            if total >= 12:
                ok(f"user_titles defined = {total}")
            else:
                fail(f"user_titles defined = {total}, expected >= 12")
                exit_code = 1
            if hidden >= 3:
                ok(f"hidden titles = {hidden}")
            else:
                fail(f"hidden titles = {hidden}, expected >= 3")
                exit_code = 1

        if "reports" in tables:
            columns = {
                str(row["name"])
                for row in conn.execute("PRAGMA table_info(reports)").fetchall()
            }
            expected_report_cols = {
                "id", "report_type", "period_start", "period_end",
                "title", "content_markdown", "summary", "title_id",
                "metadata_json", "created_at", "updated_at",
            }
            for col in sorted(expected_report_cols):
                if col in columns:
                    ok(f"reports.{col} exists")
                else:
                    fail(f"reports.{col} is missing")
                    exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
