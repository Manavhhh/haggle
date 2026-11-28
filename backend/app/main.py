"""FastAPI application entrypoint, metrics, health, CORS, and seeded SQLite lifecycle."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agent.orchestrator import AgentOrchestrator
from app.agent.session import SessionError
from app.api.rest import rest_router
from app.api.ws import DashboardHub, ws_router
from app.db.models import SQLiteStore
from app.db.seed import seed_database, seed_demo_activity
from app.voice.stt import is_voice_enabled

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "haggle.db"


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(0.95 * len(ordered)))
    return round(ordered[idx], 2)


def create_app(*, db_path: Path | str | None = None, seed: bool = True) -> FastAPI:
    resolved_db = db_path if db_path is not None else os.getenv("HAGGLE_DB_PATH", str(DEFAULT_DB_PATH))
    store = SQLiteStore(resolved_db)
    if seed:
        seed_database(store)

    ws_hub = DashboardHub()
    orchestrator = AgentOrchestrator(store, event_sink=ws_hub.emit_from_sync)
    if seed:
        seed_demo_activity(orchestrator)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        store.close()

    app = FastAPI(title="Haggle Autonomous Seller Agent", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.store = store
    app.state.ws_hub = ws_hub
    app.state.orchestrator = orchestrator
    app.state.voice_enabled = is_voice_enabled()
    app.state.runtime_llm_keys = {}
    app.state.arena_matches = {}

    @app.exception_handler(SessionError)
    async def _session_err(_req: Request, exc: SessionError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message, "details": []}},
        )

    @app.exception_handler(RequestValidationError)
    async def _val_err(_req: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": list(e.get("loc", ())), "msg": e.get("msg", ""), "type": e.get("type", "")}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid protocol payload.",
                    "details": details,
                }
            },
        )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "llm_provider": orchestrator.llm_provider.name,
            "voice_enabled": is_voice_enabled(app.state.voice_enabled),
        }

    @app.get("/metrics")
    def metrics() -> dict[str, Any]:
        m = orchestrator.metrics
        return {
            "turns_total": m["turns_total"],
            "p95_engine_ms": _p95(m["engine_latencies_ms"]),
            "p95_full_reply_ms": _p95(m["full_latencies_ms"]),
            "llm_fallbacks": m["llm_fallbacks"],
            "output_blocks": m["output_blocks"],
            "manipulations_flagged": m["manipulations_flagged"],
        }

    app.include_router(rest_router)
    app.include_router(ws_router)
    return app


app = create_app()
