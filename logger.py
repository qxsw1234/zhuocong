from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import BASE_DIR, DEEPSEEK_API_KEY
import app_paths


LOG_DIR = app_paths.get_logs_dir()
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
MAX_BYTES = 512 * 1024
BACKUP_COUNT = 3


class PrivacyFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = sanitize_log_text(record.getMessage())
        record.args = ()
        return True


def sanitize_log_text(value: object) -> str:
    text = str(value)
    if DEEPSEEK_API_KEY:
        text = text.replace(DEEPSEEK_API_KEY, "[REDACTED_API_KEY]")
    text = re.sub(r"sk-[A-Za-z0-9_\-]{8,}", "[REDACTED_API_KEY]", text)
    text = re.sub(
        r"(api[_ -]?key\s*[:=]\s*)[^\s,;]+",
        r"\1[REDACTED_API_KEY]",
        text,
        flags=re.IGNORECASE,
    )
    return text


def _build_logger(name: str, file_name: str) -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if logger.handlers:
        return logger

    handler = RotatingFileHandler(
        LOG_DIR / file_name,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    handler.addFilter(PrivacyFilter())
    logger.addHandler(handler)
    return logger


def get_app_logger() -> logging.Logger:
    return _build_logger("desktop_pet.app", "app.log")


def get_api_logger() -> logging.Logger:
    return _build_logger("desktop_pet.api", "api.log")


def get_behavior_logger() -> logging.Logger:
    return _build_logger("desktop_pet.behavior", "behavior.log")


def get_error_logger() -> logging.Logger:
    return _build_logger("desktop_pet.error", "error.log")


def log_app(message: object, level: int = logging.INFO) -> None:
    get_app_logger().log(level, sanitize_log_text(message))


def log_api(message: object, level: int = logging.INFO) -> None:
    get_api_logger().log(level, sanitize_log_text(message))


def log_behavior(message: object, level: int = logging.INFO) -> None:
    get_behavior_logger().log(level, sanitize_log_text(message))


def log_error(message: object, level: int = logging.ERROR) -> None:
    get_error_logger().log(level, sanitize_log_text(message))
