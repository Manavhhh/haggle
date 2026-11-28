"""SQLite persistence layer for sellers, products, policies, sessions, messages, deals, and audit log."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from app.engine.policy import ProductSpec, SellerPolicy

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sellers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    persona TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    seller_id TEXT PRIMARY KEY,
    margin_floor_pct TEXT NOT NULL,
    max_discount_pct TEXT NOT NULL,
    max_qty_per_buyer INTEGER NOT NULL,
    max_rounds INTEGER NOT NULL,
    bundle_enabled INTEGER NOT NULL,
    bundle_discount_pct TEXT NOT NULL,
    free_shipping_threshold TEXT NOT NULL,
    shipping_fee TEXT NOT NULL,
    shipping_cost TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    seller_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    list_price TEXT NOT NULL,
    cost TEXT NOT NULL,
    stock INTEGER NOT NULL,
    min_margin_pct TEXT NOT NULL,
    bundle_partners_json TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    seller_id TEXT NOT NULL,
    buyer_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    qty INTEGER NOT NULL,
    currency TEXT NOT NULL,
    status TEXT NOT NULL,
    round_number INTEGER NOT NULL DEFAULT 0,
    current_counter TEXT,
    prev_buyer_offer TEXT,
    stalled_rounds INTEGER NOT NULL DEFAULT 0,
    bundle_offered INTEGER NOT NULL DEFAULT 0,
    bundle_items_json TEXT,
    bundle_price TEXT,
    manipulation_strikes INTEGER NOT NULL DEFAULT 0,
    last_decision_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    sender TEXT NOT NULL,
    type TEXT NOT NULL,
    item_id TEXT NOT NULL,
    qty INTEGER NOT NULL,
    price TEXT NOT NULL,
    currency TEXT NOT NULL,
    text TEXT,
    request_hash TEXT,
    response_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_messages_idempotent
    ON messages(session_id, seq, sender);

CREATE TABLE IF NOT EXISTS deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT UNIQUE NOT NULL,
    seller_id TEXT NOT NULL,
    buyer_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    item_name TEXT NOT NULL,
    qty INTEGER NOT NULL,
    agreed_price TEXT NOT NULL,
    total_revenue TEXT NOT NULL,
    total_cost TEXT NOT NULL,
    profit TEXT NOT NULL,
    margin_pct TEXT NOT NULL,
    currency TEXT NOT NULL,
    is_bundle INTEGER NOT NULL DEFAULT 0,
    rounds_taken INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    seller_id TEXT,
    seq INTEGER,
    event_type TEXT NOT NULL,
    decision TEXT,
    reason_code TEXT,
    guard_flagged INTEGER NOT NULL DEFAULT 0,
    guard_notes_json TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_seller ON products(seller_id);
CREATE INDEX IF NOT EXISTS idx_sessions_seller ON sessions(seller_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_deals_seller ON deals(seller_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_session ON audit_log(session_id, id);
"""


