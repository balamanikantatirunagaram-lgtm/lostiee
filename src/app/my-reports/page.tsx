"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function MyReportsPage() {
  const { user } = useAuth();
  const [mine, setMine] = useState<{ lost_reports: any[]; found_reports: any[] }>({
    lost_reports: [],
    found_reports: [],
  });

  useEffect(() => {
    if (user) {
      apiFetch("/api/reports/mine").then(setMine).catch(() => {});
    }
  }, [user]);

  if (!user) {
    return (
      <Card className="p-8 max-w-md mx-auto text-center space-y-3">
        <h1 className="text-lg font-semibold">Sign in to view your reports</h1>
        <Link href="/login" className="inline-block px-4 py-2 rounded-lg bg-blue-600 text-white text-sm">
          Sign In
        </Link>
      </Card>
    );
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">My Reports</h1>
        <p className="text-sm text-slate-500">All lost and found items submitted under your account.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Lost Item Submissions</h2>
          <div className="space-y-3">
            {mine.lost_reports.map((r) => (
              <div key={r.id} className="p-4 rounded-xl border border-slate-200 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-900 text-sm">{r.item_name}</span>
                  <StatusBadge label={r.status} />
                </div>
                <div className="text-xs text-slate-500">
                  {r.category} • {r.last_known_location}
                </div>
              </div>
            ))}
            {mine.lost_reports.length === 0 && (
              <p className="text-sm text-slate-500">No lost item reports yet.</p>
            )}
          </div>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Found Item Submissions</h2>
          <div className="space-y-3">
            {mine.found_reports.map((r) => (
              <div key={r.id} className="p-4 rounded-xl border border-slate-200 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-900 text-sm">{r.item_name}</span>
                  <StatusBadge label={r.status} />
                </div>
                <div className="text-xs text-slate-500">
                  {r.detected_category} • {r.discovery_location}
                </div>
              </div>
            ))}
            {mine.found_reports.length === 0 && (
              <p className="text-sm text-slate-500">No found item reports yet.</p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
