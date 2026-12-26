const RENDER_BACKEND_URL = "https://twiggy-genie-jy7g.onrender.com";

function isLocalhostUrl(url: string): boolean {
  return /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(url.trim());
}

export function resolveApiBase(): string {
  const configured = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").trim().replace(/\/+$/, "");

  if (typeof window !== "undefined") {
    const host = window.location.hostname.toLowerCase();
    const onLocalhost = host === "localhost" || host === "127.0.0.1";

    // Never allow a deployed browser origin to call the visitor's localhost.
    if (!onLocalhost) {
      if (configured && !isLocalhostUrl(configured)) {
        return configured;
      }
      if (host.endsWith(".onrender.com")) {
        return RENDER_BACKEND_URL;
      }
      if (host.endsWith(".vercel.app")) {
        return "";
      }
      return configured && !isLocalhostUrl(configured) ? configured : RENDER_BACKEND_URL;
    }
  }

  return configured;
}

export const API_BASE = resolveApiBase();

export const TOKEN_STORAGE_KEY = "twiggy_genie_token";

export interface Address {
  id: number;
  label: string;
  street_address: string;
  city: string;
  lat: number | null;
  lng: number | null;
  is_default: boolean;
}

export interface User {
  id: number;
  email: string;
  name: string;
  diet_preference: "veg" | "egg" | "nonveg" | "jain";
  allergies: string[];
  budget_limit: number | null;
  default_city: string;
  default_address_id: number | null;
  addresses: Address[];
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  has_injection_warning: boolean;
  lat: number | null;
  lng: number | null;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  min_dish_price?: number;
  max_dish_price?: number;
  matching_dish_count?: number;
}

export interface AllergenCheck {
  blocked: boolean;
  conflicts: string[];
  inferred_warnings: string[];
  allergen_verification: "UNVERIFIED" | "LISTED_IN_DATASET";
  verification_note: string;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  allergen_info_present: boolean;
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
  diet_compatible?: boolean;
  diet_note?: string | null;
  allergen_check: AllergenCheck;
}

export interface CartItemView {
  dish_id: string;
  name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  allergen_verification: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  prep_minutes: number;
}

export interface CartResponse {
  empty: boolean;
  restaurant: Restaurant | null;
  items: CartItemView[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total: number;
  eta_minutes: number;
  delivery_address?: string;
  address_id?: number | null;
  warnings: string[];
  budget_limit: number | null;
  within_budget: boolean;
  requires_high_value_confirm?: boolean;
}

export interface OrderPreviewResponse {
  confirmation_token: string;
  expires_at: string;
  restaurant: Restaurant;
  items: CartItemView[];
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total: number;
  eta_minutes: number;
  delivery_address: string;
  warnings: string[];
  requires_high_value_confirm: boolean;
  high_value_threshold: number;
  next_step: string;
}

export interface OrderRecord {
  order_id: string;
  restaurant_id: string;
  restaurant_name: string;
  address: string;
  items: CartItemView[];
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total: number;
  eta_minutes: number;
  status: string;
  status_history: { status: string; timestamp: string; note: string }[];
  payment_method: string;
  can_cancel: boolean;
  placed_at: string | null;
  updated_at: string | null;
}

export interface AIStatus {
  configured: boolean;
  key_valid?: boolean | null;
  status?:
    | "ready"
    | "configured"
    | "key_needed"
    | "invalid_key"
    | "model_not_found"
    | "quota_exceeded"
    | "api_error"
    | "unreachable";
  message?: string;
  env_file?: string;
  provider: string | null;
  model: string | null;
  gemini_key_present: boolean;
  openai_key_present: boolean;
  mcp_endpoint: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  database: {
    restaurants: number;
    dishes: number;
    imported: boolean;
  };
  mcp_endpoint: string;
  mcp_mounted?: boolean;
  ai: Omit<AIStatus, "mcp_endpoint">;
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  data: any;
  constructor(message: string, status: number, data: any) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const base = resolveApiBase();
  const res = await fetch(`${base}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let json: any = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = { detail: text };
  }

  if (!res.ok) {
    const detail = json?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : detail?.message || json?.message || `Request failed (${res.status})`;
    throw new ApiError(msg, res.status, detail ?? json);
  }
  return json as T;
}

export function formatINR(value: number): string {
  return `₹${Number(value || 0).toFixed(0)}`;
}

export function formatINR2(value: number): string {
  return `₹${Number(value || 0).toFixed(2)}`;
}
