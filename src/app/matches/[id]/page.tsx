"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AlertTriangle, Bot, CheckCircle2, Flag, ShieldCheck, XCircle } from "lucide-react";
import { CaseProgress } from "@/components/CaseProgress";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch, mediaUrl } from "@/lib/api";

export default function MatchDetailsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, loading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [showHistory, setShowHistory] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    apiFetch(`/api/matches/${id}`)
      .then(setData)
      .catch((err) => setError(err.message || "Failed to load match details"));
  };

  useEffect(() => {
    if (user) load();
  }, [id, user]);

  const handleAction = async (action: "start_verification" | "reject" | "flag_admin") => {
    if (!user) {
      router.push("/login");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await apiFetch(`/api/matches/${id}/action`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      if (action === "start_verification") {
        router.push(`/verification/${id}`);
      } else {
        load();
      }
    } catch (err: any) {
      setError(err.message || "Action failed");
    } finally {
      setBusy(false);
    }
  };

  if (!loading && !user) {
    return (
      <Card className="p-6 text-center">
        <h1 className="mb-2 text-lg font-semibold">Sign in to view this match</h1>
        <Link href="/login" className="text-blue-700 underline">Sign in</Link>
      </Card>
    );
  }

  if (error && !data) {
    return (
      <Card className="p-6 max-w-lg mx-auto text-center text-sm text-rose-700 border-rose-200 bg-rose-50/40">
        {error}
      </Card>
    );
  }

  if (!data) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading match dossier...</div>;
  }

  const { match, lost_report, found_report, investigation, agent_logs, can_verify, can_review } = data;
  const canAct = ["pending", "awaiting_verification"].includes(match.status);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold text-slate-900">Potential Match Investigation</h1>
            <StatusBadge label={match.confidence_tier} />
          </div>
          <p className="text-sm text-slate-500">
            Match confidence <strong className="text-blue-700">{match.overall_score}%</strong>
          </p>
        </div>

        {canAct && (
        <div className="flex flex-wrap gap-2">
          {can_verify && <button
            disabled={busy}
            onClick={() => handleAction("start_verification")}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700"
          >
            <ShieldCheck className="w-4 h-4" />
            {match.status === "awaiting_verification" ? "Continue Verification" : "Start Verification"}
          </button>}
          <button
            disabled={busy}
            onClick={() => handleAction("flag_admin")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-amber-300 bg-amber-50 text-amber-800 text-sm font-medium"
          >
            <Flag className="w-4 h-4" />
            Flag for Admin
          </button>
          <button
            disabled={busy}
            onClick={() => handleAction("reject")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-slate-700 text-sm font-medium"
          >
            <XCircle className="w-4 h-4" />
            Reject Match
          </button>
        </div>
        )}
        {can_review && (
          <Link href={`/verification/${id}`} className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white">
            Review evidence
          </Link>
        )}
        {can_verify && ["verification_passed", "recovered"].includes(match.status) && (
          <Link href={`/recovery#handover-${encodeURIComponent(id)}`} className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white">
            Open handover
          </Link>
        )}
      </div>

      <CaseProgress status={match.status} />

      {/* Side-by-side Comparison */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-rose-600">Lost Report</span>
            <StatusBadge label={lost_report.status} />
          </div>
          {lost_report.primary_image_url && (
            <img
              src={mediaUrl(lost_report.primary_image_url) || ""}
              alt={lost_report.item_name}
              className="w-full h-48 object-cover rounded-lg border border-slate-200"
            />
          )}
          <h3 className="font-semibold text-slate-900">{lost_report.item_name}</h3>
          <p className="text-sm text-slate-600">{lost_report.description}</p>
          <div className="text-xs text-slate-500 space-y-1 pt-2 border-t border-slate-100">
            <div>Location: {lost_report.last_known_location}</div>
            <div>Lost At: {new Date(lost_report.lost_at).toLocaleString()}</div>
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-600">Found Report</span>
            <StatusBadge label={found_report.status} />
          </div>
          {found_report.primary_image_url && (
            <img
              src={mediaUrl(found_report.primary_image_url) || ""}
              alt={found_report.item_name}
              className="w-full h-48 object-cover rounded-lg border border-slate-200"
            />
          )}
          <h3 className="font-semibold text-slate-900">{found_report.item_name}</h3>
          <p className="text-sm text-slate-600">{found_report.description}</p>
          <div className="text-xs text-slate-500 space-y-1 pt-2 border-t border-slate-100">
            <div>Discovery Location: {found_report.discovery_location}</div>
            <div>Found At: {new Date(found_report.found_at).toLocaleString()}</div>
            <div>Custody: {found_report.custody_location}</div>
          </div>
        </Card>
      </div>

      {/* Score Breakdown + AI Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Weighted Signal Breakdown</h2>
          <div className="space-y-3 text-sm">
            {[
              { label: "Image Similarity (40%)", score: match.image_score },
              { label: "Description Similarity (25%)", score: match.description_score },
              { label: "Location Proximity (15%)", score: match.location_score },
              { label: "Time Proximity (15%)", score: match.time_score },
              { label: "Category Compatibility (5%)", score: match.category_score },
            ].map((s) => (
              <div key={s.label} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="text-slate-600">{s.label}</span>
                  <span className="font-semibold text-slate-900 tabular-nums">{s.score}%</span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                  <div className="h-full bg-blue-600 rounded-full" style={{ width: `${s.score}%` }} />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-6 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">AI Investigation Summary</h2>
            <button
              onClick={() => setShowHistory(!showHistory)}
              aria-expanded={showHistory}
              className="text-xs text-blue-600 hover:underline"
            >
              {showHistory ? "Hide Investigation History" : "View Investigation History"}
            </button>
          </div>
          <p className="text-sm text-slate-700 leading-relaxed">
            {investigation?.summary || match.explanation}
          </p>
          <div className="flex flex-wrap gap-2">
            {(match.matching_characteristics || []).map((c: string) => (
              <span
                key={c}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-100 text-slate-700 text-xs"
              >
                <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                {c}
              </span>
            ))}
          </div>

          {showHistory && agent_logs.length > 0 && (
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Investigation Audit History
              </div>
              {agent_logs.map((log: any) => (
                <div key={log.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs flex items-start gap-2">
                  <Bot className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold text-slate-900">{log.agent_name}:</span>{" "}
                    <span className="text-slate-600">{log.action}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
