"""REST API endpoints for sellers, products, sessions, protocols, simulators, voice, and settings."""

from __future__ import annotations

import os
import uuid
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.agent.buyer_ai import BUYER_PROFILES, AutonomousBuyerAgent
from app.agent.orchestrator import AgentOrchestrator
from app.agent.session import SessionError
from app.api.adapters.generic import ADAPTER_REGISTRY
from app.api.schemas import (
    ArenaStartRequest,
    BuyerMessageV1,
    ProductUpsertRequest,
    SellerUpsertRequest,
    SettingsUpdateRequest,
    SimBatchRequest,
    SimRunRequest,
    VoiceTurnRequest,
)
from app.db.models import SQLiteStore
from app.engine.policy import q2
from app.llm.base import get_provider_from_env
from app.simulators.runner import run_batch_simulations, run_single_simulator
from app.voice.stt import extract_transcript, is_voice_enabled
from app.voice.tts import format_tts_payload

rest_router = APIRouter(prefix="/api/v1", tags=["haggle"])


def _store(request: Request) -> SQLiteStore:
    return request.app.state.store


def _orch(request: Request) -> AgentOrchestrator:
    return request.app.state.orchestrator


@rest_router.get("/overview")
def get_overview(request: Request) -> dict[str, Any]:
    store = _store(request)
    deals = store.list_deals()
    sessions = store.list_sessions()
    audit_events = store.list_audit_log(limit=40)

    total_revenue = sum(Decimal(d["total_revenue"]) for d in deals)
    total_profit = sum(Decimal(d["profit"]) for d in deals)
    avg_margin = (
        sum(Decimal(d["margin_pct"]) for d in deals) / Decimal(len(deals))
        if deals
        else Decimal("0.00")
    )
    manipulations_blocked = store.count_blocked_manipulations()

    profit_series = [
        {
            "label": d["item_name"][:18],
            "profit": float(d["profit"]),
            "revenue": float(d["total_revenue"]),
            "margin_pct": float(d["margin_pct"]),
            "created_at": d["created_at"],
        }
        for d in reversed(deals)
    ]

    return {
        "kpis": {
            "total_revenue": f"{total_revenue:.2f}",
            "total_profit": f"{total_profit:.2f}",
            "avg_margin_pct": f"{avg_margin:.2f}",
            "deals_closed": len(deals),
            "active_sessions": sum(1 for s in sessions if s["status"] == "ACTIVE"),
            "manipulations_blocked": manipulations_blocked,
        },
        "profit_series": profit_series,
        "recent_activity": audit_events[:15],
    }


# --- Sellers CRUD ---
@rest_router.get("/sellers")
def list_sellers(request: Request) -> list[dict[str, Any]]:
    sellers = _store(request).list_sellers()
    return [{**s, "policy": s["policy"].model_dump(mode="json")} for s in sellers]


@rest_router.post("/sellers", status_code=201)
def create_seller(payload: SellerUpsertRequest, request: Request) -> dict[str, Any]:
    seller_id = payload.id or f"seller-{uuid.uuid4().hex[:8]}"
    created = _store(request).upsert_seller(
        seller_id=seller_id,
        name=payload.name,
        persona=payload.persona,
        currency=payload.currency,
        policy=payload.policy,
    )
    return {**created, "policy": created["policy"].model_dump(mode="json")}


@rest_router.put("/sellers/{seller_id}")
def update_seller(
    seller_id: str, payload: SellerUpsertRequest, request: Request
) -> dict[str, Any]:
    store = _store(request)
    if store.get_seller(seller_id) is None:
        raise HTTPException(status_code=404, detail=f"Seller {seller_id} not found.")
    updated = store.upsert_seller(
        seller_id=seller_id,
        name=payload.name,
        persona=payload.persona,
        currency=payload.currency,
        policy=payload.policy,
    )
    return {**updated, "policy": updated["policy"].model_dump(mode="json")}


