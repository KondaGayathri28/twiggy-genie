"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  MapPin,
  ShieldCheck,
} from "lucide-react";
import { apiFetch, formatINR2, OrderPreviewResponse, OrderRecord } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function OrderPreviewPage() {
  const router = useRouter();
  const { user, loading: authLoading, refreshCartCount } = useAuth();
  const [preview, setPreview] = useState<OrderPreviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [confirmed, setConfirmed] = useState(false);
  const [highValueConfirmed, setHighValueConfirmed] = useState(false);
  const [paymentMethod, setPaymentMethod] = useState<"COD" | "UPI" | "CARD">("COD");
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (authLoading) return;
    if (!user) {
      setLoading(false);
      return;
    }
    apiFetch<OrderPreviewResponse>("/api/orders/preview", {
      method: "POST",
      body: JSON.stringify({}),
    })
      .then(setPreview)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [user, authLoading]);

  const handlePlaceOrder = async () => {
    if (!preview || !confirmed) return;
    if (preview.requires_high_value_confirm && !highValueConfirmed) return;
    setPlacing(true);
    setError(null);
    try {
      const order = await apiFetch<OrderRecord>("/api/orders", {
        method: "POST",
        body: JSON.stringify({
          confirmation_token: preview.confirmation_token,
          confirm_high_value: highValueConfirmed,
          payment_method: paymentMethod,
        }),
      });
      await refreshCartCount();
      router.push(`/orders?placed=${encodeURIComponent(order.order_id)}`);
    } catch (err: any) {
      setError(err.message);
      setPlacing(false);
    }
  };

  if (authLoading || loading) {
    return <div className="py-12 text-center text-sm text-gray-500">Generating secure order preview...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg py-12">
        <div className="card p-6 text-center space-y-4">
          <h1 className="text-xl font-bold text-gray-900">Sign in to preview your order</h1>
          <Link href="/login" className="btn-primary">Login</Link>
        </div>
      </div>
    );
  }

  if (!preview) {
    return (
      <div className="mx-auto max-w-lg py-12 space-y-4">
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error || "Unable to preview order."}
        </div>
        <Link href="/cart" className="btn-secondary">
          <ArrowLeft className="h-4 w-4" /> Back to Cart
        </Link>
      </div>
    );
  }

  const canPlace =
    confirmed && (!preview.requires_high_value_confirm || highValueConfirmed) && !placing;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Order Preview &amp; Confirmation</h1>
          <p className="text-xs text-gray-500">
            Single-use confirmation token generated: <code>{preview.confirmation_token}</code>
          </p>
        </div>
        <Link href="/cart" className="btn-secondary text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> Edit Cart
        </Link>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {preview.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 space-y-1">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
            <AlertTriangle className="h-4 w-4" />
            Please review these notices before confirming
          </div>
          <ul className="list-disc pl-5 text-xs text-amber-800 space-y-1">
            {preview.warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="card p-6 space-y-5">
        <div className="flex flex-wrap justify-between gap-4 border-b border-gray-100 pb-4">
          <div>
            <div className="text-xs font-semibold uppercase text-gray-500">Restaurant</div>
            <div className="text-lg font-bold text-gray-900">{preview.restaurant.name}</div>
            <div className="text-xs text-gray-500">
              {preview.restaurant.cuisine} &middot; {preview.restaurant.city}
            </div>
          </div>
          <div className="text-right space-y-1 text-xs text-gray-600">
            <div className="inline-flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5 text-brand-500" />
              {preview.delivery_address}
            </div>
            <div className="flex items-center justify-end gap-1">
              <Clock className="h-3.5 w-3.5 text-brand-500" />
              ETA: <strong>{preview.eta_minutes} minutes</strong>
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <div className="text-xs font-semibold uppercase text-gray-500">Items</div>
          {preview.items.map((item) => (
            <div key={item.dish_id} className="flex justify-between text-sm">
              <span>
                {item.quantity} &times; {item.name}{" "}
                <span className="font-mono text-[11px] text-gray-400">({item.dish_id})</span>
              </span>
              <span className="font-medium">{formatINR2(item.line_total)}</span>
            </div>
          ))}
        </div>

        <div className="border-t border-gray-100 pt-4 space-y-1.5 text-sm">
          <div className="flex justify-between text-gray-600">
            <span>Subtotal</span>
            <span>{formatINR2(preview.subtotal)}</span>
          </div>
          <div className="flex justify-between text-gray-600">
            <span>Delivery Fee</span>
            <span>{formatINR2(preview.delivery_fee)}</span>
          </div>
          <div className="flex justify-between text-gray-600">
            <span>Taxes (5%)</span>
            <span>{formatINR2(preview.taxes)}</span>
          </div>
          <div className="flex justify-between border-t border-gray-200 pt-2 text-base font-bold text-gray-900">
            <span>Total Payable</span>
            <span>{formatINR2(preview.total)}</span>
          </div>
        </div>

        <div className="space-y-2 border-t border-gray-100 pt-4">
          <div className="text-xs font-semibold uppercase text-gray-500">Payment Method</div>
          <div className="flex gap-2">
            {(["COD", "UPI", "CARD"] as const).map((pm) => (
              <button
                key={pm}
                type="button"
                onClick={() => setPaymentMethod(pm)}
                className={`rounded-lg border px-4 py-2 text-xs font-semibold ${
                  paymentMethod === pm
                    ? "border-brand-500 bg-brand-50 text-brand-700"
                    : "border-gray-300 bg-white text-gray-700"
                }`}
              >
                {pm === "COD" ? "Cash on Delivery" : pm}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-3 rounded-lg border border-gray-200 bg-gray-50 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-gray-800">
            <ShieldCheck className="h-4 w-4 text-brand-500" />
            Explicit Order Confirmation Required
          </div>
          <label className="flex items-start gap-2.5 text-sm text-gray-800 cursor-pointer">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-gray-300 text-brand-500 focus:ring-brand-500"
            />
            <span>
              I confirm this order from <strong>{preview.restaurant.name}</strong> for{" "}
              <strong>{formatINR2(preview.total)}</strong> and have reviewed allergen notices.
            </span>
          </label>

          {preview.requires_high_value_confirm && (
            <label className="flex items-start gap-2.5 text-sm text-red-800 cursor-pointer rounded border border-red-200 bg-red-50 p-2.5">
              <input
                type="checkbox"
                checked={highValueConfirmed}
                onChange={(e) => setHighValueConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-red-300 text-red-600 focus:ring-red-500"
              />
              <span>
                <strong>High-value confirmation:</strong> This order exceeds ₹
                {preview.high_value_threshold}. I explicitly approve placing an order of{" "}
                <strong>{formatINR2(preview.total)}</strong>.
              </span>
            </label>
          )}
        </div>

        <button
          type="button"
          disabled={!canPlace}
          onClick={handlePlaceOrder}
          className="btn-primary w-full py-3 text-sm"
        >
          <CheckCircle2 className="h-4 w-4" />
          {placing ? "Placing Order..." : `Confirm & Place Order (${formatINR2(preview.total)})`}
        </button>
      </div>
    </div>
  );
}
