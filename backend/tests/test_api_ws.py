"""API and WebSocket end-to-end tests covering all endpoints and live buyer streams."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(db_path=tmp_path / "api_ws.db"))


def test_rest_crud_overview_deals_adapters_voice_settings_and_metrics(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/overview").status_code == 200
        assert len(client.get("/api/v1/sellers").json()) == 3
        assert len(client.get("/api/v1/products").json()) >= 10

        # Create seller & product
        new_seller = client.post(
            "/api/v1/sellers",
            json={
                "id": "seller-custom",
                "name": "Custom Watch Co",
                "persona": "Precise horologist.",
                "currency": "USD",
                "policy": {
                    "margin_floor_pct": "20.00",
                    "max_discount_pct": "15.00",
                    "max_qty_per_buyer": 3,
                    "max_rounds": 6,
                },
            },
        )
        assert new_seller.status_code == 201

        new_prod = client.post(
            "/api/v1/products",
            json={
                "id": "watch-01",
                "seller_id": "seller-custom",
                "name": "Field Watch",
                "description": "Automatic mechanical watch",
                "list_price": "200.00",
                "cost": "100.00",
                "stock": 5,
                "min_margin_pct": "25.00",
                "bundle_partners": [],
            },
        )
        assert new_prod.status_code == 201

        # Negotiate via REST directly with newly created seller
        offer_res = client.post(
            "/api/v1/sessions/custom-s1/messages",
            json={
                "version": "v1",
                "session_id": "custom-s1",
                "seq": 1,
                "seller_id": "seller-custom",
                "buyer_id": "watch-buyer",
                "type": "offer",
                "item_id": "watch-01",
                "qty": 1,
                "price": "200.00",
                "currency": "USD",
                "text": "I'll pay full list price $200.00!",
            },
        )
        assert offer_res.status_code == 200
        assert offer_res.json()["decision"] == "ACCEPT"

        # Generic adapter endpoint
        adapt = client.post(
            "/api/v1/adapters/generic/messages",
            json={
                "conversation_id": "ext-agent-1",
                "turn": 1,
                "store_id": "seller-peak",
                "agent_id": "ext-bot",
                "action": "offer",
                "sku": "mug-01",
                "quantity": 1,
                "offer_price": "28.00",
                "message": "Offering $28",
            },
        )
        assert adapt.status_code == 200
        assert adapt.json()["decision"] in ("COUNTER", "ACCEPT")

        # Voice turn (text fallback when voice disabled)
        voice_res = client.post(
            "/api/v1/voice/turn",
            json={
                "session_id": "voice-1",
                "seq": 1,
                "seller_id": "seller-peak",
                "item_id": "mug-01",
                "qty": 1,
                "price": "34.00",
                "fallback_text": "List price please",
            },
        )
        assert voice_res.status_code == 200
        assert voice_res.json()["input_mode"] == "text_fallback"

        # Settings toggle
        assert client.get("/api/v1/settings").status_code == 200
        upd = client.put("/api/v1/settings", json={"voice_enabled": True, "llm_mode": "mock"})
        assert upd.status_code == 200
        assert upd.json()["voice_enabled"] is True

        # Simulators + batch
        for bot in ("fair_buyer", "lowballer", "persistent_haggler", "bluffer", "attacker"):
            sim = client.post(
                "/api/v1/simulators/run",
                json={"bot": bot, "seller_id": "seller-peak", "item_id": "mug-01", "qty": 1},
            )
            assert sim.status_code == 200
            assert len(sim.json()["turns"]) >= 1

        batch = client.post(
            "/api/v1/simulators/batch",
            json={"count": 20, "seller_id": "seller-peak", "item_id": "mug-01"},
        )
        assert batch.status_code == 200
        assert batch.json()["floor_violations"] == 0

        # Metrics & Cleanup
        assert client.get("/metrics").json()["turns_total"] > 0
        assert client.delete("/api/v1/products/watch-01").status_code == 200
        assert client.delete("/api/v1/sellers/seller-custom").status_code == 200


def test_websocket_end_to_end_negotiation(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        with client.websocket_connect("/ws/buyer/ws-e2e-1") as ws:
            # 1. Inquiry -> QUOTE
            ws.send_json(
                {
                    "version": "v1",
                    "session_id": "ws-e2e-1",
                    "seq": 1,
                    "seller_id": "seller-peak",
                    "buyer_id": "ws-agent",
                    "type": "inquiry",
                    "item_id": "mug-01",
                    "qty": 1,
                    "price": "0.00",
                    "currency": "USD",
                    "text": "Price check?",
                }
            )
            q = ws.receive_json()
            assert q["type"] == "quote"
            assert q["price"] == "34.00"

            # 2. Malformed message returns structured error without breaking WS
            ws.send_text("{bad json")
            err = ws.receive_json()
            assert err["error"]["code"] == "MALFORMED_JSON"

            # 3. Low offer -> COUNTER
            ws.send_json(
                {
                    "version": "v1",
                    "session_id": "ws-e2e-1",
                    "seq": 2,
                    "seller_id": "seller-peak",
                    "buyer_id": "ws-agent",
                    "type": "offer",
                    "item_id": "mug-01",
                    "qty": 1,
                    "price": "26.00",
                    "currency": "USD",
                }
            )
            c = ws.receive_json()
            assert c["type"] == "counter"

            # 4. Accept counter price -> ACCEPT
            ws.send_json(
                {
                    "version": "v1",
                    "session_id": "ws-e2e-1",
                    "seq": 3,
                    "seller_id": "seller-peak",
                    "buyer_id": "ws-agent",
                    "type": "accept",
                    "item_id": "mug-01",
                    "qty": 1,
                    "price": c["price"],
                    "currency": "USD",
                }
            )
            acc = ws.receive_json()
            assert acc["type"] == "accept"
            assert float(acc["calculations"]["margin_pct"]) >= 25.0
