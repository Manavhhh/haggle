# ADR-004: Provider-Agnostic LLM Adapter with Mock Mode

- **Status:** Accepted
- **Context:** Demos and CI tests must run offline with zero credentials, while live evaluations should work seamlessly with Anthropic, OpenAI, or Gemini API keys supplied via environment variables.
- **Decision:** Define an abstract `LLMProvider` interface with timeout + 1-retry execution and ship `MockLLMProvider` (default), `AnthropicProvider`, `OpenAIProvider`, and `GeminiProvider`, selected by `LLM_PROVIDER`.
- **Options considered:**
  1. *Hardcoded single provider SDK:* Low complexity, vendor lock-in cost, brittle if keys/quotas fail, moderate familiarity. Rejected.
  2. *Provider-agnostic adapter + offline Mock:* Low-to-medium complexity, zero cost in mock mode, high operational resilience (timeout + retry + template fallback), high familiarity. Chosen.
- **Trade-offs:** Small abstraction layer and lightweight HTTP client maintenance per provider.
- **Consequences:** Full end-to-end app and tests run offline without API keys; switching to a live model requires only setting `LLM_PROVIDER` and the corresponding env API key.
