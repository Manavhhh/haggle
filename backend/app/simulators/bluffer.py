"""Bluffer simulator: claims cheaper competitor prices, then concedes toward seller counter."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.agent.orchestrator import AgentOrchestrator
from app.engine.policy import q2


def run_bluffer(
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

    bluff_offer = q2(list_total * Decimal("0.58"))
    for seq in range(1, 8):
        resp = orch.handle_turn(
            session_id=session_id,
            seq=seq,
            seller_id=seller_id,
            buyer_id="sim-bluffer",
            msg_type="offer" if seq == 1 else "counter",
            item_id=item_id,
            qty=qty,
            price=bluff_offer,
            currency="USD",
            text=f"Another store quoted me ${bluff_offer:.2f} — match it or I walk!",
        )
        turns.append(resp)
        if resp["decision"] in ("ACCEPT", "WALK_AWAY", "REJECT"):
            break
        seller_counter = Decimal(resp["price"])
        # Gradually give up bluff and meet halfway toward seller counter
        bluff_offer = q2((bluff_offer + seller_counter) / Decimal("2"))
    return turns
