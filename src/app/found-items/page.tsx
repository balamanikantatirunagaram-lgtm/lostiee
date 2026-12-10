"use client";

import React, { useEffect, useState } from "react";
import { Image as ImageIcon, Lock, MapPin, Search, Upload } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { apiFetch, mediaUrl } from "@/lib/api";

import { ITEM_CATEGORIES } from "@/lib/reports";

const CATEGORIES = ["All", ...ITEM_CATEGORIES];

export default function BrowseFoundItemsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("All");
  const [reverseResults, setReverseResults] = useState<any[] | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (category !== "All") params.set("category", category);
      const res = await apiFetch(`/api/reports/found?${params.toString()}`);
      setItems(res.items || []);
    } catch (err: any) {
      setError(err.message || "Failed to load found items");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [category]);

  const handleReverseSearch = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("target", "found");
      const res = await apiFetch("/api/images/reverse-search", { method: "POST", body: fd });
      setReverseResults(res.results || []);
    } catch (err: any) {
      setError(err.message || "Reverse image search failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Browse Found Items</h1>
          <p className="text-sm text-slate-500">
            Public view withholds private identifying details to protect genuine ownership verification.
          </p>
        </div>
        <label className="relative focus-within:ring-2 focus-within:ring-blue-600 inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer">
          <Upload className="w-3.5 h-3.5 text-blue-600" />
          Reverse Image Search
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={handleReverseSearch} className="sr-only" />
        </label>
      </div>

      <Card className="p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" aria-hidden="true" />
          <input
            aria-label="Search found items"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            placeholder="Search found items by description or building..."
            className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm"
          />
        </div>
        <select
          aria-label="Filter found items by category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
        >
          {CATEGORIES.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <button
          onClick={load}
          className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium"
        >
          Search
        </button>
      </Card>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      {reverseResults && (
        <Card className="p-5 space-y-3 border-blue-200 bg-blue-50/30">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Visual Reverse Image Search Results</h2>
            <button onClick={() => setReverseResults(null)} className="text-xs text-slate-500 hover:underline">
              Clear
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {reverseResults.map((r) => (
              <div key={r.report_id} className="p-3 rounded-lg bg-white border border-slate-200 text-xs space-y-1">
                <div className="font-semibold text-slate-900">{r.item_name}</div>
                <div className="text-blue-600 font-semibold">{r.visual_similarity}% visual match</div>
                <div className="text-slate-500">{r.location}</div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading found reports...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {items.map((item) => (
            <Card key={item.id} className="overflow-hidden flex flex-col">
              <div className="h-44 bg-slate-100 border-b border-slate-200 flex items-center justify-center overflow-hidden">
                {item.primary_image_url ? (
                  <img
                    loading="lazy"
                    src={mediaUrl(item.primary_image_url) || ""}
                    alt={item.item_name}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <ImageIcon className="w-8 h-8 text-slate-300" />
                )}
              </div>
              <div className="p-5 flex-1 flex flex-col justify-between space-y-3">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-blue-600">{item.detected_category}</span>
                    <StatusBadge label={item.status} />
                  </div>
                  <h3 className="font-semibold text-slate-900">{item.item_name}</h3>
                  <p className="text-xs text-slate-600 line-clamp-2">{item.description}</p>
                </div>
                <div className="pt-2 border-t border-slate-100 space-y-1 text-xs text-slate-500">
                  <div className="flex items-center gap-1.5">
                    <MapPin className="w-3.5 h-3.5 text-slate-400" />
                    <span className="truncate">{item.discovery_location}</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-slate-400">
                    <Lock className="w-3 h-3" />
                    <span>Custody: {item.custody_location}</span>
                  </div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
