"use client";

import React, { useState } from "react";
import { Mic, MicOff, Volume2 } from "lucide-react";
import { AppleCard, Button, StatusBadge, decisionTone } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { AppSettings, Product, Seller, SellerResponse } from "@/lib/types";

export function VoiceStudioView({
  settings,
  sellers,
  products,
  onEnableVoice,
  onTurnComplete,
}: {
  settings: AppSettings;
  sellers: Seller[];
  products: Product[];
  onEnableVoice: () => Promise<void>;
  onTurnComplete: () => Promise<void>;
}) {
  const [sellerId, setSellerId] = useState(sellers[0]?.id || "seller-peak");
  const sellerProds = products.filter((p) => p.seller_id === sellerId);
  const [itemId, setItemId] = useState(
    () => products.find((p) => p.seller_id === (sellers[0]?.id || "seller-peak"))?.id || "mug-01"
  );
  const effectiveItemId = sellerProds.some((p) => p.id === itemId)
    ? itemId
    : sellerProds[0]?.id || itemId;
  const [price, setPrice] = useState("29.00");
  const [transcript, setTranscript] = useState("");
  const [listening, setListening] = useState(false);
  const [sessionId] = useState(() => `voice-${Math.random().toString(36).slice(2, 8)}`);
  const [seq, setSeq] = useState(1);
  const [log, setLog] = useState<Array<{ role: "buyer" | "seller"; text: string; decision?: string }>>([]);

  const submitVoiceTurn = async (spokenText: string) => {
    const res = await apiFetch<{
      input_mode: string;
      tts: { voice_enabled: boolean; speak_text: string };
      turn: SellerResponse;
    }>("/api/v1/voice/turn", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        seq,
        seller_id: sellerId,
        item_id: effectiveItemId,
        qty: 1,
        price,
        transcript: settings.voice_enabled ? spokenText : null,
        fallback_text: spokenText,
      }),
    });
    setSeq((s) => s + 1);
    setLog((prev) => [
      ...prev,
      { role: "buyer", text: `${spokenText} (Offer $${price})` },
      { role: "seller", text: res.turn.text, decision: res.turn.decision },
    ]);

    if (res.tts.voice_enabled && typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(res.tts.speak_text));
    }
    await onTurnComplete();
  };

  const toggleMic = () => {
    if (!settings.voice_enabled) return;
    const SpeechRec =
      (window as unknown as Record<string, unknown>).SpeechRecognition ||
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
    if (!SpeechRec) {
      setTranscript("Browser Speech API unavailable — using text fallback below.");
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SpeechRec as any)();
    rec.lang = "en-US";
    rec.interimResults = false;
    setListening(true);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    rec.onresult = (ev: any) => {
      const spoken = ev.results?.[0]?.[0]?.transcript || "";
      setTranscript(spoken);
      setListening(false);
      if (spoken) submitVoiceTurn(spoken);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Voice Studio</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Feature-flagged voice wrapper around the exact same orchestrator, with automatic text fallback.
          </p>
        </div>
        {!settings.voice_enabled ? (
          <Button variant="primary" onClick={onEnableVoice}>
            Enable Voice Mode
          </Button>
        ) : (
          <StatusBadge label="VOICE_ENABLED = true" tone="green" />
        )}
      </div>

      <AppleCard className="flex flex-col items-center text-center py-10 space-y-6">
        <button
          type="button"
          aria-label={listening ? "Stop listening" : "Start voice negotiation"}
          onClick={toggleMic}
          disabled={!settings.voice_enabled}
          className={`w-24 h-24 rounded-full flex items-center justify-center transition-all shadow-lg focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-[#0A84FF]/40 ${
            listening
              ? "bg-[var(--semantic-red)] text-white scale-105"
              : "bg-[#0A84FF] text-white hover:brightness-110 disabled:opacity-40"
          }`}
        >
          {listening ? <MicOff className="w-9 h-9" /> : <Mic className="w-9 h-9" />}
        </button>

        {/* Live Waveform Bars */}
        <div className="flex items-center justify-center gap-1.5 h-10" aria-hidden="true">
          {[14, 26, 38, 22, 34, 40, 24, 30, 18, 28].map((h, i) => (
            <span
              key={i}
              style={{ height: listening ? `${h}px` : "8px" }}
              className="w-1.5 rounded-full bg-[#0A84FF] transition-all duration-300"
            />
          ))}
        </div>

        <div className="text-sm text-[var(--text-secondary)] max-w-md">
          {settings.voice_enabled
            ? listening
              ? "Listening via Web Speech API..."
              : "Tap the microphone or use the text fallback below."
            : "Voice is currently disabled (feature flag off). Use text fallback below or enable Voice."}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (transcript.trim()) {
              submitVoiceTurn(transcript.trim());
              setTranscript("");
            }
          }}
          className="w-full max-w-xl flex flex-wrap gap-2 pt-2"
        >
          <select
            aria-label="Voice seller"
            value={sellerId}
            onChange={(e) => {
              setSellerId(e.target.value);
              const first = products.find((p) => p.seller_id === e.target.value);
              if (first) setItemId(first.id);
            }}
            className="rounded-xl px-3 py-2 text-xs bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
          >
            {sellers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Voice product"
            value={effectiveItemId}
            onChange={(e) => setItemId(e.target.value)}
            className="rounded-xl px-3 py-2 text-xs bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
          >
            {sellerProds.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <input
            aria-label="Spoken offer price"
            type="number"
            step="0.01"
            value={price}
            onChange={(e) => setPrice(e.target.value)}
            className="w-24 rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
          />
          <input
            aria-label="Voice transcript or text fallback"
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Text fallback / transcript..."
            className="flex-1 min-w-[180px] rounded-xl px-3 py-2 text-sm bg-[var(--bg-subtle)] border border-[var(--border-subtle)]"
          />
          <Button type="submit" variant="primary">
            <Volume2 className="w-4 h-4" aria-hidden="true" />
            Speak / Send
          </Button>
        </form>
      </AppleCard>

      {log.length > 0 && (
        <AppleCard className="space-y-2.5">
          <h2 className="text-base font-semibold">Live Transcript</h2>
          {log.map((entry, idx) => (
            <div key={idx} className="rounded-xl p-3 bg-[var(--bg-subtle)] flex items-center justify-between gap-2 text-sm">
              <div>
                <strong className="uppercase text-xs mr-2">{entry.role}:</strong>
                <span>{entry.text}</span>
              </div>
              {entry.decision && (
                <StatusBadge label={entry.decision} tone={decisionTone(entry.decision)} />
              )}
            </div>
          ))}
        </AppleCard>
      )}
    </div>
  );
}
