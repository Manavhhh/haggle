# ADR-003: SQLite for State, Deals, and Audit Log

- **Status:** Accepted
- **Context:** Multi-turn sessions, idempotency keys, seller/catalog configurations, closed deals, and manipulation audit trails must survive process restarts in a local-first hackathon setup.
- **Decision:** Use SQLite (`sqlite3` with WAL mode and explicit transactions) as the durable store for sellers, products, policies, sessions, messages, deals, and audit logs.
- **Options considered:**
  1. *In-memory Python dicts:* Very low complexity, zero cost, fails on restart and blocks multi-worker consistency, trivial familiarity. Rejected.
  2. *PostgreSQL:* Medium-to-high local setup complexity (requires external daemon/Docker), low cost, high multi-node scalability, high familiarity. Deferred for post-hackathon scale.
  3. *SQLite:* Low complexity (zero external services), zero cost, moderate single-node write scalability with fast local reads, universal familiarity. Chosen.
- **Trade-offs:** Single-writer concurrency limits horizontal multi-host scaling without migrating to PostgreSQL later.
- **Consequences:** One-command local startup works everywhere with durable persistence and atomic per-turn commits; migration path to Postgres + Redis is documented in `docs/architecture.md`.
