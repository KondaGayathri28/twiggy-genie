"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Send,
  ShieldCheck,
  User as UserIcon,
  Wrench,
} from "lucide-react";
import { AIStatus, apiFetch, HealthResponse } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

interface ToolCallLog {
  tool: string;
  arguments: Record<string, any>;
  result_summary?: string;
}

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls?: ToolCallLog[];
  latency_ms?: number;
}

function ChatInner() {
  const { user, loading, refreshCartCount } = useAuth();
  const searchParams = useSearchParams();
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    apiFetch<AIStatus>("/api/chat/status")
      .then((st) => {
        if (!cancelled) setAiStatus(st);
      })
      .catch(() =>
        apiFetch<HealthResponse>("/health")
          .then((h) => {
            if (!cancelled && h.ai) {
              setAiStatus({ ...h.ai, mcp_endpoint: h.mcp_endpoint });
            }
          })
          .catch(() => {
            if (!cancelled) setAiStatus(null);
          })
      )
      .finally(() => {
        if (!cancelled) setStatusLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const q = searchParams.get("q");
    if (q) setInput(q);
  }, [searchParams]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const sendMessage = async (text: string) => {
    if (!text.trim() || sending || !user) return;
    setError(null);
    const userMsg: Message = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text.trim(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setSending(true);
    try {
      const res = await apiFetch<{
        session_id: string;
        reply: string;
        ai_configured: boolean;
        ai_status?: string | null;
        error_code?: string | null;
        provider: string | null;
        model: string | null;
        tool_calls: ToolCallLog[];
        latency_ms: number;
      }>("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          message: text.trim(),
          session_id: sessionId,
        }),
      });
      setSessionId(res.session_id);
      if (res.error_code && res.error_code !== "key_needed") {
        setError(res.reply);
      }
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.reply,
          tool_calls: res.tool_calls,
          latency_ms: res.latency_ms,
        },
      ]);
      await refreshCartCount();
    } catch (err: any) {
      setError(err.message || "Failed to send message.");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  if (loading) {
    return <div className="py-12 text-center text-sm text-gray-500">Loading...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg py-12">
        <div className="card p-6 text-center space-y-4">
          <Bot className="mx-auto h-10 w-10 text-brand-500" />
          <h1 className="text-xl font-bold text-gray-900">Sign in to chat with Genie AI</h1>
          <p className="text-sm text-gray-600">
            Genie uses authenticated MCP tools scoped to your account, dietary preferences,
            allergies, cart, and orders.
          </p>
          <div className="flex justify-center gap-3">
            <Link href="/login" className="btn-primary">Login</Link>
            <Link href="/signup" className="btn-secondary">Create Account</Link>
          </div>
        </div>
      </div>
    );
  }

  const starterPrompts = [
    "order something spicy under 300 that arrives in 30 minutes",
    "get me a light jain lunch",
    "I want prawn curry",
    "show my cart",
  ];

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-gray-900">
            <Bot className="h-6 w-6 text-brand-500" />
            Genie AI Assistant
          </h1>
          <p className="text-xs text-gray-500">
            Conversational ordering over MCP Streamable HTTP &middot; Diet:{" "}
            <strong className="uppercase">{user.diet_preference}</strong> &middot; Allergies:{" "}
            <strong>{user.allergies.length ? user.allergies.join(", ") : "none"}</strong>
          </p>
        </div>

        <div className="flex items-center gap-2">
          {statusLoading ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Checking AI...
            </span>
          ) : !aiStatus ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-3 py-1 text-xs font-medium text-red-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Backend Unavailable
            </span>
          ) : aiStatus.status === "ready" || (aiStatus.configured && aiStatus.key_valid !== false) ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-green-100 px-3 py-1 text-xs font-medium text-green-800">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {aiStatus.provider?.toUpperCase()} &middot; {aiStatus.model}
            </span>
          ) : aiStatus.status === "invalid_key" ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-3 py-1 text-xs font-medium text-red-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Invalid GEMINI_API_KEY
            </span>
          ) : aiStatus.status === "model_not_found" ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-3 py-1 text-xs font-medium text-red-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Gemini Model Not Found
            </span>
          ) : aiStatus.status === "quota_exceeded" ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Gemini Quota Exceeded
            </span>
          ) : aiStatus.status === "unreachable" ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Gemini API Unreachable
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              AI API Key Needed
            </span>
          )}
          <button
            type="button"
            onClick={() => {
              setSessionId(null);
              setMessages([]);
              setError(null);
            }}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            New Chat
          </button>
        </div>
      </div>

      {!statusLoading && aiStatus && !aiStatus.configured && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 space-y-1">
          <div className="font-semibold">AI configuration required for live LLM tool calling</div>
          <p>
            {aiStatus.message ||
              `Set GEMINI_API_KEY in ${aiStatus.env_file || "backend environment variables"} and restart the backend service.`}{" "}
            Never put API keys in frontend files. No fake chatbot responses are generated; ordinary
            browsing, cart, preview, and ordering continue to work normally.
          </p>
        </div>
      )}

      {!statusLoading && !aiStatus && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-900 space-y-1">
          <div className="font-semibold">Unable to reach backend AI status endpoint</div>
          <p>Check that the backend service is running and reachable from this frontend origin.</p>
        </div>
      )}

      {aiStatus?.configured && aiStatus?.key_valid === false && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-900 space-y-1">
          <div className="font-semibold">Gemini API configuration error</div>
          <p>{aiStatus.message}</p>
        </div>
      )}

      {aiStatus?.configured && aiStatus?.status === "unreachable" && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 space-y-1">
          <div className="font-semibold">Unable to verify Gemini API key</div>
          <p>{aiStatus.message}</p>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="card flex min-h-[460px] max-h-[65vh] flex-col">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center space-y-4 py-10 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-100 text-brand-600">
                <ShieldCheck className="h-6 w-6" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-semibold text-gray-900">
                  How can Genie help you order today?
                </p>
                <p className="max-w-md text-xs text-gray-500">
                  Genie calls the 8 authenticated MCP tools directly and always asks for your
                  explicit confirmation before placing any order.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2 max-w-xl">
                {starterPrompts.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => setInput(p)}
                    className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1.5 text-xs text-gray-700 hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {m.role === "assistant" && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-100 text-brand-600">
                    <Bot className="h-4 w-4" />
                  </div>
                )}
                <div
                  className={`max-w-[82%] space-y-2 rounded-xl px-4 py-3 text-sm ${
                    m.role === "user"
                      ? "bg-brand-500 text-white"
                      : "border border-gray-200 bg-gray-50 text-gray-900"
                  }`}
                >
                  <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                  {m.tool_calls && m.tool_calls.length > 0 && (
                    <div className="mt-2 space-y-1 border-t border-gray-200 pt-2">
                      <div className="flex items-center gap-1 text-[11px] font-semibold text-gray-600">
                        <Wrench className="h-3 w-3" />
                        MCP Tools Executed ({m.tool_calls.length})
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {m.tool_calls.map((tc, idx) => (
                          <span
                            key={idx}
                            className="rounded bg-white px-2 py-0.5 font-mono text-[11px] text-brand-700 border border-brand-200"
                            title={JSON.stringify(tc.arguments)}
                          >
                            {tc.tool}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {typeof m.latency_ms === "number" && m.latency_ms > 0 && (
                    <div className="text-[10px] text-gray-400">
                      Response latency: {m.latency_ms.toFixed(0)} ms
                    </div>
                  )}
                </div>
                {m.role === "user" && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gray-200 text-gray-700">
                    <UserIcon className="h-4 w-4" />
                  </div>
                )}
              </div>
            ))
          )}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-gray-500">
              <Bot className="h-4 w-4 animate-pulse text-brand-500" />
              Genie is thinking and invoking MCP tools...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form onSubmit={handleSubmit} className="border-t border-gray-200 p-3 flex gap-2">
          <input
            type="text"
            className="input-field flex-1"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Genie for restaurants, menus, cart updates, order previews, or tracking..."
            disabled={sending}
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="btn-primary px-4"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </form>
      </div>
    </div>
  );
}

export default function ChatPage() {
  return (
    <Suspense fallback={<div className="py-12 text-center text-sm text-gray-500">Loading chat...</div>}>
      <ChatInner />
    </Suspense>
  );
}
