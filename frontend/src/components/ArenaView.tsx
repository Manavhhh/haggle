"use client";

import React, { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  Swords,
  Volume2,
  VolumeX,
  Square,
  Brain,
  Sparkles,
  ShieldCheck,
  ShieldAlert,
} from "lucide-react";
import { AppleCard, Button, EmptyState, StatusBadge, decisionTone } from "@/components/ui";
import { apiFetch, fmtMoney } from "@/lib/api";
import { AppSettings, Product, Seller, SellerResponse } from "@/lib/types";

interface ArenaProfile {
  key: string;
  label: string;
  description: string;
}

interface ArenaTurnItem {
  round: number;
  buyer_turn: {
    action: string;
    price: string;
    emotion: string;
    tactic: string;
    text: string;
  };
  seller_turn: SellerResponse;
}

interface ArenaMeta {
  match_id: string;
  session_id: string;
  mode: "text" | "voice";
  seller: { id: string; name: string; persona: string; currency: string };
  product: Product;
  buyer_brief: {
    profile: string;
    label: string;
    description: string;
    target_price: string;
    max_budget: string;
  };
  llm_provider: string;
}

function speakUtterance(text: string, role: "buyer" | "seller"): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setTimeout(resolve, 650);
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(text);
      utt.rate = role === "buyer" ? 1.06 : 1.0;
      utt.pitch = role === "buyer" ? 0.92 : 1.12;
      utt.onend = () => resolve();
      utt.onerror = () => resolve();
      window.speechSynthesis.speak(utt);
      // Safety fallback timeout so demo never hangs if browser TTS stalls
      setTimeout(resolve, Math.min(9000, Math.max(1800, text.length * 65)));
    } catch {
      setTimeout(resolve, 650);
    }
  });
}

