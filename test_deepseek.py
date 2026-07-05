from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


def mask_api_key(api_key: str | None) -> str:
    if not api_key:
        return "N/A"
    if len(api_key) <= 12:
        return api_key[:3] + "..." + api_key[-2:]
    return api_key[:8] + "..." + api_key[-4:]


def sanitize_message(message: str, api_key: str | None) -> str:
    sanitized = message
    if api_key:
        sanitized = sanitized.replace(api_key, "[REDACTED_API_KEY]")
    return re.sub(r"(sk-[A-Za-z0-9_\-]{8,})", "[REDACTED_API_KEY]", sanitized)


def main() -> int:
    load_dotenv(ENV_PATH)

    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()

    print("ENV path:", ENV_PATH)
    print("API key loaded:", bool(api_key))
    print("API key prefix:", mask_api_key(api_key))
    print("Model:", model)

    if not api_key:
        print("No API key found. Please set DEEPSEEK_API_KEY in .env.")
        return 1

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com",
        timeout=20.0,
        max_retries=0,
    )

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个简短回复助手。不要输出思考过程。",
                },
                {"role": "user", "content": "只回复四个字：连接成功"},
            ],
            max_tokens=80,
            stream=False,
            extra_body={"thinking": {"type": "disabled"}},
        )

        choice = response.choices[0] if response.choices else None
        message = choice.message if choice else None
        content = (message.content or "") if message else ""
        reasoning_content = getattr(message, "reasoning_content", None) if message else None

        print("finish_reason:", choice.finish_reason if choice else "N/A")
        print("content:", content)
        if reasoning_content:
            preview = str(reasoning_content).replace("\n", " ")[:100]
            print("reasoning_content exists: True")
            print("reasoning_content preview:", preview)
        else:
            print("reasoning_content exists: False")
        print("usage:", response.usage)

        if not content.strip() and reasoning_content:
            print(
                "DeepSeek connected, but content is empty because thinking consumed tokens."
            )
        return 0
    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        response = getattr(exc, "response", None)
        if status_code is None and response is not None:
            status_code = getattr(response, "status_code", None)

        print("DeepSeek API test failed:")
        print("Exception type:", type(exc).__name__)
        print("status_code:", status_code if status_code is not None else "N/A")
        print("message:", sanitize_message(str(exc), api_key))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
