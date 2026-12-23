import { Calendar, MapPin, Phone, Users } from "lucide-react";
import { Link } from "react-router-dom";

import { LocationMap } from "@/components/map/LocationMap";
import { StatusBadge } from "@/components/StatusBadge";
import { Card } from "@/components/ui/Card";
import { formatDate, formatPrice } from "@/lib/utils";
import type { BookingStatus, Destination, OrganizerContact, Trek } from "@/types";

interface BookingSummaryProps {
  trek: Trek;
  numParticipants: number;
  pickupLocation: string | null;
  status: BookingStatus;
  // Shown to the trekker only once confirmed; the server sends null otherwise.
  organizerContact?: OrganizerContact | null;
  // Passed when the full trek relations are available, so the map can fall back
  // to the destination's general location and name the organiser.
  destination?: Destination | null;
  organizerName?: string | null;
}

export function BookingSummary({
  trek,
  numParticipants,
  pickupLocation,
  status,
  organizerContact,
  destination,
  organizerName,
}: BookingSummaryProps) {
  const showMap = destination != null || trek.start_latitude != null;
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <Link to={`/treks/${trek.slug}`} className="font-display text-lg font-semibold text-pine hover:underline">
            {trek.title}
          </Link>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-moss">
            <span className="flex items-center gap-1.5">
              <Calendar className="h-4 w-4" /> {formatDate(trek.trek_date)}
            </span>
            <span className="flex items-center gap-1.5">
              <Users className="h-4 w-4" /> <span className="num">{numParticipants}</span> participant
              {numParticipants > 1 ? "s" : ""}
            </span>
            {pickupLocation && (
              <span className="flex items-center gap-1.5">
                <MapPin className="h-4 w-4" /> {pickupLocation}
              </span>
            )}
          </div>
        </div>
        <StatusBadge status={status} />
      </div>

      <p className="mt-4 num text-xl font-semibold text-pine">
        {formatPrice(trek.price * numParticipants)}
      </p>
      <p className="text-xs text-moss">
        estimated total ({formatPrice(trek.price)} &times; <span className="num">{numParticipants}</span>)
      </p>

      {organizerContact && (organizerContact.email || organizerContact.phone) && (
        <div className="mt-4 rounded-xl bg-canopy/5 p-3 text-sm">
          <p className="font-medium text-canopy">Organizer contact</p>
          {organizerContact.email && <p className="text-pine/80">{organizerContact.email}</p>}
          {organizerContact.phone && (
            <p className="flex items-center gap-1.5 text-pine/80">
              <Phone className="h-3.5 w-3.5" /> {organizerContact.phone}
            </p>
          )}
        </div>
      )}

      <div className="mt-4 space-y-4 border-t border-moss/15 pt-4 text-sm text-pine/90">
        {trek.inclusions && (
          <div>
            <h3 className="font-display font-semibold text-pine">Inclusions</h3>
            <p className="mt-1 whitespace-pre-line">{trek.inclusions}</p>
          </div>
        )}
        {trek.things_to_carry && (
          <div>
            <h3 className="font-display font-semibold text-pine">Things to carry</h3>
            <p className="mt-1 whitespace-pre-line">{trek.things_to_carry}</p>
          </div>
        )}
        {trek.itinerary && (
          <div>
            <h3 className="font-display font-semibold text-pine">Itinerary</h3>
            <p className="mt-1 whitespace-pre-line">{trek.itinerary}</p>
          </div>
        )}
      </div>

      {showMap && (
        <LocationMap
          context="trek"
          trek={trek}
          destination={destination}
          organizerName={organizerName}
          className="mt-4 border-t border-moss/15 pt-4"
        />
      )}
    </Card>
  );
}

export default BookingSummary;
