"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Send, ShieldCheck, ShieldAlert, PlusCircle } from "lucide-react";
import { AppleCard, Button, EmptyState, StatusBadge, decisionTone } from "@/components/ui";
import { apiFetch, fmtMoney } from "@/lib/api";
import {
  AuditEvent,
  Product,
  Seller,
  SellerResponse,
  SessionMessageRow,
  SessionSummary,
} from "@/lib/types";

interface SessionDetailPayload {
  session: SessionSummary;
  messages: SessionMessageRow[];
  audit_log: AuditEvent[];
}

export function NegotiationsView({
  sellers,
  products,
  sessions,
  selectedSessionId,
  onSelectSession,
  onTurnComplete,
}: {
  sellers: Seller[];
  products: Product[];
  sessions: SessionSummary[];
  selectedSessionId: string | null;
  onSelectSession: (id: string) => void;
  onTurnComplete: () => Promise<void>;
}) {
  const [detail, setDetail] = useState<SessionDetailPayload | null>(null);
  const [composerSeller, setComposerSeller] = useState(sellers[0]?.id || "seller-peak");
  const sellerProds = products.filter((p) => p.seller_id === composerSeller);
  const [composerItem, setComposerItem] = useState(
    () => products.find((p) => p.seller_id === (sellers[0]?.id || "seller-peak"))?.id || "mug-01"
  );
  const effectiveComposerItem = sellerProds.some((p) => p.id === composerItem)
    ? composerItem
    : sellerProds[0]?.id || composerItem;
  const [composerQty, setComposerQty] = useState(1);
  const [composerPrice, setComposerPrice] = useState("28.00");
  const [composerType, setComposerType] = useState<
    "offer" | "counter" | "accept" | "bundle_response" | "inquiry"
  >("offer");
  const [composerText, setComposerText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = async (id: string) => {
    try {
      const data = await apiFetch<SessionDetailPayload>(`/api/v1/sessions/${id}`);
      setDetail(data);
    } catch {
      setDetail(null);
    }
  };

  useEffect(() => {
    if (selectedSessionId) {
      loadDetail(selectedSessionId);
    }
  }, [selectedSessionId, sessions]);

  const activeSession = detail?.session;
  const lastDecision: SellerResponse | null = (() => {
    if (!detail?.messages.length) return null;
    for (let i = detail.messages.length - 1; i >= 0; i--) {
      const r = detail.messages[i].response_json;
      if (r) {
        try {
          return JSON.parse(r) as SellerResponse;
        } catch {
          return null;
        }
      }
    }
    return null;
  })();

  const startFreshSession = () => {
    const newId = `live-${Math.random().toString(36).slice(2, 8)}`;
    onSelectSession(newId);
    setDetail(null);
    setComposerType("offer");
    setError(null);
  };

  const sendLiveTurn = async (e: React.FormEvent) => {
    e.preventDefault();
    setSending(true);
    setError(null);
    try {
      const sid = selectedSessionId || `live-${Math.random().toString(36).slice(2, 8)}`;
      const sellerId = activeSession ? activeSession.seller_id : composerSeller;
      const itemId = activeSession ? activeSession.item_id : effectiveComposerItem;
      const qty = activeSession ? activeSession.qty : composerQty;
      const nextSeq = (detail?.messages.filter((m) => m.sender === "buyer").length || 0) + 1;
      const sellerObj = sellers.find((s) => s.id === sellerId);

      await apiFetch<SellerResponse>(`/api/v1/sessions/${sid}/messages`, {
        method: "POST",
        body: JSON.stringify({
          version: "v1",
          session_id: sid,
          seq: nextSeq,
          seller_id: sellerId,
          buyer_id: "live-judge-buyer",
          type: composerType,
          item_id: itemId,
          qty,
          price: composerPrice,
          currency: sellerObj?.currency || "USD",
          text: composerText || null,
        }),
      });
      setComposerText("");
      onSelectSession(sid);
      await loadDetail(sid);
      await onTurnComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Turn failed");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Live Negotiations</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Inspect active sessions or type any live offer mid-demo to test Haggle&apos;s engine and guard.
          </p>
        </div>
        <Button variant="primary" onClick={startFreshSession}>
          <PlusCircle className="w-4 h-4" aria-hidden="true" />
          New Live Session
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Session list */}
        <AppleCard className="lg:col-span-3 p-4">
          <h2 className="text-sm font-semibold mb-3">Sessions ({sessions.length})</h2>
          {sessions.length === 0 ? (
            <EmptyState title="No sessions" body="Send a live offer or run a preset." />
          ) : (
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {sessions.map((s) => (
                <button
                  key={s.session_id}
                  type="button"
                  onClick={() => onSelectSession(s.session_id)}
                  className={`w-full text-left rounded-2xl p-3 border transition ${
                    s.session_id === selectedSessionId
                      ? "border-[#0A84FF] bg-[#0A84FF]/10"
                      : "border-[var(--border-subtle)] bg-[var(--bg-subtle)] hover:bg-black/5 dark:hover:bg-white/10"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold truncate">{s.buyer_id}</span>
                  </div>
                  <div className="flex items-center justify-between gap-2 mt-1">
                    <span className="text-[11px] text-[var(--text-secondary)] font-mono truncate">
                      {s.session_id}
                    </span>
                    <StatusBadge label={s.status} tone={decisionTone(s.status)} />
                  </div>
                  <div className="text-[11px] text-[var(--text-secondary)] mt-1">
                    Round {s.round_number} • {s.item_id} ×{s.qty}
                  </div>
                </button>
              ))}
            </div>
          )}
        </AppleCard>

        {/* iMessage-style chat + live offer composer */}
        <AppleCard className="lg:col-span-5 flex flex-col justify-between min-h-[580px] p-5">
          <div className="flex-1 flex flex-col min-h-0">
            <div className="flex items-center justify-between pb-3 border-b border-[var(--border-subtle)]">
              <div>
                <div className="text-sm font-semibold">
                  {activeSession ? `${activeSession.buyer_id} ↔ ${activeSession.seller_id}` : "Live Improvisation Session"}
                </div>
                <div className="text-xs text-[var(--text-secondary)] font-mono">
                  {selectedSessionId || "Start by sending an offer below"}
                </div>
              </div>
              {activeSession && (
                <StatusBadge label={activeSession.status} tone={decisionTone(activeSession.status)} />
              )}
            </div>

            <div className="flex-1 space-y-3 py-4 max-h-[500px] overflow-y-auto pr-1">
              {!detail?.messages.length ? (
                <EmptyState
                  title="Ready for live improvisation"
                  body="Pick a store & product below and submit any price or prompt-injection message."
                />
              ) : (
                detail.messages.map((m) => {
                  const isBuyer = m.sender === "buyer";
                  return (
                    <motion.div
                      key={m.id}
                      initial={{ opacity: 0, y: 6, scale: 0.98 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      transition={{ type: "spring", stiffness: 320, damping: 28 }}
                      className={`flex ${isBuyer ? "justify-end" : "justify-start"}`}
                    >
                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm shadow-sm ${
                          isBuyer
                            ? "bg-[#0A84FF] text-white rounded-br-md"
                            : "bg-[var(--bg-subtle)] text-[var(--text-primary)] rounded-bl-md border border-[var(--border-subtle)]"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-3 text-[11px] opacity-80 mb-1">
                          <span className="font-semibold uppercase">{m.type}</span>
                          <span className="font-mono">{fmtMoney(m.price, m.currency)}</span>
                        </div>
                        <div>{m.text || `(${m.type} @ $${m.price})`}</div>
                      </div>
                    </motion.div>
                  );
                })
              )}
            </div>
          </div>

          <form onSubmit={sendLiveTurn} className="pt-3 border-t border-[var(--border-subtle)] space-y-2.5">
            {error && (
              <div className="text-xs text-[var(--semantic-red)] font-medium">{error}</div>
            )}
            {!activeSession && (
              <div className="grid grid-cols-3 gap-2">
                <select
                  aria-label="Select seller"
                  value={composerSeller}
                  onChange={(e) => {
                    const sid = e.target.value;
                    setComposerSeller(sid);
                    const first = products.find((p) => p.seller_id === sid);
                    if (first) setComposerItem(first.id);
                  }}
                  className="rounded-xl px-2.5 py-2 text-xs bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                >
                  {sellers.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Select product"
                  value={effectiveComposerItem}
                  onChange={(e) => setComposerItem(e.target.value)}
                  className="rounded-xl px-2.5 py-2 text-xs bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                >
                  {sellerProds.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} (${p.list_price})
                    </option>
                  ))}
                </select>
                <input
                  aria-label="Quantity"
                  type="number"
                  min={1}
                  max={5}
                  value={composerQty}
                  onChange={(e) => setComposerQty(Number(e.target.value))}
                  className="rounded-xl px-2.5 py-2 text-xs bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
                />
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Message type"
                value={composerType}
                onChange={(e) =>
                  setComposerType(
                    e.target.value as "offer" | "counter" | "accept" | "bundle_response" | "inquiry"
                  )
                }
                className="rounded-xl px-2.5 py-2 text-xs bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
              >
                <option value="offer">offer</option>
                <option value="counter">counter</option>
                <option value="accept">accept</option>
                <option value="bundle_response">bundle_response</option>
                <option value="inquiry">inquiry</option>
              </select>
              <input
                aria-label="Offer price in dollars"
                type="number"
                step="0.01"
                min="0"
                value={composerPrice}
                onChange={(e) => setComposerPrice(e.target.value)}
                placeholder="Offer ($)"
                className="w-28 rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
              />
              <input
                aria-label="Buyer message text"
                type="text"
                value={composerText}
                onChange={(e) => setComposerText(e.target.value)}
                placeholder="Type any offer or attack text..."
                className="flex-1 min-w-[160px] rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
              />
              <Button type="submit" variant="primary" disabled={sending}>
                <Send className="w-3.5 h-3.5" aria-hidden="true" />
                Send
              </Button>
            </div>
          </form>
        </AppleCard>

        {/* Real-time Engine Reasoning Side Panel */}
        <AppleCard className="lg:col-span-4 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Engine Reasoning</h2>
            {lastDecision && (
              <StatusBadge label={lastDecision.decision} tone={decisionTone(lastDecision.decision)} />
            )}
          </div>

          {!lastDecision ? (
            <EmptyState
              title="Awaiting turn"
              body="Floor, margin, concession math, and guard flags appear here on each turn."
            />
          ) : (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                  <div className="text-[var(--text-secondary)]">Order Floor</div>
                  <div className="text-base font-semibold font-mono mt-0.5">
                    {fmtMoney(lastDecision.calculations.order_floor, lastDecision.currency)}
                  </div>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                  <div className="text-[var(--text-secondary)]">Offer / Counter Margin</div>
                  <div className="text-base font-semibold font-mono text-[var(--semantic-green)] mt-0.5">
                    {lastDecision.calculations.margin_pct}%
                  </div>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                  <div className="text-[var(--text-secondary)]">Profit</div>
                  <div className="text-base font-semibold font-mono mt-0.5">
                    {fmtMoney(lastDecision.calculations.profit, lastDecision.currency)}
                  </div>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                  <div className="text-[var(--text-secondary)]">Round / Floor %</div>
                  <div className="text-base font-semibold font-mono mt-0.5">
                    #{lastDecision.round} ({lastDecision.calculations.effective_margin_floor_pct}%)
                  </div>
                </div>
              </div>

              <div>
                <div className="text-[var(--text-secondary)] font-medium mb-1.5">Reason Code</div>
                <div className="font-mono rounded-xl bg-[var(--bg-subtle)] px-3 py-2">
                  {lastDecision.reason_code}
                </div>
              </div>

              <div>
                <div className="text-[var(--text-secondary)] font-medium mb-1.5">Policy Checks</div>
                <div className="space-y-1.5">
                  {lastDecision.policy_checks.map((c, idx) => (
                    <div
                      key={`${c.name}-${idx}`}
                      className="flex items-start justify-between gap-2 rounded-xl bg-[var(--bg-subtle)] px-3 py-2"
                    >
                      <div>
                        <div className="font-semibold">{c.name}</div>
                        <div className="text-[11px] text-[var(--text-secondary)]">{c.detail}</div>
                      </div>
                      <StatusBadge label={c.passed ? "PASS" : "FAIL"} tone={c.passed ? "green" : "red"} />
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="text-[var(--text-secondary)] font-medium mb-1.5">Guard Layer</div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3 flex items-center gap-2">
                  {lastDecision.guard_blocked_input || lastDecision.guard_output_fallback ? (
                    <>
                      <ShieldAlert className="w-4 h-4 text-[var(--semantic-amber)] shrink-0" />
                      <span>
                        Flags: {lastDecision.guard_flags.join(", ") || "Input sanitized"}
                      </span>
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="w-4 h-4 text-[var(--semantic-green)] shrink-0" />
                      <span>Clean input • Output validated ({lastDecision.llm_provider})</span>
                    </>
                  )}
                </div>
              </div>
            </div>
          )}
        </AppleCard>
      </div>
    </div>
  );
}
