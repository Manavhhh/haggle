# Haggle — System Architecture

## Overview

Haggle is a local-first, deterministic seller negotiation agent built for multi-turn autonomous commerce between AI buyer agents (or voice/web users) and configurable store sellers.

The core architectural invariant is **strict separation of computation from language generation**:
- The **pure-Python `Decimal` Negotiation Engine** owns all math, margin floors, adaptive concessions, bundle selection, and policy checks.
- **LLMs** (Mock, Anthropic, OpenAI, or Gemini) receive only an immutable `Decision` JSON object and store persona to generate conversational wording (`<= 80` words). They never choose or alter prices, quantities, discounts, or items.

---

## Component Data Flow

```text
Buyer Message (REST / WebSocket / Voice Transcript)
  │
  ▼
Protocol Gateway (api/rest.py, api/ws.py, api/adapters/)
  │  Validates v1 Pydantic schema, enforces idempotency by (session_id, seq),
  │  and enforces per-session rate limit & 1,000-char max text length.
  ▼
Guard Layer — Input Sanitizer (agent/guard.py)
  │  Normalizes Unicode, treats buyer text strictly as untrusted data,
  │  strips/flags prompt-injection, authority claims, and role-play patterns.
  ▼
Session Manager (agent/session.py)
  │  Loads/persists round state, buyer/seller offer history, stall counters,
  │  and immutable walk-away context in SQLite.
  ▼
Negotiation Engine (engine/pricing.py, concession.py, bundles.py, policy.py)
  │  Pure Python + Decimal (no I/O, no LLM). Computes unit_floor, checks stock/qty,
  │  evaluates offer against concession curve & floors, selects margin-raising bundles.
  │  Returns immutable Decision with explicit reason_code.
  ▼
LLM Adapter (llm/base.py -> mock | anthropic | openai | gemini)
  │  Timeout + 1 retry. Receives only persona + Decision JSON.
  ▼
Guard Layer — Output Validator (agent/guard.py)
  │  Parses all numbers, currency amounts, discounts, and item names in reply.
  │  On mismatch: blocks -> 1 regeneration -> deterministic template fallback.
  ▼
Audit Log + Gateway Response (db/models.py -> REST / WS / TTS)
```

---

## Voice Layer (Feature Flag: `VOICE_ENABLED`)

Voice (`voice/stt.py`, `voice/tts.py`) wraps `AgentOrchestrator` externally. The negotiation engine has zero awareness of whether a turn originated from JSON, WebSocket, or voice. When `VOICE_ENABLED=false` or browser Speech APIs are unavailable, both backend and frontend gracefully degrade to text.

---

## Scale, Reliability & Future Migration

### Current Local-First Architecture
- **Stateless request workers:** FastAPI routes hold no per-session in-memory state; all session state, idempotency keys `(session_id, seq)`, deals, and audit logs live in SQLite (with WAL mode enabled).
- **Resilience:** LLM calls run with strict timeouts and 1 automatic retry before falling back to deterministic templates, ensuring the agent never hangs or drops a turn.
- **Protection:** Sliding-window per-session rate limiting, 1,000-character message cap, structured JSON logging, `/health`, and `/metrics` counters.

### Moving to Postgres & Redis at Scale
1. **Database Migration:** Replace `sqlite3` connection factory in `db/models.py` with PostgreSQL (`asyncpg` or `psycopg` connection pool). All table schemas (`sellers`, `products`, `policies`, `sessions`, `messages`, `deals`, `audit_log`) use standard SQL types and `(session_id, seq)` unique constraints that translate directly to Postgres with row-level `SELECT ... FOR UPDATE` locking per session.
2. **Ephemeral Rate Limiting & Pub/Sub:** Move per-session rate limits and live dashboard WebSocket fan-out from single-process state to Redis (`INCR` + `EXPIRE` sliding windows and Redis Pub/Sub channels) so multiple stateless FastAPI replicas can scale horizontally behind a load balancer.
3. **What to Revisit at Larger Scale:**
   - Dedicated background worker queue for batch simulations and analytics rollups.
   - Read replicas for Deals/Overview aggregations.
   - External secrets manager (Vault / KMS) and per-tenant auth (OAuth2/mTLS) for external buyer agents.
