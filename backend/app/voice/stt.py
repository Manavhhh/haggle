"""Speech-to-text adapter behind VOICE_ENABLED flag with text fallback."""

from __future__ import annotations

import os


def is_voice_enabled(runtime_override: bool | None = None) -> bool:
    """Return whether voice features are enabled."""
    if runtime_override is not None:
        return runtime_override
    return os.getenv("VOICE_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")


def extract_transcript(
    *,
    transcript: str | None,
    fallback_text: str | None = None,
    voice_enabled: bool = False,
) -> tuple[str, str]:
    """Return (text, mode) where mode is 'voice' or 'text_fallback'."""
    if voice_enabled and transcript and transcript.strip():
        return transcript.strip()[:1000], "voice"
    if fallback_text and fallback_text.strip():
        return fallback_text.strip()[:1000], "text_fallback"
    if transcript and transcript.strip():
        return transcript.strip()[:1000], "text_fallback"
    return "", "text_fallback"
