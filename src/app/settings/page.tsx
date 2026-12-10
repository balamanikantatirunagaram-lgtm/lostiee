"use client";

import React, { useEffect, useState } from "react";
import { Sliders } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function SystemSettingsPage() {
  const { user } = useAuth();
  const [cfg, setCfg] = useState<any>(null);
  const [adapters, setAdapters] = useState<any>(null);
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/settings")
      .then((d) => {
        setCfg(d.matching);
        setAdapters(d.adapters);
      })
      .catch((err) => setError(err.message));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved("");
    setError("");
    try {
      await apiFetch("/api/settings", {
        method: "PUT",
        body: JSON.stringify(cfg),
      });
      setSaved("Matching engine weights and thresholds updated.");
    } catch (err: any) {
      setError(err.message || "Update failed (requires Super Administrator role)");
    }
  };

  if (!cfg) {
    return <div role={error ? "alert" : "status"} className="py-12 text-center text-sm text-slate-500">{error || "Loading system settings…"}</div>;
  }

  const isAdmin = user?.role === "super_admin";

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">System Settings</h1>
        <p className="text-sm text-slate-500">
          Configure intelligent matching weights, confidence thresholds, and inspect active service adapters.
        </p>
      </div>

      {saved && <div role="status" className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm">{saved}</div>}
      {error && <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">{error}</div>}

      <Card className="p-6 space-y-5">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <Sliders className="w-4 h-4 text-blue-600" />
          Matching Engine Weights &amp; Thresholds
        </div>

        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {[
              { key: "weight_image", label: "Image" },
              { key: "weight_description", label: "Description" },
              { key: "weight_location", label: "Location" },
              { key: "weight_time", label: "Time" },
              { key: "weight_category", label: "Category" },
            ].map((item) => (
              <div key={item.key}>
                <label htmlFor={item.key} className="block text-xs font-medium text-slate-600 mb-1">{item.label}</label>
                <input id={item.key}
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  disabled={!isAdmin}
                  value={cfg[item.key]}
                  onChange={(e) => setCfg({ ...cfg, [item.key]: parseFloat(e.target.value) })}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg text-sm tabular-nums"
                />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            {[
              { key: "threshold_strong", label: "Strong Match Threshold" },
              { key: "threshold_possible", label: "Possible Match Threshold" },
              { key: "threshold_weak", label: "Weak / Auto-Notify Min" },
            ].map((item) => (
              <div key={item.key}>
                <label htmlFor={item.key} className="block text-xs font-medium text-slate-600 mb-1">{item.label}</label>
                <input id={item.key}
                  type="number"
                  step="1"
                  min="0"
                  max="100"
                  disabled={!isAdmin}
                  value={cfg[item.key]}
                  onChange={(e) => setCfg({ ...cfg, [item.key]: parseFloat(e.target.value) })}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg text-sm tabular-nums"
                />
              </div>
            ))}
          </div>

          {isAdmin && (
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700"
            >
              Save Configuration
            </button>
          )}
        </form>
      </Card>

      {adapters && (
        <Card className="p-6 space-y-3">
          <h2 className="text-base font-semibold text-slate-900">Active Infrastructure Adapters</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            {Object.entries(adapters).map(([k, v]) => (
              <div key={k} className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex justify-between">
                <span className="font-medium text-slate-700 capitalize">{k.replace("_", " ")}</span>
                <span className="font-mono text-slate-900">{String(v)}</span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
