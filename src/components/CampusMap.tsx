"use client";

import { useEffect, useRef, useState } from "react";
import type { Map as LeafletMap } from "leaflet";

export interface MapPoint {
  id: string;
  label: string;
  latitude: number;
  longitude: number;
  type: "lost" | "found" | "campus";
  status?: string;
}

const NO_POINTS: MapPoint[] = [];

export function CampusMap({
  points = NO_POINTS,
  center = [42.3736, -71.119],
  zoom = 16,
  height = "320px",
  onSelectLocation,
}: {
  points?: MapPoint[];
  center?: [number, number];
  zoom?: number;
  height?: string;
  onSelectLocation?: (lat: number, lng: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<LeafletMap | null>(null);
  const [selection, setSelection] = useState<[number, number] | null>(null);
  const [latitude, longitude] = center;
  const selectRef = useRef(onSelectLocation);
  useEffect(() => {
    selectRef.current = onSelectLocation;
  }, [onSelectLocation]);

  useEffect(() => {
    let active = true;
    let instance: LeafletMap | undefined;
    void import("leaflet").then(({ default: leaflet }) => {
      if (!active || !container.current) return;
      instance = leaflet.map(container.current, { scrollWheelZoom: false });
      leaflet.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        maxZoom: 19,
      }).addTo(instance);
      instance.on("click", ({ latlng }) => {
        if (!selectRef.current) return;
        const position: [number, number] = [Number(latlng.lat.toFixed(6)), Number(latlng.lng.toFixed(6))];
        setSelection(position);
        selectRef.current(...position);
      });
      setMap(instance);
    });
    return () => {
      active = false;
      instance?.remove();
    };
  }, []);

  useEffect(() => {
    map?.setView([latitude, longitude], zoom);
  }, [map, latitude, longitude, zoom]);

  useEffect(() => {
    if (!map) return;
    let active = true;
    let removeMarkers: (() => void) | undefined;
    void import("leaflet").then(({ default: leaflet }) => {
      if (!active) return;
      const markers = leaflet.layerGroup().addTo(map);
      for (const point of points) {
        const label = document.createElement("strong");
        label.textContent = point.label;
        const detail = document.createElement("p");
        detail.textContent = [point.type, point.status].filter(Boolean).join(" · ");
        const popup = document.createElement("div");
        popup.append(label, detail);
        const fillColor = { lost: "#dc2626", found: "#2563eb", campus: "#0f172a" }[point.type];
        leaflet.circleMarker([point.latitude, point.longitude], {
          radius: 8, fillColor, color: "#ffffff", weight: 2, fillOpacity: 0.85,
        }).addTo(markers).bindPopup(popup);
      }
      if (selection) {
        leaflet.circleMarker(selection, {
          radius: 9, fillColor: "#2563eb", color: "#ffffff", weight: 2, fillOpacity: 0.95,
        }).addTo(markers);
      }
      removeMarkers = () => markers.remove();
    });
    return () => {
      active = false;
      removeMarkers?.();
    };
  }, [map, points, selection]);

  return (
    <div className="space-y-2">
      <div
        ref={container}
        role="region"
        aria-label="Campus map"
        style={{ height }}
        className="w-full rounded-xl border border-slate-200 overflow-hidden bg-slate-100 z-0"
      />
      {onSelectLocation && (
        <button
          type="button"
          disabled={!map}
          className="rounded-md border border-slate-300 px-3 py-2 text-xs font-medium disabled:opacity-50"
          onClick={() => {
            if (!map) return;
            const { lat, lng } = map.getCenter();
            const position: [number, number] = [Number(lat.toFixed(6)), Number(lng.toFixed(6))];
            setSelection(position);
            onSelectLocation(...position);
          }}
        >
          Use map center as location
        </button>
      )}
      {points.length > 0 && (
        <details className="text-sm text-slate-700">
          <summary className="cursor-pointer">View locations as a list</summary>
          <ul className="mt-2 list-disc pl-5">
            {points.map((point) => (
              <li key={point.id}>{point.label} · {point.type}{point.status ? ` · ${point.status}` : ""}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
