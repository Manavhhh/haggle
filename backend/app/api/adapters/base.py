"""Base interface for mapping external buyer-agent JSON formats to Haggle v1."""

from __future__ import annotations

from typing import Any, Protocol

from app.api.schemas import BuyerMessageV1


class BuyerProtocolAdapter(Protocol):
    """Adapter interface so unknown hackathon buyer payloads remap cleanly to v1."""

    name: str

    def to_v1(self, raw_payload: dict[str, Any]) -> BuyerMessageV1:
        """Normalize an external buyer-agent payload into BuyerMessageV1."""
