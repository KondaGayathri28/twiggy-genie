"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  MapPin,
  Package,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { apiFetch, formatINR2, OrderRecord } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

function OrdersInner() {
  const { user, loading: authLoading } = useAuth();
  const searchParams = useSearchParams();
  const placedOrderId = searchParams.get("placed");

  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ orders: OrderRecord[] }>("/api/orders");
      setOrders(res.orders);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (!authLoading) loadOrders();
  }, [authLoading, loadOrders]);

  const handleCancel = async (orderId: string) => {
    if (!window.confirm(`Cancel order ${orderId}?`)) return;
    setBusyId(orderId);
    setError(null);
    try {
      await apiFetch<OrderRecord>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason: "Cancelled by user from order tracking page." }),
      });
      await loadOrders();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  if (authLoading || loading) {
    return <div className="py-12 text-center text-sm text-gray-500">Loading orders...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg py-12">
        <div className="card p-6 text-center space-y-4">
          <Package className="mx-auto h-10 w-10 text-brand-500" />
          <h1 className="text-xl font-bold text-gray-900">Sign in to track your orders</h1>
          <Link href="/login" className="btn-primary">Login</Link>
        </div>
      </div>
    );
  }

  const statusColor = (status: string) => {
    if (status === "CANCELLED") return "bg-red-100 text-red-700";
    if (status === "DELIVERED") return "bg-green-100 text-green-700";
    return "bg-brand-100 text-brand-700";
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Order Tracking</h1>
          <p className="text-sm text-gray-600">View live status, items, ETA, and cancel eligible orders.</p>
        </div>
        <button onClick={loadOrders} className="btn-secondary text-xs">
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      {placedOrderId && (
        <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-800">
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          Order <strong>{placedOrderId}</strong> has been placed successfully!
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertTriangle className="h-4 w-4" />
          {error}
        </div>
      )}

      {orders.length === 0 ? (
        <div className="card p-10 text-center space-y-3">
          <Package className="mx-auto h-10 w-10 text-gray-400" />
          <p className="text-sm font-medium text-gray-700">You haven&apos;t placed any orders yet.</p>
          <Link href="/restaurants" className="btn-primary">Order Now</Link>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <div key={order.order_id} className="card p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-gray-100 pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold text-gray-900">
                      {order.order_id}
                    </span>
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${statusColor(order.status)}`}>
                      {order.status}
                    </span>
                  </div>
                  <div className="text-sm font-medium text-gray-800 mt-1">
                    {order.restaurant_name} ({order.restaurant_id})
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-base font-bold text-gray-900">{formatINR2(order.total)}</div>
                  <div className="text-xs text-gray-500">{order.payment_method}</div>
                </div>
              </div>

              <div className="space-y-1 text-sm text-gray-700">
                {order.items.map((item) => (
                  <div key={item.dish_id} className="flex justify-between">
                    <span>
                      {item.quantity} &times; {item.name}
                    </span>
                    <span>{formatINR2(item.line_total)}</span>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-gray-100 pt-3 text-xs text-gray-500">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" /> {order.address}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5" /> ETA: {order.eta_minutes} min
                  </span>
                </div>

                {order.can_cancel && (
                  <button
                    onClick={() => handleCancel(order.order_id)}
                    disabled={busyId === order.order_id}
                    className="btn-danger text-xs"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    {busyId === order.order_id ? "Cancelling..." : "Cancel Order"}
                  </button>
                )}
              </div>

              {order.status_history.length > 0 && (
                <div className="rounded-lg bg-gray-50 p-3 space-y-1">
                  <div className="text-[11px] font-semibold uppercase text-gray-500">Timeline</div>
                  {order.status_history.map((h, i) => (
                    <div key={i} className="flex justify-between text-xs text-gray-600">
                      <span>
                        <strong>{h.status}</strong> &mdash; {h.note}
                      </span>
                      <span className="text-gray-400">
                        {new Date(h.timestamp).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function OrdersPage() {
  return (
    <Suspense fallback={<div className="py-12 text-center text-sm text-gray-500">Loading orders...</div>}>
      <OrdersInner />
    </Suspense>
  );
}
