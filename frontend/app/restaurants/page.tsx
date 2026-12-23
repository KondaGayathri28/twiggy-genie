"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Clock,
  MapPin,
  Search,
  ShieldAlert,
  Star,
} from "lucide-react";
import { apiFetch, formatINR, Restaurant } from "@/lib/api";

interface Metadata {
  cities: string[];
  cuisines: string[];
  known_allergens: string[];
}

export default function RestaurantsPage() {
  const [meta, setMeta] = useState<Metadata | null>(null);
  const [query, setQuery] = useState("");
  const [city, setCity] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [diet, setDiet] = useState("");
  const [maxBudget, setMaxBudget] = useState("");
  const [priceBand, setPriceBand] = useState("");
  const [excludeAllergen, setExcludeAllergen] = useState("");
  const [onlyOpen, setOnlyOpen] = useState(false);

  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRestaurants = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    params.set("limit", "60");
    if (query.trim()) params.set("query", query.trim());
    if (city) params.set("city", city);
    if (cuisine) params.set("cuisine", cuisine);
    if (diet) params.set("diet", diet);
    if (maxBudget) params.set("max_budget", maxBudget);
    if (priceBand) params.set("price_band", priceBand);
    if (excludeAllergen) params.set("exclude_allergens", excludeAllergen);
    if (onlyOpen) params.set("only_open", "true");

    try {
      const res = await apiFetch<{ count: number; restaurants: Restaurant[] }>(
        `/api/restaurants?${params.toString()}`
      );
      setRestaurants(res.restaurants);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [query, city, cuisine, diet, maxBudget, priceBand, excludeAllergen, onlyOpen]);

  useEffect(() => {
    apiFetch<Metadata>("/api/metadata").then(setMeta).catch(() => {});
  }, []);

  useEffect(() => {
    loadRestaurants();
  }, [loadRestaurants]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    loadRestaurants();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Explore Restaurants</h1>
        <p className="text-sm text-gray-600">
          Search across real competition dataset restaurants by city, cuisine, diet, allergens, and budget.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="card p-4 space-y-4">
        <div className="grid gap-3 md:grid-cols-4">
          <div className="md:col-span-2 relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
            <input
              type="text"
              className="input-field pl-9"
              placeholder="Search restaurant, cuisine, or dish name (e.g. biryani, dosa)..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select className="input-field" value={city} onChange={(e) => setCity(e.target.value)}>
            <option value="">All Cities</option>
            {(meta?.cities || []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <select
            className="input-field"
            value={cuisine}
            onChange={(e) => setCuisine(e.target.value)}
          >
            <option value="">All Cuisines</option>
            {(meta?.cuisines || []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-5 items-center">
          <select className="input-field" value={diet} onChange={(e) => setDiet(e.target.value)}>
            <option value="">Any Diet</option>
            <option value="veg">Vegetarian</option>
            <option value="jain">Jain-Friendly</option>
            <option value="egg">Eggetarian</option>
          </select>

          <select
            className="input-field"
            value={excludeAllergen}
            onChange={(e) => setExcludeAllergen(e.target.value)}
          >
            <option value="">Exclude Allergen</option>
            {(meta?.known_allergens || []).map((a) => (
              <option key={a} value={a} className="capitalize">
                No {a.replace("_", " ")}
              </option>
            ))}
          </select>

          <input
            type="number"
            min={50}
            className="input-field"
            placeholder="Max dish price (₹)"
            value={maxBudget}
            onChange={(e) => setMaxBudget(e.target.value)}
          />

          <select
            className="input-field"
            value={priceBand}
            onChange={(e) => setPriceBand(e.target.value)}
          >
            <option value="">Any Price Band</option>
            <option value="1">₹ (Budget)</option>
            <option value="2">₹₹ (Moderate)</option>
            <option value="3">₹₹₹ (Premium)</option>
          </select>

          <label className="flex items-center gap-2 text-sm text-gray-700 cursor-pointer">
            <input
              type="checkbox"
              checked={onlyOpen}
              onChange={(e) => setOnlyOpen(e.target.checked)}
              className="h-4 w-4 rounded border-gray-300 text-brand-500 focus:ring-brand-500"
            />
            Open only
          </label>
        </div>
      </form>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertTriangle className="h-4 w-4" />
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-gray-500">Searching restaurants...</div>
      ) : restaurants.length === 0 ? (
        <div className="card p-10 text-center text-sm text-gray-600">
          No restaurants match the selected filters. Try broadening your budget or diet filter.
        </div>
      ) : (
        <>
          <div className="text-xs font-medium text-gray-500">
            Showing {restaurants.length} restaurant{restaurants.length === 1 ? "" : "s"}
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {restaurants.map((r) => (
              <Link
                key={r.id}
                href={`/restaurants/${r.id}`}
                className="card group flex flex-col justify-between p-5 transition-colors hover:border-brand-300"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="font-semibold text-gray-900 group-hover:text-brand-600">
                          {r.name}
                        </h2>
                        <span className="text-[11px] font-mono text-gray-400">{r.id}</span>
                      </div>
                      <p className="text-xs text-gray-500">{r.cuisine}</p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-md bg-green-50 px-2 py-0.5 text-xs font-semibold text-green-700">
                      <Star className="h-3 w-3 fill-green-600 text-green-600" />
                      {r.rating.toFixed(1)}
                    </span>
                  </div>

                  <p className="line-clamp-2 text-xs text-gray-600">{r.description}</p>

                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {!r.is_open && (
                      <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-700">
                        Closed
                      </span>
                    )}
                    {r.has_injection_warning && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                        <ShieldAlert className="h-3 w-3" />
                        Untrusted description sanitized
                      </span>
                    )}
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-gray-100 pt-3 text-xs text-gray-500">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" />
                    {r.city}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5" />
                    {r.open_hours}
                  </span>
                  <span className="font-medium text-gray-700">
                    {r.min_dish_price ? `${formatINR(r.min_dish_price)}+` : "₹".repeat(r.price_band)}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
