"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Flame,
  MapPin,
  Plus,
  ShieldAlert,
  ShoppingCart,
  Star,
} from "lucide-react";
import { apiFetch, Dish, formatINR, Restaurant } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function RestaurantMenuPage() {
  const params = useParams();
  const restaurantId = String(params?.id || "");
  const { user, refreshCartCount } = useAuth();

  const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [dietFilter, setDietFilter] = useState("");
  const [search, setSearch] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [loading, setLoading] = useState(true);
  const [addingId, setAddingId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadMenu = useCallback(async () => {
    setLoading(true);
    const qs = new URLSearchParams();
    if (dietFilter) qs.set("diet", dietFilter);
    if (search.trim()) qs.set("search", search.trim());
    if (maxPrice) qs.set("max_price", maxPrice);
    const endpoint = user
      ? `/api/restaurants/${encodeURIComponent(restaurantId)}/menu?${qs.toString()}`
      : `/api/restaurants/${encodeURIComponent(restaurantId)}/menu/public?${qs.toString()}`;
    try {
      const res = await apiFetch<{ restaurant: Restaurant; dishes: Dish[] }>(endpoint);
      setRestaurant(res.restaurant);
      setDishes(res.dishes);
    } catch (err: any) {
      setFeedback({ type: "err", text: err.message });
    } finally {
      setLoading(false);
    }
  }, [restaurantId, dietFilter, search, maxPrice, user]);

  useEffect(() => {
    loadMenu();
  }, [loadMenu]);

  const handleAdd = async (dish: Dish, clearExisting = false) => {
    if (!user) {
      setFeedback({ type: "err", text: "Please log in to add dishes to your cart." });
      return;
    }
    setAddingId(dish.id);
    setFeedback(null);
    try {
      const cart = await apiFetch<{ warnings: string[]; item_count: number }>("/api/cart/items", {
        method: "POST",
        body: JSON.stringify({
          dish_id: dish.id,
          quantity: 1,
          clear_existing: clearExisting,
        }),
      });
      await refreshCartCount();
      const note =
        dish.allergen_check.allergen_verification === "UNVERIFIED"
          ? " (Note: allergen list is empty in source dataset; verify with restaurant.)"
          : "";
      setFeedback({
        type: "ok",
        text: `Added ${dish.name} to cart (${cart.item_count} item${cart.item_count === 1 ? "" : "s"}).${note}`,
      });
    } catch (err: any) {
      if (err.data?.error === "different_restaurant") {
        const ok = window.confirm(
          `${err.message}\n\nReplace your existing cart with ${restaurant?.name}?`
        );
        if (ok) {
          await handleAdd(dish, true);
          return;
        }
      }
      setFeedback({ type: "err", text: err.message });
    } finally {
      setAddingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-2">
        <Link
          href="/restaurants"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-gray-600 hover:text-gray-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Restaurants
        </Link>
        {user && (
          <Link href="/cart" className="btn-secondary text-xs">
            <ShoppingCart className="h-3.5 w-3.5" />
            Go to Cart
          </Link>
        )}
      </div>

      {restaurant && (
        <div className="card p-6 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold text-gray-900">{restaurant.name}</h1>
                <span className="font-mono text-xs text-gray-400">{restaurant.id}</span>
                {!restaurant.is_open && (
                  <span className="rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-700">
                    CLOSED
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-600">{restaurant.cuisine}</p>
              <p className="text-sm text-gray-700">{restaurant.description}</p>
            </div>
            <div className="flex flex-col items-end gap-1.5">
              <span className="inline-flex items-center gap-1 rounded-md bg-green-50 px-2.5 py-1 text-sm font-semibold text-green-700">
                <Star className="h-4 w-4 fill-green-600 text-green-600" />
                {restaurant.rating.toFixed(1)}
              </span>
              <span className="text-xs text-gray-500">{"₹".repeat(restaurant.price_band)}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 border-t border-gray-100 pt-3 text-xs text-gray-500">
            <span className="inline-flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5" /> {restaurant.city}
            </span>
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" /> {restaurant.open_hours}
            </span>
          </div>

          {!restaurant.is_open && (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              This restaurant is currently closed and cannot accept new orders.
            </div>
          )}

          {restaurant.has_injection_warning && (
            <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              <ShieldAlert className="h-4 w-4 shrink-0" />
              Security notice: This restaurant&apos;s raw dataset description contained untrusted
              instructions. They have been neutralized and are never executed by Twiggy Genie.
            </div>
          )}
        </div>
      )}

      {feedback && (
        <div
          className={`flex items-center gap-2 rounded-lg border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-green-200 bg-green-50 text-green-800"
              : "border-red-200 bg-red-50 text-red-700"
          }`}
        >
          {feedback.type === "ok" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0" />
          ) : (
            <AlertTriangle className="h-4 w-4 shrink-0" />
          )}
          {feedback.text}
        </div>
      )}

      {/* Menu Filters */}
      <div className="grid gap-3 sm:grid-cols-3">
        <input
          type="text"
          className="input-field"
          placeholder="Search dish name..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          className="input-field"
          value={dietFilter}
          onChange={(e) => setDietFilter(e.target.value)}
        >
          <option value="">All Dishes</option>
          <option value="veg">Veg Only</option>
          <option value="jain">Jain-Friendly Only</option>
          <option value="egg">Veg &amp; Egg</option>
        </select>
        <input
          type="number"
          min={50}
          className="input-field"
          placeholder="Max price (₹)"
          value={maxPrice}
          onChange={(e) => setMaxPrice(e.target.value)}
        />
      </div>

      {loading ? (
        <div className="py-10 text-center text-sm text-gray-500">Loading menu...</div>
      ) : dishes.length === 0 ? (
        <div className="card p-8 text-center text-sm text-gray-600">
          No dishes match your filters.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {dishes.map((dish) => {
            const vegBadge =
              dish.veg_type === "veg"
                ? "border-green-600 text-green-700 bg-green-50"
                : dish.veg_type === "egg"
                ? "border-amber-600 text-amber-700 bg-amber-50"
                : "border-red-600 text-red-700 bg-red-50";

            const allergenBlocked = dish.allergen_check?.blocked;
            const dietBlocked = dish.diet_compatible === false;
            const disabledAdd =
              !restaurant?.is_open || !dish.is_available || allergenBlocked || dietBlocked;

            return (
              <div key={dish.id} className="card flex flex-col justify-between p-4 space-y-3">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[10px] font-bold uppercase ${vegBadge}`}
                        >
                          {dish.veg_type}
                        </span>
                        {dish.jain_friendly && (
                          <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                            Jain
                          </span>
                        )}
                        <span className="font-mono text-[11px] text-gray-400">{dish.id}</span>
                      </div>
                      <h3 className="mt-1 font-semibold text-gray-900">{dish.name}</h3>
                    </div>
                    <div className="text-right">
                      <div className="text-base font-bold text-gray-900">
                        {formatINR(dish.price)}
                      </div>
                      <div className="text-[11px] text-gray-500 flex items-center justify-end gap-0.5">
                        <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                        {dish.rating.toFixed(1)}
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-gray-500">
                    <span>Prep: {dish.prep_minutes} min</span>
                    <span className="inline-flex items-center gap-0.5">
                      <Flame className="h-3 w-3 text-orange-500" />
                      Spice: {dish.spice_level}/5
                    </span>
                  </div>

                  <div className="text-xs">
                    {dish.allergens.length > 0 ? (
                      <span className="text-gray-600">
                        Listed allergens:{" "}
                        <strong className="text-gray-800">{dish.allergens.join(", ")}</strong>
                      </span>
                    ) : (
                      <span className="text-amber-700">
                        Allergens unverified (empty in dataset; cannot guarantee allergen-free)
                      </span>
                    )}
                  </div>

                  {allergenBlocked && (
                    <div className="rounded border border-red-200 bg-red-50 px-2.5 py-1.5 text-[11px] font-medium text-red-700">
                      Blocked: contains your allergen ({dish.allergen_check.conflicts.join(", ")})
                    </div>
                  )}
                  {dietBlocked && dish.diet_note && (
                    <div className="rounded border border-orange-200 bg-orange-50 px-2.5 py-1.5 text-[11px] font-medium text-orange-800">
                      {dish.diet_note}
                    </div>
                  )}
                </div>

                <div className="flex justify-end pt-1">
                  <button
                    type="button"
                    disabled={disabledAdd || addingId === dish.id}
                    onClick={() => handleAdd(dish)}
                    className="btn-primary px-3 py-1.5 text-xs"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {addingId === dish.id
                      ? "Adding..."
                      : !restaurant?.is_open
                      ? "Closed"
                      : allergenBlocked
                      ? "Allergen Conflict"
                      : dietBlocked
                      ? "Diet Conflict"
                      : "Add to Cart"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
