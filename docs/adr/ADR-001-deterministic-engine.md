# ADR-001: Deterministic Engine Decides Price; LLM Only Phrases

- **Status:** Accepted
- **Context:** In autonomous buyer-seller negotiation, an LLM generating prices or acceptance decisions can hallucinate discounts, accept below-cost deals, or succumb to prompt injection from adversarial buyer agents.
- **Decision:** All pricing, unit floors (`Decimal` with `ROUND_CEILING`), margin calculations, adaptive concessions, bundle selection, policy checks, and final `Decision` outcomes (`ACCEPT`, `COUNTER`, `BUNDLE`, `REJECT`, `WALK_AWAY`) are computed exclusively by a pure-Python deterministic engine. The LLM receives only the immutable `Decision` JSON and seller persona to write conversational prose.
- **Options considered:**
  1. *LLM-driven pricing & decisions:* Low initial code complexity, low-to-medium API cost, poor predictability/scalability under adversarial inputs, familiar to prompt-engineering workflows. Rejected due to unacceptable profit-loss risk.
  2. *Deterministic Python engine + LLM phrasing:* Medium code complexity, minimal API cost (small constrained prompts, offline mock possible), high scalability (<50 ms p95 engine latency), high team familiarity in Python. Chosen.
- **Trade-offs:** Pricing policies and concession curves must be explicitly modeled in Python rather than inferred from prose, requiring clean schema and unit-test maintenance.
- **Consequences:** 100% of accepted deals mathematically satisfy `margin >= effective_floor`. LLM failures or hallucinations can never cause a financial loss.
