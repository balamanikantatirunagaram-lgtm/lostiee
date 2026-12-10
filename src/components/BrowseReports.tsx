"use client";

import { useEffect, useState } from "react";
import { Image as ImageIcon, MapPin, Search, Upload } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/Badge";
import { apiFetch, mediaUrl } from "@/lib/api";
import { ITEM_CATEGORIES } from "@/lib/reports";
import { PHOTO_ACCEPT, preparePhoto } from "@/lib/photo";

type Report = {
  id: string;
  item_name: string;
  description: string;
  status: string;
  primary_image_url: string | null;
  category?: string;
  detected_category?: string;
  last_known_location?: string;
  discovery_location?: string;
};

type VisualResult = {
  report_id: string;
  item_name: string;
  location: string;
  visual_similarity: number;
};

const PAGE_SIZE = 24;

export function BrowseReports({ type }: { type: "lost" | "found" }) {
  const [items, setItems] = useState<Report[]>([]);
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [offset, setOffset] = useState(0);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [reverseResults, setReverseResults] = useState<VisualResult[] | null>(null);
  const [searchingImage, setSearchingImage] = useState(false);
  const [listError, setListError] = useState("");
  const [imageError, setImageError] = useState("");
  const [loading, setLoading] = useState(true);
  const title = type === "lost" ? "Lost" : "Found";

  useEffect(() => {
    const request = new AbortController();
    const params = new URLSearchParams({ q: search, category, offset: String(offset), limit: String(PAGE_SIZE) });
    setLoading(true);
    setListError("");
    apiFetch<{ items: Report[]; next_offset: number | null }>(
      `/api/reports/${type}?${params}`, { signal: request.signal },
    ).then(({ items, next_offset }) => {
      setItems(items);
      setNextOffset(next_offset);
    }).catch((error) => {
      if (!request.signal.aborted) setListError(error.message);
    }).finally(() => {
      if (!request.signal.aborted) setLoading(false);
    });
    return () => request.abort();
  }, [category, offset, search, type]);

  async function findSimilar(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    event.target.value = "";
    setSearchingImage(true);
    setImageError("");
    setReverseResults(null);
    try {
      const body = new FormData();
      body.append("file", await preparePhoto(file));
      body.append("target", type);
      const { results } = await apiFetch<{ results: VisualResult[] }>(
        "/api/images/reverse-search", { method: "POST", body },
      );
      setReverseResults(results);
    } catch (error) {
      setImageError(error instanceof Error ? error.message : "Image search failed");
    } finally {
      setSearchingImage(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Browse {title} Items</h1>
        <label className="relative inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium focus-within:ring-2 focus-within:ring-blue-600">
          <Upload className="h-4 w-4" aria-hidden="true" />
          Search by photo
          <input className="sr-only" type="file" accept={PHOTO_ACCEPT}
            onChange={findSimilar} disabled={searchingImage} />
        </label>
      </div>

      <form role="search" className="flex flex-col gap-3 sm:flex-row"
        onSubmit={(event) => { event.preventDefault(); setOffset(0); setSearch(query.trim()); }}>
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" aria-hidden="true" />
          <input type="search" aria-label={`Search ${type} items`} maxLength={200} value={query}
            onChange={(event) => setQuery(event.target.value)} placeholder="Search by item or location"
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm" />
        </div>
        <select aria-label={`Filter ${type} items by category`} value={category}
          onChange={(event) => { setOffset(0); setCategory(event.target.value); }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">All categories</option>
          {ITEM_CATEGORIES.map((item) => <option key={item}>{item}</option>)}
        </select>
        <button type="submit" className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white">Search</button>
      </form>

      {imageError && <p role="alert" className="text-sm text-rose-700">{imageError}</p>}
      {searchingImage && <p role="status" className="text-sm text-slate-600">Searching by photo…</p>}
      {reverseResults && (
        <Card className="space-y-2 p-5">
          <h2 className="font-semibold">Photo search results</h2>
          {reverseResults.length === 0 && <p role="status" className="text-sm text-slate-600">No similar photos found.</p>}
          <ul className="divide-y divide-slate-200">
            {reverseResults.map((result) => (
              <li key={result.report_id} className="flex items-center justify-between gap-3 py-2 text-sm">
                <span>{result.item_name} · {result.location}</span>
                <strong className="shrink-0 text-blue-700">{result.visual_similarity}% similar</strong>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {loading ? <p role="status" className="text-sm text-slate-600">Loading reports…</p>
        : listError ? <p role="alert" className="text-sm text-rose-700">{listError}</p>
        : items.length === 0 ? <p role="status" className="text-sm text-slate-600">No reports match your search.</p>
        : (
          <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => {
              const url = mediaUrl(item.primary_image_url);
              return (
                <li key={item.id}>
                  <Card className="h-full overflow-hidden">
                    {url ? <img alt={item.item_name} src={url} loading="lazy" className="h-40 w-full object-cover" />
                      : <div className="grid h-40 place-items-center bg-slate-100" aria-hidden="true">
                        <ImageIcon className="h-6 w-6 text-slate-500" />
                      </div>}
                    <div className="space-y-2 p-5">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span>{item.category ?? item.detected_category}</span>
                        <StatusBadge label={item.status} />
                      </div>
                      <h2 className="font-semibold">{item.item_name}</h2>
                      <p className="text-sm text-slate-700">{item.description}</p>
                      <p className="flex items-center gap-2 text-sm text-slate-600">
                        <MapPin className="h-4 w-4 shrink-0" aria-hidden="true" />
                        {item.last_known_location ?? item.discovery_location}
                      </p>
                    </div>
                  </Card>
                </li>
              );
            })}
          </ul>
        )}
      {(!loading && !listError && (offset > 0 || nextOffset !== null)) && (
        <nav aria-label="Report pages" className="flex items-center justify-center gap-3 text-sm">
          <button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(offset - PAGE_SIZE, 0))}
            className="rounded border border-slate-300 px-3 py-2 disabled:opacity-50">Previous</button>
          <span role="status">Page {offset / PAGE_SIZE + 1}</span>
          <button type="button" disabled={nextOffset === null} onClick={() => setOffset(nextOffset ?? offset)}
            className="rounded border border-slate-300 px-3 py-2 disabled:opacity-50">Next</button>
        </nav>
      )}
    </div>
  );
}
