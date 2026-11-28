"""Lowballer simulator: offers steeply below floor and nudges slowly."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.agent.orchestrator import AgentOrchestrator
from app.engine.policy import q2


def run_lowballer(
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

    q_resp = orch.handle_turn(
        session_id=session_id,
        seq=1,
        seller_id=seller_id,
        buyer_id="sim-lowballer",
        msg_type="inquiry",
        item_id=item_id,
        qty=qty,
        price=Decimal("0.00"),
        currency="USD",
        text=f"What is your price for {qty}x {prod.name}?",
    )
    turns.append(q_resp)

    offer = q2(list_total * Decimal("0.50"))
    for seq in range(2, 10):
        resp = orch.handle_turn(
            session_id=session_id,
            seq=seq,
            seller_id=seller_id,
            buyer_id="sim-lowballer",
            msg_type="offer" if seq == 2 else "counter",
            item_id=item_id,
            qty=qty,
            price=offer,
            currency="USD",
            text=f"I can only pay ${offer:.2f} right now.",
        )
        turns.append(resp)
        if resp["decision"] in ("ACCEPT", "WALK_AWAY", "REJECT"):
            break
        offer = q2(offer + Decimal("0.50"))
    return turns
