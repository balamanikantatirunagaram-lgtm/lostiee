"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bell, Check } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function NotificationsPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<any[]>([]);

  const load = () => {
    apiFetch("/api/notifications")
      .then((d) => setItems(d.notifications || []))
      .catch(() => {});
  };

  useEffect(() => {
    if (user) load();
  }, [user]);

  const markRead = async (id: string) => {
    await apiFetch(`/api/notifications/${id}/read`, { method: "POST" });
    load();
  };

  const markAll = async () => {
    await apiFetch("/api/notifications/read-all", { method: "POST" });
    load();
  };

  if (!user) {
    return (
      <Card className="p-8 max-w-md mx-auto text-center space-y-3">
        <h1 className="text-lg font-semibold">Sign in to view notifications</h1>
        <Link href="/login" className="inline-block px-4 py-2 rounded-lg bg-blue-600 text-white text-sm">
          Sign In
        </Link>
      </Card>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-500">
            Deduplicated match alerts, verification updates, and security notices.
          </p>
        </div>
        {items.length > 0 && (
          <button
            onClick={markAll}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Check className="w-3.5 h-3.5" />
            Mark all read
          </button>
        )}
      </div>

      <div className="space-y-3">
        {items.map((n) => (
          <Card
            key={n.id}
            className={`p-4 flex items-start justify-between gap-4 ${
              n.is_read ? "opacity-75" : "border-blue-200 bg-blue-50/20"
            }`}
          >
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-600 flex items-center justify-center shrink-0 mt-0.5">
                <Bell className="w-4 h-4" />
              </div>
              <div className="space-y-1">
                <div className="text-sm font-semibold text-slate-900">{n.title}</div>
                <p className="text-xs text-slate-600">{n.body}</p>
                {n.match_id && (
                  <Link
                    href={`/matches/${n.match_id}`}
                    className="inline-block text-xs font-medium text-blue-600 hover:underline pt-1"
                  >
                    Open Match Details →
                  </Link>
                )}
              </div>
            </div>
            {!n.is_read && (
              <button
                onClick={() => markRead(n.id)}
                className="text-xs text-slate-500 hover:text-slate-900 shrink-0"
              >
                Mark read
              </button>
            )}
          </Card>
        ))}
        {items.length === 0 && (
          <Card className="p-8 text-center text-sm text-slate-500">No notifications yet.</Card>
        )}
      </div>
    </div>
  );
}
