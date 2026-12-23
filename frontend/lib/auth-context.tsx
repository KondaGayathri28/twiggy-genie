"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, CartResponse, getStoredToken, setStoredToken, User } from "./api";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  cartCount: number;
  refreshUser: () => Promise<void>;
  refreshCartCount: () => Promise<void>;
  loginWithToken: (token: string, user: User) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [cartCount, setCartCount] = useState(0);

  const refreshCartCount = useCallback(async () => {
    const t = getStoredToken();
    if (!t) {
      setCartCount(0);
      return;
    }
    try {
      const cart = await apiFetch<CartResponse>("/api/cart");
      setCartCount(cart.item_count || 0);
    } catch {
      setCartCount(0);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const t = getStoredToken();
    if (!t) {
      setUser(null);
      setToken(null);
      setCartCount(0);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<User>("/api/auth/me");
      setUser(me);
      setToken(t);
      await refreshCartCount();
    } catch {
      setStoredToken(null);
      setUser(null);
      setToken(null);
      setCartCount(0);
    } finally {
      setLoading(false);
    }
  }, [refreshCartCount]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const loginWithToken = useCallback(
    (newToken: string, newUser: User) => {
      setStoredToken(newToken);
      setToken(newToken);
      setUser(newUser);
      refreshCartCount();
    },
    [refreshCartCount]
  );

  const logout = useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setUser(null);
    setCartCount(0);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        cartCount,
        refreshUser,
        refreshCartCount,
        loginWithToken,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
