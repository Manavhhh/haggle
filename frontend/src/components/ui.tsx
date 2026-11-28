"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";

export function AnimatedNumber({
  value,
  prefix = "",
  suffix = "",
  decimals = 2,
}: {
  value: number;
  prefix?: string;
  suffix?: string;
  decimals?: number;
}) {
  const [display, setDisplay] = useState(value);

  useEffect(() => {
    const start = display;
    const diff = value - start;
    if (Math.abs(diff) < 0.001) {
      setDisplay(value);
      return;
    }
    const duration = 380;
    const t0 = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      const p = Math.min(1, (now - t0) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      setDisplay(start + diff * eased);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return (
    <span>
      {prefix}
      {display.toLocaleString("en-US", {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })}
      {suffix}
    </span>
  );
}

export function StatusBadge({ label, tone }: { label: string; tone?: "green" | "red" | "amber" | "blue" | "neutral" }) {
  const palette: Record<string, string> = {
    green: "bg-emerald-500/15 text-[var(--semantic-green)] border-emerald-500/25",
    red: "bg-red-500/15 text-[var(--semantic-red)] border-red-500/25",
    amber: "bg-amber-500/15 text-[var(--semantic-amber)] border-amber-500/25",
    blue: "bg-[#0A84FF]/15 text-[#0A84FF] border-[#0A84FF]/25",
    neutral: "bg-[var(--bg-subtle)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
        palette[tone || "neutral"]
      }`}
    >
      {label}
    </span>
  );
}

export function decisionTone(decision: string): "green" | "red" | "amber" | "blue" | "neutral" {
  if (decision === "ACCEPT" || decision === "ACCEPTED") return "green";
  if (decision === "WALK_AWAY" || decision === "REJECT") return "red";
  if (decision === "BUNDLE" || decision === "BUNDLE_PROPOSAL") return "amber";
  if (decision === "COUNTER" || decision === "QUOTE" || decision === "ACTIVE") return "blue";
  return "neutral";
}

export function AppleCard({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ type: "spring", stiffness: 280, damping: 26 }}
      className={`apple-card p-6 ${className}`}
    >
      {children}
    </motion.div>
  );
}

export function EmptyState({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-[var(--border-subtle)] p-8 text-center">
      <div className="text-sm font-semibold">{title}</div>
      <div className="text-xs text-[var(--text-secondary)] mt-1">{body}</div>
    </div>
  );
}

export function Button({
  children,
  onClick,
  variant = "secondary",
  disabled = false,
  type = "button",
  className = "",
  ariaLabel,
}: {
  children: React.ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "danger";
  disabled?: boolean;
  type?: "button" | "submit";
  className?: string;
  ariaLabel?: string;
}) {
  const styles =
    variant === "primary"
      ? "bg-[#0A84FF] text-white hover:brightness-110 shadow-sm"
      : variant === "danger"
      ? "bg-red-500/12 text-[var(--semantic-red)] border border-red-500/25 hover:bg-red-500/20"
      : "bg-[var(--bg-subtle)] text-[var(--text-primary)] border border-[var(--border-subtle)] hover:bg-black/5 dark:hover:bg-white/10";
  return (
    <button
      type={type}
      aria-label={ariaLabel}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A84FF] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer ${styles} ${className}`}
    >
      {children}
    </button>
  );
}
