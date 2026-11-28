"""Anthropic Messages API adapter (stdlib HTTP, zero external SDK required)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from app.llm.base import LLMError


class AnthropicProvider:
    """Optional Anthropic Claude phrasing adapter using ANTHROPIC_API_KEY."""

    name = "anthropic"

    def __init__(self, *, api_key: str, model: str | None = None) -> None:
        self.api_key = api_key
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")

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
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return str(data["content"][0]["text"]).strip()
        except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError) as exc:
            raise LLMError(f"Anthropic error: {exc}") from exc
