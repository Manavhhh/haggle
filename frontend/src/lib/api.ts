function resolveApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_BASE !== undefined) {
    return process.env.NEXT_PUBLIC_API_BASE;
  }
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") {
      return "http://127.0.0.1:8000";
    }
    // Hosted on Netlify: use same-origin Next.js App Router API routes
    return "";
  }
  return "";
}

export function getApiBase(): string {
  return resolveApiBase();
}

export function getWsBase(): string {
  const base = resolveApiBase();
  if (!base) return "";
  return process.env.NEXT_PUBLIC_WS_BASE || base.replace(/^http/, "ws");
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${resolveApiBase()}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data?.error?.message || data?.detail || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data as T;
}

export function fmtMoney(val: string | number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined || val === "") return "—";
  const num = typeof val === "number" ? val : Number(val);
  if (Number.isNaN(num)) return String(val);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}
