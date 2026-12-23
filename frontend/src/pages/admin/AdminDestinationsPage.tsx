import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { openStreetMapLink } from "@/lib/location";
import { useUpdateDestinationLocation } from "@/queries/admin";
import { useDestinations } from "@/queries/destinations";
import type { Destination } from "@/types";

const INDIA_BOX = { minLat: 6, maxLat: 38, minLon: 68, maxLon: 98 };

function DestinationLocationEditor({ destination }: { destination: Destination }) {
  const update = useUpdateDestinationLocation();
  const [lat, setLat] = useState(destination.latitude != null ? String(destination.latitude) : "");
  const [lon, setLon] = useState(destination.longitude != null ? String(destination.longitude) : "");
  const [label, setLabel] = useState(destination.location_label ?? "");
  const [source, setSource] = useState(destination.location_source ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const latNum = lat.trim() === "" ? null : Number(lat);
  const lonNum = lon.trim() === "" ? null : Number(lon);
  const bothValid =
    latNum != null && lonNum != null && Number.isFinite(latNum) && Number.isFinite(lonNum);
  const outsideIndia =
    bothValid &&
    (latNum < INDIA_BOX.minLat ||
      latNum > INDIA_BOX.maxLat ||
      lonNum < INDIA_BOX.minLon ||
      lonNum > INDIA_BOX.maxLon);

  const save = async () => {
    setError(null);
    setSaved(false);
    const latEmpty = lat.trim() === "";
    const lonEmpty = lon.trim() === "";
    if (latEmpty !== lonEmpty) {
      setError("Enter both latitude and longitude, or leave both empty.");
      return;
    }
    if (!latEmpty) {
      if (!Number.isFinite(latNum) || !Number.isFinite(lonNum)) {
        setError("Latitude and longitude must be numbers.");
        return;
      }
      if ((latNum as number) < -90 || (latNum as number) > 90) {
        setError("Latitude must be between -90 and 90.");
        return;
      }
      if ((lonNum as number) < -180 || (lonNum as number) > 180) {
        setError("Longitude must be between -180 and 180.");
        return;
      }
      if (latNum === 0 && lonNum === 0) {
        setError("(0, 0) is not a valid location.");
        return;
      }
      if (label.trim() === "") {
        setError("A label is required when a location is given.");
        return;
      }
      if (source.trim() === "") {
        setError("A source is required when a location is given (where the coordinate came from).");
        return;
      }
    }

    try {
      await update.mutateAsync({
        destinationId: destination.id,
        payload: latEmpty
          ? { latitude: null, longitude: null, location_label: null, location_source: null }
          : {
              latitude: latNum as number,
              longitude: lonNum as number,
              location_label: label.trim(),
              location_source: source.trim(),
            },
      });
      setSaved(true);
    } catch {
      setError("Could not save. Please check the values and try again.");
    }
  };

  const clearAll = () => {
    setLat("");
    setLon("");
    setLabel("");
    setSource("");
  };

  return (
    <Card className="space-y-3 p-4">
      <div className="flex items-center justify-between">
        <p className="font-medium text-pine">{destination.name}</p>
        <span className="font-mono text-xs text-moss">{destination.slug}</span>
      </div>
      <p className="text-xs text-moss">
        Enter a general location for this place (points only, never a route). A wrong coordinate is a
        safety risk, so give the source and check it on a map.
      </p>
      <div className="grid grid-cols-2 gap-3">
        <label className="block text-sm font-medium text-pine">
          Latitude
          <input
            value={lat}
            onChange={(e) => setLat(e.target.value)}
            inputMode="decimal"
            placeholder="e.g. 12.3456"
            className="num mt-1 w-full rounded-lg border border-moss/30 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blaze/50"
          />
        </label>
        <label className="block text-sm font-medium text-pine">
          Longitude
          <input
            value={lon}
            onChange={(e) => setLon(e.target.value)}
            inputMode="decimal"
            placeholder="e.g. 77.1234"
            className="num mt-1 w-full rounded-lg border border-moss/30 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blaze/50"
          />
        </label>
      </div>
      <label className="block text-sm font-medium text-pine">
        Label
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="e.g. Peak (not a trailhead)"
          className="mt-1 w-full rounded-lg border border-moss/30 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blaze/50"
        />
      </label>
      <label className="block text-sm font-medium text-pine">
        Source
        <input
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="Where the coordinate came from, e.g. Survey of India sheet 57H"
          className="mt-1 w-full rounded-lg border border-moss/30 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blaze/50"
        />
      </label>

      {bothValid && (
        <a
          href={openStreetMapLink(latNum as number, lonNum as number)}
          target="_blank"
          rel="noreferrer"
          className="inline-block text-sm font-medium text-canopy underline"
        >
          Check this point on OpenStreetMap
        </a>
      )}
      {outsideIndia && (
        <p className="text-sm text-amber-600">
          This point is outside India. Please double-check the latitude and longitude.
        </p>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="flex flex-wrap items-center gap-3">
        <Button size="sm" onClick={save} disabled={update.isPending}>
          {update.isPending ? "Saving..." : "Save location"}
        </Button>
        <Button variant="outline" size="sm" onClick={clearAll} type="button">
          Clear
        </Button>
        {saved && <span className="text-sm text-moss">Saved.</span>}
      </div>
    </Card>
  );
}

export function AdminDestinationsPage() {
  const { data: destinations, isLoading } = useDestinations();

  return (
    <div>
      <h1 className="font-display text-2xl font-semibold text-pine">Destination locations</h1>
      <p className="mt-2 max-w-2xl text-sm text-moss">
        Set a general map point for each place. This is not the trek starting point (organisers set
        that per trek). Leave both coordinates empty to show &ldquo;No map yet&rdquo;.
      </p>

      <div className="mt-6 space-y-4">
        {isLoading && <p className="text-moss">Loading destinations...</p>}
        {destinations?.length === 0 && <p className="text-moss">No destinations yet.</p>}
        {destinations?.map((destination) => (
          <DestinationLocationEditor key={destination.id} destination={destination} />
        ))}
      </div>
    </div>
  );
}

export default AdminDestinationsPage;
