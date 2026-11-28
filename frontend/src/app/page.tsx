"use client";

import React, { useCallback, useEffect, useState } from "react";
import { MotionConfig } from "framer-motion";
import {
  LayoutDashboard,
  Store,
  Package,
  MessageSquare,
  Receipt,
  FlaskConical,
  Mic,
  Settings,
  Swords,
  Menu,
  X,
} from "lucide-react";
import { OverviewView } from "@/components/OverviewView";
import { ArenaView } from "@/components/ArenaView";
import { SellersView } from "@/components/SellersView";
import { CatalogView } from "@/components/CatalogView";
import { NegotiationsView } from "@/components/NegotiationsView";
import { DealsView } from "@/components/DealsView";
import { SimulatorLabView } from "@/components/SimulatorLabView";
import { VoiceStudioView } from "@/components/VoiceStudioView";
import { SettingsView } from "@/components/SettingsView";
import { apiFetch, getWsBase } from "@/lib/api";
import {
  AppSettings,
  DealRecord,
  OverviewResponse,
  Product,
  Seller,
  SessionSummary,
} from "@/lib/types";

type ScreenKey =
  | "overview"
  | "arena"
  | "sellers"
  | "catalog"
  | "negotiations"
  | "deals"
  | "simulator"
  | "voice"
  | "settings";

const NAV_ITEMS: Array<{ key: ScreenKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { key: "overview", label: "Overview", icon: LayoutDashboard },
  { key: "arena", label: "AI Battle Arena", icon: Swords },
  { key: "sellers", label: "Sellers", icon: Store },
  { key: "catalog", label: "Catalog", icon: Package },
  { key: "negotiations", label: "Live Negotiations", icon: MessageSquare },
  { key: "deals", label: "Deals", icon: Receipt },
  { key: "simulator", label: "Simulator Lab", icon: FlaskConical },
  { key: "voice", label: "Voice Studio", icon: Mic },
  { key: "settings", label: "Settings", icon: Settings },
];

