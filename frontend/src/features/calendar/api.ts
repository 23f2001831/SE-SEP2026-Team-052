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
}
export interface CalendarEvent {
  id: string;
  date: string; // YYYY-MM-DD
  title: string;
  kind: "holiday" | "festival" | "product_drop" | "internal" | string;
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
/** Schedule for `date` (YYYY-MM-DD) at `hour` local time; the API takes a timezone-aware moment. */
export async function schedulePost(post_id: string, date: string, hour = 10) {
  const [y, m, d] = date.split("-").map(Number);
  const scheduled_at = new Date(y, m - 1, d, hour).toISOString();
  const { data } = await api.post<CalendarPost>("/calendar/schedule", { post_id: wireId(post_id), scheduled_at });
  return data;
}

/* ---------- date helpers (local time) ---------- */
const pad = (n: number) => String(n).padStart(2, "0");
export const monthKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
export const dayKey = (d: Date) => `${monthKey(d)}-${pad(d.getDate())}`;
export const postDayKey = (p: CalendarPost) => (p.scheduled_at ? dayKey(parseDate(p.scheduled_at)) : "");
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

export const eventStyle: Record<string, { cls: string; icon: LucideIcon; label: string }> = {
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
  email: "bg-lime",
  x: "bg-ink dark:bg-white",
};
