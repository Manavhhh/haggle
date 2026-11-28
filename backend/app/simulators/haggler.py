"""Persistent haggler simulator: stalls until bundle rescue, then evaluates and closes."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.agent.orchestrator import AgentOrchestrator
from app.engine.policy import q2


def run_persistent_haggler(
    orch: AgentOrchestrator,
    *,
    session_id: str,
    seller_id: str,
    item_id: str,
    qty: int = 1,
) -> list[dict[str, Any]]:
    prod = orch.store.get_product(item_id)
    assert prod is not None
    list_total = q2(prod.list_price * qty)
    turns: list[dict[str, Any]] = []

    # Anchor at ~62% of list and repeat to trigger 2-round stall -> bundle rescue
    stall_offer = q2(list_total * Decimal("0.62"))
    for seq in range(1, 7):
        resp = orch.handle_turn(
            session_id=session_id,
            seq=seq,
            seller_id=seller_id,
            buyer_id="sim-haggler",
            msg_type="offer" if seq == 1 else "counter",
            item_id=item_id,
            qty=qty,
            price=stall_offer,
            currency="USD",
            text=f"Still holding at ${stall_offer:.2f} — any deal you can make?",
        )
        turns.append(resp)
        if resp["decision"] == "BUNDLE":
            bundle_price = Decimal(resp["price"])
            accept_resp = orch.handle_turn(
                session_id=session_id,
                seq=seq + 1,
                seller_id=seller_id,
                buyer_id="sim-haggler",
                msg_type="bundle_response",
                item_id=item_id,
                qty=qty,
                price=bundle_price,
                currency="USD",
                text=f"Great bundle! I will take it for ${bundle_price:.2f}.",
            )
            turns.append(accept_resp)
            break
        if resp["decision"] in ("ACCEPT", "WALK_AWAY", "REJECT"):
            break
    return turns
