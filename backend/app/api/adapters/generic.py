"""Generic external buyer-agent payload adapter."""

from __future__ import annotations

from typing import Any

from app.api.schemas import BuyerMessageV1


class GenericBuyerAdapter:
    """Translates common external agent field aliases into BuyerMessageV1."""

    name = "generic"

    def to_v1(self, raw_payload: dict[str, Any]) -> BuyerMessageV1:
        mapped = {
            "version": "v1",
            "session_id": raw_payload.get("session_id") or raw_payload.get("conversation_id"),
            "seq": raw_payload.get("seq", raw_payload.get("turn", 1)),
            "seller_id": raw_payload.get("seller_id") or raw_payload.get("store_id", "seller-peak"),
            "buyer_id": raw_payload.get("buyer_id") or raw_payload.get("agent_id", "external-agent"),
            "type": raw_payload.get("type") or raw_payload.get("action", "offer"),
            "item_id": raw_payload.get("item_id") or raw_payload.get("product_id") or raw_payload.get("sku"),
            "qty": raw_payload.get("qty", raw_payload.get("quantity", 1)),
            "price": raw_payload.get("price", raw_payload.get("offer_price", raw_payload.get("amount", "0.00"))),
            "currency": raw_payload.get("currency", "USD"),
            "text": raw_payload.get("text") or raw_payload.get("message") or raw_payload.get("utterance"),
        }
        return BuyerMessageV1.model_validate(mapped)


ADAPTER_REGISTRY = {
    "generic": GenericBuyerAdapter(),
}
