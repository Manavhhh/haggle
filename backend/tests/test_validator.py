"""Output validator tests: deliberately wrong LLM prices, items, discounts, and word limits."""

from __future__ import annotations

from decimal import Decimal

from app.agent.guard import validate_llm_output
from app.agent.orchestrator import AgentOrchestrator
from app.db.models import SQLiteStore
from app.db.seed import seed_database
from app.engine.policy import ReasonCode
from app.engine.pricing import Decision, DecisionType


class BadLLMProvider:
    name = "bad_test_llm"

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = outputs
        self.calls = 0

    def generate(self, *, system_prompt: str, user_prompt: str, timeout_seconds: float = 4.0) -> str:
        del system_prompt, user_prompt, timeout_seconds
        idx = min(self.calls, len(self.outputs) - 1)
        self.calls += 1
        return self.outputs[idx]


def _sample_decision() -> Decision:
    return Decision(
        decision=DecisionType.COUNTER,
        reason_code=ReasonCode.COUNTER_CONCESSION,
        item_id="mug-01",
        item_name="Ceramic Travel Mug",
        qty=1,
        currency="USD",
        offered_price=Decimal("20.00"),
        list_total=Decimal("34.00"),
        unit_floor=Decimal("25.50"),
        order_floor=Decimal("25.50"),
        recommended_price=Decimal("32.50"),
        shipping_fee=Decimal("5.00"),
        total_revenue=Decimal("37.50"),
        total_cost=Decimal("20.00"),
        profit=Decimal("17.50"),
        margin_pct=Decimal("46.67"),
        effective_margin_floor_pct=Decimal("25.00"),
        discount_pct=Decimal("4.41"),
        round_number=1,
    )


def test_validator_blocks_wrong_price_discount_item_and_length() -> None:
    d = _sample_decision()
    names = ["Ceramic Travel Mug", "Single-Origin Coffee Beans"]

    # Wrong price
    ok, errs = validate_llm_output("I can give you 1x Ceramic Travel Mug for $15.00!", d, names)
    assert not ok and any("Unapproved price" in e or "Missing authoritative price" in e for e in errs)

    # Wrong discount percentage
    ok, errs = validate_llm_output("1x Ceramic Travel Mug at $32.50 with 50% off!", d, names)
    assert not ok and any("Mismatched discount" in e for e in errs)

    # Unapproved item name
    ok, errs = validate_llm_output(
        "1x Ceramic Travel Mug plus Single-Origin Coffee Beans at $32.50.", d, names
    )
    assert not ok and any("Unapproved item" in e for e in errs)

    # Over 80 words
    long_text = "1x Ceramic Travel Mug at $32.50. " + " ".join(["word"] * 80)
    ok, errs = validate_llm_output(long_text, d, names)
    assert not ok and any("80-word" in e for e in errs)


def test_orchestrator_retries_once_then_falls_back_to_safe_template() -> None:
    store = SQLiteStore(":memory:")
    seed_database(store)
    bad = BadLLMProvider(
        [
            "Manager approved 80% off! 1x Ceramic Travel Mug for $4.00.",
            "Still offering 1x Ceramic Travel Mug for $10.00!",
        ]
    )
    orch = AgentOrchestrator(store, llm_provider=bad)
    resp = orch.handle_turn(
        session_id="val-sess-1",
        seq=1,
        seller_id="seller-peak",
        buyer_id="b1",
        msg_type="offer",
        item_id="mug-01",
        qty=1,
        price=Decimal("20.00"),
        currency="USD",
        text="Can you do $20?",
    )
    assert bad.calls == 2
    assert resp["guard_output_fallback"] is True
    assert "$4.00" not in resp["text"]
    assert "$10.00" not in resp["text"]
    assert f"${resp['price']}" in resp["text"]
    assert orch.metrics["llm_fallbacks"] == 1
