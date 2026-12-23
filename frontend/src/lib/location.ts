import type { Destination, MapPoint, Trek } from "@/types";

// Where a map point can be shown. On a trek or booking the start point wins and
// a destination point is only a labelled fallback; on a destination page the
// destination's own point is the subject.
export type LocationContext = "trek" | "destination";

export interface MapResolution {
  point: MapPoint | null;
  // Shown instead of a map when there is no usable point.
  emptyMessage: string | null;
  // Shown with the point when it is a stand-in (destination point on a trek).
  caveat: string | null;
}

// The one safety line always shown alongside a map. Points only; never a route.
export const MAP_SAFETY_NOTE =
  "This map is not for navigation. Paths on it may be closed or wrong. Follow your guide.";

type TrekLike = Pick<
  Trek,
  "start_latitude" | "start_longitude" | "start_point_label" | "start_point_note"
>;
type DestinationLike = Pick<
  Destination,
  "latitude" | "longitude" | "location_label" | "location_source" | "name"
>;

function hasCoords(lat: number | null, lon: number | null): lat is number {
  // A point only counts when BOTH coordinates are present. A missing coordinate
  // is "no point", never a guess.
  return lat != null && lon != null && Number.isFinite(lat) && Number.isFinite(lon);
}

function startPoint(trek: TrekLike, organizerName: string | null | undefined): MapPoint | null {
  if (!hasCoords(trek.start_latitude, trek.start_longitude)) return null;
  const who = organizerName?.trim() || "the organiser";
  return {
    kind: "start",
    latitude: trek.start_latitude as number,
    longitude: trek.start_longitude as number,
    label: trek.start_point_label?.trim() || "Starting point",
    source: `Starting point given by ${who}`,
    note: trek.start_point_note?.trim() || null,
    isStartPoint: true,
  };
}

function destinationPoint(destination: DestinationLike): MapPoint | null {
  if (!hasCoords(destination.latitude, destination.longitude)) return null;
  return {
    kind: "destination",
    latitude: destination.latitude as number,
    longitude: destination.longitude as number,
    label: destination.location_label?.trim() || destination.name,
    source: destination.location_source?.trim()
      ? `Source: ${destination.location_source.trim()}`
      : "Source: not stated",
    note: null,
    isStartPoint: false,
  };
}

export function resolveMapPoint(
  context: LocationContext,
  input: {
    trek?: TrekLike | null;
    destination?: DestinationLike | null;
    organizerName?: string | null;
  },
): MapResolution {
  if (context === "destination") {
    const point = input.destination ? destinationPoint(input.destination) : null;
    return {
      point,
      emptyMessage: point ? null : "No map yet.",
      caveat: null,
    };
  }

  // Trek / booking context: prefer the organiser's start point.
  const start = input.trek ? startPoint(input.trek, input.organizerName) : null;
  if (start) {
    return { point: start, emptyMessage: null, caveat: null };
  }
  const fallback = input.destination ? destinationPoint(input.destination) : null;
  if (fallback) {
    return {
      point: fallback,
      emptyMessage: null,
      caveat: "General location, not the starting point.",
    };
  }
  return {
    point: null,
    emptyMessage: "No map yet. Ask the organiser for the exact starting point.",
    caveat: null,
  };
}

export function formatCoords(lat: number, lon: number): string {
  return `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
}

// A plain OpenStreetMap link that drops a marker at the point. No API key.
export function openStreetMapLink(lat: number, lon: number): string {
  const z = 15;
  return `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=${z}/${lat}/${lon}`;
}

// A plain Google Maps directions link to the point. No API key. Only offered
// for a real starting point.
export function directionsLink(lat: number, lon: number): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
}
