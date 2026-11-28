"use client";

import React, { useState } from "react";
import { KeyRound } from "lucide-react";
import { AppleCard, Button, StatusBadge } from "@/components/ui";
import { AppSettings } from "@/lib/types";

export function SettingsView({
  settings,
  theme,
  onChangeTheme,
  onUpdateSettings,
}: {
  settings: AppSettings;
  theme: "system" | "light" | "dark";
  onChangeTheme: (t: "system" | "light" | "dark") => void;
  onUpdateSettings: (patch: {
    llm_mode?: "mock" | "live";
    llm_provider?: "mock" | "grok" | "anthropic" | "openai" | "gemini";
    api_key?: string;
    voice_enabled?: boolean;
  }) => Promise<void>;
}) {
  const [selectedProv, setSelectedProv] = useState<"grok" | "anthropic" | "openai" | "gemini">(
    "grok"
  );
  const [sessionKey, setSessionKey] = useState("");
  const [savedNote, setSavedNote] = useState<string | null>(null);

  const applyRuntimeKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sessionKey.trim()) return;
    await onUpdateSettings({
      llm_mode: "live",
      llm_provider: selectedProv,
      api_key: sessionKey.trim(),
    });
    setSessionKey("");
    setSavedNote(`Activated ${selectedProv.toUpperCase()} in memory for this session.`);
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-[var(--text-secondary)] mt-1">
          Configure LLM brain (Mock, Grok, Anthropic, OpenAI, Gemini), voice toggle, and theme.
        </p>
      </div>

      <AppleCard className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold">LLM Brain (Seller Phrasing &amp; Buyer AI)</h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Engine math never depends on the LLM. Active: <strong>{settings.llm_provider}</strong>
            </p>
          </div>
          <StatusBadge
            label={settings.llm_mode === "mock" ? "Offline Mock Mode" : `Live (${settings.llm_provider})`}
            tone={settings.llm_mode === "mock" ? "blue" : "green"}
          />
        </div>

        <div className="flex flex-wrap gap-2">
          {(["mock", "grok", "anthropic", "openai", "gemini"] as const).map((prov) => {
            const hasKey =
              prov === "mock" ? true : Boolean(settings.env_keys_present[prov]);
            return (
              <Button
                key={prov}
                variant={settings.llm_provider === prov ? "primary" : "secondary"}
                disabled={!hasKey}
                onClick={() =>
                  onUpdateSettings({
                    llm_mode: prov === "mock" ? "mock" : "live",
                    llm_provider: prov,
                  })
                }
              >
                {prov}
                {prov !== "mock" && (hasKey ? " (ready)" : " (no key)")}
              </Button>
            );
          })}
        </div>

        <form onSubmit={applyRuntimeKey} className="pt-3 border-t border-[var(--border-subtle)] space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)]">
            <KeyRound className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Runtime Session API Key (held in backend RAM only — never saved to SQLite/disk)</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Runtime provider"
              value={selectedProv}
              onChange={(e) =>
                setSelectedProv(e.target.value as "grok" | "anthropic" | "openai" | "gemini")
              }
              className="rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            >
              <option value="grok">Grok (xAI)</option>
              <option value="openai">OpenAI</option>
              <option value="anthropic">Anthropic</option>
              <option value="gemini">Gemini</option>
            </select>
            <input
              aria-label="Paste API key"
              type="password"
              value={sessionKey}
              onChange={(e) => setSessionKey(e.target.value)}
              placeholder="Paste XAI_API_KEY / API key for live AI vs AI..."
              className="flex-1 min-w-[220px] rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
            />
            <Button type="submit" variant="primary">
              Activate Key
            </Button>
          </div>
          {savedNote && (
            <div className="text-xs text-[var(--semantic-green)] font-medium">{savedNote}</div>
          )}
        </form>
      </AppleCard>

      <AppleCard className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold">Voice Negotiation Wrapper (VOICE_ENABLED)</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Enables Web Speech API microphone &amp; TTS in Voice Studio with automatic text fallback.
          </p>
        </div>
        <Button
          variant={settings.voice_enabled ? "primary" : "secondary"}
          onClick={() => onUpdateSettings({ voice_enabled: !settings.voice_enabled })}
        >
          {settings.voice_enabled ? "Enabled" : "Disabled"}
        </Button>
      </AppleCard>

      <AppleCard className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold">Appearance</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Auto-switches with macOS/system preference or locks to Light / Dark.
          </p>
        </div>
        <div className="flex gap-2">
          {(["system", "light", "dark"] as const).map((t) => (
            <Button
              key={t}
              variant={theme === t ? "primary" : "secondary"}
              onClick={() => onChangeTheme(t)}
            >
              {t}
            </Button>
          ))}
        </div>
      </AppleCard>
    </div>
  );
}
