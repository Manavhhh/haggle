"""Bundle partner selection that increases total profit while clearing every floor."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel

from app.engine.policy import (
    CENT,
    HUNDRED,
    ProductSpec,
    SellerPolicy,
    ceil_2dp,
    check_deal_margin_and_discount,
    compute_deal_financials,
    compute_unit_floor,
    effective_margin_floor_pct,
    q2,
)


class BundleLine(BaseModel):
    """Single item line inside a proposed or accepted bundle."""

    model_config = {"frozen": True}

    item_id: str
    name: str
    qty: int
    list_price: Decimal
    unit_floor: Decimal


class BundleProposal(BaseModel):
    """Validated bundle proposal computed by the deterministic engine."""

    model_config = {"frozen": True}

    lines: list[BundleLine]
    list_total: Decimal
    bundle_price: Decimal
    bundle_floor: Decimal
    effective_floor_pct: Decimal
    unit_cost_total: Decimal
    shipping_fee: Decimal
    total_revenue: Decimal
    total_cost: Decimal
    profit: Decimal
    margin_pct: Decimal
    discount_pct: Decimal


def compute_bundle_floor(
    products: list[tuple[ProductSpec, int]],
    policy: SellerPolicy,
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Return (list_total, unit_cost_total, effective_floor_pct, bundle_floor)."""
    list_total = q2(sum((p.list_price * q for p, q in products), Decimal("0.00")))
    unit_cost_total = q2(sum((p.cost * q for p, q in products), Decimal("0.00")))
    eff_floor_pct = max(effective_margin_floor_pct(p, policy) for p, _ in products)

    sum_unit_floors = q2(sum((compute_unit_floor(p, policy) * q for p, q in products), Decimal("0.00")))
    disc_floor = ceil_2dp(list_total * (Decimal("1") - (policy.max_discount_pct / HUNDRED)))

    denom = Decimal("1") - (eff_floor_pct / HUNDRED)
    min_req_rev = ceil_2dp((unit_cost_total + policy.shipping_cost) / denom)
    cand_below = max(CENT, min_req_rev - policy.shipping_fee)
    if cand_below < policy.free_shipping_threshold:
        ship_floor = cand_below
    else:
        ship_floor = max(policy.free_shipping_threshold, min_req_rev)

    bundle_floor = max(sum_unit_floors, disc_floor, ship_floor)
    return list_total, unit_cost_total, eff_floor_pct, bundle_floor


def select_margin_raising_bundle(
    *,
    primary_product: ProductSpec,
    primary_qty: int,
    primary_reference_price: Decimal,
    catalog_by_id: dict[str, ProductSpec],
    policy: SellerPolicy,
) -> BundleProposal | None:
    """Pick a partner product raising total margin dollars and clearing all floors."""
    if not policy.bundle_enabled or not primary_product.bundle_partners:
        return None

    _, _, _, single_profit, _, _ = compute_deal_financials(
        merchandise_price=primary_reference_price,
        list_total=q2(primary_product.list_price * primary_qty),
        unit_cost_total=q2(primary_product.cost * primary_qty),
        policy=policy,
    )

    best: BundleProposal | None = None
    for partner_id in sorted(primary_product.bundle_partners):
        partner = catalog_by_id.get(partner_id)
        if partner is None or partner.id == primary_product.id or partner.stock < 1:
            continue
        if partner.seller_id != primary_product.seller_id:
            continue

        pairs = [(primary_product, primary_qty), (partner, 1)]
        list_total, unit_cost_total, eff_floor_pct, bundle_floor = compute_bundle_floor(
            pairs, policy
        )
        if bundle_floor > list_total:
            continue

        # Target configured bundle discount, clamped safely above bundle_floor
        target_price = ceil_2dp(
            list_total * (Decimal("1") - (policy.bundle_discount_pct / HUNDRED))
        )
        bundle_price = max(bundle_floor, target_price)
        if bundle_price > list_total:
            bundle_price = bundle_floor

        ok, _ = check_deal_margin_and_discount(
            merchandise_price=bundle_price,
            list_total=list_total,
            unit_cost_total=unit_cost_total,
            effective_floor_pct=eff_floor_pct,
            policy=policy,
        )
        if not ok:
            # Bump to regime-B shipping-waived floor if free-shipping notch occurred
            denom = Decimal("1") - (eff_floor_pct / HUNDRED)
            bundle_price = max(bundle_floor, ceil_2dp((unit_cost_total + policy.shipping_cost) / denom))
            ok, _ = check_deal_margin_and_discount(
                merchandise_price=bundle_price,
                list_total=list_total,
                unit_cost_total=unit_cost_total,
                effective_floor_pct=eff_floor_pct,
                policy=policy,
            )
            if not ok:
                continue

        ship_fee, total_rev, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
            merchandise_price=bundle_price,
            list_total=list_total,
            unit_cost_total=unit_cost_total,
            policy=policy,
        )

        # Must raise total margin dollars relative to single-item deal
        if profit <= single_profit:
            continue

        candidate = BundleProposal(
            lines=[
                BundleLine(
                    item_id=primary_product.id,
                    name=primary_product.name,
                    qty=primary_qty,
                    list_price=primary_product.list_price,
                    unit_floor=compute_unit_floor(primary_product, policy),
                ),
                BundleLine(
                    item_id=partner.id,
                    name=partner.name,
                    qty=1,
                    list_price=partner.list_price,
                    unit_floor=compute_unit_floor(partner, policy),
                ),
            ],
            list_total=list_total,
            bundle_price=bundle_price,
            bundle_floor=bundle_floor,
            effective_floor_pct=eff_floor_pct,
            unit_cost_total=unit_cost_total,
            shipping_fee=ship_fee,
            total_revenue=total_rev,
            total_cost=total_cost,
            profit=profit,
            margin_pct=margin_pct,
            discount_pct=discount_pct,
        )
        if best is None or candidate.profit > best.profit:
            best = candidate

    return best
