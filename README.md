# Haggle — Autonomous AI Seller & Negotiation Arena

[![Deploy to Netlify](https://www.netlify.com/img/deploy/button.svg)](https://haggle-seller-ai.netlify.app)

**Live Demo:** [https://haggle-seller-ai.netlify.app](https://haggle-seller-ai.netlify.app)

Haggle is a full-stack, deterministic seller AI agent built for the **"Selling to Machines"** hackathon. It negotiates prices and product bundles autonomously against external buyer agents or in a live **AI-vs-AI Battle Arena** (Text & Voice War), while strictly enforcing store policies, protecting profit margins, and defending against prompt-injection and manipulation attacks.

---

## Key Capabilities

- **Deterministic `Decimal` Pricing Engine (`backend/app/engine/`)**
  - Computes `unit_floor` (`ROUND_CEILING`), adaptive `3–5%` remaining-gap concessions tied to buyer movement, and margin-dollar-raising stall-to-bundle proposals.
  - **Invariant:** 100% of accepted deals satisfy `margin >= max(product.min_margin_pct, seller.margin_floor_pct)`.
- **AI-vs-AI Battle Arena & Psychology Layer (`backend/app/agent/buyer_ai.py`, `psychology.py`)**
  - Select (or search) any store & product—Haggle auto-retrieves catalog specs and pits an autonomous Buyer AI (`Aggressive Shark`, `Emotional Storyteller`, `Analytical Strategist`, `Impatient VIP`, `Manipulation Tester`) against the Seller AI in **Text** or **Voice War** mode.
- **Provider-Agnostic LLM Brain (`backend/app/llm/`)**
  - Runs **100% offline in Mock mode** with zero API keys required, or switches live to **Grok (xAI)**, **OpenAI**, **Anthropic**, or **Gemini** via environment variables or runtime session keys.
- **Two-Sided Manipulation Guard (`backend/app/agent/guard.py`)**
  - Input sanitizer normalizes Unicode and flags/strips prompt injection, false authority claims, and role-play jailbreaks.
  - Output validator verifies every price, discount, item, and word count (`<= 80` words) against the immutable engine `Decision`, blocking mismatches, retrying once, and falling back to a deterministic template.
- **Apple-Quality Next.js Control Room (`frontend/`)**
  - 9 screens in auto-switching Light & Dark themes: **Overview**, **AI Battle Arena**, **Sellers**, **Catalog**, **Live Negotiations**, **Deals**, **Simulator Lab**, **Voice Studio**, and **Settings**.
- **Dual Deployment:**
  - **Local Full-Stack:** Python FastAPI + SQLite (WAL) + WebSockets (`/ws/buyer/{session_id}`, `/ws/dashboard`) + Next.js App Router.
  - **Serverless Netlify Deployment:** Static Next.js export + Netlify Function (`/api/v1/*`) backed by strongly consistent Netlify Blobs (`@netlify/blobs`).

---

## Quick Start (Local, No API Key Required)

Run both backend (`:8000`) and frontend (`:3000`) together:
```bash
./start-all.sh
```

Or run them separately:
```bash
./start-backend.sh
./start-frontend.sh
```

Open `http://localhost:3000`.

### Optional Environment Variables
- `LLM_PROVIDER`: `mock` (default) | `grok` | `openai` | `anthropic` | `gemini`
- `XAI_API_KEY` / `GROK_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY`
- `VOICE_ENABLED`: `false` (default) | `true`
- `HAGGLE_DB_PATH`: custom SQLite database path

---

## Documentation & Architecture

- [System Architecture & Postgres/Redis Scaling Plan](docs/architecture.md)
- [Versioned Protocol Specification (`v1`) & External Adapters](docs/protocol.md)
- Architecture Decision Records:
  - [ADR-001: Deterministic Engine Decides Price](docs/adr/ADR-001-deterministic-engine.md)
  - [ADR-002: Versioned JSON Protocol Over REST & WebSocket](docs/adr/ADR-002-message-protocol.md)
  - [ADR-003: SQLite State & Audit Log](docs/adr/ADR-003-sqlite-storage.md)
  - [ADR-004: Provider-Agnostic LLM Adapter with Mock Mode](docs/adr/ADR-004-llm-adapter-mock.md)
  - [ADR-005: Manipulation Defense Gate](docs/adr/ADR-005-manipulation-defense.md)
  - [ADR-006: Voice as an Optional Wrapper](docs/adr/ADR-006-voice-wrapper.md)
  - [ADR-007: Next.js App Router Frontend](docs/adr/ADR-007-nextjs-frontend.md)

---

## Testing

### Backend (`pytest`)
```bash
cd backend
.venv/bin/pytest -v
```
Includes unit boundary tests, **1,100+ randomized negotiation property tests**, a **22-case attack & replay suite**, output validator tests, REST + WebSocket e2e tests, and AI-vs-AI arena tests.

### Frontend (`Next.js` + `Playwright`)
```bash
cd frontend
npm run build
npm run test:e2e
```
