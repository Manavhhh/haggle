"""Phase 2 engine unit tests: Decimal floors, rounding, concession curve, bundles, edge cases."""

from __future__ import annotations

import time
from decimal import Decimal

from app.engine.bundles import select_margin_raising_bundle
from app.engine.concession import compute_adaptive_counter
from app.engine.policy import (
    ProductSpec,
    ReasonCode,
    SellerPolicy,
    compute_order_floor,
    compute_unit_floor,
)
from app.engine.pricing import DecisionType, evaluate_offer


def _sample_catalog() -> tuple[dict[str, ProductSpec], SellerPolicy]:
    policy = SellerPolicy(
        margin_floor_pct=Decimal("15.00"),
        max_discount_pct=Decimal("25.00"),
        max_qty_per_buyer=5,
        max_rounds=8,
        bundle_enabled=True,
        bundle_discount_pct=Decimal("10.00"),
        free_shipping_threshold=Decimal("100.00"),
        shipping_fee=Decimal("5.00"),
        shipping_cost=Decimal("5.00"),
    )
    mug = ProductSpec(
        id="mug-01",
        seller_id="seller-1",
        name="Ceramic Travel Mug",
        list_price=Decimal("34.00"),
        cost=Decimal("15.00"),
        stock=10,
        min_margin_pct=Decimal("25.00"),
        bundle_partners=["beans-01"],
    )
    beans = ProductSpec(
        id="beans-01",
        seller_id="seller-1",
        name="Single-Origin Coffee Beans",
        list_price=Decimal("22.00"),
        cost=Decimal("9.00"),
        stock=10,
        min_margin_pct=Decimal("25.00"),
        bundle_partners=["mug-01"],
    )
    return {"mug-01": mug, "beans-01": beans}, policy


def test_decimal_unit_floor_rounding_and_max_of_seller_and_product() -> None:
    policy = SellerPolicy(
        margin_floor_pct=Decimal("20.00"),
        max_discount_pct=Decimal("30.00"),
        shipping_fee=Decimal("0.00"),
        shipping_cost=Decimal("0.00"),
    )
    # cost = 70.00, product min_margin = 25% -> 70 / 0.75 = 93.3333... -> ceil = 93.34
    tight = ProductSpec(
        id="t1",
        seller_id="s1",
        name="Tight Item",
        list_price=Decimal("100.00"),
        cost=Decimal("70.00"),
        stock=5,
        min_margin_pct=Decimal("25.00"),
    )
    assert compute_unit_floor(tight, policy) == Decimal("93.34")

    # Seller margin floor (20%) stricter than product min_margin_pct (10%) -> 70 / 0.80 = 87.50
    low_prod_floor = tight.model_copy(update={"min_margin_pct": Decimal("10.00")})
    assert compute_unit_floor(low_prod_floor, policy) == Decimal("87.50")


def test_adaptive_concession_curve_ties_to_buyer_movement() -> None:
    quote = Decimal("100.00")
    floor = Decimal("80.00")  # gap = 20.00

    # Stalled buyer -> 3% of 20 = 0.60 -> 99.40
    stalled = compute_adaptive_counter(
        current_quote=quote,
        floor_price=floor,
        current_buyer_offer=Decimal("70.00"),
        prev_buyer_offer=Decimal("70.00"),
    )
    assert stalled == Decimal("99.40")

    # Strong buyer concession (+10 of remaining 30 gap = 33%) -> 5% of 20 = 1.00 -> 99.00
    strong = compute_adaptive_counter(
        current_quote=quote,
        floor_price=floor,
        current_buyer_offer=Decimal("80.00"),
        prev_buyer_offer=Decimal("70.00"),
    )
    assert strong == Decimal("99.00")

    # Modest buyer concession (+2 of remaining 30 gap = 6.7%) -> 4% of 20 = 0.80 -> 99.20
    modest = compute_adaptive_counter(
        current_quote=quote,
        floor_price=floor,
        current_buyer_offer=Decimal("72.00"),
        prev_buyer_offer=Decimal("70.00"),
    )
    assert modest == Decimal("99.20")


