"use client";

import React, { useState } from "react";
import { X } from "lucide-react";
import { AppleCard, EmptyState, StatusBadge } from "@/components/ui";
import { apiFetch, fmtMoney } from "@/lib/api";
import { DealRecord, Seller, SessionMessageRow } from "@/lib/types";

export function DealsView({
  deals,
  sellers,
}: {
  deals: DealRecord[];
  sellers: Seller[];
}) {
  const [sellerFilter, setSellerFilter] = useState("ALL");
  const [bundleFilter, setBundleFilter] = useState("ALL");
  const [selectedDeal, setSelectedDeal] = useState<DealRecord | null>(null);
  const [timeline, setTimeline] = useState<SessionMessageRow[]>([]);

  const filtered = deals.filter((d) => {
    if (sellerFilter !== "ALL" && d.seller_id !== sellerFilter) return false;
    if (bundleFilter === "BUNDLE" && !d.is_bundle) return false;
    if (bundleFilter === "SINGLE" && d.is_bundle) return false;
    return true;
  });

  const openTimeline = async (deal: DealRecord) => {
    setSelectedDeal(deal);
    try {
      const detail = await apiFetch<{ messages: SessionMessageRow[] }>(
        `/api/v1/sessions/${deal.session_id}`
      );
      setTimeline(detail.messages);
    } catch {
      setTimeline([]);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Deals</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Audit-verified closed deals with revenue, COGS, profit, and round timeline.
          </p>
        </div>
        <div className="flex gap-2">
          <select
            aria-label="Filter deals by seller"
            value={sellerFilter}
            onChange={(e) => setSellerFilter(e.target.value)}
            className="rounded-xl px-3 py-2 text-sm bg-[var(--bg-elevated)] border border-[var(--border-subtle)]"
          >
            <option value="ALL">All Sellers</option>
            {sellers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter deals by bundle type"
            value={bundleFilter}
            onChange={(e) => setBundleFilter(e.target.value)}
            className="rounded-xl px-3 py-2 text-sm bg-[var(--bg-elevated)] border border-[var(--border-subtle)]"
          >
            <option value="ALL">All Types</option>
            <option value="SINGLE">Single Item</option>
            <option value="BUNDLE">Bundle</option>
          </select>
        </div>
      </div>

      <AppleCard>
        {filtered.length === 0 ? (
          <EmptyState title="No matching deals" body="Adjust filters or close a negotiation to see deals." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-left text-xs text-[var(--text-secondary)]">
                  <th className="py-3 pr-4">Item</th>
                  <th className="py-3 px-2">Buyer</th>
                  <th className="py-3 px-2">Type</th>
                  <th className="py-3 px-2">Agreed</th>
                  <th className="py-3 px-2">Revenue</th>
                  <th className="py-3 px-2">Profit</th>
                  <th className="py-3 px-2">Margin</th>
                  <th className="py-3 pl-2 text-right">Rounds</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((d) => (
                  <tr
                    key={d.id}
                    onClick={() => openTimeline(d)}
                    className="border-b border-[var(--border-subtle)] last:border-0 hover:bg-[var(--bg-subtle)] cursor-pointer transition"
                  >
                    <td className="py-3 pr-4 font-medium">{d.item_name}</td>
                    <td className="py-3 px-2 text-xs font-mono">{d.buyer_id}</td>
                    <td className="py-3 px-2">
                      <StatusBadge label={d.is_bundle ? "Bundle" : "Single"} tone={d.is_bundle ? "amber" : "blue"} />
                    </td>
                    <td className="py-3 px-2 font-mono">{fmtMoney(d.agreed_price, d.currency)}</td>
                    <td className="py-3 px-2 font-mono">{fmtMoney(d.total_revenue, d.currency)}</td>
                    <td className="py-3 px-2 font-mono font-semibold text-[var(--semantic-green)]">
                      {fmtMoney(d.profit, d.currency)}
                    </td>
                    <td className="py-3 px-2">
                      <StatusBadge label={`${d.margin_pct}%`} tone="green" />
                    </td>
                    <td className="py-3 pl-2 text-right font-mono">{d.rounds_taken}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AppleCard>

      {selectedDeal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Deal timeline"
          className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-sm"
        >
          <div className="w-full max-w-md h-full overflow-y-auto bg-[var(--bg-elevated)] border-l border-[var(--border-subtle)] p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Deal Timeline</h2>
              <button
                type="button"
                aria-label="Close timeline"
                onClick={() => setSelectedDeal(null)}
                className="p-2 rounded-xl hover:bg-[var(--bg-subtle)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="rounded-2xl bg-[var(--bg-subtle)] p-4 text-xs space-y-1">
              <div className="font-semibold text-sm">{selectedDeal.item_name}</div>
              <div className="font-mono text-[var(--text-secondary)]">{selectedDeal.session_id}</div>
              <div className="pt-2 flex justify-between">
                <span>Profit: <strong>{fmtMoney(selectedDeal.profit, selectedDeal.currency)}</strong></span>
                <span>Margin: <strong>{selectedDeal.margin_pct}%</strong></span>
              </div>
            </div>

            {timeline.length === 0 ? (
              <EmptyState title="Seeded baseline deal" body="Run a live deal or simulator to inspect per-turn transcripts." />
            ) : (
              <div className="space-y-2.5">
                {timeline.map((m) => (
                  <div key={m.id} className="rounded-xl p-3 bg-[var(--bg-subtle)] text-xs space-y-1">
                    <div className="flex justify-between font-semibold">
                      <span>{m.sender.toUpperCase()} ({m.type})</span>
                      <span className="font-mono">{fmtMoney(m.price, m.currency)}</span>
                    </div>
                    <div className="text-[var(--text-secondary)]">{m.text}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
