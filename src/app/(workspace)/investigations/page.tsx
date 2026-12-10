"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, ArrowRight, Bot, CheckCircle2, FileSearch, Sparkles } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function AIInvestigationsPage() {
  const { loading, user } = useAuth();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (loading) return;
    const request = new AbortController();
    apiFetch("/api/investigations", { signal: request.signal })
      .then(setData)
      .catch((err) => { if (!request.signal.aborted) setError(err.message); });
    return () => request.abort();
  }, [loading, user]);

  if (error) {
    return (
      <Card className="p-6 max-w-lg mx-auto text-center space-y-2 border-rose-200 bg-rose-50/40">
        <div className="text-sm font-semibold text-rose-800">Unable to load AI Detective Console</div>
        <div className="text-xs text-rose-600">{error}</div>
      </Card>
    );
  }

  if (!data) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading AI Detective Console...</div>;
  }

  const { stats, confidence_distribution, matches, agent_logs } = data;
  const maxDist = Math.max(
    1,
    confidence_distribution.strong_85_100,
    confidence_distribution.possible_70_84,
    confidence_distribution.weak_50_69,
    confidence_distribution.below_50
  );

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">AI Investigation Dashboard</h1>
        <p className="text-sm text-slate-500">
          Reports, case matches, and activity from the six investigation agents.
        </p>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          { label: "Total Lost Reports", value: stats.total_lost, icon: FileSearch },
          { label: "Total Found Reports", value: stats.total_found, icon: Sparkles },
          { label: "Active Investigations", value: stats.active_investigations, icon: Activity },
          { label: "Potential Matches", value: stats.potential_matches, icon: Bot },
          { label: "Recovered Items", value: stats.recovered_items, icon: CheckCircle2 },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card key={kpi.label} className="p-4 space-y-1">
              <div className="text-xs text-slate-500 flex items-center gap-1.5">
                <Icon className="w-3.5 h-3.5 text-blue-600" />
                {kpi.label}
              </div>
              <div className="text-2xl font-semibold text-slate-900 tabular-nums">{kpi.value}</div>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Potential Matches */}
        <Card className="p-6 lg:col-span-2 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Ranked Potential Matches</h2>
          <div className="space-y-3">
            {matches.length === 0 && <p className="text-sm text-slate-600">{user ? "No matches are available for your cases yet." : "Sign in to see your matches and agent activity."}</p>}
            {matches.map((m: any) => (
              <Link
                key={m.id}
                href={`/matches/${m.id}`}
                className="block p-4 rounded-xl border border-slate-200 hover:border-blue-300 hover:bg-slate-50/70 transition-colors"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="font-medium text-slate-900 text-sm">
                      {m.lost_item_name} <span className="text-slate-400">↔</span> {m.found_item_name}
                    </div>
                    <p className="text-xs text-slate-600">{m.explanation}</p>
                  </div>
                  <div className="text-right shrink-0 space-y-1">
                    <div className="text-lg font-semibold text-blue-600 tabular-nums">{m.overall_score}%</div>
                    <StatusBadge label={m.confidence_tier} />
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
                  <span>
                    Image {m.image_score}% • Desc {m.description_score}% • Loc {m.location_score}% • Time{" "}
                    {m.time_score}%
                  </span>
                  <span className="text-blue-600 font-medium inline-flex items-center gap-1">
                    Investigate <ArrowRight className="w-3 h-3" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </Card>

        {/* Confidence Distribution + Agent Activity */}
        <div className="space-y-6">
          <Card className="p-6 space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Match Confidence Distribution</h2>
            <div className="space-y-3 text-xs">
              {[
                { label: "Strong (85–100%)", count: confidence_distribution.strong_85_100, color: "bg-emerald-500" },
                { label: "Possible (70–84%)", count: confidence_distribution.possible_70_84, color: "bg-blue-500" },
                { label: "Weak (50–69%)", count: confidence_distribution.weak_50_69, color: "bg-amber-500" },
                { label: "Below Threshold (<50%)", count: confidence_distribution.below_50, color: "bg-slate-300" },
              ].map((bar) => (
                <div key={bar.label} className="space-y-1">
                  <div className="flex justify-between text-slate-700">
                    <span>{bar.label}</span>
                    <span className="font-semibold tabular-nums">{bar.count}</span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${bar.color}`}
                      style={{ width: `${(bar.count / maxDist) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-6 space-y-4">
            <h2 id="agent-activity-heading" className="text-base font-semibold text-slate-900">Recent AI Agent Activity</h2>
            <div role="region" aria-labelledby="agent-activity-heading" tabIndex={0} className="space-y-3 max-h-96 overflow-y-auto pr-1">
              {agent_logs.map((log: any) => (
                <div key={log.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{log.agent_name}</span>
                    <span className="text-slate-600 tabular-nums">{log.duration_ms}ms</span>
                  </div>
                  <p className="text-slate-600">{log.action}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