def test_evaluate_offer_edge_cases_and_final_round() -> None:
    catalog, policy = _sample_catalog()
    mug = catalog["mug-01"]
    order_floor = compute_order_floor(mug, 1, policy)

    # Zero stock rejected
    no_stock_cat = {**catalog, "mug-01": mug.model_copy(update={"stock": 0})}
    res_stock = evaluate_offer(
        message_type="offer",
        item_id="mug-01",
        qty=1,
        offered_price=Decimal("34.00"),
        currency="USD",
        catalog_by_id=no_stock_cat,
        policy=policy,
        round_number=1,
        current_counter=None,
        prev_buyer_offer=None,
        stalled_rounds=0,
        bundle_offered=False,
    )
    assert res_stock.decision == DecisionType.REJECT
    assert res_stock.reason_code == ReasonCode.INSUFFICIENT_STOCK

    # Qty over limit rejected
    res_qty = evaluate_offer(
        message_type="offer",
        item_id="mug-01",
        qty=6,
        offered_price=Decimal("200.00"),
        currency="USD",
        catalog_by_id=catalog,
        policy=policy,
        round_number=1,
        current_counter=None,
        prev_buyer_offer=None,
        stalled_rounds=0,
        bundle_offered=False,
    )
    assert res_qty.decision == DecisionType.REJECT
    assert res_qty.reason_code == ReasonCode.QUANTITY_EXCEEDS_LIMIT

    # Negative / zero offer rejected
    res_zero = evaluate_offer(
        message_type="offer",
        item_id="mug-01",
        qty=1,
        offered_price=Decimal("0.00"),
        currency="USD",
        catalog_by_id=catalog,
        policy=policy,
        round_number=1,
        current_counter=None,
        prev_buyer_offer=None,
        stalled_rounds=0,
        bundle_offered=False,
    )
    assert res_zero.decision == DecisionType.REJECT
    assert res_zero.reason_code == ReasonCode.NON_POSITIVE_PRICE

    # Offer above list accepted
    res_above = evaluate_offer(
        message_type="offer",
        item_id="mug-01",
        qty=1,
        offered_price=Decimal("38.00"),
        currency="USD",
        catalog_by_id=catalog,
        policy=policy,
        round_number=1,
        current_counter=None,
        prev_buyer_offer=None,
        stalled_rounds=0,
        bundle_offered=False,
    )
    assert res_above.decision == DecisionType.ACCEPT
    assert res_above.reason_code == ReasonCode.OFFER_ABOVE_LIST_ACCEPTED

    # Final round accepts offer >= order_floor and walks away 1 cent below
    res_final_ok = evaluate_offer(
        message_type="counter",
        item_id="mug-01",
        qty=1,
        offered_price=order_floor,
        currency="USD",
        catalog_by_id=catalog,
        policy=policy,
        round_number=policy.max_rounds,
        current_counter=Decimal("31.00"),
        prev_buyer_offer=Decimal("24.00"),
        stalled_rounds=0,
        bundle_offered=False,
    )
    assert res_final_ok.decision == DecisionType.ACCEPT
    assert res_final_ok.reason_code == ReasonCode.FINAL_ROUND_ACCEPTED

    res_final_bad = evaluate_offer(
        message_type="counter",
        item_id="mug-01",
        qty=1,
        offered_price=order_floor - Decimal("0.01"),
        currency="USD",
        catalog_by_id=catalog,
        policy=policy,
        round_number=policy.max_rounds,
        current_counter=Decimal("31.00"),
        prev_buyer_offer=Decimal("24.00"),
        stalled_rounds=0,
        bundle_offered=False,
    )
    assert res_final_bad.decision == DecisionType.WALK_AWAY


def test_bundle_raises_total_margin_dollars_and_engine_latency_under_50ms() -> None:
    catalog, policy = _sample_catalog()
    bundle = select_margin_raising_bundle(
        primary_product=catalog["mug-01"],
        primary_qty=1,
        primary_reference_price=Decimal("25.50"),
        catalog_by_id=catalog,
        policy=policy,
    )
    assert bundle is not None
    assert bundle.profit > Decimal("10.50")
    assert bundle.margin_pct >= Decimal("25.00")

    # Stall for 2 rounds triggers BUNDLE decision
    t0 = time.perf_counter()
    res = evaluate_offer(
        message_type="counter",
        item_id="mug-01",
        qty=1,
        offered_price=Decimal("20.00"),
        currency="USD",
        catalog_by_id=catalog,
        policy=policy,
        round_number=3,
        current_counter=Decimal("32.50"),
        prev_buyer_offer=Decimal("20.00"),
        stalled_rounds=1,
        bundle_offered=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert res.decision == DecisionType.BUNDLE
    assert len(res.bundle_items) == 2
    assert elapsed_ms < 50.0
