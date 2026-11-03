import { motion } from "motion/react";
import { Badge } from "../../components/ui/badge";
import { fadeUp, parseDate, stagger } from "../../lib/motion";
import type { Activity } from "./api";

function ago(s: string) {
  const mins = Math.max(0, Math.round((Date.now() - parseDate(s).getTime()) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  if (mins < 60 * 24) return `${Math.round(mins / 60)}h ago`;
  return `${Math.round(mins / 1440)}d ago`;
}

export function ActivityFeed({ items }: { items: Activity[] }) {
  return (
    <motion.ol variants={stagger} initial="hidden" animate="show" className="space-y-2">
      {items.map((a) => (
        <motion.li key={a.id} variants={fadeUp} className="glass-strong flex items-start justify-between gap-3 rounded-2xl p-3 text-sm">
          <p className="min-w-0">
            <span className="font-semibold">{a.actor.split("@")[0]}</span> <span className="text-muted">{a.verb}</span>{" "}
            <span className="italic">“{a.target}”</span>
          </p>
          <div className="flex shrink-0 items-center gap-2">
            {a.channel && <Badge tone={a.channel} />}
            <time dateTime={a.at} className="text-xs text-muted">{ago(a.at)}</time>
          </div>
        </motion.li>
      ))}
    </motion.ol>
  );
}
