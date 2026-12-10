"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, KeyRound, PackageCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function RecoveryTrackingPage() {
  const { user, loading } = useAuth();
  const [records, setRecords] = useState<any[]>([]);
  const [codeInputs, setCodeInputs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/recovery")
      .then((d) => setRecords(d.records || []))
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    if (user) load();
  }, [user]);

  const confirmHandover = async (matchId: string, role: "owner" | "authority") => {
    setError("");
    setBusy(true);
    try {
      await apiFetch(`/api/recovery/${matchId}/confirm`, {
        method: "POST",
        body: JSON.stringify({ role, handover_code: codeInputs[matchId] || "" }),
      });
      load();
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
    setBusy(true);
    try {
      await apiFetch(`/api/recovery/${matchId}/schedule`, {
        method: "POST",
        body: JSON.stringify({
          custody_location: fields.get("custody"),
          scheduled_handover_at: new Date(String(fields.get("when"))).toISOString(),
        }),
      });
      load();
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
          Dual-confirmed campus authority handover workflow with unique release verification codes.
        </p>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      <div className="space-y-4">
        {records.map((rec) => (
          <Card key={rec.id} className="p-6 space-y-4">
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
              </div>}
              <div>
                <span className="text-slate-600 block">Dual Confirmation</span>
                <span>
                  Owner: {rec.owner_confirmed ? "Confirmed" : "Pending"} • Authority:{" "}
                  {rec.finder_or_authority_confirmed ? "Confirmed" : "Pending"}
                </span>
              </div>
            </div>

            {rec.scheduled_handover_at && (
              <p className="text-sm">Scheduled handover · {new Date(rec.scheduled_handover_at).toLocaleString()}</p>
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
                  <input name="when" required type="datetime-local" className="rounded border border-slate-300 px-2 py-1" />
                </label>
                <button disabled={busy} className="rounded bg-blue-700 px-3 py-2 text-sm text-white">Schedule handover</button>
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
        ))}

        {records.length === 0 && (
          <Card className="p-8 text-center text-sm text-slate-500">
            No active recovery handovers yet. A campus administrator must approve the case before a handover appears here.
          </Card>
        )}
      </div>
    </div>
  );
}
