"""WebSocket endpoints for buyer-agent negotiation and live dashboard telemetry."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.agent.session import SessionError
from app.api.schemas import BuyerMessageV1

ws_router = APIRouter()


class DashboardHub:
    """Manages active dashboard WebSocket subscribers and broadcasts JSON events."""

    def __init__(self) -> None:
        self.connections: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.loop = asyncio.get_running_loop()
        self.connections.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.connections.discard(ws)

    async def broadcast_async(self, event: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        payload = json.dumps(event, default=str)
        for ws in list(self.connections):
            try:
                await ws.send_text(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.connections.discard(ws)

    def emit_from_sync(self, event: dict[str, Any]) -> None:
        """Schedule async WebSocket broadcast safely from sync/async orchestrator calls."""
        if not self.connections or self.loop is None:
            return
        try:
            running = asyncio.get_running_loop()
            running.create_task(self.broadcast_async(event))
        except RuntimeError:
            asyncio.run_coroutine_threadsafe(self.broadcast_async(event), self.loop)


@ws_router.websocket("/ws/dashboard")
async def dashboard_ws(websocket: WebSocket) -> None:
    hub: DashboardHub = websocket.app.state.ws_hub
    await hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(websocket)


@ws_router.websocket("/ws/buyer/{session_id}")
async def buyer_ws(websocket: WebSocket, session_id: str) -> None:
    """Live agent-to-agent WebSocket negotiation stream using BuyerMessageV1 JSON."""
    await websocket.accept()
    orch = websocket.app.state.orchestrator
    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                raw_json = json.loads(raw_text)
                if isinstance(raw_json, dict) and "session_id" not in raw_json:
                    raw_json["session_id"] = session_id
                msg = BuyerMessageV1.model_validate(raw_json)
                if msg.session_id != session_id:
                    await websocket.send_json(
                        {
                            "error": {
                                "code": "SESSION_ID_MISMATCH",
                                "message": "Path session_id must match payload session_id.",
                            }
                        }
                    )
                    continue
                reply = orch.handle_turn(
                    session_id=msg.session_id,
                    seq=msg.seq,
                    seller_id=msg.seller_id,
                    buyer_id=msg.buyer_id,
                    msg_type=msg.type,
                    item_id=msg.item_id,
                    qty=msg.qty,
                    price=msg.price,
                    currency=msg.currency,
                    text=msg.text,
                )
                await websocket.send_json(reply)
            except ValidationError as exc:
                await websocket.send_json(
                    {
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": "Invalid BuyerMessageV1 payload.",
                            "details": [
                                {"loc": list(e.get("loc", ())), "msg": e.get("msg", "")}
                                for e in exc.errors()
                            ],
                        }
                    }
                )
            except SessionError as exc:
                await websocket.send_json(
                    {"error": {"code": exc.code, "message": exc.message}}
                )
            except json.JSONDecodeError:
                await websocket.send_json(
                    {"error": {"code": "MALFORMED_JSON", "message": "Invalid JSON payload."}}
                )
    except WebSocketDisconnect:
        return
