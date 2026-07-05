from __future__ import annotations

import re
from typing import Any

try:
    from openai import APITimeoutError, BadRequestError, OpenAI
except Exception:
    APITimeoutError = TimeoutError
    BadRequestError = Exception
    OpenAI = None

from config import DEEPSEEK_API_KEY, DEEPSEEK_MODEL
from fallback_lines import get_fallback_line
from llm_result import LLMResult
from logger import get_api_logger


STATUS_FALLBACKS = {
    401: "API Key 认证失败，请检查 Key 是否正确。",
    402: "DeepSeek 账户余额不足，请充值后重试。",
    429: "请求过快或被限流。",
}
TIMEOUT_FALLBACK = "DeepSeek 请求超时，可能是网络或服务繁忙。"
GENERIC_ERROR_FALLBACK = "DeepSeek 连接失败，已使用本地人格 fallback。"

# Map HTTP status codes to structured error_type values.
STATUS_ERROR_TYPES = {
    401: "auth_error",
    402: "insufficient_quota",
    403: "auth_error",
    429: "rate_limited",
}


class LLMClient:
    def __init__(self) -> None:
        self.api_key = DEEPSEEK_API_KEY
        self.model = DEEPSEEK_MODEL or "deepseek-chat"
        self.logger = get_api_logger()
        self.client = None
        if self.api_key and OpenAI is not None:
            self.client = OpenAI(
                api_key=self.api_key,
                base_url="https://api.deepseek.com",
                timeout=20.0,
                max_retries=0,
            )
        elif not self.api_key:
            self.logger.info("missing api key, use fallback")
        elif OpenAI is None:
            self.logger.error("openai sdk unavailable, use fallback")

    def generate_pet_reply(
        self,
        prompt: str,
        max_tokens: int = 240,
        personality: str = "normal",
        fallback_category: str = "api_error",
        fallback_only: bool = False,
    ) -> LLMResult:
        if fallback_only:
            self.logger.info("fallback_only enabled, skip api request")
            return LLMResult(
                ok=True,
                content=self._fallback(fallback_category, personality),
                source="fallback",
                error_type="fallback_only",
            )
        if not self.client:
            self.logger.info("missing api key, use fallback")
            return LLMResult(
                ok=True,
                content=f"{GENERIC_ERROR_FALLBACK} {self._fallback(fallback_category, personality)}",
                source="fallback",
                error_type="missing_api_key",
            )

        request_kwargs = self._build_request_kwargs(prompt, max_tokens)
        try:
            response = self.client.chat.completions.create(**request_kwargs)
            self.logger.info("DeepSeek API request succeeded")
        except BadRequestError as exc:
            if "extra_body" not in request_kwargs:
                return self._error_result(exc, personality, fallback_category)
            message = "OpenAI SDK or API rejected extra_body thinking setting. Retrying without extra_body."
            print(message)
            self.logger.warning(message)
            request_kwargs.pop("extra_body", None)
            try:
                response = self.client.chat.completions.create(**request_kwargs)
                self.logger.info("DeepSeek API retry without extra_body succeeded")
            except Exception as retry_exc:
                return self._error_result(retry_exc, personality, fallback_category)
        except TypeError as exc:
            if "extra_body" not in request_kwargs:
                return self._error_result(exc, personality, fallback_category)
            message = "Current OpenAI SDK may not support extra_body. Retrying without extra_body."
            print(message)
            self.logger.warning(message)
            request_kwargs.pop("extra_body", None)
            try:
                response = self.client.chat.completions.create(**request_kwargs)
                self.logger.info("DeepSeek API retry without extra_body succeeded")
            except Exception as retry_exc:
                return self._error_result(retry_exc, personality, fallback_category)
        except Exception as exc:
            return self._error_result(exc, personality, fallback_category)

        return self._parse_response(response, personality, fallback_category)

    def _build_request_kwargs(self, prompt: str, max_tokens: int) -> dict[str, Any]:
        request_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是一个本地 Windows 桌宠的回复引擎，必须简短、安全、注意隐私。",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.8,
            "max_tokens": self._normalize_max_tokens(max_tokens),
        }
        if self._should_disable_thinking():
            request_kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
        return request_kwargs

    def _parse_response(
        self, response: Any, personality: str, fallback_category: str = "api_error"
    ) -> LLMResult:
        used_tokens = self._extract_used_tokens(response)
        choices = getattr(response, "choices", None) or []
        if not choices:
            print("DeepSeek returned no choices.")
            self.logger.warning("DeepSeek returned no choices, use fallback")
            return self._empty_content_result(personality, None, used_tokens)

        choice = choices[0]
        finish_reason = getattr(choice, "finish_reason", None)
        if finish_reason == "length":
            print("DeepSeek response was truncated. Increase max_tokens.")
            self.logger.warning("DeepSeek response was truncated")

        message = getattr(choice, "message", None)
        if message is None:
            print("DeepSeek returned no message.")
            self.logger.warning("DeepSeek returned no message, use fallback")
            return self._empty_content_result(personality, finish_reason, used_tokens)

        content = getattr(message, "content", None) or ""
        reasoning_content = getattr(message, "reasoning_content", None)

        if content.strip():
            return LLMResult(
                ok=True,
                content=content.strip(),
                source="api",
                finish_reason=finish_reason,
                used_tokens=used_tokens,
            )
        if reasoning_content:
            note = "DeepSeek returned reasoning_content but empty content. Check thinking setting or max_tokens."
            print(note)
            self.logger.warning(note)
            return self._empty_content_result(personality, finish_reason, used_tokens)

        print("DeepSeek returned empty content.")
        self.logger.warning("DeepSeek returned empty content, use fallback")
        return self._empty_content_result(personality, finish_reason, used_tokens)

    def _empty_content_result(
        self,
        personality: str,
        finish_reason: str | None,
        used_tokens: int | None,
    ) -> LLMResult:
        return LLMResult(
            ok=True,
            content=self._fallback("empty_content", personality),
            source="fallback",
            error_type="empty_content",
            finish_reason=finish_reason,
            used_tokens=used_tokens,
        )

    @staticmethod
    def _extract_used_tokens(response: Any) -> int | None:
        usage = getattr(response, "usage", None)
        total = getattr(usage, "total_tokens", None)
        if isinstance(total, int):
            return total
        return None

    def _should_disable_thinking(self) -> bool:
        model = self.model.lower()
        return any(
            marker in model
            for marker in ("deepseek-v4", "deepseek-v4-flash", "deepseek-v4-pro")
        )

    def _error_result(
        self,
        exc: Exception,
        personality: str = "normal",
        fallback_category: str = "api_error",
    ) -> LLMResult:
        status_code = self._get_status_code(exc)
        error_type = self._classify_error(exc, status_code)
        message = self._sanitize_error_message(str(exc))
        print("[DeepSeek API Error]")
        print(f"  type: {type(exc).__name__}")
        print(f"  error_type: {error_type}")
        print(f"  status_code: {status_code if status_code is not None else 'N/A'}")
        print(f"  message: {message}")
        # Log structured error type; never log the API key or the full prompt.
        self.logger.error(
            f"DeepSeek API request failed: error_type={error_type}, "
            f"exc_type={type(exc).__name__}, "
            f"status_code={status_code if status_code is not None else 'N/A'}, "
            f"message={message}"
        )

        if error_type == "timeout":
            self.logger.warning("DeepSeek API timeout, use fallback")
            content = f"{TIMEOUT_FALLBACK} {self._fallback('timeout', personality)}"
        elif status_code in STATUS_FALLBACKS:
            content = f"{STATUS_FALLBACKS[status_code]} {self._fallback('api_error', personality)}"
        else:
            content = f"{GENERIC_ERROR_FALLBACK} {self._fallback('api_error', personality)}"

        return LLMResult(
            ok=True,
            content=content,
            source="fallback",
            error_type=error_type,
            status_code=status_code,
        )

    @staticmethod
    def _classify_error(exc: Exception, status_code: int | None) -> str:
        name = type(exc).__name__.lower()
        if isinstance(exc, APITimeoutError) or "timeout" in name:
            return "timeout"
        if status_code in STATUS_ERROR_TYPES:
            return STATUS_ERROR_TYPES[status_code]
        if status_code is not None and 500 <= status_code < 600:
            return "server_error"
        if "connection" in name or "network" in name:
            return "network_error"
        if status_code is not None:
            return "api_error"
        return "unknown_error"

    def _sanitize_error_message(self, message: str) -> str:
        sanitized = message
        if self.api_key:
            sanitized = sanitized.replace(self.api_key, "[REDACTED_API_KEY]")
        sanitized = re.sub(
            r"(sk-[A-Za-z0-9_\-]{8,})",
            "[REDACTED_API_KEY]",
            sanitized,
        )
        return sanitized

    @staticmethod
    def _get_status_code(exc: Exception) -> int | None:
        status_code = getattr(exc, "status_code", None)
        if isinstance(status_code, int):
            return status_code

        response = getattr(exc, "response", None)
        response_status = getattr(response, "status_code", None)
        if isinstance(response_status, int):
            return response_status
        return None

    @staticmethod
    def _normalize_max_tokens(max_tokens: int) -> int:
        try:
            value = int(max_tokens)
        except (TypeError, ValueError):
            return 240
        return max(1, min(value, 4096))

    @staticmethod
    def _fallback(category: str = "api_error", personality: str = "normal") -> str:
        return get_fallback_line(category=category, personality=personality)
