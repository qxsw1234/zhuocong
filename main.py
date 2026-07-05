import sys
from datetime import date

from PySide6.QtWidgets import QApplication

from config import DATABASE_PATH
from llm_client import LLMClient
from logger import get_app_logger
from memory_db import MemoryDB
from personality_manager import PersonalityManager
from pet_window import PetWindow
from prompt_builder import build_diary_prompt
from settings_store import load_settings
from state_manager import StateManager


def generate_daily_diary(
    db: MemoryDB | None = None,
    llm_client: LLMClient | None = None,
    state_manager: StateManager | None = None,
) -> str:
    db = db or MemoryDB(DATABASE_PATH)
    state_manager = state_manager or StateManager(db)
    llm_client = llm_client or LLMClient()
    settings = load_settings()
    personality_context = {}
    try:
        personality_context = PersonalityManager(db).build_prompt_context()
    except Exception:
        personality_context = {}

    prompt = build_diary_prompt(
        today_events=db.get_today_events(),
        today_chats=db.get_today_chat_messages(),
        pet_state=state_manager.get_state_dict(),
        recent_proactive_comments=db.get_recent_proactive_comments(),
        personality_context=personality_context,
    )
    result = llm_client.generate_pet_reply(
        prompt,
        max_tokens=800,
        personality=state_manager.get_state_dict().get("personality", "normal"),
        fallback_category="ignored",
        fallback_only=bool(settings.get("fallback_only", False)),
    )
    diary = result.content
    db.save_diary(date.today().isoformat(), diary)
    db.save_diary_entry(diary, state_manager.get_state_dict())
    return diary


def main() -> int:
    get_app_logger().info("application launching")
    db = MemoryDB(DATABASE_PATH)
    state_manager = StateManager(db)
    llm_client = LLMClient()

    app = QApplication(sys.argv)
    window = PetWindow(db, state_manager, llm_client)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