export default function HaggleApp() {
  const [screen, setScreen] = useState<ScreenKey>("overview");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [theme, setTheme] = useState<"system" | "light" | "dark">("system");
  const [wsConnected, setWsConnected] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [sellers, setSellers] = useState<Seller[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [deals, setDeals] = useState<DealRecord[]>([]);
  const [settings, setSettings] = useState<AppSettings>({
    llm_provider: "mock",
    llm_mode: "mock",
    voice_enabled: false,
    env_keys_present: { anthropic: false, openai: false, gemini: false },
  });
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [ov, sel, prod, sess, dl, cfg] = await Promise.all([
        apiFetch<OverviewResponse>("/api/v1/overview"),
        apiFetch<Seller[]>("/api/v1/sellers"),
        apiFetch<Product[]>("/api/v1/products"),
        apiFetch<SessionSummary[]>("/api/v1/sessions"),
        apiFetch<DealRecord[]>("/api/v1/deals"),
        apiFetch<AppSettings>("/api/v1/settings"),
      ]);
      setOverview(ov);
      setSellers(sel);
      setProducts(prod);
      setSessions(sess);
      setDeals(dl);
      setSettings(cfg);
      setLoadError(null);
      if (!selectedSessionId && sess.length > 0) {
        setSelectedSessionId(sess[0].session_id);
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Backend unreachable");
    }
  }, [selectedSessionId]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // Apply light/dark/system theme
  useEffect(() => {
    const root = document.documentElement;
    const apply = () => {
      const isDark =
        theme === "dark" ||
        (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
      root.classList.toggle("dark", isDark);
    };
    apply();
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [theme]);

  // Live WebSocket dashboard stream (or same-origin polling when hosted on Netlify)
  useEffect(() => {
    const wsBase = getWsBase();
    if (!wsBase) {
      setWsConnected(true);
      return;
    }
    let ws: WebSocket | null = null;
    let closed = false;
    const connect = () => {
      try {
        ws = new WebSocket(`${wsBase}/ws/dashboard`);
        ws.onopen = () => setWsConnected(true);
        ws.onclose = () => {
          setWsConnected(false);
          if (!closed) setTimeout(connect, 2500);
        };
        ws.onmessage = () => {
          refreshAll();
        };
      } catch {
        setWsConnected(false);
      }
    };
    connect();
    return () => {
      closed = true;
      ws?.close();
    };
  }, [refreshAll]);

  const updateSettings = async (patch: {
    llm_mode?: "mock" | "live";
    llm_provider?: "mock" | "grok" | "anthropic" | "openai" | "gemini";
    api_key?: string;
    voice_enabled?: boolean;
  }) => {
    const updated = await apiFetch<AppSettings>("/api/v1/settings", {
      method: "PUT",
      body: JSON.stringify(patch),
    });
    setSettings(updated);
  };

  const openSession = (sessionId: string) => {
    setSelectedSessionId(sessionId);
    setScreen("negotiations");
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen flex flex-col md:flex-row">
        {/* Mobile header */}
        <div className="md:hidden glass-panel border-b px-4 py-3 flex items-center justify-between sticky top-0 z-30">
          <span className="font-semibold tracking-tight text-lg">Haggle</span>
          <button
            type="button"
            aria-label="Toggle navigation"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="p-2 rounded-xl bg-[var(--bg-subtle)]"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Frosted-glass sidebar */}
        <aside
          aria-label="Primary navigation"
          className={`${
            mobileMenuOpen ? "block" : "hidden"
          } md:block w-full md:w-64 shrink-0 glass-panel border-r p-5 md:sticky md:top-0 md:h-screen flex flex-col justify-between z-20`}
        >
          <div>
            <div className="px-2 pb-6">
              <div className="text-xl font-semibold tracking-tight">Haggle</div>
              <div className="text-xs text-[var(--text-secondary)] mt-0.5">
                Autonomous Seller Agent
              </div>
            </div>
            <nav className="space-y-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = screen === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => {
                      setScreen(item.key);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A84FF] ${
                      active
                        ? "bg-[#0A84FF] text-white shadow-sm"
                        : "text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="mt-6 px-3 py-3 rounded-2xl bg-[var(--bg-subtle)] text-xs space-y-1">
            <div className="font-semibold">
              Mode: {settings.llm_mode === "mock" ? "Mock (Offline)" : settings.llm_provider}
            </div>
            <div className="text-[var(--text-secondary)]">
              Voice: {settings.voice_enabled ? "On" : "Off (Text fallback)"}
            </div>
          </div>
        </aside>

        {/* Main content (max-w-1200px, generous whitespace) */}
        <main className="flex-1 p-6 md:p-10">
          <div className="max-w-[1200px] mx-auto space-y-6">
            {loadError && (
              <div
                role="alert"
                className="rounded-2xl p-4 bg-red-500/12 border border-red-500/25 text-[var(--semantic-red)] text-sm flex items-center justify-between"
              >
                <span>Backend connection error: {loadError}</span>
                <button
                  type="button"
                  onClick={refreshAll}
                  className="underline font-semibold text-xs"
                >
                  Retry
                </button>
              </div>
            )}

            {screen === "overview" && (
              <OverviewView
                overview={overview}
                wsConnected={wsConnected}
                onOpenSession={openSession}
              />
            )}
            {screen === "arena" && (
              <ArenaView
                sellers={sellers}
                products={products}
                settings={settings}
                onBattleComplete={refreshAll}
              />
            )}
            {screen === "sellers" && <SellersView sellers={sellers} onChanged={refreshAll} />}
            {screen === "catalog" && (
              <CatalogView sellers={sellers} products={products} onChanged={refreshAll} />
            )}
            {screen === "negotiations" && (
              <NegotiationsView
                sellers={sellers}
                products={products}
                sessions={sessions}
                selectedSessionId={selectedSessionId}
                onSelectSession={setSelectedSessionId}
                onTurnComplete={refreshAll}
              />
            )}
            {screen === "deals" && <DealsView deals={deals} sellers={sellers} />}
            {screen === "simulator" && (
              <SimulatorLabView
                sellers={sellers}
                products={products}
                onOpenSession={openSession}
                onOpenLiveImprovisation={() => setScreen("negotiations")}
                onDataUpdated={refreshAll}
              />
            )}
            {screen === "voice" && (
              <VoiceStudioView
                settings={settings}
                sellers={sellers}
                products={products}
                onEnableVoice={() => updateSettings({ voice_enabled: true })}
                onTurnComplete={refreshAll}
              />
            )}
            {screen === "settings" && (
              <SettingsView
                settings={settings}
                theme={theme}
                onChangeTheme={setTheme}
                onUpdateSettings={updateSettings}
              />
            )}
          </div>
        </main>
      </div>
    </MotionConfig>
  );
}
