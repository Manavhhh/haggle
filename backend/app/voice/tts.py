"""Text-to-speech response descriptor behind VOICE_ENABLED flag."""

from __future__ import annotations


def format_tts_payload(text: str, *, voice_enabled: bool) -> dict[str, str | bool]:
    """Return TTS metadata; browser Web Speech API speaks text client-side when enabled."""
    return {
        "voice_enabled": voice_enabled,
        "speak_text": text,
        "tts_mode": "web_speech_api" if voice_enabled else "text_only",
    }
