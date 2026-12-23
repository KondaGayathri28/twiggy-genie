"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { apiFetch, User } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const ALLERGEN_OPTIONS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function SignupPage() {
  const router = useRouter();
  const { loginWithToken } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [diet, setDiet] = useState<"veg" | "egg" | "nonveg" | "jain">("veg");
  const [allergies, setAllergies] = useState<string[]>([]);
  const [budget, setBudget] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const toggleAllergy = (a: string) => {
    setAllergies((prev) =>
      prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]
    );
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{ access_token: string; user: User }>("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify({
          name,
          email,
          password,
          diet_preference: diet,
          allergies,
          budget_limit: budget ? Number(budget) : null,
          default_city: city,
        }),
      });
      loginWithToken(res.access_token, res.user);
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Signup failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg py-8">
      <div className="card p-6 space-y-5">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Create your Twiggy Genie account</h1>
          <p className="mt-1 text-sm text-gray-600">
            Configure your dietary and allergen preferences so backend guardrails protect every order.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-gray-700">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                className="input-field"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Aarav Mehta"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-gray-700">City</label>
              <select
                className="input-field"
                value={city}
                onChange={(e) => setCity(e.target.value)}
              >
                {CITIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">Email</label>
            <input
              type="email"
              required
              className="input-field"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">
              Password (minimum 6 characters)
            </label>
            <input
              type="password"
              required
              minLength={6}
              className="input-field"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-gray-700">
                Dietary Preference
              </label>
              <select
                className="input-field"
                value={diet}
                onChange={(e) => setDiet(e.target.value as any)}
              >
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain</option>
                <option value="egg">Eggetarian</option>
                <option value="nonveg">Non-Vegetarian</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-gray-700">
                Budget Limit (₹, optional)
              </label>
              <input
                type="number"
                min={1}
                className="input-field"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="e.g. 400"
              />
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold text-gray-700">
              Allergies (strictly blocked on backend)
            </label>
            <div className="flex flex-wrap gap-2">
              {ALLERGEN_OPTIONS.map((a) => {
                const selected = allergies.includes(a);
                return (
                  <button
                    key={a}
                    type="button"
                    onClick={() => toggleAllergy(a)}
                    className={`rounded-full border px-3 py-1 text-xs font-medium capitalize transition-colors ${
                      selected
                        ? "border-red-400 bg-red-50 text-red-700"
                        : "border-gray-300 bg-white text-gray-700 hover:bg-gray-50"
                    }`}
                  >
                    {a.replace("_", " ")}
                  </button>
                );
              })}
            </div>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
            {submitting ? "Creating account..." : "Create Account"}
          </button>
        </form>

        <p className="text-center text-sm text-gray-600">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-brand-600 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
