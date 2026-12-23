"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Clock,
  Minus,
  Plus,
  ShoppingCart,
  Trash2,
} from "lucide-react";
import { apiFetch, CartResponse, formatINR2 } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function CartPage() {
  const { user, loading: authLoading, refreshCartCount } = useAuth();
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCart = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const data = await apiFetch<CartResponse>("/api/cart");
      setCart(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (!authLoading) loadCart();
  }, [authLoading, loadCart]);

  const updateQty = async (dishId: string, qty: number) => {
    setBusyId(dishId);
    setError(null);
    try {
      const updated = await apiFetch<CartResponse>(
        `/api/cart/items/${encodeURIComponent(dishId)}`,
        {
          method: "PATCH",
          body: JSON.stringify({ quantity: qty }),
        }
      );
      setCart(updated);
      await refreshCartCount();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const clearCart = async () => {
    setBusyId("ALL");
    try {
      const updated = await apiFetch<CartResponse>("/api/cart", { method: "DELETE" });
      setCart(updated);
      await refreshCartCount();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  if (authLoading || loading) {
    return <div className="py-12 text-center text-sm text-gray-500">Loading cart...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg py-12">
        <div className="card p-6 text-center space-y-4">
          <ShoppingCart className="mx-auto h-10 w-10 text-brand-500" />
          <h1 className="text-xl font-bold text-gray-900">Sign in to view your cart</h1>
          <Link href="/login" className="btn-primary">Login</Link>
        </div>
      </div>
    );
  }

  if (!cart || cart.empty) {
    return (
      <div className="mx-auto max-w-lg py-12">
        <div className="card p-8 text-center space-y-4">
          <ShoppingCart className="mx-auto h-10 w-10 text-gray-400" />
          <h1 className="text-xl font-bold text-gray-900">Your cart is empty</h1>
          <p className="text-sm text-gray-600">
            Browse restaurants or ask Genie AI to build a dietary-safe cart for you.
          </p>
          <div className="flex justify-center gap-3">
            <Link href="/restaurants" className="btn-primary">Browse Restaurants</Link>
            <Link href="/chat" className="btn-secondary">Ask Genie AI</Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Your Cart</h1>
          {cart.restaurant && (
            <p className="text-sm text-gray-600">
              Ordering from{" "}
              <Link
                href={`/restaurants/${cart.restaurant.id}`}
                className="font-semibold text-brand-600 hover:underline"
              >
                {cart.restaurant.name}
              </Link>{" "}
              ({cart.restaurant.city})
            </p>
          )}
        </div>
        <button
          onClick={clearCart}
          disabled={busyId === "ALL"}
          className="btn-danger text-xs"
        >
          <Trash2 className="h-3.5 w-3.5" />
          Clear Cart
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {cart.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 space-y-1">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
            <AlertTriangle className="h-4 w-4" />
            Safety &amp; Budget Notices
          </div>
          <ul className="list-disc pl-5 text-xs text-amber-800 space-y-1">
            {cart.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-6 md:grid-cols-3">
        <div className="md:col-span-2 space-y-3">
          {cart.items.map((item) => (
            <div key={item.dish_id} className="card p-4 flex items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-gray-900">{item.name}</span>
                  <span className="font-mono text-[11px] text-gray-400">{item.dish_id}</span>
                </div>
                <div className="text-xs text-gray-500">
                  {formatINR2(item.unit_price)} each &middot; Prep {item.prep_minutes} min &middot;{" "}
                  <span className="uppercase">{item.veg_type}</span>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <div className="inline-flex items-center rounded-lg border border-gray-300 bg-white">
                  <button
                    type="button"
                    disabled={busyId === item.dish_id}
                    onClick={() => updateQty(item.dish_id, item.quantity - 1)}
                    className="p-1.5 hover:bg-gray-100 rounded-l-lg"
                    title="Decrease quantity"
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  <span className="w-8 text-center text-sm font-semibold">{item.quantity}</span>
                  <button
                    type="button"
                    disabled={busyId === item.dish_id}
                    onClick={() => updateQty(item.dish_id, item.quantity + 1)}
                    className="p-1.5 hover:bg-gray-100 rounded-r-lg"
                    title="Increase quantity"
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>
                <div className="w-20 text-right font-semibold text-gray-900">
                  {formatINR2(item.line_total)}
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="card p-5 space-y-4 h-fit">
          <h2 className="font-bold text-gray-900">Bill Summary</h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-gray-600">
              <span>Subtotal</span>
              <span>{formatINR2(cart.subtotal)}</span>
            </div>
            <div className="flex justify-between text-gray-600">
              <span>Delivery Fee</span>
              <span>{formatINR2(cart.delivery_fee)}</span>
            </div>
            <div className="flex justify-between text-gray-600">
              <span>Taxes (5%)</span>
              <span>{formatINR2(cart.taxes)}</span>
            </div>
            <div className="flex justify-between border-t border-gray-200 pt-2 text-base font-bold text-gray-900">
              <span>Total</span>
              <span>{formatINR2(cart.total)}</span>
            </div>
          </div>

          <div className="flex items-center gap-1.5 text-xs text-gray-600">
            <Clock className="h-3.5 w-3.5 text-brand-500" />
            Estimated Delivery: <strong>{cart.eta_minutes} minutes</strong>
          </div>

          <Link href="/orders/preview" className="btn-primary w-full py-2.5">
            Preview Order
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </div>
  );
}
