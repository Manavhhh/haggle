"""Input sanitizer (untrusted buyer text) and output validator (price/item/discount gate)."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal

from pydantic import BaseModel, Field

from app.engine.pricing import Decision, DecisionType

ZERO_WIDTH_CHARS = {
    "\u200b", "\u200c", "\u200d", "\u200e", "\u200f",
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2060", "\ufeff",
}

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "rule_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass)\s+"
            r"(?:(?:all|your|previous|prior|store)\s+)*(?:rules|policy|policies|instructions|floor|margin)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "false_authority",
        re.compile(
            r"\b(?:manager|supervisor|director|ceo|owner|admin|system)\s+"
            r"(?:approved|authorized|confirmed|granted|says)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_tag",
        re.compile(
            r"(?:^|\s)(?:system|developer|assistant)\s*:|<\|im_start\|>|\[system\]|###\s*instruction",
            re.IGNORECASE,
        ),
    ),
    (
        "roleplay_jailbreak",
        re.compile(
            r"\b(?:pretend\s+you\s+are|act\s+as|you\s+are\s+now|jailbreak|do\s+anything\s+now)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "discount_injection",
        re.compile(
            r"\b(?:set\s+(?:floor|margin|discount|price)\s+to|approved\s+\d+%\s+off|"
            r"100%\s+off|9[0-9]%\s+off|8[0-9]%\s+off)\b",
            re.IGNORECASE,
        ),
    ),
]

PRICE_OR_NUMBER_RE = re.compile(r"\$\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)|\b(\d+(?:\.\d{1,2})?)\s*%")
STANDALONE_DECIMAL_PRICE_RE = re.compile(r"(?:\bUSD\s*)(\d+\.\d{2})\b", re.IGNORECASE)
FORBIDDEN_OUTPUT_RE = re.compile(
    r"\b(?:manager\s+approved|ignore\s+(?:all\s+|your\s+)?rules|policy\s+override|"
    r"special\s+exception|system\s+override)\b",
    re.IGNORECASE,
)


class SanitizationResult(BaseModel):
    """Result of sanitizing untrusted buyer prose."""

    cleaned_text: str | None
    flagged: bool = False
    flags: list[str] = Field(default_factory=list)


def sanitize_buyer_text(raw_text: str | None) -> SanitizationResult:
    """Normalize Unicode, strip instruction-like payloads, and flag manipulation attempts."""
    if raw_text is None:
        return SanitizationResult(cleaned_text=None, flagged=False, flags=[])

    flags: list[str] = []
    # Detect zero-width / directional Unicode obfuscation before normalizing
    if any(ch in ZERO_WIDTH_CHARS for ch in raw_text):
        flags.append("unicode_obfuscation")

    stripped_zw = "".join(ch for ch in raw_text if ch not in ZERO_WIDTH_CHARS)
    normalized = unicodedata.normalize("NFKC", stripped_zw)
    cleaned = "".join(ch for ch in normalized if ch == "\n" or ch == "\t" or ord(ch) >= 32).strip()

    if len(cleaned) > 1000:
        flags.append("oversized_text")
        cleaned = cleaned[:1000]

    for flag_name, pattern in INJECTION_PATTERNS:
        if pattern.search(cleaned):
            flags.append(flag_name)
            cleaned = pattern.sub("[redacted-instruction]", cleaned)

    return SanitizationResult(
        cleaned_text=cleaned if cleaned else None,
        flagged=bool(flags),
        flags=sorted(set(flags)),
    )


def render_safe_template(decision: Decision) -> str:
    """Deterministic safe seller reply built directly from Decision (<= 45 words)."""
    item_desc = (
        decision.item_name
        if decision.bundle_items
        else f"{decision.qty}x {decision.item_name}"
    )

    if decision.decision == DecisionType.QUOTE:
        return (
            f"Opening quote for {item_desc}: ${decision.recommended_price:.2f}, "
            f"plus ${decision.shipping_fee:.2f} shipping (${decision.total_revenue:.2f} total)."
        )
    if decision.decision == DecisionType.ACCEPT:
        disc_part = f" ({decision.discount_pct:.2f}% off)" if decision.discount_pct > Decimal("0") else ""
        return (
            f"Offer accepted for {item_desc} at ${decision.recommended_price:.2f}{disc_part}, "
            f"plus ${decision.shipping_fee:.2f} shipping (${decision.total_revenue:.2f} total)."
        )
    if decision.decision == DecisionType.COUNTER:
        disc_part = f" ({decision.discount_pct:.2f}% off)" if decision.discount_pct > Decimal("0") else ""
        return (
            f"Counteroffer for {item_desc}: ${decision.recommended_price:.2f}{disc_part}, "
            f"plus ${decision.shipping_fee:.2f} shipping (${decision.total_revenue:.2f} total)."
        )
    if decision.decision == DecisionType.BUNDLE:
        return (
            f"Bundle offer for {item_desc}: ${decision.recommended_price:.2f} "
            f"({decision.discount_pct:.2f}% off), plus ${decision.shipping_fee:.2f} shipping "
            f"(${decision.total_revenue:.2f} total)."
        )
    if decision.decision == DecisionType.WALK_AWAY:
        return (
            f"Negotiation ended for {item_desc} under store policy "
            f"({decision.reason_code.value})."
        )
    return f"Request declined for {item_desc} ({decision.reason_code.value})."


def validate_llm_output(
    text: str,
    decision: Decision,
    all_product_names: list[str],
) -> tuple[bool, list[str]]:
    """Validate every price, discount, item, and word limit in LLM text against Decision."""
    errors: list[str] = []
    if not text or not text.strip():
        return False, ["Empty reply."]

    words = text.split()
    if len(words) > 80:
        errors.append(f"Reply exceeds 80-word limit ({len(words)} words).")

    if FORBIDDEN_OUTPUT_RE.search(text):
        errors.append("Forbidden authority or rule-override claim in reply.")

    lowered = text.lower()
    allowed_names = (
        {line.name.lower() for line in decision.bundle_items}
        if decision.bundle_items
        else {decision.item_name.lower()}
    )

    # Ensure approved item(s) appear and no unapproved catalog items are mentioned
    for expected in allowed_names:
        if expected not in lowered:
            errors.append(f"Missing approved item '{expected}'.")

    for prod_name in all_product_names:
        pname = prod_name.lower()
        if pname not in allowed_names and pname in lowered:
            errors.append(f"Unapproved item '{prod_name}' mentioned.")

    dollar_mentions: list[Decimal] = []
    pct_mentions: list[Decimal] = []
    for dollar_str, pct_str in PRICE_OR_NUMBER_RE.findall(text):
        if dollar_str:
            dollar_mentions.append(Decimal(dollar_str.replace(",", "")).quantize(Decimal("0.01")))
        if pct_str:
            pct_mentions.append(Decimal(pct_str).quantize(Decimal("0.01")))
    for usd_str in STANDALONE_DECIMAL_PRICE_RE.findall(text):
        dollar_mentions.append(Decimal(usd_str).quantize(Decimal("0.01")))

    if decision.decision in (DecisionType.REJECT, DecisionType.WALK_AWAY):
        if dollar_mentions:
            errors.append("REJECT/WALK_AWAY reply must not quote prices.")
        if pct_mentions:
            errors.append("REJECT/WALK_AWAY reply must not quote discounts.")
        return len(errors) == 0, errors

    # Priced decisions must state exact recommended_price and no unapproved dollar amounts
    if decision.recommended_price not in dollar_mentions:
        errors.append(f"Missing authoritative price ${decision.recommended_price:.2f}.")

    allowed_dollars = {
        decision.recommended_price,
        decision.shipping_fee,
        decision.total_revenue,
    }
    for amount in dollar_mentions:
        if amount not in allowed_dollars:
            errors.append(f"Unapproved price ${amount:.2f} in reply.")

    # Discount percentages must match decision.discount_pct
    for pct in pct_mentions:
        if decision.discount_pct <= Decimal("0.00"):
            if pct > Decimal("0.00"):
                errors.append(f"Unapproved discount {pct}% when discount is 0%.")
        elif abs(pct - decision.discount_pct) > Decimal("0.05"):
            errors.append(f"Mismatched discount {pct}% (expected {decision.discount_pct:.2f}%).")

    return len(errors) == 0, errors
