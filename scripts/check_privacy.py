from __future__ import annotations

import re
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "README.md",
    "CHANGELOG.md",
    "activity_monitor.py",
    "prompt_builder.py",
    "llm_client.py",
    "memory_summarizer.py",
    "memory_db.py",
    "memory_policy.py",
    "pet_window.py",
    "achievement_manager.py",
    "personality_manager.py",
    "ui/personality_dialog.py",
    "ui/memory_dialog.py",
    "report_manager.py",
    "title_manager.py",
    "ui/report_dialog.py",
    "ui/skin_dialog.py",
    "skin_manager.py",
    "rebirth_manager.py",
    "docs/privacy.md",
    "docs/dev_guide.md",
    "docs/faq.md",
    "docs/roadmap.md",
    "ui/rebirth_dialog.py",
    "ui/memory_fragments_dialog.py",
    "app_paths.py",
    "ui/first_run_dialog.py",
    "scripts/build_exe.ps1",
    "scripts/check_release_package.py",
    "docs/release_guide.md",
]

FAIL_PATTERNS = {
    "screenshot API usage": re.compile(
        r"\b(screenshot|ImageGrab\.grab|mss)\b", re.IGNORECASE
    ),
    "full API key print": re.compile(
        r"print\s*\([^)]*(DEEPSEEK_API_KEY|api_key|sk-)", re.IGNORECASE | re.DOTALL
    ),
    "raw env dump": re.compile(r"\.env.*read_text|read_text.*\.env", re.IGNORECASE),
}

WARN_PATTERNS = {
    "network upload call": re.compile(r"\b(requests\.post|urllib\.request|httpx\.)\b"),
    "raw window title": re.compile(r"\b(GetWindowText|window_title|raw_title)\b"),
    "file content read": re.compile(r"\bread_text\s*\(|\bopen\s*\("),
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

    exit_code = 0
    all_text = ""
    for relative in FILES:
        path = PROJECT_ROOT / relative
        if not path.exists():
            warn(f"{relative} is missing; privacy scan skipped")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        all_text += "\n" + text
        ok(f"scanned {relative}")

        for label, pattern in FAIL_PATTERNS.items():
            if pattern.search(text):
                fail(f"{label} detected in {relative}")
                exit_code = 1

        for label, pattern in WARN_PATTERNS.items():
            if pattern.search(text):
                warn(f"manual review: {label} in {relative}")

    if not re.search(r"\b(screenshot|ImageGrab\.grab|mss)\b", all_text, re.IGNORECASE):
        ok("no screenshot API usage detected")
    if not FAIL_PATTERNS["full API key print"].search(all_text):
        ok("no full API key print detected")
    prompt_text = (PROJECT_ROOT / "prompt_builder.py").read_text(
        encoding="utf-8",
        errors="replace",
    )
    if "personality_seed" in prompt_text or "secret_trait" in prompt_text:
        fail("prompt_builder.py may expose personality_seed or secret_trait")
        exit_code = 1
    else:
        ok("prompt_builder.py does not expose full personality seed or secret trait")
    warn("please manually review prompt_builder.py for privacy boundary")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
