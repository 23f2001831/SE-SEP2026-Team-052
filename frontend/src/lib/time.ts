import { parseDate } from "./motion";

/** "5m ago", "3h ago", "2d ago". */
export function ago(s: string) {
  const mins = Math.max(0, Math.round((Date.now() - parseDate(s).getTime()) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  if (mins < 60 * 24) return `${Math.round(mins / 60)}h ago`;
  return `${Math.round(mins / 1440)}d ago`;
}

/** "5m", "3h", "2d" since a timestamp. */
export function waited(s: string) {
  return ago(s).replace(" ago", "");
}
