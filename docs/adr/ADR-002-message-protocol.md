# ADR-002: Versioned JSON Protocol Over REST and WebSocket

- **Status:** Accepted
- **Context:** Buyer agents and the live dashboard need structured, machine-parseable negotiation messages with strict validation, idempotency, and real-time streaming updates.
- **Decision:** Expose a versioned (`v1`) Pydantic JSON protocol over both REST (`/api/v1/...`) and WebSocket (`/ws/buyer/{session_id}`, `/ws/dashboard`), with an adapter package (`api/adapters/`) for external buyer-agent formats.
- **Options considered:**
  1. *Raw natural language only:* Low schema complexity, low infra cost, poor machine-to-machine reliability and auditability, familiar. Rejected.
  2. *gRPC / Protobuf:* High complexity for browser/hackathon clients, low cost, high scalability, lower hackathon team familiarity. Rejected.
  3. *Versioned JSON over REST + WebSocket:* Low-to-medium complexity, low cost, strong scalability and native browser/agent support, high team familiarity. Chosen.
- **Trade-offs:** Requires explicit schema versioning and an adapter layer when external agents use non-standard JSON keys.
- **Consequences:** Malformed inputs fail fast with structured errors, `(session_id, seq)` idempotency is deterministic, and the frontend receives live turn updates over WebSocket.
