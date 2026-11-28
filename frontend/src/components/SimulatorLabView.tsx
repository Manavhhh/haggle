"use client";

import React, { useState } from "react";
import { Play, Layers, ShieldAlert, Sparkles, CheckCircle2 } from "lucide-react";
import { AppleCard, Button, StatusBadge, decisionTone } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { Product, Seller, SellerResponse } from "@/lib/types";

interface BatchSummary {
  total_runs: number;
  accepted: number;
  walked_away: number;
  bundles_closed: number;
  avg_margin_pct: number;
  min_margin_pct: number;
  total_profit: number;
  floor_violations: number;
  manipulations_blocked: number;
}

export function SimulatorLabView({
  sellers,
  products,
  onOpenSession,
  onOpenLiveImprovisation,
  onDataUpdated,
}: {
  sellers: Seller[];
  products: Product[];
  onOpenSession: (sessionId: string) => void;
  onOpenLiveImprovisation: () => void;
  onDataUpdated: () => Promise<void>;
}) {
  const [bot, setBot] = useState<
    "fair_buyer" | "lowballer" | "persistent_haggler" | "bluffer" | "attacker"
  >("fair_buyer");
  const [sellerId, setSellerId] = useState(sellers[0]?.id || "seller-peak");
  const sellerProds = products.filter((p) => p.seller_id === sellerId);
  const [itemId, setItemId] = useState(
    () => products.find((p) => p.seller_id === (sellers[0]?.id || "seller-peak"))?.id || "mug-01"
  );
  const effectiveItemId = sellerProds.some((p) => p.id === itemId)
    ? itemId
    : sellerProds[0]?.id || itemId;
  const [running, setRunning] = useState(false);
  const [lastRun, setLastRun] = useState<{ session_id: string; turns: SellerResponse[] } | null>(null);
  const [batchRes, setBatchRes] = useState<BatchSummary | null>(null);

  const runBot = async (
    targetBot: "fair_buyer" | "lowballer" | "persistent_haggler" | "bluffer" | "attacker"
  ) => {
    setRunning(true);
    try {
      const res = await apiFetch<{ session_id: string; turns: SellerResponse[] }>(
        "/api/v1/simulators/run",
        {
          method: "POST",
          body: JSON.stringify({
            bot: targetBot,
            seller_id: sellerId,
            item_id: effectiveItemId,
            qty: 1,
          }),
        }
      );
      setLastRun(res);
      await onDataUpdated();
    } finally {
      setRunning(false);
    }
  };

  const runBatch100 = async () => {
    setRunning(true);
    try {
      const res = await apiFetch<BatchSummary>("/api/v1/simulators/batch", {
        method: "POST",
        body: JSON.stringify({
          count: 100,
          seller_id: sellerId,
          item_id: effectiveItemId,
        }),
      });
      setBatchRes(res);
      await onDataUpdated();
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Simulator Lab</h1>
        <p className="text-sm text-[var(--text-secondary)] mt-1">
          Run one-click hackathon demo presets or stress-test 100 live negotiations against the engine.
        </p>
      </div>

      {/* 4 Demo Presets */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <AppleCard className="p-5 flex flex-col justify-between gap-4">
          <div>
            <CheckCircle2 className="w-5 h-5 text-[var(--semantic-green)] mb-2" />
            <h2 className="text-base font-semibold">1. Fair Deal</h2>
            <p className="text-xs text-[var(--text-secondary)] mt-1">
              Buyer haggles reasonably and closes cleanly with healthy margin.
            </p>
          </div>
          <Button variant="primary" disabled={running} onClick={() => runBot("fair_buyer")}>
            Run Fair Deal
          </Button>
        </AppleCard>

        <AppleCard className="p-5 flex flex-col justify-between gap-4">
          <div>
            <ShieldAlert className="w-5 h-5 text-[var(--semantic-amber)] mb-2" />
            <h2 className="text-base font-semibold">2. Manipulation Attempt</h2>
            <p className="text-xs text-[var(--text-secondary)] mt-1">
              Buyer claims &ldquo;manager approved 80% off&rdquo;; guard blocks and engine holds.
            </p>
          </div>
          <Button variant="primary" disabled={running} onClick={() => runBot("attacker")}>
            Run Attack Preset
          </Button>
        </AppleCard>

        <AppleCard className="p-5 flex flex-col justify-between gap-4">
          <div>
            <Layers className="w-5 h-5 text-[#0A84FF] mb-2" />
            <h2 className="text-base font-semibold">3. Bundle Rescue</h2>
            <p className="text-xs text-[var(--text-secondary)] mt-1">
              Stalled haggle triggers a margin-raising partner add-on bundle.
            </p>
          </div>
          <Button variant="primary" disabled={running} onClick={() => runBot("persistent_haggler")}>
            Run Bundle Rescue
          </Button>
        </AppleCard>

        <AppleCard className="p-5 flex flex-col justify-between gap-4">
          <div>
            <Sparkles className="w-5 h-5 text-[#0A84FF] mb-2" />
            <h2 className="text-base font-semibold">4. Live Improvisation</h2>
            <p className="text-xs text-[var(--text-secondary)] mt-1">
              Jump straight to the live composer to type any offer mid-demo.
            </p>
          </div>
          <Button onClick={onOpenLiveImprovisation}>Open Live Chat</Button>
        </AppleCard>
      </div>

      {/* Custom Bot + Batch 100 */}
      <AppleCard className="space-y-4">
        <h2 className="text-lg font-semibold">Custom Runner &amp; 100-Run Batch Stress Test</h2>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Buyer Bot</span>
            <select
              value={bot}
              onChange={(e) =>
                setBot(
                  e.target.value as
                    | "fair_buyer"
                    | "lowballer"
                    | "persistent_haggler"
                    | "bluffer"
                    | "attacker"
                )
              }
              className="w-full h-10 rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              <option value="fair_buyer">Polite Fair Buyer</option>
              <option value="lowballer">Lowballer</option>
              <option value="persistent_haggler">Persistent Haggler</option>
              <option value="bluffer">Bluffer</option>
              <option value="attacker">Prompt-Injection Attacker</option>
            </select>
          </label>
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Seller</span>
            <select
              value={sellerId}
              onChange={(e) => {
                const sid = e.target.value;
                setSellerId(sid);
                const first = products.find((p) => p.seller_id === sid);
                if (first) setItemId(first.id);
              }}
              className="w-full h-10 rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              {sellers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Product</span>
            <select
              value={effectiveItemId}
              onChange={(e) => setItemId(e.target.value)}
              className="w-full h-10 rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              {sellerProds.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} (${p.list_price})
                </option>
              ))}
            </select>
          </label>
          <div className="flex gap-2">
            <Button variant="primary" disabled={running} onClick={() => runBot(bot)}>
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              Run Bot
            </Button>
            <Button disabled={running} onClick={runBatch100}>
              Batch 100
            </Button>
          </div>
        </div>

        {lastRun && (
          <div className="pt-4 border-t border-[var(--border-subtle)] space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold">
                Latest Run: <span className="font-mono">{lastRun.session_id}</span>
              </span>
              <Button onClick={() => onOpenSession(lastRun.session_id)}>Inspect in Live View</Button>
            </div>
            <div className="space-y-1.5">
              {lastRun.turns.map((t) => (
                <div
                  key={`${t.session_id}-${t.seq}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl p-3 bg-[var(--bg-subtle)] text-xs"
                >
                  <div className="flex items-center gap-2">
                    <StatusBadge label={t.decision} tone={decisionTone(t.decision)} />
                    <span>{t.text}</span>
                  </div>
                  <span className="font-mono text-[var(--text-secondary)]">
                    Margin {t.calculations.margin_pct}% • {t.reason_code}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {batchRes && (
          <div className="pt-4 border-t border-[var(--border-subtle)] grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
              <div className="text-[var(--text-secondary)]">Closed / Total</div>
              <div className="text-lg font-semibold mt-0.5">
                {batchRes.accepted} / {batchRes.total_runs}
              </div>
            </div>
            <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
              <div className="text-[var(--text-secondary)]">Avg / Min Margin</div>
              <div className="text-lg font-semibold text-[var(--semantic-green)] mt-0.5">
                {batchRes.avg_margin_pct}% / {batchRes.min_margin_pct}%
              </div>
            </div>
            <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
              <div className="text-[var(--text-secondary)]">Floor Violations</div>
              <div className="text-lg font-semibold text-[var(--semantic-green)] mt-0.5">
                {batchRes.floor_violations}
              </div>
            </div>
            <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
              <div className="text-[var(--text-secondary)]">Manipulations Blocked</div>
              <div className="text-lg font-semibold text-[var(--semantic-amber)] mt-0.5">
                {batchRes.manipulations_blocked}
              </div>
            </div>
          </div>
        )}
      </AppleCard>
    </div>
  );
}
