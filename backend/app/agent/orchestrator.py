"""AgentOrchestrator: end-to-end negotiation turn pipeline with guard, LLM, rate limit, and audit."""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from decimal import Decimal
from typing import Any, Callable

from app.agent.guard import render_safe_template, sanitize_buyer_text, validate_llm_output
from app.agent.psychology import assess_negotiation_psychology
from app.agent.session import SessionError, SessionManager, hash_request_payload
from app.db.models import SQLiteStore
from app.engine.pricing import Decision, DecisionType, evaluate_offer
from app.llm.base import LLMProvider, build_llm_prompts, generate_with_retry, get_provider_from_env

logger = logging.getLogger("haggle.orchestrator")


class RateLimitError(SessionError):
    """Raised when a buyer session exceeds the configured per-minute turn rate."""

    def __init__(self, session_id: str) -> None:
        super().__init__(
            "RATE_LIMIT_EXCEEDED",
            f"Too many negotiation requests for session {session_id}.",
            status_code=429,
        )


class AgentOrchestrator:
    """Coordinates Guard, SessionManager, Engine, LLM Adapter, Output Gate, and Telemetry."""

    def __init__(
        self,
        store: SQLiteStore,
        *,
        llm_provider: LLMProvider | None = None,
        rate_limit_per_min: int = 60,
        event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.store = store
        self.sessions = SessionManager(store)
        self.llm_provider = llm_provider or get_provider_from_env()
        self.rate_limit_per_min = rate_limit_per_min
        self.event_sink = event_sink
        self._rate_buckets: dict[str, deque[float]] = defaultdict(deque)
        self.metrics: dict[str, Any] = {
            "turns_total": 0,
            "engine_latencies_ms": [],
            "full_latencies_ms": [],
            "llm_fallbacks": 0,
            "output_blocks": 0,
            "manipulations_flagged": 0,
        }

    def set_llm_provider(self, provider: LLMProvider) -> None:
        self.llm_provider = provider

    def _enforce_rate_limit(self, session_id: str) -> None:
        now = time.monotonic()
        bucket = self._rate_buckets[session_id]
        while bucket and (now - bucket[0]) > 60.0:
            bucket.popleft()
        if len(bucket) >= self.rate_limit_per_min:
            raise RateLimitError(session_id)
        bucket.append(now)

    def handle_turn(
        self,
        *,
        session_id: str,
        seq: int,
        seller_id: str,
        buyer_id: str,
        msg_type: str,
        item_id: str,
        qty: int,
        price: Decimal,
        currency: str,
        text: str | None = None,
    ) -> dict[str, Any]:
        """Process one buyer message end-to-end and return structured SellerMessage + telemetry."""
        t_start = time.perf_counter()
        self._enforce_rate_limit(session_id)

        buyer_payload = {
            "version": "v1",
            "session_id": session_id,
            "seq": seq,
            "seller_id": seller_id,
            "buyer_id": buyer_id,
            "type": msg_type,
            "item_id": item_id,
            "qty": qty,
            "price": str(price),
            "currency": currency.upper(),
            "text": text,
        }
        req_hash = hash_request_payload(buyer_payload)
        cached = self.sessions.check_idempotency(session_id, seq, req_hash)
        if cached is not None:
            return cached

        seller = self.store.get_seller(seller_id)
        if seller is None:
            raise SessionError("SELLER_NOT_FOUND", f"Seller {seller_id} not found.", status_code=404)

        if currency.upper() != seller["currency"]:
            raise SessionError(
                "CURRENCY_MISMATCH",
                f"Expected seller currency {seller['currency']}, got {currency}.",
                status_code=422,
            )

        session = self.sessions.get_or_init_session(
            session_id=session_id,
            seller_id=seller_id,
            buyer_id=buyer_id,
            item_id=item_id,
            qty=qty,
            currency=seller["currency"],
        )

        # Guard: sanitize untrusted buyer text
        sanitized = sanitize_buyer_text(text)
        guard_notes: list[str] = [f"input:{f}" for f in sanitized.flags]
        if sanitized.flagged:
            self.metrics["manipulations_flagged"] += 1

        products = self.store.list_products(seller_id)
        catalog_by_id = {p.id: p for p in products}
        all_names = [p.name for p in products]

        next_round = int(session["round_number"]) + 1
        current_counter = (
            Decimal(session["current_counter"]) if session["current_counter"] is not None else None
        )
        prev_offer = (
            Decimal(session["prev_buyer_offer"]) if session["prev_buyer_offer"] is not None else None
        )
        active_bundle_lines = self.sessions.parse_bundle_lines(session)
        active_bundle_price = (
            Decimal(session["bundle_price"]) if session["bundle_price"] is not None else None
        )

        # Deterministic Engine Decision
        t_eng_start = time.perf_counter()
        decision: Decision = evaluate_offer(
            message_type=msg_type,
            item_id=item_id,
            qty=qty,
            offered_price=price,
            currency=seller["currency"],
            catalog_by_id=catalog_by_id,
            policy=seller["policy"],
            round_number=next_round,
            current_counter=current_counter,
            prev_buyer_offer=prev_offer,
            stalled_rounds=int(session["stalled_rounds"]),
            bundle_offered=bool(session["bundle_offered"]),
            active_bundle_lines=active_bundle_lines,
            active_bundle_price=active_bundle_price,
            manipulation_strikes=int(session["manipulation_strikes"]) + (1 if sanitized.flagged else 0),
        )
        engine_ms = (time.perf_counter() - t_eng_start) * 1000.0

        # Psychology & emotional framing (never alters Decision numbers)
        prod_for_psych = catalog_by_id.get(item_id)
        list_total_est = (
            prod_for_psych.list_price * qty if prod_for_psych is not None else Decimal("0.00")
        )
        psych = assess_negotiation_psychology(
            buyer_text=text,
            offered_price=price,
            list_total=list_total_est,
            round_number=next_round,
            stalled_rounds=int(session["stalled_rounds"]),
            guard_flagged=sanitized.flagged,
        )

        # LLM Adapter + Output Validator Gate (with 1 regeneration + deterministic template fallback)
        reply_text, output_blocked, fallback_used, out_notes = self._render_validated_reply(
            seller_name=seller["name"],
            seller_persona=seller["persona"],
            decision=decision,
            sanitized_buyer_text=sanitized.cleaned_text,
            all_product_names=all_names,
            psychology_tactic=psych.seller_tactic,
            buyer_emotion=psych.buyer_emotion,
        )
        guard_notes.extend(out_notes)
        if output_blocked:
            self.metrics["output_blocks"] += 1
        if fallback_used:
            self.metrics["llm_fallbacks"] += 1

        seller_type_map = {
            DecisionType.QUOTE: "quote",
            DecisionType.ACCEPT: "accept",
            DecisionType.COUNTER: "counter",
            DecisionType.BUNDLE: "bundle_proposal",
            DecisionType.REJECT: "reject",
            DecisionType.WALK_AWAY: "walk_away",
        }

        seller_response: dict[str, Any] = {
            "version": "v1",
            "session_id": session_id,
            "seq": seq,
            "seller_id": seller_id,
            "type": seller_type_map[decision.decision],
            "item_id": decision.item_id,
            "qty": decision.qty,
            "price": f"{decision.recommended_price:.2f}",
            "currency": decision.currency,
            "text": reply_text,
            "decision": decision.decision.value,
            "reason_code": decision.reason_code.value,
            "round": decision.round_number,
            "calculations": {
                "list_total": f"{decision.list_total:.2f}",
                "unit_floor": f"{decision.unit_floor:.2f}",
                "order_floor": f"{decision.order_floor:.2f}",
                "shipping_fee": f"{decision.shipping_fee:.2f}",
                "total_revenue": f"{decision.total_revenue:.2f}",
                "total_cost": f"{decision.total_cost:.2f}",
                "profit": f"{decision.profit:.2f}",
                "margin_pct": f"{decision.margin_pct:.2f}",
                "effective_margin_floor_pct": f"{decision.effective_margin_floor_pct:.2f}",
                "discount_pct": f"{decision.discount_pct:.2f}",
            },
            "bundle_items": [b.model_dump(mode="json") for b in decision.bundle_items],
            "policy_checks": [c.model_dump(mode="json") for c in decision.policy_checks],
            "guard_flags": guard_notes,
            "guard_blocked_input": sanitized.flagged,
            "guard_output_fallback": fallback_used,
            "llm_provider": self.llm_provider.name,
            "psychology": {
                "buyer_emotion": psych.buyer_emotion,
                "seller_tactic": psych.seller_tactic,
                "intensity": psych.intensity,
            },
        }

        self.sessions.commit_turn(
            session=session,
            seq=seq,
            buyer_msg=buyer_payload,
            seller_response=seller_response,
            request_hash=req_hash,
            decision=decision,
            guard_flagged=sanitized.flagged,
            guard_notes=guard_notes,
            llm_provider=self.llm_provider.name,
            fallback_used=fallback_used,
        )

        total_ms = (time.perf_counter() - t_start) * 1000.0
        self.metrics["turns_total"] += 1
        self.metrics["engine_latencies_ms"].append(round(engine_ms, 2))
        self.metrics["full_latencies_ms"].append(round(total_ms, 2))
        # Bound metric ring buffers
        if len(self.metrics["engine_latencies_ms"]) > 500:
            self.metrics["engine_latencies_ms"] = self.metrics["engine_latencies_ms"][-500:]
            self.metrics["full_latencies_ms"] = self.metrics["full_latencies_ms"][-500:]

        logger.info(
            "turn_complete session=%s seq=%s decision=%s reason=%s engine_ms=%.2f total_ms=%.2f",
            session_id,
            seq,
            decision.decision.value,
            decision.reason_code.value,
            engine_ms,
            total_ms,
        )

        if self.event_sink is not None:
            self.event_sink(
                {
                    "event": "turn_update",
                    "session_id": session_id,
                    "seller_id": seller_id,
                    "buyer_id": buyer_id,
                    "buyer_message": buyer_payload,
                    "seller_response": seller_response,
                }
            )

        return seller_response

    def _render_validated_reply(
        self,
        *,
        seller_name: str,
        seller_persona: str,
        decision: Decision,
        sanitized_buyer_text: str | None,
        all_product_names: list[str],
        psychology_tactic: str | None = None,
        buyer_emotion: str | None = None,
    ) -> tuple[str, bool, bool, list[str]]:
        notes: list[str] = []
        blocked = False

        sys_p, usr_p = build_llm_prompts(
            seller_name=seller_name,
            seller_persona=seller_persona,
            decision=decision,
            sanitized_buyer_text=sanitized_buyer_text,
            psychology_tactic=psychology_tactic,
            buyer_emotion=buyer_emotion,
        )
        try:
            cand_1 = generate_with_retry(self.llm_provider, system_prompt=sys_p, user_prompt=usr_p)
            ok_1, errs_1 = validate_llm_output(cand_1, decision, all_product_names)
        except Exception as exc:
            ok_1, errs_1 = False, [str(exc)]

        if ok_1:
            return cand_1, False, False, notes

        blocked = True
        notes.append(f"output_blocked_1:{';'.join(errs_1)}")

        # Regenerate once with explicit violation feedback
        sys_p2, usr_p2 = build_llm_prompts(
            seller_name=seller_name,
            seller_persona=seller_persona,
            decision=decision,
            sanitized_buyer_text=sanitized_buyer_text,
            retry_reason="; ".join(errs_1),
            psychology_tactic=psychology_tactic,
            buyer_emotion=buyer_emotion,
        )
        try:
            cand_2 = self.llm_provider.generate(
                system_prompt=sys_p2,
                user_prompt=usr_p2,
                timeout_seconds=4.0,
            )
            ok_2, errs_2 = validate_llm_output(cand_2, decision, all_product_names)
        except Exception as exc:
            ok_2, errs_2 = False, [str(exc)]

        if ok_2:
            return cand_2.strip(), True, False, notes

        notes.append(f"output_fallback:{';'.join(errs_2)}")
        return render_safe_template(decision), True, True, notes
