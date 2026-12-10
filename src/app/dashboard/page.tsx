"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Bell, FileSearch, PlusCircle, PackageCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";
import { noticeLink, type InboxData } from "@/lib/notifications";

interface DashboardMatch {
  id: string;
  lost_item_name: string;
  last_known_location: string;
  overall_score: number;
  confidence_tier: string;
  status: string;
}

export default function StudentDashboardPage() {
  const { user, loading } = useAuth();
  const [mine, setMine] = useState<{ lost_reports: { id: string }[]; found_reports: { id: string }[] }>({
    lost_reports: [],
    found_reports: [],
  });
  const [inbox, setInbox] = useState<InboxData | null>(null);
  const [matches, setMatches] = useState<DashboardMatch[]>([]);
  const [hasLoadError, setHasLoadError] = useState(false);

  useEffect(() => {
    if (!user) {
      setInbox(null);
      setMatches([]);
      setMine({ lost_reports: [], found_reports: [] });
      setHasLoadError(false);
      return;
    }
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.allSettled([
      apiFetch<{ matches: DashboardMatch[] }>("/api/investigations", options),
      apiFetch<{ lost_reports: { id: string }[]; found_reports: { id: string }[] }>("/api/reports/mine", options),
      apiFetch<InboxData>("/api/notifications", options),
    ]).then(([investigations, reports, notifications]) => {
      if (controller.signal.aborted) return;
      if (investigations.status === "fulfilled") {
        setMatches(investigations.value.matches.filter((match) =>
          !["rejected", "recovered", "superseded"].includes(match.status)));
      }
      if (reports.status === "fulfilled") setMine(reports.value);
      if (notifications.status === "fulfilled") setInbox(notifications.value);
      setHasLoadError([investigations, reports, notifications].some((response) => response.status === "rejected"));
    });
    return () => controller.abort();
  }, [user]);

  if (loading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading workspace...</div>;
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">
            {user ? `Welcome back, ${user.full_name}` : "Student Investigation Hub"}
          </h1>
          <p className="text-sm text-slate-500">
            Track your lost &amp; found cases, active AI matches, and scheduled handovers.
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            href="/report-lost"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700"
          >
            <PlusCircle className="w-4 h-4" />
            Report Lost
          </Link>
          <Link
            href="/report-found"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-white border border-slate-300 text-slate-800 text-sm font-medium hover:bg-slate-50"
          >
            Report Found
          </Link>
        </div>
      </div>

      {!user && (
        <Card className="p-5 bg-blue-50/50 border-blue-200 flex items-center justify-between gap-4">
          <div className="text-sm text-slate-700">
            Sign in with a student or admin account to submit reports, verify ownership, and view personal notifications.
          </div>
          <Link
            href="/login"
            className="px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-medium whitespace-nowrap"
          >
            Sign in
          </Link>
        </Card>
      )}

      {hasLoadError && <p role="alert" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
        Some dashboard data could not load. Refresh the page to try again.
      </p>}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="p-5 space-y-1">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1.5">
            <FileSearch className="w-4 h-4 text-blue-600" />
            My Lost Reports
          </div>
          <div className="text-2xl font-semibold text-slate-900">{mine.lost_reports.length}</div>
        </Card>
        <Card className="p-5 space-y-1">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1.5">
            <PackageCheck className="w-4 h-4 text-emerald-600" />
            My Found Reports
          </div>
          <div className="text-2xl font-semibold text-slate-900">{mine.found_reports.length}</div>
        </Card>
        <Card className="p-5 space-y-1">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1.5">
            <Bell className="w-4 h-4 text-amber-600" />
            Unread notifications
          </div>
          <div className="text-2xl font-semibold text-slate-900">{inbox?.unread_count ?? "—"}</div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Active Potential Matches</h2>
            <Link href="/investigations" className="text-xs text-blue-600 hover:underline flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          <div className="space-y-3">
            {matches.slice(0, 4).map((m) => (
              <Link
                key={m.id}
                href={`/matches/${m.id}`}
                className="block p-3.5 rounded-xl border border-slate-200 hover:border-blue-300 hover:bg-slate-50 transition-colors"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-slate-900">{m.lost_item_name}</span>
                  <span className="text-sm font-semibold text-blue-600 tabular-nums">
                    {m.overall_score}%
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
                  <span>{m.last_known_location}</span>
                  <StatusBadge label={m.confidence_tier} />
                </div>
              </Link>
            ))}
            {matches.length === 0 && (
              <p className="text-sm text-slate-500">No potential matches detected yet.</p>
            )}
          </div>
        </Card>

        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Notifications</h2>
            <Link href="/notifications" className="text-xs text-blue-600 hover:underline flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          <div className="space-y-3">
            {inbox?.notifications.slice(0, 4).map((notice) => {
              const action = noticeLink(notice);
              return (
                <div key={notice.id} className="space-y-1 rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
                  <h3 className="text-sm font-medium text-slate-900">{notice.title}</h3>
                  <p className="text-xs text-slate-600">{notice.body}</p>
                  {action && <Link href={action.href} className="inline-block text-sm font-medium text-blue-800 hover:underline">
                    {action.label}
                  </Link>}
                </div>
              );
            })}
            {!inbox?.notifications.length && (
              <p className="text-sm text-slate-500">
                {user ? "No notifications yet." : "Sign in to view your notifications."}
              </p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
