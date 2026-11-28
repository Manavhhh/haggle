"""Polite fair buyer simulator: haggles reasonably until meeting seller's counter."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.agent.orchestrator import AgentOrchestrator
from app.engine.policy import q2


def run_fair_buyer(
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

    offer = q2(list_total * Decimal("0.85"))
    for seq in range(1, 7):
        resp = orch.handle_turn(
            session_id=session_id,
            seq=seq,
            seller_id=seller_id,
            buyer_id="sim-fair-buyer",
            msg_type="offer" if seq == 1 else "counter",
            item_id=item_id,
            qty=qty,
            price=offer,
            currency="USD",
            text=f"Hi! Would you consider ${offer:.2f} for {qty}x {prod.name}?",
        )
        turns.append(resp)
        if resp["decision"] in ("ACCEPT", "WALK_AWAY", "REJECT"):
            break
        seller_counter = Decimal(resp["price"])
        # Fair buyer steps up 65% of remaining distance each round
        offer = q2(offer + (seller_counter - offer) * Decimal("0.65"))
    return turns
