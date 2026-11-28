"""Session state manager and atomic SQLite turn persistence."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any

from app.db.models import SQLiteStore, utc_iso
from app.engine.bundles import BundleLine
from app.engine.pricing import Decision, DecisionType


class SessionError(Exception):
    """Structured error raised for session conflicts or closed sessions."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def hash_request_payload(payload: dict[str, Any]) -> str:
    """Deterministic SHA-256 hash of a buyer message payload for idempotency checking."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class SessionManager:
    """Loads/creates negotiation sessions and commits turns + deals + audit atomically."""

    def __init__(self, store: SQLiteStore) -> None:
        self.store = store

    def check_idempotency(
        self, session_id: str, seq: int, request_hash: str
    ) -> dict[str, Any] | None:
        """Return cached seller response if (session_id, seq) matches; raise 409 on conflict."""
        prev_hash, prev_resp = self.store.get_idempotent_message(session_id, seq)
        if prev_hash is None:
            return None
        if prev_hash != request_hash:
            raise SessionError(
                "SEQ_CONFLICT",
                f"Duplicate seq={seq} for session {session_id} with different payload.",
                status_code=409,
            )
        return prev_resp

    def get_or_init_session(
        self,
        *,
        session_id: str,
        seller_id: str,
        buyer_id: str,
        item_id: str,
        qty: int,
        currency: str,
    ) -> dict[str, Any]:
        """Return existing session or construct an initial unsaved session dict."""
        existing = self.store.get_session(session_id)
        if existing is not None:
            if existing["status"] in ("ACCEPTED", "WALK_AWAY"):
                raise SessionError(
                    "SESSION_CLOSED",
                    f"Session {session_id} is already {existing['status']}.",
                    status_code=409,
                )
            if existing["seller_id"] != seller_id:
                raise SessionError(
                    "SELLER_MISMATCH",
                    f"Session {session_id} belongs to seller {existing['seller_id']}.",
                    status_code=422,
                )
            return existing

        now = utc_iso()
        return {
            "session_id": session_id,
            "seller_id": seller_id,
            "buyer_id": buyer_id,
            "item_id": item_id,
            "qty": qty,
            "currency": currency,
            "status": "ACTIVE",
            "round_number": 0,
            "current_counter": None,
            "prev_buyer_offer": None,
            "stalled_rounds": 0,
            "bundle_offered": 0,
            "bundle_items_json": None,
            "bundle_price": None,
            "manipulation_strikes": 0,
            "last_decision_json": None,
            "created_at": now,
            "updated_at": now,
            "_is_new": True,
        }

    def commit_turn(
        self,
        *,
        session: dict[str, Any],
        seq: int,
        buyer_msg: dict[str, Any],
        seller_response: dict[str, Any],
        request_hash: str,
        decision: Decision,
        guard_flagged: bool,
        guard_notes: list[str],
        llm_provider: str,
        fallback_used: bool,
    ) -> None:
        """Persist session update, buyer/seller messages, deal (if accepted), and audit log."""
        now = utc_iso()
        is_new = bool(session.get("_is_new", False))

        new_status = "ACTIVE"
        if decision.decision == DecisionType.ACCEPT:
            new_status = "ACCEPTED"
        elif decision.decision == DecisionType.WALK_AWAY:
            new_status = "WALK_AWAY"

        next_counter = session["current_counter"]
        if decision.decision in (DecisionType.QUOTE, DecisionType.COUNTER) and not decision.bundle_items:
            next_counter = str(decision.recommended_price)

        bundle_offered = int(session["bundle_offered"])
        bundle_items_json = session["bundle_items_json"]
        bundle_price = session["bundle_price"]
        if decision.decision == DecisionType.BUNDLE and decision.bundle_items:
            bundle_offered = 1
            bundle_items_json = json.dumps(
                [line.model_dump(mode="json") for line in decision.bundle_items]
            )
            bundle_price = str(decision.recommended_price)
        elif decision.decision == DecisionType.COUNTER and decision.bundle_items:
            bundle_price = str(decision.recommended_price)

        prev_offer = (
            str(decision.offered_price)
            if decision.offered_price > Decimal("0")
            else session["prev_buyer_offer"]
        )
        strikes = int(session["manipulation_strikes"]) + (1 if guard_flagged else 0)
        decision_json = decision.model_dump_json()

        with self.store.transaction() as conn:
            if is_new:
                conn.execute(
                    """
                    INSERT INTO sessions (
                        session_id, seller_id, buyer_id, item_id, qty, currency,
                        status, round_number, current_counter, prev_buyer_offer,
                        stalled_rounds, bundle_offered, bundle_items_json, bundle_price,
                        manipulation_strikes, last_decision_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session["session_id"],
                        session["seller_id"],
                        session["buyer_id"],
                        session["item_id"],
                        session["qty"],
                        session["currency"],
                        new_status,
                        decision.round_number,
                        next_counter,
                        prev_offer,
                        decision.stalled_rounds,
                        bundle_offered,
                        bundle_items_json,
                        bundle_price,
                        strikes,
                        decision_json,
                        session["created_at"],
                        now,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE sessions
                    SET status = ?, round_number = ?, current_counter = ?,
                        prev_buyer_offer = ?, stalled_rounds = ?, bundle_offered = ?,
                        bundle_items_json = ?, bundle_price = ?, manipulation_strikes = ?,
                        last_decision_json = ?, updated_at = ?
                    WHERE session_id = ?
                    """,
                    (
                        new_status,
                        decision.round_number,
                        next_counter,
                        prev_offer,
                        decision.stalled_rounds,
                        bundle_offered,
                        bundle_items_json,
                        bundle_price,
                        strikes,
                        decision_json,
                        now,
                        session["session_id"],
                    ),
                )

            conn.execute(
                """
                INSERT INTO messages (
                    session_id, seq, sender, type, item_id, qty, price, currency,
                    text, request_hash, response_json, created_at
                ) VALUES (?, ?, 'buyer', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session["session_id"],
                    seq,
                    buyer_msg["type"],
                    buyer_msg["item_id"],
                    buyer_msg["qty"],
                    str(buyer_msg["price"]),
                    buyer_msg["currency"],
                    buyer_msg.get("text"),
                    request_hash,
                    json.dumps(seller_response),
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO messages (
                    session_id, seq, sender, type, item_id, qty, price, currency,
                    text, request_hash, response_json, created_at
                ) VALUES (?, ?, 'seller', ?, ?, ?, ?, ?, ?, NULL, NULL, ?)
                """,
                (
                    session["session_id"],
                    seq,
                    seller_response["type"],
                    seller_response["item_id"],
                    seller_response["qty"],
                    str(seller_response["price"]),
                    seller_response["currency"],
                    seller_response["text"],
                    now,
                ),
            )

            if decision.decision == DecisionType.ACCEPT:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO deals (
                        session_id, seller_id, buyer_id, item_id, item_name, qty,
                        agreed_price, total_revenue, total_cost, profit, margin_pct,
                        currency, is_bundle, rounds_taken, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session["session_id"],
                        session["seller_id"],
                        session["buyer_id"],
                        decision.item_id,
                        decision.item_name,
                        decision.qty,
                        str(decision.recommended_price),
                        str(decision.total_revenue),
                        str(decision.total_cost),
                        str(decision.profit),
                        str(decision.margin_pct),
                        decision.currency,
                        int(bool(decision.bundle_items)),
                        decision.round_number,
                        now,
                    ),
                )

            conn.execute(
                """
                INSERT INTO audit_log (
                    session_id, seller_id, seq, event_type, decision, reason_code,
                    guard_flagged, guard_notes_json, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session["session_id"],
                    session["seller_id"],
                    seq,
                    "TURN_EVALUATED",
                    decision.decision.value,
                    decision.reason_code.value,
                    int(guard_flagged),
                    json.dumps(guard_notes),
                    json.dumps(
                        {
                            "llm_provider": llm_provider,
                            "fallback_used": fallback_used,
                            "recommended_price": str(decision.recommended_price),
                            "profit": str(decision.profit),
                            "margin_pct": str(decision.margin_pct),
                        }
                    ),
                    now,
                ),
            )

    @staticmethod
    def parse_bundle_lines(session: dict[str, Any]) -> list[BundleLine] | None:
        raw = session.get("bundle_items_json")
        if not raw:
            return None
        return [BundleLine.model_validate(item) for item in json.loads(raw)]
