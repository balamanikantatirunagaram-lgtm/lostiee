"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell, LogOut, Menu, Search, ShieldCheck, Sparkles, User as UserIcon, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";
import { UNREAD_COUNT_EVENT } from "@/lib/notifications";

export function Navbar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [unread, setUnread] = useState(0);
  const [logoutError, setLogoutError] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
    if (!user) {
      setUnread(0);
      return;
    }
    const request = new AbortController();
    apiFetch("/api/notifications/unread-count", { signal: request.signal })
      .then((res) => setUnread(res.unread_count || 0))
      .catch(() => {});
    return () => request.abort();
  }, [user, pathname]);

  useEffect(() => {
    const update = (event: Event) => setUnread((event as CustomEvent<number>).detail);
    window.addEventListener(UNREAD_COUNT_EVENT, update);
    return () => window.removeEventListener(UNREAD_COUNT_EVENT, update);
  }, []);

  const isAdmin = user?.role === "campus_admin" || user?.role === "super_admin";

  const navLinks = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/investigations", label: "AI Detective" },
    { href: "/lost-items", label: "Lost Items" },
    { href: "/found-items", label: "Found Items" },
    { href: "/report-lost", label: "Report Lost" },
    { href: "/report-found", label: "Report Found" },
    { href: "/my-reports", label: "My Reports" },
    { href: "/recovery", label: "Recovery" },
  ];

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <button
            type="button"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav"
            onClick={() => setMobileOpen(!mobileOpen)}
            className="xl:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>

          <Link href="/" aria-label="Lost and Found Detective home" className="flex items-center gap-2.5 text-slate-900 font-semibold tracking-tight">
            <span className="w-8 h-8 rounded-lg bg-blue-600 text-white flex items-center justify-center" aria-hidden="true">
              <Search className="w-4 h-4" />
            </span>
            <span className="hidden sm:inline">Lost &amp; Found Detective</span>
          </Link>

          <nav aria-label="Primary navigation" className="hidden xl:flex items-center gap-1">
            {navLinks.map((item) => {
              const active = pathname === item.href || pathname.startsWith(item.href + "/");
              return (
                <Link
                  key={item.href}
                  aria-current={active ? "page" : undefined}
                  href={item.href}
                  className={`px-2 py-1.5 rounded-lg text-sm whitespace-nowrap font-medium transition-colors ${
                    active
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
            {isAdmin && (
              <Link
                href="/admin"
                className={`px-2 py-1.5 rounded-lg text-sm whitespace-nowrap font-medium transition-colors flex items-center gap-1 ${
                  pathname.startsWith("/admin")
                    ? "bg-blue-50 text-blue-700"
                    : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                Admin
              </Link>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/settings"
            className="px-2.5 py-1.5 rounded-lg text-xs font-medium text-slate-600 hover:bg-slate-100 hidden sm:inline-flex items-center gap-1"
          >
            <Sparkles className="w-3.5 h-3.5 text-blue-600" />
            Settings
          </Link>

          {user ? (
            <>
              <Link
                href="/notifications"
                className="relative p-2 rounded-lg text-slate-600 hover:bg-slate-100"
                title="Notifications"
                aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
              >
                <Bell className="w-4 h-4" />
                {unread > 0 && (
                  <span className="absolute top-1 right-1 w-4 h-4 rounded-full bg-blue-600 text-white text-[10px] font-semibold flex items-center justify-center">
                    {unread}
                  </span>
                )}
              </Link>

              <div className="hidden 2xl:flex items-center gap-2 pl-2 border-l border-slate-200">
                <div className="w-7 h-7 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center text-slate-700">
                  <UserIcon className="w-3.5 h-3.5" />
                </div>
                <div className="text-xs leading-tight">
                  <div className="font-medium text-slate-900">{user.full_name}</div>
                  <div className="text-slate-500 capitalize">{user.role.replace("_", " ")}</div>
                </div>
              </div>

              <button
                onClick={() => {
                  setLogoutError(false);
                  void logout().catch(() => setLogoutError(true));
                }}
                className="p-2 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </>
          ) : (
            <Link
              href="/login"
              className="px-3.5 py-1.5 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 transition-colors"
            >
              Sign in
            </Link>
          )}
        </div>
      </div>

      {logoutError && <p role="alert" className="px-4 py-2 text-sm text-rose-700">Sign-out failed. Please try again.</p>}

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <nav id="mobile-nav" aria-label="Mobile navigation" className="xl:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-1">
          {navLinks.map((item) => {
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                  aria-current={active ? "page" : undefined}
                href={item.href}
                className={`block px-3 py-2 rounded-lg text-sm font-medium ${
                  active ? "bg-blue-50 text-blue-700" : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
          {isAdmin && (
            <Link
              href="/admin"
              className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100"
            >
              Admin Command Center
            </Link>
          )}
          <Link
            href="/settings"
            className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            System Settings
          </Link>
        </nav>
      )}
    </header>
  );
}
