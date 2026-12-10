"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, Mail, Shield, User } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

function destination(role: string) {
  const next = new URLSearchParams(window.location.search).get("next");
  if (next === "/report-lost" || next === "/report-found") return next;
  return role === "student" ? "/dashboard" : "/admin";
}

export default function LoginPage() {
  const router = useRouter();
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register" | "forgot">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [studentId, setStudentId] = useState("");
  const [department, setDepartment] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [showDemo, setShowDemo] = useState(false);

  useEffect(() => {
    apiFetch<{ demo_mode: boolean }>("/api/settings")
      .then(({ demo_mode }) => setShowDemo(demo_mode))
      .catch(() => {});
  }, []);

  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        const u = await login(email, password);
        router.push(destination(u.role));
      } else if (mode === "register") {
        await register({ email, password, full_name: fullName, student_id: studentId, department });
        router.push(destination("student"));
      } else {
        const res = await apiFetch("/api/auth/forgot-password", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        setMessage(res.message);
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPw: string) => {
    setError("");
    setSubmitting(true);
    try {
      const u = await login(demoEmail, demoPw);
      router.push(destination(u.role));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto space-y-6 py-6">
      <Card className="p-6 sm:p-8 space-y-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold text-slate-900">
            {mode === "login"
              ? "Sign in to Detective"
              : mode === "register"
              ? "Student Registration"
              : "Reset Password"}
          </h1>
          <p className="text-sm text-slate-500">
            Access your campus investigations, notifications, and recovery handovers.
          </p>
        </div>

        <div className="flex rounded-lg bg-slate-100 p-1 text-xs font-medium">
          {(["login", "register", "forgot"] as const).map((m) => (
            <button
              key={m}
              aria-pressed={m === mode}
              type="button"
              onClick={() => {
                setMode(m);
                setError("");
                setMessage("");
              }}
              className={`flex-1 py-1.5 rounded-md capitalize transition-colors ${
                mode === m ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"
              }`}
            >
              {m === "forgot" ? "Forgot Password" : m}
            </button>
          ))}
        </div>

        {error && (
          <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
            {error}
          </div>
        )}
        {message && (
          <div role="status" className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm">
            {message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label htmlFor="full-name" className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                <div className="relative">
                  <User className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input id="full-name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Chen"
                    className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="student-id" className="block text-xs font-medium text-slate-700 mb-1">Student ID</label>
                  <input id="student-id"
                    value={studentId}
                    onChange={(e) => setStudentId(e.target.value)}
                    placeholder="NBU-2026-1042"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label htmlFor="department" className="block text-xs font-medium text-slate-700 mb-1">Department</label>
                  <input id="department"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    placeholder="Computer Science"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label htmlFor="campus-email" className="block text-xs font-medium text-slate-700 mb-1">Campus Email</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input id="campus-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@northbridge.edu"
                className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          {mode !== "forgot" && (
            <div>
              <label htmlFor="password" className="block text-xs font-medium text-slate-700 mb-1">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input id="password"
                  type="password"
                  minLength={mode === "register" ? 8 : undefined}
                  autoComplete={mode === "register" ? "new-password" : "current-password"}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {submitting
              ? "Processing..."
              : mode === "login"
              ? "Sign In"
              : mode === "register"
              ? "Create Student Account"
              : "Send Reset Link"}
          </button>
        </form>
      </Card>

      {showDemo && <Card className="p-5 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-700 uppercase tracking-wider">
          <Shield className="w-3.5 h-3.5 text-blue-600" />
          Demo Campus Accounts
        </div>
        <div className="grid grid-cols-1 gap-2">
          <button
            type="button"
            onClick={() => quickLogin("alex.chen@northbridge.edu", "Detective123!")}
            className="text-left px-3 py-2 rounded-lg border border-slate-200 hover:bg-slate-50 text-xs flex items-center justify-between"
          >
            <span>
              <strong className="text-slate-900">Student (Owner):</strong>{" "}
              <span className="text-slate-500">alex.chen@northbridge.edu</span>
            </span>
            <span className="text-blue-600 font-medium">Sign in</span>
          </button>
          <button
            type="button"
            onClick={() => quickLogin("maya.patel@northbridge.edu", "Detective123!")}
            className="text-left px-3 py-2 rounded-lg border border-slate-200 hover:bg-slate-50 text-xs flex items-center justify-between"
          >
            <span>
              <strong className="text-slate-900">Student (Finder):</strong>{" "}
              <span className="text-slate-500">maya.patel@northbridge.edu</span>
            </span>
            <span className="text-blue-600 font-medium">Sign in</span>
          </button>
          <button
            type="button"
            onClick={() => quickLogin("security.admin@northbridge.edu", "Admin123!")}
            className="text-left px-3 py-2 rounded-lg border border-slate-200 hover:bg-slate-50 text-xs flex items-center justify-between"
          >
            <span>
              <strong className="text-slate-900">Campus Admin:</strong>{" "}
              <span className="text-slate-500">security.admin@northbridge.edu</span>
            </span>
            <span className="text-blue-600 font-medium">Sign in</span>
          </button>
        </div>
      </Card>}
    </div>
  );
}