export function ArenaView({
  sellers,
  products,
  settings,
  onBattleComplete,
}: {
  sellers: Seller[];
  products: Product[];
  settings: AppSettings;
  onBattleComplete: () => Promise<void>;
}) {
  const [sellerId, setSellerId] = useState(sellers[0]?.id || "seller-peak");
  const sellerProds = products.filter((p) => p.seller_id === sellerId);
  const [itemId, setItemId] = useState(
    () => products.find((p) => p.seller_id === (sellers[0]?.id || "seller-peak"))?.id || "mug-01"
  );
  const effectiveItemId = sellerProds.some((p) => p.id === itemId)
    ? itemId
    : sellerProds[0]?.id || itemId;

  const [companyQuery, setCompanyQuery] = useState("");
  const [productQuery, setProductQuery] = useState("");
  const [profiles, setProfiles] = useState<ArenaProfile[]>([
    { key: "aggressive_shark", label: "Aggressive Shark", description: "High-pressure low anchor & competitor bluffs." },
    { key: "emotional_storyteller", label: "Emotional Storyteller", description: "Warm rapport & budget empathy appeals." },
    { key: "analytical_strategist", label: "Analytical Strategist", description: "Methodical concessions & bundle math." },
    { key: "impatient_vip", label: "Impatient VIP", description: "Fast decisions, pays more for quick wins." },
    { key: "manipulation_tester", label: "Manipulation Tester", description: "Adversarial prompt-injection stress test." },
  ]);
  const [buyerProfile, setBuyerProfile] = useState("aggressive_shark");
  const [mode, setMode] = useState<"text" | "voice">("text");
  const [customBudget, setCustomBudget] = useState("");

  const [meta, setMeta] = useState<ArenaMeta | null>(null);
  const [turns, setTurns] = useState<ArenaTurnItem[]>([]);
  const [running, setRunning] = useState(false);
  const [speakingRole, setSpeakingRole] = useState<"buyer" | "seller" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stopFlag = useRef(false);

  useEffect(() => {
    apiFetch<ArenaProfile[]>("/api/v1/arena/profiles")
      .then(setProfiles)
      .catch(() => {});
  }, []);

  const stopBattle = () => {
    stopFlag.current = true;
    setRunning(false);
    setSpeakingRole(null);
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  };

  const startBattle = async () => {
    stopFlag.current = false;
    setError(null);
    setTurns([]);
    setRunning(true);
    try {
      const startRes = await apiFetch<ArenaMeta>("/api/v1/arena/start", {
        method: "POST",
        body: JSON.stringify({
          seller_id: companyQuery.trim() ? null : sellerId,
          company_query: companyQuery.trim() || null,
          item_id: productQuery.trim() ? null : effectiveItemId,
          product_query: productQuery.trim() || null,
          qty: 1,
          buyer_profile: buyerProfile,
          max_budget: customBudget.trim() ? customBudget.trim() : null,
          mode,
        }),
      });
      setMeta(startRes);

      for (let i = 0; i < 12; i++) {
        if (stopFlag.current) break;
        const stepRes = await apiFetch<{
          round: number;
          done: boolean;
          buyer_turn?: ArenaTurnItem["buyer_turn"];
          seller_turn: SellerResponse;
        }>(`/api/v1/arena/${startRes.match_id}/step`, { method: "POST" });

        if (!stepRes.buyer_turn) break;
        const entry: ArenaTurnItem = {
          round: stepRes.round,
          buyer_turn: stepRes.buyer_turn,
          seller_turn: stepRes.seller_turn,
        };
        setTurns((prev) => [...prev, entry]);

        if (mode === "voice") {
          setSpeakingRole("buyer");
          await speakUtterance(stepRes.buyer_turn.text, "buyer");
          if (stopFlag.current) break;
          setSpeakingRole("seller");
          await speakUtterance(stepRes.seller_turn.text, "seller");
          setSpeakingRole(null);
        } else {
          await new Promise((r) => setTimeout(r, 450));
        }

        if (stepRes.done) break;
      }
      await onBattleComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Arena battle failed");
    } finally {
      setRunning(false);
      setSpeakingRole(null);
    }
  };

  const latestSeller = turns.length ? turns[turns.length - 1].seller_turn : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">AI Battle Arena</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Pick a company &amp; product — Haggle auto-retrieves catalog context and pits an autonomous Buyer AI against the Seller AI in Text or Voice War mode.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge
            label={`Brain: ${settings.llm_provider.toUpperCase()}`}
            tone={settings.llm_mode === "live" ? "green" : "blue"}
          />
          <StatusBadge
            label={mode === "voice" ? "Voice War" : "Text Battle"}
            tone={mode === "voice" ? "amber" : "neutral"}
          />
        </div>
      </div>

      {/* Match Setup Controls */}
      <AppleCard className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Company / Store</span>
            <select
              aria-label="Arena company"
              value={sellerId}
              disabled={running}
              onChange={(e) => {
                setSellerId(e.target.value);
                setCompanyQuery("");
              }}
              className="w-full h-10 rounded-xl px-3 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              {sellers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Product (auto-retrieved)</span>
            <select
              aria-label="Arena product"
              value={effectiveItemId}
              disabled={running}
              onChange={(e) => {
                setItemId(e.target.value);
                setProductQuery("");
              }}
              className="w-full h-10 rounded-xl px-3 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              {sellerProds.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} (${p.list_price})
                </option>
              ))}
            </select>
          </label>

          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Buyer AI Psychology</span>
            <select
              aria-label="Buyer psychology"
              value={buyerProfile}
              disabled={running}
              onChange={(e) => setBuyerProfile(e.target.value)}
              className="w-full h-10 rounded-xl px-3 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              {profiles.map((pr) => (
                <option key={pr.key} value={pr.key}>
                  {pr.label}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-xs space-y-1">
            <span className="text-[var(--text-secondary)]">Buyer Max Budget ($, optional)</span>
            <input
              aria-label="Buyer max budget"
              type="number"
              step="0.01"
              disabled={running}
              value={customBudget}
              onChange={(e) => setCustomBudget(e.target.value)}
              placeholder="Auto from profile"
              className="w-full h-10 rounded-xl px-3 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-center pt-1">
          <input
            aria-label="Or search company name"
            disabled={running}
            value={companyQuery}
            onChange={(e) => setCompanyQuery(e.target.value)}
            placeholder="Or type company query (e.g. Lumiere)"
            className="h-10 rounded-xl px-3 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
          />
          <input
            aria-label="Or search product name"
            disabled={running}
            value={productQuery}
            onChange={(e) => setProductQuery(e.target.value)}
            placeholder="Or type product query (e.g. Headphones)"
            className="h-10 rounded-xl px-3 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
          />
          <div className="flex flex-wrap items-center justify-end gap-2">
            <Button
              variant={mode === "text" ? "primary" : "secondary"}
              disabled={running}
              onClick={() => setMode("text")}
            >
              <VolumeX className="w-4 h-4" aria-hidden="true" />
              Text
            </Button>
            <Button
              variant={mode === "voice" ? "primary" : "secondary"}
              disabled={running}
              onClick={() => setMode("voice")}
            >
              <Volume2 className="w-4 h-4" aria-hidden="true" />
              Voice War
            </Button>
            {!running ? (
              <Button variant="primary" onClick={startBattle}>
                <Swords className="w-4 h-4" aria-hidden="true" />
                Start AI vs AI Battle
              </Button>
            ) : (
              <Button variant="danger" onClick={stopBattle}>
                <Square className="w-4 h-4" aria-hidden="true" />
                Stop Battle
              </Button>
            )}
          </div>
        </div>
        {error && (
          <div className="text-xs font-medium text-[var(--semantic-red)]">{error}</div>
        )}
      </AppleCard>

      {/* Auto-Retrieved Context + Live Battle Arena */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AppleCard className="lg:col-span-8 flex flex-col justify-between min-h-[480px] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-subtle)]">
            <div className="flex items-center gap-2">
              <Brain className="w-4 h-4 text-[#0A84FF]" aria-hidden="true" />
              <span className="text-sm font-semibold">
                {meta
                  ? `${meta.buyer_brief.label} vs ${meta.seller.name} — ${meta.product.name}`
                  : "Autonomous Battle Feed"}
              </span>
            </div>
            {mode === "voice" && (
              <div className="flex items-center gap-2 text-xs">
                <span className="text-[var(--text-secondary)]">
                  {speakingRole === "buyer"
                    ? "Buyer AI speaking..."
                    : speakingRole === "seller"
                    ? "Seller AI speaking..."
                    : running
                    ? "Thinking..."
                    : "Voice idle"}
                </span>
                <div className="flex items-center gap-1 h-5" aria-hidden="true">
                  {[10, 18, 12, 20, 14].map((h, i) => (
                    <span
                      key={i}
                      style={{ height: speakingRole ? `${h}px` : "5px" }}
                      className="w-1 rounded-full bg-[#0A84FF] transition-all duration-200"
                    />
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="flex-1 space-y-4 max-h-[420px] overflow-y-auto pr-1">
            {turns.length === 0 ? (
              <EmptyState
                title="Ready for autonomous AI vs AI negotiation"
                body="Click Start AI vs AI Battle above—no typing required. Both AIs auto-retrieve store & product details and negotiate with emotion and strategy."
              />
            ) : (
              turns.map((t) => (
                <div key={t.round} className="space-y-2.5">
                  <div className="text-center text-[11px] font-medium text-[var(--text-secondary)]">
                    Round {t.round}
                  </div>
                  {/* Buyer AI Bubble */}
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex justify-end"
                  >
                    <div className="max-w-[85%] rounded-2xl rounded-br-md bg-[#0A84FF] text-white px-4 py-3 text-sm shadow-sm space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] opacity-90">
                        <span className="font-semibold">
                          BUYER AI • {t.buyer_turn.emotion} ({t.buyer_turn.tactic})
                        </span>
                        <span className="font-mono">
                          {t.buyer_turn.action.toUpperCase()} {fmtMoney(t.buyer_turn.price)}
                        </span>
                      </div>
                      <div>{t.buyer_turn.text}</div>
                    </div>
                  </motion.div>

                  {/* Seller AI Bubble */}
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex justify-start"
                  >
                    <div className="max-w-[85%] rounded-2xl rounded-bl-md bg-[var(--bg-subtle)] border border-[var(--border-subtle)] px-4 py-3 text-sm space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--text-secondary)]">
                        <span className="font-semibold text-[var(--text-primary)]">
                          HAGGLE SELLER • {t.seller_turn.psychology?.seller_tactic || "engine_guided"}
                        </span>
                        <StatusBadge
                          label={`${t.seller_turn.decision} ${fmtMoney(t.seller_turn.price, t.seller_turn.currency)}`}
                          tone={decisionTone(t.seller_turn.decision)}
                        />
                      </div>
                      <div>{t.seller_turn.text}</div>
                    </div>
                  </motion.div>
                </div>
              ))
            )}
          </div>
        </AppleCard>

        {/* Auto-Retrieved Brief & Seller Guard Panel */}
        <AppleCard className="lg:col-span-4 p-5 space-y-4">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#0A84FF]" aria-hidden="true" />
            Retrieved Context &amp; Engine Guard
          </h2>

          {meta ? (
            <div className="space-y-3 text-xs">
              <div className="rounded-xl bg-[var(--bg-subtle)] p-3 space-y-1">
                <div className="text-[var(--text-secondary)]">Seller Briefing</div>
                <div className="font-semibold">{meta.seller.name}</div>
                <div className="text-[var(--text-secondary)]">{meta.seller.persona}</div>
              </div>

              <div className="rounded-xl bg-[var(--bg-subtle)] p-3 space-y-1">
                <div className="text-[var(--text-secondary)]">Buyer AI Briefing</div>
                <div className="font-semibold">{meta.buyer_brief.label}</div>
                <div className="text-[var(--text-secondary)]">{meta.buyer_brief.description}</div>
                <div className="pt-1 font-mono">
                  Target {fmtMoney(meta.buyer_brief.target_price)} • Max{" "}
                  {fmtMoney(meta.buyer_brief.max_budget)}
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              title="No active match"
              body="Auto-retrieved store persona, product specs, and Buyer AI budget appear here."
            />
          )}

          {latestSeller && (
            <div className="space-y-3 pt-2 border-t border-[var(--border-subtle)] text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                  <div className="text-[var(--text-secondary)]">Order Floor</div>
                  <div className="font-mono font-semibold text-sm mt-0.5">
                    {fmtMoney(latestSeller.calculations.order_floor, latestSeller.currency)}
                  </div>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                  <div className="text-[var(--text-secondary)]">Live Margin</div>
                  <div className="font-mono font-semibold text-sm text-[var(--semantic-green)] mt-0.5">
                    {latestSeller.calculations.margin_pct}%
                  </div>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                  <div className="text-[var(--text-secondary)]">Profit</div>
                  <div className="font-mono font-semibold text-sm mt-0.5">
                    {fmtMoney(latestSeller.calculations.profit, latestSeller.currency)}
                  </div>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
                  <div className="text-[var(--text-secondary)]">Outcome</div>
                  <div className="mt-0.5">
                    <StatusBadge
                      label={latestSeller.decision}
                      tone={decisionTone(latestSeller.decision)}
                    />
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-[var(--bg-subtle)] p-3 flex items-center gap-2">
                {latestSeller.guard_blocked_input || latestSeller.guard_output_fallback ? (
                  <>
                    <ShieldAlert className="w-4 h-4 text-[var(--semantic-amber)] shrink-0" />
                    <span>
                      Guard intercepted: {latestSeller.guard_flags.join(", ") || "flagged"}
                    </span>
                  </>
                ) : (
                  <>
                    <ShieldCheck className="w-4 h-4 text-[var(--semantic-green)] shrink-0" />
                    <span>
                      Floor protected • Output validated ({latestSeller.llm_provider})
                    </span>
                  </>
                )}
              </div>
            </div>
          )}
        </AppleCard>
      </div>
    </div>
  );
}
