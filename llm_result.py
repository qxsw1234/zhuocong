"""Structured result object for LLM calls.

V0.4 introduces LLMResult so upper layers no longer rely on fragile string
keyword matching to decide whether an API call failed. It never stores API
keys, full prompts, full window titles, or any privacy-sensitive raw text.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


LLMSource = Literal["api", "fallback", "local"]


@dataclass(slots=True)
class LLMResult:
    ok: bool
    content: str
    source: LLMSource
    error_type: str | None = None
    status_code: int | None = None
    finish_reason: str | None = None
    used_tokens: int | None = None

    def __post_init__(self) -> None:
        # content must always be a string, never None
        if self.content is None:
            self.content = ""
        else:
            self.content = str(self.content)
