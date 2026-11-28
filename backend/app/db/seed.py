"""Realistic seed data for initial sellers, catalogs, policies, and historical deals."""

from __future__ import annotations

from decimal import Decimal

from app.db.models import SQLiteStore, utc_iso
from app.engine.policy import ProductSpec, SellerPolicy


def seed_database(store: SQLiteStore) -> None:
    """Populate realistic default stores and products if the database is empty."""
    if store.list_sellers():
        return

    # 1. Peak & Pour Outfitters
    store.upsert_seller(
        seller_id="seller-peak",
        name="Peak & Pour Outfitters",
        persona="Warm, knowledgeable outdoor coffee specialist who values quality and fair bundles.",
        currency="USD",
        policy=SellerPolicy(
            margin_floor_pct=Decimal("15.00"),
            max_discount_pct=Decimal("25.00"),
            max_qty_per_buyer=5,
            max_rounds=8,
            bundle_enabled=True,
            bundle_discount_pct=Decimal("10.00"),
            free_shipping_threshold=Decimal("100.00"),
            shipping_fee=Decimal("5.00"),
            shipping_cost=Decimal("5.00"),
        ),
    )
    for prod in (
        ProductSpec(
            id="mug-01",
            seller_id="seller-peak",
            name="Ceramic Travel Mug",
            description="Double-wall matte ceramic commuter mug with leak-resistant lid.",
            list_price=Decimal("34.00"),
            cost=Decimal("15.00"),
            stock=25,
            min_margin_pct=Decimal("25.00"),
            bundle_partners=["beans-01", "dripper-01"],
        ),
        ProductSpec(
            id="beans-01",
            seller_id="seller-peak",
            name="Single-Origin Coffee Beans",
            description="12oz washed Ethiopian whole-bean roast with bergamot notes.",
            list_price=Decimal("22.00"),
            cost=Decimal("9.00"),
            stock=40,
            min_margin_pct=Decimal("25.00"),
            bundle_partners=["mug-01", "dripper-01"],
        ),
        ProductSpec(
            id="dripper-01",
            seller_id="seller-peak",
            name="Copper Pour-Over Dripper",
            description="Precision thermal pour-over cone for camp or kitchen.",
            list_price=Decimal("42.00"),
            cost=Decimal("19.00"),
            stock=18,
            min_margin_pct=Decimal("22.00"),
            bundle_partners=["beans-01", "mug-01"],
        ),
        ProductSpec(
            id="flask-01",
            seller_id="seller-peak",
            name="Insulated Camp Flask",
            description="24-hour vacuum insulated stainless field flask.",
            list_price=Decimal("48.00"),
            cost=Decimal("22.00"),
            stock=15,
            min_margin_pct=Decimal("20.00"),
            bundle_partners=["mug-01"],
        ),
    ):
        store.upsert_product(prod)

    # 2. Lumiere Studio Audio
    store.upsert_seller(
        seller_id="seller-lumiere",
        name="Lumiere Studio Audio",
        persona="Crisp, technical audio engineer focused on studio value and accessory pairings.",
        currency="USD",
        policy=SellerPolicy(
            margin_floor_pct=Decimal("18.00"),
            max_discount_pct=Decimal("20.00"),
            max_qty_per_buyer=4,
            max_rounds=8,
            bundle_enabled=True,
            bundle_discount_pct=Decimal("8.00"),
            free_shipping_threshold=Decimal("120.00"),
            shipping_fee=Decimal("6.00"),
            shipping_cost=Decimal("6.00"),
        ),
    )
    for prod in (
        ProductSpec(
            id="headphones-01",
            seller_id="seller-lumiere",
            name="Studio Reference Headphones",
            description="Open-back planar studio headphones for mastering.",
            list_price=Decimal("149.00"),
            cost=Decimal("78.00"),
            stock=12,
            min_margin_pct=Decimal("22.00"),
            bundle_partners=["cable-01", "dac-01"],
        ),
        ProductSpec(
            id="cable-01",
            seller_id="seller-lumiere",
            name="Braided Balanced Cable",
            description="6ft oxygen-free copper balanced studio cable.",
            list_price=Decimal("28.00"),
            cost=Decimal("10.00"),
            stock=35,
            min_margin_pct=Decimal("25.00"),
            bundle_partners=["headphones-01"],
        ),
        ProductSpec(
            id="dac-01",
            seller_id="seller-lumiere",
            name="Desktop DAC Amplifier",
            description="Compact CNC aluminum USB-C DAC and headphone amp.",
            list_price=Decimal("119.00"),
            cost=Decimal("62.00"),
            stock=10,
            min_margin_pct=Decimal("20.00"),
            bundle_partners=["headphones-01", "cable-01"],
        ),
    ):
        store.upsert_product(prod)

    # 3. Atelier Desk & Craft
    store.upsert_seller(
        seller_id="seller-atelier",
        name="Atelier Desk & Craft",
        persona="Minimalist industrial-design curator offering thoughtful workspace pairings.",
        currency="USD",
        policy=SellerPolicy(
            margin_floor_pct=Decimal("20.00"),
            max_discount_pct=Decimal("22.00"),
            max_qty_per_buyer=5,
            max_rounds=8,
            bundle_enabled=True,
            bundle_discount_pct=Decimal("10.00"),
            free_shipping_threshold=Decimal("100.00"),
            shipping_fee=Decimal("5.00"),
            shipping_cost=Decimal("5.00"),
        ),
    )
    for prod in (
        ProductSpec(
            id="stand-01",
            seller_id="seller-atelier",
            name="Anodized Laptop Stand",
            description="Machined bead-blasted aluminum riser with cable channel.",
            list_price=Decimal("78.00"),
            cost=Decimal("36.00"),
            stock=20,
            min_margin_pct=Decimal("24.00"),
            bundle_partners=["mat-01", "pen-01"],
        ),
        ProductSpec(
            id="mat-01",
            seller_id="seller-atelier",
            name="Merino Wool Desk Mat",
            description="4mm acoustic merino felt desk pad.",
            list_price=Decimal("44.00"),
            cost=Decimal("19.00"),
            stock=24,
            min_margin_pct=Decimal("25.00"),
            bundle_partners=["stand-01"],
        ),
        ProductSpec(
            id="pen-01",
            seller_id="seller-atelier",
            name="Solid Brass Rollerball Pen",
            description="Precision-turned raw brass pen that develops a natural patina.",
            list_price=Decimal("54.00"),
            cost=Decimal("24.00"),
            stock=30,
            min_margin_pct=Decimal("25.00"),
            bundle_partners=["stand-01", "mat-01"],
        ),
    ):
        store.upsert_product(prod)

    # Seed realistic initial closed deals so Overview analytics & Deals view show real baseline metrics
    now = utc_iso()
    sample_deals = [
        ("seed-deal-01", "seller-peak", "early-bird-buyer", "mug-01", "Ceramic Travel Mug", 1, "31.50", "36.50", "20.00", "16.50", "45.21", "USD", 0, 2),
        ("seed-deal-02", "seller-lumiere", "studio-buyer", "headphones-01", "Studio Reference Headphones + Braided Balanced Cable", 1, "162.84", "162.84", "94.00", "68.84", "42.27", "USD", 1, 4),
        ("seed-deal-03", "seller-atelier", "architect-agent", "stand-01", "Anodized Laptop Stand", 1, "70.20", "75.20", "41.00", "34.20", "45.48", "USD", 0, 3),
    ]
    with store.transaction() as conn:
        for row in sample_deals:
            conn.execute(
                """
                INSERT INTO deals (
                    session_id, seller_id, buyer_id, item_id, item_name, qty,
                    agreed_price, total_revenue, total_cost, profit, margin_pct,
                    currency, is_bundle, rounds_taken, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*row, now),
            )


def seed_demo_activity(orchestrator: object) -> None:
    """Populate initial live sessions, transcripts, and audit events via real orchestrator."""
    from app.agent.orchestrator import AgentOrchestrator
    from app.simulators.runner import run_single_simulator

    assert isinstance(orchestrator, AgentOrchestrator)
    if orchestrator.store.list_sessions():
        return

    presets = [
        ("fair_buyer", "seller-peak", "mug-01"),
        ("persistent_haggler", "seller-peak", "mug-01"),
        ("bluffer", "seller-atelier", "stand-01"),
        ("attacker", "seller-lumiere", "headphones-01"),
        ("lowballer", "seller-peak", "flask-01"),
    ]
    for bot, seller_id, item_id in presets:
        run_single_simulator(
            orchestrator,
            bot=bot,
            seller_id=seller_id,
            item_id=item_id,
            qty=1,
        )