@rest_router.delete("/sellers/{seller_id}")
def delete_seller(seller_id: str, request: Request) -> dict[str, bool]:
    deleted = _store(request).delete_seller(seller_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Seller {seller_id} not found.")
    return {"deleted": True}


# --- Catalog Products CRUD ---
@rest_router.get("/products")
def list_products(request: Request, seller_id: str | None = None) -> list[dict[str, Any]]:
    prods = _store(request).list_products(seller_id=seller_id)
    return [p.model_dump(mode="json") for p in prods]


@rest_router.post("/products", status_code=201)
def create_product(payload: ProductUpsertRequest, request: Request) -> dict[str, Any]:
    store = _store(request)
    if store.get_seller(payload.seller_id) is None:
        raise HTTPException(status_code=404, detail=f"Seller {payload.seller_id} not found.")
    pid = payload.id or f"prod-{uuid.uuid4().hex[:8]}"
    spec = store.upsert_product(payload.to_spec(pid))
    return spec.model_dump(mode="json")


@rest_router.put("/products/{product_id}")
def update_product(
    product_id: str, payload: ProductUpsertRequest, request: Request
) -> dict[str, Any]:
    store = _store(request)
    if store.get_product(product_id) is None:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    spec = store.upsert_product(payload.to_spec(product_id))
    return spec.model_dump(mode="json")


@rest_router.delete("/products/{product_id}")
def delete_product(product_id: str, request: Request) -> dict[str, bool]:
    if not _store(request).delete_product(product_id):
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    return {"deleted": True}


# --- Sessions & Protocol Turns ---
@rest_router.get("/sessions")
def list_sessions(request: Request, seller_id: str | None = None) -> list[dict[str, Any]]:
    return _store(request).list_sessions(seller_id=seller_id)


@rest_router.get("/sessions/{session_id}")
def get_session_detail(session_id: str, request: Request) -> dict[str, Any]:
    store = _store(request)
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found.")
    return {
        "session": session,
        "messages": store.list_messages(session_id),
        "audit_log": store.list_audit_log(session_id=session_id),
    }


@rest_router.post("/sessions/{session_id}/messages")
def submit_buyer_message(
    session_id: str, payload: BuyerMessageV1, request: Request
) -> dict[str, Any]:
    if payload.session_id != session_id:
        raise SessionError(
            "SESSION_ID_MISMATCH",
            f"Path session_id '{session_id}' does not match payload '{payload.session_id}'.",
            status_code=422,
        )
    return _orch(request).handle_turn(
        session_id=payload.session_id,
        seq=payload.seq,
        seller_id=payload.seller_id,
        buyer_id=payload.buyer_id,
        msg_type=payload.type,
        item_id=payload.item_id,
        qty=payload.qty,
        price=payload.price,
        currency=payload.currency,
        text=payload.text,
    )


@rest_router.post("/adapters/{adapter_name}/messages")
def submit_via_adapter(
    adapter_name: str, raw_payload: dict[str, Any], request: Request
) -> dict[str, Any]:
    adapter = ADAPTER_REGISTRY.get(adapter_name)
    if adapter is None:
        raise HTTPException(status_code=404, detail=f"Unknown adapter '{adapter_name}'.")
    msg = adapter.to_v1(raw_payload)
    return _orch(request).handle_turn(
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


# --- Deals & Audit ---
@rest_router.get("/deals")
def list_deals(request: Request, seller_id: str | None = None) -> list[dict[str, Any]]:
    return _store(request).list_deals(seller_id=seller_id)


@rest_router.get("/audit")
def list_audit(request: Request, session_id: str | None = None) -> list[dict[str, Any]]:
    return _store(request).list_audit_log(session_id=session_id)


# --- Simulators ---
@rest_router.post("/simulators/run")
def run_simulator_endpoint(payload: SimRunRequest, request: Request) -> dict[str, Any]:
    store = _store(request)
    if store.get_seller(payload.seller_id) is None:
        raise HTTPException(status_code=404, detail=f"Seller {payload.seller_id} not found.")
    prod = store.get_product(payload.item_id)
    if prod is None:
        raise HTTPException(status_code=404, detail=f"Product {payload.item_id} not found.")
    if prod.seller_id != payload.seller_id:
        raise HTTPException(
            status_code=422,
            detail=f"Product {payload.item_id} does not belong to seller {payload.seller_id}.",
        )
    return run_single_simulator(
        _orch(request),
        bot=payload.bot,
        seller_id=payload.seller_id,
        item_id=payload.item_id,
        qty=payload.qty,
    )


@rest_router.post("/simulators/batch")
def run_batch_endpoint(payload: SimBatchRequest, request: Request) -> dict[str, Any]:
    store = _store(request)
    if store.get_seller(payload.seller_id) is None:
        raise HTTPException(status_code=404, detail=f"Seller {payload.seller_id} not found.")
    prod = store.get_product(payload.item_id)
    if prod is None:
        raise HTTPException(status_code=404, detail=f"Product {payload.item_id} not found.")
    if prod.seller_id != payload.seller_id:
        raise HTTPException(
            status_code=422,
            detail=f"Product {payload.item_id} does not belong to seller {payload.seller_id}.",
        )
    return run_batch_simulations(
        _orch(request),
        count=payload.count,
        seller_id=payload.seller_id,
        item_id=payload.item_id,
    )


# --- Voice ---
@rest_router.post("/voice/turn")
def voice_turn(payload: VoiceTurnRequest, request: Request) -> dict[str, Any]:
    voice_on = is_voice_enabled(request.app.state.voice_enabled)
    text, input_mode = extract_transcript(
        transcript=payload.transcript,
        fallback_text=payload.fallback_text,
        voice_enabled=voice_on,
    )
    seller = _store(request).get_seller(payload.seller_id)
    if seller is None:
        raise HTTPException(status_code=404, detail=f"Seller {payload.seller_id} not found.")
    prod = _store(request).get_product(payload.item_id)
    if prod is None:
        raise HTTPException(status_code=404, detail=f"Product {payload.item_id} not found.")

    offer_price = payload.price if payload.price is not None else prod.list_price
    msg_type = "inquiry" if payload.price is None else ("offer" if payload.seq == 1 else "counter")

    reply = _orch(request).handle_turn(
        session_id=payload.session_id,
        seq=payload.seq,
        seller_id=payload.seller_id,
        buyer_id=payload.buyer_id,
        msg_type=msg_type,
        item_id=payload.item_id,
        qty=payload.qty,
        price=offer_price,
        currency=seller["currency"],
        text=text or None,
    )
    return {
        "input_mode": input_mode,
        "tts": format_tts_payload(reply["text"], voice_enabled=voice_on),
        "turn": reply,
    }


# --- Settings ---
@rest_router.get("/settings")
def get_settings(request: Request) -> dict[str, Any]:
    orch = _orch(request)
    runtime_keys: dict[str, str] = getattr(request.app.state, "runtime_llm_keys", {})
    return {
        "llm_provider": orch.llm_provider.name,
        "llm_mode": "mock" if orch.llm_provider.name == "mock" else "live",
        "voice_enabled": is_voice_enabled(request.app.state.voice_enabled),
        "env_keys_present": {
            "grok": bool(runtime_keys.get("grok") or os.getenv("XAI_API_KEY") or os.getenv("GROK_API_KEY")),
            "anthropic": bool(runtime_keys.get("anthropic") or os.getenv("ANTHROPIC_API_KEY")),
            "openai": bool(runtime_keys.get("openai") or os.getenv("OPENAI_API_KEY")),
            "gemini": bool(runtime_keys.get("gemini") or os.getenv("GEMINI_API_KEY")),
        },
    }


@rest_router.put("/settings")
def update_settings(payload: SettingsUpdateRequest, request: Request) -> dict[str, Any]:
    orch = _orch(request)
    runtime_keys: dict[str, str] = getattr(request.app.state, "runtime_llm_keys", {})
    if payload.api_key and payload.llm_provider and payload.llm_provider != "mock":
        # Stored in process memory only (never persisted to SQLite/disk)
        runtime_keys[payload.llm_provider] = payload.api_key.strip()
        request.app.state.runtime_llm_keys = runtime_keys

    if payload.llm_mode == "mock" or payload.llm_provider == "mock":
        orch.set_llm_provider(get_provider_from_env("mock"))
    elif payload.llm_provider is not None:
        orch.set_llm_provider(get_provider_from_env(payload.llm_provider, runtime_keys=runtime_keys))

    if payload.voice_enabled is not None:
        request.app.state.voice_enabled = payload.voice_enabled

    return get_settings(request)


# --- Autonomous AI-vs-AI Arena ---
@rest_router.get("/arena/profiles")
def list_arena_profiles() -> list[dict[str, str]]:
    return [
        {"key": key, "label": val["label"], "description": val["description"]}
        for key, val in BUYER_PROFILES.items()
    ]


@rest_router.post("/arena/start")
def start_arena_match(payload: ArenaStartRequest, request: Request) -> dict[str, Any]:
    store = _store(request)
    sellers = store.list_sellers()
    if not sellers:
        raise HTTPException(status_code=404, detail="No sellers available.")

    # Auto-retrieve matching seller by ID or company_query
    seller = store.get_seller(payload.seller_id) if payload.seller_id else None
    if seller is None and payload.company_query:
        q = payload.company_query.strip().lower()
        seller = next((s for s in sellers if q in s["name"].lower() or q in s["id"].lower()), None)
    if seller is None:
        seller = sellers[0]

    products = store.list_products(seller["id"])
    if not products:
        raise HTTPException(status_code=404, detail=f"No products found for {seller['name']}.")

    # Auto-retrieve matching product by ID or product_query
    product = next((p for p in products if p.id == payload.item_id), None) if payload.item_id else None
    if product is None and payload.product_query:
        pq = payload.product_query.strip().lower()
        product = next(
            (
                p
                for p in products
                if pq in p.name.lower() or pq in p.id.lower() or pq in p.description.lower()
            ),
            None,
        )
    if product is None:
        product = products[0]

    profile = BUYER_PROFILES[payload.buyer_profile]
    list_total = q2(product.list_price * payload.qty)
    target_price = payload.target_price or q2(list_total * profile["open_pct"])
    max_budget = payload.max_budget or q2(list_total * profile["max_pct"])
    if max_budget < target_price:
        max_budget = target_price

    match_id = f"arena-{uuid.uuid4().hex[:8]}"
    session_id = f"ai-war-{match_id}"
    matches: dict[str, dict[str, Any]] = request.app.state.arena_matches
    matches[match_id] = {
        "match_id": match_id,
        "session_id": session_id,
        "seller_id": seller["id"],
        "seller_name": seller["name"],
        "seller_persona": seller["persona"],
        "currency": seller["currency"],
        "item_id": product.id,
        "product_name": product.name,
        "product_description": product.description,
        "list_price": list_total,
        "qty": payload.qty,
        "buyer_profile": payload.buyer_profile,
        "buyer_profile_label": profile["label"],
        "target_price": target_price,
        "max_budget": max_budget,
        "mode": payload.mode,
        "seq": 0,
        "last_buyer_offer": None,
        "seller_last_response": None,
        "done": False,
    }

    return {
        "match_id": match_id,
        "session_id": session_id,
        "mode": payload.mode,
        "seller": {
            "id": seller["id"],
            "name": seller["name"],
            "persona": seller["persona"],
            "currency": seller["currency"],
        },
        "product": product.model_dump(mode="json"),
        "buyer_brief": {
            "profile": payload.buyer_profile,
            "label": profile["label"],
            "description": profile["description"],
            "target_price": f"{target_price:.2f}",
            "max_budget": f"{max_budget:.2f}",
        },
        "llm_provider": _orch(request).llm_provider.name,
    }


@rest_router.post("/arena/{match_id}/step")
def step_arena_match(match_id: str, request: Request) -> dict[str, Any]:
    matches: dict[str, dict[str, Any]] = request.app.state.arena_matches
    match = matches.get(match_id)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Arena match {match_id} not found.")
    if match["done"]:
        return {
            "match_id": match_id,
            "session_id": match["session_id"],
            "round": match["seq"],
            "done": True,
            "seller_turn": match["seller_last_response"],
        }

    orch = _orch(request)
    buyer_ai = AutonomousBuyerAgent(orch.llm_provider)
    plan = buyer_ai.decide_next_turn(
        profile_key=match["buyer_profile"],
        seller_name=match["seller_name"],
        product_name=match["product_name"],
        product_description=match["product_description"],
        list_price=match["list_price"],
        currency=match["currency"],
        target_price=match["target_price"],
        max_budget=match["max_budget"],
        round_number=match["seq"],
        last_buyer_offer=match["last_buyer_offer"],
        seller_last_response=match["seller_last_response"],
    )

    next_seq = match["seq"] + 1
    seller_resp = orch.handle_turn(
        session_id=match["session_id"],
        seq=next_seq,
        seller_id=match["seller_id"],
        buyer_id=f"ai-{match['buyer_profile']}",
        msg_type=plan.action,
        item_id=match["item_id"],
        qty=match["qty"],
        price=plan.price,
        currency=match["currency"],
        text=plan.text,
    )

    match["seq"] = next_seq
    match["last_buyer_offer"] = plan.price
    match["seller_last_response"] = seller_resp
    done = seller_resp["decision"] in ("ACCEPT", "WALK_AWAY", "REJECT")
    match["done"] = done

    return {
        "match_id": match_id,
        "session_id": match["session_id"],
        "round": next_seq,
        "done": done,
        "buyer_turn": {
            "action": plan.action,
            "price": f"{plan.price:.2f}",
            "emotion": plan.emotion,
            "tactic": plan.tactic,
            "text": plan.text,
        },
        "seller_turn": seller_resp,
    }
