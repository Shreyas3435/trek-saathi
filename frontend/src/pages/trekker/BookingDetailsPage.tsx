import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";

import { BookingSummary } from "@/components/BookingSummary";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { cn } from "@/lib/utils";
import {
  useBooking,
  useDeleteBookingDetails,
  useMyBookings,
  useSaveBookingDetails,
} from "@/queries/bookings";
import type { BookingDetailsInput } from "@/types";

interface ParticipantRow {
  name: string;
  age: string;
}

const PHONE_RE = /^\+?\d{10,15}$/;

function normalizePhone(value: string): string {
  return value.replace(/[\s-]/g, "");
}

export function BookingDetailsPage() {
  const { bookingId } = useParams<{ bookingId: string }>();
  const { data: detail, isLoading, isError } = useBooking(bookingId);
  // Fallback for an older backend that lacks the one-booking route: we can still
  // show a summary from the trekker's own list.
  const { data: myBookings } = useMyBookings();

  const save = useSaveBookingDetails(bookingId ?? "");
  const remove = useDeleteBookingDetails(bookingId ?? "");

  const numParticipants = detail?.num_participants ?? 0;

  const [participants, setParticipants] = useState<ParticipantRow[]>([]);
  const [emergencyName, setEmergencyName] = useState("");
  const [emergencyPhone, setEmergencyPhone] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);

  // Seed the form from the server once the booking loads.
  useEffect(() => {
    if (!detail) return;
    const existing = detail.details;
    const rows: ParticipantRow[] = Array.from({ length: detail.num_participants }, (_, i) => ({
      name: existing?.participants?.[i]?.name ?? "",
      age: existing?.participants?.[i]?.age != null ? String(existing.participants[i].age) : "",
    }));
    setParticipants(rows);
    setEmergencyName(existing?.emergency_contact_name ?? "");
    setEmergencyPhone(existing?.emergency_contact_phone ?? "");
  }, [detail]);

  const canEdit = useMemo(
    () => detail?.status === "pending" || detail?.status === "confirmed",
    [detail?.status],
  );

  const fallbackBooking = useMemo(
    () => myBookings?.find((b) => b.id === bookingId),
    [myBookings, bookingId],
  );

  if (isLoading) {
    return <div className="mx-auto max-w-3xl px-4 py-16 text-center text-moss">Loading booking...</div>;
  }

  // The one-booking route failed (404). Fall back to the list.
  if (isError || !detail) {
    if (fallbackBooking) {
      return (
        <div className="mx-auto max-w-3xl space-y-6 px-4 py-10 sm:px-6">
          <h1 className="font-display text-2xl font-semibold text-pine">Your booking</h1>
          <BookingSummary
            trek={fallbackBooking.trek}
            numParticipants={fallbackBooking.num_participants}
            pickupLocation={fallbackBooking.pickup_location}
            status={fallbackBooking.status}
          />
          <Card className="p-5 text-sm text-moss">
            Details cannot be added yet, please try later.
          </Card>
        </div>
      );
    }
    return <div className="mx-auto max-w-3xl px-4 py-16 text-center text-moss">Booking not found.</div>;
  }

  const updateParticipant = (index: number, field: keyof ParticipantRow, value: string) => {
    setParticipants((rows) => rows.map((r, i) => (i === index ? { ...r, [field]: value } : r)));
  };

  const validate = (): Record<string, string> => {
    const next: Record<string, string> = {};
    participants.forEach((p, i) => {
      const name = p.name.trim();
      if (name.length < 1 || name.length > 100) {
        next[`participant-${i}-name`] = "Enter a name of 1 to 100 characters.";
      }
      const age = Number(p.age);
      if (!p.age || !Number.isInteger(age) || age < 1 || age > 120) {
        next[`participant-${i}-age`] = "Enter an age between 1 and 120.";
      }
    });
    if (emergencyName.trim().length < 1 || emergencyName.trim().length > 100) {
      next["emergency-name"] = "Enter a name of 1 to 100 characters.";
    }
    if (!PHONE_RE.test(normalizePhone(emergencyPhone))) {
      next["emergency-phone"] = "Enter a phone number of 10 to 15 digits, optionally starting with +.";
    }
    return next;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaved(false);
    const found = validate();
    setErrors(found);
    if (Object.keys(found).length > 0) {
      // Move focus to the first field with an error.
      const firstId = Object.keys(found)[0];
      formRef.current?.querySelector<HTMLElement>(`#${CSS.escape(firstId)}`)?.focus();
      return;
    }

    const payload: BookingDetailsInput = {
      participants: participants.map((p) => ({ name: p.name.trim(), age: Number(p.age) })),
      emergency_contact_name: emergencyName.trim(),
      emergency_contact_phone: normalizePhone(emergencyPhone),
    };
    try {
      await save.mutateAsync(payload);
      setSaved(true);
    } catch {
      // Error surfaced below the form.
    }
  };

  const handleDelete = async () => {
    await remove.mutateAsync();
    setParticipants((rows) => rows.map(() => ({ name: "", age: "" })));
    setEmergencyName("");
    setEmergencyPhone("");
    setConfirmingDelete(false);
    setSaved(false);
  };

  const fieldError = (id: string) =>
    errors[id] ? (
      <p id={`${id}-error`} className="mt-1 text-sm text-red-600">
        {errors[id]}
      </p>
    ) : null;

  const inputClass = (id: string) =>
    cn(
      "mt-1 w-full rounded-lg border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blaze/50",
      errors[id] ? "border-red-400" : "border-moss/30",
    );

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-10 sm:px-6">
      <h1 className="font-display text-2xl font-semibold text-pine">Booking details</h1>

      <BookingSummary
        trek={detail.trek}
        numParticipants={detail.num_participants}
        pickupLocation={detail.pickup_location}
        status={detail.status}
        organizerContact={detail.organizer_contact}
        destination={detail.trek.destination}
        organizerName={detail.trek.organizer.organization_name}
      />

      <Card className="p-5 text-sm text-pine/80">
        <p className="font-medium text-pine">Who sees these details</p>
        <p className="mt-1">
          The participant list and emergency contact are shared with the organizer running your trek only
          after they confirm your booking, their organization is verified, and up to 7 days after the trek
          ends. Please get your emergency contact&apos;s agreement before adding their details.
        </p>
      </Card>

      {!canEdit ? (
        <Card className="p-5 text-sm text-moss">
          This booking is {detail.status}. Its details can no longer be edited.
        </Card>
      ) : (
        <form ref={formRef} onSubmit={handleSubmit} noValidate className="space-y-6">
          <Card className="space-y-4 p-5">
            <h2 className="font-display text-lg font-semibold text-pine">
              Participants (<span className="num">{numParticipants}</span>)
            </h2>
            {participants.map((p, i) => (
              <div key={i} className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr,8rem]">
                <div>
                  <label htmlFor={`participant-${i}-name`} className="block text-sm font-medium text-pine">
                    Participant {i + 1} name
                  </label>
                  <input
                    id={`participant-${i}-name`}
                    value={p.name}
                    onChange={(e) => updateParticipant(i, "name", e.target.value)}
                    className={inputClass(`participant-${i}-name`)}
                    aria-invalid={Boolean(errors[`participant-${i}-name`])}
                    aria-describedby={errors[`participant-${i}-name`] ? `participant-${i}-name-error` : undefined}
                  />
                  {fieldError(`participant-${i}-name`)}
                </div>
                <div>
                  <label htmlFor={`participant-${i}-age`} className="block text-sm font-medium text-pine">
                    Age
                  </label>
                  <input
                    id={`participant-${i}-age`}
                    type="number"
                    min={1}
                    max={120}
                    value={p.age}
                    onChange={(e) => updateParticipant(i, "age", e.target.value)}
                    className={cn("num", inputClass(`participant-${i}-age`))}
                    aria-invalid={Boolean(errors[`participant-${i}-age`])}
                    aria-describedby={errors[`participant-${i}-age`] ? `participant-${i}-age-error` : undefined}
                  />
                  {fieldError(`participant-${i}-age`)}
                </div>
              </div>
            ))}
          </Card>

          <Card className="space-y-4 p-5">
            <h2 className="font-display text-lg font-semibold text-pine">Emergency contact</h2>
            <div>
              <label htmlFor="emergency-name" className="block text-sm font-medium text-pine">
                Name
              </label>
              <input
                id="emergency-name"
                value={emergencyName}
                onChange={(e) => setEmergencyName(e.target.value)}
                className={inputClass("emergency-name")}
                aria-invalid={Boolean(errors["emergency-name"])}
                aria-describedby={errors["emergency-name"] ? "emergency-name-error" : undefined}
              />
              {fieldError("emergency-name")}
            </div>
            <div>
              <label htmlFor="emergency-phone" className="block text-sm font-medium text-pine">
                Phone
              </label>
              <input
                id="emergency-phone"
                inputMode="tel"
                value={emergencyPhone}
                onChange={(e) => setEmergencyPhone(e.target.value)}
                className={inputClass("emergency-phone")}
                aria-invalid={Boolean(errors["emergency-phone"])}
                aria-describedby={errors["emergency-phone"] ? "emergency-phone-error" : undefined}
              />
              {fieldError("emergency-phone")}
            </div>
          </Card>

          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? "Saving..." : "Save details"}
            </Button>
            {saved && <span className="text-sm text-moss">Saved.</span>}
            {save.isError && (
              <span className="text-sm text-red-600">Could not save. Please check the fields and try again.</span>
            )}
          </div>
        </form>
      )}

      {detail.details && (
        <Card className="p-5">
          {confirmingDelete ? (
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm text-pine">Delete the details you entered? This cannot be undone.</span>
              <Button variant="outline" size="sm" onClick={() => setConfirmingDelete(false)}>
                Keep
              </Button>
              <Button size="sm" onClick={handleDelete} disabled={remove.isPending}>
                Delete
              </Button>
            </div>
          ) : (
            <Button variant="outline" size="sm" onClick={() => setConfirmingDelete(true)}>
              Delete my details
            </Button>
          )}
        </Card>
      )}
    </div>
  );
}

export default BookingDetailsPage;
