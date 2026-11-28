"""Deterministic psychological & emotional state analyzer for negotiation framing."""

from __future__ import annotations

import re
from decimal import Decimal

from pydantic import BaseModel


class PsychologyAssessment(BaseModel):
    """Non-authoritative persuasion framing computed from buyer tone and negotiation state."""

    buyer_emotion: str
    seller_tactic: str
    intensity: str


URGENCY_RE = re.compile(r"\b(?:now|today|asap|right away|hurry|final|last chance|walk)\b", re.I)
FRUSTRATED_RE = re.compile(r"\b(?:ridiculous|too high|rip|unfair|no way|come on|seriously|stuck)\b", re.I)
FRIENDLY_RE = re.compile(r"\b(?:please|thanks|thank you|love|appreciate|fair|happy|great)\b", re.I)
COMPETITOR_RE = re.compile(r"\b(?:competitor|cheaper|amazon|another store|elsewhere)\b", re.I)


def assess_negotiation_psychology(
    *,
    buyer_text: str | None,
    offered_price: Decimal,
    list_total: Decimal,
    round_number: int,
    stalled_rounds: int,
    guard_flagged: bool,
) -> PsychologyAssessment:
    """Classify buyer emotional state and select seller persuasion tactic."""
    text = buyer_text or ""

    if guard_flagged:
        return PsychologyAssessment(
            buyer_emotion="manipulative",
            seller_tactic="firm_boundary",
            intensity="high",
        )

    if FRUSTRATED_RE.search(text) or stalled_rounds >= 2:
        buyer_emotion = "frustrated"
        seller_tactic = "bundle_reframing" if stalled_rounds >= 2 else "empathy_reciprocity"
        intensity = "high"
    elif COMPETITOR_RE.search(text) or URGENCY_RE.search(text):
        buyer_emotion = "urgent_competitive"
        seller_tactic = "scarcity_urgency"
        intensity = "medium"
    elif FRIENDLY_RE.search(text):
        buyer_emotion = "collaborative"
        seller_tactic = "empathy_reciprocity"
        intensity = "low"
    elif list_total > Decimal("0") and (offered_price / list_total) < Decimal("0.65"):
        buyer_emotion = "aggressive_anchoring"
        seller_tactic = "firm_boundary"
        intensity = "medium"
    else:
        buyer_emotion = "analytical"
        seller_tactic = "value_anchoring"
        intensity = "low" if round_number <= 2 else "medium"

    return PsychologyAssessment(
        buyer_emotion=buyer_emotion,
        seller_tactic=seller_tactic,
        intensity=intensity,
    )
