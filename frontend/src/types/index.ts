export type UserRole = "trekker" | "organizer" | "admin";
export type VerificationStatus = "unverified" | "pending" | "verified" | "rejected";
export type DifficultyLevel = "easy" | "moderate" | "difficult" | "challenging";
export type BookingStatus = "pending" | "confirmed" | "rejected" | "cancelled";
export type TrekSort = "date_asc" | "date_desc" | "price_asc" | "price_desc" | "newest";

export interface User {
  id: string;
  email: string;
  full_name: string;
  phone_number: string | null;
  role: UserRole;
  profile_image_url: string | null;
  is_active: boolean;
  created_at: string;
}

export interface OrganizerProfile {
  id: string;
  user_id: string;
  organization_name: string;
  logo_url: string | null;
  cover_image_url: string | null;
  about: string | null;
  website_url: string | null;
  instagram_url: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  verification_status: VerificationStatus;
  created_at: string;
}

export interface UserWithRelations extends User {
  organizer_profile: OrganizerProfile | null;
}

export interface Destination {
  id: string;
  name: string;
  slug: string;
  state: string;
  description: string | null;
  cover_image_url: string | null;
  is_popular: boolean;
  // Optional general-location point, set by an admin. Nullable; never a route.
  latitude: number | null;
  longitude: number | null;
  location_label: string | null;
  location_source: string | null;
}

export interface Trek {
  id: string;
  organizer_id: string;
  destination_id: string;
  title: string;
  slug: string;
  trek_date: string;
  duration_days: number;
  difficulty: DifficultyLevel;
  price: number;
  total_seats: number;
  available_seats: number;
  pickup_locations: string | null;
  itinerary: string | null;
  inclusions: string | null;
  exclusions: string | null;
  things_to_carry: string | null;
  cover_image_url: string | null;
  gallery_image_urls: string | null;
  is_featured: boolean;
  is_active: boolean;
  // Optional starting point entered by the organizer. Nullable; never a route.
  start_latitude: number | null;
  start_longitude: number | null;
  start_point_label: string | null;
  start_point_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface TrekWithRelations extends Trek {
  organizer: OrganizerProfile;
  destination: Destination;
}

export interface TrekFormValues {
  title: string;
  destination_id: string;
  slug: string;
  trek_date: string;
  duration_days: number;
  difficulty: DifficultyLevel;
  price: number;
  total_seats: number;
  pickup_locations: string;
  itinerary: string;
  inclusions: string;
  exclusions: string;
  things_to_carry: string;
  cover_image_url: string;
  gallery_image_urls: string;
  is_featured: boolean;
  is_active: boolean;
}

// What the trek form sends for the optional start point. Latitude/longitude are
// numbers when a point is set, or both null; a label is required with a point.
export interface TrekStartPointInput {
  start_latitude: number | null;
  start_longitude: number | null;
  start_point_label: string | null;
  start_point_note: string | null;
}

// A resolved map point for display: either a trek start point or a destination's
// general location. The UI never fabricates this from anything but stored data.
export type MapPointKind = "start" | "destination";

export interface MapPoint {
  kind: MapPointKind;
  latitude: number;
  longitude: number;
  label: string;
  // A human-readable source line, e.g. "Starting point given by <organiser>".
  source: string;
  note: string | null;
  // True only for a trek start point (shows a Google Maps directions link).
  isStartPoint: boolean;
}

export interface Booking {
  id: string;
  user_id: string;
  trek_id: string;
  num_participants: number;
  pickup_location: string | null;
  special_requests: string | null;
  contact_phone: string | null;
  status: BookingStatus;
  created_at: string;
  updated_at: string;
}

export interface BookingWithTrek extends Booking {
  trek: Trek;
}

export interface BookingWithUser extends Booking {
  user: User;
}

// Organizer's booking-request list. email/phone are null for rejected or
// cancelled bookings; trek is included so the list can name the trek.
export interface OrganizerBookingRequest extends Booking {
  user: {
    id: string;
    full_name: string;
    email: string | null;
    phone_number: string | null;
  };
  trek: Trek;
}

export type DetailsState =
  | "missing"
  | "ready"
  | "not_confirmed"
  | "organizer_not_verified"
  | "window_ended"
  | "closed";

export interface Participant {
  name: string;
  age: number;
}

export interface BookingDetailsData {
  participants: Participant[];
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface OrganizerContact {
  email: string | null;
  phone: string | null;
}

export interface TrekkerContact {
  full_name: string;
  email: string | null;
  phone_number: string | null;
}

// Full one-booking view returned by GET /bookings/:id. The server decides what
// is included; hidden fields arrive as null.
export interface BookingDetail extends Booking {
  trek: TrekWithRelations;
  organizer_contact: OrganizerContact | null;
  trekker: TrekkerContact;
  details: BookingDetailsData | null;
  details_state: DetailsState;
}

export interface BookingDetailsInput {
  participants: Participant[];
  emergency_contact_name: string;
  emergency_contact_phone: string;
}

export interface Review {
  id: string;
  user_id: string;
  trek_id: string;
  rating: number;
  comment: string | null;
  organizer_response: string | null;
  is_flagged: boolean;
  created_at: string;
}

export interface ReviewWithUser extends Review {
  user: User;
}

export interface WishlistItem {
  id: string;
  user_id: string;
  trek_id: string;
  created_at: string;
}

export interface WishlistItemWithTrek extends WishlistItem {
  trek: Trek;
}

export interface PlatformStats {
  total_users: number;
  total_organizers: number;
  total_treks: number;
  total_bookings: number;
}

export interface OrganizerStats {
  total_treks: number;
  pending_booking_requests: number;
  average_rating: number | null;
}
