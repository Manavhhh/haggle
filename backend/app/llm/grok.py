"""xAI Grok Chat Completions API adapter."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from app.llm.base import LLMError


class GrokProvider:
    """Optional xAI Grok phrasing/reasoning adapter using XAI_API_KEY or GROK_API_KEY."""

    name = "grok"

    def __init__(self, *, api_key: str, model: str | None = None) -> None:
        self.api_key = api_key
        self.model = model or os.getenv("GROK_MODEL", "grok-3-mini")

    def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float = 8.0,
    ) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "max_tokens": 220,
                "temperature": 0.35,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            os.getenv("XAI_BASE_URL", "https://api.x.ai/v1/chat/completions"),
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
            raise LLMError(f"Grok error: {exc}") from exc
