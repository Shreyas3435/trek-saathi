import { MapPin } from "lucide-react";
import { Suspense, lazy, useState } from "react";

import { Button } from "@/components/ui/Button";
import {
  MAP_SAFETY_NOTE,
  directionsLink,
  formatCoords,
  openStreetMapLink,
  resolveMapPoint,
  type LocationContext,
} from "@/lib/location";
import type { Destination, Trek } from "@/types";

// Loaded only when the visitor presses "Show map". React.lazy + a dynamic
// import() put LeafletMap (and, through it, Leaflet and its CSS) in a separate
// chunk, so none of it is in the main bundle.
const LeafletMap = lazy(() => import("@/components/map/LeafletMap"));

const DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const DEFAULT_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

const TILE_URL = import.meta.env.VITE_MAP_TILE_URL ?? DEFAULT_TILE_URL;
const ATTRIBUTION = import.meta.env.VITE_MAP_ATTRIBUTION ?? DEFAULT_ATTRIBUTION;
// "off" disables the interactive map entirely; only the text version is shown.
const MAPS_ENABLED = TILE_URL.trim().toLowerCase() !== "off";

interface LocationMapProps {
  context: LocationContext;
  trek?: Pick<
    Trek,
    "start_latitude" | "start_longitude" | "start_point_label" | "start_point_note"
  > | null;
  destination?: Pick<
    Destination,
    "latitude" | "longitude" | "location_label" | "location_source" | "name"
  > | null;
  organizerName?: string | null;
  className?: string;
}

export function LocationMap({
  context,
  trek,
  destination,
  organizerName,
  className,
}: LocationMapProps) {
  const [showMap, setShowMap] = useState(false);
  const [tileError, setTileError] = useState(false);

  const { point, emptyMessage, caveat } = resolveMapPoint(context, {
    trek,
    destination,
    organizerName,
  });

  if (!point) {
    return (
      <section className={className} aria-label="Location">
        <h2 className="font-display text-lg font-semibold text-pine">Location</h2>
        <p className="mt-2 text-sm text-moss">{emptyMessage}</p>
      </section>
    );
  }

  return (
    <section className={className} aria-label="Location">
      <h2 className="font-display text-lg font-semibold text-pine">Location</h2>

      <div className="mt-2 space-y-1 text-sm text-pine/90">
        <p className="flex items-start gap-1.5">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-blaze" />
          <span className="font-medium">{point.label}</span>
        </p>
        {caveat && <p className="text-moss">{caveat}</p>}
        <p className="num text-moss">{formatCoords(point.latitude, point.longitude)}</p>
        <p className="text-moss">{point.source}</p>
        {point.note && <p className="text-pine/80">{point.note}</p>}
      </div>

      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <a
          href={openStreetMapLink(point.latitude, point.longitude)}
          target="_blank"
          rel="noreferrer"
          className="font-medium text-canopy underline"
        >
          Open in OpenStreetMap
        </a>
        {point.isStartPoint && (
          <a
            href={directionsLink(point.latitude, point.longitude)}
            target="_blank"
            rel="noreferrer"
            className="font-medium text-canopy underline"
          >
            Get directions
          </a>
        )}
      </div>

      {MAPS_ENABLED && (
        <div className="mt-4">
          {!showMap ? (
            <Button variant="outline" size="sm" onClick={() => setShowMap(true)}>
              Show map
            </Button>
          ) : tileError ? (
            <p className="rounded-xl border border-moss/20 bg-moss/5 p-3 text-sm text-moss">
              The map could not load. Use the links above instead.
            </p>
          ) : (
            <Suspense
              fallback={
                <div className="flex h-64 w-full items-center justify-center rounded-xl border border-moss/20 text-sm text-moss">
                  Loading map...
                </div>
              }
            >
              <LeafletMap
                latitude={point.latitude}
                longitude={point.longitude}
                label={point.label}
                tileUrl={TILE_URL}
                attribution={ATTRIBUTION}
                onTileError={() => setTileError(true)}
              />
            </Suspense>
          )}
        </div>
      )}

      <p className="mt-3 text-xs text-moss">{MAP_SAFETY_NOTE}</p>
    </section>
  );
}

export default LocationMap;
