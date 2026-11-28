"use client";

import React, { useState } from "react";
import { Plus, Pencil, Trash2, X } from "lucide-react";
import { AppleCard, Button, EmptyState, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { Seller, SellerPolicy } from "@/lib/types";

const DEFAULT_POLICY: SellerPolicy = {
  margin_floor_pct: "15.00",
  max_discount_pct: "25.00",
  max_qty_per_buyer: 5,
  max_rounds: 8,
  bundle_enabled: true,
  bundle_discount_pct: "10.00",
  free_shipping_threshold: "100.00",
  shipping_fee: "5.00",
  shipping_cost: "5.00",
};

export function SellersView({
  sellers,
  onChanged,
}: {
  sellers: Seller[];
  onChanged: () => Promise<void>;
}) {
  const [sheetOpen, setSheetOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [persona, setPersona] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [policy, setPolicy] = useState<SellerPolicy>(DEFAULT_POLICY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const openCreate = () => {
    setEditingId(null);
    setName("");
    setPersona("Helpful, margin-conscious specialist.");
    setCurrency("USD");
    setPolicy(DEFAULT_POLICY);
    setError(null);
    setSheetOpen(true);
  };

  const openEdit = (seller: Seller) => {
    setEditingId(seller.id);
    setName(seller.name);
    setPersona(seller.persona);
    setCurrency(seller.currency);
    setPolicy(seller.policy);
    setError(null);
    setSheetOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      if (editingId) {
        await apiFetch(`/api/v1/sellers/${editingId}`, {
          method: "PUT",
          body: JSON.stringify({ name, persona, currency, policy }),
        });
      } else {
        await apiFetch("/api/v1/sellers", {
          method: "POST",
          body: JSON.stringify({ name, persona, currency, policy }),
        });
      }
      setSheetOpen(false);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save seller");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    await apiFetch(`/api/v1/sellers/${id}`, { method: "DELETE" });
    await onChanged();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Sellers</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Configure autonomous storefronts, negotiation personas, and profit-floor guardrails.
          </p>
        </div>
        <Button variant="primary" onClick={openCreate}>
          <Plus className="w-4 h-4" aria-hidden="true" />
          Add Seller
        </Button>
      </div>

      {sellers.length === 0 ? (
        <EmptyState title="No sellers configured" body="Add a seller store to start negotiating." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {sellers.map((s) => (
            <AppleCard key={s.id} className="flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-semibold tracking-tight">{s.name}</h2>
                    <div className="text-xs text-[var(--text-secondary)] font-mono mt-0.5">{s.id}</div>
                  </div>
                  <StatusBadge label={s.currency} tone="blue" />
                </div>
                <p className="text-sm text-[var(--text-secondary)] mt-3 leading-relaxed">{s.persona}</p>
                <div className="grid grid-cols-2 gap-2 mt-4 text-xs">
                  <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                    <div className="text-[var(--text-secondary)]">Margin Floor</div>
                    <div className="font-semibold mt-0.5">{s.policy.margin_floor_pct}%</div>
                  </div>
                  <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                    <div className="text-[var(--text-secondary)]">Max Discount</div>
                    <div className="font-semibold mt-0.5">{s.policy.max_discount_pct}%</div>
                  </div>
                  <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                    <div className="text-[var(--text-secondary)]">Max Rounds</div>
                    <div className="font-semibold mt-0.5">{s.policy.max_rounds}</div>
                  </div>
                  <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                    <div className="text-[var(--text-secondary)]">Bundles</div>
                    <div className="font-semibold mt-0.5">
                      {s.policy.bundle_enabled ? `${s.policy.bundle_discount_pct}% off` : "Disabled"}
                    </div>
                  </div>
                </div>
              </div>
              <div className="flex items-center justify-end gap-2 pt-2 border-t border-[var(--border-subtle)]">
                <Button onClick={() => openEdit(s)} ariaLabel={`Edit ${s.name}`}>
                  <Pencil className="w-3.5 h-3.5" aria-hidden="true" />
                  Edit
                </Button>
                <Button variant="danger" onClick={() => handleDelete(s.id)} ariaLabel={`Delete ${s.name}`}>
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                </Button>
              </div>
            </AppleCard>
          ))}
        </div>
      )}

      {sheetOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={editingId ? "Edit Seller" : "Add Seller"}
          className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-sm"
        >
          <form
            onSubmit={handleSave}
            className="w-full max-w-md h-full overflow-y-auto bg-[var(--bg-elevated)] border-l border-[var(--border-subtle)] p-6 space-y-5 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold tracking-tight">
                {editingId ? "Edit Seller" : "Add Seller"}
              </h2>
              <button
                type="button"
                aria-label="Close sheet"
                onClick={() => setSheetOpen(false)}
                className="p-2 rounded-xl hover:bg-[var(--bg-subtle)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {error && (
              <div className="rounded-xl p-3 bg-red-500/10 text-[var(--semantic-red)] text-xs font-medium">
                {error}
              </div>
            )}

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Store Name</span>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Summit Gear Co."
                className="w-full rounded-xl px-3.5 py-2.5 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)] focus:outline-none focus:ring-2 focus:ring-[#0A84FF]"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Agent Persona</span>
              <textarea
                required
                rows={3}
                value={persona}
                onChange={(e) => setPersona(e.target.value)}
                className="w-full rounded-xl px-3.5 py-2.5 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)] focus:outline-none focus:ring-2 focus:ring-[#0A84FF]"
              />
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="block space-y-1.5">
                <span className="text-xs font-medium text-[var(--text-secondary)]">Currency</span>
                <input
                  required
                  maxLength={3}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                  className="w-full rounded-xl px-3.5 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                />
              </label>
              <label className="block space-y-1.5">
                <span className="text-xs font-medium text-[var(--text-secondary)]">Free Shipping ($)</span>
                <input
                  type="number"
                  min={0}
                  step="1"
                  value={Number(policy.free_shipping_threshold)}
                  onChange={(e) =>
                    setPolicy({ ...policy, free_shipping_threshold: Number(e.target.value).toFixed(2) })
                  }
                  className="w-full rounded-xl px-3.5 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                />
              </label>
            </div>

            <label className="block space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-[var(--text-secondary)]">Margin Floor</span>
                <span className="font-semibold">{policy.margin_floor_pct}%</span>
              </div>
              <input
                type="range"
                min={5}
                max={60}
                step={1}
                value={Number(policy.margin_floor_pct)}
                onChange={(e) =>
                  setPolicy({ ...policy, margin_floor_pct: Number(e.target.value).toFixed(2) })
                }
                className="w-full accent-[#0A84FF]"
              />
            </label>

            <label className="block space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-[var(--text-secondary)]">Max Discount</span>
                <span className="font-semibold">{policy.max_discount_pct}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={60}
                step={1}
                value={Number(policy.max_discount_pct)}
                onChange={(e) =>
                  setPolicy({ ...policy, max_discount_pct: Number(e.target.value).toFixed(2) })
                }
                className="w-full accent-[#0A84FF]"
              />
            </label>

            <label className="block space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-[var(--text-secondary)]">Max Rounds</span>
                <span className="font-semibold">{policy.max_rounds}</span>
              </div>
              <input
                type="range"
                min={2}
                max={15}
                step={1}
                value={policy.max_rounds}
                onChange={(e) => setPolicy({ ...policy, max_rounds: Number(e.target.value) })}
                className="w-full accent-[#0A84FF]"
              />
            </label>

            <label className="flex items-center justify-between rounded-xl p-3 bg-[var(--bg-subtle)]">
              <span className="text-sm font-medium">Enable Stall-to-Bundle Rescue</span>
              <input
                type="checkbox"
                checked={policy.bundle_enabled}
                onChange={(e) => setPolicy({ ...policy, bundle_enabled: e.target.checked })}
                className="w-4 h-4 accent-[#0A84FF]"
              />
            </label>

            <div className="flex justify-end gap-2 pt-3">
              <Button onClick={() => setSheetOpen(false)}>Cancel</Button>
              <Button type="submit" variant="primary" disabled={saving}>
                {saving ? "Saving..." : "Save Seller"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
