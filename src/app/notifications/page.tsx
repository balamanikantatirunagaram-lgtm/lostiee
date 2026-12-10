"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Bell, Check } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";
import { noticeLink, UNREAD_COUNT_EVENT, type InboxData } from "@/lib/notifications";

export default function NotificationsPage() {
  const { user, loading } = useAuth();
  const [inbox, setInbox] = useState<InboxData | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    apiFetch<InboxData>("/api/notifications", { signal: controller.signal })
      .then(setInbox)
      .catch((err) => { if (!controller.signal.aborted) setError(err.message); });
    return () => controller.abort();
  }, [user, retry]);

  async function markRead(id?: string) {
    setBusy(true);
    setError("");
    try {
      const target = id ? `${encodeURIComponent(id)}/read` : "read-all";
      await apiFetch(`/api/notifications/${target}`, { method: "POST" });
      const next = await apiFetch<InboxData>("/api/notifications");
      setInbox(next);
      window.dispatchEvent(new CustomEvent(UNREAD_COUNT_EVENT, { detail: next.unread_count }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update notifications.");
    } finally {
      setBusy(false);
    }
  }

  if (!loading && !user) {
    return (
      <Card className="mx-auto max-w-md space-y-3 p-8 text-center">
        <h1 className="text-lg font-semibold">Sign in to view notifications</h1>
        <Link href="/login" className="inline-block rounded-lg bg-blue-700 px-4 py-2 text-sm text-white">
          Sign In
        </Link>
      </Card>
    );
  }

  const visible = inbox?.notifications.filter((notice) => !unreadOnly || !notice.is_read) ?? [];

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Notifications</h1>
          {inbox && <p role="status" className="text-sm text-slate-600">{inbox.unread_count} unread</p>}
        </div>
        {!!inbox?.unread_count && (
          <button type="button" disabled={busy} onClick={() => markRead()}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium">
            <Check className="h-4 w-4" aria-hidden="true" /> Mark all read
          </button>
        )}
      </header>

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-sm text-rose-800">
          <p role="alert">{error}</p>
          {!inbox && <button type="button" className="font-semibold underline"
            onClick={() => { setError(""); setRetry(retry + 1); }}>Try again</button>}
        </div>
      )}

      {!inbox && !error && <p role="status" className="text-sm text-slate-600">Loading notifications…</p>}
      {inbox && (
        <>
          <div className="flex gap-2" role="group" aria-label="Filter notifications">
            {[false, true].map((filter) => (
              <button type="button" key={String(filter)} aria-pressed={filter === unreadOnly} onClick={() => setUnreadOnly(filter)}
                className={`min-h-10 rounded-lg border px-3 text-sm font-medium ${filter === unreadOnly
                  ? "border-blue-300 bg-blue-50 text-blue-800" : "border-slate-300 bg-white"}`}>
                {filter ? "Unread" : "All"}
              </button>
            ))}
          </div>
          <ul className="space-y-3">
            {visible.map((notice) => {
              const link = noticeLink(notice);
              return (
                <li key={notice.id}>
                  <Card className={`flex flex-wrap items-start gap-3 p-4 sm:flex-nowrap ${notice.is_read ? "" : "border-blue-200"}`}>
                    <Bell className="mt-1 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
                    <div className="min-w-0 flex-1 space-y-1">
                      <h2 className="break-words text-sm font-semibold">{notice.title}</h2>
                      <p className="text-sm text-slate-700">{notice.body}</p>
                      <time dateTime={notice.created_at} className="block text-xs text-slate-600">
                        {new Date(notice.created_at).toLocaleString()}
                      </time>
                      {link && <Link href={link.href} className="inline-flex items-center gap-1 py-1 text-sm font-medium text-blue-800 underline-offset-2 hover:underline">
                        {link.label} <ArrowRight className="h-4 w-4" aria-hidden="true" />
                      </Link>}
                    </div>
                    {!notice.is_read && (
                      <button type="button" disabled={busy} onClick={() => markRead(notice.id)}
                        aria-label={`Mark as read: ${notice.title}`}
                        className="min-h-9 shrink-0 rounded-lg border border-slate-300 px-2.5 text-xs font-medium">Mark read</button>
                    )}
                  </Card>
                </li>
              );
            })}
          </ul>
          {!visible.length && <Card className="p-8 text-center text-sm text-slate-600">
            {unreadOnly ? "You’re caught up. No unread notifications." : "Case updates will appear here."}
          </Card>}
        </>
      )}
    </div>
  );
}
