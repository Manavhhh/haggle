# ADR-007: Next.js App Router Frontend with Tailwind and Framer Motion

- **Status:** Accepted
- **Context:** The hackathon requires a responsive, Apple-inspired control room supporting 8 interactive screens, real-time WebSocket negotiation views, light/dark themes, charts, and accessibility.
- **Decision:** Build `frontend/` using Next.js (App Router), TypeScript, Tailwind CSS, Framer Motion, Lucide icons, and Recharts, communicating with FastAPI over REST and WebSocket.
- **Options considered:**
  1. *Single static HTML file / Streamlit:* Low setup complexity, limited design fidelity/animations/routing for 8 distinct views, moderate familiarity. Rejected.
  2. *Next.js + TypeScript + Tailwind + Framer Motion:* Medium complexity, zero licensing cost, high UI polish and maintainability, high team familiarity. Chosen.
- **Trade-offs:** Requires a Node.js build/dev step alongside the Python backend.
- **Consequences:** Delivers Apple-quality light/dark UX, smooth spring motion (`prefers-reduced-motion` aware), Recharts profit analytics, and Playwright e2e testability.
