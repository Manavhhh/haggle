"use client";

import React, { useState } from "react";
import { Plus, Save, Trash2 } from "lucide-react";
import { AppleCard, Button, EmptyState, StatusBadge } from "@/components/ui";
import { apiFetch, fmtMoney } from "@/lib/api";
import { Product, Seller } from "@/lib/types";

function calcFloor(cost: string, minMargin: string, sellerMargin: string): string {
  const c = Number(cost);
  const f = Math.max(Number(minMargin), Number(sellerMargin));
  if (Number.isNaN(c) || Number.isNaN(f) || f >= 100) return "0.00";
  return (Math.ceil((c / (1 - f / 100)) * 100) / 100).toFixed(2);
}

export function CatalogView({
  sellers,
  products,
  onChanged,
}: {
  sellers: Seller[];
  products: Product[];
  onChanged: () => Promise<void>;
}) {
  const [selectedSellerId, setSelectedSellerId] = useState<string>(sellers[0]?.id || "");
  const [drafts, setDrafts] = useState<Record<string, Partial<Product>>>({});
  const [newName, setNewName] = useState("");
  const [newPrice, setNewPrice] = useState("45.00");
  const [newCost, setNewCost] = useState("20.00");
  const [newStock, setNewStock] = useState(15);
  const [newMargin, setNewMargin] = useState("20.00");
  const [busy, setBusy] = useState(false);

  const activeSeller = sellers.find((s) => s.id === selectedSellerId) || sellers[0];
  const sellerProducts = products.filter((p) => p.seller_id === activeSeller?.id);

  const updateDraft = (id: string, field: keyof Product, val: string | number) => {
    setDrafts((prev) => ({
      ...prev,
      [id]: { ...(prev[id] || {}), [field]: val },
    }));
  };

  const saveProduct = async (p: Product) => {
    const merged = { ...p, ...(drafts[p.id] || {}) };
    setBusy(true);
    try {
      await apiFetch(`/api/v1/products/${p.id}`, {
        method: "PUT",
        body: JSON.stringify({
          seller_id: merged.seller_id,
          name: merged.name,
          description: merged.description,
          list_price: merged.list_price,
          cost: merged.cost,
          stock: Number(merged.stock),
          min_margin_pct: merged.min_margin_pct,
          bundle_partners: merged.bundle_partners,
        }),
      });
      setDrafts((prev) => {
        const copy = { ...prev };
        delete copy[p.id];
        return copy;
      });
      await onChanged();
    } finally {
      setBusy(false);
    }
  };

  const addProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSeller) return;
    setBusy(true);
    try {
      await apiFetch("/api/v1/products", {
        method: "POST",
        body: JSON.stringify({
          seller_id: activeSeller.id,
          name: newName,
          description: "Catalog item",
          list_price: newPrice,
          cost: newCost,
          stock: newStock,
          min_margin_pct: newMargin,
          bundle_partners: [],
        }),
      });
      setNewName("");
      await onChanged();
    } finally {
      setBusy(false);
    }
  };

  const deleteProd = async (id: string) => {
    await apiFetch(`/api/v1/products/${id}`, { method: "DELETE" });
    await onChanged();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Catalog</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Inline edit pricing, COGS, stock, and per-item minimum margin with live floor preview.
          </p>
        </div>
        <select
          aria-label="Filter catalog by seller"
          value={activeSeller?.id || ""}
          onChange={(e) => setSelectedSellerId(e.target.value)}
          className="rounded-xl px-4 py-2 text-sm font-medium bg-[var(--bg-elevated)] border border-[var(--border-subtle)]"
        >
          {sellers.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </div>

      <AppleCard>
        {sellerProducts.length === 0 ? (
          <EmptyState title="No products for this seller" body="Add a product below to begin selling." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-left text-xs text-[var(--text-secondary)]">
                  <th className="py-3 pr-4">Product</th>
                  <th className="py-3 px-2">List ($)</th>
                  <th className="py-3 px-2">Cost ($)</th>
                  <th className="py-3 px-2">Stock</th>
                  <th className="py-3 px-2">Min Margin %</th>
                  <th className="py-3 px-2">Computed Floor</th>
                  <th className="py-3 px-2">List Margin</th>
                  <th className="py-3 pl-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sellerProducts.map((p) => {
                  const row = { ...p, ...(drafts[p.id] || {}) };
                  const floor = calcFloor(
                    String(row.cost),
                    String(row.min_margin_pct),
                    activeSeller?.policy.margin_floor_pct || "15"
                  );
                  const listNum = Number(row.list_price);
                  const costNum = Number(row.cost);
                  const listMargin =
                    listNum > 0 ? (((listNum - costNum) / listNum) * 100).toFixed(1) : "0.0";
                  const dirty = Boolean(drafts[p.id]);
                  return (
                    <tr key={p.id} className="border-b border-[var(--border-subtle)] last:border-0">
                      <td className="py-3 pr-4">
                        <div className="font-medium">{p.name}</div>
                        <div className="text-xs text-[var(--text-secondary)] font-mono">{p.id}</div>
                      </td>
                      <td className="py-3 px-2">
                        <input
                          aria-label={`List price for ${p.name}`}
                          type="number"
                          step="0.01"
                          value={row.list_price}
                          onChange={(e) => updateDraft(p.id, "list_price", e.target.value)}
                          className="w-24 rounded-lg px-2 py-1.5 bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                        />
                      </td>
                      <td className="py-3 px-2">
                        <input
                          aria-label={`Cost for ${p.name}`}
                          type="number"
                          step="0.01"
                          value={row.cost}
                          onChange={(e) => updateDraft(p.id, "cost", e.target.value)}
                          className="w-24 rounded-lg px-2 py-1.5 bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                        />
                      </td>
                      <td className="py-3 px-2">
                        <input
                          aria-label={`Stock for ${p.name}`}
                          type="number"
                          value={row.stock}
                          onChange={(e) => updateDraft(p.id, "stock", Number(e.target.value))}
                          className="w-20 rounded-lg px-2 py-1.5 bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                        />
                      </td>
                      <td className="py-3 px-2">
                        <input
                          aria-label={`Min margin for ${p.name}`}
                          type="number"
                          step="0.5"
                          value={row.min_margin_pct}
                          onChange={(e) => updateDraft(p.id, "min_margin_pct", e.target.value)}
                          className="w-20 rounded-lg px-2 py-1.5 bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                        />
                      </td>
                      <td className="py-3 px-2 font-mono font-semibold text-[#0A84FF]">
                        {fmtMoney(floor, activeSeller?.currency)}
                      </td>
                      <td className="py-3 px-2">
                        <StatusBadge
                          label={`${listMargin}%`}
                          tone={Number(listMargin) >= Number(row.min_margin_pct) ? "green" : "red"}
                        />
                      </td>
                      <td className="py-3 pl-2 text-right space-x-2">
                        {dirty && (
                          <Button variant="primary" disabled={busy} onClick={() => saveProduct(p)}>
                            <Save className="w-3.5 h-3.5" aria-hidden="true" />
                            Save
                          </Button>
                        )}
                        <Button variant="danger" onClick={() => deleteProd(p.id)} ariaLabel={`Delete ${p.name}`}>
                          <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </AppleCard>

      <AppleCard>
        <h2 className="text-base font-semibold mb-3">Add Product to {activeSeller?.name}</h2>
        <form onSubmit={addProduct} className="grid grid-cols-1 sm:grid-cols-6 gap-3 items-end">
          <label className="sm:col-span-2 block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Name</span>
            <input
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Titanium Camp Kettle"
              className="w-full rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            />
          </label>
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">List ($)</span>
            <input
              required
              type="number"
              step="0.01"
              value={newPrice}
              onChange={(e) => setNewPrice(e.target.value)}
              className="w-full rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            />
          </label>
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Cost ($)</span>
            <input
              required
              type="number"
              step="0.01"
              value={newCost}
              onChange={(e) => setNewCost(e.target.value)}
              className="w-full rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            />
          </label>
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Min Margin %</span>
            <input
              required
              type="number"
              step="0.5"
              value={newMargin}
              onChange={(e) => setNewMargin(e.target.value)}
              className="w-full rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            />
          </label>
          <Button type="submit" variant="primary" disabled={busy}>
            <Plus className="w-4 h-4" aria-hidden="true" />
            Add Item
          </Button>
        </form>
      </AppleCard>
    </div>
  );
}
