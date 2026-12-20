import type { ReactNode } from "react";
import {
  CalendarClock,
  CheckCircle2,
  Cloud,
  Eye,
  Facebook,
  FileText,
  Globe,
  Instagram,
  Linkedin,
  Mail,
  Archive,
  AlertOctagon,
  AtSign,
  PencilLine,
  RefreshCw,
  Rocket,
  RotateCcw,
  Sparkles,
  Stamp,
  XCircle,
  type LucideIcon,
} from "lucide-react";

const tones: Record<string, { cls: string; icon?: LucideIcon; label?: string }> = {
  draft: { cls: "bg-haze text-muted border-line", icon: PencilLine },
  in_review: { cls: "bg-sky-50 text-sky-700 border-sky/40", icon: Eye, label: "in review" },
  awaiting_signoff: { cls: "bg-grape-50 text-grape-700 border-grape/30 dark:text-grape-100", icon: Stamp, label: "awaiting sign-off" },
  approved: { cls: "bg-lime-50 text-lime-800 border-lime", icon: CheckCircle2 },
  scheduled: { cls: "bg-grape-50 text-grape-700 border-grape/30 dark:text-grape-100", icon: CalendarClock },
  published: { cls: "bg-ink text-lime border-fg", icon: Rocket },
  rejected: { cls: "bg-bubble-50 text-bubble-700 border-bubble/40", icon: XCircle, label: "dropped" },
  changes_requested: { cls: "bg-tang-50 text-tang-700 border-tang/40", icon: RotateCcw, label: "sent back" },
  regenerating: { cls: "bg-grape-50 text-grape-700 border-grape/30 dark:text-grape-100", icon: RefreshCw },
  blog: { cls: "bg-tang-50 text-tang-700 border-tang/30", icon: FileText },
  linkedin: { cls: "bg-sky-50 text-linkedin border-sky/40", icon: Linkedin },
  facebook: { cls: "bg-grape-50 text-facebook border-grape/20", icon: Facebook },
  instagram: { cls: "bg-bubble-50 text-bubble-700 border-bubble/30", icon: Instagram },
  instavibe: { cls: "bg-lime-50 text-lime-800 border-lime dark:text-lime", icon: Sparkles, label: "Instavibe" },
  bluesky: { cls: "bg-sky-50 text-sky-700 border-sky/40", icon: Cloud, label: "Bluesky" },
  mastodon: { cls: "bg-grape-50 text-grape-700 border-grape/30 dark:text-grape-100", icon: Globe, label: "Mastodon" },
  x: { cls: "bg-haze text-fg border-line", icon: AtSign, label: "X" },
  email: { cls: "bg-lime-50 text-lime-800 border-lime", icon: Mail },
  archived: { cls: "bg-haze text-muted border-line", icon: Archive },
  failed: { cls: "bg-bubble-50 text-bubble-700 border-bubble/40", icon: AlertOctagon },
};

/** The words a badge shows for a status or channel ("sent back", "awaiting sign-off"). */
export function statusLabel(tone: string): string {
  return tones[tone]?.label ?? tone.replace(/_/g, " ");
}

export function channelIcon(channel: string): LucideIcon {
  return tones[channel]?.icon || FileText;
}

export function Badge({ tone, children }: { tone: string; children?: ReactNode }) {
  const t = tones[tone] || { cls: "bg-haze text-muted border-line" };
  const Icon = t.icon;
  return (
    <span className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-bold capitalize ${t.cls}`}>
      {Icon && <Icon className="h-3 w-3" strokeWidth={2.5} />}
      {children ?? t.label ?? tone.replace(/_/g, " ")}
    </span>
  );
}
