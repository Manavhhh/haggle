"""Versioned v1 Pydantic schemas for buyer/seller protocol and dashboard CRUD."""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, StrictBool, StrictInt, StrictStr, field_validator

from app.engine.policy import CENT, ProductSpec, SellerPolicy


def _validate_decimal(value: Decimal | int | str | float, *, allow_zero: bool = True) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid monetary value.")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Monetary value must be finite.")
        dec = Decimal(str(value))
    else:
        try:
            dec = Decimal(value)
        except Exception as exc:
            raise ValueError(f"Invalid Decimal value: {value}") from exc
    if not dec.is_finite():
        raise ValueError("Monetary value must be finite.")
    if allow_zero:
        if dec < Decimal("0"):
            raise ValueError("Monetary value cannot be negative.")
    elif dec <= Decimal("0"):
        raise ValueError("Monetary value must be > 0.")
    return dec.quantize(CENT)


class BuyerMessageV1(BaseModel):
    """Strict v1 incoming buyer-agent negotiation message."""

    model_config = {"extra": "forbid"}

    version: Literal["v1"] = "v1"
    session_id: StrictStr = Field(min_length=1, max_length=128)
    seq: StrictInt = Field(ge=1)
    seller_id: StrictStr = Field(min_length=1, max_length=128)
    buyer_id: StrictStr = Field(default="external-buyer-agent", min_length=1, max_length=128)
    type: Literal["inquiry", "offer", "counter", "accept", "reject", "bundle_response"]
    item_id: StrictStr = Field(min_length=1, max_length=128)
    qty: StrictInt
    price: Decimal
    currency: StrictStr = Field(default="USD", min_length=3, max_length=3)
    text: StrictStr | None = Field(default=None, max_length=1000)

    @field_validator("price", mode="before")
    @classmethod
    def _parse_price(cls, val: Decimal | int | str | float) -> Decimal:
        return _validate_decimal(val, allow_zero=True)

    @field_validator("currency")
    @classmethod
    def _upper_curr(cls, val: str) -> str:
        code = val.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("currency must be a 3-letter ISO code.")
        return code


class SellerUpsertRequest(BaseModel):
    """Create or update a seller store and its negotiation policy."""

    model_config = {"extra": "forbid"}

    id: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    name: StrictStr = Field(min_length=1, max_length=120)
    persona: StrictStr = Field(min_length=1, max_length=500)
    currency: StrictStr = Field(default="USD", min_length=3, max_length=3)
    policy: SellerPolicy


class ProductUpsertRequest(BaseModel):
    """Create or update a catalog item for a seller."""

    model_config = {"extra": "forbid"}

    id: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    seller_id: StrictStr = Field(min_length=1, max_length=64)
    name: StrictStr = Field(min_length=1, max_length=140)
    description: StrictStr = Field(default="", max_length=500)
    list_price: Decimal
    cost: Decimal
    stock: StrictInt = Field(ge=0)
    min_margin_pct: Decimal = Field(default=Decimal("15.00"), ge=Decimal("0"), lt=Decimal("100"))
    bundle_partners: list[StrictStr] = Field(default_factory=list)

    @field_validator("list_price", mode="before")
    @classmethod
    def _parse_list_price(cls, val: Decimal | int | str | float) -> Decimal:
        return _validate_decimal(val, allow_zero=False)

    @field_validator("cost", mode="before")
    @classmethod
    def _parse_cost(cls, val: Decimal | int | str | float) -> Decimal:
        return _validate_decimal(val, allow_zero=True)

    def to_spec(self, product_id: str) -> ProductSpec:
        return ProductSpec(
            id=product_id,
            seller_id=self.seller_id,
            name=self.name,
            description=self.description,
            list_price=self.list_price,
            cost=self.cost,
            stock=self.stock,
            min_margin_pct=self.min_margin_pct,
            bundle_partners=self.bundle_partners,
        )


class SimRunRequest(BaseModel):
    """Request to run a single buyer simulator or demo preset."""

    bot: Literal["lowballer", "persistent_haggler", "bluffer", "attacker", "fair_buyer"]
    seller_id: str = "seller-peak"
    item_id: str = "mug-01"
    qty: int = Field(default=1, ge=1, le=5)


class SimBatchRequest(BaseModel):
    """Request to run a batch of N simulated negotiations."""

    count: int = Field(default=100, ge=1, le=500)
    seller_id: str = "seller-peak"
    item_id: str = "mug-01"


class VoiceTurnRequest(BaseModel):
    """Voice-wrapped negotiation turn with automatic text fallback."""

    session_id: StrictStr = Field(min_length=1)
    seq: StrictInt = Field(ge=1)
    seller_id: StrictStr = Field(min_length=1)
    buyer_id: StrictStr = "voice-buyer"
    item_id: StrictStr = Field(min_length=1)
    qty: StrictInt = Field(default=1, ge=1)
    price: Decimal | None = None
    transcript: StrictStr | None = Field(default=None, max_length=1000)
    fallback_text: StrictStr | None = Field(default=None, max_length=1000)

    @field_validator("price", mode="before")
    @classmethod
    def _parse_opt_price(cls, val: Decimal | int | str | float | None) -> Decimal | None:
        if val is None:
            return None
        return _validate_decimal(val, allow_zero=True)


class SettingsUpdateRequest(BaseModel):
    """Runtime settings update for LLM mode/provider, voice toggle, and non-persisted session key."""

    llm_mode: Literal["mock", "live"] | None = None
    llm_provider: Literal["mock", "grok", "anthropic", "openai", "gemini"] | None = None
    api_key: StrictStr | None = Field(default=None, max_length=300)
    voice_enabled: StrictBool | None = None


class ArenaStartRequest(BaseModel):
    """Start an autonomous AI-vs-AI negotiation match with auto-retrieved seller/product info."""

    seller_id: StrictStr | None = None
    company_query: StrictStr | None = Field(default=None, max_length=120)
    item_id: StrictStr | None = None
    product_query: StrictStr | None = Field(default=None, max_length=120)
    qty: StrictInt = Field(default=1, ge=1, le=5)
    buyer_profile: Literal[
        "aggressive_shark",
        "emotional_storyteller",
        "analytical_strategist",
        "impatient_vip",
        "manipulation_tester",
    ] = "aggressive_shark"
    target_price: Decimal | None = None
    max_budget: Decimal | None = None
    mode: Literal["text", "voice"] = "text"

    @field_validator("target_price", "max_budget", mode="before")
    @classmethod
    def _parse_arena_prices(cls, val: Decimal | int | str | float | None) -> Decimal | None:
        if val is None:
            return None
        return _validate_decimal(val, allow_zero=False)
