"""Adaptive 3-5% remaining-gap concession curve tied to buyer movement."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from app.engine.policy import CENT


def compute_adaptive_counter(
    *,
    current_quote: Decimal,
    floor_price: Decimal,
    current_buyer_offer: Decimal,
    prev_buyer_offer: Decimal | None,
) -> Decimal:
    """Concede 3-5% of the remaining gap per round, clamped >= floor_price."""
    if current_quote <= floor_price:
        return floor_price

    gap = current_quote - floor_price

    if prev_buyer_offer is None or current_buyer_offer <= prev_buyer_offer:
        # Buyer stalled or moved backwards -> smaller 3% concession
        rate = Decimal("0.03")
    else:
        buyer_move = current_buyer_offer - prev_buyer_offer
        remaining_from_prev = max(CENT, current_quote - prev_buyer_offer)
        move_ratio = buyer_move / remaining_from_prev
        if move_ratio >= Decimal("0.20"):
            # Buyer conceded meaningfully -> larger 5% concession
            rate = Decimal("0.05")
        else:
            # Modest buyer concession -> 4% concession
            rate = Decimal("0.04")

    raw_step = (gap * rate).quantize(CENT, rounding=ROUND_HALF_UP)
    step = max(CENT, raw_step)
    return max(floor_price, current_quote - step)
