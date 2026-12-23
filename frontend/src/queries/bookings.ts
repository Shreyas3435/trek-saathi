import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  Booking,
  BookingDetail,
  BookingDetailsInput,
  BookingStatus,
  BookingWithTrek,
  OrganizerBookingRequest,
} from "@/types";

export interface BookingCreatePayload {
  trek_id: string;
  num_participants: number;
  pickup_location?: string;
  special_requests?: string;
  contact_phone?: string;
}

export function useMyBookings(enabled = true) {
  return useQuery({
    queryKey: ["my-bookings"],
    queryFn: async () => {
      const { data } = await api.get<BookingWithTrek[]>("/bookings/my-bookings");
      return data;
    },
    enabled,
  });
}

export function useOrganizerBookingRequests() {
  return useQuery({
    queryKey: ["organizer-booking-requests"],
    queryFn: async () => {
      const { data } = await api.get<OrganizerBookingRequest[]>("/bookings/organizer/requests");
      return data;
    },
  });
}

// One booking with everything the viewer is allowed to see. Not retried, so a
// 404 (not your booking, or an older backend without this route) surfaces
// quickly and the page can fall back to the booking list.
export function useBooking(bookingId: string | undefined) {
  return useQuery({
    queryKey: ["booking", bookingId],
    queryFn: async () => {
      const { data } = await api.get<BookingDetail>(`/bookings/${bookingId}`);
      return data;
    },
    enabled: Boolean(bookingId),
    retry: false,
  });
}

export function useSaveBookingDetails(bookingId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: BookingDetailsInput) => {
      const { data } = await api.put<BookingDetail>(`/bookings/${bookingId}/details`, payload);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(["booking", bookingId], data);
    },
  });
}

export function useDeleteBookingDetails(bookingId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.delete(`/bookings/${bookingId}/details`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["booking", bookingId] });
    },
  });
}

export function useCreateBooking() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: BookingCreatePayload) => {
      const { data } = await api.post<BookingWithTrek>("/bookings", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });
}

export function useUpdateBookingStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ bookingId, status }: { bookingId: string; status: BookingStatus }) => {
      const { data } = await api.patch<Booking>(`/bookings/${bookingId}/status`, { status });
      return data;
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ["organizer-booking-requests"] });
      queryClient.invalidateQueries({ queryKey: ["my-treks"] });
      queryClient.invalidateQueries({ queryKey: ["organizer-stats"] });
      // Refresh the single-booking view so its disclosure state updates after a
      // confirm/reject (the detail page reads ["booking", id]).
      queryClient.invalidateQueries({ queryKey: ["booking", variables.bookingId] });
    },
  });
}
