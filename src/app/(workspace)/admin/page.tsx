"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, MapPin, ShieldCheck, Users } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { CampusMap } from "@/components/CampusMap";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function AdminDashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (user && (user.role === "campus_admin" || user.role === "super_admin")) {
      apiFetch("/api/admin/overview")
        .then(setData)
        .catch((err) => setError(err.message));
    }
  }, [user]);

  if (!user || (user.role !== "campus_admin" && user.role !== "super_admin")) {
    return (
      <Card className="p-8 max-w-md mx-auto text-center space-y-3">
        <ShieldCheck className="w-8 h-8 text-blue-600 mx-auto" />
        <h1 className="text-lg font-semibold">Campus Administrator Access Required</h1>
        <p className="text-xs text-slate-500">Sign in with a Campus Admin account to view analytics, heatmaps, and audit logs.</p>
        <Link href="/login" className="inline-block px-4 py-2 rounded-lg bg-blue-600 text-white text-sm">
          Sign In
        </Link>
      </Card>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Administrator Command Center</h1>
          <p className="text-sm text-slate-500">
            Campus hotspot analytics, disputed claim resolution, and audit history.
          </p>
        </div>
        {user?.role === "super_admin" && <Link
          href="/admin/users"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <Users className="w-4 h-4 text-blue-600" />
          User Management
        </Link>}
      </div>

      {error && <div role="alert" className="p-3 rounded-lg bg-rose-50 text-rose-700 text-sm">{error}</div>}

      {data && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="p-6 lg:col-span-2 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                  <MapPin className="w-4 h-4 text-blue-600" />
                  Campus Lost &amp; Found Spatial Map
                </h2>
                <span className="text-xs text-slate-500">Red: Lost • Blue: Found</span>
              </div>
              <CampusMap
                height="340px"
                points={(data.heatmap_points || []).map((p: any) => ({
                  id: p.id,
                  label: `${p.item_name} (${p.location})`,
                  latitude: p.latitude,
                  longitude: p.longitude,
                  type: p.type,
                  status: p.status,
                }))}
              />
            </Card>

            <Card className="p-6 space-y-4">
              <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                Disputed &amp; Flagged Cases
              </h2>
              <div className="space-y-3">
                {(data.disputed_cases || []).map((c: any) => (
                  <Link
                    key={c.id}
                    href={`/verification/${c.id}`}
                    className="block p-3 rounded-xl border border-amber-200 bg-amber-50/40 hover:bg-amber-50 space-y-1"
                  >
                    <div className="text-sm font-medium text-slate-900">
                      {c.lost_item_name} ↔ {c.found_item_name}
                    </div>
                    <div className="flex items-center justify-between text-xs text-slate-600">
                      <span>Score: {c.overall_score}%</span>
                      <StatusBadge label={c.status} />
                    </div>
                  </Link>
                ))}
                {(data.disputed_cases || []).length === 0 && (
                  <p className="text-sm text-slate-500">No disputed or flagged cases.</p>
                )}
              </div>
            </Card>
          </div>

          <Card className="p-6 space-y-4">
            <h2 id="audit-trail-heading" className="text-base font-semibold text-slate-900">Security &amp; Investigation Audit Trail</h2>
            <div role="region" aria-labelledby="audit-trail-heading" tabIndex={0} className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-4 font-medium">Action</th>
                    <th className="py-2 pr-4 font-medium">Resource</th>
                    <th className="py-2 pr-4 font-medium">Actor</th>
                    <th className="py-2 font-medium">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(data.audit_logs || []).slice(0, 15).map((log: any) => (
                    <tr key={log.id}>
                      <td className="py-2.5 pr-4 font-mono font-medium text-slate-900">{log.action}</td>
                      <td className="py-2.5 pr-4 text-slate-600">{log.resource_type}</td>
                      <td className="py-2.5 pr-4 text-slate-500 font-mono">{log.actor_user_id || "system"}</td>
                      <td className="py-2.5 text-slate-500">{new Date(log.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
