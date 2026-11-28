"""OpenAI Chat Completions API adapter."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from app.llm.base import LLMError


class OpenAIProvider:
    """Optional OpenAI phrasing adapter using OPENAI_API_KEY."""

    name = "openai"

    def __init__(self, *, api_key: str, model: str | None = None) -> None:
        self.api_key = api_key
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float = 4.0,
    ) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "max_tokens": 140,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions"),
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return str(data["choices"][0]["message"]["content"]).strip()
        except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError) as exc:
            raise LLMError(f"OpenAI error: {exc}") from exc
