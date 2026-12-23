"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { CheckCircle2, MapPin, Plus, Trash2, User as UserIcon } from "lucide-react";
import { Address, apiFetch, User } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const ALLERGEN_OPTIONS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function ProfilePage() {
  const { user, loading, refreshUser } = useAuth();
  const [name, setName] = useState("");
  const [diet, setDiet] = useState<"veg" | "egg" | "nonveg" | "jain">("veg");
  const [allergies, setAllergies] = useState<string[]>([]);
  const [budget, setBudget] = useState("");
  const [city, setCity] = useState("Bengaluru");

  const [addrLabel, setAddrLabel] = useState("Home");
  const [addrStreet, setAddrStreet] = useState("");
  const [addrCity, setAddrCity] = useState("Bengaluru");

  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user) {
      setName(user.name);
      setDiet(user.diet_preference);
      setAllergies(user.allergies || []);
      setBudget(user.budget_limit ? String(user.budget_limit) : "");
      setCity(user.default_city || "Bengaluru");
      setAddrCity(user.default_city || "Bengaluru");
    }
  }, [user]);

  const toggleAllergy = (a: string) => {
    setAllergies((prev) =>
      prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]
    );
  };

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    setError(null);
    try {
      await apiFetch<User>("/api/profile", {
        method: "PUT",
        body: JSON.stringify({
          name,
          diet_preference: diet,
          allergies,
          budget_limit: budget ? Number(budget) : 0,
          default_city: city,
        }),
      });
      await refreshUser();
      setMsg("Profile and safety preferences updated.");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleAddAddress = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      await apiFetch<Address>("/api/profile/addresses", {
        method: "POST",
        body: JSON.stringify({
          label: addrLabel,
          street_address: addrStreet,
          city: addrCity,
          is_default: (user?.addresses?.length || 0) === 0,
        }),
      });
      setAddrStreet("");
      await refreshUser();
      setMsg("Delivery address saved.");
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleDeleteAddress = async (id: number) => {
    try {
      await apiFetch(`/api/profile/addresses/${id}`, { method: "DELETE" });
      await refreshUser();
    } catch (err: any) {
      setError(err.message);
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-sm text-gray-500">Loading profile...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg py-12">
        <div className="card p-6 text-center space-y-4">
          <UserIcon className="mx-auto h-10 w-10 text-brand-500" />
          <h1 className="text-xl font-bold text-gray-900">Sign in to manage your profile</h1>
          <Link href="/login" className="btn-primary">Login</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Profile &amp; Safety Preferences</h1>
        <p className="text-sm text-gray-600">{user.email}</p>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-2 text-sm text-green-800">
          <CheckCircle2 className="h-4 w-4" />
          {msg}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSaveProfile} className="card p-6 space-y-4">
        <h2 className="font-bold text-gray-900">Dietary &amp; Allergy Settings</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">Name</label>
            <input
              type="text"
              className="input-field"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">Default City</label>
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
              min={0}
              className="input-field"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="No limit"
            />
          </div>
        </div>

        <div>
          <label className="mb-2 block text-xs font-semibold text-gray-700">Allergies</label>
          <div className="flex flex-wrap gap-2">
            {ALLERGEN_OPTIONS.map((a) => {
              const selected = allergies.includes(a);
              return (
                <button
                  key={a}
                  type="button"
                  onClick={() => toggleAllergy(a)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium capitalize ${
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

        <button type="submit" disabled={saving} className="btn-primary">
          {saving ? "Saving..." : "Save Preferences"}
        </button>
      </form>

      {/* Addresses */}
      <div className="card p-6 space-y-4">
        <h2 className="font-bold text-gray-900">Delivery Addresses</h2>

        {user.addresses.length === 0 ? (
          <p className="text-sm text-gray-500">No saved addresses yet. City center coordinates are used for ETA until you add one.</p>
        ) : (
          <div className="space-y-2">
            {user.addresses.map((addr) => (
              <div
                key={addr.id}
                className="flex items-center justify-between rounded-lg border border-gray-200 p-3 text-sm"
              >
                <div className="flex items-start gap-2">
                  <MapPin className="mt-0.5 h-4 w-4 text-brand-500 shrink-0" />
                  <div>
                    <div className="font-semibold text-gray-900">
                      {addr.label}{" "}
                      {addr.is_default && (
                        <span className="ml-1 rounded bg-brand-100 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700">
                          Default
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-gray-600">
                      {addr.street_address}, {addr.city}
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => handleDeleteAddress(addr.id)}
                  className="text-gray-400 hover:text-red-600"
                  title="Delete address"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleAddAddress} className="grid gap-3 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <input
            type="text"
            required
            className="input-field"
            placeholder="Label (Home/Office)"
            value={addrLabel}
            onChange={(e) => setAddrLabel(e.target.value)}
          />
          <input
            type="text"
            required
            className="input-field sm:col-span-2"
            placeholder="Street address"
            value={addrStreet}
            onChange={(e) => setAddrStreet(e.target.value)}
          />
          <select
            className="input-field"
            value={addrCity}
            onChange={(e) => setAddrCity(e.target.value)}
          >
            {CITIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <button type="submit" className="btn-secondary sm:col-span-4 w-fit">
            <Plus className="h-4 w-4" /> Add Address
          </button>
        </form>
      </div>
    </div>
  );
}
