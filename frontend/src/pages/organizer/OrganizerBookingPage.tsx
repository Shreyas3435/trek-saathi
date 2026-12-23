import { useParams } from "react-router-dom";

import { BookingSummary } from "@/components/BookingSummary";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useBooking, useUpdateBookingStatus } from "@/queries/bookings";
import type { DetailsState } from "@/types";

const HIDDEN_REASON: Record<Exclude<DetailsState, "ready">, string> = {
  missing: "The trekker has not added participant details yet.",
  not_confirmed: "Participant details are hidden until you confirm this booking.",
  organizer_not_verified:
    "Participant details are hidden until your organization is verified by the platform admin.",
  window_ended: "The viewing window for this trek's details has ended.",
  closed: "This booking was rejected or cancelled, so its details are no longer available.",
};

export function OrganizerBookingPage() {
  const { bookingId } = useParams<{ bookingId: string }>();
  const { data: detail, isLoading, isError } = useBooking(bookingId);
  const updateStatus = useUpdateBookingStatus();

  if (isLoading) {
    return <div className="mx-auto max-w-3xl px-4 py-16 text-center text-moss">Loading booking...</div>;
  }

  if (isError || !detail) {
    return <div className="mx-auto max-w-3xl px-4 py-16 text-center text-moss">Booking not found.</div>;
  }

  const trekker = detail.trekker;

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-10 sm:px-6">
      <h1 className="font-display text-2xl font-semibold text-pine">Booking</h1>

      <BookingSummary
        trek={detail.trek}
        numParticipants={detail.num_participants}
        pickupLocation={detail.pickup_location}
        status={detail.status}
        destination={detail.trek.destination}
        organizerName={detail.trek.organizer.organization_name}
      />

      <Card className="p-5">
        <h2 className="font-display text-lg font-semibold text-pine">Trekker</h2>
        <p className="mt-2 text-pine/90">{trekker.full_name}</p>
        {trekker.email && <p className="text-sm text-moss">{trekker.email}</p>}
        {trekker.phone_number && <p className="text-sm text-moss">{trekker.phone_number}</p>}
        {detail.special_requests && (
          <p className="mt-2 text-sm italic text-moss">&ldquo;{detail.special_requests}&rdquo;</p>
        )}
      </Card>

      {detail.status === "pending" && (
        <div className="flex gap-2">
          <Button
            onClick={() => updateStatus.mutate({ bookingId: detail.id, status: "confirmed" })}
            disabled={updateStatus.isPending}
          >
            Confirm booking
          </Button>
          <Button
            variant="outline"
            onClick={() => updateStatus.mutate({ bookingId: detail.id, status: "rejected" })}
            disabled={updateStatus.isPending}
          >
            Reject
          </Button>
        </div>
      )}

      <Card className="p-5">
        <h2 className="font-display text-lg font-semibold text-pine">Participants &amp; emergency contact</h2>
        {detail.details_state === "ready" && detail.details ? (
          <div className="mt-3 space-y-4 text-sm">
            <ul className="space-y-1">
              {detail.details.participants.map((p, i) => (
                <li key={i} className="flex justify-between border-b border-moss/10 pb-1">
                  <span className="text-pine/90">{p.name}</span>
                  <span className="num text-moss">age {p.age}</span>
                </li>
              ))}
            </ul>
            <div className="rounded-xl bg-canopy/5 p-3">
              <p className="font-medium text-canopy">Emergency contact</p>
              <p className="text-pine/80">{detail.details.emergency_contact_name}</p>
              <p className="text-pine/80">{detail.details.emergency_contact_phone}</p>
            </div>
          </div>
        ) : (
          <p className="mt-2 text-sm text-moss">
            {HIDDEN_REASON[detail.details_state as Exclude<DetailsState, "ready">]}
          </p>
        )}
      </Card>
    </div>
  );
}

export default OrganizerBookingPage;
