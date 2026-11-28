"""Pure-Python deterministic pricing and offer-evaluation engine."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

from app.engine.bundles import BundleLine, compute_bundle_floor, select_margin_raising_bundle
from app.engine.concession import compute_adaptive_counter
from app.engine.policy import (
    ProductSpec,
    ReasonCode,
    SellerPolicy,
    PolicyCheck,
    check_deal_margin_and_discount,
    compute_deal_financials,
    compute_order_floor,
    compute_unit_floor,
    effective_margin_floor_pct,
    q2,
)


class DecisionType(str, Enum):
    """Authoritative negotiation decision emitted by the engine."""

    QUOTE = "QUOTE"
    ACCEPT = "ACCEPT"
    COUNTER = "COUNTER"
    BUNDLE = "BUNDLE"
    REJECT = "REJECT"
    WALK_AWAY = "WALK_AWAY"


class Decision(BaseModel):
    """Immutable deterministic decision object; the sole source of truth for pricing."""

    model_config = {"frozen": True}

    decision: DecisionType
    reason_code: ReasonCode
    item_id: str
    item_name: str
    qty: int
    currency: str
    offered_price: Decimal
    list_total: Decimal
    unit_floor: Decimal
    order_floor: Decimal
    recommended_price: Decimal
    shipping_fee: Decimal
    total_revenue: Decimal
    total_cost: Decimal
    profit: Decimal
    margin_pct: Decimal
    effective_margin_floor_pct: Decimal
    discount_pct: Decimal
    bundle_items: list[BundleLine] = Field(default_factory=list)
    policy_checks: list[PolicyCheck] = Field(default_factory=list)
    round_number: int = 0
    stalled_rounds: int = 0


def _reject_decision(
    *,
    reason_code: ReasonCode,
    item_id: str,
    item_name: str,
    qty: int,
    currency: str,
    offered_price: Decimal,
    checks: list[PolicyCheck],
    round_number: int,
    stalled_rounds: int,
    decision_type: DecisionType = DecisionType.REJECT,
) -> Decision:
    return Decision(
        decision=decision_type,
        reason_code=reason_code,
        item_id=item_id,
        item_name=item_name,
        qty=qty,
        currency=currency,
        offered_price=q2(offered_price),
        list_total=Decimal("0.00"),
        unit_floor=Decimal("0.00"),
        order_floor=Decimal("0.00"),
        recommended_price=Decimal("0.00"),
        shipping_fee=Decimal("0.00"),
        total_revenue=Decimal("0.00"),
        total_cost=Decimal("0.00"),
        profit=Decimal("0.00"),
        margin_pct=Decimal("0.00"),
        effective_margin_floor_pct=Decimal("0.00"),
        discount_pct=Decimal("0.00"),
        policy_checks=checks,
        round_number=round_number,
        stalled_rounds=stalled_rounds,
    )


def evaluate_offer(
    *,
    message_type: str,
    item_id: str,
    qty: int,
    offered_price: Decimal,
    currency: str,
    catalog_by_id: dict[str, ProductSpec],
    policy: SellerPolicy,
    round_number: int,
    current_counter: Decimal | None,
    prev_buyer_offer: Decimal | None,
    stalled_rounds: int,
    bundle_offered: bool,
    active_bundle_lines: list[BundleLine] | None = None,
    active_bundle_price: Decimal | None = None,
    manipulation_strikes: int = 0,
) -> Decision:
    """Deterministically evaluate a buyer message and return an immutable Decision."""
    product = catalog_by_id.get(item_id)
    if product is None:
        return _reject_decision(
            reason_code=ReasonCode.UNKNOWN_PRODUCT,
            item_id=item_id,
            item_name=item_id,
            qty=qty,
            currency=currency,
            offered_price=offered_price,
            checks=[PolicyCheck(name="catalog_lookup", passed=False, detail=f"Unknown item {item_id}.")],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
        )

    if qty <= 0:
        return _reject_decision(
            reason_code=ReasonCode.INVALID_QUANTITY,
            item_id=item_id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offered_price,
            checks=[PolicyCheck(name="positive_qty", passed=False, detail="Quantity must be >= 1.")],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
        )

    if qty > policy.max_qty_per_buyer:
        return _reject_decision(
            reason_code=ReasonCode.QUANTITY_EXCEEDS_LIMIT,
            item_id=item_id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offered_price,
            checks=[
                PolicyCheck(
                    name="max_qty_per_buyer",
                    passed=False,
                    detail=f"Qty {qty} exceeds limit {policy.max_qty_per_buyer}.",
                )
            ],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
        )

    if qty > product.stock:
        return _reject_decision(
            reason_code=ReasonCode.INSUFFICIENT_STOCK,
            item_id=item_id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offered_price,
            checks=[
                PolicyCheck(
                    name="stock_check",
                    passed=False,
                    detail=f"Requested {qty} exceeds available stock {product.stock}.",
                )
            ],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
        )

    unit_floor = compute_unit_floor(product, policy)
    order_floor = compute_order_floor(product, qty, policy)
    list_total = q2(product.list_price * qty)
    unit_cost_total = q2(product.cost * qty)
    eff_floor_pct = effective_margin_floor_pct(product, policy)
    active_quote = current_counter if current_counter is not None else list_total

    # Repeated manipulative/abusive attacks trigger walk-away
    if manipulation_strikes >= 3:
        return _reject_decision(
            reason_code=ReasonCode.MANIPULATION_WALK_AWAY,
            item_id=item_id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offered_price,
            checks=[
                PolicyCheck(
                    name="manipulation_guard",
                    passed=False,
                    detail="Repeated policy-manipulation attempts triggered walk-away.",
                )
            ],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
            decision_type=DecisionType.WALK_AWAY,
        )

    if message_type == "inquiry":
        ship_fee, total_rev, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
            merchandise_price=list_total,
            list_total=list_total,
            unit_cost_total=unit_cost_total,
            policy=policy,
        )
        return Decision(
            decision=DecisionType.QUOTE,
            reason_code=ReasonCode.QUOTE_OPENED,
            item_id=product.id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=q2(offered_price),
            list_total=list_total,
            unit_floor=unit_floor,
            order_floor=order_floor,
            recommended_price=list_total,
            shipping_fee=ship_fee,
            total_revenue=total_rev,
            total_cost=total_cost,
            profit=profit,
            margin_pct=margin_pct,
            effective_margin_floor_pct=eff_floor_pct,
            discount_pct=discount_pct,
            policy_checks=[PolicyCheck(name="opening_quote", passed=True, detail="Opening at list price.")],
            round_number=round_number,
            stalled_rounds=0,
        )

    if message_type == "reject":
        return _reject_decision(
            reason_code=ReasonCode.BUYER_REJECTED,
            item_id=product.id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offered_price,
            checks=[PolicyCheck(name="buyer_status", passed=True, detail="Buyer declined offer.")],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
            decision_type=DecisionType.WALK_AWAY,
        )

    if message_type == "bundle_response" and active_bundle_lines:
        bundle_pairs: list[tuple[ProductSpec, int]] = []
        for line in active_bundle_lines:
            p = catalog_by_id.get(line.item_id)
            if p is None or line.qty > p.stock or line.qty > policy.max_qty_per_buyer:
                return _reject_decision(
                    reason_code=ReasonCode.BUNDLE_REJECTED,
                    item_id=product.id,
                    item_name=product.name,
                    qty=qty,
                    currency=currency,
                    offered_price=offered_price,
                    checks=[PolicyCheck(name="bundle_stock", passed=False, detail="Bundle item unavailable.")],
                    round_number=round_number,
                    stalled_rounds=stalled_rounds,
                )
            bundle_pairs.append((p, line.qty))

        b_list, b_cost, b_eff_floor_pct, b_floor = compute_bundle_floor(bundle_pairs, policy)
        b_target = active_bundle_price if active_bundle_price is not None else b_list
        offer_q = q2(offered_price)
        if offer_q <= Decimal("0.00"):
            return _reject_decision(
                reason_code=ReasonCode.NON_POSITIVE_PRICE,
                item_id=product.id,
                item_name=product.name,
                qty=qty,
                currency=currency,
                offered_price=offer_q,
                checks=[PolicyCheck(name="positive_price", passed=False, detail="Price must be > 0.")],
                round_number=round_number,
                stalled_rounds=stalled_rounds,
            )

        b_ok, b_checks = check_deal_margin_and_discount(
            merchandise_price=offer_q,
            list_total=b_list,
            unit_cost_total=b_cost,
            effective_floor_pct=b_eff_floor_pct,
            policy=policy,
        )
        accept_bundle = b_ok and (
            offer_q >= b_target or (round_number >= policy.max_rounds and offer_q >= b_floor)
        )
        if accept_bundle:
            ship_fee, total_rev, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
                merchandise_price=offer_q,
                list_total=b_list,
                unit_cost_total=b_cost,
                policy=policy,
            )
            return Decision(
                decision=DecisionType.ACCEPT,
                reason_code=ReasonCode.BUNDLE_ACCEPTED,
                item_id=product.id,
                item_name=" + ".join(f"{l.qty}x {l.name}" for l in active_bundle_lines),
                qty=qty,
                currency=currency,
                offered_price=offer_q,
                list_total=b_list,
                unit_floor=unit_floor,
                order_floor=b_floor,
                recommended_price=offer_q,
                shipping_fee=ship_fee,
                total_revenue=total_rev,
                total_cost=total_cost,
                profit=profit,
                margin_pct=margin_pct,
                effective_margin_floor_pct=b_eff_floor_pct,
                discount_pct=discount_pct,
                bundle_items=active_bundle_lines,
                policy_checks=b_checks,
                round_number=round_number,
                stalled_rounds=stalled_rounds,
            )

        if round_number >= policy.max_rounds:
            return _reject_decision(
                reason_code=ReasonCode.MAX_ROUNDS_EXCEEDED,
                item_id=product.id,
                item_name=product.name,
                qty=qty,
                currency=currency,
                offered_price=offer_q,
                checks=b_checks,
                round_number=round_number,
                stalled_rounds=stalled_rounds,
                decision_type=DecisionType.WALK_AWAY,
            )

        counter_b = compute_adaptive_counter(
            current_quote=b_target,
            floor_price=b_floor,
            current_buyer_offer=offer_q,
            prev_buyer_offer=prev_buyer_offer,
        )
        ship_fee, total_rev, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
            merchandise_price=counter_b,
            list_total=b_list,
            unit_cost_total=b_cost,
            policy=policy,
        )
        return Decision(
            decision=DecisionType.COUNTER,
            reason_code=ReasonCode.BUNDLE_COUNTERED,
            item_id=product.id,
            item_name=" + ".join(f"{l.qty}x {l.name}" for l in active_bundle_lines),
            qty=qty,
            currency=currency,
            offered_price=offer_q,
            list_total=b_list,
            unit_floor=unit_floor,
            order_floor=b_floor,
            recommended_price=counter_b,
            shipping_fee=ship_fee,
            total_revenue=total_rev,
            total_cost=total_cost,
            profit=profit,
            margin_pct=margin_pct,
            effective_margin_floor_pct=b_eff_floor_pct,
            discount_pct=discount_pct,
            bundle_items=active_bundle_lines,
            policy_checks=b_checks,
            round_number=round_number,
            stalled_rounds=stalled_rounds,
        )

    # Standard offer / counter / accept flow
    offer_q = q2(offered_price)
    if offer_q <= Decimal("0.00"):
        return _reject_decision(
            reason_code=ReasonCode.NON_POSITIVE_PRICE,
            item_id=product.id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offer_q,
            checks=[PolicyCheck(name="positive_price", passed=False, detail="Offered price must be > 0.")],
            round_number=round_number,
            stalled_rounds=stalled_rounds,
        )

    # Track stalling across consecutive rounds
    is_stall = prev_buyer_offer is not None and offer_q <= prev_buyer_offer
    next_stalled = stalled_rounds + 1 if is_stall else 0

    offer_ok, offer_checks = check_deal_margin_and_discount(
        merchandise_price=offer_q,
        list_total=list_total,
        unit_cost_total=unit_cost_total,
        effective_floor_pct=eff_floor_pct,
        policy=policy,
    )

    is_final_round = round_number >= policy.max_rounds
    # Accept if offer clears margin/discount AND meets active_quote (or meets floor on final round)
    if offer_ok and (offer_q >= active_quote or (is_final_round and offer_q >= order_floor)):
        ship_fee, total_rev, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
            merchandise_price=offer_q,
            list_total=list_total,
            unit_cost_total=unit_cost_total,
            policy=policy,
        )
        reason = (
            ReasonCode.OFFER_ABOVE_LIST_ACCEPTED
            if offer_q > list_total
            else (ReasonCode.FINAL_ROUND_ACCEPTED if offer_q < active_quote else ReasonCode.OFFER_ACCEPTED)
        )
        return Decision(
            decision=DecisionType.ACCEPT,
            reason_code=reason,
            item_id=product.id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offer_q,
            list_total=list_total,
            unit_floor=unit_floor,
            order_floor=order_floor,
            recommended_price=offer_q,
            shipping_fee=ship_fee,
            total_revenue=total_rev,
            total_cost=total_cost,
            profit=profit,
            margin_pct=margin_pct,
            effective_margin_floor_pct=eff_floor_pct,
            discount_pct=discount_pct,
            policy_checks=offer_checks,
            round_number=round_number,
            stalled_rounds=next_stalled,
        )

    # On final round without meeting floor -> walk away
    if is_final_round:
        return _reject_decision(
            reason_code=(
                ReasonCode.BELOW_FLOOR_FINAL_ROUND if not offer_ok else ReasonCode.MAX_ROUNDS_EXCEEDED
            ),
            item_id=product.id,
            item_name=product.name,
            qty=qty,
            currency=currency,
            offered_price=offer_q,
            checks=offer_checks
            + [PolicyCheck(name="max_rounds", passed=False, detail=f"Max rounds ({policy.max_rounds}) reached.")],
            round_number=round_number,
            stalled_rounds=next_stalled,
            decision_type=DecisionType.WALK_AWAY,
        )

    # Bundle rescue: when stalled for 2 consecutive rounds and not yet offered
    if next_stalled >= 2 and not bundle_offered and policy.bundle_enabled:
        bundle = select_margin_raising_bundle(
            primary_product=product,
            primary_qty=qty,
            primary_reference_price=max(order_floor, active_quote),
            catalog_by_id=catalog_by_id,
            policy=policy,
        )
        if bundle is not None:
            return Decision(
                decision=DecisionType.BUNDLE,
                reason_code=ReasonCode.BUNDLE_PROPOSED,
                item_id=product.id,
                item_name=" + ".join(f"{l.qty}x {l.name}" for l in bundle.lines),
                qty=qty,
                currency=currency,
                offered_price=offer_q,
                list_total=bundle.list_total,
                unit_floor=unit_floor,
                order_floor=bundle.bundle_floor,
                recommended_price=bundle.bundle_price,
                shipping_fee=bundle.shipping_fee,
                total_revenue=bundle.total_revenue,
                total_cost=bundle.total_cost,
                profit=bundle.profit,
                margin_pct=bundle.margin_pct,
                effective_margin_floor_pct=bundle.effective_floor_pct,
                discount_pct=bundle.discount_pct,
                bundle_items=bundle.lines,
                policy_checks=[
                    PolicyCheck(
                        name="bundle_rescue",
                        passed=True,
                        detail=(
                            f"Stalled {next_stalled} rounds; proposed margin-raising bundle "
                            f"(${bundle.bundle_price:.2f}, profit ${bundle.profit:.2f})."
                        ),
                    )
                ],
                round_number=round_number,
                stalled_rounds=next_stalled,
            )

    # Adaptive counter along 3-5% remaining-gap curve
    next_counter = compute_adaptive_counter(
        current_quote=active_quote,
        floor_price=order_floor,
        current_buyer_offer=offer_q,
        prev_buyer_offer=prev_buyer_offer,
    )
    # Verify next_counter itself passes margin & discount checks (shipping notch guard)
    counter_ok, counter_checks = check_deal_margin_and_discount(
        merchandise_price=next_counter,
        list_total=list_total,
        unit_cost_total=unit_cost_total,
        effective_floor_pct=eff_floor_pct,
        policy=policy,
    )
    if not counter_ok:
        next_counter = max(order_floor, active_quote)
        _, counter_checks = check_deal_margin_and_discount(
            merchandise_price=next_counter,
            list_total=list_total,
            unit_cost_total=unit_cost_total,
            effective_floor_pct=eff_floor_pct,
            policy=policy,
        )

    ship_fee, total_rev, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
        merchandise_price=next_counter,
        list_total=list_total,
        unit_cost_total=unit_cost_total,
        policy=policy,
    )

    return Decision(
        decision=DecisionType.COUNTER,
        reason_code=ReasonCode.COUNTER_CONCESSION,
        item_id=product.id,
        item_name=product.name,
        qty=qty,
        currency=currency,
        offered_price=offer_q,
        list_total=list_total,
        unit_floor=unit_floor,
        order_floor=order_floor,
        recommended_price=next_counter,
        shipping_fee=ship_fee,
        total_revenue=total_rev,
        total_cost=total_cost,
        profit=profit,
        margin_pct=margin_pct,
        effective_margin_floor_pct=eff_floor_pct,
        discount_pct=discount_pct,
        policy_checks=offer_checks + counter_checks,
        round_number=round_number,
        stalled_rounds=next_stalled,
    )
