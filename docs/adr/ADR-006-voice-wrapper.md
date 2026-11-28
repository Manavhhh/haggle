# ADR-006: Voice as an Optional Wrapper Around the Orchestrator

- **Status:** Accepted
- **Context:** Voice negotiation adds strong live-demo impact, but speech APIs vary by browser/environment and must not complicate or destabilize the deterministic negotiation core.
- **Decision:** Implement voice behind the `VOICE_ENABLED` feature flag as an external wrapper (`voice/stt.py`, `voice/tts.py`, and frontend Voice Studio using Web Speech API + waveform) feeding transcripts into `AgentOrchestrator`, always retaining a text fallback.
- **Options considered:**
  1. *Voice-native end-to-end audio model core:* High complexity, high API cost, hard to enforce exact `Decimal` floors/output validation, lower team familiarity. Rejected.
  2. *Flagged STT/TTS wrapper around orchestrator:* Low complexity, near-zero cost via browser Speech APIs, high reliability (engine unaware of voice), high familiarity. Chosen.
- **Trade-offs:** Browser Web Speech API availability depends on client browser support, mitigated by the built-in text fallback.
- **Consequences:** Voice turns enjoy the exact same Guard, Engine, Audit, and Margin invariants as JSON buyer agents.
