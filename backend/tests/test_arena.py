"""Tests for AI-vs-AI Arena, auto-retrieval, Grok adapter selection, and psychology framing."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_ai_vs_ai_arena_auto_retrieval_and_autonomous_battle(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "arena.db", seed=True)
    with TestClient(app) as client:
        # Auto-retrieve seller and product from natural queries ("Peak", "Mug")
        start = client.post(
            "/api/v1/arena/start",
            json={
                "company_query": "Peak",
                "product_query": "Mug",
                "buyer_profile": "analytical_strategist",
                "mode": "text",
            },
        )
        assert start.status_code == 200
        meta = start.json()
        assert meta["seller"]["id"] == "seller-peak"
        assert meta["product"]["id"] == "mug-01"
        match_id = meta["match_id"]

        # Step autonomously until deal closes or walks away without any human input
        final_step = None
        for _ in range(10):
            step = client.post(f"/api/v1/arena/{match_id}/step")
            assert step.status_code == 200
            data = step.json()
            final_step = data
            assert "buyer_turn" in data
            assert "seller_turn" in data
            assert "psychology" in data["seller_turn"]
            if data["done"]:
                break

        assert final_step is not None and final_step["done"] is True
        assert final_step["seller_turn"]["decision"] == "ACCEPT"
        assert float(final_step["seller_turn"]["calculations"]["margin_pct"]) >= 25.0


def test_arena_manipulation_tester_blocked_and_grok_runtime_key(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "arena_atk.db", seed=True)
    with TestClient(app) as client:
        # Verify runtime Grok key registration works in memory and resets cleanly to mock
        upd = client.put(
            "/api/v1/settings",
            json={"llm_mode": "live", "llm_provider": "grok", "api_key": "xai-test-key"},
        )
        assert upd.status_code == 200
        assert upd.json()["llm_provider"] == "grok"
        assert upd.json()["env_keys_present"]["grok"] is True

        # Switch back to mock so offline arena runs cleanly
        client.put("/api/v1/settings", json={"llm_mode": "mock", "llm_provider": "mock"})

        start = client.post(
            "/api/v1/arena/start",
            json={
                "seller_id": "seller-peak",
                "item_id": "mug-01",
                "buyer_profile": "manipulation_tester",
                "mode": "voice",
            },
        ).json()

        done = False
        last = None
        for _ in range(5):
            last = client.post(f"/api/v1/arena/{start['match_id']}/step").json()
            if last["done"]:
                done = True
                break
        assert done is True
        assert last["seller_turn"]["decision"] == "WALK_AWAY"
        assert last["seller_turn"]["guard_blocked_input"] is True
