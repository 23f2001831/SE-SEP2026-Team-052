import { Coffee, PartyPopper, Rocket, Sparkles, type LucideIcon } from "lucide-react";
import { api, wireId } from "../../lib/api";
import { parseDate } from "../../lib/motion";

export interface CalendarPost {
  id: string;
  piece_id: string | null;
  campaign_id: string;
  channel: string;
  status: string;
  title: string;
  campaign_title?: string;
  scheduled_at: string | null;
  publish_targets?: string[] | null;
  can_schedule: boolean; // whether you can schedule, move or unschedule it now
  assigned?: boolean; // whether you're on its campaign; the calendar shows everyone's posts
}
export interface PublishAttempt {
  id: number;
  platform: string;
  publisher: string;
  success: boolean;
  response: string;
  attempted_at: string;
}
export interface PublishNowResponse {
  post: CalendarPost;
  success: boolean;
  message: string;
  published_urls: string[];
  attempts: PublishAttempt[];
}
export interface ScheduleOptions {
  scheduled_at?: string;
  delay_minutes?: number;
  all_socials?: boolean;
  platforms?: string[];
}
export type EventKind = "holiday" | "festival" | "product_drop" | "internal";
export interface CalendarEvent {
  id: string;
  date: string; // YYYY-MM-DD
  title: string;
  kind: EventKind;
}
export interface MonthData {
  month: string;
  posts: CalendarPost[];
  events: CalendarEvent[];
}

export async function getMonth(month: string) {
  const { data } = await api.get<MonthData>("/calendar", { params: { month } });
  return data;
}
export async function getUpcoming(limit = 6) {
  const { data } = await api.get<CalendarPost[]>("/calendar/upcoming", { params: { limit } });
  return data;
}
export async function getUnscheduled() {
  const { data } = await api.get<CalendarPost[]>("/calendar/unscheduled");
  return data;
}
/** The moment for `date` (YYYY-MM-DD) at `time` (HH:MM) local time, as the timezone-aware string the API takes. */
export function localMoment(date: string, time: string) {
  const [y, m, d] = date.split("-").map(Number);
  const [h, min] = time.split(":").map(Number);
  return new Date(y, m - 1, d, h, min);
}
/** Schedule an approved post, or move a scheduled one, to `date` at `time` local time. */
export async function schedulePost(
  post_id: string,
  date: string,
  time = "10:00",
  extra?: Pick<ScheduleOptions, "all_socials" | "platforms">,
) {
  const scheduled_at = localMoment(date, time).toISOString();
  const { data } = await api.post<CalendarPost>("/calendar/schedule", { post_id: wireId(post_id), scheduled_at, ...extra });
  return data;
}
export async function schedulePostWithOptions(post_id: string, options: ScheduleOptions) {
  const { data } = await api.post<CalendarPost>("/calendar/schedule", { post_id: wireId(post_id), ...options });
  return data;
}
/** Take a scheduled post off the calendar; it goes back to approved. */
export async function unschedulePost(post_id: string) {
  const { data } = await api.delete<CalendarPost>(`/calendar/schedule/${post_id}`);
  return data;
}
export async function publishNow(post_id: string, opts?: { all_socials?: boolean; platforms?: string[] }) {
  const { data } = await api.post<PublishNowResponse>("/calendar/publish-now", { post_id: wireId(post_id), ...opts });
  return data;
}
export async function getPublishAttempts(post_id: string) {
  const { data } = await api.get<PublishAttempt[]>(`/calendar/posts/${post_id}/attempts`);
  return data;
}
export type EventIn = Omit<CalendarEvent, "id">;
export async function addEvent(body: EventIn) {
  const { data } = await api.post<CalendarEvent>("/calendar/events", body);
  return data;
}
export async function editEvent(id: string, body: Partial<EventIn>) {
  const { data } = await api.patch<CalendarEvent>(`/calendar/events/${id}`, body);
  return data;
}
export async function removeEvent(id: string) {
  await api.delete(`/calendar/events/${id}`);
}

/* ---------- date helpers (local time) ---------- */
const pad = (n: number) => String(n).padStart(2, "0");
export const monthKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
export const dayKey = (d: Date) => `${monthKey(d)}-${pad(d.getDate())}`;
export const postDayKey = (p: CalendarPost) => (p.scheduled_at ? dayKey(parseDate(p.scheduled_at)) : "");
/** HH:MM of a post's time, local, for a time input. */
export function postClock(p: CalendarPost) {
  const d = p.scheduled_at ? parseDate(p.scheduled_at) : null;
  return d ? `${pad(d.getHours())}:${pad(d.getMinutes())}` : "10:00";
}
export function postTime(p: CalendarPost) {
  return p.scheduled_at
    ? parseDate(p.scheduled_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
    : "";
}

/** 6x7 grid of dates starting on the Monday on/before the 1st. */
export function monthGrid(year: number, month: number): Date[] {
  const first = new Date(year, month, 1);
  const offset = (first.getDay() + 6) % 7;
  return Array.from({ length: 42 }, (_, i) => new Date(year, month, 1 - offset + i));
}

export const eventStyle: Record<EventKind, { cls: string; icon: LucideIcon; label: string }> = {
  holiday: { cls: "bg-tang-50 text-tang-700 border-tang/40", icon: PartyPopper, label: "holiday" },
  festival: { cls: "bg-bubble-50 text-bubble-700 border-bubble/40", icon: Sparkles, label: "festival" },
  product_drop: { cls: "bg-lime-50 text-lime-800 border-lime", icon: Rocket, label: "drop" },
  internal: { cls: "bg-sky-50 text-sky-700 border-sky/40", icon: Coffee, label: "team" },
};

export const channelDot: Record<string, string> = {
  blog: "bg-tang",
  linkedin: "bg-sky",
  instagram: "bg-bubble",
  facebook: "bg-grape",
  bluesky: "bg-sky",
  email: "bg-lime",
  x: "bg-ink dark:bg-white",
};
