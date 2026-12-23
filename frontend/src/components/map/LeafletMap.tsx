// This module is loaded lazily (see LocationMap). Importing Leaflet and its CSS
// here keeps both out of the main bundle: nothing in this file is reachable
// until the visitor presses "Show map".
import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useRef } from "react";

export interface LeafletMapProps {
  latitude: number;
  longitude: number;
  label: string;
  tileUrl: string;
  attribution: string;
  // Called if tiles fail to load, so the caller can show the text fallback.
  onTileError?: () => void;
}

const isTouch =
  typeof window !== "undefined" &&
  ("ontouchstart" in window || (navigator.maxTouchPoints ?? 0) > 0);

export default function LeafletMap({
  latitude,
  longitude,
  label,
  tileUrl,
  attribution,
  onTileError,
}: LeafletMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const errorRef = useRef(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const map = L.map(el, {
      center: [latitude, longitude],
      zoom: 14,
      // Mouse wheel must not hijack page scroll; the zoom buttons remain.
      scrollWheelZoom: false,
      // On touch, one finger should scroll the page past the map; the +/- zoom
      // buttons still work. On a mouse, dragging to pan is fine.
      dragging: !isTouch,
      zoomControl: true,
      keyboard: true,
    });

    const tiles = L.tileLayer(tileUrl, {
      attribution,
      maxZoom: 19,
    });
    tiles.on("tileerror", () => {
      if (!errorRef.current) {
        errorRef.current = true;
        onTileError?.();
      }
    });
    tiles.addTo(map);

    // A CSS-only marker: Leaflet's default marker PNGs break under Vite's
    // bundler, and a divIcon needs no image assets.
    const icon = L.divIcon({
      className: "trek-map-pin",
      html: '<span aria-hidden="true"></span>',
      iconSize: [18, 18],
      iconAnchor: [9, 9],
    });
    L.marker([latitude, longitude], { icon, keyboard: false, title: label })
      .addTo(map)
      .bindPopup(label);

    // Leaflet needs a size recalculation once the container has laid out.
    map.whenReady(() => map.invalidateSize());

    return () => {
      map.remove();
    };
  }, [latitude, longitude, label, tileUrl, attribution, onTileError]);

  return (
    <div
      ref={containerRef}
      role="application"
      aria-label={`Map showing ${label}`}
      className="h-64 w-full overflow-hidden rounded-xl border border-moss/20"
    />
  );
}
