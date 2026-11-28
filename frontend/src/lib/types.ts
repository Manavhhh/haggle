export interface SellerPolicy {
  margin_floor_pct: string;
  max_discount_pct: string;
  max_qty_per_buyer: number;
  max_rounds: number;
  bundle_enabled: boolean;
  bundle_discount_pct: string;
  free_shipping_threshold: string;
  shipping_fee: string;
  shipping_cost: string;
}

export interface Seller {
  id: string;
  name: string;
  persona: string;
  currency: string;
  policy: SellerPolicy;
  created_at: string;
  updated_at: string;
}

export interface Product {
  id: string;
  seller_id: string;
  name: string;
  description: string;
  list_price: string;
  cost: string;
  stock: number;
  min_margin_pct: string;
  bundle_partners: string[];
}

export interface PolicyCheck {
  name: string;
  passed: boolean;
  detail: string;
}

export interface BundleLine {
  item_id: string;
  name: string;
  qty: number;
  list_price: string;
  unit_floor: string;
}

export interface TurnCalculations {
  list_total: string;
  unit_floor: string;
  order_floor: string;
  shipping_fee: string;
  total_revenue: string;
  total_cost: string;
  profit: string;
  margin_pct: string;
  effective_margin_floor_pct: string;
  discount_pct: string;
}

export interface SellerResponse {
  version: string;
  session_id: string;
  seq: number;
  seller_id: string;
  type: "quote" | "counter" | "accept" | "reject" | "bundle_proposal" | "walk_away";
  item_id: string;
  qty: number;
  price: string;
  currency: string;
  text: string;
  decision: "QUOTE" | "ACCEPT" | "COUNTER" | "BUNDLE" | "REJECT" | "WALK_AWAY";
  reason_code: string;
  round: number;
  calculations: TurnCalculations;
  bundle_items: BundleLine[];
  policy_checks: PolicyCheck[];
  guard_flags: string[];
  guard_blocked_input: boolean;
  guard_output_fallback: boolean;
  llm_provider: string;
  psychology?: {
    buyer_emotion: string;
    seller_tactic: string;
    intensity: string;
  };
}

export interface SessionSummary {
  session_id: string;
  seller_id: string;
  buyer_id: string;
  item_id: string;
  qty: number;
  currency: string;
  status: string;
  round_number: number;
  current_counter: string | null;
  prev_buyer_offer: string | null;
  stalled_rounds: number;
  bundle_offered: number;
  bundle_items_json: string | null;
  bundle_price: string | null;
  manipulation_strikes: number;
  last_decision_json: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionMessageRow {
  id: number;
  session_id: string;
  seq: number;
  sender: "buyer" | "seller";
  type: string;
  item_id: string;
  qty: number;
  price: string;
  currency: string;
  text: string | null;
  response_json: string | null;
  created_at: string;
}

export interface AuditEvent {
  id: number;
  session_id: string | null;
  seller_id: string | null;
  seq: number | null;
  event_type: string;
  decision: string | null;
  reason_code: string | null;
  guard_flagged: number;
  guard_notes: string[];
  payload: Record<string, unknown>;
  created_at: string;
}

export interface DealRecord {
  id: number;
  session_id: string;
  seller_id: string;
  buyer_id: string;
  item_id: string;
  item_name: string;
  qty: number;
  agreed_price: string;
  total_revenue: string;
  total_cost: string;
  profit: string;
  margin_pct: string;
  currency: string;
  is_bundle: number;
  rounds_taken: number;
  created_at: string;
}

export interface OverviewResponse {
  kpis: {
    total_revenue: string;
    total_profit: string;
    avg_margin_pct: string;
    deals_closed: number;
    active_sessions: number;
    manipulations_blocked: number;
  };
  profit_series: Array<{
    label: string;
    profit: number;
    revenue: number;
    margin_pct: number;
    created_at: string;
  }>;
  recent_activity: AuditEvent[];
}

export interface AppSettings {
  llm_provider: string;
  llm_mode: "mock" | "live";
  voice_enabled: boolean;
  env_keys_present: {
    grok?: boolean;
    anthropic: boolean;
    openai: boolean;
    gemini: boolean;
  };
}
