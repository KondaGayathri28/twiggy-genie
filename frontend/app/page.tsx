"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  MapPin,
  Search,
  ShieldCheck,
  ShoppingCart,
  Star,
} from "lucide-react";
import { AIStatus, apiFetch, formatINR, HealthResponse, Restaurant } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

interface Metadata {
  cities: string[];
  cuisines: string[];
  total_restaurants: number;
  open_restaurants: number;
  total_dishes: number;
}

export default function DashboardPage() {
  const { user, cartCount } = useAuth();
  const [meta, setMeta] = useState<Metadata | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [mcpEndpoint, setMcpEndpoint] = useState<string | null>(null);
  const [topRestaurants, setTopRestaurants] = useState<Restaurant[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setStatusLoading(true);
    setError(null);

    Promise.allSettled([
      apiFetch<HealthResponse>("/health"),
      apiFetch<Metadata>("/api/metadata"),
      apiFetch<AIStatus>("/api/chat/status"),
      apiFetch<{ restaurants: Restaurant[] }>(
        `/api/restaurants?only_open=true&limit=6${
          user?.default_city ? `&city=${encodeURIComponent(user.default_city)}` : ""
        }`
      ),
    ]).then(([healthRes, metaRes, aiRes, restRes]) => {
      if (cancelled) return;

      const errors: string[] = [];
      const health = healthRes.status === "fulfilled" ? healthRes.value : null;

      if (metaRes.status === "fulfilled") {
        setMeta(metaRes.value);
      } else if (health) {
        setMeta({
          cities: [],
          cuisines: [],
          total_restaurants: health.database.restaurants,
          open_restaurants: health.database.restaurants,
          total_dishes: health.database.dishes,
        });
      } else {
        errors.push(metaRes.reason?.message || "Failed to load metadata");
      }

      if (aiRes.status === "fulfilled") {
        setAiStatus(aiRes.value);
        setMcpEndpoint(aiRes.value.mcp_endpoint || health?.mcp_endpoint || null);
      } else if (health?.ai) {
        setAiStatus({
          ...health.ai,
          mcp_endpoint: health.mcp_endpoint,
        });
        setMcpEndpoint(health.mcp_endpoint || null);
      } else {
        setAiStatus(null);
        setMcpEndpoint(health?.mcp_endpoint || null);
        errors.push(aiRes.reason?.message || "Failed to load AI status");
      }

      if (restRes.status === "fulfilled") {
        setTopRestaurants(restRes.value.restaurants);
      } else {
        errors.push(restRes.reason?.message || "Failed to load restaurants");
      }

      if (errors.length > 0 && !health && metaRes.status === "rejected" && restRes.status === "rejected") {
        setError(errors[0]);
      } else if (errors.length > 0 && restRes.status === "rejected") {
        setError(errors[0]);
      }
      setStatusLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, [user?.default_city]);

  const prompts = [
    "order something spicy under 300 that arrives in 30 minutes",
    "get me a light jain lunch",
    "a vegetarian dinner without dairy under 350",
    "chicken biryani for two",
  ];

  return (
    <div className="space-y-8">
      {/* Hero section emphasizing Genie AI Assistant */}
      <section className="card overflow-hidden border-brand-200 bg-gradient-to-br from-white via-orange-50/60 to-brand-50 p-6 md:p-10">
        <div className="grid gap-8 md:grid-cols-3 md:items-center">
          <div className="md:col-span-2 space-y-4">
            <div className="inline-flex items-center gap-2 rounded-full bg-brand-100 px-3 py-1 text-xs font-semibold text-brand-700">
              <Bot className="h-3.5 w-3.5" />
              Powered by 8 Live MCP Tools &middot; Streamable HTTP
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-gray-900 md:text-4xl">
              Order Food with <span className="text-brand-500">Twiggy Genie</span>
            </h1>
            <p className="max-w-2xl text-sm text-gray-700 md:text-base">
              Ask Genie in natural language for dietary-safe, allergen-aware, budget-respecting
              meals across {meta?.total_restaurants ?? 120} real restaurants and{" "}
              {meta?.total_dishes ?? 3000} dishes. Every order requires your explicit confirmation
              and passes backend safety guardrails.
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link href="/chat" className="btn-primary px-5 py-2.5 text-sm">
                <Bot className="h-4 w-4" />
                Open Genie AI Assistant
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/restaurants" className="btn-secondary px-5 py-2.5 text-sm">
                <Search className="h-4 w-4" />
                Browse Restaurants
              </Link>
              {user && (
                <Link href="/cart" className="btn-secondary px-5 py-2.5 text-sm">
                  <ShoppingCart className="h-4 w-4" />
                  View Cart ({cartCount})
                </Link>
              )}
            </div>
          </div>

          <div className="card bg-white p-5 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wide text-gray-500">
              Try asking Genie
            </div>
            <div className="space-y-2">
              {prompts.map((p) => (
                <Link
                  key={p}
                  href={`/chat?q=${encodeURIComponent(p)}`}
                  className="block rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-xs text-gray-700 transition-colors hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800"
                >
                  &ldquo;{p}&rdquo;
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          Unable to load dashboard data from backend: {error}
        </div>
      )}

      {/* Status & Profile Row */}
      <section className="grid gap-4 md:grid-cols-3">
        <div className="card p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-gray-500">AI Provider Status</span>
            {statusLoading ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-700">
                Checking...
              </span>
            ) : !aiStatus ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">
                <AlertTriangle className="h-3 w-3" /> Unavailable
              </span>
            ) : aiStatus.status === "ready" || (aiStatus.configured && aiStatus.key_valid !== false) ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-800">
                <CheckCircle2 className="h-3 w-3" /> Ready
              </span>
            ) : aiStatus.status === "invalid_key" ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">
                <AlertTriangle className="h-3 w-3" /> Invalid Key
              </span>
            ) : aiStatus.status === "model_not_found" ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">
                <AlertTriangle className="h-3 w-3" /> Model Error
              </span>
            ) : aiStatus.status === "quota_exceeded" ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                <AlertTriangle className="h-3 w-3" /> Quota Exceeded
              </span>
            ) : aiStatus.status === "unreachable" ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                <AlertTriangle className="h-3 w-3" /> Unreachable
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                <AlertTriangle className="h-3 w-3" /> Key Needed
              </span>
            )}
          </div>
          <p className="text-sm font-medium text-gray-900">
            {statusLoading
              ? "Checking backend health..."
              : !aiStatus
              ? "Could not reach backend status endpoint"
              : aiStatus.configured
              ? `${aiStatus.provider?.toUpperCase()} (${aiStatus.model})`
              : `Configure GEMINI_API_KEY in ${aiStatus.env_file || "backend environment variables"}`}
          </p>
          {aiStatus?.message && aiStatus.status !== "ready" && (
            <p
              className={`text-xs ${
                aiStatus.status === "invalid_key" || aiStatus.status === "model_not_found"
                  ? "text-red-700"
                  : "text-amber-700"
              }`}
            >
              {aiStatus.message}
            </p>
          )}
          <p className="text-xs text-gray-500">
            MCP Endpoint:{" "}
            <code>
              {mcpEndpoint || (statusLoading ? "Connecting..." : "Unavailable")}
            </code>
          </p>
        </div>

        <div className="card p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-gray-500">Safety Guardrails</span>
            <ShieldCheck className="h-4 w-4 text-brand-500" />
          </div>
          <p className="text-sm font-medium text-gray-900">Backend-Enforced Protection</p>
          <p className="text-xs text-gray-500">
            Allergens, diet/Jain filters, closed-restaurant blocking, explicit confirmation tokens,
            and prompt-injection quarantine active.
          </p>
        </div>

        <div className="card p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-gray-500">
              {user ? "Your Profile" : "Dataset Loaded"}
            </span>
            {user && (
              <Link href="/profile" className="text-xs font-medium text-brand-600 hover:underline">
                Edit
              </Link>
            )}
          </div>
          {user ? (
            <>
              <p className="text-sm font-medium text-gray-900">
                {user.name} &middot; {user.default_city}
              </p>
              <p className="text-xs text-gray-600">
                Diet: <strong className="uppercase">{user.diet_preference}</strong> &middot;
                Allergies:{" "}
                <strong>{user.allergies.length ? user.allergies.join(", ") : "None"}</strong>
                {user.budget_limit ? ` · Budget: ${formatINR(user.budget_limit)}` : ""}
              </p>
            </>
          ) : (
            <>
              <p className="text-sm font-medium text-gray-900">
                {meta ? `${meta.open_restaurants}/${meta.total_restaurants} Restaurants Open` : "Loading..."}
              </p>
              <p className="text-xs text-gray-600">
                <Link href="/signup" className="font-medium text-brand-600 hover:underline">
                  Create an account
                </Link>{" "}
                or{" "}
                <Link href="/login" className="font-medium text-brand-600 hover:underline">
                  log in
                </Link>{" "}
                to set diet/allergies and order.
              </p>
            </>
          )}
        </div>
      </section>

      {/* Top Restaurants */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-gray-900">
              {user?.default_city ? `Open Restaurants in ${user.default_city}` : "Top Open Restaurants"}
            </h2>
            <p className="text-xs text-gray-500">Directly queried from the backend database</p>
          </div>
          <Link href="/restaurants" className="text-sm font-medium text-brand-600 hover:underline">
            View all &rarr;
          </Link>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {topRestaurants.map((r) => (
            <Link
              key={r.id}
              href={`/restaurants/${r.id}`}
              className="card group flex flex-col justify-between p-5 transition-colors hover:border-brand-300"
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-gray-900 group-hover:text-brand-600">
                      {r.name}
                    </h3>
                    <p className="text-xs text-gray-500">{r.cuisine}</p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-md bg-green-50 px-2 py-0.5 text-xs font-semibold text-green-700">
                    <Star className="h-3 w-3 fill-green-600 text-green-600" />
                    {r.rating.toFixed(1)}
                  </span>
                </div>
                <p className="line-clamp-2 text-xs text-gray-600">{r.description}</p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-gray-100 pt-3 text-xs text-gray-500">
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5" />
                  {r.city}
                </span>
                <span>
                  {"₹".repeat(r.price_band)}
                  {r.min_dish_price ? ` · From ${formatINR(r.min_dish_price)}` : ""}
                </span>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
