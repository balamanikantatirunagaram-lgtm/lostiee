"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { ApiError, apiFetch } from "@/lib/api";

export interface AuthUser {
  id: string;
  email: string;
  role: "student" | "campus_admin" | "super_admin";
  full_name: string;
  student_id?: string | null;
  department?: string | null;
  campus_id?: string | null;
  phone?: string | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    student_id?: string;
    department?: string;
  }) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    try {
      const res = await apiFetch("/api/auth/me");
      setUser({
        id: res.user.id,
        email: res.user.email,
        role: res.user.role,
        full_name: res.profile?.full_name || res.user.email,
        student_id: res.profile?.student_id,
        department: res.profile?.department,
        campus_id: res.profile?.campus_id,
      });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    localStorage.removeItem("detective_token");
    void refresh();
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiFetch("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setUser(res.user);
    return res.user;
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    student_id?: string;
    department?: string;
  }) => {
    const res = await apiFetch("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setUser(res.user);
    return res.user;
  };

  const logout = async () => {
    await apiFetch("/api/auth/logout", { method: "POST" });
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
