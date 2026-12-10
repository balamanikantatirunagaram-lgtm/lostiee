"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CalendarDays, CheckCircle2, Copy, KeyRound, PackageCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";
import { localDateTimeValue } from "@/lib/reports";

interface RecoveryRecord {
  id: string;
  match_id: string;
  item_name: string;
  status: string;
  handover_code?: string;
  owner_confirmed: boolean | number;
  finder_or_authority_confirmed: boolean | number;
  can_manage: boolean;
  can_confirm_owner: boolean;
  custody_location: string;
  scheduled_handover_at: string | null;
}

export default function RecoveryTrackingPage() {
  const { user, loading } = useAuth();
  const [records, setRecords] = useState<RecoveryRecord[] | null>(null);
  const [codeInputs, setCodeInputs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = async (signal?: AbortSignal) => {
    const data = await apiFetch<{ records: RecoveryRecord[] }>("/api/recovery", { signal });
    setRecords(data.records);
  };

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    load(controller.signal).catch((err) => {
      if (!controller.signal.aborted) setError(err.message);
    });
    return () => controller.abort();
  }, [user]);

  useEffect(() => {
    if (!records || !window.location.hash.startsWith("#handover-")) return;
    document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ block: "start" });
  }, [records]);

  async function copyCode(code: string) {
    setError("");
    setNotice("");
    try {
      await navigator.clipboard.writeText(code);
      setNotice("Handover code copied.");
    } catch {
      setError("Clipboard access is unavailable. Select and copy the code from the card.");
    }
  }

  const confirmHandover = async (matchId: string, role: "owner" | "authority") => {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const confirmation = await apiFetch<{ status: string }>(`/api/recovery/${matchId}/confirm`, {
        method: "POST",
        body: JSON.stringify({ role, handover_code: codeInputs[matchId] || "" }),
      });
      await load();
      setCodeInputs((previous) => ({ ...previous, [matchId]: "" }));
      setNotice(confirmation.status === "Recovered" ? "Both confirmations received. Item recovered." : "Confirmation saved.");
    } catch (err: any) {
      setError(err.message || "Confirmation failed");
    } finally {
      setBusy(false);
    }
  };

  const schedule = async (event: React.FormEvent<HTMLFormElement>, matchId: string) => {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await apiFetch(`/api/recovery/${matchId}/schedule`, {
        method: "POST",
        body: JSON.stringify({
          custody_location: fields.get("custody"),
          scheduled_handover_at: new Date(String(fields.get("when"))).toISOString(),
        }),
      });
      await load();
      setNotice("The handover appointment is saved and the owner has been notified.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scheduling failed");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <p role="status">Loading recovery records…</p>;

  if (!user) {
    return (
      <Card className="p-8 max-w-md mx-auto text-center space-y-3">
        <h1 className="text-lg font-semibold">Sign in to track item recovery</h1>
        <Link href="/login" className="inline-block px-4 py-2 rounded-lg bg-blue-600 text-white text-sm">
          Sign In
        </Link>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Recovery Coordination</h1>
        <p className="text-sm text-slate-500">
          Find your pickup details and confirm when the item has changed hands.
        </p>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      {notice && <p role="status" className="rounded-lg bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{notice}</p>}
      {!records && !error && <p role="status" className="text-sm text-slate-600">Loading handovers…</p>}
      <div className="space-y-4">
        {records?.map((rec) => (
          <div key={rec.id} id={`handover-${rec.match_id}`} className="scroll-mt-24">
          <Card className="p-4 sm:p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <div className="flex items-center gap-2">
                <PackageCheck className="w-5 h-5 text-blue-600" />
                <h2 className="text-base font-semibold text-slate-900">{rec.item_name}</h2>
              </div>
              <StatusBadge label={rec.status} />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs text-slate-600">
              <div>
                <span className="text-slate-600 block">Custody Desk</span>
                <strong className="text-slate-800">{rec.custody_location}</strong>
              </div>
              {rec.handover_code && <div>
                <span className="text-slate-600 block">Handover Code</span>
                <strong className="text-blue-600 font-mono text-sm inline-flex items-center gap-1">
                  <KeyRound className="w-3.5 h-3.5" />
                  {rec.handover_code}
                </strong>
                <button type="button" onClick={() => copyCode(rec.handover_code!)}
                  className="ml-2 inline-flex min-h-8 items-center gap-1 text-xs font-semibold text-blue-800">
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" /> Copy code
                </button>
              </div>}
              <div>
                <span className="text-slate-600 block">Dual Confirmation</span>
                <span>
                  Owner: {rec.owner_confirmed ? "Confirmed" : "Pending"} • Authority:{" "}
                  {rec.finder_or_authority_confirmed ? "Confirmed" : "Pending"}
                </span>
              </div>
            </div>

            {rec.status === "Awaiting Handover" && (
              <div className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
                <CalendarDays className="h-4 w-4 shrink-0 text-blue-800" aria-hidden="true" />
                {rec.scheduled_handover_at
                  ? <time dateTime={rec.scheduled_handover_at}>{new Date(rec.scheduled_handover_at).toLocaleString()}</time>
                  : "An appointment has yet to be scheduled."}
              </div>
            )}

            {rec.can_manage && rec.status === "Awaiting Handover" && !rec.owner_confirmed && !rec.finder_or_authority_confirmed && (
              <form onSubmit={(event) => schedule(event, rec.match_id)} className="flex flex-wrap items-end gap-3">
                <label className="grid gap-1 text-sm">
                  Custody desk
                  <input name="custody" required minLength={2} maxLength={200} defaultValue={rec.custody_location}
                    className="rounded border border-slate-300 px-2 py-1" />
                </label>
                <label className="grid gap-1 text-sm">
                  Handover date and time
                  <input name="when" required type="datetime-local" min={localDateTimeValue()} className="rounded border border-slate-300 px-2 py-1" />
                </label>
                <button disabled={busy} className="rounded bg-blue-700 px-3 py-2 text-sm text-white">{rec.scheduled_handover_at ? "Reschedule handover" : "Schedule handover"}</button>
              </form>
            )}

            {rec.status === "Awaiting Handover" && (
              (rec.can_manage && !rec.finder_or_authority_confirmed) || (rec.can_confirm_owner && !rec.owner_confirmed)
            ) && (
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
                <input
                  aria-label={`Handover verification code for ${rec.item_name}`}
                  maxLength={40}
                  value={codeInputs[rec.match_id] || ""}
                  onChange={(e) => setCodeInputs({ ...codeInputs, [rec.match_id]: e.target.value })}
                  placeholder="Enter handover code (e.g., NBU-...)"
                  className="px-3 py-1.5 border border-slate-300 rounded-lg text-xs font-mono"
                />
                <button
                  disabled={busy || !codeInputs[rec.match_id]?.trim()}
                  onClick={() => confirmHandover(rec.match_id, rec.can_manage ? "authority" : "owner")}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-700 text-white text-xs font-medium hover:bg-emerald-700"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  {rec.can_manage ? "Confirm Authority Release" : "Confirm Item Received"}
                </button>
              </div>
            )}
          </Card>
          </div>
        ))}

        {records?.length === 0 && (
          <Card className="p-8 text-center text-sm text-slate-500">
            No active recovery handovers yet. A campus administrator must approve the case before a handover appears here.
          </Card>
        )}
      </div>
    </div>
  );
}