def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteStore:
    """Thread-safe SQLite repository with WAL mode and explicit transactions."""

    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self.db_path = str(db_path)
        self._mem_conn: sqlite3.Connection | None = None
        if self.db_path == ":memory:":
            self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._mem_conn.row_factory = sqlite3.Row
        else:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._mem_conn is not None:
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(SCHEMA_SQL)
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            if self._mem_conn is None:
                conn.close()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn
        finally:
            if self._mem_conn is None:
                conn.close()

    def close(self) -> None:
        if self._mem_conn is not None:
            self._mem_conn.close()
            self._mem_conn = None

    # --- Sellers & Policies ---
    def upsert_seller(
        self,
        *,
        seller_id: str,
        name: str,
        persona: str,
        currency: str,
        policy: SellerPolicy,
    ) -> dict[str, Any]:
        now = utc_iso()
        with self.transaction() as conn:
            existing = conn.execute(
                "SELECT created_at FROM sellers WHERE id = ?", (seller_id,)
            ).fetchone()
            created_at = existing["created_at"] if existing else now
            conn.execute(
                """
                INSERT INTO sellers (id, name, persona, currency, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    persona = excluded.persona,
                    currency = excluded.currency,
                    updated_at = excluded.updated_at
                """,
                (seller_id, name, persona, currency.upper(), created_at, now),
            )
            conn.execute(
                """
                INSERT INTO policies (
                    seller_id, margin_floor_pct, max_discount_pct, max_qty_per_buyer,
                    max_rounds, bundle_enabled, bundle_discount_pct,
                    free_shipping_threshold, shipping_fee, shipping_cost
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(seller_id) DO UPDATE SET
                    margin_floor_pct = excluded.margin_floor_pct,
                    max_discount_pct = excluded.max_discount_pct,
                    max_qty_per_buyer = excluded.max_qty_per_buyer,
                    max_rounds = excluded.max_rounds,
                    bundle_enabled = excluded.bundle_enabled,
                    bundle_discount_pct = excluded.bundle_discount_pct,
                    free_shipping_threshold = excluded.free_shipping_threshold,
                    shipping_fee = excluded.shipping_fee,
                    shipping_cost = excluded.shipping_cost
                """,
                (
                    seller_id,
                    str(policy.margin_floor_pct),
                    str(policy.max_discount_pct),
                    policy.max_qty_per_buyer,
                    policy.max_rounds,
                    int(policy.bundle_enabled),
                    str(policy.bundle_discount_pct),
                    str(policy.free_shipping_threshold),
                    str(policy.shipping_fee),
                    str(policy.shipping_cost),
                ),
            )
        return self.get_seller(seller_id)  # type: ignore[return-value]

    def get_seller(self, seller_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            s_row = conn.execute("SELECT * FROM sellers WHERE id = ?", (seller_id,)).fetchone()
            if s_row is None:
                return None
            p_row = conn.execute(
                "SELECT * FROM policies WHERE seller_id = ?", (seller_id,)
            ).fetchone()
        return self._seller_dict(s_row, p_row)

    def list_sellers(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            s_rows = conn.execute("SELECT * FROM sellers ORDER BY created_at ASC").fetchall()
            out: list[dict[str, Any]] = []
            for s_row in s_rows:
                p_row = conn.execute(
                    "SELECT * FROM policies WHERE seller_id = ?", (s_row["id"],)
                ).fetchone()
                out.append(self._seller_dict(s_row, p_row))
        return out

    def delete_seller(self, seller_id: str) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM sellers WHERE id = ?", (seller_id,))
            return cur.rowcount > 0

    # --- Products ---
    def upsert_product(self, product: ProductSpec) -> ProductSpec:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO products (
                    id, seller_id, name, description, list_price, cost, stock,
                    min_margin_pct, bundle_partners_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    seller_id = excluded.seller_id,
                    name = excluded.name,
                    description = excluded.description,
                    list_price = excluded.list_price,
                    cost = excluded.cost,
                    stock = excluded.stock,
                    min_margin_pct = excluded.min_margin_pct,
                    bundle_partners_json = excluded.bundle_partners_json
                """,
                (
                    product.id,
                    product.seller_id,
                    product.name,
                    product.description,
                    str(product.list_price),
                    str(product.cost),
                    product.stock,
                    str(product.min_margin_pct),
                    json.dumps(product.bundle_partners),
                ),
            )
        return product

    def list_products(self, seller_id: str | None = None) -> list[ProductSpec]:
        with self.connection() as conn:
            if seller_id is not None:
                rows = conn.execute(
                    "SELECT * FROM products WHERE seller_id = ? ORDER BY name ASC", (seller_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM products ORDER BY seller_id, name ASC").fetchall()
        return [self._row_to_product(r) for r in rows]

    def get_product(self, product_id: str) -> ProductSpec | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return self._row_to_product(row) if row else None

    def delete_product(self, product_id: str) -> bool:
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
            return cur.rowcount > 0

    # --- Sessions, Messages, Deals, Audit ---
    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    def list_sessions(self, seller_id: str | None = None) -> list[dict[str, Any]]:
        with self.connection() as conn:
            if seller_id:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE seller_id = ? ORDER BY updated_at DESC",
                    (seller_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def get_idempotent_message(
        self, session_id: str, seq: int
    ) -> tuple[str | None, dict[str, Any] | None]:
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT request_hash, response_json
                FROM messages
                WHERE session_id = ? AND seq = ? AND sender = 'buyer'
                """,
                (session_id, seq),
            ).fetchone()
        if row is None:
            return None, None
        return row["request_hash"], json.loads(row["response_json"]) if row["response_json"] else None

    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_deals(self, seller_id: str | None = None) -> list[dict[str, Any]]:
        with self.connection() as conn:
            if seller_id:
                rows = conn.execute(
                    "SELECT * FROM deals WHERE seller_id = ? ORDER BY id DESC", (seller_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM deals ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def list_audit_log(
        self, *, session_id: str | None = None, limit: int = 200
    ) -> list[dict[str, Any]]:
        with self.connection() as conn:
            if session_id:
                rows = conn.execute(
                    "SELECT * FROM audit_log WHERE session_id = ? ORDER BY id ASC",
                    (session_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["guard_notes"] = json.loads(item.pop("guard_notes_json"))
            item["payload"] = json.loads(item.pop("payload_json"))
            out.append(item)
        return out

    def count_blocked_manipulations(self) -> int:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM audit_log WHERE guard_flagged = 1"
            ).fetchone()
        return int(row["cnt"]) if row else 0

    @staticmethod
    def _seller_dict(s_row: Any, p_row: Any) -> dict[str, Any]:
        policy = SellerPolicy(
            margin_floor_pct=Decimal(p_row["margin_floor_pct"]),
            max_discount_pct=Decimal(p_row["max_discount_pct"]),
            max_qty_per_buyer=p_row["max_qty_per_buyer"],
            max_rounds=p_row["max_rounds"],
            bundle_enabled=bool(p_row["bundle_enabled"]),
            bundle_discount_pct=Decimal(p_row["bundle_discount_pct"]),
            free_shipping_threshold=Decimal(p_row["free_shipping_threshold"]),
            shipping_fee=Decimal(p_row["shipping_fee"]),
            shipping_cost=Decimal(p_row["shipping_cost"]),
        )
        return {
            "id": s_row["id"],
            "name": s_row["name"],
            "persona": s_row["persona"],
            "currency": s_row["currency"],
            "policy": policy,
            "created_at": s_row["created_at"],
            "updated_at": s_row["updated_at"],
        }

    @staticmethod
    def _row_to_product(row: Any) -> ProductSpec:
        return ProductSpec(
            id=row["id"],
            seller_id=row["seller_id"],
            name=row["name"],
            description=row["description"],
            list_price=Decimal(row["list_price"]),
            cost=Decimal(row["cost"]),
            stock=row["stock"],
            min_margin_pct=Decimal(row["min_margin_pct"]),
            bundle_partners=json.loads(row["bundle_partners_json"]),
        )
