"use client";

import React from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ShieldAlert, TrendingUp, CheckCircle2, DollarSign, Activity } from "lucide-react";
import { AnimatedNumber, AppleCard, EmptyState, StatusBadge, decisionTone } from "@/components/ui";
import { OverviewResponse } from "@/lib/types";

export function OverviewView({
  overview,
  wsConnected,
  onOpenSession,
}: {
  overview: OverviewResponse | null;
  wsConnected: boolean;
  onOpenSession: (sessionId: string) => void;
}) {
  if (!overview) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {[1, 2, 3].map((i) => (
          <div key={i} className="apple-card p-6 h-32 animate-pulse bg-[var(--bg-subtle)]" />
        ))}
      </div>
    );
  }

  const k = overview.kpis;
  const kpiCards = [
    {
      label: "Total Revenue",
      value: Number(k.total_revenue),
      prefix: "$",
      suffix: "",
      decimals: 2,
      icon: DollarSign,
      tone: "text-[#0A84FF]",
    },
    {
      label: "Total Profit",
      value: Number(k.total_profit),
      prefix: "$",
      suffix: "",
      decimals: 2,
      icon: TrendingUp,
      tone: "text-[var(--semantic-green)]",
    },
    {
      label: "Average Margin",
      value: Number(k.avg_margin_pct),
      prefix: "",
      suffix: "%",
      decimals: 2,
      icon: Activity,
      tone: "text-[var(--semantic-green)]",
    },
    {
      label: "Deals Closed",
      value: k.deals_closed,
      prefix: "",
      suffix: "",
      decimals: 0,
      icon: CheckCircle2,
      tone: "text-[#0A84FF]",
    },
    {
      label: "Manipulations Blocked",
      value: k.manipulations_blocked,
      prefix: "",
      suffix: "",
      decimals: 0,
      icon: ShieldAlert,
      tone: k.manipulations_blocked > 0 ? "text-[var(--semantic-amber)]" : "text-[var(--text-secondary)]",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Overview</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Real-time autonomous margin protection, closed profit, and guard telemetry.
          </p>
        </div>
        <StatusBadge
          label={wsConnected ? "Live WebSocket Connected" : "WebSocket Reconnecting"}
          tone={wsConnected ? "green" : "amber"}
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <AppleCard key={card.label} className="p-5 flex flex-col justify-between min-h-[112px]">
              <div className="flex items-start justify-between gap-2">
                <span className="text-xs font-medium text-[var(--text-secondary)] leading-snug">{card.label}</span>
                <Icon className={`w-4 h-4 shrink-0 ${card.tone}`} aria-hidden="true" />
              </div>
              <div className={`text-2xl font-semibold tracking-tight mt-3 ${card.tone}`}>
                <AnimatedNumber
                  value={card.value}
                  prefix={card.prefix}
                  suffix={card.suffix}
                  decimals={card.decimals}
                />
              </div>
            </AppleCard>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <AppleCard className="lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-semibold tracking-tight">Profit Over Deals</h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Net profit ($) and margin (%) per closed negotiation
              </p>
            </div>
          </div>
          {overview.profit_series.length === 0 ? (
            <EmptyState title="No closed deals yet" body="Run a simulator or close a live deal to populate profit trends." />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={overview.profit_series.map((pt, idx) => ({
                    ...pt,
                    shortLabel: `Deal #${idx + 1}`,
                  }))}
                  margin={{ top: 8, right: 24, left: 0, bottom: 0 }}
                >
                  <defs>
                    <linearGradient id="profitGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0A84FF" stopOpacity={0.32} />
                      <stop offset="95%" stopColor="#0A84FF" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                  <XAxis dataKey="shortLabel" interval={0} tick={{ fill: "var(--text-secondary)", fontSize: 11 }} />
                  <YAxis tick={{ fill: "var(--text-secondary)", fontSize: 11 }} />
                  <Tooltip
                    labelFormatter={(_label, payload) => payload?.[0]?.payload?.label || _label}
                    contentStyle={{
                      background: "var(--bg-elevated)",
                      border: "1px solid var(--border-subtle)",
                      borderRadius: 14,
                      fontSize: 12,
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="profit"
                    name="Profit ($)"
                    stroke="#0A84FF"
                    strokeWidth={2.5}
                    fillOpacity={1}
                    fill="url(#profitGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </AppleCard>

        <AppleCard>
          <h2 className="text-lg font-semibold tracking-tight mb-1">Live Activity Feed</h2>
          <p className="text-xs text-[var(--text-secondary)] mb-4">
            Recent decisions and guard intercepts
          </p>
          {overview.recent_activity.length === 0 ? (
            <EmptyState title="No activity yet" body="Incoming buyer turns appear here in real time." />
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {overview.recent_activity.map((ev) => (
                <button
                  key={ev.id}
                  type="button"
                  onClick={() => ev.session_id && onOpenSession(ev.session_id)}
                  className="w-full text-left rounded-xl p-3 bg-[var(--bg-subtle)] hover:bg-black/5 dark:hover:bg-white/10 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A84FF]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold truncate">
                      {ev.session_id || "system"}
                    </span>
                    <StatusBadge
                      label={ev.decision || ev.event_type}
                      tone={decisionTone(ev.decision || "")}
                    />
                  </div>
                  <div className="flex items-center justify-between gap-3 text-[11px] text-[var(--text-secondary)] mt-1.5">
                    <span className="truncate">{ev.reason_code || ev.event_type}</span>
                    {ev.guard_flagged === 1 && (
                      <span className="text-[var(--semantic-amber)] font-semibold shrink-0">
                        Blocked
                      </span>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </AppleCard>
      </div>
    </div>
  );
}
