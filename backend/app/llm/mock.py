"""Deterministic offline mock LLM adapter with psychological & emotional phrasing."""

from __future__ import annotations

import json

from app.engine.pricing import DecisionType


class MockLLMProvider:
    """Generates natural, psychologically attuned replies from the Decision JSON inside the prompt."""

    name = "mock"

    def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float = 6.0,
    ) -> str:
        del user_prompt, timeout_seconds
        marker = "Authoritative engine Decision JSON:\n"
        start = system_prompt.index(marker) + len(marker)
        end = system_prompt.index("\nStrict rules:")
        d = json.loads(system_prompt[start:end])

        tactic = "value_anchoring"
        if "use persuasion tactic=" in system_prompt:
            tactic = system_prompt.split("use persuasion tactic=")[1].split(".")[0].strip()

        dec = d["decision"]
        item_name = d["item_name"]
        qty = d["qty"]
        price = d["recommended_price"]
        ship = d["shipping_fee"]
        total = d["total_revenue"]
        disc = float(d["discount_pct"])

        if dec == DecisionType.QUOTE.value:
            return (
                f"Welcome! {qty}x {item_name} is ready to ship today at ${price}, "
                f"plus ${ship} shipping (${total} total)."
            )
        if dec == DecisionType.ACCEPT.value:
            disc_note = f" ({disc:.2f}% off)" if disc > 0 else ""
            item_phrase = item_name if d.get("bundle_items") else f"{qty}x {item_name}"
            return (
                f"You've got yourself a deal! Locking in {item_phrase} at ${price}{disc_note}, "
                f"plus ${ship} shipping for ${total} total."
            )
        if dec == DecisionType.COUNTER.value:
            disc_note = f" ({disc:.2f}% off)" if disc > 0 else ""
            item_phrase = item_name if d.get("bundle_items") else f"{qty}x {item_name}"
            if tactic == "empathy_reciprocity":
                lead = f"I hear where you're coming from—meeting you partway at ${price}{disc_note} for {item_phrase}"
            elif tactic == "firm_boundary":
                lead = f"I appreciate your persistence, though our quality holds strong at ${price}{disc_note} for {item_phrase}"
            elif tactic == "scarcity_urgency":
                lead = f"Stock moves fast on {item_phrase}; I can reserve yours at ${price}{disc_note}"
            else:
                lead = f"I can sharpen my pencil to ${price}{disc_note} for {item_phrase}"
            return f"{lead}, plus ${ship} shipping (${total} total)."
        if dec == DecisionType.BUNDLE.value:
            return (
                f"Instead of cutting corners, let's upgrade your value: {item_name} paired together at ${price} "
                f"({disc:.2f}% off), plus ${ship} shipping (${total} total)."
            )
        if dec == DecisionType.WALK_AWAY.value:
            return (
                f"I respect your hustle on {qty}x {item_name}, but we have to step back now "
                f"under store policy ({d['reason_code']})."
            )
        return (
            f"Sorry, we cannot process that request for {qty}x {item_name} "
            f"({d['reason_code']})."
        )
