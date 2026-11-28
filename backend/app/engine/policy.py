"""Engine policy models, reason codes, and Decimal floor calculation."""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from enum import Enum

from pydantic import BaseModel, Field

CENT = Decimal("0.01")
HUNDRED = Decimal("100")


def q2(value: Decimal) -> Decimal:
    """Quantize a Decimal to 2 decimal places using standard half-up rounding."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def ceil_2dp(value: Decimal) -> Decimal:
    """Round a Decimal up to the nearest cent so floors never slip below margin."""
    return value.quantize(CENT, rounding=ROUND_CEILING)


class ReasonCode(str, Enum):
    """Authoritative machine-readable engine reason codes."""

    QUOTE_OPENED = "QUOTE_OPENED"
    OFFER_ACCEPTED = "OFFER_ACCEPTED"
    OFFER_ABOVE_LIST_ACCEPTED = "OFFER_ABOVE_LIST_ACCEPTED"
    FINAL_ROUND_ACCEPTED = "FINAL_ROUND_ACCEPTED"
    COUNTER_CONCESSION = "COUNTER_CONCESSION"
    BUNDLE_PROPOSED = "BUNDLE_PROPOSED"
    BUNDLE_ACCEPTED = "BUNDLE_ACCEPTED"
    BUNDLE_COUNTERED = "BUNDLE_COUNTERED"
    BELOW_FLOOR_FINAL_ROUND = "BELOW_FLOOR_FINAL_ROUND"
    MAX_ROUNDS_EXCEEDED = "MAX_ROUNDS_EXCEEDED"
    MANIPULATION_WALK_AWAY = "MANIPULATION_WALK_AWAY"
    BUYER_REJECTED = "BUYER_REJECTED"
    UNKNOWN_PRODUCT = "UNKNOWN_PRODUCT"
    INVALID_QUANTITY = "INVALID_QUANTITY"
    QUANTITY_EXCEEDS_LIMIT = "QUANTITY_EXCEEDS_LIMIT"
    INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"
    NON_POSITIVE_PRICE = "NON_POSITIVE_PRICE"
    BUNDLE_REJECTED = "BUNDLE_REJECTED"
    POLICY_CHECK_PASSED = "POLICY_CHECK_PASSED"


class PolicyCheck(BaseModel):
    """Result of an individual deterministic policy invariant check."""

    model_config = {"frozen": True}

    name: str
    passed: bool
    detail: str


class SellerPolicy(BaseModel):
    """Per-seller store policy controlling margins, discounts, rounds, and bundles."""

    model_config = {"frozen": True}

    margin_floor_pct: Decimal = Field(default=Decimal("15.00"), ge=Decimal("0"), lt=Decimal("100"))
    max_discount_pct: Decimal = Field(default=Decimal("25.00"), ge=Decimal("0"), lt=Decimal("100"))
    max_qty_per_buyer: int = Field(default=5, ge=1)
    max_rounds: int = Field(default=8, ge=1)
    bundle_enabled: bool = True
    bundle_discount_pct: Decimal = Field(default=Decimal("10.00"), ge=Decimal("0"), lt=Decimal("100"))
    free_shipping_threshold: Decimal = Field(default=Decimal("100.00"), ge=Decimal("0"))
    shipping_fee: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0"))
    shipping_cost: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0"))


class ProductSpec(BaseModel):
    """Catalog product specification using exact Decimal currency values."""

    model_config = {"frozen": True}

    id: str
    seller_id: str
    name: str
    description: str = ""
    list_price: Decimal = Field(gt=Decimal("0"))
    cost: Decimal = Field(ge=Decimal("0"))
    stock: int = Field(ge=0)
    min_margin_pct: Decimal = Field(default=Decimal("15.00"), ge=Decimal("0"), lt=Decimal("100"))
    bundle_partners: list[str] = Field(default_factory=list)


def effective_margin_floor_pct(product: ProductSpec, policy: SellerPolicy) -> Decimal:
    """Return the stricter of product min_margin_pct and seller margin_floor_pct."""
    return max(product.min_margin_pct, policy.margin_floor_pct)


def compute_unit_floor(product: ProductSpec, policy: SellerPolicy) -> Decimal:
    """Compute minimum allowed per-unit price via ceil(cost / (1 - floor_pct)) and max discount."""
    floor_pct = effective_margin_floor_pct(product, policy)
    margin_ratio = Decimal("1") - (floor_pct / HUNDRED)
    margin_floor_unit = ceil_2dp(product.cost / margin_ratio)
    discount_floor_unit = ceil_2dp(
        product.list_price * (Decimal("1") - (policy.max_discount_pct / HUNDRED))
    )
    return max(CENT, margin_floor_unit, discount_floor_unit)


def shipping_fee_for_subtotal(subtotal: Decimal, policy: SellerPolicy) -> Decimal:
    """Return shipping fee charged to buyer for a merchandise subtotal."""
    if subtotal >= policy.free_shipping_threshold:
        return Decimal("0.00")
    return q2(policy.shipping_fee)


def compute_order_floor(product: ProductSpec, qty: int, policy: SellerPolicy) -> Decimal:
    """Compute exact minimum merchandise subtotal for qty units so deal margin clears floor."""
    unit_floor = compute_unit_floor(product, policy)
    base_floor = unit_floor * qty

    floor_pct = effective_margin_floor_pct(product, policy)
    denom = Decimal("1") - (floor_pct / HUNDRED)
    total_cost_with_ship = (product.cost * qty) + policy.shipping_cost
    min_req_rev = ceil_2dp(total_cost_with_ship / denom)

    # Below free shipping threshold, shipping_fee contributes to revenue
    cand_below = max(CENT, min_req_rev - policy.shipping_fee)
    if cand_below < policy.free_shipping_threshold:
        ship_margin_floor = cand_below
    else:
        ship_margin_floor = max(policy.free_shipping_threshold, min_req_rev)

    return max(base_floor, ship_margin_floor)


def compute_deal_financials(
    *,
    merchandise_price: Decimal,
    list_total: Decimal,
    unit_cost_total: Decimal,
    policy: SellerPolicy,
) -> tuple[Decimal, Decimal, Decimal, Decimal, Decimal, Decimal]:
    """Return (shipping_fee, total_revenue, total_cost, profit, margin_pct, discount_pct)."""
    ship_fee = shipping_fee_for_subtotal(merchandise_price, policy)
    total_revenue = q2(merchandise_price + ship_fee)
    total_cost = q2(unit_cost_total + policy.shipping_cost)
    profit = q2(total_revenue - total_cost)
    if total_revenue > Decimal("0"):
        margin_pct = q2((profit / total_revenue) * HUNDRED)
    else:
        margin_pct = Decimal("0.00")
    if list_total > Decimal("0"):
        discount_pct = q2(((list_total - merchandise_price) / list_total) * HUNDRED)
    else:
        discount_pct = Decimal("0.00")
    return ship_fee, total_revenue, total_cost, profit, margin_pct, discount_pct


def check_deal_margin_and_discount(
    *,
    merchandise_price: Decimal,
    list_total: Decimal,
    unit_cost_total: Decimal,
    effective_floor_pct: Decimal,
    policy: SellerPolicy,
) -> tuple[bool, list[PolicyCheck]]:
    """Verify exact Decimal margin >= effective_floor_pct and discount <= max_discount_pct."""
    ship_fee, total_revenue, total_cost, profit, margin_pct, discount_pct = compute_deal_financials(
        merchandise_price=merchandise_price,
        list_total=list_total,
        unit_cost_total=unit_cost_total,
        policy=policy,
    )
    checks: list[PolicyCheck] = []

    rev_ok = total_revenue > Decimal("0") and merchandise_price > Decimal("0")
    checks.append(
        PolicyCheck(
            name="positive_revenue",
            passed=rev_ok,
            detail=f"Revenue ${total_revenue:.2f} (incl. shipping ${ship_fee:.2f}).",
        )
    )

    # Exact ratio comparison: profit * 100 >= effective_floor_pct * total_revenue
    margin_ok = rev_ok and (profit * HUNDRED >= effective_floor_pct * total_revenue)
    checks.append(
        PolicyCheck(
            name="margin_floor",
            passed=margin_ok,
            detail=(
                f"Margin {margin_pct:.2f}% vs floor {effective_floor_pct:.2f}% "
                f"(profit ${profit:.2f} / rev ${total_revenue:.2f})."
            ),
        )
    )

    discount_ok = (list_total - merchandise_price) * HUNDRED <= (
        policy.max_discount_pct * list_total
    )
    checks.append(
        PolicyCheck(
            name="max_discount",
            passed=discount_ok,
            detail=f"Discount {discount_pct:.2f}% vs max {policy.max_discount_pct:.2f}%.",
        )
    )

    return (rev_ok and margin_ok and discount_ok), checks
