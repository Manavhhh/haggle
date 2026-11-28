# Haggle Negotiation Protocol (`v1`)

## Transport

- **REST:** `POST /api/v1/sessions/{session_id}/messages` (plus `/api/v1/adapters/{adapter_name}/messages` for external buyer-agent payload mapping)
- **WebSocket:** `ws://<host>/ws/buyer/{session_id}` (agent-to-agent streaming) and `ws://<host>/ws/dashboard` (live UI telemetry feed)

All monetary amounts use `Decimal` serialized with 2 decimal places (e.g. `"27.00"`). Floating-point numbers (`27.5` JSON float) are rejected or strictly quantized only when valid, and non-finite/NaN values are rejected with HTTP `422`.

---

## Message Schemas (`v1`)

### Common Envelope Fields
Every buyer and seller message includes:
- `version`: `"v1"`
- `session_id`: string (non-empty)
- `seq`: integer `>= 1` (idempotency key scoped to `(session_id, seq)`)
- `type`: enum message type
- `item_id`: string (product ID)
- `qty`: integer `>= 1`
- `price`: Decimal (`>= 0.00`, 2 decimal places; `"0.00"` allowed on `inquiry`/`reject` where no offer price is asserted)
- `currency`: 3-letter ISO code (defaults to seller's configured currency, `"USD"`)
- `text`: optional string (`<= 1000` characters, treated strictly as untrusted data)

### Buyer → Seller Message Types
- `inquiry`: Request opening quote for `(item_id, qty)`.
- `offer`: Initial price proposal for `(item_id, qty)`.
- `counter`: Follow-up counter-offer in an active session.
- `accept`: Accept the seller's latest counter or bundle proposal.
- `reject`: Decline the seller's counter/bundle without closing or to end negotiation.
- `bundle_response`: Accept or counter a `bundle_proposal` (optional `bundle_item_id` / `bundle_qty` metadata).

### Seller → Buyer Message Types
- `quote`: Opening list-price quote for `(item_id, qty)`.
- `counter`: Safe counter-offer along the adaptive concession curve.
- `accept`: Deal accepted (`margin >= effective_floor` invariant guaranteed).
- `reject`: Turn rejected due to invalid input/stock/qty/non-positive offer.
- `bundle_proposal`: Compatible add-on bundle proposal presented once per session on 2-round stall.
- `walk_away`: Negotiation terminated (`max_rounds` exhausted or repeated manipulation/abuse).

Seller responses also include authoritative metadata (`reason_code`, `round`, `calculations`, `policy_checks`, `guard_flags`).

---

## Idempotency & Error Handling

- **Idempotency by `(session_id, seq)`:**
  - Exact replay of `(session_id, seq)` with identical payload returns the previously stored seller response without advancing rounds or re-invoking the LLM.
  - Reusing `(session_id, seq)` with a conflicting payload returns HTTP `409` (`SEQ_CONFLICT`).
- **Structured Error Envelope:**
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "Human-readable summary",
      "details": []
    }
  }
  ```

---

## External Protocol Adapters (`api/adapters/`)

Because external hackathon buyer agents may use slightly different field names (e.g. `offer_price`, `quantity`, `message`), `app/api/adapters/` provides a `BuyerProtocolAdapter` interface and `GenericBuyerAdapter` that normalizes incoming payloads into `BuyerMessageV1` before passing them to the orchestrator.
