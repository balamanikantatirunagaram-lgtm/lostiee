"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Bot, CheckCircle2, ImagePlus, Lock, MapPin } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { ReportAccess } from "@/components/ReportAccess";
import { PHOTO_ACCEPT, preparePhoto } from "@/lib/photo";
import { CampusMap } from "@/components/CampusMap";
import { useAuth } from "@/context/AuthContext";
import { apiFetch, mediaUrl } from "@/lib/api";

import { ITEM_CATEGORIES, localDateTimeValue } from "@/lib/reports";

export default function ReportFoundPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [itemName, setItemName] = useState("");
  const [category, setCategory] = useState("Wallets");
  const [description, setDescription] = useState("");
  const [privateDetails, setPrivateDetails] = useState("");
  const [location, setLocation] = useState("");
  const [lat, setLat] = useState<number | null>(null);
  const [lng, setLng] = useState<number | null>(null);
  const [foundAt, setFoundAt] = useState(localDateTimeValue);
  const [condition, setCondition] = useState("Good");
  const [custody, setCustody] = useState("Campus Security & Lost Property Desk");
  const [imageId, setImageId] = useState<string | null>(null);
  const [visionPreview, setVisionPreview] = useState<any>(null);
  const [uploading, setUploading] = useState(false);
  const [aiAssist, setAiAssist] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    setUploading(true);
    setImageId(null);
    setVisionPreview(null);
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", await preparePhoto(file));
      fd.append("hint_text", itemName.slice(0, 200));
      fd.append("category", category);
      fd.append("ai_assist", String(aiAssist && category !== "ID Cards"));
      const res = await apiFetch("/api/images/upload", { method: "POST", body: fd });
      setImageId(res.image_id);
      setVisionPreview(res);
      if (res.detected_objects?.[0]?.category && res.detected_objects[0].category !== "Other") {
        setCategory(res.detected_objects[0].category);
      }
    } catch (err: any) {
      setError(err.message || "Image upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const res = await apiFetch("/api/reports/found", {
        method: "POST",
        body: JSON.stringify({
          item_name: itemName,
          detected_category: category,
          description,
          private_identifying_details: privateDetails,
          discovery_location: location,
          latitude: lat,
          longitude: lng,
          found_at: new Date(foundAt).toISOString(),
          found_condition: condition,
          custody_location: custody,
          image_id: imageId,
        }),
      });
      setResult(res);
    } catch (err: any) {
      setError(err.message || "Failed to submit found report");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading || !user) return <ReportAccess type="found" loading={loading} />;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Report a Found Item</h1>
        <p className="text-sm text-slate-500">
          Sensitive identifying details stay private and are used only by the Verification Agent.
        </p>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      {result ? (
        <Card className="p-6 space-y-4">
          <div className="flex items-center gap-2 text-emerald-700 font-semibold">
            <CheckCircle2 className="w-5 h-5" />
            Found Report Logged &amp; Agents Dispatched
          </div>
          <p className="text-sm text-slate-700">{result.investigation.context_summary}</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {result.investigation.agent_trace.map((step: any) => (
              <div key={step.agent} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                <div className="font-semibold text-slate-900 flex items-center gap-1.5">
                  <Bot className="w-3.5 h-3.5 text-blue-600" />
                  {step.agent}
                </div>
              </div>
            ))}
          </div>
          <div className="flex gap-3 pt-2">
            {result.investigation.top_match?.match_id && (
              <button
                onClick={() => router.push(`/matches/${result.investigation.top_match.match_id}`)}
                className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium"
              >
                Inspect Top Match ({result.investigation.top_match.overall_score}%)
              </button>
            )}
            <button
              onClick={() => router.push("/found-items")}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium text-slate-700"
            >
              Browse Found Items
            </button>
          </div>
        </Card>
      ) : (
        <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="p-6 lg:col-span-2 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="item-name" className="block text-xs font-medium text-slate-700 mb-1">Item Name</label>
                <input id="item-name"
                  required
                  value={itemName}
                  onChange={(e) => setItemName(e.target.value)}
                  placeholder="e.g., Black Leather Bifold Wallet"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label htmlFor="detected-object-category" className="block text-xs font-medium text-slate-700 mb-1">
                  Detected Object Category
                </label>
                <select id="detected-object-category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                >
                  {ITEM_CATEGORIES.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="public-description" className="block text-xs font-medium text-slate-700 mb-1">
                Public Description (Avoid revealing secret contents)
              </label>
              <textarea id="public-description"
                required
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="General appearance and where it was found..."
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>

            <div>
              <label htmlFor="private-identifying-details" className="block text-xs font-medium text-slate-700 mb-1 flex items-center gap-1">
                <Lock className="w-3.5 h-3.5 text-amber-600" />
                Private Identifying Details (Never shown publicly)
              </label>
              <input id="private-identifying-details"
                value={privateDetails}
                onChange={(e) => setPrivateDetails(e.target.value)}
                placeholder="e.g., Navy blue interior, transit card & guitar pick inside"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="discovery-location" className="block text-xs font-medium text-slate-700 mb-1">
                  Discovery Location
                </label>
                <input id="discovery-location"
                  required
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label htmlFor="found-date" className="block text-xs font-medium text-slate-700 mb-1">
                  Discovery Date &amp; Time
                </label>
                <input id="found-date"
                  type="datetime-local"
                  max={localDateTimeValue()}
                  required
                  value={foundAt}
                  onChange={(e) => setFoundAt(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="found-condition" className="block text-xs font-medium text-slate-700 mb-1">Found Condition</label>
                <select id="found-condition"
                  value={condition}
                  onChange={(e) => setCondition(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                >
                  <option>Excellent</option>
                  <option>Good</option>
                  <option>Fair / Worn</option>
                  <option>Damaged</option>
                </select>
              </div>
              <div>
                <label htmlFor="current-custody-location" className="block text-xs font-medium text-slate-700 mb-1">
                  Current Custody Location
                </label>
                <input id="current-custody-location"
                  required
                  value={custody}
                  onChange={(e) => setCustody(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting || uploading}
              className="w-full py-2.5 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? "Analyzing & Matching..." : "Submit Found Report"}
            </button>
          </Card>

          <div className="space-y-6">
            <Card className="p-5 space-y-3">
              <label htmlFor="report-photo" className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <ImagePlus className="w-4 h-4 text-blue-600" />
                Found Item Photo
              </label>
              {category !== "ID Cards" && (
                <label className="flex items-start gap-2 text-sm text-slate-700">
                  <input type="checkbox" className="mt-1 h-4 w-4 shrink-0" checked={aiAssist}
                    onChange={(event) => setAiAssist(event.target.checked)} />
                  <span>Use Gemini to describe this photo. Choose this only for photos without personal details.</span>
                </label>
              )}
              <input
                id="report-photo"
                type="file"
                disabled={uploading || submitting}
                accept={PHOTO_ACCEPT}
                aria-describedby="report-photo-format"
                onChange={handleImageUpload}
                className="block w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700 file:font-medium"
              />
              <p id="report-photo-format" className="text-xs text-slate-600">JPEG, PNG, or WebP. Large photos are resized before upload.</p>
              {uploading && <p role="status" className="text-xs text-slate-600">Preparing and analyzing photo…</p>}
              {visionPreview && (
                <div className="space-y-2">
                  {visionPreview.url && (
                    <img
                      src={mediaUrl(visionPreview.url) ?? undefined}
                      alt="Found item preview"
                      className="w-full h-36 object-cover rounded-lg border border-slate-200"
                    />
                  )}
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
                    <div className="font-semibold text-slate-800">Object Detection Output</div>
                    <div className="text-slate-600">
                      Colors: {(visionPreview.visual_attributes?.dominant_colors || []).join(", ")}
                    </div>
                    <div className="text-slate-500">
                      Analysis: {visionPreview.visual_attributes?.adapter?.startsWith("gemini") ? "Gemini visual description" : "Local image analysis"}
                    </div>
                  </div>
                </div>
              )}
            </Card>

            <Card className="p-5 space-y-3">
              <div className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <MapPin className="w-4 h-4 text-blue-600" />
                Pin Discovery Location
              </div>
              <CampusMap
                height="220px"
                onSelectLocation={(newLat, newLng) => {
                  setLat(newLat);
                  setLng(newLng);
                }}
              />
              <div className="text-xs text-slate-500 tabular-nums">
                Selected: {lat === null ? "Optional" : `${lat}, ${lng}`}
              </div>
            </Card>
          </div>
        </form>
      )}
    </div>
  );
}
