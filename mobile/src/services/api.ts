// Sahulat backend API client.
//
// IMPORTANT: "localhost" on the phone means the PHONE itself, not your laptop.
// You must use your laptop's LAN IP (e.g. 192.168.x.y). Both devices must be
// on the same WiFi network.
//
// Default below is set to the laptop IP detected at scaffold time. If your IP
// changes (different network, DHCP lease), update this constant or set
// EXPO_PUBLIC_BACKEND_URL in your environment before running `npx expo start`.

const DEFAULT_BACKEND_URL = 'http://192.168.100.93:8001';

export const BACKEND_URL =
  process.env.EXPO_PUBLIC_BACKEND_URL ?? DEFAULT_BACKEND_URL;

export type ServiceType =
  | 'plumber'
  | 'electrician'
  | 'ac_technician'
  | 'tutor'
  | 'beautician'
  | 'unknown';

export type Urgency = 'low' | 'normal' | 'high' | 'emergency';

export type Language = 'urdu' | 'roman_urdu' | 'english' | 'mixed';

export interface Intent {
  service_type: ServiceType;
  location: string | null;
  time_hint: string | null;
  urgency: Urgency;
  budget_hint_pkr: number | null;
  language: Language;
  raw_text: string;
}

export interface IntakeResponse {
  session_id: string;
  intent: Intent;
  latency_ms: number;
}

export async function postIntake(
  text: string,
  sessionId?: string,
): Promise<IntakeResponse> {
  const res = await fetch(`${BACKEND_URL}/intake`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, session_id: sessionId ?? null }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }
  return (await res.json()) as IntakeResponse;
}

export type ResponseStyle =
  | 'friendly'
  | 'brusque'
  | 'professional'
  | 'chatty'
  | 'terse';

export interface Provider {
  id: string;
  name: string;
  service: ServiceType;
  tutor_subject: string | null;
  location_key: string;
  address_label: string;
  lat: number;
  lng: number;
  rating: number;
  price_range_pkr: [number, number];
  languages_spoken: string[];
  response_style: ResponseStyle;
  availability_today: boolean;
  availability_tomorrow: boolean;
  typical_eta_minutes: number;
  years_experience: number;
}

export interface RankedProvider {
  provider: Provider;
  distance_km: number;
  score: number;
  reason: string;
}

export interface FindProvidersResponse {
  session_id: string;
  intent: Intent;
  candidates_count: number;
  ranked: RankedProvider[];
  latency_ms: number;
}

export async function postFindProviders(
  intent: Intent,
  sessionId?: string,
): Promise<FindProvidersResponse> {
  const res = await fetch(`${BACKEND_URL}/find-providers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ intent, session_id: sessionId ?? null }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }
  return (await res.json()) as FindProvidersResponse;
}

export type Speaker = 'customer' | 'provider';

export interface TranscriptLine {
  speaker: Speaker;
  text: string;
}

export interface Offer {
  provider_id: string;
  will_come: boolean;
  eta_minutes: number | null;
  quoted_price_pkr: number | null;
  proposed_time: string | null;
  notes: string;
}

export interface ConversationDTO {
  provider_id: string;
  provider_name: string;
  transcript: TranscriptLine[];
  offer: Offer;
}

export interface CoordinateResponse {
  session_id: string;
  intent: Intent;
  transcripts: ConversationDTO[];
  recommended_provider_id: string | null;
  recommendation_reason: string;
  latency_ms: number;
}

export async function postCoordinate(
  intent: Intent,
  ranked: RankedProvider[],
  sessionId?: string,
): Promise<CoordinateResponse> {
  const res = await fetch(`${BACKEND_URL}/coordinate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ intent, ranked, session_id: sessionId ?? null }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }
  return (await res.json()) as CoordinateResponse;
}

export type FollowUpKind = 'reminder' | 'status_check' | 'review_request';

export interface FollowUpScheduleEntry {
  seq: number;
  kind: FollowUpKind;
  when_label: string;
  message: string;
}

export interface Booking {
  booking_id: string;
  session_id: string;
  provider_id: string;
  provider_name: string;
  service_type: string;
  location: string | null;
  scheduled_at_label: string;
  quoted_price_pkr: number | null;
  eta_minutes: number | null;
  confirmation_message: string;
  reminder_at_label: string;
  followups: FollowUpScheduleEntry[];
  status: 'confirmed' | 'cancelled' | 'completed' | 'failed';
  created_at: string;
}

export interface BookResponse {
  session_id: string;
  booking: Booking | null;
  latency_ms: number;
}

export async function postBook(args: {
  intent: Intent;
  ranked: RankedProvider[];
  transcripts: ConversationDTO[];
  recommended_provider_id: string | null;
  session_id?: string;
}): Promise<BookResponse> {
  const res = await fetch(`${BACKEND_URL}/book`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      intent: args.intent,
      ranked: args.ranked,
      transcripts: args.transcripts,
      recommended_provider_id: args.recommended_provider_id,
      session_id: args.session_id ?? null,
    }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }
  return (await res.json()) as BookResponse;
}

export interface TraceEntry {
  seq: number;
  timestamp: string;
  agent: string;
  summary: string;
  inputs: Record<string, unknown>;
  outputs: Record<string, unknown>;
  latency_ms: number | null;
  reasoning: string | null;
}

export interface TraceResponse {
  session_id: string;
  entries: TraceEntry[];
}

export async function getTrace(sessionId: string): Promise<TraceResponse> {
  const res = await fetch(`${BACKEND_URL}/trace/${encodeURIComponent(sessionId)}`);
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }
  return (await res.json()) as TraceResponse;
}

export interface RunAgentResponse {
  session_id: string;
  intent: Intent;
  ranked: RankedProvider[];
  transcripts: ConversationDTO[];
  recommended_provider_id: string | null;
  booking: Booking | null;
  final_message: string | null;
  steps_taken: number;
  latency_ms: number;
}

export async function postDemo(
  text: string,
  sessionId?: string,
): Promise<RunAgentResponse> {
  const res = await fetch(`${BACKEND_URL}/demo`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, session_id: sessionId ?? null }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }
  return (await res.json()) as RunAgentResponse;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${BACKEND_URL}/health`);
    return res.ok;
  } catch {
    return false;
  }
}
